"""Point-in-time instrument universe with explicit uncertainty.

A current listing snapshot cannot prove which instruments existed on a past
date.  This module models that limit instead of hiding it:

* an instrument is never eligible before its listing date;
* a delisted instrument remains eligible for dates before its delisting date;
* symbol changes keep one stable instrument identity and resolve the symbol
  that was in use on a date;
* unknown listing dates bound eligibility by the first observed official
  session and carry an explicit uncertainty flag;
* the snapshot reports whether delisted names and historical suspensions /
  symbol changes are covered, so survivorship bias is visible in the manifest.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    exchange_for_instrument,
    normalize_exchange,
)


class UniverseStatus(StrEnum):
    """Listing state as of the universe snapshot."""

    CURRENT = "current"
    DELISTED = "delisted"
    SUSPENDED = "suspended"
    UNKNOWN = "unknown"


class ListingDateStatus(StrEnum):
    """How the listing date was established."""

    OFFICIAL = "official"
    INFERRED = "inferred"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class SymbolPeriod:
    """A ticker symbol used by one instrument over a date interval."""

    symbol: str
    valid_from: date
    valid_to: date | None = None

    def __post_init__(self) -> None:
        if not self.symbol.strip():
            raise ValueError("symbol must be non-empty")
        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("symbol valid_to is before valid_from")

    def contains(self, day: date) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day <= self.valid_to)


@dataclass(frozen=True, slots=True)
class SuspensionPeriod:
    """Inclusive date range during which trading was suspended."""

    start: date
    end: date
    reason: str = ""

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("suspension end is before start")

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


@dataclass(frozen=True, slots=True)
class InstrumentListing:
    """One exchange listing; ``instrument_id`` is the stable identity key."""

    instrument_id: str
    exchange: str
    listing_date: date | None
    listing_date_status: ListingDateStatus
    status: UniverseStatus
    delisting_date: date | None = None
    first_observed_session: date | None = None
    isin: str | None = None
    name: str = ""
    symbol_history: tuple[SymbolPeriod, ...] = ()
    suspension_periods: tuple[SuspensionPeriod, ...] = ()
    source: str = ""
    uncertainty_note: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.listing_date, datetime) or isinstance(self.delisting_date, datetime):
            raise ValueError("listing and delisting dates must be datetime.date")
        derived = exchange_for_instrument(self.instrument_id)
        normalized = normalize_exchange(self.exchange)
        if derived != normalized:
            raise ValueError(
                f"instrument {self.instrument_id} belongs to {derived}, not {normalized}"
            )
        if self.listing_date_status is ListingDateStatus.OFFICIAL and self.listing_date is None:
            raise ValueError("official listing-date status needs a listing date")
        if self.status is UniverseStatus.DELISTED and self.delisting_date is None:
            raise ValueError("a delisted instrument needs a delisting date")
        if (
            self.listing_date is not None
            and self.delisting_date is not None
            and self.delisting_date < self.listing_date
        ):
            raise ValueError("delisting date is before listing date")

    @property
    def exchange_normalized(self) -> str:
        return normalize_exchange(self.exchange)

    @property
    def symbol(self) -> str:
        return self.instrument_id.split(":", 1)[1]


@dataclass(frozen=True, slots=True)
class EligibilityDecision:
    """Why an instrument was eligible or ineligible on one date."""

    instrument_id: str
    eligible: bool
    reason: str
    uncertainty: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "eligible": self.eligible,
            "reason": self.reason,
            "uncertainty": self.uncertainty,
        }


@dataclass(frozen=True, slots=True)
class LookaheadViolation:
    """An observation that the point-in-time universe does not permit."""

    instrument_id: str
    session_date: date
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "session_date": self.session_date.isoformat(),
            "reason": self.reason,
        }


def eligibility_decision(listing: InstrumentListing, day: date) -> EligibilityDecision:
    """Point-in-time eligibility with an explicit uncertainty flag."""
    if isinstance(day, datetime) or not isinstance(day, date):
        raise TypeError("eligibility dates must be datetime.date")
    base_uncertain = (
        listing.listing_date_status is not ListingDateStatus.OFFICIAL
        or bool(listing.uncertainty_note)
    )
    if listing.listing_date is not None and day < listing.listing_date:
        return EligibilityDecision(
            listing.instrument_id,
            False,
            "before_listing",
            listing.listing_date_status is not ListingDateStatus.OFFICIAL,
        )
    if listing.delisting_date is not None and day >= listing.delisting_date:
        return EligibilityDecision(listing.instrument_id, False, "after_delisting", False)
    if any(period.contains(day) for period in listing.suspension_periods):
        return EligibilityDecision(listing.instrument_id, False, "suspended", False)
    if listing.listing_date is None:
        if listing.first_observed_session is None or day < listing.first_observed_session:
            return EligibilityDecision(
                listing.instrument_id,
                False,
                "before_first_observed_session",
                True,
            )
        return EligibilityDecision(
            listing.instrument_id,
            True,
            "first_observed_session_bound",
            True,
        )
    return EligibilityDecision(
        listing.instrument_id,
        True,
        "listed_and_not_delisted",
        base_uncertain,
    )


def symbol_at(listing: InstrumentListing, day: date) -> str | None:
    """Ticker symbol in use on ``day``; identity remains ``instrument_id``."""
    for period in listing.symbol_history:
        if period.contains(day):
            return period.symbol
    if not listing.symbol_history:
        return listing.symbol if eligibility_decision(listing, day).eligible else None
    return None


@dataclass(frozen=True, slots=True)
class UniverseCoverage:
    """How complete the historical universe is, with its limitations."""

    snapshot_date: date
    total_instruments: int
    current_listings: int
    delisted_instruments: int
    suspended_instruments: int
    unknown_status_instruments: int
    official_listing_dates: int
    inferred_listing_dates: int
    unknown_listing_dates: int
    first_observed_bounded: int
    current_snapshot_only: bool
    suspension_history_complete: bool
    symbol_history_complete: bool
    survivorship_bias: bool
    is_point_in_time_complete: bool
    limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "snapshot_date": self.snapshot_date.isoformat(),
            "total_instruments": self.total_instruments,
            "current_listings": self.current_listings,
            "delisted_instruments": self.delisted_instruments,
            "suspended_instruments": self.suspended_instruments,
            "unknown_status_instruments": self.unknown_status_instruments,
            "official_listing_dates": self.official_listing_dates,
            "inferred_listing_dates": self.inferred_listing_dates,
            "unknown_listing_dates": self.unknown_listing_dates,
            "first_observed_bounded": self.first_observed_bounded,
            "current_snapshot_only": self.current_snapshot_only,
            "suspension_history_complete": self.suspension_history_complete,
            "symbol_history_complete": self.symbol_history_complete,
            "survivorship_bias": self.survivorship_bias,
            "is_point_in_time_complete": self.is_point_in_time_complete,
            "limitations": list(self.limitations),
        }


@dataclass(frozen=True, slots=True)
class PointInTimeUniverse:
    """A dated universe snapshot with explicit historical coverage limits."""

    listings: tuple[InstrumentListing, ...]
    snapshot_date: date
    current_snapshot_only: bool = True
    suspension_history_complete: bool = True
    symbol_history_complete: bool = True
    source_scope_note: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.snapshot_date, datetime) or not isinstance(self.snapshot_date, date):
            raise ValueError("snapshot_date must be datetime.date")
        identifiers = [listing.instrument_id for listing in self.listings]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("duplicate instrument identities in universe snapshot")
        ordered = tuple(sorted(self.listings, key=lambda listing: listing.instrument_id))
        object.__setattr__(self, "listings", ordered)

    def index(self) -> dict[str, InstrumentListing]:
        return {listing.instrument_id: listing for listing in self.listings}

    def eligibility(self, day: date) -> dict[str, EligibilityDecision]:
        return {
            listing.instrument_id: eligibility_decision(listing, day)
            for listing in self.listings
        }

    def eligible(self, day: date) -> list[InstrumentListing]:
        decisions = self.eligibility(day)
        return [
            listing
            for listing in self.listings
            if decisions[listing.instrument_id].eligible
        ]

    def find_lookahead_violations(
        self, observations: Iterable[tuple[str, date]]
    ) -> list[LookaheadViolation]:
        """Rows that use an instrument before listing or after delisting."""
        indexed = self.index()
        violations: list[LookaheadViolation] = []
        for instrument_id, day in observations:
            listing = indexed.get(instrument_id)
            if listing is None:
                violations.append(
                    LookaheadViolation(instrument_id, day, "instrument_not_in_universe")
                )
                continue
            decision = eligibility_decision(listing, day)
            if not decision.eligible:
                violations.append(LookaheadViolation(instrument_id, day, decision.reason))
        return violations

    def coverage(self) -> UniverseCoverage:
        current = sum(
            1 for listing in self.listings if listing.status is UniverseStatus.CURRENT
        )
        delisted = sum(
            1 for listing in self.listings if listing.status is UniverseStatus.DELISTED
        )
        suspended = sum(
            1 for listing in self.listings if listing.status is UniverseStatus.SUSPENDED
        )
        unknown_status = sum(
            1 for listing in self.listings if listing.status is UniverseStatus.UNKNOWN
        )
        official = sum(
            1
            for listing in self.listings
            if listing.listing_date_status is ListingDateStatus.OFFICIAL
            and listing.listing_date is not None
        )
        inferred = sum(
            1
            for listing in self.listings
            if listing.listing_date_status is ListingDateStatus.INFERRED
            and listing.listing_date is not None
        )
        bounded = sum(
            1
            for listing in self.listings
            if listing.listing_date is None and listing.first_observed_session is not None
        )
        unknown_listing = sum(1 for listing in self.listings if listing.listing_date is None)
        limitations: list[str] = []
        if self.current_snapshot_only:
            limitations.append(
                "current-listing snapshot only: delisted instruments from the period are absent"
            )
        if unknown_listing:
            limitations.append(
                f"{unknown_listing} instruments lack an official listing date; eligibility is "
                "bounded by the first observed official session"
            )
        if not self.suspension_history_complete:
            limitations.append("historical suspension records are unavailable")
        if not self.symbol_history_complete:
            limitations.append("historical symbol-change records are unavailable")
        if unknown_status:
            limitations.append(f"{unknown_status} instruments have unknown listing status")
        survivorship_bias = self.current_snapshot_only
        complete = (
            not survivorship_bias
            and unknown_listing == 0
            and unknown_status == 0
            and self.suspension_history_complete
            and self.symbol_history_complete
        )
        return UniverseCoverage(
            snapshot_date=self.snapshot_date,
            total_instruments=len(self.listings),
            current_listings=current,
            delisted_instruments=delisted,
            suspended_instruments=suspended,
            unknown_status_instruments=unknown_status,
            official_listing_dates=official,
            inferred_listing_dates=inferred,
            unknown_listing_dates=unknown_listing,
            first_observed_bounded=bounded,
            current_snapshot_only=self.current_snapshot_only,
            suspension_history_complete=self.suspension_history_complete,
            symbol_history_complete=self.symbol_history_complete,
            survivorship_bias=survivorship_bias,
            is_point_in_time_complete=complete,
            limitations=tuple(limitations),
        )

    def to_manifest(self) -> dict[str, Any]:
        return {
            "coverage": self.coverage().to_dict(),
            "source_scope_note": self.source_scope_note,
            "listings": [
                {
                    "instrument_id": listing.instrument_id,
                    "exchange": listing.exchange_normalized,
                    "isin": listing.isin,
                    "name": listing.name,
                    "listing_date": (
                        None if listing.listing_date is None else listing.listing_date.isoformat()
                    ),
                    "listing_date_status": listing.listing_date_status.value,
                    "delisting_date": (
                        None
                        if listing.delisting_date is None
                        else listing.delisting_date.isoformat()
                    ),
                    "status": listing.status.value,
                    "first_observed_session": (
                        None
                        if listing.first_observed_session is None
                        else listing.first_observed_session.isoformat()
                    ),
                    "source": listing.source,
                    "uncertainty_note": listing.uncertainty_note,
                    "symbol_history": [
                        {
                            "symbol": period.symbol,
                            "valid_from": period.valid_from.isoformat(),
                            "valid_to": (
                                None if period.valid_to is None else period.valid_to.isoformat()
                            ),
                        }
                        for period in listing.symbol_history
                    ],
                }
                for listing in self.listings
            ],
        }


__all__ = [
    "EligibilityDecision",
    "InstrumentListing",
    "ListingDateStatus",
    "LookaheadViolation",
    "PointInTimeUniverse",
    "SuspensionPeriod",
    "SymbolPeriod",
    "UniverseCoverage",
    "UniverseStatus",
    "eligibility_decision",
    "symbol_at",
]

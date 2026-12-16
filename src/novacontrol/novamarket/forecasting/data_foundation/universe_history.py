"""Versioned point-in-time universe records with explicit metadata coverage.

The Phase 6 ``PointInTimeUniverse`` remains the eligibility source for the
modeled 150-instrument panel.  This module adds versioned records for official
delisted names, symbol changes and exchange status snapshots.  Metadata-only
records are never presented as price observations.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    exchange_for_instrument,
    normalize_exchange,
)
from novacontrol.novamarket.forecasting.data_foundation.universe import (
    EligibilityDecision,
    InstrumentListing,
    ListingDateStatus,
    LookaheadViolation,
    SuspensionPeriod,
    SymbolPeriod,
    UniverseStatus,
    eligibility_decision,
    symbol_at,
)


class UniverseVerification(StrEnum):
    """How a universe record was established."""

    OFFICIAL = "official"
    BOUNDED = "bounded"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class UniverseRecord:
    """One exchange listing with effective dates and provenance."""

    instrument_id: str
    exchange: str
    isin: str | None
    name: str
    listing_date: date | None
    listing_date_status: ListingDateStatus
    delisting_date: date | None
    status: UniverseStatus
    first_observed_session: date | None
    suspension_periods: tuple[SuspensionPeriod, ...]
    symbol_history: tuple[SymbolPeriod, ...]
    source: str
    source_url: str
    retrieved_at: str
    verification: UniverseVerification
    modeled: bool
    notes: str = ""
    version: str = "phase7-universe-v1"

    def __post_init__(self) -> None:
        if ":" not in self.instrument_id:
            raise ValueError("instrument_id must be <exchange>:<symbol>")
        derived = exchange_for_instrument(self.instrument_id)
        if derived != normalize_exchange(self.exchange):
            raise ValueError("instrument exchange does not match its identity")
        for value in (self.listing_date, self.delisting_date, self.first_observed_session):
            if isinstance(value, datetime):
                raise ValueError("universe dates must be datetime.date")
        if self.listing_date_status is ListingDateStatus.OFFICIAL and self.listing_date is None:
            raise ValueError("official listing status needs a listing date")
        if self.status is UniverseStatus.DELISTED and self.delisting_date is None:
            raise ValueError("a delisted record needs a delisting date")
        if (
            self.listing_date is not None
            and self.delisting_date is not None
            and self.delisting_date < self.listing_date
        ):
            raise ValueError("delisting date is before listing date")
        for period in self.suspension_periods:
            if period.end < period.start:
                raise ValueError("suspension end is before start")
        for symbol_period in self.symbol_history:
            if (
                symbol_period.valid_to is not None
                and symbol_period.valid_to < symbol_period.valid_from
            ):
                raise ValueError("symbol period end is before start")
        if not self.source.strip():
            raise ValueError("source is required for provenance")

    @property
    def symbol(self) -> str:
        return self.instrument_id.split(":", 1)[1]

    def to_listing(self) -> InstrumentListing:
        return InstrumentListing(
            instrument_id=self.instrument_id,
            exchange=self.exchange,
            listing_date=self.listing_date,
            listing_date_status=self.listing_date_status,
            status=self.status,
            delisting_date=self.delisting_date,
            first_observed_session=self.first_observed_session,
            isin=self.isin,
            name=self.name,
            symbol_history=self.symbol_history,
            suspension_periods=self.suspension_periods,
            source=self.source,
            uncertainty_note=self.notes,
        )

    def eligibility(self, day: date) -> EligibilityDecision:
        return eligibility_decision(self.to_listing(), day)

    def symbol_at(self, day: date) -> str | None:
        return symbol_at(self.to_listing(), day)

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": normalize_exchange(self.exchange),
            "symbol": self.symbol,
            "isin": self.isin,
            "name": self.name,
            "listing_date": None if self.listing_date is None else self.listing_date.isoformat(),
            "listing_date_status": self.listing_date_status.value,
            "delisting_date": (
                None if self.delisting_date is None else self.delisting_date.isoformat()
            ),
            "status": self.status.value,
            "first_observed_session": (
                None
                if self.first_observed_session is None
                else self.first_observed_session.isoformat()
            ),
            "suspension_periods": [
                {
                    "start": period.start.isoformat(),
                    "end": period.end.isoformat(),
                    "reason": period.reason,
                }
                for period in self.suspension_periods
            ],
            "symbol_history": [
                {
                    "symbol": period.symbol,
                    "valid_from": period.valid_from.isoformat(),
                    "valid_to": None if period.valid_to is None else period.valid_to.isoformat(),
                }
                for period in self.symbol_history
            ],
            "source": self.source,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
            "verification": self.verification.value,
            "modeled": self.modeled,
            "notes": self.notes,
            "version": self.version,
        }


@dataclass(frozen=True, slots=True)
class SymbolChange:
    """Official old-symbol to new-symbol mapping with an effective date."""

    old_symbol: str
    new_symbol: str
    effective_date: date
    company: str
    source: str
    source_url: str = ""
    retrieved_at: str = ""

    def __post_init__(self) -> None:
        if not self.old_symbol.strip() or not self.new_symbol.strip():
            raise ValueError("symbol change needs both symbols")
        if self.old_symbol == self.new_symbol:
            raise ValueError("symbol change must change the symbol")
        if isinstance(self.effective_date, datetime) or not isinstance(self.effective_date, date):
            raise ValueError("effective_date must be datetime.date")
        if not self.source.strip():
            raise ValueError("symbol-change source is required")

    def to_dict(self) -> dict[str, object]:
        return {
            "old_symbol": self.old_symbol,
            "new_symbol": self.new_symbol,
            "effective_date": self.effective_date.isoformat(),
            "company": self.company,
            "source": self.source,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
        }


@dataclass(frozen=True, slots=True)
class UniverseHistory:
    """Versioned universe records plus official symbol-change history."""

    records: tuple[UniverseRecord, ...]
    symbol_changes: tuple[SymbolChange, ...]
    snapshot_date: date
    window_start: date
    window_end: date
    version: str = "phase7-universe-v1"
    source_manifest: dict[str, Any] | None = None
    limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.snapshot_date, datetime) or not isinstance(self.snapshot_date, date):
            raise ValueError("snapshot_date must be datetime.date")
        if self.window_start > self.window_end:
            raise ValueError("window_start is after window_end")
        identifiers = [record.instrument_id for record in self.records]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("duplicate instrument identities in universe history")
        ordered = tuple(sorted(self.records, key=lambda record: record.instrument_id))
        object.__setattr__(self, "records", ordered)
        object.__setattr__(
            self,
            "symbol_changes",
            tuple(
                sorted(
                    self.symbol_changes,
                    key=lambda change: (change.effective_date, change.old_symbol),
                )
            ),
        )

    def index(self) -> dict[str, UniverseRecord]:
        return {record.instrument_id: record for record in self.records}

    def eligibility(self, day: date) -> dict[str, EligibilityDecision]:
        return {record.instrument_id: record.eligibility(day) for record in self.records}

    def eligible(self, day: date) -> list[UniverseRecord]:
        decisions = self.eligibility(day)
        return [record for record in self.records if decisions[record.instrument_id].eligible]

    def find_lookahead_violations(
        self, observations: Iterable[tuple[str, date]]
    ) -> list[LookaheadViolation]:
        indexed = self.index()
        violations: list[LookaheadViolation] = []
        for instrument_id, day in observations:
            record = indexed.get(instrument_id)
            if record is None:
                violations.append(
                    LookaheadViolation(instrument_id, day, "instrument_not_in_universe")
                )
                continue
            decision = record.eligibility(day)
            if not decision.eligible:
                violations.append(LookaheadViolation(instrument_id, day, decision.reason))
        return violations

    def coverage(self) -> dict[str, object]:
        modeled = [record for record in self.records if record.modeled]
        metadata_only = [record for record in self.records if not record.modeled]
        delisted = [record for record in self.records if record.status is UniverseStatus.DELISTED]
        delisted_in_window = [
            record
            for record in delisted
            if record.delisting_date is not None
            and self.window_start <= record.delisting_date <= self.window_end
        ]
        isin_counts: dict[str, int] = {}
        for record in self.records:
            if record.isin:
                isin_counts[record.isin] = isin_counts.get(record.isin, 0) + 1
        dual_listed = [
            record for record in self.records if record.isin and isin_counts[record.isin] > 1
        ]
        symbol_changes_in_window = [
            change
            for change in self.symbol_changes
            if self.window_start <= change.effective_date <= self.window_end
        ]
        modeled_symbols = {record.symbol for record in modeled}
        relevant_changes = [
            change
            for change in symbol_changes_in_window
            if change.old_symbol in modeled_symbols or change.new_symbol in modeled_symbols
        ]
        limitations = list(self.limitations)
        if metadata_only:
            limitations.append(
                f"{len(metadata_only)} official delisted records have no price history "
                "in the modeled panel"
            )
        if not any(record.suspension_periods for record in self.records):
            limitations.append(
                "no structured historical suspension/resumption records were available"
            )
        if any(record.listing_date is None for record in modeled):
            limitations.append("some modeled instruments have no official listing date")
        if not any(record.status is UniverseStatus.DELISTED for record in modeled):
            limitations.append("no delisted instrument is represented in the modeled price panel")
        complete = (
            not metadata_only
            and not limitations
            and all(record.listing_date is not None for record in modeled)
            and all(record.status is not UniverseStatus.UNKNOWN for record in modeled)
        )
        return {
            "snapshot_date": self.snapshot_date.isoformat(),
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "total_records": len(self.records),
            "modeled_instruments": len(modeled),
            "metadata_only_records": len(metadata_only),
            "current_records": sum(
                1 for record in self.records if record.status is UniverseStatus.CURRENT
            ),
            "delisted_records": len(delisted),
            "delisted_in_window": len(delisted_in_window),
            "delisted_with_price_history": sum(1 for record in delisted if record.modeled),
            "suspended_records": sum(
                1 for record in self.records if record.status is UniverseStatus.SUSPENDED
            ),
            "unknown_status_records": sum(
                1 for record in self.records if record.status is UniverseStatus.UNKNOWN
            ),
            "official_listing_dates": sum(
                1
                for record in self.records
                if record.listing_date_status is ListingDateStatus.OFFICIAL
                and record.listing_date is not None
            ),
            "bounded_listing_dates": sum(
                1
                for record in self.records
                if record.listing_date is None and record.first_observed_session is not None
            ),
            "unknown_listing_dates": sum(
                1 for record in self.records if record.listing_date is None
            ),
            "dual_listed_records": len(dual_listed),
            "suspension_periods": sum(len(record.suspension_periods) for record in self.records),
            "symbol_changes_total": len(self.symbol_changes),
            "symbol_changes_in_window": len(symbol_changes_in_window),
            "relevant_symbol_changes": len(relevant_changes),
            "current_snapshot_only": False,
            "price_universe_complete": False,
            "survivorship_bias": True,
            "is_point_in_time_complete": complete,
            "limitations": limitations,
        }

    def eligibility_by_session(self, sessions: Sequence[date]) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        for day in sessions:
            decisions = self.eligibility(day)
            result[day.isoformat()] = {
                "eligible_total": sum(1 for decision in decisions.values() if decision.eligible),
                "eligible_modeled": sum(
                    1
                    for record in self.records
                    if record.modeled and decisions[record.instrument_id].eligible
                ),
            }
        return result

    def to_manifest(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "version": self.version,
            "snapshot_date": self.snapshot_date.isoformat(),
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "coverage": self.coverage(),
            "records": [record.to_dict() for record in self.records],
            "symbol_changes": [change.to_dict() for change in self.symbol_changes],
            "source_manifest": self.source_manifest or {},
            "limitations": list(self.limitations),
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        payload["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return payload


__all__ = [
    "SymbolChange",
    "UniverseHistory",
    "UniverseRecord",
    "UniverseVerification",
]

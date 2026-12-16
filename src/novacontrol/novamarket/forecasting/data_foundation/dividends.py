"""Verified cash-dividend records and backward price adjustment.

A dividend is applied only when an official exchange corporate-action record
gives its ex-date and amount.  The price factor is derived from the official
previous-session close, never from a price gap.  Volume is not adjusted for a
cash dividend.  Raw bars remain untouched.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from novacontrol.novamarket.forecasting.data_foundation.corporate_actions import (
    CorporateAction,
    InvalidCorporateActionError,
    RawBar,
    make_cash_dividend_action,
    verify_action_against_prices,
)

_AMOUNT = re.compile(
    r"(?:Rs\.?|Re\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
    re.IGNORECASE,
)


class DividendError(ValueError):
    """Base error for dividend integrity failures."""


class InvalidDividendError(DividendError):
    """A dividend record has an invalid amount, date or identity."""


class ConflictingDividendError(DividendError):
    """Two sources describe the same dividend with different amounts."""


@dataclass(frozen=True, slots=True)
class DividendRecord:
    """One official cash-dividend row for one exchange listing."""

    instrument_id: str
    exchange: str
    ex_date: date
    amount: float
    subject: str
    source: str
    source_url: str = ""
    retrieved_at: str = ""
    isin: str = ""
    record_date: date | None = None
    verified: bool = False
    announcement_reference: str = ""
    source_sha256: str = ""

    def __post_init__(self) -> None:
        if ":" not in self.instrument_id:
            raise InvalidDividendError("instrument_id must be <exchange>:<symbol>")
        if self.instrument_id.split(":", 1)[0] != self.exchange:
            raise InvalidDividendError("instrument exchange does not match exchange")
        if isinstance(self.ex_date, datetime) or not isinstance(self.ex_date, date):
            raise InvalidDividendError("ex_date must be datetime.date")
        if self.record_date is not None and (
            isinstance(self.record_date, datetime) or not isinstance(self.record_date, date)
        ):
            raise InvalidDividendError("record_date must be datetime.date or None")
        if (
            isinstance(self.amount, bool)
            or not isinstance(self.amount, (int, float))
            or not math.isfinite(float(self.amount))
            or float(self.amount) <= 0.0
        ):
            raise InvalidDividendError("amount must be finite and positive")
        if not self.subject.strip() or not self.source.strip():
            raise InvalidDividendError("subject and source are required for provenance")

    @property
    def symbol(self) -> str:
        return self.instrument_id.split(":", 1)[1]

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "isin": self.isin,
            "ex_date": self.ex_date.isoformat(),
            "record_date": None if self.record_date is None else self.record_date.isoformat(),
            "amount": float(self.amount),
            "subject": self.subject,
            "source": self.source,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
            "verified": self.verified,
            "announcement_reference": self.announcement_reference,
            "source_sha256": self.source_sha256,
        }


@dataclass(frozen=True, slots=True)
class DividendAggregate:
    """All official components for one instrument and ex-date."""

    instrument_id: str
    exchange: str
    ex_date: date
    amount: float
    components: tuple[DividendRecord, ...]
    record_date: date | None = None
    isin: str = ""
    source: str = ""
    source_url: str = ""
    retrieved_at: str = ""
    verified: bool = False
    announcement_reference: str = ""

    def __post_init__(self) -> None:
        if not self.components:
            raise InvalidDividendError("a dividend aggregate needs components")
        if self.amount <= 0.0 or not math.isfinite(float(self.amount)):
            raise InvalidDividendError("aggregate amount must be finite and positive")
        if any(component.instrument_id != self.instrument_id for component in self.components):
            raise InvalidDividendError("aggregate components must share an instrument")
        if any(component.ex_date != self.ex_date for component in self.components):
            raise InvalidDividendError("aggregate components must share an ex-date")

    @property
    def symbol(self) -> str:
        return self.instrument_id.split(":", 1)[1]

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "isin": self.isin,
            "ex_date": self.ex_date.isoformat(),
            "record_date": None if self.record_date is None else self.record_date.isoformat(),
            "amount": float(self.amount),
            "component_count": len(self.components),
            "components": [component.to_dict() for component in self.components],
            "source": self.source,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
            "verified": self.verified,
            "announcement_reference": self.announcement_reference,
        }


def parse_dividend_amount(subject: str) -> float:
    """Parse the per-share amount from an official dividend subject."""
    text = str(subject).strip()
    if not text:
        raise InvalidDividendError("dividend subject is empty")
    lowered = text.lower()
    if "dividend" not in lowered:
        raise InvalidDividendError("subject is not a dividend")
    if "distribution" in lowered or "per unit" in lowered:
        raise InvalidDividendError("distribution/unit subject is not an equity dividend")
    match = _AMOUNT.search(text)
    if match is None:
        raise InvalidDividendError(f"cannot parse dividend amount from {subject!r}")
    amount = float(match.group(1).replace(",", ""))
    if not math.isfinite(amount) or amount <= 0.0:
        raise InvalidDividendError("dividend amount must be finite and positive")
    return amount


def aggregate_dividend_records(
    records: Sequence[DividendRecord],
) -> list[DividendAggregate]:
    """Deduplicate imports and combine official components on one ex-date.

    Identical rows are imported once.  Distinct components from the same
    official source (for example an ordinary and a special dividend with the
    same ex-date) are summed.  Different sources with different amounts are a
    conflict and are refused.
    """
    grouped: dict[tuple[str, date], list[DividendRecord]] = defaultdict(list)
    for record in records:
        grouped[(record.instrument_id, record.ex_date)].append(record)
    aggregates: list[DividendAggregate] = []
    for (instrument_id, ex_date), rows in sorted(grouped.items()):
        unique: dict[tuple[float, str, str], DividendRecord] = {}
        for row in rows:
            unique[(float(row.amount), row.subject, row.source)] = row
        components = list(unique.values())
        sources = {component.source for component in components}
        if len(sources) > 1:
            amounts = {round(float(component.amount), 8) for component in components}
            if len(amounts) > 1:
                raise ConflictingDividendError(
                    f"conflicting dividend records for {instrument_id} {ex_date.isoformat()}"
                )
        total = sum(float(component.amount) for component in components)
        first = components[0]
        aggregates.append(
            DividendAggregate(
                instrument_id=instrument_id,
                exchange=first.exchange,
                ex_date=ex_date,
                amount=total,
                components=tuple(components),
                record_date=first.record_date,
                isin=first.isin,
                source=first.source,
                source_url=first.source_url,
                retrieved_at=first.retrieved_at,
                verified=all(component.verified for component in components),
                announcement_reference=first.announcement_reference,
            )
        )
    return aggregates


def build_dividend_actions(
    records: Sequence[DividendRecord],
    bars: Sequence[RawBar],
    *,
    require_price_support: bool = True,
    tolerance: float = 0.15,
) -> tuple[list[CorporateAction], dict[str, object]]:
    """Build verified dividend actions from official records and raw bars."""
    aggregates = aggregate_dividend_records(records)
    bars_by_instrument: dict[str, list[RawBar]] = defaultdict(list)
    for bar in bars:
        bars_by_instrument[bar.instrument_id].append(bar)
    for series in bars_by_instrument.values():
        series.sort(key=lambda bar: bar.session_date)
    actions: list[CorporateAction] = []
    unresolved: list[dict[str, object]] = []
    verification: list[dict[str, object]] = []
    for aggregate in aggregates:
        series = bars_by_instrument.get(aggregate.instrument_id, [])
        previous = next(
            (bar for bar in reversed(series) if bar.session_date < aggregate.ex_date),
            None,
        )
        ex_bar = next(
            (bar for bar in series if bar.session_date == aggregate.ex_date),
            None,
        )
        if previous is None or ex_bar is None:
            unresolved.append(
                {
                    **aggregate.to_dict(),
                    "reason": "missing_previous_or_ex_date_bar",
                }
            )
            continue
        try:
            action = make_cash_dividend_action(
                instrument_id=aggregate.instrument_id,
                exchange=aggregate.exchange,
                ex_date=aggregate.ex_date,
                dividend_amount=aggregate.amount,
                previous_close=float(previous.close),
                terms=(
                    f"cash dividend Rs {aggregate.amount:g} per share; "
                    "record_date="
                    f"{aggregate.record_date.isoformat() if aggregate.record_date else 'unknown'}"
                ),
                source=aggregate.source,
                verified=aggregate.verified,
                announcement_reference=aggregate.announcement_reference,
            )
        except InvalidCorporateActionError as exc:
            unresolved.append({**aggregate.to_dict(), "reason": str(exc)})
            continue
        check = verify_action_against_prices(action, series, tolerance=tolerance)
        verification.append(
            {
                "action": action.to_dict(),
                "aggregate": aggregate.to_dict(),
                "price_check": check,
            }
        )
        if require_price_support and not bool(check.get("supported")):
            unresolved.append(
                {
                    **aggregate.to_dict(),
                    "reason": "official price gap does not support the dividend",
                    "price_check": check,
                }
            )
            continue
        actions.append(action)
    report: dict[str, object] = {
        "records": len(records),
        "aggregates": len(aggregates),
        "actions": len(actions),
        "unresolved": unresolved,
        "verification": verification,
        "instruments_with_actions": len({action.instrument_id for action in actions}),
        "instruments_expected": len({bar.instrument_id for bar in bars}),
        "coverage": (
            len({action.instrument_id for action in actions})
            / len({bar.instrument_id for bar in bars})
            if bars
            else 0.0
        ),
        "policy": (
            "Only official exchange dividend records are used. Amounts are per share. "
            "The factor is previous_close/(previous_close-dividend); volume is unchanged."
        ),
    }
    return actions, report


__all__ = [
    "ConflictingDividendError",
    "DividendAggregate",
    "DividendError",
    "DividendRecord",
    "InvalidDividendError",
    "aggregate_dividend_records",
    "build_dividend_actions",
    "parse_dividend_amount",
]

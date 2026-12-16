"""Verified corporate-action adjustment for historical OHLCV bars.

Conventions
-----------
* Raw exchange bars stay untouched; adjusted values are carried on a separate
  :class:`AdjustedBar` and the raw bar is retained on ``AdjustedBar.raw``.
* Adjustment is backward: every bar strictly before an action's ex-date has
  prices divided by the verified price factor and volume multiplied by the
  same factor.  Bars on or after the ex-date are unchanged.
* Only verified actions are ever applied.  A missing, non-finite, non-positive
  or no-op factor is rejected.  Unverified actions raise unless the caller
  explicitly opts out, and even then they are never applied.
* Conflicting or duplicate action records for the same instrument, ex-date and
  action type are rejected rather than silently collapsing.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


class CorporateActionError(ValueError):
    """Base error for corporate-action integrity failures."""


class InvalidCorporateActionError(CorporateActionError):
    """Missing, invalid or no-op adjustment factor."""


class DuplicateCorporateActionError(CorporateActionError):
    """The same action was supplied more than once."""


class ConflictingCorporateActionError(CorporateActionError):
    """Two records describe the same action with different terms."""


class UnverifiedCorporateActionError(CorporateActionError):
    """An unverified adjustment would have been applied to historical bars."""


class InvalidBarError(ValueError):
    """A bar violates OHLCV integrity."""


@dataclass(frozen=True, slots=True)
class CorporateAction:
    """One verified or candidate corporate action."""

    instrument_id: str
    exchange: str
    action_type: str
    ex_date: date
    price_factor: float
    terms: str
    source: str
    verified: bool = False
    announcement_reference: str = ""
    volume_factor: float | None = None

    def __post_init__(self) -> None:
        if ":" not in self.instrument_id:
            raise InvalidCorporateActionError("instrument_id must be <exchange>:<symbol>")
        prefix = self.instrument_id.split(":", 1)[0]
        if prefix != self.exchange:
            raise InvalidCorporateActionError(
                f"instrument {self.instrument_id} does not belong to {self.exchange}"
            )
        if not isinstance(self.action_type, str) or not self.action_type.strip():
            raise InvalidCorporateActionError("action_type must be non-empty")
        if isinstance(self.ex_date, datetime):
            raise InvalidCorporateActionError("ex_date must be datetime.date")
        if not isinstance(self.ex_date, date):
            raise InvalidCorporateActionError("ex_date must be datetime.date")
        factor = self.price_factor
        if (
            isinstance(factor, bool)
            or not isinstance(factor, (int, float))
            or not math.isfinite(float(factor))
        ):
            raise InvalidCorporateActionError("price_factor must be finite")
        numeric = float(factor)
        if numeric <= 0.0:
            raise InvalidCorporateActionError("price_factor must be positive")
        if math.isclose(numeric, 1.0, rel_tol=0.0, abs_tol=1e-12):
            raise InvalidCorporateActionError("price_factor must not be a no-op (1.0)")
        if not self.terms.strip():
            raise InvalidCorporateActionError("terms are required for provenance")
        if not self.source.strip():
            raise InvalidCorporateActionError("source is required for provenance")
        if self.volume_factor is not None:
            volume_factor = self.volume_factor
            if (
                isinstance(volume_factor, bool)
                or not isinstance(volume_factor, (int, float))
                or not math.isfinite(float(volume_factor))
                or float(volume_factor) <= 0.0
            ):
                raise InvalidCorporateActionError("volume_factor must be finite and positive")

    @property
    def key(self) -> str:
        return f"{self.instrument_id}|{self.action_type}|{self.ex_date.isoformat()}"

    @property
    def provenance(self) -> str:
        reference = self.announcement_reference.strip() or self.source.strip()
        return (
            f"{self.action_type} {self.terms}; ex_date={self.ex_date.isoformat()}; "
            f"price_factor={float(self.price_factor):g}; source={self.source}; "
            f"ref={reference}"
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "action_type": self.action_type,
            "ex_date": self.ex_date.isoformat(),
            "price_factor": float(self.price_factor),
            "terms": self.terms,
            "source": self.source,
            "verified": self.verified,
            "announcement_reference": self.announcement_reference,
            "volume_factor": (
                None if self.volume_factor is None else float(self.volume_factor)
            ),
            "key": self.key,
        }

    @property
    def effective_volume_factor(self) -> float:
        """Volume multiplier; split/bonus defaults to the price factor."""
        return float(self.price_factor if self.volume_factor is None else self.volume_factor)


@dataclass(frozen=True, slots=True)
class RawBar:
    """Unmodified source OHLCV for one instrument and session."""

    instrument_id: str
    session_date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True, slots=True)
class AdjustedBar:
    """Adjusted OHLCV plus the exact raw bar it came from."""

    raw: RawBar
    open: float
    high: float
    low: float
    close: float
    volume: float
    factor: float
    applied_actions: tuple[str, ...]

    @property
    def instrument_id(self) -> str:
        return self.raw.instrument_id

    @property
    def session_date(self) -> date:
        return self.raw.session_date


@dataclass(frozen=True, slots=True)
class PriceJump:
    """A large open gap or close-to-close move in a price series."""

    instrument_id: str
    previous_date: date
    session_date: date
    previous_close: float
    open: float
    close: float
    open_gap: float
    close_return: float

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "previous_date": self.previous_date.isoformat(),
            "session_date": self.session_date.isoformat(),
            "previous_close": round(self.previous_close, 6),
            "open": round(self.open, 6),
            "close": round(self.close, 6),
            "open_gap": round(self.open_gap, 6),
            "close_return": round(self.close_return, 6),
        }


class PriceBar(Protocol):
    """Common shape of raw and adjusted bars for jump detection."""

    @property
    def instrument_id(self) -> str: ...

    @property
    def session_date(self) -> date: ...


def validate_action_set(actions: Sequence[CorporateAction]) -> tuple[CorporateAction, ...]:
    """Reject duplicate or conflicting action records, keeping order."""
    seen: dict[tuple[str, str, date], CorporateAction] = {}
    for action in actions:
        key = (action.instrument_id, action.action_type, action.ex_date)
        if key in seen:
            previous = seen[key]
            if (
                previous.price_factor == action.price_factor
                and previous.terms == action.terms
            ):
                raise DuplicateCorporateActionError(f"duplicate corporate action: {action.key}")
            raise ConflictingCorporateActionError(
                f"conflicting corporate actions for {action.key}"
            )
        seen[key] = action
    return tuple(actions)


def _validate_ohlcv(
    open_price: float,
    high: float,
    low: float,
    close: float,
    volume: float,
    label: str,
) -> None:
    values = (open_price, high, low, close, volume)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
        raise InvalidBarError(f"{label}: OHLCV values must be numeric")
    if any(not math.isfinite(float(value)) for value in values):
        raise InvalidBarError(f"{label}: OHLCV values must be finite")
    if min(float(open_price), float(high), float(low), float(close)) <= 0.0:
        raise InvalidBarError(f"{label}: prices must be positive")
    if float(volume) < 0.0:
        raise InvalidBarError(f"{label}: volume must be non-negative")
    if float(high) < float(low):
        raise InvalidBarError(f"{label}: high is below low")
    tolerance = 1e-6 * max(1.0, abs(float(high)))
    if float(open_price) > float(high) + tolerance or float(open_price) < float(low) - tolerance:
        raise InvalidBarError(f"{label}: open is outside the high-low range")
    if float(close) > float(high) + tolerance or float(close) < float(low) - tolerance:
        raise InvalidBarError(f"{label}: close is outside the high-low range")


def validate_raw_bar(bar: RawBar) -> None:
    """Validate one raw OHLCV bar; raise :class:`InvalidBarError` on failure."""
    _validate_ohlcv(
        bar.open,
        bar.high,
        bar.low,
        bar.close,
        bar.volume,
        f"{bar.instrument_id} {bar.session_date.isoformat()}",
    )


def _applicable(
    actions: Sequence[CorporateAction],
    instrument_id: str,
    session_date: date,
    *,
    require_verified: bool,
) -> tuple[float, float, tuple[str, ...]]:
    price_factor = 1.0
    volume_factor = 1.0
    labels: list[str] = []
    for action in actions:
        if action.instrument_id != instrument_id or session_date >= action.ex_date:
            continue
        if not action.verified:
            if require_verified:
                raise UnverifiedCorporateActionError(
                    f"unverified action would affect {instrument_id} on "
                    f"{session_date.isoformat()}: {action.key}"
                )
            continue
        price_factor *= float(action.price_factor)
        volume_factor *= action.effective_volume_factor
        labels.append(
            f"{action.action_type}@{action.ex_date.isoformat()}"
            f":factor={float(action.price_factor):g}:"
            f"{action.announcement_reference.strip() or action.source.strip()}"
        )
    return price_factor, volume_factor, tuple(labels)


def adjust_bars(
    bars: Sequence[RawBar],
    actions: Sequence[CorporateAction],
    *,
    require_verified: bool = True,
) -> list[AdjustedBar]:
    """Back-adjust split/bonus boundaries without overwriting raw bars."""
    validated = validate_action_set(actions)
    adjusted_bars: list[AdjustedBar] = []
    for bar in bars:
        validate_raw_bar(bar)
        factor, volume_factor, applied = _applicable(
            validated,
            bar.instrument_id,
            bar.session_date,
            require_verified=require_verified,
        )
        adjusted_open = float(bar.open) / factor
        adjusted_high = float(bar.high) / factor
        adjusted_low = float(bar.low) / factor
        adjusted_close = float(bar.close) / factor
        adjusted_volume = float(bar.volume) * volume_factor
        _validate_ohlcv(
            adjusted_open,
            adjusted_high,
            adjusted_low,
            adjusted_close,
            adjusted_volume,
            f"adjusted {bar.instrument_id} {bar.session_date.isoformat()}",
        )
        adjusted_bars.append(
            AdjustedBar(
                raw=bar,
                open=adjusted_open,
                high=adjusted_high,
                low=adjusted_low,
                close=adjusted_close,
                volume=adjusted_volume,
                factor=factor,
                applied_actions=applied,
            )
        )
    return adjusted_bars


def adjust_bars_as_of(
    bars: Sequence[RawBar],
    actions: Sequence[CorporateAction],
    as_of: date,
    *,
    require_verified: bool = True,
) -> list[AdjustedBar]:
    """Point-in-time adjustment using only actions effective by ``as_of``.

    Bars after ``as_of`` are excluded.  An action whose ex-date is after the
    as-of date is not applied, so a future corporate action cannot change a
    historical feature value.
    """
    if isinstance(as_of, datetime) or not isinstance(as_of, date):
        raise TypeError("as_of must be datetime.date")
    effective = [action for action in actions if action.ex_date <= as_of]
    visible = [bar for bar in bars if bar.session_date <= as_of]
    return adjust_bars(visible, effective, require_verified=require_verified)


def dividend_price_factor(previous_close: float, dividend_amount: float) -> float:
    """Backward price factor for a cash dividend.

    The factor is ``previous_close / (previous_close - dividend)``.  Prices
    before the ex-date are divided by it; volume is not adjusted.
    """
    if (
        isinstance(previous_close, bool)
        or not isinstance(previous_close, (int, float))
        or not math.isfinite(float(previous_close))
        or float(previous_close) <= 0.0
    ):
        raise InvalidCorporateActionError("previous_close must be finite and positive")
    if (
        isinstance(dividend_amount, bool)
        or not isinstance(dividend_amount, (int, float))
        or not math.isfinite(float(dividend_amount))
        or float(dividend_amount) <= 0.0
    ):
        raise InvalidCorporateActionError("dividend_amount must be finite and positive")
    if float(dividend_amount) >= float(previous_close):
        raise InvalidCorporateActionError("dividend_amount must be below previous_close")
    return float(previous_close) / (float(previous_close) - float(dividend_amount))


def make_cash_dividend_action(
    *,
    instrument_id: str,
    exchange: str,
    ex_date: date,
    dividend_amount: float,
    previous_close: float,
    terms: str,
    source: str,
    verified: bool = False,
    announcement_reference: str = "",
) -> CorporateAction:
    """Build a verified cash-dividend action with no volume adjustment."""
    factor = dividend_price_factor(previous_close, dividend_amount)
    return CorporateAction(
        instrument_id=instrument_id,
        exchange=exchange,
        action_type="cash_dividend",
        ex_date=ex_date,
        price_factor=factor,
        terms=terms,
        source=source,
        verified=verified,
        announcement_reference=announcement_reference,
        volume_factor=1.0,
    )


def cumulative_factor(
    actions: Sequence[CorporateAction],
    instrument_id: str,
    session_date: date,
) -> float:
    """Product of all verified factors whose ex-date is after ``session_date``."""
    validated = validate_action_set(actions)
    factor = 1.0
    for action in validated:
        if (
            action.instrument_id == instrument_id
            and session_date < action.ex_date
            and action.verified
        ):
            factor *= float(action.price_factor)
    return factor


def _bar_view(bar: RawBar | AdjustedBar) -> tuple[str, date, float, float, float]:
    if isinstance(bar, AdjustedBar):
        return (
            bar.raw.instrument_id,
            bar.raw.session_date,
            bar.open,
            bar.close,
            bar.raw.close,
        )
    return (
        bar.instrument_id,
        bar.session_date,
        float(bar.open),
        float(bar.close),
        float(bar.close),
    )


def detect_price_jumps(
    bars: Sequence[RawBar | AdjustedBar],
    *,
    threshold: float = 0.15,
) -> list[PriceJump]:
    """Find open gaps or close-to-close moves at or above ``threshold``."""
    if not math.isfinite(threshold) or not 0.0 < threshold < 1.0:
        raise ValueError("threshold must be within (0, 1)")
    grouped: dict[str, list[tuple[date, float, float, float]]] = {}
    for bar in bars:
        instrument_id, day, open_price, close, _raw_close = _bar_view(bar)
        grouped.setdefault(instrument_id, []).append((day, open_price, close, _raw_close))
    jumps: list[PriceJump] = []
    for instrument_id in sorted(grouped):
        series = sorted(grouped[instrument_id], key=lambda item: item[0])
        for index in range(1, len(series)):
            previous_date, _previous_open, previous_close, _ = series[index - 1]
            day, open_price, close, _ = series[index]
            if previous_close <= 0.0:
                continue
            open_gap = open_price / previous_close - 1.0
            close_return = close / previous_close - 1.0
            if abs(open_gap) >= threshold or abs(close_return) >= threshold:
                jumps.append(
                    PriceJump(
                        instrument_id=instrument_id,
                        previous_date=previous_date,
                        session_date=day,
                        previous_close=previous_close,
                        open=open_price,
                        close=close,
                        open_gap=open_gap,
                        close_return=close_return,
                    )
                )
    return jumps


def reconcile_price_jumps(
    jumps: Sequence[PriceJump],
    actions: Sequence[CorporateAction],
) -> dict[str, list[dict[str, object]]]:
    """Separate jumps explained by a verified ex-date from unexplained jumps."""
    validated = validate_action_set(actions)
    by_key = {
        (action.instrument_id, action.ex_date): action
        for action in validated
        if action.verified
    }
    explained: list[dict[str, object]] = []
    unexplained: list[dict[str, object]] = []
    for jump in jumps:
        action = by_key.get((jump.instrument_id, jump.session_date))
        expected_direction = None
        if action is not None:
            expected_direction = "down" if action.price_factor > 1.0 else "up"
        direction_matches = (
            action is not None
            and (
                (expected_direction == "down" and jump.open_gap < 0.0)
                or (expected_direction == "up" and jump.open_gap > 0.0)
            )
        )
        if action is not None and direction_matches:
            explained.append(
                {**jump.to_dict(), "action": action.to_dict()}
            )
        else:
            unexplained.append(jump.to_dict())
    return {"explained": explained, "unexplained": unexplained}


def verify_action_against_prices(
    action: CorporateAction,
    bars: Sequence[RawBar],
    *,
    tolerance: float = 0.15,
) -> dict[str, object]:
    """Compare an action's ex-date official price gap with its stated factor."""
    instrument_bars = sorted(
        (bar for bar in bars if bar.instrument_id == action.instrument_id),
        key=lambda bar: bar.session_date,
    )
    ex_index = next(
        (index for index, bar in enumerate(instrument_bars) if bar.session_date == action.ex_date),
        None,
    )
    if ex_index is None or ex_index == 0:
        return {
            "action": action.key,
            "supported": False,
            "reason": "missing ex-date or previous official bar",
        }
    previous = instrument_bars[ex_index - 1]
    current = instrument_bars[ex_index]
    open_gap = current.open / previous.close - 1.0
    close_return = current.close / previous.close - 1.0
    expected_ratio = 1.0 / float(action.price_factor)
    observed_ratio = current.open / previous.close
    direction_required = action.action_type != "cash_dividend"
    direction_matches = (
        not direction_required
        or (action.price_factor > 1.0 and open_gap < 0.0)
        or (action.price_factor < 1.0 and open_gap > 0.0)
    )
    supported = (
        math.isfinite(open_gap)
        and abs(observed_ratio - expected_ratio)
        <= tolerance * max(expected_ratio, 0.1)
        and direction_matches
    )
    return {
        "action": action.key,
        "previous_session": previous.session_date.isoformat(),
        "ex_session": current.session_date.isoformat(),
        "previous_close": previous.close,
        "open": current.open,
        "close": current.close,
        "open_gap": round(open_gap, 6),
        "close_return": round(close_return, 6),
        "expected_open_ratio": round(expected_ratio, 6),
        "observed_open_ratio": round(observed_ratio, 6),
        "tolerance": tolerance,
        "direction_required": direction_required,
        "supported": supported,
    }


__all__ = [
    "AdjustedBar",
    "ConflictingCorporateActionError",
    "CorporateAction",
    "CorporateActionError",
    "DuplicateCorporateActionError",
    "InvalidBarError",
    "InvalidCorporateActionError",
    "PriceJump",
    "RawBar",
    "UnverifiedCorporateActionError",
    "adjust_bars",
    "adjust_bars_as_of",
    "cumulative_factor",
    "dividend_price_factor",
    "make_cash_dividend_action",
    "detect_price_jumps",
    "reconcile_price_jumps",
    "validate_action_set",
    "validate_raw_bar",
    "verify_action_against_prices",
]

"""Deterministic one-close-per-session policy for daily bars.

The store's unique key includes the provider, so two providers can hold the
same instrument/session without a database conflict.  A daily SMA window must
still see exactly one close per exchange session.  The policy here is:

* a session is the bar's *local* trading date, derived from its recorded
  ``source_timezone`` (never from the raw UTC stamp);
* an official exchange bhavcopy row wins over a quote provider;
* otherwise the provider name, then the bar id, decides — never row order;
* conflicting values are left in the store and reported; this helper only
  chooses which one a consumer reads.

Provider prices are decimal strings, but quote providers often carry more
floating-point noise than the exchange's two-decimal close.  Equality for
diagnostics is therefore normalised to one paisa, while the original values
remain untouched.  A duplicate is idempotent only when that normalised OHLC
matches; a different value is a conflict, not a duplicate.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

#: Official end-of-day exchange files, most authoritative first.
OFFICIAL_DAILY_PROVIDERS: tuple[str, ...] = ("bse_bhavcopy", "nse_bhavcopy")

#: Append-only audit record kind for a reviewed cross-provider conflict.
CONFLICT_REVIEW_RECORD_KIND = "daily_bar_conflict_review"

#: Resolution marker: the official bhavcopy row is the authoritative value.
OFFICIAL_AUTHORITATIVE_RESOLUTION = "official_authoritative"

#: Prices are compared at one paisa.  A sub-paisa quote-provider artefact is
#: not a different close; a real disagreement is.
_PRICE_TOLERANCE = Decimal("0.005")
_PRICE_FIELDS = ("open", "high", "low", "close")


def _value(bar: Any, name: str, default: Any = None) -> Any:
    if isinstance(bar, Mapping):
        return bar.get(name, default)
    return getattr(bar, name, default)


def _decimal(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _as_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else None
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def bar_session_date(bar: Any) -> date | None:
    """The exchange-local session date of one bar, or ``None`` if unknown."""

    observed = _as_datetime(_value(bar, "observed_at"))
    if observed is None:
        return None
    zone_name = str(_value(bar, "source_timezone", "") or "UTC")
    try:
        zone = ZoneInfo(zone_name)
    except Exception:  # noqa: BLE001 - an unknown zone is read as UTC
        zone = ZoneInfo("UTC")
    return observed.astimezone(zone).date()


def daily_bar_identity(bar: Any) -> str | None:
    """The deterministic session identity: instrument, interval and session.

    It deliberately excludes the provider.  Provider provenance stays on the
    row, while two providers describing the same instrument/session share this
    identity and can be compared or deduplicated.
    """

    session = bar_session_date(bar)
    instrument = str(_value(bar, "instrument_id", "") or "").strip()
    interval = _value(bar, "interval", "")
    interval_text = getattr(interval, "value", str(interval or "")).strip()
    if session is None or not instrument or not interval_text:
        return None
    return f"{instrument}|{interval_text}|{session.isoformat()}"


def bar_values_match(left: Any, right: Any) -> bool:
    """True when two bars describe the same normalised OHLC session.

    A caller that supplies only a close (older test fixtures and diagnostics)
    is compared on that close.  Otherwise all four OHLC fields must be present
    and agree within one paisa.  Provider timestamps are intentionally ignored:
    a Yahoo bar-start and the official close are the same session.
    """

    left_prices = {name: _decimal(_value(left, name)) for name in _PRICE_FIELDS}
    right_prices = {name: _decimal(_value(right, name)) for name in _PRICE_FIELDS}
    present_left = [name for name, value in left_prices.items() if value is not None]
    present_right = [name for name, value in right_prices.items() if value is not None]
    if not present_left and not present_right:
        return False
    if not present_left or not present_right:
        return False
    if set(present_left) != set(present_right):
        return False
    if len(present_left) == 1:
        # A close-only bar is still a real identity for callers that do not
        # carry OHLC; the complete-bar path always compares all four.
        name = present_left[0]
        return _same_price(left_prices[name], right_prices[name])
    if len(present_left) != len(_PRICE_FIELDS):
        return False
    return all(
        _same_price(left_prices[name], right_prices[name])
        for name in _PRICE_FIELDS
    )


def _same_price(left: Decimal | None, right: Decimal | None) -> bool:
    if left is None or right is None:
        return False
    return abs(left - right) <= _PRICE_TOLERANCE


def _rank(bar: Any) -> tuple[int, str, str]:
    provider = str(_value(bar, "provider", "") or "").lower()
    if provider in OFFICIAL_DAILY_PROVIDERS:
        return (OFFICIAL_DAILY_PROVIDERS.index(provider), provider, "")
    return (len(OFFICIAL_DAILY_PROVIDERS), provider, str(_value(bar, "bar_id", "") or ""))


def _epoch(bar: Any) -> float:
    observed = _as_datetime(_value(bar, "observed_at"))
    return observed.timestamp() if observed is not None else float("-inf")


def one_close_per_session(bars: Iterable[Any]) -> list[Any]:
    """One effective daily bar per session, chronological, deterministic."""

    chosen: dict[date, Any] = {}
    for bar in bars:
        day = bar_session_date(bar)
        if day is None:
            continue
        current = chosen.get(day)
        if current is None or _rank(bar) < _rank(current):
            chosen[day] = bar
    return sorted(chosen.values(), key=_epoch)


@dataclass(frozen=True, slots=True)
class SessionDiagnostics:
    """Separate duplicate and conflict facts for one set of daily bars."""

    identical_cross_provider: tuple[str, ...] = ()
    conflicting: tuple[str, ...] = ()
    same_provider: tuple[str, ...] = ()

    @property
    def duplicate_sessions(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    *self.identical_cross_provider,
                    *self.conflicting,
                    *self.same_provider,
                }
            )
        )

    @property
    def has_conflict(self) -> bool:
        return bool(self.conflicting or self.same_provider)

    def to_dict(self) -> dict[str, list[str]]:
        return {
            "duplicate_sessions": list(self.duplicate_sessions),
            "identical_cross_provider_sessions": list(self.identical_cross_provider),
            "conflicting_sessions": list(self.conflicting),
            "same_provider_duplicate_sessions": list(self.same_provider),
        }


def daily_bar_diagnostics(bars: Iterable[Any]) -> SessionDiagnostics:
    """Classify every multi-row session without changing the stored rows."""

    grouped: dict[date, list[Any]] = {}
    for bar in bars:
        day = bar_session_date(bar)
        if day is None:
            continue
        grouped.setdefault(day, []).append(bar)
    identical: list[str] = []
    conflicting: list[str] = []
    same_provider: list[str] = []
    for day, group in grouped.items():
        if len(group) < 2:
            continue
        providers = {str(_value(bar, "provider", "") or "") for bar in group}
        key = day.isoformat()
        if len(providers) == 1:
            # A same-provider duplicate with the same normalized values is
            # still a duplicate row; with different values it is a conflict.
            if all(
                bar_values_match(group[0], other) for other in group[1:]
            ):
                same_provider.append(key)
            else:
                conflicting.append(key)
            continue
        if all(bar_values_match(group[0], other) for other in group[1:]):
            identical.append(key)
        else:
            conflicting.append(key)
    return SessionDiagnostics(
        identical_cross_provider=tuple(identical),
        conflicting=tuple(conflicting),
        same_provider=tuple(same_provider),
    )


__all__ = [
    "CONFLICT_REVIEW_RECORD_KIND",
    "OFFICIAL_AUTHORITATIVE_RESOLUTION",
    "OFFICIAL_DAILY_PROVIDERS",
    "SessionDiagnostics",
    "bar_session_date",
    "bar_values_match",
    "daily_bar_diagnostics",
    "daily_bar_identity",
    "one_close_per_session",
]

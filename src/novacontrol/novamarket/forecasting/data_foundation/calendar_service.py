"""Verified NSE/BSE equity calendar and historical session-completeness service.

Sources (retrieved 2026-12-15):

* NSE 2025 capital-market holidays: NSE circular NSE/CMTR/65587 (Circular
  170/2024).
* NSE 2026 capital-market holidays: NSE circular NSE/CMTR/71775 (Circular
  172/2025) plus addendum NSE/CMTR/72260 (Circular 07/2026) adding the
  15-January-2026 municipal-election closure.
* BSE 2025 and 2026 equity holiday lists: BSE published holiday lists; they
  match the NSE equity list for the 2025-10-29..2026-12-09 window.
* Special sessions: NSE circular NSE/CMTR/76941 and BSE notice 20261019-9 for
  the 2026-11-08 Diwali Muhurat session (Sunday, 14:20-15:30 IST); the
  2025-10-21 Muhurat session is before the data window and is retained for
  calendar completeness.

Every date in 2025-10-29..2026-12-09 was additionally cross-checked against the
official NSE and BSE bhavcopy files: the file is a session only when its own
``DATE1``/``TradDt`` equals the requested date.  Holidays old archives answer
with a previous session's file, so HTTP success alone is never accepted as
proof of a session.

Session dates are exchange-local (Asia/Kolkata) dates.  Coverage is explicit:
outside 2025-2026 this calendar refuses to answer instead of extrapolating.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

INDIA_TIMEZONE = "Asia/Kolkata"
EXCHANGE_TIMEZONES: dict[str, str] = {"XNSE": "Asia/Kolkata", "XBOM": "Asia/Kolkata"}
COVERED_YEARS: frozenset[int] = frozenset({2025, 2026})
CALENDAR_START = date(2025, 1, 1)
CALENDAR_END = date(2026, 12, 31)


class CalendarError(ValueError):
    """Base error for calendar refusals."""


class UnknownExchangeError(CalendarError):
    """The exchange has no verified Phase 6 calendar mapping."""


class CalendarCoverageError(CalendarError):
    """The requested date is outside the verified 2025-2026 coverage."""


class UnknownSessionError(CalendarError):
    """A session-dependent operation was given a non-session date."""


HOLIDAYS: dict[int, dict[date, str]] = {
    2025: {
        date(2025, 2, 26): "Mahashivratri",
        date(2025, 3, 14): "Holi",
        date(2025, 3, 31): "Id-Ul-Fitr",
        date(2025, 4, 10): "Shri Mahavir Jayanti",
        date(2025, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
        date(2025, 4, 18): "Good Friday",
        date(2025, 5, 1): "Maharashtra Day",
        date(2025, 8, 15): "Independence Day",
        date(2025, 8, 27): "Ganesh Chaturthi",
        date(2025, 10, 2): "Mahatma Gandhi Jayanti",
        date(2025, 10, 21): "Diwali Laxmi Pujan",
        date(2025, 10, 22): "Diwali-Balipratipada",
        date(2025, 11, 5): "Prakash Gurpurb Sri Guru Nanak Dev",
        date(2025, 12, 25): "Christmas",
    },
    2026: {
        date(2026, 1, 15): "Municipal Corporation Election - Maharashtra",
        date(2026, 1, 26): "Republic Day",
        date(2026, 3, 3): "Holi",
        date(2026, 3, 26): "Shri Ram Navami",
        date(2026, 3, 31): "Shri Mahavir Jayanti",
        date(2026, 4, 3): "Good Friday",
        date(2026, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
        date(2026, 5, 1): "Maharashtra Day",
        date(2026, 5, 28): "Bakri Id",
        date(2026, 6, 26): "Muharram",
        date(2026, 9, 14): "Ganesh Chaturthi",
        date(2026, 10, 2): "Mahatma Gandhi Jayanti",
        date(2026, 10, 20): "Dussehra",
        date(2026, 11, 10): "Diwali-Balipratipada",
        date(2026, 11, 24): "Prakash Gurpurb Sri Guru Nanak Dev",
        date(2026, 12, 25): "Christmas",
    },
}

#: Sessions that trade even though the day is a weekend or a listed holiday.
SPECIAL_SESSIONS: dict[date, str] = {
    date(2025, 10, 21): "Diwali Muhurat trading (evening; before Phase 6 data window)",
    date(2026, 11, 8): "Diwali Muhurat trading (Sunday special session, 14:20-15:30 IST)",
}

SPECIAL_SESSION_HOURS: dict[date, tuple[time, time]] = {
    date(2025, 10, 21): (time(18, 0), time(19, 0)),
    date(2026, 11, 8): (time(14, 20), time(15, 30)),
}

REGULAR_SESSION_HOURS: tuple[time, time] = (time(9, 15), time(15, 30))

CALENDAR_SOURCES: tuple[str, ...] = (
    "NSE circular NSE/CMTR/65587 (Circular 170/2024): 2025 capital-market holidays",
    "NSE circular NSE/CMTR/71775 (Circular 172/2025): 2026 capital-market holidays",
    "NSE addendum NSE/CMTR/72260 (Circular 07/2026): 15-Jan-2026 closure",
    "NSE circular NSE/CMTR/76941 and BSE notice 20261019-9: 08-Nov-2026 Muhurat session",
    "BSE 2025 and 2026 published equity holiday lists",
    "Official NSE and BSE bhavcopy DATE1/TradDt cross-check for every session",
)


class Exchange(StrEnum):
    """Canonical exchange identity."""

    NSE = "XNSE"
    BSE = "XBOM"


def normalize_exchange(exchange: str) -> str:
    """Map MIC and common venue aliases to ``XNSE``/``XBOM``."""
    token = exchange.strip().upper()
    aliases = {
        "XNSE": "XNSE",
        "NSE": "XNSE",
        "NSI": "XNSE",
        "XBOM": "XBOM",
        "BSE": "XBOM",
    }
    if token not in aliases:
        raise UnknownExchangeError(f"no verified calendar for exchange {exchange!r}")
    return aliases[token]


def exchange_for_instrument(instrument_id: str) -> str:
    """Return the venue encoded in ``<exchange>:<symbol>``, refusing unknowns."""
    if ":" not in instrument_id:
        raise UnknownExchangeError(f"instrument id {instrument_id!r} has no exchange prefix")
    prefix = instrument_id.split(":", 1)[0]
    return normalize_exchange(prefix)


def _require_coverage(day: date) -> None:
    if isinstance(day, datetime) or not isinstance(day, date):
        raise TypeError("calendar operations require datetime.date values")
    if day.year not in COVERED_YEARS or day < CALENDAR_START or day > CALENDAR_END:
        raise CalendarCoverageError(
            f"{day.isoformat()} is outside the verified 2025-2026 NSE/BSE coverage"
        )


def is_holiday(exchange: str, day: date) -> bool:
    """True when the venue's official holiday list closes the day."""
    normalize_exchange(exchange)
    _require_coverage(day)
    return day in HOLIDAYS.get(day.year, {})


def holiday_name(exchange: str, day: date) -> str:
    """Official holiday description, or an empty string on a non-holiday."""
    normalize_exchange(exchange)
    _require_coverage(day)
    return HOLIDAYS.get(day.year, {}).get(day, "")


def is_special_session(day: date) -> bool:
    """True for a verified Muhurat/special session."""
    if isinstance(day, datetime) or not isinstance(day, date):
        raise TypeError("calendar operations require datetime.date values")
    return day in SPECIAL_SESSIONS


def is_session(exchange: str, day: date) -> bool:
    """True only when the verified calendar says the venue trades."""
    normalize_exchange(exchange)
    _require_coverage(day)
    if day in SPECIAL_SESSIONS:
        return True
    if day.weekday() >= 5:
        return False
    return day not in HOLIDAYS.get(day.year, {})


def session_hours(day: date) -> tuple[time, time]:
    """Exchange-local open/close hours for a verified session."""
    _require_coverage(day)
    if not is_session("XNSE", day):
        raise UnknownSessionError(f"{day.isoformat()} is not a verified NSE/BSE session")
    return SPECIAL_SESSION_HOURS.get(day, REGULAR_SESSION_HOURS)


def sessions_between(start: date, end: date, exchange: str) -> list[date]:
    """Verified sessions in ``[start, end]`` inclusive, ascending."""
    normalize_exchange(exchange)
    _require_coverage(start)
    _require_coverage(end)
    if end < start:
        return []
    result: list[date] = []
    current = start
    while current <= end:
        if is_session(exchange, current):
            result.append(current)
        current += timedelta(days=1)
    return result


def next_session(day: date, exchange: str, count: int = 1) -> date:
    """The ``count``-th verified session strictly after ``day``."""
    normalize_exchange(exchange)
    _require_coverage(day)
    if count < 1:
        raise ValueError("count must be at least 1")
    current = day
    found = 0
    while True:
        current += timedelta(days=1)
        _require_coverage(current)
        if is_session(exchange, current):
            found += 1
            if found == count:
                return current


def previous_session(day: date, exchange: str, count: int = 1) -> date:
    """The ``count``-th verified session strictly before ``day``."""
    normalize_exchange(exchange)
    _require_coverage(day)
    if count < 1:
        raise ValueError("count must be at least 1")
    current = day
    found = 0
    while True:
        current -= timedelta(days=1)
        _require_coverage(current)
        if is_session(exchange, current):
            found += 1
            if found == count:
                return current


def shift_sessions(day: date, offset: int, exchange: str) -> date:
    """Shift a verified session by ``offset`` sessions (positive = forward)."""
    normalize_exchange(exchange)
    _require_coverage(day)
    if not is_session(exchange, day):
        raise UnknownSessionError(f"{day.isoformat()} is not a verified session")
    if offset == 0:
        return day
    if offset > 0:
        return next_session(day, exchange, offset)
    return previous_session(day, exchange, -offset)


def session_lag(origin: date, target: date, exchange: str) -> int:
    """Signed number of verified sessions from ``origin`` to ``target``."""
    normalize_exchange(exchange)
    _require_coverage(origin)
    _require_coverage(target)
    if not is_session(exchange, origin):
        raise UnknownSessionError(f"{origin.isoformat()} is not a verified session")
    if not is_session(exchange, target):
        raise UnknownSessionError(f"{target.isoformat()} is not a verified session")
    if origin == target:
        return 0
    if target > origin:
        lag = 0
        current = origin
        while current < target:
            current = next_session(current, exchange)
            lag += 1
            if lag > 800:
                raise CalendarError("session lag exceeded the safety bound")
        return lag
    lag = 0
    current = origin
    while current > target:
        current = previous_session(current, exchange)
        lag -= 1
        if lag < -800:
            raise CalendarError("session lag exceeded the safety bound")
    return lag


def local_session_date(moment: datetime, exchange: str) -> date:
    """Exchange-local date of a timezone-aware timestamp."""
    normalized = normalize_exchange(exchange)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return moment.astimezone(ZoneInfo(EXCHANGE_TIMEZONES[normalized])).date()


@dataclass(frozen=True, slots=True)
class SessionCompleteness:
    """Completeness and integrity of one instrument's session series."""

    exchange: str
    start: date
    end: date
    expected_sessions: tuple[date, ...]
    observed_sessions: tuple[date, ...]
    missing_sessions: tuple[date, ...]
    unexpected_sessions: tuple[date, ...]
    weekend_sessions: tuple[date, ...]
    holiday_sessions: tuple[date, ...]
    duplicate_sessions: tuple[date, ...]
    latest_session_present: bool
    coverage_ratio: float
    is_complete: bool
    instrument_id: str | None = None
    calendar_mapping_error: str | None = None

    def to_dict(self) -> dict[str, object]:
        def iso(values: tuple[date, ...]) -> list[str]:
            return [value.isoformat() for value in values]

        return {
            "exchange": self.exchange,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "expected_session_count": len(self.expected_sessions),
            "observed_session_count": len(self.observed_sessions),
            "missing_sessions": iso(self.missing_sessions),
            "unexpected_sessions": iso(self.unexpected_sessions),
            "weekend_sessions": iso(self.weekend_sessions),
            "holiday_sessions": iso(self.holiday_sessions),
            "duplicate_sessions": iso(self.duplicate_sessions),
            "latest_session_present": self.latest_session_present,
            "coverage_ratio": round(self.coverage_ratio, 6),
            "is_complete": self.is_complete,
            "instrument_id": self.instrument_id,
            "calendar_mapping_error": self.calendar_mapping_error,
        }


def audit_session_completeness(
    exchange: str,
    observed: Iterable[date],
    start: date,
    end: date,
    *,
    instrument_id: str | None = None,
) -> SessionCompleteness:
    """Compare observed session dates with every expected session in a range.

    Completeness requires no missing sessions, no duplicate dates and no
    out-of-calendar dates.  The latest session being present is reported
    separately and is never sufficient on its own.
    """
    normalized = normalize_exchange(exchange)
    if isinstance(start, datetime) or isinstance(end, datetime):
        raise TypeError("audit dates must be datetime.date values")
    if end < start:
        raise ValueError("end must be on or after start")
    expected = sessions_between(start, end, normalized)
    observed_list = list(observed)
    if any(isinstance(value, datetime) or not isinstance(value, date) for value in observed_list):
        raise TypeError("observed sessions must be datetime.date values")
    counts = Counter(observed_list)
    observed_set = set(observed_list)
    expected_set = set(expected)
    missing = tuple(sorted(expected_set - observed_set))
    unexpected = tuple(sorted(observed_set - expected_set))
    duplicates = tuple(sorted(day for day, count in counts.items() if count > 1))
    weekend = tuple(
        sorted(
            day
            for day in unexpected
            if day.weekday() >= 5 and day not in SPECIAL_SESSIONS
        )
    )
    holiday = tuple(
        sorted(
            day
            for day in unexpected
            if day.year in HOLIDAYS
            and day in HOLIDAYS[day.year]
            and day not in SPECIAL_SESSIONS
        )
    )
    present_expected = expected_set & observed_set
    latest_present = bool(expected) and expected[-1] in observed_set
    coverage_ratio = len(present_expected) / len(expected) if expected else 1.0
    is_complete = not missing and not unexpected and not duplicates
    return SessionCompleteness(
        exchange=normalized,
        start=start,
        end=end,
        expected_sessions=tuple(expected),
        observed_sessions=tuple(sorted(present_expected)),
        missing_sessions=missing,
        unexpected_sessions=unexpected,
        weekend_sessions=weekend,
        holiday_sessions=holiday,
        duplicate_sessions=duplicates,
        latest_session_present=latest_present,
        coverage_ratio=coverage_ratio,
        is_complete=is_complete,
        instrument_id=instrument_id,
    )


def audit_instrument_calendar(
    instrument_id: str,
    observed: Iterable[date],
    start: date,
    end: date,
    *,
    expected_exchange: str | None = None,
) -> SessionCompleteness:
    """Audit one instrument and flag an incorrect instrument-calendar mapping."""
    derived = exchange_for_instrument(instrument_id)
    mapping_error: str | None = None
    if expected_exchange is not None:
        declared = normalize_exchange(expected_exchange)
        if declared != derived:
            mapping_error = (
                f"{instrument_id} belongs to {derived} but was checked against {declared}"
            )
    completeness = audit_session_completeness(
        derived, observed, start, end, instrument_id=instrument_id
    )
    if mapping_error is not None:
        completeness = replace(
            completeness,
            is_complete=False,
            calendar_mapping_error=mapping_error,
        )
    return completeness


def calendar_metadata() -> dict[str, Any]:
    """Serializable summary of the verified calendar and its provenance."""
    return {
        "coverage_years": sorted(COVERED_YEARS),
        "calendar_start": CALENDAR_START.isoformat(),
        "calendar_end": CALENDAR_END.isoformat(),
        "exchange_timezones": dict(EXCHANGE_TIMEZONES),
        "holidays": {
            str(year): {
                day.isoformat(): name for day, name in sorted(rows.items())
            }
            for year, rows in HOLIDAYS.items()
        },
        "special_sessions": {
            day.isoformat(): description for day, description in SPECIAL_SESSIONS.items()
        },
        "regular_session_hours_ist": [item.strftime("%H:%M") for item in REGULAR_SESSION_HOURS],
        "sources": list(CALENDAR_SOURCES),
    }


__all__ = [
    "CALENDAR_END",
    "CALENDAR_SOURCES",
    "CALENDAR_START",
    "COVERED_YEARS",
    "EXCHANGE_TIMEZONES",
    "HOLIDAYS",
    "INDIA_TIMEZONE",
    "REGULAR_SESSION_HOURS",
    "SPECIAL_SESSIONS",
    "SPECIAL_SESSION_HOURS",
    "CalendarCoverageError",
    "CalendarError",
    "Exchange",
    "SessionCompleteness",
    "UnknownExchangeError",
    "UnknownSessionError",
    "audit_instrument_calendar",
    "audit_session_completeness",
    "calendar_metadata",
    "exchange_for_instrument",
    "holiday_name",
    "is_holiday",
    "is_session",
    "is_special_session",
    "local_session_date",
    "next_session",
    "normalize_exchange",
    "previous_session",
    "session_hours",
    "session_lag",
    "sessions_between",
    "shift_sessions",
]

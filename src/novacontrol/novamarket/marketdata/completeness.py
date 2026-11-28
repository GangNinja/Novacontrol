"""Completed daily-bar completeness against the verified exchange calendar.

Price freshness and bar completeness are different facts.  A live quote can be
seconds old while the daily series is missing the exchange's last completed
session.  This module answers only the second question, with an explicit typed
result, and never guesses when the calendar or a timestamp is unverified.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.marketdata.calendar import (
    ExchangeCalendar,
    SessionState,
    calendar_for,
)


class BarCompletenessStatus(StrEnum):
    """Why a daily-bar series is or is not current."""

    COMPLETE = "complete"
    NO_BARS = "no_bars"
    MISSING_SESSION = "missing_session"
    INCOMPLETE_CURRENT_CANDLE = "incomplete_current_candle"
    FUTURE_SESSION = "future_session"
    DUPLICATE_SESSION = "duplicate_session"
    INVALID_TIMESTAMP = "invalid_timestamp"
    UNVERIFIED_EXCHANGE = "unverified_exchange"
    UNVERIFIED_CALENDAR = "unverified_calendar"
    UNKNOWN_EXCHANGE_STATE = "unknown_exchange_state"
    NO_COMPLETED_SESSION = "no_completed_session"


@dataclass(frozen=True, slots=True)
class DailyBarCompleteness:
    """An auditable verdict on the newest completed daily bar."""

    exchange: str
    status: BarCompletenessStatus
    expected_session: date | None
    newest_bar_session: date | None
    bar_count: int
    session_state: str
    calendar_verified: bool
    reasons: tuple[str, ...]

    @property
    def usable(self) -> bool:
        """Only a complete, calendar-verified series may inform a decision."""

        return self.status is BarCompletenessStatus.COMPLETE

    @classmethod
    def unverified(cls, *, exchange: str, reason: str) -> DailyBarCompleteness:
        """A fail-closed verdict when the instrument/series cannot be read."""

        return cls(
            exchange=exchange,
            status=BarCompletenessStatus.UNVERIFIED_EXCHANGE,
            expected_session=None,
            newest_bar_session=None,
            bar_count=0,
            session_state=SessionState.UNKNOWN.value,
            calendar_verified=False,
            reasons=(reason,),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "status": self.status.value,
            "usable": self.usable,
            "expected_session": (
                self.expected_session.isoformat() if self.expected_session else ""
            ),
            "newest_bar_session": (
                self.newest_bar_session.isoformat() if self.newest_bar_session else ""
            ),
            "bar_count": self.bar_count,
            "session_state": self.session_state,
            "calendar_verified": self.calendar_verified,
            "reasons": list(self.reasons),
        }


def _verdict(
    *,
    exchange: str,
    status: BarCompletenessStatus,
    expected: date | None = None,
    newest: date | None = None,
    bar_count: int = 0,
    state: SessionState | str = SessionState.UNKNOWN,
    verified: bool = False,
    reasons: Sequence[str] = (),
) -> DailyBarCompleteness:
    return DailyBarCompleteness(
        exchange=exchange,
        status=status,
        expected_session=expected,
        newest_bar_session=newest,
        bar_count=bar_count,
        session_state=getattr(state, "value", str(state)),
        calendar_verified=verified,
        reasons=tuple(reasons),
    )


def assess_daily_bar_completeness(
    instrument: Any,
    bar_sessions: Sequence[datetime],
    *,
    now: datetime,
    calendar: ExchangeCalendar | None = None,
) -> DailyBarCompleteness:
    """Compare the newest daily bar with the exchange's last completed session.

    ``bar_sessions`` must be the caller's already deduplicated completed-bar
    timestamps (one per session).  A duplicate local session date is still
    reported rather than silently collapsed, because that indicates a caller
    passed an unresolved series.

    Weekend and holiday closure are *not* missing data: ``last_completed_session``
    skips them, so a series ending at the prior real session is complete.
    A current-session partial candle is rejected, and a live quote plays no part
    in this verdict.
    """

    exchange = str(getattr(instrument, "exchange", "") or "unknown").upper()

    if not isinstance(now, datetime) or now.tzinfo is None:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.INVALID_TIMESTAMP,
            reasons=("now must be a timezone-aware datetime",),
        )

    resolved = calendar or calendar_for(instrument)
    if resolved is None:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.UNVERIFIED_EXCHANGE,
            reasons=(f"no verified session calendar exists for {exchange}",),
        )

    local_now = resolved.local(now)
    state = resolved.state(now)
    verified = resolved.coverage(now)
    if not verified:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.UNVERIFIED_CALENDAR,
            state=state,
            reasons=(
                f"holiday coverage for {local_now.year} is not verified for {exchange}",
            ),
        )
    if state is SessionState.UNKNOWN:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.UNKNOWN_EXCHANGE_STATE,
            state=state,
            verified=verified,
            reasons=(f"the {exchange} session state is unknown",),
        )

    expected = resolved.last_completed_session(now)
    if expected is None:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.NO_COMPLETED_SESSION,
            state=state,
            verified=verified,
            reasons=(f"no completed {exchange} session could be determined",),
        )

    if not bar_sessions:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.NO_BARS,
            expected=expected,
            state=state,
            verified=verified,
            reasons=(
                f"no completed daily bars are available; expected {expected.isoformat()}",
            ),
        )

    sessions: list[date] = []
    for value in bar_sessions:
        if not isinstance(value, datetime) or value.tzinfo is None:
            return _verdict(
                exchange=exchange,
                status=BarCompletenessStatus.INVALID_TIMESTAMP,
                expected=expected,
                state=state,
                verified=verified,
                bar_count=len(bar_sessions),
                reasons=("a daily bar timestamp is naive or not a datetime",),
            )
        sessions.append(resolved.local(value).date())

    if len(sessions) != len(set(sessions)):
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.DUPLICATE_SESSION,
            expected=expected,
            newest=max(sessions),
            state=state,
            verified=verified,
            bar_count=len(sessions),
            reasons=(
                f"more than one daily bar maps to the same {exchange} session",
            ),
        )

    newest = max(sessions)
    if newest > expected:
        if newest == local_now.date() and state in (
            SessionState.OPEN,
            SessionState.PRE_OPEN,
        ):
            return _verdict(
                exchange=exchange,
                status=BarCompletenessStatus.INCOMPLETE_CURRENT_CANDLE,
                expected=expected,
                newest=newest,
                state=state,
                verified=verified,
                bar_count=len(sessions),
                reasons=(
                    "the current session is still open and the newest daily bar "
                    "is an incomplete candle",
                ),
            )
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.FUTURE_SESSION,
            expected=expected,
            newest=newest,
            state=state,
            verified=verified,
            bar_count=len(sessions),
            reasons=(
                f"the newest daily bar {newest.isoformat()} is later than the "
                f"last completed session {expected.isoformat()}",
            ),
        )

    if newest < expected:
        return _verdict(
            exchange=exchange,
            status=BarCompletenessStatus.MISSING_SESSION,
            expected=expected,
            newest=newest,
            state=state,
            verified=verified,
            bar_count=len(sessions),
            reasons=(
                f"the last completed {exchange} session is {expected.isoformat()}, "
                f"but the newest daily bar is {newest.isoformat()}",
            ),
        )

    return _verdict(
        exchange=exchange,
        status=BarCompletenessStatus.COMPLETE,
        expected=expected,
        newest=newest,
        state=state,
        verified=verified,
        bar_count=len(sessions),
        reasons=(
            f"the newest daily bar is the last completed {exchange} session "
            f"({newest.isoformat()})",
        ),
    )

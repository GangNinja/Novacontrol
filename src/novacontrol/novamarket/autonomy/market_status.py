"""Market-status-first classification for the autonomous daily session.

Every trading day starts with one question: is this exchange actually trading
today, and if so where is it in its session?  Pre-market checks, quotes, leases,
cycles and orders all depend on that answer, so the answer must never be
inferred from "it is a weekday" or "the clock says 09:30".

The verified NM-02 calendar is the base fact.  A persisted *session notice* can
override it for one exchange and one date: an officially notified special
session, a changed opening/closing time, an emergency closure or a temporary
halt.  A notice is explicit data, not a guess, and two conflicting notices for
the same exchange and date classify as ``STATUS_UNKNOWN`` rather than picking
one.

States are deliberately distinct from phases: ``SPECIAL_SESSION`` says what kind
of day it is, while ``phase`` says whether that day's notified session is
before, inside or after its own trading window.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from novacontrol.novamarket.marketdata.calendar import (
    ExchangeCalendar,
    calendar_by_mic,
)

IST = ZoneInfo("Asia/Kolkata")

#: The 09:00 pre-market wake-up and the 09:30 activation target.  Both are
#: policy targets; the calendar's own open/close always decides the session.
PREMARKET_WAKE = time(9, 0)
ACTIVATION_TARGET = time(9, 30)
NORMAL_CLOSE = time(15, 30)


class MarketState(StrEnum):
    """What an exchange is doing today, independent of provider availability."""

    NON_TRADING_DAY = "NON_TRADING_DAY"
    SCHEDULED_SESSION = "SCHEDULED_SESSION"
    PRE_OPEN = "PRE_OPEN"
    OPEN = "OPEN"
    TEMPORARILY_HALTED = "TEMPORARILY_HALTED"
    CLOSED = "CLOSED"
    SPECIAL_SESSION = "SPECIAL_SESSION"
    EMERGENCY_CLOSED = "EMERGENCY_CLOSED"
    CALENDAR_UNAVAILABLE = "CALENDAR_UNAVAILABLE"
    STATUS_UNKNOWN = "STATUS_UNKNOWN"


class SessionKind(StrEnum):
    """Why a session exists."""

    REGULAR = "regular"
    SPECIAL = "special"
    MUHURAT = "muhurat"
    NONE = "none"


class MarketPhase(StrEnum):
    """Where the day is relative to its own session window."""

    BEFORE_OPEN = "before_open"
    OPEN = "open"
    AFTER_CLOSE = "after_close"
    NOT_APPLICABLE = "not_applicable"


class MarketAction(StrEnum):
    """Actions a market state may permit."""

    CLASSIFY = "classify"
    PREMARKET = "premarket"
    PREPARE = "prepare"
    ACTIVATE = "activate"
    MONITOR = "monitor"
    CLOSE = "close"
    RECONCILE = "reconcile"
    INGEST_DAILY = "ingest_daily"


_TRADING_STATES = frozenset(
    {
        MarketState.SCHEDULED_SESSION,
        MarketState.PRE_OPEN,
        MarketState.OPEN,
        MarketState.SPECIAL_SESSION,
        MarketState.TEMPORARILY_HALTED,
        MarketState.CLOSED,
    }
)

#: What each state permits.  A closed day permits classification and
#: bookkeeping only: no precheck, no quote, no lease, no cycle, no order.
PERMITTED_ACTIONS: Mapping[MarketState, frozenset[MarketAction]] = {
    MarketState.NON_TRADING_DAY: frozenset(
        {MarketAction.CLASSIFY, MarketAction.CLOSE, MarketAction.RECONCILE}
    ),
    MarketState.SCHEDULED_SESSION: frozenset(
        {MarketAction.CLASSIFY, MarketAction.PREMARKET, MarketAction.PREPARE}
    ),
    MarketState.PRE_OPEN: frozenset(
        {MarketAction.CLASSIFY, MarketAction.PREMARKET, MarketAction.PREPARE}
    ),
    MarketState.OPEN: frozenset(
        {
            MarketAction.CLASSIFY,
            MarketAction.PREMARKET,
            MarketAction.PREPARE,
            MarketAction.ACTIVATE,
            MarketAction.MONITOR,
            MarketAction.CLOSE,
        }
    ),
    MarketState.SPECIAL_SESSION: frozenset(
        {
            MarketAction.CLASSIFY,
            MarketAction.PREMARKET,
            MarketAction.PREPARE,
            MarketAction.ACTIVATE,
            MarketAction.MONITOR,
            MarketAction.CLOSE,
        }
    ),
    MarketState.TEMPORARILY_HALTED: frozenset(
        {MarketAction.CLASSIFY, MarketAction.MONITOR, MarketAction.CLOSE}
    ),
    MarketState.CLOSED: frozenset(
        {
            MarketAction.CLASSIFY,
            MarketAction.CLOSE,
            MarketAction.RECONCILE,
            MarketAction.INGEST_DAILY,
        }
    ),
    MarketState.EMERGENCY_CLOSED: frozenset(
        {MarketAction.CLASSIFY, MarketAction.CLOSE, MarketAction.RECONCILE}
    ),
    MarketState.CALENDAR_UNAVAILABLE: frozenset({MarketAction.CLASSIFY}),
    MarketState.STATUS_UNKNOWN: frozenset({MarketAction.CLASSIFY}),
}

#: Legal transitions inside one trading date.  Classification is re-evaluated
#: against the clock, so a temporary halt may reopen and a calendar outage may
#: clear; a completed close and a non-trading day are terminal for that date.
TRANSITIONS: Mapping[MarketState, frozenset[MarketState]] = {
    MarketState.CALENDAR_UNAVAILABLE: frozenset(
        {
            MarketState.SCHEDULED_SESSION,
            MarketState.PRE_OPEN,
            MarketState.OPEN,
            MarketState.CLOSED,
            MarketState.NON_TRADING_DAY,
            MarketState.SPECIAL_SESSION,
            MarketState.EMERGENCY_CLOSED,
            MarketState.TEMPORARILY_HALTED,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.STATUS_UNKNOWN: frozenset(
        {
            MarketState.SCHEDULED_SESSION,
            MarketState.PRE_OPEN,
            MarketState.OPEN,
            MarketState.CLOSED,
            MarketState.NON_TRADING_DAY,
            MarketState.SPECIAL_SESSION,
            MarketState.EMERGENCY_CLOSED,
            MarketState.TEMPORARILY_HALTED,
            MarketState.CALENDAR_UNAVAILABLE,
        }
    ),
    MarketState.NON_TRADING_DAY: frozenset(
        {MarketState.STATUS_UNKNOWN, MarketState.CALENDAR_UNAVAILABLE}
    ),
    MarketState.SCHEDULED_SESSION: frozenset(
        {
            MarketState.PRE_OPEN,
            MarketState.OPEN,
            MarketState.EMERGENCY_CLOSED,
            MarketState.TEMPORARILY_HALTED,
            MarketState.CALENDAR_UNAVAILABLE,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.PRE_OPEN: frozenset(
        {
            MarketState.OPEN,
            MarketState.SPECIAL_SESSION,
            MarketState.EMERGENCY_CLOSED,
            MarketState.TEMPORARILY_HALTED,
            MarketState.CALENDAR_UNAVAILABLE,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.OPEN: frozenset(
        {
            MarketState.TEMPORARILY_HALTED,
            MarketState.CLOSED,
            MarketState.EMERGENCY_CLOSED,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.SPECIAL_SESSION: frozenset(
        {
            MarketState.TEMPORARILY_HALTED,
            MarketState.CLOSED,
            MarketState.EMERGENCY_CLOSED,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.TEMPORARILY_HALTED: frozenset(
        {
            MarketState.OPEN,
            MarketState.SPECIAL_SESSION,
            MarketState.CLOSED,
            MarketState.EMERGENCY_CLOSED,
            MarketState.STATUS_UNKNOWN,
        }
    ),
    MarketState.CLOSED: frozenset({MarketState.STATUS_UNKNOWN}),
    MarketState.EMERGENCY_CLOSED: frozenset({MarketState.STATUS_UNKNOWN}),
}


class MarketStatusError(ValueError):
    """A notice or classification input is malformed; nothing was changed."""


class NoticeKind(StrEnum):
    """Officially published deviations from the base calendar."""

    SPECIAL_SESSION = "SPECIAL_SESSION"
    MUHURAT_SESSION = "MUHURAT_SESSION"
    CHANGED_TIMINGS = "CHANGED_TIMINGS"
    EMERGENCY_CLOSED = "EMERGENCY_CLOSED"
    TEMPORARILY_HALTED = "TEMPORARILY_HALTED"
    EXCHANGE_HOLIDAY = "EXCHANGE_HOLIDAY"


_SPECIAL_KINDS = frozenset(
    {
        NoticeKind.SPECIAL_SESSION,
        NoticeKind.MUHURAT_SESSION,
        NoticeKind.CHANGED_TIMINGS,
    }
)


@dataclass(frozen=True, slots=True)
class SessionNotice:
    """One persisted, sourced exchange notice for one date.

    ``opens_at``/``closes_at`` are exchange-local ``HH:MM`` strings.  They are
    required for a special/changed session and refused for a closure, so a
    notice cannot silently invent session times.
    """

    notice_id: str
    exchange: str
    trading_date: date
    kind: NoticeKind | str
    source: str
    observed_at: datetime
    reason: str = ""
    opens_at: str = ""
    closes_at: str = ""
    revoked_at: datetime | None = None

    def __post_init__(self) -> None:
        exchange = str(self.exchange or "").strip().upper()
        if not exchange:
            raise MarketStatusError("a session notice needs an exchange")
        object.__setattr__(self, "exchange", exchange)
        try:
            kind = NoticeKind(str(self.kind))
        except ValueError as exc:
            known = ", ".join(item.value for item in NoticeKind)
            raise MarketStatusError(
                f"unknown session notice kind {self.kind!r}; known: {known}"
            ) from exc
        object.__setattr__(self, "kind", kind)
        if not str(self.source or "").strip():
            raise MarketStatusError("a session notice needs its official source")
        if self.observed_at.tzinfo is None:
            raise MarketStatusError("a session notice needs a timezone-aware observed_at")
        if not isinstance(self.trading_date, date):
            raise MarketStatusError("a session notice needs a trading date")
        if kind in _SPECIAL_KINDS:
            opens = _local_time(self.opens_at, "opens_at")
            closes = _local_time(self.closes_at, "closes_at")
            if opens >= closes:
                raise MarketStatusError("a special session must open before it closes")
            object.__setattr__(self, "opens_at", opens.strftime("%H:%M"))
            object.__setattr__(self, "closes_at", closes.strftime("%H:%M"))
        elif self.opens_at or self.closes_at:
            raise MarketStatusError(
                f"{kind.value} is a closure/halt notice and must not carry session times"
            )

    @property
    def revoked(self) -> bool:
        return self.revoked_at is not None

    @property
    def kind_name(self) -> str:
        """The validated notice kind as its stable string."""

        return self.kind.value if isinstance(self.kind, NoticeKind) else str(self.kind)

    @property
    def local_session(self) -> tuple[time, time]:
        return (
            _local_time(self.opens_at, "opens_at"),
            _local_time(self.closes_at, "closes_at"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "notice_id": self.notice_id,
            "exchange": self.exchange,
            "trading_date": self.trading_date.isoformat(),
            "kind": self.kind_name,
            "source": self.source,
            "observed_at": self.observed_at.isoformat(),
            "reason": self.reason,
            "opens_at": self.opens_at,
            "closes_at": self.closes_at,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
        }


def _local_time(value: object, field_name: str) -> time:
    text = str(value or "").strip()
    try:
        parsed = time.fromisoformat(text)
    except ValueError as exc:
        raise MarketStatusError(f"{field_name} must be an ISO local time") from exc
    if parsed.tzinfo is not None:
        raise MarketStatusError(f"{field_name} must be a naive exchange-local time")
    return parsed


@dataclass(frozen=True, slots=True)
class MarketStatus:
    """The classification of one exchange at one instant."""

    exchange: str
    state: MarketState
    phase: MarketPhase
    session_kind: SessionKind
    trading_date: str
    local_time: str
    timezone: str
    session_open: str
    session_close: str
    calendar_verified: bool
    calendar_source: str
    reason_code: str
    reason: str
    next_session_open: str
    seconds_to_open: float | None
    seconds_to_close: float | None
    notice_id: str
    eligible: bool
    permitted_actions: tuple[str, ...] = field(default_factory=tuple)

    def permits(self, action: MarketAction | str) -> bool:
        try:
            wanted = MarketAction(str(action))
        except ValueError:
            return False
        return wanted.value in self.permitted_actions

    @property
    def is_trading_day(self) -> bool:
        return self.state in _TRADING_STATES

    @property
    def blocks_decision(self) -> bool:
        """Whether new decisions must be refused right now."""

        return not (
            self.state in (MarketState.OPEN, MarketState.SPECIAL_SESSION)
            and self.phase is MarketPhase.OPEN
            and self.reason_code != "OPEN_BEFORE_ACTIVATION_TARGET"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "state": self.state.value,
            "phase": self.phase.value,
            "session_kind": self.session_kind.value,
            "trading_date": self.trading_date,
            "local_time": self.local_time,
            "timezone": self.timezone,
            "session_open": self.session_open,
            "session_close": self.session_close,
            "calendar_verified": self.calendar_verified,
            "calendar_source": self.calendar_source,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "next_session_open": self.next_session_open,
            "seconds_to_open": (
                round(self.seconds_to_open, 3)
                if self.seconds_to_open is not None
                else None
            ),
            "seconds_to_close": (
                round(self.seconds_to_close, 3)
                if self.seconds_to_close is not None
                else None
            ),
            "notice_id": self.notice_id,
            "eligible": self.eligible,
            "permitted_actions": list(self.permitted_actions),
            "is_trading_day": self.is_trading_day,
            "blocks_decision": self.blocks_decision,
        }


def _status(
    *,
    exchange: str,
    state: MarketState,
    calendar: ExchangeCalendar | None,
    moment: datetime,
    reason_code: str,
    reason: str,
    phase: MarketPhase = MarketPhase.NOT_APPLICABLE,
    session_kind: SessionKind = SessionKind.NONE,
    bounds: tuple[datetime, datetime] | None = None,
    notice_id: str = "",
    next_open: datetime | None = None,
) -> MarketStatus:
    local = calendar.local(moment) if calendar is not None else moment.astimezone(IST)
    opens = bounds[0] if bounds else None
    closes = bounds[1] if bounds else None
    return MarketStatus(
        exchange=exchange,
        state=state,
        phase=phase,
        session_kind=session_kind,
        trading_date=local.date().isoformat(),
        local_time=local.isoformat(),
        timezone=calendar.timezone if calendar is not None else "Asia/Kolkata",
        session_open=opens.isoformat() if opens else "",
        session_close=closes.isoformat() if closes else "",
        calendar_verified=bool(calendar and calendar.coverage(moment)),
        calendar_source=calendar.holiday_source if calendar is not None else "",
        reason_code=reason_code,
        reason=reason,
        next_session_open=next_open.isoformat() if next_open else "",
        seconds_to_open=(
            (opens - local).total_seconds() if opens is not None and opens > local else None
        ),
        seconds_to_close=(
            (closes - local).total_seconds()
            if closes is not None and closes > local
            else None
        ),
        notice_id=notice_id,
        eligible=state
        in (
            MarketState.SCHEDULED_SESSION,
            MarketState.PRE_OPEN,
            MarketState.OPEN,
            MarketState.SPECIAL_SESSION,
        ),
        permitted_actions=tuple(
            sorted(action.value for action in PERMITTED_ACTIONS[state])
        ),
    )


def _active_notices(
    exchange: str,
    trading_date: date,
    notices: Sequence[SessionNotice],
    moment: datetime,
) -> tuple[SessionNotice, ...]:
    seen_ids: set[str] = set()
    active: list[SessionNotice] = []
    for notice in notices:
        if not isinstance(notice, SessionNotice):
            raise MarketStatusError(
                f"a session notice must be SessionNotice, got {type(notice).__name__}"
            )
        if notice.exchange != exchange or notice.trading_date != trading_date:
            continue
        if notice.revoked or notice.revoked_at is not None:
            continue
        if notice.notice_id in seen_ids:
            raise MarketStatusError(
                f"duplicate session notice id {notice.notice_id!r}"
            )
        seen_ids.add(notice.notice_id)
        active.append(notice)
    return tuple(active)


def classify_market(
    exchange: str,
    moment: datetime,
    *,
    notices: Sequence[SessionNotice] = (),
    activation_target: time = ACTIVATION_TARGET,
) -> MarketStatus:
    """Classify one exchange at ``moment``; never assumes an open market.

    ``activation_target`` only decides when an open session becomes eligible for
    decision activation; it never changes the exchange's own session bounds.
    """

    if moment.tzinfo is None or moment.utcoffset() is None:
        raise MarketStatusError("market classification needs a timezone-aware moment")
    mic = str(exchange or "").strip().upper()
    if not mic:
        raise MarketStatusError("market classification needs an exchange")
    calendar = calendar_by_mic(mic)
    if calendar is None:
        return _status(
            exchange=mic,
            state=MarketState.CALENDAR_UNAVAILABLE,
            calendar=None,
            moment=moment,
            reason_code="CALENDAR_UNAVAILABLE",
            reason="no verified exchange calendar is installed for this exchange",
        )
    local = calendar.local(moment)
    if not calendar.coverage(moment):
        return _status(
            exchange=mic,
            state=MarketState.CALENDAR_UNAVAILABLE,
            calendar=calendar,
            moment=moment,
            reason_code="CALENDAR_COVERAGE_MISSING",
            reason=(
                f"the calendar has no verified holiday coverage for {local.year}; "
                "a weekday is not proof that the exchange is open"
            ),
            next_open=calendar.next_session_open(moment),
        )

    notices_for_day = _active_notices(mic, local.date(), notices, moment)
    closures = [
        notice
        for notice in notices_for_day
        if notice.kind
        in (
            NoticeKind.EMERGENCY_CLOSED,
            NoticeKind.EXCHANGE_HOLIDAY,
            NoticeKind.TEMPORARILY_HALTED,
        )
    ]
    specials = [notice for notice in notices_for_day if notice.kind in _SPECIAL_KINDS]
    if len(closures) > 1 or len(specials) > 1:
        return _status(
            exchange=mic,
            state=MarketState.STATUS_UNKNOWN,
            calendar=calendar,
            moment=moment,
            reason_code="CONFLICTING_NOTICES",
            reason=(
                "two or more active session notices for this exchange and date "
                "disagree about today's session; refusing to choose one"
            ),
        )
    if closures and specials:
        return _status(
            exchange=mic,
            state=MarketState.STATUS_UNKNOWN,
            calendar=calendar,
            moment=moment,
            reason_code="CONFLICTING_NOTICES",
            reason=(
                "a closure notice and a special-session notice are both active "
                "for this exchange and date"
            ),
        )
    next_open = calendar.next_session_open(moment)
    if closures:
        notice = closures[0]
        if notice.kind is NoticeKind.TEMPORARILY_HALTED:
            return _status(
                exchange=mic,
                state=MarketState.TEMPORARILY_HALTED,
                calendar=calendar,
                moment=moment,
                phase=MarketPhase.OPEN,
                session_kind=SessionKind.REGULAR,
                bounds=calendar.session_bounds(local.date()),
                notice_id=notice.notice_id,
                reason_code="TEMPORARILY_HALTED",
                reason=(
                    f"the exchange is halted: {notice.reason or notice.source}; "
                    "no new decision may be generated until a verified reopening"
                ),
                next_open=next_open,
            )
        state = (
            MarketState.EMERGENCY_CLOSED
            if notice.kind is NoticeKind.EMERGENCY_CLOSED
            else MarketState.NON_TRADING_DAY
        )
        return _status(
            exchange=mic,
            state=state,
            calendar=calendar,
            moment=moment,
            phase=MarketPhase.NOT_APPLICABLE,
            session_kind=SessionKind.NONE,
            bounds=(
                calendar.session_bounds(local.date())
                if state is MarketState.EMERGENCY_CLOSED
                else None
            ),
            notice_id=notice.notice_id,
            reason_code=(
                "EMERGENCY_CLOSED"
                if state is MarketState.EMERGENCY_CLOSED
                else "EXCHANGE_HOLIDAY_NOTICE"
            ),
            reason=(
                f"{notice.reason or notice.kind_name}; source: {notice.source}"
            ),
            next_open=next_open,
        )

    if specials:
        notice = specials[0]
        opens_t, closes_t = notice.local_session
        zone = ZoneInfo(calendar.timezone)
        opens = datetime.combine(local.date(), opens_t, tzinfo=zone)
        closes = datetime.combine(local.date(), closes_t, tzinfo=zone)
        if local < opens:
            phase = MarketPhase.BEFORE_OPEN
        elif local >= closes:
            phase = MarketPhase.AFTER_CLOSE
        else:
            phase = MarketPhase.OPEN
        kind = (
            SessionKind.MUHURAT
            if notice.kind is NoticeKind.MUHURAT_SESSION
            else SessionKind.SPECIAL
        )
        return _status(
            exchange=mic,
            state=MarketState.SPECIAL_SESSION,
            calendar=calendar,
            moment=moment,
            phase=phase,
            session_kind=kind,
            bounds=(opens, closes),
            notice_id=notice.notice_id,
            reason_code=(
                "SPECIAL_SESSION_OPEN"
                if phase is MarketPhase.OPEN
                else "SPECIAL_SESSION_SCHEDULED"
            ),
            reason=(
                f"an officially notified {kind.value} session runs "
                f"{opens_t.strftime('%H:%M')}-{closes_t.strftime('%H:%M')} "
                f"({notice.source})"
            ),
            next_open=opens if opens > local else calendar.next_session_open(moment),
        )

    if local.weekday() >= 5:
        return _status(
            exchange=mic,
            state=MarketState.NON_TRADING_DAY,
            calendar=calendar,
            moment=moment,
            reason_code="WEEKEND",
            reason="the exchange is closed for the weekend",
            next_open=next_open,
        )
    holiday = calendar.holiday_name(local.date())
    if holiday:
        return _status(
            exchange=mic,
            state=MarketState.NON_TRADING_DAY,
            calendar=calendar,
            moment=moment,
            reason_code="EXCHANGE_HOLIDAY",
            reason=f"the exchange is closed for a verified holiday: {holiday}",
            next_open=next_open,
        )
    bounds = calendar.session_bounds(local.date())
    if bounds is None:
        return _status(
            exchange=mic,
            state=MarketState.STATUS_UNKNOWN,
            calendar=calendar,
            moment=moment,
            reason_code="NO_SESSION_BOUNDS",
            reason="the calendar reports a trading day but has no session bounds",
            next_open=next_open,
        )
    opens, closes = bounds
    if local < opens:
        premarket = local.time() >= PREMARKET_WAKE
        return _status(
            exchange=mic,
            state=MarketState.PRE_OPEN if premarket else MarketState.SCHEDULED_SESSION,
            calendar=calendar,
            moment=moment,
            phase=MarketPhase.BEFORE_OPEN,
            session_kind=SessionKind.REGULAR,
            bounds=bounds,
            reason_code="PRE_OPEN" if premarket else "SCHEDULED_SESSION",
            reason=(
                "the exchange has not opened yet; pre-market checks may run but "
                "no decision may be generated"
                if premarket
                else "the exchange is scheduled to trade today but the pre-market "
                "window has not opened"
            ),
            next_open=opens,
        )
    if local >= closes:
        return _status(
            exchange=mic,
            state=MarketState.CLOSED,
            calendar=calendar,
            moment=moment,
            phase=MarketPhase.AFTER_CLOSE,
            session_kind=SessionKind.REGULAR,
            bounds=bounds,
            reason_code="MARKET_CLOSED",
            reason="the exchange's verified session has closed",
            next_open=next_open,
        )
    if local.time() < activation_target:
        return _status(
            exchange=mic,
            state=MarketState.OPEN,
            calendar=calendar,
            moment=moment,
            phase=MarketPhase.OPEN,
            session_kind=SessionKind.REGULAR,
            bounds=bounds,
            reason_code="OPEN_BEFORE_ACTIVATION_TARGET",
            reason=(
                "the exchange is open but the configured activation target has "
                "not been reached; decisions stay blocked until it is"
            ),
            next_open=next_open,
        )
    return _status(
        exchange=mic,
        state=MarketState.OPEN,
        calendar=calendar,
        moment=moment,
        phase=MarketPhase.OPEN,
        session_kind=SessionKind.REGULAR,
        bounds=bounds,
        reason_code="OPEN",
        reason="the exchange is inside its verified regular session",
        next_open=next_open,
    )


def transition_allowed(current: MarketState | str, wanted: MarketState | str) -> bool:
    """Whether a persisted day may move between two classifications."""

    try:
        source = MarketState(str(current))
        target = MarketState(str(wanted))
    except ValueError:
        return False
    return target in TRANSITIONS.get(source, frozenset())


def next_action_at(status: MarketStatus, *, moment: datetime) -> str:
    """The next instant this exchange needs the orchestrator's attention."""

    if status.next_session_open:
        return status.next_session_open
    if status.state is MarketState.OPEN and status.phase is MarketPhase.OPEN:
        return (moment + timedelta(minutes=1)).isoformat()
    return (moment + timedelta(minutes=15)).astimezone(UTC).isoformat()


def market_status_contract() -> dict[str, Any]:
    """The static state machine, for status and audit surfaces."""

    return {
        "states": [item.value for item in MarketState],
        "phases": [item.value for item in MarketPhase],
        "session_kinds": [item.value for item in SessionKind],
        "permitted_actions": {
            state.value: sorted(action.value for action in actions)
            for state, actions in PERMITTED_ACTIONS.items()
        },
        "transitions": {
            state.value: sorted(item.value for item in targets)
            for state, targets in TRANSITIONS.items()
        },
        "premarket_wake": PREMARKET_WAKE.strftime("%H:%M"),
        "activation_target": ACTIVATION_TARGET.strftime("%H:%M"),
        "normal_close": NORMAL_CLOSE.strftime("%H:%M"),
        "timezone": "Asia/Kolkata",
        "weekday_is_trading_day": False,
        "scheduled_session_is_open_market": False,
        "fail_closed": True,
        "notes": [
            "A weekday is not proof that an exchange is open.",
            "A scheduled session is not proof that the market opened.",
            "Conflicting notices classify as STATUS_UNKNOWN.",
        ],
    }


__all__ = [
    "ACTIVATION_TARGET",
    "IST",
    "NORMAL_CLOSE",
    "PREMARKET_WAKE",
    "PERMITTED_ACTIONS",
    "TRANSITIONS",
    "MarketAction",
    "MarketPhase",
    "MarketState",
    "MarketStatus",
    "MarketStatusError",
    "NoticeKind",
    "SessionKind",
    "SessionNotice",
    "classify_market",
    "market_status_contract",
    "next_action_at",
    "transition_allowed",
]

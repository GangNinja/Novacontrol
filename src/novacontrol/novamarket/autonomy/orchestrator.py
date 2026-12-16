"""The single authoritative autonomous NSE/BSE session orchestrator.

The orchestrator owns the *day*: classify the exchange, run pre-market checks,
verify the persistent operator authorization, prepare, activate at the open,
supervise until the close, shut down, reconcile and record what happened.  It is
one deterministic state machine over persisted state, not a second runtime
manager and not a second monitoring scheduler: every real action is delegated to
an injected hook that uses the existing AT-01 runtime, AT-02 monitoring, NM-08
risk and NM-10 execution paths.

Design rules:

* **Market status first.**  Every tick classifies each exchange before anything
  else.  A non-trading day, an emergency closure or an unavailable calendar
  performs no pre-market check, requests no quote, takes no lease and starts no
  runtime.
* **Exchanges are independent.**  One exchange's state, readiness or
  authorization never implies the other's.
* **Fail closed.**  A missing hook, an unknown status, a missing grant, an
  expired/revoked grant, a scope change or an unresolved mandatory check blocks
  activation and is named.
* **Idempotent.**  Each one-shot action is claimed by a deterministic key in the
  store before it runs, so a duplicate tick, a restarted process or two callers
  cannot activate twice, stop twice or reconcile twice.
* **Restart safe.**  The tick recomputes the current phase from the clock and
  the persisted day state; it never replays an obsolete pre-market action and
  never trusts an in-memory flag.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.authorization import AuthorizationCheck, parse_time
from novacontrol.novamarket.autonomy.market_status import (
    ACTIVATION_TARGET,
    PREMARKET_WAKE,
    MarketState,
    MarketStatus,
    classify_market,
    market_status_contract,
    transition_allowed,
)
from novacontrol.novamarket.autonomy.models import AutonomyValidationError
from novacontrol.novamarket.autonomy.readiness import ReadinessReport


class OrchestrationError(RuntimeError):
    """The orchestrator refused an operation; nothing unsafe was started."""


class Lifecycle(StrEnum):
    """Where one exchange's day is in the autonomous lifecycle."""

    IDLE = "idle"
    CLASSIFIED = "classified"
    PREMARKET_READY = "premarket_ready"
    AWAITING_AUTHORIZATION = "awaiting_authorization"
    PREPARED = "prepared"
    ACTIVE = "active"
    MONITORING = "monitoring"
    HALTED = "halted"
    CLOSING = "closing"
    CLOSED = "closed"
    RECONCILED = "reconciled"
    NON_TRADING = "non_trading"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class StageOutcome:
    """The result of one readiness stage, with every unmet condition named."""

    stage: str
    ready: bool
    blocking: tuple[str, ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)
    deferred: tuple[Mapping[str, Any], ...] = ()
    counts: Mapping[str, int] = field(default_factory=dict)
    #: A transient preparation failure may be retried by the next tick.  A
    #: deterministic configuration failure is not retried until fixed.
    retryable: bool = False

    @classmethod
    def from_report(cls, report: ReadinessReport, *, stage: str) -> StageOutcome:
        deferred = tuple(
            {
                "precondition": row.name,
                "deferred_to": (row.detail or {}).get("deferred_to", ""),
                "reason": row.reason,
            }
            for row in report.requirements
            if isinstance(row.detail, Mapping) and row.detail.get("deferred_to")
        )
        return cls(
            stage=stage,
            ready=report.ready,
            blocking=tuple(report.blocking),
            detail=report.to_dict(),
            deferred=deferred,
            counts=dict(report.counts),
        )

    @classmethod
    def not_configured(
        cls, stage: str, reason: str, *, retryable: bool = False
    ) -> StageOutcome:
        return cls(
            stage=stage,
            ready=False,
            blocking=(reason,),
            detail={"reason": reason, "verdict": "FAILED" if retryable else "BLOCKED"},
            retryable=retryable,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "ready": self.ready,
            "blocking": list(self.blocking),
            "detail": dict(self.detail),
            "deferred": [dict(row) for row in self.deferred],
            "counts": dict(self.counts),
            "retryable": self.retryable,
            "verdict": str(self.detail.get("verdict") or ""),
        }


@dataclass(frozen=True, slots=True)
class AuthorizationOutcome:
    """The authorization verdict the orchestrator acts on."""

    allowed: bool
    code: str
    reason: str
    authorization_id: str = ""
    expires_at: str = ""
    scope_fingerprint: str = ""

    @classmethod
    def from_check(cls, check: AuthorizationCheck) -> AuthorizationOutcome:
        return cls(
            allowed=check.allowed,
            code=check.code.value,
            reason=check.reason,
            authorization_id=check.authorization_id,
            expires_at=check.expires_at,
            scope_fingerprint=check.scope_fingerprint,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "code": self.code,
            "reason": self.reason,
            "authorization_id": self.authorization_id,
            "expires_at": self.expires_at,
            "scope_fingerprint": self.scope_fingerprint,
        }


@dataclass(slots=True)
class OrchestratorHooks:
    """The real actions the orchestrator delegates, one per lifecycle stage.

    A missing hook is a blocking condition, never a silent no-op: an
    orchestrator that cannot verify readiness must not report readiness.
    """

    #: Stage B (pre-market).  Returns a StageOutcome built from the fail-closed
    #: readiness gate over the environment's own store.
    premarket: Callable[[str, datetime], StageOutcome] | None = None
    #: Stage D/E (market open).  Must make a real provider request and return a
    #: StageOutcome that includes the deferred market-open checks.
    market_open: Callable[[str, datetime], StageOutcome] | None = None
    #: The persistent, scoped, revocable operator authorization.
    authorization: Callable[[str, datetime], AuthorizationOutcome] | None = None
    #: Start the existing AT-01 runtime (paper only) through its supported path.
    start: Callable[[str, datetime], Mapping[str, Any]] | None = None
    #: Start the non-financial monitoring runtime.  This path must never call
    #: the autonomous start hook; the execution pipeline independently refuses
    #: every non-autonomous mode.
    start_monitoring: Callable[[str, datetime], Mapping[str, Any]] | None = None
    #: Stop new decisions and release the lease through the supported path.
    stop: Callable[[str, datetime, str], Mapping[str, Any]] | None = None
    #: Verify the runtime is still the valid owner (lease renewal).
    runtime_status: Callable[[str], Mapping[str, Any]] | None = None
    #: Run one existing monitor → decision → execution cycle.  The orchestrator
    #: calls this only while the session is open, activated, authorized and the
    #: runtime lease is valid; the pipeline re-checks every gate itself.
    cycle: Callable[[str, datetime], Mapping[str, Any]] | None = None
    #: Paper reconciliation after the close.
    reconcile: Callable[[str, datetime], Mapping[str, Any]] | None = None
    #: Official daily-bar ingestion after publication.
    ingest: Callable[[str, datetime], Mapping[str, Any]] | None = None


@dataclass(frozen=True, slots=True)
class ExchangePlan:
    """What the orchestrator will do next for one exchange, and why."""

    exchange: str
    trading_date: str
    state: str
    phase: str
    lifecycle: str
    action: str
    reason: str
    blocking: tuple[str, ...] = ()
    next_action_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "trading_date": self.trading_date,
            "state": self.state,
            "phase": self.phase,
            "lifecycle": self.lifecycle,
            "action": self.action,
            "reason": self.reason,
            "blocking": list(self.blocking),
            "next_action_at": self.next_action_at,
        }


@dataclass(frozen=True, slots=True)
class TickResult:
    """One orchestrator tick over every configured exchange."""

    now: str
    exchanges: tuple[dict[str, Any], ...]
    actions: tuple[dict[str, Any], ...]

    @property
    def ok(self) -> bool:
        return all(not row["blocking"] for row in self.exchanges)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "now": self.now,
            "exchanges": [dict(row) for row in self.exchanges],
            "actions": [dict(row) for row in self.actions],
        }


def _now(clock: Callable[[], datetime] | None) -> datetime:
    moment = (clock or (lambda: datetime.now(UTC)))()
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise OrchestrationError("the orchestrator clock must be timezone-aware")
    return moment.astimezone(UTC)


def _premarket_window(
    market: MarketStatus, scheduled_at: datetime, started_at: datetime, completed_at: datetime
) -> dict[str, Any]:
    """Describe the premarket timing against the scheduled window.

    The schedule is never moved to hide lateness. ``late`` means the stage
    completed at or after the open; the gap is measured, not assumed.
    ``missed`` means the open had passed before the stage even started: the
    scheduled window was not used. A missed window is also past the open, so
    the late event still records the delay.
    """

    opens = parse_time(market.session_open)
    # One zone for every stored timestamp, so the record reads the same
    # whatever clock the orchestrator was given.
    started_at = started_at.astimezone(UTC)
    completed_at = completed_at.astimezone(UTC)
    late_after_open = opens is not None and completed_at >= opens
    missed_window = opens is not None and started_at >= opens
    return {
        "scheduled_at": scheduled_at.isoformat(),
        "started_at": started_at.isoformat(),
        "completed_at": completed_at.isoformat(),
        "session_open": opens.isoformat() if opens else "",
        "lateness_seconds": round((completed_at - scheduled_at).total_seconds(), 3),
        "window_status": (
            "missed" if missed_window else "late" if late_after_open else "on_time"
        ),
        "recovery_reason": "",
    }


def _action_key(exchange: str, trading_date: str, action: str) -> str:
    return f"{exchange}:{trading_date}:{action}"


class SessionOrchestrator:
    """One orchestrator per C7 paper campaign; the day's single authority."""

    def __init__(
        self,
        store: Any,
        *,
        exchanges: Sequence[str],
        hooks: OrchestratorHooks | None = None,
        clock: Callable[[], datetime] | None = None,
        activation_target: time = ACTIVATION_TARGET,
        min_remaining_minutes: int = 20,
    ) -> None:
        cleaned = tuple(
            dict.fromkeys(
                str(item or "").strip().upper()
                for item in exchanges
                if str(item or "").strip()
            )
        )
        if not cleaned:
            raise AutonomyValidationError("the orchestrator needs at least one exchange")
        self._store = store
        self.exchanges = cleaned
        self.hooks = hooks or OrchestratorHooks()
        self._clock = clock
        self.activation_target = activation_target
        if not 1 <= int(min_remaining_minutes) <= 240:
            raise AutonomyValidationError(
                "min_remaining_minutes must be between 1 and 240"
            )
        self.min_remaining_minutes = int(min_remaining_minutes)

    # -- reads ---------------------------------------------------------------

    def _now(self) -> datetime:
        return _now(self._clock)

    def classify(self, exchange: str, now: datetime | None = None) -> MarketStatus:
        moment = now or self._now()
        notices = self._store.session_notices(exchange=exchange)
        return classify_market(
            exchange, moment, notices=notices, activation_target=self.activation_target
        )

    def authorization(self, exchange: str, moment: datetime) -> AuthorizationOutcome:
        hook = self.hooks.authorization
        if hook is None:
            return AuthorizationOutcome(
                allowed=False,
                code="AUTHORIZATION_UNAVAILABLE",
                reason=(
                    "no persistent authorization provider is wired; activation is "
                    "refused rather than assumed"
                ),
            )
        try:
            return hook(exchange, moment)
        except Exception as exc:  # noqa: BLE001 - an unavailable grant fails closed
            return AuthorizationOutcome(
                allowed=False,
                code="AUTHORIZATION_UNAVAILABLE",
                reason=f"{type(exc).__name__}: {exc}",
            )

    def status(self, now: datetime | None = None) -> dict[str, Any]:
        """The whole campaign's day state; no write and no runtime action."""

        moment = now or self._now()
        rows: list[dict[str, Any]] = []
        for exchange in self.exchanges:
            market = self.classify(exchange, moment)
            persisted = self._store.session_state(exchange, market.trading_date)
            authorization = self.authorization(exchange, moment)
            day = dict(persisted or {})
            operational_ready = bool(day.get("premarket_ready"))
            authorization_ready = authorization.allowed
            financial_ready = bool(
                operational_ready
                and authorization_ready
                and day.get("activated_at")
            )
            day.update(
                {
                    "operational_ready": operational_ready,
                    "authorization_ready": authorization_ready,
                    "financial_execution_ready": financial_ready,
                    "readiness_blockers": self._readiness_blockers(
                        day, authorization, operational_ready
                    ),
                }
            )
            rows.append(
                {
                    "exchange": exchange,
                    "market": market.to_dict(),
                    "day": day,
                    "operational_ready": operational_ready,
                    "activation_ready": bool(day.get("activation_ready")),
                    "authorization_ready": authorization_ready,
                    "financial_execution_ready": financial_ready,
                    "authorization": authorization.to_dict(),
                    "runtime": self._runtime_snapshot(exchange),
                }
            )
        grant = None
        try:
            stored = self._store.active_authorization(moment)
            grant = stored.to_dict() if stored is not None else None
        except Exception as exc:  # noqa: BLE001 - status must explain, not crash
            grant = {"error": f"{type(exc).__name__}: {exc}"}
        return {
            "ok": all(
                not row["market"]["blocks_decision"] or row["market"]["state"] == "CLOSED"
                for row in rows
            ),
            "now": moment.isoformat(),
            "exchanges": rows,
            "authorization": grant,
            "authorization_events": self._store.authorization_events(limit=10),
            "recent_events": self._store.session_events(limit=30),
            "contract": orchestration_contract(),
            "market_status": market_status_contract(),
        }

    def plan(self, now: datetime | None = None) -> tuple[ExchangePlan, ...]:
        """The next action per exchange, computed without changing anything."""

        moment = now or self._now()
        return tuple(self._plan_one(exchange, moment) for exchange in self.exchanges)

    def _plan_one(self, exchange: str, moment: datetime) -> ExchangePlan:
        market = self.classify(exchange, moment)
        persisted = self._store.session_state(exchange, market.trading_date) or {}
        lifecycle = str(persisted.get("lifecycle") or Lifecycle.IDLE.value)
        blocking = tuple(
            reason for reason in (str(persisted.get("last_error") or ""),) if reason
        )
        if market.state in (MarketState.NON_TRADING_DAY,):
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=Lifecycle.NON_TRADING.value,
                action="none",
                reason=market.reason,
                next_action_at=market.next_session_open,
            )
        if market.state in (
            MarketState.CALENDAR_UNAVAILABLE,
            MarketState.STATUS_UNKNOWN,
            MarketState.EMERGENCY_CLOSED,
        ):
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=Lifecycle.BLOCKED.value,
                action="none",
                reason=market.reason,
                blocking=(market.reason_code,),
                next_action_at=market.next_session_open,
            )
        if market.state is MarketState.TEMPORARILY_HALTED:
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=Lifecycle.HALTED.value,
                action="stop_new_decisions",
                reason=market.reason,
                blocking=("TEMPORARILY_HALTED",),
            )
        if market.state is MarketState.CLOSED:
            action = "reconcile" if lifecycle in {
                Lifecycle.ACTIVE.value,
                Lifecycle.CLOSING.value,
            } else "none"
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=lifecycle,
                action=action,
                reason="the session has closed; new decisions and paper orders stop",
                next_action_at=market.next_session_open,
            )
        if lifecycle == Lifecycle.MONITORING.value:
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=Lifecycle.MONITORING.value,
                action="supervise",
                reason=(
                    "the monitoring runtime is active; financial execution "
                    "remains blocked without a scoped authorization"
                ),
                next_action_at=(moment + timedelta(minutes=1)).isoformat(),
            )
        if lifecycle == Lifecycle.ACTIVE.value or persisted.get("activated_at"):
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=Lifecycle.ACTIVE.value,
                action="supervise",
                reason="the decision pipeline is active for this session",
                next_action_at=(moment + timedelta(minutes=1)).isoformat(),
            )
        if lifecycle == Lifecycle.AWAITING_AUTHORIZATION.value:
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=lifecycle,
                action="await_authorization",
                reason="the operator authorization is missing, expired or revoked",
                blocking=("AUTHORIZATION",),
            )
        if market.reason_code == "OPEN_BEFORE_ACTIVATION_TARGET":
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=lifecycle,
                action="await_activation_target",
                reason=(
                    "the exchange is open but the configured activation target "
                    f"({self.activation_target.strftime('%H:%M')} IST) has not been reached"
                ),
                blocking=blocking,
                next_action_at=market.session_open,
            )
        if market.state in (MarketState.SCHEDULED_SESSION, MarketState.PRE_OPEN):
            return ExchangePlan(
                exchange=exchange,
                trading_date=market.trading_date,
                state=market.state.value,
                phase=market.phase.value,
                lifecycle=lifecycle,
                action="premarket" if not persisted.get("premarket_ready") else "prepare",
                reason=(
                    "pre-market readiness has not been recorded"
                    if not persisted.get("premarket_ready")
                    else "pre-market readiness passed; waiting for the session open"
                ),
                blocking=blocking,
                next_action_at=market.session_open,
            )
        return ExchangePlan(
            exchange=exchange,
            trading_date=market.trading_date,
            state=market.state.value,
            phase=market.phase.value,
            lifecycle=lifecycle,
            action="activate",
            reason=(
                "the session is open; market-open readiness and authorization are "
                "required before the decision pipeline may start"
            ),
            next_action_at=(moment + timedelta(minutes=1)).isoformat(),
        )

    # -- tick ----------------------------------------------------------------

    def tick(self, now: datetime | None = None) -> TickResult:
        """Advance every exchange's day by exactly one idempotent step."""

        moment = now or self._now()
        actions: list[dict[str, Any]] = []
        rows: list[dict[str, Any]] = []
        for exchange in self.exchanges:
            market = self.classify(exchange, moment)
            persisted = self._store.session_state(exchange, market.trading_date) or {}
            self._journal_missed_premarket(exchange, market, moment)
            row, executed = self._tick_one(exchange, market, persisted, moment)
            rows.append(row)
            actions.extend(executed)
        return TickResult(
            now=moment.isoformat(), exchanges=tuple(rows), actions=tuple(actions)
        )

    def _journal_missed_premarket(
        self, exchange: str, market: MarketStatus, moment: datetime
    ) -> None:
        """Record once that the open passed with no premarket action.

        The schedule is not moved and the premarket is not replayed. The
        missing run is only reported, once per trading day.
        """

        opens = parse_time(market.session_open)
        if opens is None or moment < opens:
            return
        key = _action_key(exchange, market.trading_date, "premarket")
        if self._store.session_action(key) is not None:
            return
        already = [
            event
            for event in self._store.session_events(exchange=exchange, limit=200)
            if event["kind"] == "schedule.missed"
            and event["trading_date"] == market.trading_date
        ]
        if already:
            return
        scheduled_at = datetime.combine(
            datetime.fromisoformat(market.trading_date).date(),
            PREMARKET_WAKE,
            tzinfo=ZoneInfo("Asia/Kolkata"),
        ).astimezone(UTC)
        self._event(
            exchange,
            market.trading_date,
            kind="schedule.missed",
            outcome="missed",
            reason="no premarket action ran before the session open",
            payload={
                "scheduled_at": scheduled_at.isoformat(),
                "session_open": opens.isoformat(),
                "window_status": "missed",
                "recovery_reason": "",
            },
            moment=moment,
        )

    def _tick_one(
        self,
        exchange: str,
        market: MarketStatus,
        persisted: Mapping[str, Any],
        moment: datetime,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        state = dict(persisted)
        actions: list[dict[str, Any]] = []
        previous_state = str(state.get("state") or "")
        if previous_state and previous_state != market.state.value:
            self._event(
                exchange,
                market.trading_date,
                kind="market_state",
                outcome="changed",
                reason=f"{previous_state} -> {market.state.value}: {market.reason}",
                payload={
                    "from": previous_state,
                    "to": market.state.value,
                    "legal_transition": transition_allowed(previous_state, market.state),
                },
                moment=moment,
            )
        state.update(
            {
                "exchange": exchange,
                "trading_date": market.trading_date,
                "state": market.state.value,
                "phase": market.phase.value,
                "market_reason": market.reason,
                "market_payload": market.to_dict(),
                "updated_at": moment,
            }
        )

        def save(lifecycle: Lifecycle, **changes: Any) -> None:
            state.update(changes)
            state["lifecycle"] = lifecycle.value
            self._store.save_session_state(state)

        if market.state is MarketState.NON_TRADING_DAY:
            save(
                Lifecycle.NON_TRADING,
                last_action="classify",
                last_action_at=moment,
                next_action="next_session",
                next_action_at=market.next_session_open or None,
                last_error="",
            )
            self._event(
                exchange,
                market.trading_date,
                kind="non_trading_day",
                outcome="classified",
                reason=market.reason,
                payload={"next_session_open": market.next_session_open},
                moment=moment,
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "classify",
                    "outcome": "non_trading_day",
                    "reason": market.reason,
                }
            )
            return self._row(exchange, market, state), actions

        if market.state in (
            MarketState.CALENDAR_UNAVAILABLE,
            MarketState.STATUS_UNKNOWN,
        ):
            save(
                Lifecycle.BLOCKED,
                last_action="classify",
                last_action_at=moment,
                last_error=market.reason,
                next_action="retry_classification",
                next_action_at=market.next_session_open or None,
            )
            self._event(
                exchange,
                market.trading_date,
                kind="classification_blocked",
                outcome="blocked",
                reason=f"{market.reason_code}: {market.reason}",
                moment=moment,
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "classify",
                    "outcome": "blocked",
                    "reason": market.reason,
                }
            )
            return self._row(exchange, market, state), actions

        if market.state is MarketState.EMERGENCY_CLOSED:
            result, stop_actions = self._stop_and_close(
                exchange,
                market,
                state,
                moment,
                Lifecycle.CLOSED,
                reason=f"emergency closure: {market.reason}",
            )
            actions.extend(stop_actions)
            return result, actions

        if market.state is MarketState.TEMPORARILY_HALTED:
            result, stop_actions = self._stop_and_close(
                exchange,
                market,
                state,
                moment,
                Lifecycle.HALTED,
                reason=f"temporary halt: {market.reason}",
                reconcile=False,
            )
            actions.extend(stop_actions)
            return result, actions

        if market.state is MarketState.CLOSED:
            result, close_actions = self._close_and_reconcile(
                exchange, market, state, moment
            )
            actions.extend(close_actions)
            return result, actions

        # -- a scheduled, pre-open or open trading session -------------------
        if not state.get("premarket_ready"):
            existing = self._store.session_action(
                _action_key(exchange, market.trading_date, "premarket")
            )
            existing_outcome = str((existing or {}).get("outcome") or "")
            if existing is not None and existing_outcome == "blocked":
                # A deterministic pre-market gate that already failed is not
                # silently retried every tick: the operator fixes the cause and
                # re-runs the stage explicitly.
                save(
                    Lifecycle.BLOCKED,
                    last_action="premarket",
                    last_error=str(existing.get("detail", {}).get("blocking") or "")[:2000]
                    or "premarket readiness failed",
                    next_action="operator_review",
                )
                return self._row(exchange, market, state), actions
            if existing is not None and existing_outcome == "retry":
                retry_at = parse_time(
                    dict(existing.get("detail") or {}).get("retry_at")
                )
                if retry_at is not None and moment < retry_at:
                    save(
                        Lifecycle.BLOCKED,
                        last_action="premarket",
                        last_error=str(
                            existing.get("detail", {}).get("blocking") or ""
                        )[:2000]
                        or "premarket preparation is waiting to retry",
                        next_action="retry_premarket",
                        next_action_at=retry_at,
                    )
                    return self._row(exchange, market, state), actions
            scheduled_at = datetime.combine(
                datetime.fromisoformat(market.trading_date).date(),
                PREMARKET_WAKE,
                tzinfo=ZoneInfo("Asia/Kolkata"),
            ).astimezone(UTC)
            started_at = moment
            outcome = self._premarket(exchange, moment)
            window = _premarket_window(market, scheduled_at, started_at, self._now())
            if window["window_status"] in ("late", "missed"):
                self._event(
                    exchange,
                    market.trading_date,
                    kind="schedule.late",
                    outcome="late",
                    reason=f"premarket completed after the {market.session_open} open",
                    payload=window,
                    moment=moment,
                )
            state["premarket_ready"] = outcome.ready
            state["readiness_stage"] = outcome.stage
            state["deferred"] = [dict(row) for row in outcome.deferred]
            self._event(
                exchange,
                market.trading_date,
                kind="premarket_readiness",
                outcome="ready" if outcome.ready else "blocked",
                reason="; ".join(outcome.blocking)[:2000],
                payload=outcome.to_dict(),
                moment=moment,
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "premarket",
                    "outcome": "ready" if outcome.ready else "blocked",
                    "blocking": list(outcome.blocking),
                }
            )
            retry_at = (
                moment + timedelta(minutes=5)
                if not outcome.ready and outcome.retryable
                else None
            )
            action_detail = {
                **outcome.to_dict(),
                **window,
                "retryable": outcome.retryable,
                "retry_at": retry_at.isoformat() if retry_at else "",
                "preparation": dict(outcome.detail.get("preparation") or {}),
            }
            action_key = _action_key(exchange, market.trading_date, "premarket")
            self._store.record_session_action(
                action_key=action_key,
                exchange=exchange,
                trading_date=market.trading_date,
                action="premarket",
                outcome=(
                    "ready"
                    if outcome.ready
                    else "retry"
                    if outcome.retryable
                    else "blocked"
                ),
                occurred_at=moment,
                detail=action_detail,
            )
            self._store.update_session_action(
                action_key=action_key,
                outcome=(
                    "ready"
                    if outcome.ready
                    else "retry"
                    if outcome.retryable
                    else "blocked"
                ),
                occurred_at=moment,
                detail=action_detail,
            )
            if not outcome.ready:
                save(
                    Lifecycle.BLOCKED,
                    last_action="premarket",
                    last_action_at=moment,
                    last_error="; ".join(outcome.blocking)[:2000],
                    next_action="retry_premarket" if outcome.retryable else "operator_review",
                    next_action_at=(
                        retry_at.isoformat() if retry_at is not None else None
                    ),
                )
                return self._row(exchange, market, state), actions

        if market.state in (MarketState.SCHEDULED_SESSION, MarketState.PRE_OPEN):
            authorization = self.authorization(exchange, moment)
            state["authorization_id"] = authorization.authorization_id
            if not authorization.allowed:
                save(
                    Lifecycle.AWAITING_AUTHORIZATION,
                    last_action="authorize",
                    last_action_at=moment,
                    last_error=authorization.reason[:2000],
                    next_action="await_authorization",
                    next_action_at=market.session_open or None,
                )
                self._event(
                    exchange,
                    market.trading_date,
                    kind="authorization",
                    outcome="blocked",
                    reason=f"{authorization.code}: {authorization.reason}",
                    payload=authorization.to_dict(),
                    moment=moment,
                )
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "authorize",
                        "outcome": "blocked",
                        "code": authorization.code,
                    }
                )
                return self._row(exchange, market, state), actions
            save(
                Lifecycle.PREPARED,
                last_action="authorize",
                last_action_at=moment,
                last_error="",
                next_action="await_open",
                next_action_at=market.session_open or None,
            )
            self._event(
                exchange,
                market.trading_date,
                kind="authorization",
                outcome="verified",
                reason=authorization.reason,
                payload=authorization.to_dict(),
                moment=moment,
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "prepare",
                    "outcome": "prepared",
                    "code": authorization.code,
                }
            )
            return self._row(exchange, market, state), actions

        # -- open session: activation, or supervision -----------------------
        if state.get("activated_at"):
            result = self._supervise(exchange, market, state, moment, actions)
            return result, actions
        return self._activate(exchange, market, state, moment, actions)

    # -- stages --------------------------------------------------------------

    def _premarket(self, exchange: str, moment: datetime) -> StageOutcome:
        hook = self.hooks.premarket
        if hook is None:
            return StageOutcome.not_configured(
                "premarket",
                "premarket readiness is not configured; activation is refused",
            )
        try:
            return hook(exchange, moment)
        except Exception as exc:  # noqa: BLE001 - a failed stage fails closed
            return StageOutcome.not_configured(
                "premarket",
                f"premarket readiness failed: {type(exc).__name__}: {exc}",
                retryable=True,
            )

    def _market_open(self, exchange: str, moment: datetime) -> StageOutcome:
        hook = self.hooks.market_open
        if hook is None:
            return StageOutcome.not_configured(
                "market_open",
                "market-open readiness is not configured; activation is refused",
            )
        try:
            return hook(exchange, moment)
        except Exception as exc:  # noqa: BLE001 - a failed stage fails closed
            return StageOutcome.not_configured(
                "market_open", f"market-open readiness failed: {type(exc).__name__}: {exc}"
            )

    def _activate(
        self,
        exchange: str,
        market: MarketStatus,
        state: dict[str, Any],
        moment: datetime,
        actions: list[dict[str, Any]],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        if market.reason_code == "OPEN_BEFORE_ACTIVATION_TARGET":
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.PREPARED.value,
                    "last_action": "await_activation_target",
                    "last_action_at": moment,
                    "last_error": "",
                    "next_action": "activate",
                    "next_action_at": moment + timedelta(minutes=1),
                }
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "activate",
                    "outcome": "before_activation_target",
                }
            )
            return self._row(exchange, market, state), actions
        remaining_minutes = (
            market.seconds_to_close / 60.0
            if market.seconds_to_close is not None
            else None
        )
        too_late = (
            remaining_minutes is not None
            and remaining_minutes < float(self.min_remaining_minutes)
        )
        if too_late:
            self._event(
                exchange,
                market.trading_date,
                kind="late_start",
                outcome="refused",
                reason=(
                    f"only {remaining_minutes:.1f} minutes remain before the close; "
                    f"the {self.min_remaining_minutes}-minute late-start floor is not met"
                ),
                moment=moment,
            )
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.CLOSED.value,
                    "last_action": "activate",
                    "last_action_at": moment,
                    "last_error": "LATE_START_TOO_LATE",
                    "closed_at": moment,
                    "next_action": "reconcile",
                    "next_action_at": None,
                }
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "activate",
                    "outcome": "late_start_refused",
                }
            )
            return self._row(exchange, market, state), actions

        # The authorization check is non-mutating.  Market-open readiness also
        # runs when financial authorization is absent: monitoring, pre-market
        # analysis and data readiness are operational, not financial, stages.
        authorization = self.authorization(exchange, moment)
        start = self.hooks.start
        monitoring = self.hooks.start_monitoring
        outcome = self._market_open(exchange, moment)
        self._event(
            exchange,
            market.trading_date,
            kind="market_open_readiness",
            outcome="ready" if outcome.ready else "blocked",
            reason="; ".join(outcome.blocking)[:2000],
            payload=outcome.to_dict(),
            moment=moment,
        )
        actions.append(
            {
                "exchange": exchange,
                "action": "market_open",
                "outcome": "ready" if outcome.ready else "blocked",
                "blocking": list(outcome.blocking),
                "deferred": len(outcome.deferred),
            }
        )
        if not outcome.ready:
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.BLOCKED.value,
                    "authorization_id": authorization.authorization_id,
                    "readiness_stage": outcome.stage,
                    "activation_ready": False,
                    "last_action": "market_open",
                    "last_action_at": moment,
                    "last_error": "; ".join(outcome.blocking)[:2000],
                    "next_action": "retry_market_open",
                    "next_action_at": moment + timedelta(minutes=1),
                }
            )
            return self._row(exchange, market, state), actions

        if not authorization.allowed:
            if monitoring is not None:
                monitoring_attempt = (
                    f"resume:{state.get('closed_at')}"
                    if state.get("closed_at")
                    else "initial"
                )
                monitoring_key = _action_key(
                    exchange,
                    market.trading_date,
                    f"activate-monitoring:{monitoring_attempt}",
                )
                claimed = self._store.record_session_action(
                    action_key=monitoring_key,
                    exchange=exchange,
                    trading_date=market.trading_date,
                    action="activate_monitoring",
                    outcome="claimed",
                    occurred_at=moment,
                    detail={"authorization": authorization.to_dict()},
                )
                if not claimed:
                    actions.append(
                        {
                            "exchange": exchange,
                            "action": "activate_monitoring",
                            "outcome": "already_claimed",
                        }
                    )
                    state["activation_ready"] = True
                    self._store.save_session_state(state)
                    return self._row(exchange, market, state), actions
                try:
                    started = dict(monitoring(exchange, moment) or {})
                    if str(started.get("mode") or "") != "monitoring":
                        raise OrchestrationError(
                            "the monitoring start hook did not report monitoring mode"
                        )
                except Exception as exc:  # noqa: BLE001 - failed start is reported
                    self._store.save_session_state(
                        {
                            **state,
                            "lifecycle": Lifecycle.BLOCKED.value,
                            "activation_ready": False,
                            "last_action": "activate_monitoring",
                            "last_action_at": moment,
                            "last_error": f"{type(exc).__name__}: {exc}"[:2000],
                            "next_action": "operator_review",
                        }
                    )
                    self._event(
                        exchange,
                        market.trading_date,
                        kind="activation",
                        outcome="failed",
                        reason=f"monitoring start failed: {type(exc).__name__}: {exc}",
                        payload={"mode": "monitoring"},
                        moment=moment,
                    )
                    actions.append(
                        {
                            "exchange": exchange,
                            "action": "activate_monitoring",
                            "outcome": "failed",
                        }
                    )
                    return self._row(exchange, market, state), actions
                self._store.save_session_state(
                    {
                        **state,
                        "lifecycle": Lifecycle.MONITORING.value,
                        "activation_mode": "monitoring",
                        "activation_ready": True,
                        "authorization_id": "",
                        "authorization_fingerprint": "",
                        "started_at": moment,
                        "activated_at": moment,
                        "closed_at": None,
                        "last_action": "activate_monitoring",
                        "last_action_at": moment,
                        "last_error": "",
                        "next_action": "supervise",
                        "next_action_at": moment + timedelta(minutes=1),
                    }
                )
                self._event(
                    exchange,
                    market.trading_date,
                    kind="activation",
                    outcome="monitoring_active",
                    reason=(
                        "market-open readiness passed; monitoring started "
                        "without financial authorization"
                    ),
                    payload={
                        "mode": "monitoring",
                        "start": started,
                        "authorization": authorization.to_dict(),
                    },
                    moment=moment,
                )
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "activate_monitoring",
                        "outcome": "monitoring_active",
                        "started": started,
                    }
                )
                return self._row(exchange, market, state), actions
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.AWAITING_AUTHORIZATION.value,
                    "authorization_id": "",
                    "authorization_fingerprint": "",
                    # Operational activation readiness is separate from the
                    # financial-execution permission.  It requires a configured
                    # start path, but not the financial grant.  The runtime still
                    # cannot start until the authorization check passes.
                    "activation_ready": start is not None,
                    "readiness_stage": outcome.stage,
                    "last_action": "authorize",
                    "last_action_at": moment,
                    "last_error": authorization.reason[:2000],
                    "next_action": "await_authorization",
                    "next_action_at": moment + timedelta(minutes=1),
                }
            )
            self._event(
                exchange,
                market.trading_date,
                kind="authorization",
                outcome="blocked",
                reason=f"{authorization.code}: {authorization.reason}",
                payload={
                    **authorization.to_dict(),
                    "operational_ready": True,
                    "market_open_stage": outcome.stage,
                },
                moment=moment,
            )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "authorize",
                    "outcome": "blocked",
                    "code": authorization.code,
                }
            )
            return self._row(exchange, market, state), actions

        if start is None:
            reason = "the runtime start path is not configured; activation is refused"
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.BLOCKED.value,
                    "authorization_id": authorization.authorization_id,
                    "activation_ready": False,
                    "last_action": "activate",
                    "last_action_at": moment,
                    "last_error": reason,
                    "next_action": "operator_review",
                }
            )
            self._event(
                exchange,
                market.trading_date,
                kind="activation",
                outcome="blocked",
                reason=reason,
                moment=moment,
            )
            actions.append(
                {"exchange": exchange, "action": "activate", "outcome": "blocked"}
            )
            return self._row(exchange, market, state), actions

        attempt = (
            f"resume:{state.get('closed_at')}" if state.get("closed_at") else "initial"
        )
        activation_key = _action_key(
            exchange, market.trading_date, f"activate:{attempt}"
        )
        claimed = self._store.record_session_action(
            action_key=activation_key,
            exchange=exchange,
            trading_date=market.trading_date,
            action="activate",
            outcome="claimed",
            occurred_at=moment,
            detail={"authorization_id": authorization.authorization_id},
        )
        if not claimed:
            existing = self._store.session_action(activation_key)
            actions.append(
                {
                    "exchange": exchange,
                    "action": "activate",
                    "outcome": "already_claimed",
                    "previous": (existing or {}).get("outcome", ""),
                }
            )
            state["activation_ready"] = True
            self._store.save_session_state(state)
            return self._row(exchange, market, state), actions
        try:
            started = dict(start(exchange, moment) or {})
        except Exception as exc:  # noqa: BLE001 - a failed start is reported, not raised
            self._store.save_session_state(
                {
                    **state,
                    "lifecycle": Lifecycle.BLOCKED.value,
                    "last_action": "activate",
                    "last_action_at": moment,
                    "last_error": f"{type(exc).__name__}: {exc}"[:2000],
                    "next_action": "operator_review",
                }
            )
            self._event(
                exchange,
                market.trading_date,
                kind="activation",
                outcome="failed",
                reason=f"{type(exc).__name__}: {exc}",
                moment=moment,
            )
            actions.append(
                {"exchange": exchange, "action": "activate", "outcome": "failed"}
            )
            return self._row(exchange, market, state), actions
        self._store.save_session_state(
            {
                **state,
                "lifecycle": Lifecycle.ACTIVE.value,
                "activation_ready": True,
                "authorization_id": authorization.authorization_id,
                "authorization_fingerprint": authorization.scope_fingerprint,
                "started_at": moment,
                "activated_at": moment,
                "closed_at": None,
                "last_action": "activate",
                "last_action_at": moment,
                "last_error": "",
                "next_action": "supervise",
                "next_action_at": moment + timedelta(minutes=1),
            }
        )
        self._event(
            exchange,
            market.trading_date,
            kind="activation",
            outcome="active",
            reason="market-open readiness and the operator authorization passed",
            payload={"start": started, "authorization": authorization.to_dict()},
            moment=moment,
        )
        actions.append(
            {
                "exchange": exchange,
                "action": "activate",
                "outcome": "active",
                "started": started,
            }
        )
        return self._row(exchange, market, state), actions

    def _supervise(
        self,
        exchange: str,
        market: MarketStatus,
        state: dict[str, Any],
        moment: datetime,
        actions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        status_hook = self.hooks.runtime_status
        if status_hook is None:
            state["last_action"] = "supervise"
            state["last_action_at"] = moment
            state["next_action"] = "supervise"
            state["next_action_at"] = moment + timedelta(minutes=1)
            self._store.save_session_state(state)
            return self._row(exchange, market, state)
        try:
            runtime = dict(status_hook(exchange) or {})
        except Exception as exc:  # noqa: BLE001 - an unreadable runtime fails closed
            runtime = {"error": f"{type(exc).__name__}: {exc}"}
        lease = runtime.get("lease") if isinstance(runtime.get("lease"), Mapping) else {}
        valid = bool(lease.get("valid")) if isinstance(lease, Mapping) else False
        mode = str(runtime.get("mode") or "")
        if valid and mode in ("autonomous", "monitoring"):
            # A revoked or expired grant must stop the autonomous runtime
            # immediately.  Monitoring has no financial path and must survive
            # an absent grant; its execution stage independently refuses every
            # non-autonomous mode.
            authorization = self.authorization(exchange, moment)
            if mode == "autonomous" and not authorization.allowed:
                stop = self.hooks.stop
                stop_detail: Mapping[str, Any] = {}
                if stop is not None:
                    try:
                        stop_detail = dict(
                            stop(
                                exchange,
                                moment,
                                "operator authorization is no longer valid",
                            )
                            or {}
                        )
                    except Exception as exc:  # noqa: BLE001 - reported, not raised
                        stop_detail = {"error": f"{type(exc).__name__}: {exc}"}
                reason = f"{authorization.code}: {authorization.reason}"
                state.update(
                    {
                        "lifecycle": Lifecycle.BLOCKED.value,
                        "authorization_id": authorization.authorization_id,
                        "activated_at": None,
                        "last_action": "authorize",
                        "last_action_at": moment,
                        "last_error": reason[:2000],
                        "next_action": "operator_review",
                        "next_action_at": None,
                    }
                )
                self._store.save_session_state(state)
                self._event(
                    exchange,
                    market.trading_date,
                    kind="authorization",
                    outcome="blocked",
                    reason=reason,
                    payload={"authorization": authorization.to_dict(), "stop": stop_detail},
                    moment=moment,
                )
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "authorize",
                        "outcome": "blocked",
                        "code": authorization.code,
                    }
                )
                return self._row(exchange, market, state)

            cycle_hook = self.hooks.cycle
            cycle: dict[str, Any] = {}
            if cycle_hook is not None:
                try:
                    cycle = dict(cycle_hook(exchange, moment) or {})
                except Exception as exc:  # noqa: BLE001 - one exchange must not crash the tick
                    cycle = {
                        "ok": False,
                        "executed": False,
                        "status": "failed",
                        "errors": [f"{type(exc).__name__}: {exc}"],
                    }
            executed = bool(cycle.get("executed"))
            cycle_status = str(
                cycle.get("status") or ("idle" if not cycle else "unknown")
            )
            cycle_errors = [
                str(item) for item in cycle.get("errors") or () if str(item)
            ]
            refused = cycle_status in ("refused", "blocked", "failed")
            failed = cycle_status == "failed" or bool(cycle_errors)
            state.update(
                {
                    "last_action": "cycle" if executed else "supervise",
                    "last_action_at": moment,
                    "last_error": (
                        "; ".join(cycle_errors)[:2000] if refused or failed else ""
                    ),
                    "next_action": "operator_review" if refused else "supervise",
                    "next_action_at": (
                        None if refused else moment + timedelta(minutes=1)
                    ),
                }
            )
            if refused:
                state["lifecycle"] = Lifecycle.BLOCKED.value
            elif mode == "monitoring":
                state["lifecycle"] = Lifecycle.MONITORING.value
            else:
                state["lifecycle"] = Lifecycle.ACTIVE.value
            self._store.save_session_state(state)
            if executed or cycle_status not in ("idle", "not_due"):
                summary = {
                    key: cycle.get(key)
                    for key in (
                        "status",
                        "executed",
                        "monitoring_cycle_id",
                        "monitoring_error_code",
                        "decision_run_id",
                        "decision_status",
                        "decision_error_code",
                        "discovered",
                        "processed",
                        "execution_counts",
                    )
                }
                self._event(
                    exchange,
                    market.trading_date,
                    kind="cycle",
                    outcome=cycle_status,
                    reason=(
                        "; ".join(cycle_errors)[:2000]
                        or str(cycle.get("reason") or "the decision pipeline ran")
                    ),
                    payload={"cycle": summary, "errors": cycle_errors[:10]},
                    moment=moment,
                )
            actions.append(
                {
                    "exchange": exchange,
                    "action": "cycle",
                    "outcome": cycle_status,
                    "executed": executed,
                    "monitoring_cycle_id": str(
                        cycle.get("monitoring_cycle_id") or ""
                    ),
                    "decision_run_id": str(cycle.get("decision_run_id") or ""),
                    "decision_status": str(cycle.get("decision_status") or ""),
                    "errors": cycle_errors[:10],
                }
            )
            return self._row(exchange, market, state)
        reason = (
            "the runtime lease is no longer valid"
            if not runtime.get("error")
            else f"the runtime could not be read: {runtime.get('error')}"
        )
        self._event(
            exchange,
            market.trading_date,
            kind="supervision",
            outcome="blocked",
            reason=reason,
            payload=runtime,
            moment=moment,
        )
        state.update(
            {
                "lifecycle": Lifecycle.BLOCKED.value,
                "last_action": "supervise",
                "last_action_at": moment,
                "last_error": reason[:2000],
                "next_action": "operator_review",
            }
        )
        self._store.save_session_state(state)
        actions.append(
            {"exchange": exchange, "action": "supervise", "outcome": "blocked"}
        )
        return self._row(exchange, market, state)

    def _close_and_reconcile(
        self,
        exchange: str,
        market: MarketStatus,
        state: dict[str, Any],
        moment: datetime,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        actions: list[dict[str, Any]] = []
        activated = bool(state.get("activated_at"))
        if activated and not state.get("closed_at"):
            stop = self.hooks.stop
            stop_detail: Mapping[str, Any] = {}
            if stop is not None:
                try:
                    stop_detail = dict(stop(exchange, moment, "market close") or {})
                except Exception as exc:  # noqa: BLE001 - a failed stop is reported
                    stop_detail = {"error": f"{type(exc).__name__}: {exc}"}
            self._store.record_session_action(
                action_key=_action_key(exchange, market.trading_date, "stop"),
                exchange=exchange,
                trading_date=market.trading_date,
                action="stop",
                outcome="stopped" if not stop_detail.get("error") else "failed",
                occurred_at=moment,
                detail=stop_detail,
            )
            state["closed_at"] = moment
            self._event(
                exchange,
                market.trading_date,
                kind="market_close",
                outcome="stopped",
                reason="new decisions stopped at the verified session close",
                payload=stop_detail,
                moment=moment,
            )
            actions.append(
                {"exchange": exchange, "action": "close", "outcome": "stopped"}
            )
        reconcile = self.hooks.reconcile
        reconcile_detail: Mapping[str, Any] = {}
        reconcile_new = False
        if reconcile is not None:
            already = self._store.session_action(
                _action_key(exchange, market.trading_date, "reconcile")
            )
            if already is not None:
                reconcile_detail = dict(already.get("detail") or {})
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "reconcile",
                        "outcome": "already_recorded",
                    }
                )
            else:
                try:
                    reconcile_detail = dict(reconcile(exchange, moment) or {})
                except Exception as exc:  # noqa: BLE001 - reported, not raised
                    reconcile_detail = {"error": f"{type(exc).__name__}: {exc}"}
                self._store.record_session_action(
                    action_key=_action_key(exchange, market.trading_date, "reconcile"),
                    exchange=exchange,
                    trading_date=market.trading_date,
                    action="reconcile",
                    outcome="passed" if not reconcile_detail.get("error") else "failed",
                    occurred_at=moment,
                    detail=reconcile_detail,
                )
                reconcile_new = True
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "reconcile",
                        "outcome": "passed"
                        if not reconcile_detail.get("error")
                        else "failed",
                    }
                )
        ingest = self.hooks.ingest
        ingest_detail: Mapping[str, Any] = {}
        ingest_new = False
        ingest_pending = False
        if ingest is not None:
            ingest_key = _action_key(exchange, market.trading_date, "ingest_official")
            existing_ingest = self._store.session_action(ingest_key)
            ingest_done = (
                str((existing_ingest or {}).get("outcome") or "") == "passed"
            )
            if existing_ingest is not None:
                ingest_detail = dict(existing_ingest.get("detail") or {})
            local_now = moment.astimezone(ZoneInfo("Asia/Kolkata"))
            if not ingest_done and local_now.time() >= time(18, 0):
                try:
                    ingest_detail = dict(ingest(exchange, moment) or {})
                except Exception as exc:  # noqa: BLE001 - reported, not raised
                    ingest_detail = {"error": f"{type(exc).__name__}: {exc}"}
                status = str(ingest_detail.get("status") or "")
                # A deferred or backed-off attempt has not performed the import;
                # do not turn it into another post-close audit event every tick.
                if status not in {
                    "deferred",
                    "backoff",
                    "PENDING_PUBLICATION",
                    "not_applicable",
                    "deferred_operator",
                }:
                    ingest_new = True
                    actions.append(
                        {
                            "exchange": exchange,
                            "action": "ingest_daily",
                            "outcome": status or "recorded",
                        }
                    )
            elif not ingest_done:
                ingest_pending = True
        lifecycle = (
            Lifecycle.RECONCILED if reconcile is not None else Lifecycle.CLOSED
        )
        # Once the close has been recorded, a later tick is a read-only
        # duplicate until the official ingest window opens.  Re-emitting the
        # reconciliation event every interval would falsely look like repeated
        # reconciliation and would grow the audit log without bound.
        if not reconcile_new and not ingest_new and state.get("lifecycle") in {
            Lifecycle.RECONCILED.value,
            Lifecycle.CLOSED.value,
        }:
            return self._row(exchange, market, state), actions
        publication_at = datetime.combine(
            moment.astimezone(ZoneInfo("Asia/Kolkata")).date(),
            time(18, 0),
            tzinfo=ZoneInfo("Asia/Kolkata"),
        ).astimezone(UTC)
        state.update(
            {
                "lifecycle": lifecycle.value,
                "reconciled_at": moment if reconcile is not None else None,
                "last_action": "reconcile" if reconcile is not None else "close",
                "last_action_at": moment,
                "last_error": str(
                    reconcile_detail.get("error") or ingest_detail.get("error") or ""
                )[:2000],
                "next_action": "ingest_official" if ingest_pending else "next_session",
                "next_action_at": (
                    publication_at.isoformat()
                    if ingest_pending
                    else market.next_session_open or None
                ),
            }
        )
        self._store.save_session_state(state)
        self._event(
            exchange,
            market.trading_date,
            kind="reconciliation",
            outcome=lifecycle.value,
            reason="post-close reconciliation recorded",
            payload={
                "reconcile": reconcile_detail,
                "ingest": ingest_detail,
            },
            moment=moment,
        )
        return self._row(exchange, market, state), actions

    def _stop_and_close(
        self,
        exchange: str,
        market: MarketStatus,
        state: dict[str, Any],
        moment: datetime,
        lifecycle: Lifecycle,
        *,
        reason: str,
        reconcile: bool = True,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        actions: list[dict[str, Any]] = []
        if state.get("activated_at") and not state.get("closed_at"):
            stop = self.hooks.stop
            if stop is not None:
                try:
                    detail = dict(stop(exchange, moment, reason) or {})
                except Exception as exc:  # noqa: BLE001
                    detail = {"error": f"{type(exc).__name__}: {exc}"}
                actions.append(
                    {
                        "exchange": exchange,
                        "action": "stop_new_decisions",
                        "outcome": "failed" if detail.get("error") else "stopped",
                    }
                )
            state["closed_at"] = moment
        state.update(
            {
                "lifecycle": lifecycle.value,
                # A halted or emergency-closed day must re-activate from scratch
                # after a verified reopening; the durable activation claim for
                # ``closed_at`` keeps that second start idempotent.
                "activated_at": None,
                "activation_ready": False,
                "last_action": "stop_new_decisions",
                "last_action_at": moment,
                "last_error": "" if reconcile else reason[:2000],
                "next_action": "monitor_reopening" if reconcile else "operator_review",
            }
        )
        self._store.save_session_state(state)
        self._event(
            exchange,
            market.trading_date,
            kind="protective_stop",
            outcome=lifecycle.value,
            reason=reason,
            moment=moment,
        )
        return self._row(exchange, market, state), actions

    # -- helpers -------------------------------------------------------------

    def _runtime_snapshot(self, exchange: str) -> Mapping[str, Any]:
        hook = self.hooks.runtime_status
        if hook is None:
            return {"available": False, "reason": "no runtime status provider"}
        try:
            return dict(hook(exchange) or {})
        except Exception as exc:  # noqa: BLE001 - a read failure is reported
            return {"available": False, "error": f"{type(exc).__name__}: {exc}"}

    def _event(
        self,
        exchange: str,
        trading_date: str,
        *,
        kind: str,
        outcome: str,
        reason: str,
        moment: datetime,
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        self._store.append_session_event(
            kind=kind,
            occurred_at=moment,
            exchange=exchange,
            trading_date=trading_date,
            outcome=outcome,
            reason=reason,
            payload=payload,
        )

    @staticmethod
    def _readiness_blockers(
        day: Mapping[str, Any],
        authorization: AuthorizationOutcome,
        operational_ready: bool,
    ) -> list[str]:
        blockers: list[str] = []
        if not day.get("premarket_ready"):
            blockers.append("premarket_not_ready")
        if not operational_ready:
            blockers.append("operational_dependencies_not_ready")
        if not authorization.allowed:
            blockers.append(f"authorization:{authorization.code}")
        if day.get("lifecycle") == Lifecycle.BLOCKED.value and not day.get("activation_ready"):
            blockers.append("activation_stage_blocked")
        return list(dict.fromkeys(blockers))

    def _row(
        self, exchange: str, market: MarketStatus, state: Mapping[str, Any]
    ) -> dict[str, Any]:
        # Read back what was durably saved, so the tick reports the lifecycle a
        # restart would see rather than this call's in-memory copy.
        stored = self._store.session_state(exchange, market.trading_date) or state
        return {
            "exchange": exchange,
            "state": market.state.value,
            "phase": market.phase.value,
            "trading_date": market.trading_date,
            "lifecycle": str(stored.get("lifecycle") or Lifecycle.IDLE.value),
            "premarket_ready": bool(stored.get("premarket_ready")),
            "operational_ready": bool(stored.get("premarket_ready")),
            "activation_ready": bool(stored.get("activation_ready")),
            "authorization_ready": bool(stored.get("authorization_id")),
            "activation_mode": str(stored.get("activation_mode") or ""),
            "financial_execution_ready": bool(
                stored.get("activated_at") and stored.get("authorization_id")
            ),
            "activated_at": stored.get("activated_at"),
            "blocking": [],
            "reason": str(stored.get("last_error") or market.reason),
            "next_action": str(stored.get("next_action") or ""),
            "next_action_at": stored.get("next_action_at"),
        }


def orchestration_contract() -> dict[str, Any]:
    """The orchestrator's declared ownership and safety rules."""

    return {
        "owner": "novacontrol.novamarket.autonomy.orchestrator.SessionOrchestrator",
        "authority": "one autonomous daily session lifecycle per exchange",
        "market_status_first": True,
        "weekday_is_trading_day": False,
        "exchanges_independent": True,
        "one_shot_actions_are_idempotent": True,
        "restart_recomputes_phase": True,
        "duplicate_runtime_prevented_by": "AT-01 durable lease",
        "duplicate_cycle_prevented_by": "AT-01 one-active-cycle index",
        "decision_authority": "AT-03 after AT-02 monitoring",
        "risk_authority": "NM-08",
        "execution_authority": "NM-10 paper execution",
        "live_trading": False,
        "broker_connected": False,
        "paper_only": True,
        "requires_persistent_authorization": True,
        "operational_readiness_separate_from_financial_authorization": True,
        "non_financial_monitoring_requires_authorization": False,
        "late_start_floor_minutes": 20,
        "never": [
            "start a runtime on a non-trading day",
            "request a live quote for a closed exchange",
            "activate one exchange from another's readiness",
            "manufacture an authorization",
            "generate a decision because the clock reached 09:30",
        ],
    }


__all__ = [
    "AuthorizationOutcome",
    "ExchangePlan",
    "Lifecycle",
    "OrchestrationError",
    "OrchestratorHooks",
    "SessionOrchestrator",
    "StageOutcome",
    "TickResult",
    "orchestration_contract",
]

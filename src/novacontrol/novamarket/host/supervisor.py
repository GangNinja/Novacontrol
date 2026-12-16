"""The persistent host loop: one lock, one campaign, durable lifecycle state."""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from novacontrol.novamarket.autonomy.authorization import parse_time
from novacontrol.novamarket.autonomy.campaign import Campaign
from novacontrol.novamarket.autonomy.models import (
    BROKER_CONNECTED,
    LIVE_TRADING,
    PAPER_ONLY,
)
from novacontrol.novamarket.host.config import HostConfig
from novacontrol.novamarket.host.lock import AlreadyRunning, SingleInstanceLock, pid_alive
from novacontrol.novamarket.host.os_service import set_autostart
from novacontrol.novamarket.host.store import HostStore

STALE_HEARTBEAT_MIN_SECONDS = 60.0


def _utcnow(clock: datetime | None = None) -> datetime:
    return clock or datetime.now(UTC)


def _age_seconds(value: str, now: datetime) -> float | None:
    moment = parse_time(value)
    if moment is None:
        return None
    return (now - moment).total_seconds()


@dataclass(frozen=True, slots=True)
class ServiceStatus:
    """Read-only service status composed from persisted state."""

    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return dict(self.payload)


class HostService:
    """One authoritative orchestration process for the configured campaign."""

    def __init__(
        self,
        config: HostConfig,
        *,
        clock: datetime | None = None,
        campaign: Campaign | None = None,
        store: HostStore | None = None,
        lock: SingleInstanceLock | None = None,
    ) -> None:
        self.config = config
        self._pinned_now = clock
        self._campaign = campaign
        self._store = store
        self._lock = lock or SingleInstanceLock(config.lock_path)
        self._stop_event = threading.Event()
        self._restart_requested = False
        self._exit_reason = ""
        self._started_at: datetime | None = None
        # Renewal failure is a state, not a per-tick event.  The journal keeps
        # one transition record instead of one row every 15 seconds.
        self._lease_failure_active = False

    # -- helpers --------------------------------------------------------------

    def _now(self) -> datetime:
        return _utcnow(self._pinned_now)

    def _service(self) -> Campaign:
        if self._campaign is None:
            self._campaign = Campaign(
                list(self.config.stores),
                enable_runtime_actions=self.config.runtime_actions,
                enable_monitoring_actions=self.config.monitoring_actions,
                enable_ingest_actions=self.config.ingest_actions,
                clock=self._pinned_now,
                autonomous_ingest_since=self._started_at,
            )
        return self._campaign

    def _state(self) -> HostStore:
        if self._store is None:
            self._store = HostStore(self.config.db_path)
        return self._store

    def _log(self, message: str) -> None:
        """One JSON line per lifecycle event; never a credential."""

        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"at": self._now().isoformat(), "event": message})
        try:
            with self.config.log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            pass

    # -- recovery -------------------------------------------------------------

    def _recover(self, previous: dict[str, Any], now: datetime) -> dict[str, Any]:
        status = str(previous.get("status") or "stopped")
        previous_pid = int(previous.get("pid") or 0)
        if status not in ("running", "starting", "recovering", "stopping"):
            return {"recovered": False, "previous_status": status}
        campaign = self._service()
        runtime = campaign.recover()
        payload = {
            "recovered": True,
            "previous_status": status,
            "previous_pid": previous_pid,
            "previous_pid_alive": pid_alive(previous_pid),
            "previous_heartbeat_at": previous.get("heartbeat_at", ""),
            "downtime_seconds": _age_seconds(str(previous.get("heartbeat_at") or ""), now),
            "runtime": runtime,
        }
        self._state().record("service.recovered", payload, now=now)
        self._state().set_state(
            now,
            recovered_at=now.isoformat(),
            recovery_count=int(previous.get("recovery_count") or 0) + 1,
        )
        self._log("service.recovered")
        return payload

    def _mirror_schedule_events(self, now: datetime) -> int:
        """Copy new schedule.late and schedule.missed session rows to the host journal.

        The session journal stays the only source. The host journal, which the
        Service page reads, gets one copy per session row. The key is the
        exchange and session row sequence, so repeated ticks and restarts
        never add a second copy.
        """

        copied = 0
        try:
            rows = self._service().session_events_for_mirror(limit=200)
        except Exception as exc:  # noqa: BLE001 - mirroring must not stop the tick
            self._log(f"schedule mirror skipped: {type(exc).__name__}: {exc}")
            return copied
        store = self._state()
        for row in reversed(rows):
            kind = str(row.get("kind") or "")
            if kind not in ("schedule.late", "schedule.missed"):
                continue
            seq = int(row.get("seq") or 0)
            mic = str(row.get("exchange") or "")
            # Each exchange has its own session store, so seq restarts per exchange.
            if seq <= 0 or not store.mark_once(f"mirror:{mic}:{seq}", now):
                continue
            store.record(
                kind,
                {
                    "source": "session_journal",
                    "session_seq": seq,
                    "trading_date": str(row.get("trading_date") or ""),
                    "occurred_at": str(row.get("occurred_at") or ""),
                    "outcome": str(row.get("outcome") or ""),
                    "reason": str(row.get("reason") or ""),
                    "payload": row.get("payload") or {},
                },
                exchange=str(row.get("exchange") or ""),
                now=now,
            )
            copied += 1
        return copied

    def _journal_missed(self, now: datetime) -> list[dict[str, Any]]:
        """Detect missed scheduled operations; never replay them as current."""

        missed: list[dict[str, Any]] = []
        try:
            states = self._service().session_states(limit=10)
        except Exception as exc:  # noqa: BLE001 - recovery must still start
            self._state().record(
                "schedule.scan_failed",
                {"error": f"{type(exc).__name__}: {exc}"},
                now=now,
            )
            return missed
        for state in states:
            due = parse_time(state.get("next_action_at"))
            if due is None or due >= now:
                continue
            if (now - due).total_seconds() < self.config.interval_seconds:
                continue
            action = str(state.get("next_action") or "unknown")
            day = str(state.get("trading_date") or "")
            mic = str(state.get("exchange") or "")
            due_at = due.isoformat()
            # A missed occurrence is identified by the exchange, action and
            # due time.  The source trading date is deliberately excluded:
            # several stale rows (for example both weekend dates) can point at
            # the same next-session deadline, and that is one missed operation.
            key = f"missed:{mic}:{action}:{due_at}"
            store = self._state()
            if store.has_missed_notice(
                exchange=mic, action=action, due_at=due_at
            ):
                # Keep the legacy audit row(s), but backfill the stable mark so
                # a future scan does not check the journal again.
                store.mark_once(key, now)
                continue
            if not store.mark_once(key, now):
                continue
            entry = {
                "exchange": mic,
                "trading_date": day,
                "action": action,
                "due_at": due_at,
                "lateness_seconds": round((now - due).total_seconds(), 3),
                "replayed": False,
            }
            store.record("schedule.missed", entry, exchange=mic, now=now)
            self._log(f"schedule.missed {mic} {action} at {due_at}")
            missed.append(entry)
        return missed

    # -- controls -------------------------------------------------------------

    def _consume_controls(self, now: datetime) -> bool:
        """Apply queued operator controls; returns False when stopping."""

        keep_running = True
        store = self._state()
        started_at = parse_time(store.state().get("started_at"))
        for request in store.pending_requests():
            action = request["action"]
            result: dict[str, Any]
            requested_at = parse_time(request.get("requested_at"))
            if (
                action in ("stop", "restart")
                and started_at is not None
                and (requested_at is None or requested_at < started_at)
            ):
                store.consume(
                    request["request_id"],
                    result={
                        "status": "expired",
                        "reason": "the request targeted a previous host process",
                    },
                    now=now,
                )
                store.record(
                    "control.expired",
                    {"request": request},
                    now=now,
                )
                continue
            if action == "stop":
                self._exit_reason = request.get("reason") or "operator stop"
                result = {"status": "stopping", "reason": self._exit_reason}
                keep_running = False
            elif action == "restart":
                self._exit_reason = request.get("reason") or "operator restart"
                self._restart_requested = True
                result = {"status": "restarting", "reason": self._exit_reason}
                keep_running = False
            elif action in ("enable_autostart", "disable_autostart"):
                result = set_autostart(
                    self.config,
                    enabled=action == "enable_autostart",
                    actor=str(request.get("actor") or "operator"),
                )
            else:
                result = {"status": "ignored", "reason": f"unsupported action {action}"}
            store.consume(request["request_id"], result=result, now=now)
            store.record(
                "control.applied",
                {"request": request, "result": result},
                now=now,
            )
            self._log(f"control.{action}")
        return keep_running

    # -- run ------------------------------------------------------------------

    def run(
        self,
        *,
        max_ticks: int | None = None,
        install_signals: bool = True,
    ) -> dict[str, Any]:
        now = self._now()
        self._started_at = now
        try:
            self._lock.acquire()
        except AlreadyRunning as exc:
            with contextlib.suppress(Exception):
                self._state().record(
                    "service.duplicate_refused",
                    {"owner": exc.owner, "pid": os.getpid()},
                    now=now,
                )
            return {
                "ok": False,
                "status": "duplicate",
                "reason": str(exc),
                "exit_code": 3,
                "restart": False,
            }
        store = self._state()
        previous = store.state()
        recovered = self._recover(previous, now)
        missed = self._journal_missed(now) if recovered.get("recovered") else []
        store.set_state(
            now,
            service_id=f"svc_{os.getpid()}_{int(now.timestamp())}",
            status="starting",
            pid=os.getpid(),
            started_at=now.isoformat(),
            heartbeat_at=now.isoformat(),
            last_exit_reason="",
            last_error="",
        )
        store.record(
            "service.starting",
            {
                "pid": os.getpid(),
                "interval_seconds": self.config.interval_seconds,
                "runtime_actions": self.config.runtime_actions,
                "monitoring_actions": self.config.monitoring_actions,
                "ingest_actions": self.config.ingest_actions,
                "capabilities": self.config.effective_capabilities(),
                "stores": [mic for mic, _ in self.config.stores],
                "recovered": recovered,
                "missed": missed,
            },
            now=now,
        )
        self._log("service.starting")

        signal_event = self._stop_event
        previous_signal_handlers: dict[int, Any] = {}
        if install_signals and threading.current_thread() is threading.main_thread():
            def _handle(signum: int, _frame: Any) -> None:
                self._exit_reason = f"signal {signum}"
                signal_event.set()

            for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
                value = getattr(signal, name, None)
                if value is None:
                    continue
                with contextlib.suppress(ValueError, OSError):
                    previous_signal_handlers[value] = signal.signal(value, _handle)

        running = True
        ticks = 0
        first_success = False
        failures = 0
        try:
            while running and not signal_event.is_set():
                now = self._now()
                if not self._consume_controls(now):
                    running = False
                    break
                try:
                    renewed = self._service().heartbeat()
                    if renewed and any(value is False for value in renewed.values()):
                        if not self._lease_failure_active:
                            store.record(
                                "lease.renewal_failed",
                                {"renewed": renewed},
                                now=now,
                            )
                            self._lease_failure_active = True
                    elif renewed:
                        if self._lease_failure_active:
                            store.record(
                                "lease.renewal_recovered",
                                {"renewed": renewed},
                                now=now,
                            )
                        self._lease_failure_active = False
                    previous = store.state()
                    result = self._service().tick()
                    self._mirror_schedule_events(now)
                    next_operation = self._service().next_operation()
                    cycles: list[dict[str, Any]] = [
                        cycle
                        for row in result.get("results", ())
                        if isinstance(row, dict)
                        for cycle in (row.get("cycle"),)
                        if isinstance(cycle, dict)
                    ]
                    executed = [row for row in cycles if row.get("executed")]
                    cycle_errors = [
                        f"{str(row.get('exchange') or '')}: {str(row.get('outcome') or '')}"
                        for row in cycles
                        if str(row.get("outcome") or "")
                        in ("failed", "refused", "blocked")
                    ]
                    error = ""
                    if not result.get("ok"):
                        error = "one or more exchanges reported a blocking condition"
                    if cycle_errors:
                        error = "; ".join(cycle_errors)[:2000]
                    # An active lease is not a cycle: last_cycle_at advances only
                    # when a monitoring cycle was actually recorded.
                    last_cycle_at = (
                        now.isoformat()
                        if executed
                        else str(previous.get("last_cycle_at") or "")
                    )
                    store.set_state(
                        now,
                        status="running",
                        heartbeat_at=now.isoformat(),
                        last_cycle_at=last_cycle_at,
                        last_error=error,
                        next_operation_at=str(next_operation.get("at") or ""),
                        next_operation=str(next_operation.get("action") or ""),
                        last_successful_start=(
                            now.isoformat()
                            if not first_success
                            else str(store.state().get("last_successful_start") or "")
                        ),
                    )
                    if not first_success:
                        first_success = True
                        store.record(
                            "service.ready",
                            {"pid": os.getpid(), "next_operation": next_operation},
                            now=now,
                        )
                        self._log("service.ready")
                    failures = 0
                    ticks += 1
                    if max_ticks is not None and ticks >= max_ticks:
                        break
                except Exception as exc:  # noqa: BLE001 - the loop must survive one bad tick
                    failures += 1
                    now = self._now()
                    message = f"{type(exc).__name__}: {exc}"
                    store.set_state(
                        now,
                        status="degraded",
                        heartbeat_at=now.isoformat(),
                        last_error=message[:2000],
                    )
                    if store.mark_once(
                        f"cycle_failed:{now.strftime('%Y-%m-%dT%H:%M')}", now
                    ):
                        store.record("cycle.failed", {"error": message}, now=now)
                        self._log("cycle.failed")
                    if failures >= 10:
                        store.record(
                            "service.failing_closed",
                            {"consecutive_failures": failures, "error": message},
                            now=now,
                        )
                        break
                if max_ticks is None or ticks < max_ticks:
                    wait = min(
                        float(self.config.interval_seconds) * min(2 ** max(0, failures - 1), 8),
                        5.0 if max_ticks is not None else 300.0,
                    )
                    if signal_event.wait(wait):
                        break
        finally:
            now = self._now()
            store.set_state(now, status="stopping")
            store.record("service.stopping", {"reason": self._exit_reason}, now=now)
            self._log("service.stopping")
            shutdown = self._service().shutdown(reason=self._exit_reason or "service shutdown")
            now = self._now()
            store.set_state(
                now,
                status="stopped",
                heartbeat_at=now.isoformat(),
                last_stop_at=now.isoformat(),
                last_exit_reason=self._exit_reason or "graceful stop",
            )
            store.record(
                "service.stopped",
                {"reason": self._exit_reason, "shutdown": shutdown},
                now=now,
            )
            self._log("service.stopped")
            for signum, handler in previous_signal_handlers.items():
                with contextlib.suppress(ValueError, OSError):
                    signal.signal(signum, handler)
            with contextlib.suppress(Exception):
                self._service().close()
            if self._store is not None:
                with contextlib.suppress(Exception):
                    self._store.close()
                self._store = None
            self._lock.release()
        return {
            "ok": True,
            "status": "restarting" if self._restart_requested else "stopped",
            "ticks": ticks,
            "exit_reason": self._exit_reason,
            "restart": self._restart_requested,
            "exit_code": 0,
        }

# -- durable status ---------------------------------------------------------


def service_status(
    config: HostConfig,
    *,
    now: datetime | None = None,
    include_autostart: bool = True,
) -> ServiceStatus:
    """Compose the truth from persisted state, never from configuration alone."""

    moment = _utcnow(now)
    state: dict[str, Any]
    events: list[dict[str, Any]]
    requests: list[dict[str, Any]]
    if config.db_path.exists():
        # A status read must never open the service database read-write: doing
        # so lets SQLite checkpoint and delete a live WAL as a side effect.
        store = HostStore(config.db_path, read_only=True)
        try:
            state = store.state()
            events = store.events(limit=60)
            requests = store.requests(limit=30)
        finally:
            store.close()
    else:
        state = {"id": 1, "status": "stopped"}
        events = []
        requests = []
    raw_status = str(state.get("status") or "stopped")
    effective = raw_status
    state_pid = int(state.get("pid") or 0)
    heartbeat_age = _age_seconds(str(state.get("heartbeat_at") or ""), moment)
    alive = pid_alive(state_pid)
    stale_after = max(STALE_HEARTBEAT_MIN_SECONDS, config.interval_seconds * 3.0)
    status_reason = ""
    if effective in ("running", "starting", "recovering", "stopping"):
        if not alive:
            effective = "stopped"
            status_reason = "the recorded process is not alive"
        elif heartbeat_age is None or heartbeat_age > stale_after:
            effective = "unresponsive"
            status_reason = "the persisted heartbeat is older than the stale threshold"

    campaign: Campaign | None = None
    exchange_rows: list[dict[str, Any]] = []
    plans: list[dict[str, Any]] = []
    next_operation: dict[str, Any] = {
        "action": state.get("next_operation") or "",
        "at": state.get("next_operation_at") or "",
    }
    authorization: dict[str, Any] = {"per_exchange": [], "checks": [], "grants": {}}
    recent_actions: list[dict[str, Any]] = []
    preparation: dict[str, dict[str, Any]] = {}
    try:
        campaign = Campaign(list(config.stores), read_only=True, clock=moment)
        plan_rows = campaign.exchange_plans()
        plans = plan_rows
        try:
            day_status = campaign.status()
            day_rows = [
                item
                for store_status in day_status.get("exchanges", ())
                for item in store_status.get("exchanges", ())
            ]
        except Exception as exc:  # noqa: BLE001 - plans still describe the day
            day_rows = []
            day_status = {"error": f"{type(exc).__name__}: {exc}"}
        for row in plan_rows:
            mic = str(row.get("exchange") or "")
            exchange: dict[str, Any] = next(
                (item for item in day_rows if item.get("exchange") == mic),
                {},
            )
            day = dict(exchange.get("day") or {})
            runtime = dict(exchange.get("runtime") or {})
            check = dict(exchange.get("authorization") or {})
            authorization["checks"].append(
                {
                    "exchange": mic,
                    "verdict": exchange.get("authorization"),
                }
            )
            try:
                from novacontrol.novamarket.host.pipeline import pipeline_snapshot

                pipeline = pipeline_snapshot(
                    config.stores_by_mic().get(mic, ""), mic=mic, now=moment
                )
            except Exception as exc:  # noqa: BLE001 - status must still render
                pipeline = {
                    "exchange": mic,
                    "available": False,
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            exchange_rows.append(
                {
                    "exchange": mic,
                    "plan": row,
                    "market": (
                        day.get("market_payload") or exchange.get("market") or {}
                    ),
                    "day": day,
                    "runtime": runtime,
                    "authorization": check,
                    "pipeline": pipeline,
                    "preparation": preparation.get(mic, {}),
                }
            )
            authorization["per_exchange"].append({"exchange": mic, **check})
        with contextlib.suppress(Exception):
            next_operation = campaign.next_operation()
        with contextlib.suppress(Exception):
            authorization["grants"] = campaign.authorizations()
        with contextlib.suppress(Exception):
            recent_actions = [
                action
                for mic in campaign.mics
                for action in campaign.recent_actions(mic, limit=20)
            ]
            for action in sorted(
                recent_actions,
                key=lambda item: str(item.get("occurred_at") or ""),
                reverse=True,
            ):
                mic = str(action.get("exchange") or "")
                if not mic or mic in preparation:
                    continue
                if str(action.get("action") or "") != "premarket":
                    continue
                detail = dict(action.get("detail") or {})
                body = detail.get("preparation")
                if isinstance(body, dict) and body:
                    prep = dict(body)
                else:
                    # Older premarket actions stored the readiness report one
                    # level down (``detail.detail``) and did not embed a
                    # ``preparation`` object.  Expose only the fields the card
                    # needs; missing refresh/proposal data stays absent.
                    nested = detail.get("detail")
                    nested = nested if isinstance(nested, dict) else {}
                    blocking = [
                        str(item)
                        for item in (detail.get("blocking") or nested.get("blocking") or ())
                    ]
                    counts = detail.get("counts") or nested.get("counts") or {}
                    prep = {
                        **detail,
                        "verdict": detail.get("verdict") or action.get("outcome") or "",
                        "generated_at": (
                            detail.get("generated_at")
                            or nested.get("generated_at")
                            or str(action.get("occurred_at") or "")
                        ),
                        "reasons": blocking,
                        "readiness": {
                            "counts": dict(counts),
                            "blocking": blocking,
                        },
                        "automated": True,
                        "operator_approval": False,
                    }
                prep["session_action_outcome"] = str(action.get("outcome") or "")
                prep["session_action_at"] = str(action.get("occurred_at") or "")
                # Premarket timing (NM-AUD-05). Only a recorded value is
                # exposed; a missing field stays absent, never guessed.
                for field in (
                    "scheduled_at",
                    "started_at",
                    "completed_at",
                    "session_open",
                    "lateness_seconds",
                    "window_status",
                    "recovery_reason",
                ):
                    if field in detail:
                        prep[field] = detail[field]
                preparation[mic] = prep
            for row in exchange_rows:
                row["preparation"] = preparation.get(str(row.get("exchange") or ""), {})
    except Exception as exc:  # noqa: BLE001 - service truth is still reported
        exchange_rows.append(
            {"exchange": "", "error": f"{type(exc).__name__}: {exc}"}
        )
    finally:
        if campaign is not None:
            with contextlib.suppress(Exception):
                campaign.close()

    reconciliation = [
        row for row in recent_actions if row.get("action") == "reconcile"
    ][:2]
    ingestion = [
        row for row in recent_actions if row.get("action") == "ingest_official"
    ][:2]
    autostart: dict[str, Any] = {"enabled": None, "mechanism": "", "detail": ""}
    if include_autostart:
        try:
            from novacontrol.novamarket.host.os_service import autostart_status

            autostart = autostart_status(config)
        except Exception as exc:  # noqa: BLE001 - a probe failure is reported
            autostart = {
                "enabled": None,
                "mechanism": "unavailable",
                "detail": f"{type(exc).__name__}: {exc}",
            }
    next_sessions = [
        str((row.get("market") or {}).get("next_session_open") or "")
        for row in exchange_rows
        if (row.get("market") or {}).get("next_session_open")
    ]
    payload = {
        "ok": effective == "running" and state.get("last_error", "") == "",
        "generated_at": moment.isoformat(),
        "paper_only": PAPER_ONLY,
        "live_trading": LIVE_TRADING,
        "broker_connected": BROKER_CONNECTED,
        "capabilities": config.effective_capabilities(),
        "service": {
            **state,
            # The raw row is retained for history and audit.  Consumers must
            # use effective_status; the two can differ after an abrupt exit.
            "raw_status": raw_status,
            "effective_status": effective,
            "status_reconciled": effective != raw_status,
            "status_reason": status_reason,
            "pid_alive": alive,
            "heartbeat_age_seconds": heartbeat_age,
        },
        "autostart": autostart,
        "exchanges": exchange_rows,
        "preparation": preparation,
        "next_session": min(next_sessions) if next_sessions else "",
        "plans": plans,
        "next_operation": next_operation,
        "authorization": authorization,
        "reconciliation": reconciliation,
        "ingestion": ingestion,
        "requests": requests,
        "events": events,
        "recent_errors": [
            event
            for event in events
            if event.get("kind")
            in ("cycle.failed", "service.failing_closed", "schedule.scan_failed")
        ][:10],
        "controls": {
            "start": "POST /market/service/start",
            "stop": "POST /market/service/stop",
            "restart": "POST /market/service/restart",
            "autostart": "POST /market/service/autostart",
            "logs": "GET /market/service/logs",
        },
    }
    return ServiceStatus(payload)


# -- starting a detached process -------------------------------------------


def spawn_service(config: HostConfig) -> int:
    """Start one detached host process; the OS lock rejects a duplicate."""

    config.data_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(config.root / "src"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    kwargs: dict[str, Any] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        kwargs["start_new_session"] = True
    with config.log_path.open("a", encoding="utf-8") as handle:
        process = subprocess.Popen(  # noqa: S603 - fixed interpreter and module
            [
                str(config.python),
                "-m",
                "novacontrol.novamarket.host",
                "run",
                "--config",
                str(config.path),
            ],
            cwd=str(config.root),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=handle,
            stderr=handle,
            close_fds=True,
            **kwargs,
        )
    return int(process.pid)


def wait_for_status(
    config: HostConfig,
    *,
    statuses: tuple[str, ...] = ("running",),
    timeout_seconds: float = 90.0,
    now: datetime | None = None,
    newer_than: str = "",
) -> dict[str, Any]:
    """Wait for one of ``statuses``; ``newer_than`` rejects the old process.

    A restart request is consumed asynchronously by the old process.  Without
    the identity check the wait can observe the *old* process still reporting
    ``running`` and return before the replacement exists.
    """

    deadline = time.monotonic() + timeout_seconds
    while True:
        status = service_status(config, now=now, include_autostart=False).to_dict()
        service = status.get("service", {})
        current = str(service.get("effective_status") or "")
        identity = str(service.get("service_id") or "")
        settled = current in statuses and (
            not newer_than or identity != newer_than
        )
        if settled or time.monotonic() >= deadline:
            return status
        time.sleep(0.5)


# -- operator process controls ---------------------------------------------


def start_service(config: HostConfig) -> dict[str, Any]:
    """Start the detached host unless an active process already answers."""

    current = service_status(config, include_autostart=False).to_dict()
    effective = str(current.get("service", {}).get("effective_status") or "")
    if effective in ("running", "starting", "unresponsive"):
        return {"ok": True, "already_running": True, "status": current}
    pid = spawn_service(config)
    status = wait_for_status(config)
    final = str(status.get("service", {}).get("effective_status") or "")
    return {"ok": final == "running", "pid": pid, "status": status}


def stop_service(
    config: HostConfig, *, actor: str = "operator", reason: str = "operator stop"
) -> dict[str, Any]:
    """Request a graceful stop and wait for the host to persist ``stopped``."""

    current = service_status(config, include_autostart=False).to_dict()
    active = ("running", "starting", "degraded", "unresponsive")
    if current.get("service", {}).get("effective_status") not in active:
        return {"ok": True, "already_stopped": True, "status": current}
    store = HostStore(config.db_path)
    try:
        request = store.request("stop", actor=actor, reason=reason)
    finally:
        store.close()
    status = wait_for_status(config, statuses=("stopped",), timeout_seconds=30.0)
    return {
        "ok": status.get("service", {}).get("effective_status") == "stopped",
        "request": request,
        "status": status,
    }


def restart_service(
    config: HostConfig, *, actor: str = "operator", reason: str = "operator restart"
) -> dict[str, Any]:
    """Request a graceful restart and wait for the replacement host to run."""

    current = service_status(config, include_autostart=False).to_dict()
    active = ("running", "starting", "degraded", "unresponsive")
    if current.get("service", {}).get("effective_status") not in active:
        return start_service(config)
    previous_identity = str(
        current.get("service", {}).get("service_id") or ""
    )
    store = HostStore(config.db_path)
    try:
        request = store.request("restart", actor=actor, reason=reason)
    finally:
        store.close()
    status = wait_for_status(
        config,
        statuses=("running",),
        timeout_seconds=90.0,
        newer_than=previous_identity,
    )
    return {
        "ok": status.get("service", {}).get("effective_status") == "running",
        "request": request,
        "status": status,
    }


if __name__ == "__main__":  # pragma: no cover - module entry point guard
    raise SystemExit("use python -m novacontrol.novamarket.host")

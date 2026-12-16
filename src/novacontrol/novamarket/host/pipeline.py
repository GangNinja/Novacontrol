"""Hosted execution of the one existing NovaMarket monitor/decision/execution path.

The authoritative host owns the AT-01 runtime and the clock.  This module does
not implement a second engine: it opens the accepted :class:`NovaMarketService`
over the exchange's own store, injects the host-owned runtime, and asks the
service for one existing runtime tick.  The application's own scheduler stays
unused, so there is exactly one loop and one execution path.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from novacontrol.core.events import EventBus
from novacontrol.novamarket.service import NovaMarketService


def _parse_time(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


class HostPipeline:
    """One exchange's existing pipeline, hosted by the authoritative host."""

    def __init__(
        self,
        mic: str,
        store_path: str | Path,
        runtime: Any,
        *,
        clock: Callable[[], datetime] | None = None,
        transport: Any | None = None,
        authorization: Callable[[], Any] | None = None,
    ) -> None:
        self.mic = str(mic or "").strip().upper()
        self.path = Path(store_path)
        self._runtime = runtime
        self._clock = clock or (lambda: datetime.now(UTC))
        # A controlled transport exists only for isolated simulation/tests.
        # Production leaves this None and the service uses its real HTTP seam.
        self._transport = transport
        self._authorization = authorization
        self._service: NovaMarketService | None = None
        self._prepared = False
        self._closed = False
        self._last_error = ""

    # -- lifecycle -----------------------------------------------------------

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def service(self) -> NovaMarketService | None:
        return self._service

    def set_authorization(self, authorization: Callable[[], Any] | None) -> None:
        """Attach the campaign's exact-scope grant check before activation."""

        self._authorization = authorization
        if self._service is not None:
            self._service.set_autonomy_authorization(authorization)

    def _refusal(self, code: str, reason: str) -> dict[str, Any]:
        return {
            "ok": False,
            "exchange": self.mic,
            "executed": False,
            "status": "refused",
            "reason_code": code,
            "reason": reason,
            "errors": [reason],
            "at": self._clock().astimezone(UTC).isoformat(),
        }

    def _runtime_gate(self) -> str:
        """Return the refusal reason, or an empty string when the runtime may act."""

        if self._closed:
            return "the host pipeline is closed"
        if self._runtime is None:
            return "no host-owned runtime is attached"
        if bool(getattr(self._runtime, "closed", False)):
            return "the host-owned runtime is closed"
        try:
            snapshot = dict(self._runtime.status() or {})
        except Exception as exc:  # noqa: BLE001 - an unreadable runtime fails closed
            return f"the runtime status is unavailable: {type(exc).__name__}: {exc}"
        mode = str(snapshot.get("mode") or "disabled").lower()
        if mode not in ("monitoring", "autonomous"):
            return f"the runtime mode is {mode}; no cycle may run"
        lease = snapshot.get("lease")
        valid = bool(lease.get("valid")) if isinstance(lease, dict) else False
        if not valid:
            return "the runtime lease is not valid"
        return ""

    def _open_service(self) -> NovaMarketService:
        """Build the one service this pipeline will reuse for its whole life."""

        if self._service is None:
            self._service = NovaMarketService(
                # The headless host has no application StateStore, so market-data
                # settings use the service's validated defaults. Monitoring,
                # strategy, risk and portfolio configuration are read from the
                # exchange's own stores.
                data_dir=self.path.parent,
                market_data_path=self.path,
                wallet_path=self.path,
                event_bus=EventBus(continue_on_error=True),
                clock=self._clock,
                autonomy_runtime=self._runtime,
                transport=self._transport,
                autonomy_authorization=self._authorization,
            )
        return self._service

    async def prepare_premarket(self) -> dict[str, Any]:
        """Open the same components early, without starting a runtime.

        Premarket preparation is not activation: no lease is acquired, no
        monitoring cycle exists, and no order path is opened.  Reusing this
        service later means there is only one copy of the engines when the
        authorized session starts.
        """

        if self._closed:
            raise RuntimeError("the host pipeline is closed")
        service = self._open_service()
        body = await service.prepare_premarket()
        return {**dict(body), "exchange": self.mic}

    async def premarket_refresh(self) -> dict[str, Any]:
        """Run the existing NM-02 refresh for this exchange."""

        if self._closed:
            raise RuntimeError("the host pipeline is closed")
        service = self._open_service()
        return await service.premarket_refresh(mic=self.mic)

    async def premarket_evaluate(self) -> dict[str, Any]:
        """Prepare NM-09/NM-08 proposals; never forward or execute them."""

        if self._closed:
            raise RuntimeError("the host pipeline is closed")
        service = self._open_service()
        return await service.premarket_evaluate(actor="autonomous-premarket")

    async def prepare(self) -> dict[str, Any]:
        """Open the accepted components without starting a second scheduler."""

        if self._closed:
            raise RuntimeError("the host pipeline is closed")
        reason = self._runtime_gate()
        if reason:
            raise RuntimeError(reason)
        service = self._open_service()
        prepared = await service.prepare_hosted()
        if str(prepared.get("exchange") or "") != self.mic:
            raise RuntimeError(
                f"the {self.mic} store is configured for "
                f"{prepared.get('exchange')!r}; the host refuses to run one "
                "exchange's cycle against another exchange's store"
            )
        self._prepared = True
        self._last_error = ""
        return {
            "ok": True,
            "exchange": self.mic,
            "monitoring": prepared.get("monitoring") or {},
            "lifecycle": prepared.get("lifecycle") or "",
        }

    async def cycle(self) -> dict[str, Any]:
        """Run one existing monitor → decision → execution tick."""

        reason = self._runtime_gate()
        if reason:
            return self._refusal("RUNTIME_NOT_READY", reason)
        try:
            if not self._prepared:
                await self.prepare()
            assert self._service is not None
            outcome = await self._service.hosted_tick()
        except Exception as exc:  # noqa: BLE001 - one exchange must not stop the host
            self._last_error = f"{type(exc).__name__}: {exc}"
            return {
                "ok": False,
                "exchange": self.mic,
                "executed": False,
                "status": "failed",
                "reason_code": "PIPELINE_FAILED",
                "reason": self._last_error,
                "errors": [self._last_error],
                "at": self._clock().astimezone(UTC).isoformat(),
            }
        body = dict(outcome)
        body["exchange"] = str(body.get("exchange") or self.mic)
        self._last_error = "; ".join(str(item) for item in body.get("errors") or ())
        return body

    async def close(self) -> dict[str, Any]:
        """Detach the service without stopping the host-owned runtime."""

        if self._closed:
            return {"ok": True, "exchange": self.mic, "status": "closed"}
        self._closed = True
        self._prepared = False
        service = self._service
        self._service = None
        if service is not None:
            try:
                await service.close_hosted()
            except Exception as exc:  # noqa: BLE001 - shutdown must finish
                self._last_error = f"{type(exc).__name__}: {exc}"
                return {
                    "ok": False,
                    "exchange": self.mic,
                    "status": "close_failed",
                    "error": self._last_error,
                }
        return {"ok": True, "exchange": self.mic, "status": "closed"}

    def status(self) -> dict[str, Any]:
        return pipeline_snapshot(self.path, mic=self.mic, now=self._clock())


# -- read-only pipeline status ----------------------------------------------


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def _rows(
    conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()
) -> list[dict[str, Any]]:
    try:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    except sqlite3.Error:
        return []


def _payload(text: object) -> dict[str, Any]:
    try:
        value = json.loads(str(text or "{}"))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def pipeline_snapshot(
    store_path: str | Path,
    *,
    mic: str = "",
    now: datetime | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    """Read persisted cycle/decision/execution state without mutating anything.

    This is the distinction the UI and API need: a valid lease is not a cycle,
    a cycle is not a decision, and a decision is not an execution.
    """

    path = Path(store_path)
    moment = (now or datetime.now(UTC)).astimezone(UTC)
    exchange = str(mic or "").strip().upper()
    if not str(store_path or "").strip():
        return {
            "exchange": exchange,
            "available": False,
            "reason": "no exchange store is configured",
            "runtime": {},
            "monitoring": {"config": {}, "last_cycle": None, "recent_cycles": []},
            "decision": {"last_run": None, "recent_runs": []},
            "execution": {"counts": {}, "last_intent": None, "recent": []},
        }
    empty: dict[str, Any] = {
        "exchange": exchange,
        "available": False,
        "runtime": {},
        "monitoring": {"config": {}, "last_cycle": None, "recent_cycles": []},
        "decision": {"last_run": None, "recent_runs": []},
        "execution": {"counts": {}, "last_intent": None, "recent": []},
    }
    if not path.exists():
        empty["reason"] = "the exchange store does not exist"
        return empty
    try:
        conn = sqlite3.connect(str(path), timeout=2.0)
    except sqlite3.Error as exc:
        empty["reason"] = f"{type(exc).__name__}: {exc}"
        return empty
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON")
        runtime: dict[str, Any] = {}
        if _table_exists(conn, "autonomy_runtime"):
            rows = _rows(
                conn,
                "SELECT mode, desired_mode, runtime_state, owner_id, "
                "lease_expires_at, active_cycle_id, last_error "
                "FROM autonomy_runtime WHERE id = 1",
            )
            if rows:
                runtime = rows[0]
                expires = _parse_time(runtime.get("lease_expires_at"))
                runtime["lease_valid"] = bool(
                    str(runtime.get("owner_id") or "")
                    and expires is not None
                    and expires > moment
                )
        config: dict[str, Any] = {}
        if _table_exists(conn, "autonomy_monitoring_config"):
            rows = _rows(
                conn,
                "SELECT enabled, exchange, interval_seconds, "
                "max_instruments_per_cycle, updated_at "
                "FROM autonomy_monitoring_config WHERE id = 1",
            )
            if rows:
                config = dict(rows[0])
                config["enabled"] = bool(config.get("enabled"))
        cycles: list[dict[str, Any]] = []
        if _table_exists(conn, "autonomy_monitoring_cycles"):
            cycles = _rows(
                conn,
                "SELECT cycle_id, exchange, trading_date, status, trigger, "
                "started_at, finished_at, discovered_count, eligible_count, "
                "processed_count, deferred_count, rejected_count, "
                "error_code, error "
                "FROM autonomy_monitoring_cycles "
                "ORDER BY started_at DESC LIMIT ?",
                (max(1, min(int(limit), 50)),),
            )
        runs: list[dict[str, Any]] = []
        if _table_exists(conn, "decision_runs"):
            runs = _rows(
                conn,
                "SELECT run_id, monitoring_cycle_id, status, started_at, "
                "finished_at, error_code, payload "
                "FROM decision_runs ORDER BY started_at DESC LIMIT ?",
                (max(1, min(int(limit), 50)),),
            )
            for row in runs:
                payload = _payload(row.pop("payload", "{}"))
                row["proposals"] = int(payload.get("proposals") or 0)
                row["evaluations"] = int(payload.get("evaluations") or 0)
                row["error"] = str(payload.get("error") or "")
        counts: dict[str, int] = {}
        intents: list[dict[str, Any]] = []
        if _table_exists(conn, "autonomy_execution_intents"):
            for row in _rows(
                conn,
                "SELECT status, COUNT(*) AS total "
                "FROM autonomy_execution_intents GROUP BY status",
            ):
                counts[str(row.get("status") or "")] = int(row.get("total") or 0)
            intents = _rows(
                conn,
                "SELECT execution_id, proposal_id, status, order_id, "
                "portfolio_id, instrument_id, created_at, updated_at "
                "FROM autonomy_execution_intents "
                "ORDER BY created_at DESC LIMIT ?",
                (max(1, min(int(limit), 50)),),
            )
        return {
            "exchange": exchange,
            "available": True,
            "generated_at": moment.isoformat(),
            "runtime": runtime,
            "monitoring": {
                "config": config,
                "last_cycle": cycles[0] if cycles else None,
                "recent_cycles": cycles,
            },
            "decision": {
                "last_run": runs[0] if runs else None,
                "recent_runs": runs,
            },
            "execution": {
                "counts": counts,
                "last_intent": intents[0] if intents else None,
                "recent": intents,
            },
        }
    finally:
        conn.close()


__all__ = ["HostPipeline", "pipeline_snapshot"]

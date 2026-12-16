#!/usr/bin/env python3
"""Read-only acceptance monitor for the NovaMarket autonomous trading session.

The monitor is deliberately observer-only.  It never starts, stops, prepares,
approves, proposes, orders, fills or reconciles anything: every database handle
is opened read-only and the only HTTP call is the unauthenticated ``/health``
probe.  The persistent host remains the sole scheduler/executor.

It writes timestamped evidence under ``--outdir``:

* ``samples.jsonl``   — one compact snapshot per interval;
* ``timeline.jsonl``  — only state changes and failures;
* ``latest.json``     — the most recent snapshot;
* ``start.json`` / ``end.json`` — full financial and lifecycle snapshots;
* ``summary.json``    — coverage, gaps, observed lifecycle, financial diff.

Run detached from a terminal; the process is independent of the shell (see
``start_monitor.py``).  A clean SIGTERM writes the final snapshot and summary.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import signal
import sqlite3
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from novacontrol.novamarket.host.config import HostConfig  # noqa: E402
from novacontrol.novamarket.host.supervisor import service_status  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
API = "http://127.0.0.1:8035/health"

# Tables whose rows must not change during a paper-only acceptance run.  Price
# marks in portfolio_valuations are intentionally absent: they may legitimately
# move with the market even when no order exists.
STABLE_TABLES = (
    "wallets",
    "wallet_transactions",
    "wallet_idempotency",
    "ledger_entries",
    "portfolio_capital",
    "execution_orders",
    "execution_fills",
    "execution_reservations",
    "autonomy_authorization",
)
POSITION_TABLES = ("portfolio_positions",)
# Workflow rows may legitimately be produced by preparation; they are evidence,
# not a financial mutation, so they are recorded but never flagged as one.
WORKFLOW_TABLES = (
    "decision_proposals",
    "autonomy_execution_intents",
    "risk_consumptions",
)
SUM_COLUMNS = {
    "wallets": ("balance", "available", "reserved"),
    "wallet_transactions": ("amount",),
    "ledger_entries": ("amount", "debit", "credit"),
    "portfolio_capital": ("amount", "initial_capital"),
    "portfolio_positions": ("quantity", "market_value"),
    "portfolio_valuations": ("market_value", "total_value"),
    "risk_consumptions": ("amount",),
    "execution_orders": ("quantity", "filled_quantity"),
    "execution_fills": ("quantity", "price"),
}


def utcnow() -> datetime:
    return datetime.now(UTC)


def keep_system_awake(active: bool) -> None:
    """Prevent idle sleep while the observer runs; release on exit.

    The display may still turn off.  A closed lid or an explicit sleep still
    suspends the machine, which is documented as an operator precondition.
    """

    if sys.platform != "win32":
        return
    try:
        flags = 0x80000000 | (0x00000001 if active else 0)  # CONTINUOUS | SYSTEM_REQUIRED
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))
    except Exception:  # noqa: BLE001 - never fail the observer over a power hint
        pass


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, payload: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, path)


def append_jsonl(path: Path, payload: Any) -> None:
    line = json.dumps(payload, separators=(",", ":"), default=str)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def ro_connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5.0)


def rows(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    cursor = conn.execute(sql, params)
    columns = [item[0] for item in cursor.description or ()]
    return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]


def one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f'pragma table_info("{table}")')}


def table_digest(conn: sqlite3.Connection, table: str) -> str:
    digest = hashlib.sha256()
    try:
        raw = conn.execute(f'select * from "{table}" order by rowid').fetchall()
    except sqlite3.Error:
        return ""
    digest.update(table.encode())
    digest.update(json.dumps(raw, default=str, separators=(",", ":")).encode())
    return digest.hexdigest()


def financial_snapshot(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path), "exists": False}
    conn = ro_connect(path)
    try:
        tables: dict[str, Any] = {}
        available = {
            str(row[0])
            for row in conn.execute("select name from sqlite_master where type='table'")
        }
        for table in (*STABLE_TABLES, *POSITION_TABLES, *WORKFLOW_TABLES, "portfolio_valuations"):
            if table not in available:
                continue
            entry: dict[str, Any] = {
                "count": int(one(conn, f'select count(*) from "{table}"') or 0),
                "digest": table_digest(conn, table),
            }
            columns = table_columns(conn, table)
            for column in SUM_COLUMNS.get(table, ()):
                if column in columns:
                    entry[f"sum_{column}"] = str(
                        one(conn, f'select coalesce(sum("{column}"),0) from "{table}"')
                    )
            tables[table] = entry
        return {"path": str(path), "exists": True, "tables": tables}
    finally:
        conn.close()


def exchange_snapshot(mic: str, path: Path, trading_date: str) -> dict[str, Any]:
    if not path.exists():
        return {"exchange": mic, "path": str(path), "exists": False}
    conn = ro_connect(path)
    try:
        state = rows(
            conn,
            "select * from autonomy_session_state order by trading_date desc, updated_at desc limit 1",
        )
        day_state = state[0] if state else {}
        actions = rows(
            conn,
            "select action_key, trading_date, action, outcome, occurred_at "
            "from autonomy_session_actions where trading_date=? order by occurred_at",
            (trading_date,),
        )
        recent_actions = rows(
            conn,
            "select action_key, trading_date, action, outcome, occurred_at "
            "from autonomy_session_actions order by occurred_at desc limit 12",
        )
        events = rows(
            conn,
            "select seq, occurred_at, kind, outcome, reason from autonomy_session_events "
            "order by seq desc limit 12",
        )
        event_total = int(one(conn, "select count(*) from autonomy_session_events") or 0)
        recon_events = int(
            one(
                conn,
                "select count(*) from autonomy_session_events where kind='reconciliation'",
            )
            or 0
        )
        authorizations = rows(
            conn,
            "select authorization_id, granted_at, expires_at, revoked_at, paper_only "
            "from autonomy_authorization order by granted_at desc limit 5",
        )
        action_total = int(
            one(
                conn,
                "select count(*) from autonomy_session_actions where trading_date=?",
                (trading_date,),
            )
            or 0
        )
        action_distinct = int(
            one(
                conn,
                "select count(distinct action_key) from autonomy_session_actions where trading_date=?",
                (trading_date,),
            )
            or 0
        )
        counts = {}
        for table in (
            "autonomy_authorization",
            "execution_orders",
            "execution_fills",
            "autonomy_execution_intents",
            "decision_proposals",
        ):
            try:
                counts[table] = int(one(conn, f'select count(*) from "{table}"') or 0)
            except sqlite3.Error:
                counts[table] = None
        instrument = f"{mic}:RELIANCE"
        try:
            latest_bar = rows(
                conn,
                "select observed_at, retrieved_at, quality, freshness, provider, partial "
                "from market_bars where instrument_id=? order by observed_at desc limit 1",
                (instrument,),
            )
            bars_for_day = int(
                one(
                    conn,
                    "select count(*) from market_bars where instrument_id=? "
                    "and substr(observed_at,1,10)=?",
                    (instrument, trading_date),
                )
                or 0
            )
            fixture_bars = int(
                one(
                    conn,
                    "select count(*) from market_bars where provider like '%fixture%'",
                )
                or 0
            )
        except sqlite3.Error:
            latest_bar = []
            bars_for_day = -1
            fixture_bars = -1
        return {
            "exchange": mic,
            "path": str(path),
            "exists": True,
            "state": day_state,
            "actions": actions,
            "recent_actions": recent_actions,
            "events": events,
            "event_total": event_total,
            "reconciliation_events": recon_events,
            "actions_today": action_total,
            "duplicate_action_keys": max(0, action_total - action_distinct),
            "authorizations": authorizations,
            "counts": counts,
            "data": {
                "instrument": instrument,
                "latest_bar": latest_bar[0] if latest_bar else None,
                "bars_for_trading_date": bars_for_day,
                "fixture_bars": fixture_bars,
            },
        }
    finally:
        conn.close()


def host_snapshot(config: HostConfig) -> dict[str, Any]:
    status = service_status(config, include_autostart=False).to_dict()
    service = dict(status.get("service") or {})
    return {
        "service": {
            key: service.get(key)
            for key in (
                "service_id",
                "effective_status",
                "pid",
                "pid_alive",
                "heartbeat_at",
                "heartbeat_age_seconds",
                "started_at",
                "last_stop_at",
                "next_operation",
                "next_operation_at",
                "last_action_at",
                "last_cycle_at",
                "last_error",
                "recovery_count",
            )
        },
        "next_operation": status.get("next_operation") or {},
        "authorization": status.get("authorization") or {},
        "preparation": status.get("preparation") or {},
        "exchanges": [
            {
                "exchange": row.get("exchange"),
                "plan": {
                    key: (row.get("plan") or {}).get(key)
                    for key in ("state", "phase", "lifecycle", "action", "reason", "next_action_at")
                },
                "day": {
                    key: (row.get("day") or {}).get(key)
                    for key in (
                        "lifecycle",
                        "premarket_ready",
                        "activation_ready",
                        "authorization_id",
                        "last_action",
                        "last_action_at",
                        "last_error",
                        "next_action",
                        "next_action_at",
                        "started_at",
                        "activated_at",
                        "closed_at",
                        "reconciled_at",
                    )
                },
                "authorization": row.get("authorization") or {},
                "preparation": row.get("preparation") or {},
            }
            for row in (status.get("exchanges") or [])
            if isinstance(row, dict)
        ],
        "reconciliation": status.get("reconciliation") or [],
        "ingestion": status.get("ingestion") or [],
        "recent_errors": status.get("recent_errors") or [],
    }


def api_snapshot() -> dict[str, Any]:
    started = time.monotonic()
    try:
        with urllib.request.urlopen(API, timeout=5) as response:  # noqa: S310 - loopback
            body = json.loads(response.read().decode("utf-8", "replace"))
            return {
                "ok": True,
                "http_status": int(response.status),
                "latency_ms": round((time.monotonic() - started) * 1000, 1),
                "instance_id": body.get("instance_id"),
                "ui_version": body.get("ui_version"),
                "started_at": body.get("started_at"),
            }
    except Exception as exc:  # noqa: BLE001 - a probe failure is evidence
        return {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "latency_ms": round((time.monotonic() - started) * 1000, 1),
        }


def full_snapshot(config: HostConfig, trading_date: str) -> dict[str, Any]:
    stores = dict(config.stores)
    return {
        "captured_at": iso(utcnow()),
        "captured_at_ist": utcnow().astimezone(IST).isoformat(),
        "api": api_snapshot(),
        "host": host_snapshot(config),
        "exchanges": {
            mic: exchange_snapshot(mic, path, trading_date)
            for mic, path in stores.items()
        },
        "financial": {
            "campaign": {
                mic: financial_snapshot(path) for mic, path in stores.items()
            },
            "api_store": financial_snapshot(ROOT / ".runtime/nvm-final/data/novamarket.sqlite3"),
        },
    }


def compact(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Keep the per-interval evidence small enough for a full-day JSONL."""
    host_exchanges = {
        str(item.get("exchange")): item
        for item in ((snapshot.get("host") or {}).get("exchanges") or [])
        if isinstance(item, dict)
    }
    exchanges = {}
    for mic, row in (snapshot.get("exchanges") or {}).items():
        state = row.get("state") or {}
        host_row = host_exchanges.get(mic) or {}
        exchanges[mic] = {
            "state": state.get("state"),
            "phase": state.get("phase"),
            "lifecycle": state.get("lifecycle"),
            "premarket_ready": state.get("premarket_ready"),
            "activation_ready": state.get("activation_ready"),
            "authorization_id": state.get("authorization_id"),
            "last_action": state.get("last_action"),
            "last_action_at": state.get("last_action_at"),
            "last_error": state.get("last_error"),
            "next_action": state.get("next_action"),
            "next_action_at": state.get("next_action_at"),
            "recent_actions": (row.get("recent_actions") or [])[:6],
            "counts": row.get("counts"),
            "event_total": row.get("event_total"),
            "reconciliation_events": row.get("reconciliation_events"),
            "duplicate_action_keys": row.get("duplicate_action_keys"),
            "data": row.get("data"),
            "preparation": host_row.get("preparation") or {},
            "authorization_check": host_row.get("authorization") or {},
        }
    host = snapshot.get("host") or {}
    return {
        "at": snapshot.get("captured_at"),
        "at_ist": snapshot.get("captured_at_ist"),
        "api": snapshot.get("api"),
        "host": host.get("service"),
        "next_operation": host.get("next_operation"),
        "exchanges": exchanges,
        "recent_errors": host.get("recent_errors"),
    }


def flat_financial(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Flatten ``{campaign: {mic: store}, api_store: store}`` to store keys."""

    flat: dict[str, Any] = {}
    for key, value in (snapshot or {}).items():
        if not isinstance(value, dict):
            continue
        if "tables" in value:
            flat[str(key)] = value
            continue
        for mic, store in value.items():
            if isinstance(store, dict) and "tables" in store:
                flat[f"{key}.{mic}"] = store
    return flat


def financial_diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    changed: list[str] = []
    added_tables: list[str] = []
    before_stores = flat_financial(before)
    after_stores = flat_financial(after)
    for store, before_store in before_stores.items():
        after_store = after_stores.get(store) or {}
        before_tables = before_store.get("tables") or {}
        after_tables = after_store.get("tables") or {}
        for table, entry in before_tables.items():
            other = after_tables.get(table) or {}
            if entry.get("digest") != other.get("digest"):
                changed.append(f"{store}.{table}")
        for table in after_tables:
            if table not in before_tables:
                added_tables.append(f"{store}.{table}")
    stable_changes = [item for item in changed if item.split(".", 1)[-1] in STABLE_TABLES]
    position_changes = [
        item for item in changed if item.split(".", 1)[-1] in POSITION_TABLES
    ]
    workflow_changes = [
        item for item in changed if item.split(".", 1)[-1] in WORKFLOW_TABLES
    ]
    return {
        "changed": changed,
        "stable_changes": stable_changes,
        "position_changes": position_changes,
        "workflow_changes": workflow_changes,
        "added_tables": added_tables,
        "stable_unchanged": not stable_changes,
    }


class Monitor:
    def __init__(self, config: HostConfig, outdir: Path, interval: float, trading_date: str) -> None:
        self.config = config
        self.outdir = outdir
        self.interval = max(5.0, float(interval))
        self.trading_date = trading_date
        self.until: datetime = datetime.max.replace(tzinfo=UTC)
        self.stop = False
        self.samples = 0
        self.gaps: list[dict[str, Any]] = []
        self.last_at: datetime | None = None
        self.last_seen: dict[str, Any] = {}
        self.observed: dict[str, Any] = {
            "host_statuses": [],
            "api_seen": False,
            "phases": {},
            "lifecycles": {},
            "actions": {},
            "authorizations": 0,
            "reconciliation_events": {},
            "fixture_bars": {},
            "errors": [],
        }
        self.start_snapshot: dict[str, Any] = {}
        self.start_recon: dict[str, int] = {}
        self.start_event_total: dict[str, int] = {}

    def path(self, name: str) -> Path:
        return self.outdir / name

    def note(self, event: str, payload: dict[str, Any]) -> None:
        append_jsonl(
            self.path("timeline.jsonl"),
            {"at": iso(utcnow()), "at_ist": utcnow().astimezone(IST).isoformat(), "event": event, **payload},
        )
        line = f"{utcnow().astimezone(IST).strftime('%Y-%m-%d %H:%M:%S IST')} {event}"
        if payload:
            line += " " + json.dumps(payload, default=str)[:800]
        with self.path("monitor.log").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def capture(self) -> dict[str, Any]:
        moment = utcnow()
        if self.last_at is not None:
            elapsed = (moment - self.last_at).total_seconds()
            if elapsed > max(180.0, self.interval * 2.5):
                gap = {"from": iso(self.last_at), "to": iso(moment), "seconds": round(elapsed, 1)}
                self.gaps.append(gap)
                self.note("monitor.gap", gap)
        snapshot = full_snapshot(self.config, self.trading_date)
        compact_row = compact(snapshot)
        append_jsonl(self.path("samples.jsonl"), compact_row)
        write_json(self.path("latest.json"), compact_row)
        self.samples += 1
        self._observe(compact_row)
        self._changes(compact_row)
        self.last_at = moment
        return snapshot

    def _observe(self, row: dict[str, Any]) -> None:
        host = row.get("host") or {}
        status = host.get("effective_status")
        if status and status not in self.observed["host_statuses"]:
            self.observed["host_statuses"].append(status)
        api = row.get("api") or {}
        if api.get("ok"):
            self.observed["api_seen"] = True
        elif len(self.observed["errors"]) < 50:
            self.observed["errors"].append({"at": row.get("at"), "api": api})
        for mic, exchange in (row.get("exchanges") or {}).items():
            for key, field in (("phases", "phase"), ("lifecycles", "lifecycle")):
                value = exchange.get(field)
                if value:
                    seen = self.observed[key].setdefault(mic, [])
                    if value not in seen:
                        seen.append(value)
            for action in exchange.get("recent_actions") or []:
                if action.get("trading_date") != self.trading_date:
                    continue
                key = f"{action.get('trading_date')}:{action.get('action')}:{action.get('outcome')}"
                self.observed["actions"].setdefault(mic, [])
                if key not in self.observed["actions"][mic]:
                    self.observed["actions"][mic].append(key)
            counts = exchange.get("counts") or {}
            self.observed["authorizations"] = max(
                self.observed["authorizations"], int(counts.get("autonomy_authorization") or 0)
            )
            self.observed["reconciliation_events"][mic] = exchange.get(
                "reconciliation_events"
            )
            if int(exchange.get("duplicate_action_keys") or 0) > 0:
                self.observed["errors"].append(
                    {
                        "at": row.get("at"),
                        "duplicate_action_keys": exchange.get("duplicate_action_keys"),
                        "exchange": mic,
                    }
                )
            data = exchange.get("data") or {}
            self.observed["fixture_bars"][mic] = data.get("fixture_bars")

    def _changes(self, row: dict[str, Any]) -> None:
        seen = {
            "host": (row.get("host") or {}).get("effective_status"),
            "api": (row.get("api") or {}).get("ok"),
            "exchanges": {
                mic: {
                    "phase": exchange.get("phase"),
                    "lifecycle": exchange.get("lifecycle"),
                    "premarket_ready": exchange.get("premarket_ready"),
                    "activation_ready": exchange.get("activation_ready"),
                    "last_action": exchange.get("last_action"),
                }
                for mic, exchange in (row.get("exchanges") or {}).items()
            },
            "errors": len(row.get("recent_errors") or []),
        }
        if not self.last_seen:
            self.last_seen = seen
            self.note("monitor.snapshot", {"host": seen["host"], "api": seen["api"], "exchanges": seen["exchanges"]})
            return
        if seen["host"] != self.last_seen.get("host"):
            self.note("host.status", {"from": self.last_seen.get("host"), "to": seen["host"]})
        if seen["api"] != self.last_seen.get("api"):
            self.note("api.status", {"ok": seen["api"], "detail": row.get("api")})
        previous_exchanges = self.last_seen.get("exchanges") or {}
        for mic, current in seen["exchanges"].items():
            previous = previous_exchanges.get(mic) or {}
            if current != previous:
                self.note("exchange.state", {"exchange": mic, "from": previous, "to": current})
        if seen["errors"] > int(self.last_seen.get("errors") or 0):
            self.note("host.errors", {"errors": (row.get("recent_errors") or [])[:3]})
        self.last_seen = seen

    def run(self) -> int:
        self.outdir.mkdir(parents=True, exist_ok=True)
        write_json(
            self.path("manifest.json"),
            {
                "started_at": iso(utcnow()),
                "started_at_ist": utcnow().astimezone(IST).isoformat(),
                "pid": os.getpid(),
                "interval_seconds": self.interval,
                "trading_date": self.trading_date,
                "api": API,
                "config": str(self.config.path),
                "mode": "observer-only read-only",
                "until": self.until.isoformat(),
            },
        )
        keep_system_awake(True)
        self.note("monitor.start", {"pid": os.getpid(), "until": self.until.isoformat()})
        self.start_snapshot = self.capture()
        for mic, exchange in (self.start_snapshot.get("exchanges") or {}).items():
            self.start_recon[mic] = int(exchange.get("reconciliation_events") or 0)
            self.start_event_total[mic] = int(exchange.get("event_total") or 0)
        write_json(self.path("start.json"), self.start_snapshot)
        while not self.stop:
            if utcnow() >= self.until:
                break
            deadline = time.monotonic() + self.interval
            while not self.stop and time.monotonic() < deadline:
                time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
            if self.stop or utcnow() >= self.until:
                break
            try:
                self.capture()
            except Exception as exc:  # noqa: BLE001 - one bad sample must not end the watch
                self.observed["errors"].append(
                    {"at": iso(utcnow()), "sample": f"{type(exc).__name__}: {exc}"}
                )
                self.note("monitor.sample_failed", {"error": f"{type(exc).__name__}: {exc}"})
        self.finalise()
        return 0

    def finalise(self) -> None:
        try:
            end_snapshot = full_snapshot(self.config, self.trading_date)
            write_json(self.path("end.json"), end_snapshot)
            diff = financial_diff(
                self.start_snapshot.get("financial") or {},
                end_snapshot.get("financial") or {},
            )
            summary = {
                "started_at": (self.start_snapshot or {}).get("captured_at"),
                "ended_at": end_snapshot.get("captured_at"),
                "trading_date": self.trading_date,
                "samples": self.samples,
                "interval_seconds": self.interval,
                "gaps": self.gaps,
                "observed": self.observed,
                "financial": diff,
                "authorization_seen": self.observed["authorizations"],
                "authorization_expected": 0,
                "duplicate_action_keys": {
                    mic: exchange.get("duplicate_action_keys")
                    for mic, exchange in ((end_snapshot.get("exchanges") or {}).items())
                },
                "reconciliation_events_start": self.start_recon,
                "reconciliation_events_end": {
                    mic: exchange.get("reconciliation_events")
                    for mic, exchange in ((end_snapshot.get("exchanges") or {}).items())
                },
                "reconciliation_events_delta": {
                    mic: int(exchange.get("reconciliation_events") or 0)
                    - self.start_recon.get(mic, 0)
                    for mic, exchange in ((end_snapshot.get("exchanges") or {}).items())
                },
                "event_total_start": self.start_event_total,
                "event_total_end": {
                    mic: exchange.get("event_total")
                    for mic, exchange in ((end_snapshot.get("exchanges") or {}).items())
                },
                "host_running_seen": "running" in self.observed["host_statuses"],
                "api_seen": self.observed["api_seen"],
            }
            write_json(self.path("summary.json"), summary)
            self.note(
                "monitor.stop",
                {
                    "samples": self.samples,
                    "stable_financial_unchanged": diff.get("stable_unchanged"),
                    "changed": diff.get("stable_changes"),
                },
            )
        except Exception as exc:  # noqa: BLE001 - shutdown evidence must survive
            self.note("monitor.finalise_failed", {"error": f"{type(exc).__name__}: {exc}"})
        finally:
            keep_system_awake(False)

def parse_when(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "data" / "service.json"))
    parser.add_argument("--outdir", default=str(ROOT / ".runtime" / "nvm-final" / "acceptance-2026-12-08"))
    parser.add_argument("--interval", type=float, default=60.0)
    parser.add_argument("--trading-date", default="2026-12-08")
    parser.add_argument("--start-at", default="2026-12-08T08:45:00+05:30")
    parser.add_argument("--until", default="2026-12-08T19:00:00+05:30")
    args = parser.parse_args(argv)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    start_at = parse_when(args.start_at)
    until = parse_when(args.until)
    monitor = Monitor(HostConfig.load(args.config), outdir, args.interval, args.trading_date)
    monitor.until = until

    def _stop(signum: int, _frame: Any) -> None:
        monitor.stop = True
        monitor.note("monitor.signal", {"signal": signum})

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        value = getattr(signal, name, None)
        if value is not None:
            try:
                signal.signal(value, _stop)
            except (ValueError, OSError):
                pass

    if utcnow() < start_at:
        monitor.note(
            "monitor.armed",
            {"start_at": start_at.isoformat(), "until": until.isoformat(), "pid": os.getpid()},
        )
        while not monitor.stop and utcnow() < start_at:
            time.sleep(min(5.0, max(0.1, (start_at - utcnow()).total_seconds())))
    if monitor.stop:
        monitor.finalise()
        return 0
    return monitor.run()


if __name__ == "__main__":
    raise SystemExit(main())

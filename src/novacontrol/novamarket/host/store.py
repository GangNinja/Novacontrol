"""Durable host-service state: health, lifecycle journal and operator controls."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

_SCHEMA = """
CREATE TABLE IF NOT EXISTS svc_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    service_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'stopped',
    pid INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL DEFAULT '',
    heartbeat_at TEXT NOT NULL DEFAULT '',
    last_successful_start TEXT NOT NULL DEFAULT '',
    last_stop_at TEXT NOT NULL DEFAULT '',
    last_exit_reason TEXT NOT NULL DEFAULT '',
    last_cycle_at TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    next_operation_at TEXT NOT NULL DEFAULT '',
    next_operation TEXT NOT NULL DEFAULT '',
    recovered_at TEXT NOT NULL DEFAULT '',
    recovery_count INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS svc_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    exchange TEXT NOT NULL DEFAULT '',
    detail_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS svc_requests (
    request_id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    requested_at TEXT NOT NULL,
    consumed_at TEXT NOT NULL DEFAULT '',
    result_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS svc_marks (
    mark_key TEXT PRIMARY KEY,
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS svc_events_at ON svc_events (at);
CREATE INDEX IF NOT EXISTS svc_requests_open ON svc_requests (consumed_at, requested_at);
"""

STATE_FIELDS = frozenset(
    {
        "service_id",
        "status",
        "pid",
        "started_at",
        "heartbeat_at",
        "last_successful_start",
        "last_stop_at",
        "last_exit_reason",
        "last_cycle_at",
        "last_error",
        "next_operation_at",
        "next_operation",
        "recovered_at",
        "recovery_count",
    }
)


def _now(value: datetime | None = None) -> datetime:
    moment = value or datetime.now(UTC)
    if moment.tzinfo is None:
        raise ValueError("host timestamps must be timezone-aware")
    return moment.astimezone(UTC)


def _iso(value: datetime | None = None) -> str:
    return _now(value).isoformat()


def _json(payload: Mapping[str, Any] | None) -> str:
    return json.dumps(dict(payload or {}), default=str, sort_keys=True)


def _loads(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


class HostStore:
    """Small SQLite store, safe for one writer and many read-only readers."""

    def __init__(self, path: str | Path, *, read_only: bool = False) -> None:
        self.path = Path(path)
        self.read_only = bool(read_only)
        self._lock = threading.RLock()
        if self.read_only:
            if not self.path.exists():
                raise FileNotFoundError(f"host store does not exist: {self.path}")
            self._conn = sqlite3.connect(
                f"file:{self.path.as_posix()}?mode=ro",
                uri=True,
                timeout=10.0,
                check_same_thread=False,
            )
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA query_only = ON")
            self._conn.execute("PRAGMA busy_timeout = 10000")
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), timeout=10.0, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA busy_timeout = 10000")
        self._conn.executescript(_SCHEMA)
        self._conn.execute(
            "INSERT OR IGNORE INTO svc_state (id, updated_at) VALUES (1, ?)",
            (_iso(),),
        )
        self._conn.commit()

    # -- state ----------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM svc_state WHERE id = 1").fetchone()
        return dict(row) if row is not None else {}

    def set_state(self, now: datetime | None = None, **fields: Any) -> dict[str, Any]:
        unknown = set(fields) - STATE_FIELDS
        if unknown:
            raise ValueError(f"unknown host-state field(s): {', '.join(sorted(unknown))}")
        values = {name: str(value) if value is not None else "" for name, value in fields.items()}
        values["updated_at"] = _iso(now)
        assignments = ", ".join(f"{name} = ?" for name in values)
        with self._lock:
            self._conn.execute(
                f"UPDATE svc_state SET {assignments} WHERE id = 1",
                tuple(values.values()),
            )
            self._conn.commit()
        return self.state()

    # -- journal --------------------------------------------------------------

    def record(
        self,
        kind: str,
        detail: Mapping[str, Any] | None = None,
        *,
        exchange: str = "",
        now: datetime | None = None,
    ) -> dict[str, Any]:
        event_id = uuid4().hex
        at = _iso(now)
        with self._lock:
            self._conn.execute(
                "INSERT INTO svc_events (event_id, at, kind, exchange, detail_json) "
                "VALUES (?, ?, ?, ?, ?)",
                (event_id, at, str(kind), str(exchange).upper(), _json(detail)),
            )
            self._conn.commit()
            seq = self._conn.execute(
                "SELECT seq FROM svc_events WHERE event_id = ?", (event_id,)
            ).fetchone()[0]
        return {
            "seq": int(seq),
            "event_id": event_id,
            "at": at,
            "kind": str(kind),
            "exchange": str(exchange).upper(),
            "detail": _loads(_json(detail)),
        }

    def events(self, *, limit: int = 100) -> list[dict[str, Any]]:
        capped = max(1, min(int(limit), 1000))
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM svc_events ORDER BY seq DESC LIMIT ?", (capped,)
            ).fetchall()
        events: list[dict[str, Any]] = []
        for row in rows:
            body = dict(row)
            body["detail"] = _loads(body.pop("detail_json", "{}"))
            events.append(body)
        return events

    def mark_once(self, key: str, now: datetime | None = None) -> bool:
        """Claim a dedupe key; ``False`` means it was already claimed."""

        with self._lock:
            cursor = self._conn.execute(
                "INSERT OR IGNORE INTO svc_marks (mark_key, at) VALUES (?, ?)",
                (str(key), _iso(now)),
            )
            self._conn.commit()
        return cursor.rowcount == 1

    def has_missed_notice(
        self,
        *,
        exchange: str,
        action: str,
        due_at: str,
    ) -> bool:
        """Return whether this missed occurrence is already in the journal.

        The check reads the append-only event table as well as ``svc_marks`` so
        a host upgrading from the old per-trading-date key cannot append a
        second notice for an occurrence that is already recorded.  Existing
        events are never rewritten or removed.
        """

        wanted_exchange = str(exchange).strip().upper()
        wanted_action = str(action)
        wanted_due = str(due_at)
        with self._lock:
            rows = self._conn.execute(
                "SELECT detail_json FROM svc_events "
                "WHERE kind = 'schedule.missed' AND exchange = ?",
                (wanted_exchange,),
            ).fetchall()
        for row in rows:
            detail = _loads(row["detail_json"])
            if (
                str(detail.get("action") or "") == wanted_action
                and str(detail.get("due_at") or "") == wanted_due
            ):
                return True
        return False

    # -- operator controls ----------------------------------------------------

    def request(
        self,
        action: str,
        *,
        actor: str,
        reason: str,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        name = str(action or "").strip().lower()
        if name not in ("stop", "restart", "enable_autostart", "disable_autostart"):
            raise ValueError(f"unknown host control: {action!r}")
        request_id = f"req_{uuid4().hex}"
        at = _iso(now)
        with self._lock:
            self._conn.execute(
                "INSERT INTO svc_requests (request_id, action, actor, reason, requested_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (request_id, name, str(actor), str(reason), at),
            )
            self._conn.commit()
        return {
            "request_id": request_id,
            "action": name,
            "actor": str(actor),
            "reason": str(reason),
            "requested_at": at,
            "consumed_at": "",
        }

    def pending_requests(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM svc_requests WHERE consumed_at = '' "
                "ORDER BY requested_at, rowid"
            ).fetchall()
        return [self._decode_request(row) for row in rows]

    def requests(self, *, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM svc_requests ORDER BY requested_at DESC, rowid DESC LIMIT ?",
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        return [self._decode_request(row) for row in rows]

    def consume(
        self,
        request_id: str,
        *,
        result: Mapping[str, Any] | None = None,
        now: datetime | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE svc_requests SET consumed_at = ?, result_json = ? "
                "WHERE request_id = ? AND consumed_at = ''",
                (_iso(now), _json(result), str(request_id)),
            )
            self._conn.commit()

    @staticmethod
    def _decode_request(row: sqlite3.Row) -> dict[str, Any]:
        body = dict(row)
        body["result"] = _loads(body.pop("result_json", "{}"))
        return body

    def close(self) -> None:
        with self._lock:
            self._conn.close()


__all__ = ["HostStore"]

"""Durable AT-01 autonomy state in the existing NovaMarket SQLite file.

The schema is additive and separately versioned through ``autonomy_meta``;
the market-data store's ``PRAGMA user_version`` is never touched.  Only the
tables needed by the runtime shell are created.  Decision/exit tables are
deliberately absent until AT-03/AT-05.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from novacontrol.novamarket.autonomy.authorization import (
    AuthorizationGrant,
    AuthorizationScope,
)
from novacontrol.novamarket.autonomy.market_status import SessionNotice
from novacontrol.novamarket.autonomy.models import (
    ACTIVE_MONITORING_STATUSES,
    AutonomyConfig,
    AutonomyLeaseError,
    AutonomyStateError,
    AutonomyStoreError,
    AutonomyValidationError,
    MonitoringConfig,
)

_SCHEMA_VERSION = 7

#: Additive v5 schema: the append-only operator/control audit.  Every statement
#: uses IF NOT EXISTS, so an existing v4 store gains the table without touching
#: its runtime, lease, cycle or configuration rows.
_CONTROL_SCHEMA = """
CREATE TABLE IF NOT EXISTS autonomy_control_events (
    seq INTEGER PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    occurred_at TEXT NOT NULL,
    operation TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    from_mode TEXT NOT NULL DEFAULT '',
    requested_mode TEXT NOT NULL DEFAULT '',
    resulting_mode TEXT NOT NULL DEFAULT '',
    desired_mode TEXT NOT NULL DEFAULT '',
    lease_owner TEXT NOT NULL DEFAULT '',
    lease_valid INTEGER NOT NULL DEFAULT 0,
    outcome TEXT NOT NULL,
    error TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_autonomy_control_events_occurred
    ON autonomy_control_events(occurred_at DESC);
"""

#: Additive v6 schema: the daily orchestrator's per-exchange day state, its
#: idempotent action ledger, its append-only event stream, official session
#: notices and the persistent operator authorization.  Every statement uses
#: IF NOT EXISTS, so an existing store gains the tables without touching its
#: runtime, lease, configuration or monitoring rows.
_SESSION_SCHEMA = """
CREATE TABLE IF NOT EXISTS autonomy_session_notices (
    notice_id TEXT PRIMARY KEY,
    exchange TEXT NOT NULL,
    trading_date TEXT NOT NULL,
    kind TEXT NOT NULL,
    opens_at TEXT NOT NULL DEFAULT '',
    closes_at TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    observed_at TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    revoked_at TEXT,
    revocation_reason TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_autonomy_session_notices_day
    ON autonomy_session_notices(exchange, trading_date);
CREATE TABLE IF NOT EXISTS autonomy_session_state (
    exchange TEXT NOT NULL,
    trading_date TEXT NOT NULL,
    state TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT '',
    market_reason TEXT NOT NULL DEFAULT '',
    market_payload_json TEXT NOT NULL DEFAULT '{}',
    lifecycle TEXT NOT NULL DEFAULT 'idle',
    readiness_stage TEXT NOT NULL DEFAULT '',
    premarket_ready INTEGER NOT NULL DEFAULT 0,
    activation_ready INTEGER NOT NULL DEFAULT 0,
    authorization_id TEXT NOT NULL DEFAULT '',
    authorization_fingerprint TEXT NOT NULL DEFAULT '',
    deferred_json TEXT NOT NULL DEFAULT '[]',
    last_action TEXT NOT NULL DEFAULT '',
    last_action_at TEXT,
    last_error TEXT NOT NULL DEFAULT '',
    next_action TEXT NOT NULL DEFAULT '',
    next_action_at TEXT,
    started_at TEXT,
    activated_at TEXT,
    activation_mode TEXT NOT NULL DEFAULT '',
    closed_at TEXT,
    reconciled_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (exchange, trading_date)
);
CREATE TABLE IF NOT EXISTS autonomy_session_actions (
    action_key TEXT PRIMARY KEY,
    exchange TEXT NOT NULL,
    trading_date TEXT NOT NULL,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    detail_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_autonomy_session_actions_day
    ON autonomy_session_actions(exchange, trading_date, action);
CREATE TABLE IF NOT EXISTS autonomy_session_events (
    seq INTEGER PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    occurred_at TEXT NOT NULL,
    exchange TEXT NOT NULL DEFAULT '',
    trading_date TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    outcome TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_autonomy_session_events_occurred
    ON autonomy_session_events(occurred_at DESC);
CREATE TABLE IF NOT EXISTS autonomy_authorization (
    authorization_id TEXT PRIMARY KEY,
    scope_json TEXT NOT NULL,
    scope_fingerprint TEXT NOT NULL,
    granted_by TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    expires_at TEXT,
    revoked_at TEXT,
    revocation_reason TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    recurring INTEGER NOT NULL DEFAULT 1,
    paper_only INTEGER NOT NULL DEFAULT 1,
    live_trading INTEGER NOT NULL DEFAULT 0,
    broker_connected INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS autonomy_authorization_events (
    seq INTEGER PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    occurred_at TEXT NOT NULL,
    authorization_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    scope_json TEXT NOT NULL DEFAULT '{}',
    outcome TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_autonomy_authorization_events_occurred
    ON autonomy_authorization_events(occurred_at DESC);
"""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS autonomy_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS autonomy_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    config_version INTEGER NOT NULL,
    portfolio_ids_json TEXT NOT NULL DEFAULT '[]',
    paused_exit_policy TEXT NOT NULL DEFAULT 'protective',
    lease_seconds INTEGER NOT NULL DEFAULT 60,
    max_cycle_seconds INTEGER NOT NULL DEFAULT 30,
    auto_start INTEGER NOT NULL DEFAULT 1,
    auto_start_mode TEXT NOT NULL DEFAULT 'autonomous',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS autonomy_runtime (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    mode TEXT NOT NULL DEFAULT 'disabled',
    desired_mode TEXT NOT NULL DEFAULT 'disabled',
    runtime_state TEXT NOT NULL DEFAULT 'stopped',
    owner_id TEXT NOT NULL DEFAULT '',
    lease_token TEXT NOT NULL DEFAULT '',
    lease_expires_at TEXT,
    heartbeat_at TEXT,
    active_cycle_id TEXT,
    last_error TEXT NOT NULL DEFAULT '',
    last_reason TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS autonomy_cycles (
    cycle_id TEXT PRIMARY KEY,
    cycle_key TEXT NOT NULL UNIQUE,
    owner_id TEXT NOT NULL,
    lease_token TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    last_error TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_autonomy_cycles_one_running
    ON autonomy_cycles(status) WHERE status = 'running';
CREATE TABLE IF NOT EXISTS autonomy_monitoring_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    enabled INTEGER NOT NULL DEFAULT 1,
    exchange TEXT NOT NULL DEFAULT 'XNSE',
    interval_seconds INTEGER NOT NULL DEFAULT 900,
    max_instruments_per_cycle INTEGER NOT NULL DEFAULT 20,
    retry_max INTEGER NOT NULL DEFAULT 2,
    cycle_timeout_seconds INTEGER NOT NULL DEFAULT 120,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS autonomy_monitoring_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    rotation_cursor INTEGER NOT NULL DEFAULT 0,
    last_cycle_id TEXT,
    last_completed_at TEXT,
    last_attempt_at TEXT,
    last_error_code TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS autonomy_monitoring_cycles (
    cycle_id TEXT PRIMARY KEY,
    autonomy_cycle_id TEXT NOT NULL DEFAULT '',
    cycle_key TEXT NOT NULL UNIQUE,
    owner_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    exchange TEXT NOT NULL,
    trading_date TEXT NOT NULL,
    calendar_verified INTEGER NOT NULL DEFAULT 0,
    calendar_source TEXT NOT NULL DEFAULT '',
    session_state TEXT NOT NULL DEFAULT 'unknown',
    session_eligible INTEGER NOT NULL DEFAULT 0,
    phase TEXT NOT NULL,
    status TEXT NOT NULL,
    trigger TEXT NOT NULL DEFAULT 'scheduled',
    started_at TEXT NOT NULL,
    finished_at TEXT,
    discovered_count INTEGER NOT NULL DEFAULT 0,
    eligible_count INTEGER NOT NULL DEFAULT 0,
    processed_count INTEGER NOT NULL DEFAULT 0,
    deferred_count INTEGER NOT NULL DEFAULT 0,
    rejected_count INTEGER NOT NULL DEFAULT 0,
    rotation_start INTEGER NOT NULL DEFAULT 0,
    rotation_end INTEGER NOT NULL DEFAULT 0,
    error_code TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_autonomy_monitoring_cycles_started
    ON autonomy_monitoring_cycles(started_at DESC);
CREATE TABLE IF NOT EXISTS autonomy_monitoring_candidates (
    cycle_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    symbol TEXT NOT NULL DEFAULT '',
    exchange TEXT NOT NULL DEFAULT '',
    disposition TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    rank INTEGER NOT NULL DEFAULT 0,
    data_quality TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (cycle_id, instrument_id)
);
"""


def _utc(value: datetime | None = None) -> datetime:
    moment = value or datetime.now(UTC)
    if moment.tzinfo is None:
        raise ValueError("autonomy timestamps must be timezone-aware")
    return moment.astimezone(UTC)


def _iso(value: datetime | None = None) -> str:
    return _utc(value).isoformat()


def _parse(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


_CONTROL_FIELDS = (
    "event_id",
    "occurred_at",
    "operation",
    "actor",
    "reason",
    "from_mode",
    "requested_mode",
    "resulting_mode",
    "desired_mode",
    "lease_owner",
    "lease_valid",
    "outcome",
    "error",
    "details_json",
)


def _control_values(control: dict[str, Any]) -> tuple[Any, ...]:
    """Normalise one control event for the append-only insert."""

    occurred = control.get("occurred_at")
    if not isinstance(occurred, datetime):
        raise ValueError("a control event needs a timezone-aware occurred_at")
    operation = str(control.get("operation") or "").strip().lower()
    outcome = str(control.get("outcome") or "").strip().lower()
    if not operation or not outcome:
        raise ValueError("a control event needs an operation and an outcome")
    details = control.get("details")
    return (
        str(control.get("event_id") or uuid4().hex),
        _iso(occurred),
        operation,
        str(control.get("actor") or "system"),
        str(control.get("reason") or ""),
        str(control.get("from_mode") or ""),
        str(control.get("requested_mode") or ""),
        str(control.get("resulting_mode") or ""),
        str(control.get("desired_mode") or ""),
        str(control.get("lease_owner") or ""),
        1 if control.get("lease_valid") else 0,
        outcome,
        str(control.get("error") or ""),
        json.dumps(
            details if isinstance(details, dict) else {},
            sort_keys=True,
            separators=(",", ":"),
        ),
    )


def _insert_control_event(conn: sqlite3.Connection, control: dict[str, Any]) -> None:
    """Insert one immutable control event on the caller's transaction."""

    placeholders = ", ".join("?" for _ in _CONTROL_FIELDS)
    conn.execute(
        f"INSERT INTO autonomy_control_events ({', '.join(_CONTROL_FIELDS)}) "
        f"VALUES ({placeholders})",
        _control_values(control),
    )


def _json(value: object, *, fallback: str = "{}") -> str:
    if value is None:
        return fallback
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    except (TypeError, ValueError) as exc:
        raise AutonomyValidationError(f"value is not JSON serialisable: {exc}") from exc


def _loads(value: object) -> Any:
    try:
        return json.loads(str(value or "{}"))
    except (TypeError, ValueError):
        return {}


def _optional_iso(value: object) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return _iso(value)
    try:
        return _iso(datetime.fromisoformat(str(value)))
    except ValueError as exc:
        raise AutonomyValidationError(
            f"stored session timestamp {value!r} is not ISO-8601"
        ) from exc


def _notice_from_row(row: sqlite3.Row) -> SessionNotice:
    observed = _parse(row["observed_at"])
    if observed is None:
        raise AutonomyStoreError("a stored session notice has no observed_at")
    return SessionNotice(
        notice_id=str(row["notice_id"]),
        exchange=str(row["exchange"]),
        trading_date=date.fromisoformat(str(row["trading_date"])),
        kind=str(row["kind"]),
        source=str(row["source"]),
        observed_at=observed,
        reason=str(row["reason"] or ""),
        opens_at=str(row["opens_at"] or ""),
        closes_at=str(row["closes_at"] or ""),
        revoked_at=_parse(row["revoked_at"]),
    )


def _session_state_from_row(row: sqlite3.Row) -> dict[str, Any]:
    body = dict(row)
    body["market_payload"] = _loads(body.pop("market_payload_json", "{}"))
    body["deferred"] = _loads(body.pop("deferred_json", "[]"))
    body["premarket_ready"] = bool(body.get("premarket_ready"))
    body["activation_ready"] = bool(body.get("activation_ready"))
    return body


def _grant_from_row(row: sqlite3.Row) -> AuthorizationGrant:
    scope = AuthorizationScope.from_dict(_loads(row["scope_json"]))
    granted_at = _parse(row["granted_at"])
    effective = _parse(row["effective_from"])
    if granted_at is None or effective is None:
        raise AutonomyStoreError("a stored authorization has no valid timestamps")
    return AuthorizationGrant(
        authorization_id=str(row["authorization_id"]),
        scope=scope,
        granted_by=str(row["granted_by"]),
        granted_at=granted_at,
        effective_from=effective,
        expires_at=_parse(row["expires_at"]),
        revoked_at=_parse(row["revoked_at"]),
        revocation_reason=str(row["revocation_reason"] or ""),
        reason=str(row["reason"] or ""),
        recurring=bool(row["recurring"]),
        paper_only=bool(row["paper_only"]),
        live_trading=bool(row["live_trading"]),
        broker_connected=bool(row["broker_connected"]),
    )


class AutonomyStore:
    """A small, transactionally safe SQLite store for AT-01 state."""

    def __init__(
        self,
        path: str | Path,
        *,
        busy_timeout: float = 5.0,
        read_only: bool = False,
    ) -> None:
        self.path = str(path) if str(path) == ":memory:" else str(Path(path))
        self._lock = RLock()
        self.read_only = bool(read_only)
        try:
            if self.read_only:
                if self.path == ":memory:":
                    raise AutonomyStoreError(
                        "an in-memory autonomy store cannot be opened read-only"
                    )
                self._conn = sqlite3.connect(
                    f"file:{Path(self.path).as_posix()}?mode=ro",
                    uri=True,
                    timeout=busy_timeout,
                    check_same_thread=False,
                )
                self._conn.row_factory = sqlite3.Row
                self._conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout * 1000)}")
            else:
                self._conn = sqlite3.connect(
                    self.path, timeout=busy_timeout, check_same_thread=False
                )
                self._conn.row_factory = sqlite3.Row
                self._conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout * 1000)}")
                if self.path != ":memory:":
                    self._conn.execute("PRAGMA journal_mode = WAL")
                self._initialize()
        except sqlite3.Error as exc:
            raise AutonomyStoreError(
                f"could not open the autonomy store: {type(exc).__name__}: {exc}"
            ) from exc

    def _initialize(self) -> None:
        with self._lock:
            try:
                self._conn.executescript(_SCHEMA)
                self._conn.executescript(_CONTROL_SCHEMA)
                self._conn.executescript(_SESSION_SCHEMA)
                # Additive v3 migration: older v2 databases gain the persisted
                # NM-05 data-quality label without rewriting existing rows.
                columns = {
                    item["name"]
                    for item in self._conn.execute(
                        "PRAGMA table_info(autonomy_monitoring_candidates)"
                    )
                }
                if "data_quality" not in columns:
                    self._conn.execute(
                        "ALTER TABLE autonomy_monitoring_candidates "
                        "ADD COLUMN data_quality TEXT NOT NULL DEFAULT ''"
                    )
                # Additive v4 migration: existing stores gain the application
                # auto-start policy without changing any persisted mode or lease.
                config_columns = {
                    item["name"]
                    for item in self._conn.execute(
                        "PRAGMA table_info(autonomy_config)"
                    )
                }
                if "auto_start" not in config_columns:
                    self._conn.execute(
                        "ALTER TABLE autonomy_config "
                        "ADD COLUMN auto_start INTEGER NOT NULL DEFAULT 1"
                    )
                if "auto_start_mode" not in config_columns:
                    self._conn.execute(
                        "ALTER TABLE autonomy_config ADD COLUMN auto_start_mode "
                        "TEXT NOT NULL DEFAULT 'autonomous'"
                    )
                # Additive v7 migration: distinguish a monitoring activation
                # from an autonomous one without changing old rows.
                session_columns = {
                    item["name"]
                    for item in self._conn.execute(
                        "PRAGMA table_info(autonomy_session_state)"
                    )
                }
                if "activation_mode" not in session_columns:
                    self._conn.execute(
                        "ALTER TABLE autonomy_session_state ADD COLUMN "
                        "activation_mode TEXT NOT NULL DEFAULT ''"
                    )
                row = self._conn.execute(
                    "SELECT value FROM autonomy_meta WHERE key = 'schema_version'"
                ).fetchone()
                if row is None:
                    self._conn.execute(
                        "INSERT INTO autonomy_meta(key, value) VALUES(?, ?)",
                        ("schema_version", str(_SCHEMA_VERSION)),
                    )
                elif int(row["value"]) > _SCHEMA_VERSION:
                    raise AutonomyStoreError(
                        "unsupported autonomy schema version "
                        f"{row['value']}; this build supports {_SCHEMA_VERSION}"
                    )
                elif int(row["value"]) < _SCHEMA_VERSION:
                    # Additive migration: every table above was created with
                    # IF NOT EXISTS, so the version row is the only marker.
                    self._conn.execute(
                        "UPDATE autonomy_meta SET value = ? WHERE key = "
                        "'schema_version'",
                        (str(_SCHEMA_VERSION),),
                    )
                now = _iso()
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_config
                        (id, config_version, portfolio_ids_json, paused_exit_policy,
                         lease_seconds, max_cycle_seconds, auto_start,
                         auto_start_mode, updated_at)
                    VALUES (1, 2, '[]', 'protective', 60, 30, 1, 'autonomous', ?)
                    """,
                    (now,),
                )
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_runtime
                        (id, mode, desired_mode, runtime_state, owner_id,
                         lease_token, lease_expires_at, heartbeat_at,
                         active_cycle_id, last_error, last_reason, updated_at)
                    VALUES (1, 'disabled', 'disabled', 'stopped', '', '', NULL,
                            NULL, NULL, '', '', ?)
                    """,
                    (now,),
                )
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_monitoring_config
                        (id, enabled, exchange, interval_seconds,
                         max_instruments_per_cycle, retry_max,
                         cycle_timeout_seconds, updated_at)
                    VALUES (1, 1, 'XNSE', 900, 20, 2, 120, ?)
                    """,
                    (now,),
                )
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_monitoring_state
                        (id, rotation_cursor, last_cycle_id, last_completed_at,
                         last_attempt_at, last_error_code, last_error,
                         consecutive_failures, updated_at)
                    VALUES (1, 0, NULL, NULL, NULL, '', '', 0, ?)
                    """,
                    (now,),
                )
                self._conn.commit()
            except AutonomyStoreError:
                raise
            except (sqlite3.Error, ValueError) as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not initialise the autonomy store: {type(exc).__name__}: {exc}"
                ) from exc

    # -- shared connection access for later autonomy phases -----------------

    @property
    def connection(self) -> sqlite3.Connection:
        """The one SQLite connection for additive AT-03 decision tables."""

        return self._conn

    @property
    def lock(self) -> RLock:
        """The connection's re-entrant lock, shared by additive tables."""

        return self._lock

    # -- reads ---------------------------------------------------------------

    def config(self) -> AutonomyConfig:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM autonomy_config WHERE id = 1"
            ).fetchone()
        if row is None:
            raise AutonomyStoreError("autonomy configuration row is missing")
        try:
            portfolio_ids = tuple(json.loads(row["portfolio_ids_json"]))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise AutonomyStoreError("stored autonomy portfolio_ids are invalid") from exc
        return AutonomyConfig(
            config_version=int(row["config_version"]),
            portfolio_ids=portfolio_ids,
            paused_exit_policy=str(row["paused_exit_policy"]),
            lease_seconds=int(row["lease_seconds"]),
            max_cycle_seconds=int(row["max_cycle_seconds"]),
            auto_start=bool(row["auto_start"]),
            auto_start_mode=str(row["auto_start_mode"]),
        )

    def set_portfolio_ids(
        self, portfolio_ids: Sequence[str], *, now: datetime
    ) -> AutonomyConfig:
        """Persist the selected paper portfolios.

        ``portfolio_ids`` is the one autonomy configuration field that had no
        mutation door: a caller could only hand-edit ``portfolio_ids_json``,
        bypassing validation. It is written here instead, so the selection is
        checked and cannot change while the runtime is able to run. Every other
        configuration column is preserved.
        """

        if isinstance(portfolio_ids, (str, bytes)):
            raise AutonomyValidationError(
                "portfolio_ids must be a sequence of ids, not one string"
            )
        selected: list[str] = []
        for value in portfolio_ids:
            if not isinstance(value, str):
                raise AutonomyValidationError("portfolio_ids must contain strings")
            text = value.strip()
            if not text:
                raise AutonomyValidationError("portfolio_ids must not contain blanks")
            if text in selected:
                raise AutonomyValidationError(
                    f"portfolio id {text!r} is selected twice"
                )
            selected.append(text)
        with self._lock:
            try:
                runtime = self._conn.execute(
                    "SELECT mode, runtime_state, owner_id, lease_token, "
                    "active_cycle_id FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                if runtime is None:
                    raise AutonomyStoreError("autonomy runtime row is missing")
                if (
                    str(runtime["mode"]) != "disabled"
                    or str(runtime["owner_id"]).strip()
                    or str(runtime["lease_token"]).strip()
                    or runtime["active_cycle_id"]
                ):
                    raise AutonomyStateError(
                        "portfolio selection can only change while the runtime is "
                        f"disabled and unleased (mode={runtime['mode']!r}, "
                        f"state={runtime['runtime_state']!r})"
                    )
                current = self._conn.execute(
                    "SELECT config_version FROM autonomy_config WHERE id = 1"
                ).fetchone()
                if current is None:
                    raise AutonomyStoreError("autonomy configuration row is missing")
                self._conn.execute(
                    "UPDATE autonomy_config SET portfolio_ids_json = ?, "
                    "config_version = ?, updated_at = ? WHERE id = 1",
                    (
                        json.dumps(selected),
                        int(current["config_version"]) + 1,
                        now.astimezone(UTC).isoformat(),
                    ),
                )
                self._conn.commit()
            except (AutonomyStateError, AutonomyValidationError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    "could not save the portfolio selection: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
        return self.config()

    def save_auto_start(
        self, *, enabled: bool, mode: str, now: datetime
    ) -> AutonomyConfig:
        """Persist the application-start policy without touching the live mode."""

        normalized = str(mode or "").strip().lower()
        if normalized not in ("monitoring", "autonomous"):
            raise AutonomyValidationError(
                "auto_start_mode must be 'monitoring' or 'autonomous'"
            )
        with self._lock:
            try:
                self._conn.execute(
                    """
                    UPDATE autonomy_config
                    SET auto_start = ?, auto_start_mode = ?, config_version = 2,
                        updated_at = ?
                    WHERE id = 1
                    """,
                    (1 if enabled else 0, normalized, _iso(_utc(now))),
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not persist the autonomy auto-start policy: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
        return self.config()

    def snapshot(self, now: datetime) -> dict[str, Any]:
        """Read the runtime row, computed lease validity and active cycle."""

        moment = _utc(now)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM autonomy_runtime WHERE id = 1"
            ).fetchone()
            active = self._conn.execute(
                "SELECT * FROM autonomy_cycles WHERE status = 'running' "
                "ORDER BY started_at LIMIT 1"
            ).fetchone()
        if row is None:
            raise AutonomyStoreError("autonomy runtime row is missing")
        expires = _parse(row["lease_expires_at"])
        holder = str(row["owner_id"] or "")
        valid = bool(holder and expires is not None and expires > moment)
        return {
            "mode": str(row["mode"]),
            "desired_mode": str(row["desired_mode"]),
            "runtime_state": str(row["runtime_state"]),
            "owner_id": holder,
            "lease_token": str(row["lease_token"] or ""),
            "lease_expires_at": expires.isoformat() if expires else None,
            "heartbeat_at": row["heartbeat_at"],
            "active_cycle_id": row["active_cycle_id"],
            "last_error": str(row["last_error"] or ""),
            "last_reason": str(row["last_reason"] or ""),
            "updated_at": row["updated_at"],
            "lease": {
                "owner": holder,
                "expires_at": expires.isoformat() if expires else None,
                "valid": valid,
                "held": valid,
            },
            "active_cycle": dict(active) if active is not None else None,
        }

    # -- lifecycle/recovery --------------------------------------------------

    def recover(self, now: datetime) -> dict[str, Any]:
        """Clear stale ownership, preserving a live foreign lease.

        A process that starts while another process holds a live lease must not
        erase that owner's state.  It reports a conflict and stays safe.
        """

        moment = _utc(now)
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                row = self._conn.execute(
                    "SELECT * FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                if row is None:
                    raise AutonomyStoreError("autonomy runtime row is missing")
                expires = _parse(row["lease_expires_at"])
                holder = str(row["owner_id"] or "")
                if holder and expires is not None and expires > moment:
                    self._conn.commit()
                    return self.snapshot(moment)
                # No live lease: any remaining cycle owner is interrupted, not
                # completed.  The runtime does not auto-submit or auto-resume.
                self._conn.execute(
                    "UPDATE autonomy_cycles SET status = 'interrupted', "
                    "finished_at = ?, last_error = ? WHERE status = 'running'",
                    (
                        _iso(moment),
                        "runtime ownership ended without a completed cycle",
                    ),
                )
                self._interrupt_monitoring_cycles(
                    moment,
                    "runtime ownership ended before the monitoring cycle completed",
                )
                self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET mode = 'disabled', desired_mode = 'disabled',
                        runtime_state = 'stopped', owner_id = '',
                        lease_token = '', lease_expires_at = NULL,
                        heartbeat_at = NULL, active_cycle_id = NULL,
                        last_error = '', last_reason = 'safe restart',
                        updated_at = ?
                    WHERE id = 1
                    """,
                    (_iso(moment),),
                )
                self._conn.commit()
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not recover the autonomy store: {type(exc).__name__}: {exc}"
                ) from exc
        return self.snapshot(moment)

    def acquire_lease(
        self,
        owner_id: str,
        lease_token: str,
        *,
        lease_seconds: int,
        now: datetime,
    ) -> bool:
        """Atomically acquire/renew the one runtime lease."""

        moment = _utc(now)
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                row = self._conn.execute(
                    "SELECT * FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                if row is None:
                    raise AutonomyStoreError("autonomy runtime row is missing")
                expires = _parse(row["lease_expires_at"])
                holder = str(row["owner_id"] or "")
                if holder and holder != owner_id and expires and expires > moment:
                    self._conn.rollback()
                    return False
                if holder and expires and expires <= moment:
                    self._conn.execute(
                        "UPDATE autonomy_cycles SET status = 'interrupted', "
                        "finished_at = ?, last_error = ? WHERE status = 'running'",
                        (_iso(moment), "lease expired before the cycle completed"),
                    )
                self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET owner_id = ?, lease_token = ?, lease_expires_at = ?,
                        heartbeat_at = ?, runtime_state = 'running',
                        last_error = '', updated_at = ?
                    WHERE id = 1
                    """,
                    (
                        owner_id,
                        lease_token,
                        _iso(moment + timedelta(seconds=lease_seconds)),
                        _iso(moment),
                        _iso(moment),
                    ),
                )
                self._conn.commit()
                return True
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not acquire the autonomy lease: {type(exc).__name__}: {exc}"
                ) from exc

    def heartbeat(
        self,
        owner_id: str,
        lease_token: str,
        *,
        lease_seconds: int,
        now: datetime,
    ) -> bool:
        moment = _utc(now)
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET lease_expires_at = ?, heartbeat_at = ?, updated_at = ?
                    WHERE id = 1 AND owner_id = ? AND lease_token = ?
                      AND (lease_expires_at IS NOT NULL AND lease_expires_at > ?)
                    """,
                    (
                        _iso(moment + timedelta(seconds=lease_seconds)),
                        _iso(moment),
                        _iso(moment),
                        owner_id,
                        lease_token,
                        _iso(moment),
                    ),
                )
                self._conn.commit()
                return cursor.rowcount == 1
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not renew the autonomy lease: {type(exc).__name__}: {exc}"
                ) from exc

    def set_runtime_state(
        self,
        owner_id: str,
        lease_token: str,
        *,
        state: str,
        error: str = "",
        reason: str = "",
        now: datetime,
    ) -> bool:
        """Persist the real runtime state without changing lease ownership.

        The API computes ``degraded`` from an expired lease, but operators and
        the Discovery page read the persisted row.  Writing the same computed
        state here removes that split.  The owner/token guard means a stale
        process can never overwrite the current owner's state.
        """

        moment = _utc(now)
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET runtime_state = ?, last_error = ?, last_reason = ?,
                        updated_at = ?
                    WHERE id = 1 AND owner_id = ? AND lease_token = ?
                    """,
                    (
                        str(state),
                        str(error or "")[:2000],
                        str(reason or "")[:500],
                        _iso(moment),
                        owner_id,
                        lease_token,
                    ),
                )
                self._conn.commit()
                return cursor.rowcount == 1
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not persist the runtime state: {type(exc).__name__}: {exc}"
                ) from exc

    def renew_expired_own_lease(
        self,
        owner_id: str,
        lease_token: str,
        *,
        lease_seconds: int,
        now: datetime,
    ) -> bool:
        """Re-acquire this owner's own expired lease without interrupting a cycle.

        The watchdog uses this after a stop-the-world stall longer than the
        lease.  It requires the same owner and token, so it can never take a
        live lease from another process.  Keeping the token means a cycle that
        was already running can still finish under its original claim.
        """

        moment = _utc(now)
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                row = self._conn.execute(
                    "SELECT * FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                if row is None:
                    raise AutonomyStoreError("autonomy runtime row is missing")
                holder = str(row["owner_id"] or "")
                token = str(row["lease_token"] or "")
                if holder != owner_id or token != lease_token:
                    self._conn.rollback()
                    return False
                self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET lease_expires_at = ?, heartbeat_at = ?,
                        runtime_state = 'running', last_error = '',
                        last_reason = 'lease watchdog recovery', updated_at = ?
                    WHERE id = 1 AND owner_id = ? AND lease_token = ?
                    """,
                    (
                        _iso(moment + timedelta(seconds=lease_seconds)),
                        _iso(moment),
                        _iso(moment),
                        owner_id,
                        lease_token,
                    ),
                )
                self._conn.commit()
                return True
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not recover the autonomy lease: {type(exc).__name__}: {exc}"
                ) from exc

    def recover_stale_cycles(
        self,
        *,
        now: datetime,
        max_cycle_seconds: float,
    ) -> list[str]:
        """Interrupt cycles that outlived their bounded runtime.

        This is the watchdog's last resort.  It never completes a cycle and it
        never starts one; it only records the timeout and clears the active
        slot so the next tick is not blocked forever by a dead worker.
        """

        moment = _utc(now)
        cutoff = moment.timestamp() - max(1.0, float(max_cycle_seconds))
        interrupted: list[str] = []
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                rows = self._conn.execute(
                    "SELECT cycle_id, started_at FROM autonomy_cycles "
                    "WHERE status = 'running'"
                ).fetchall()
                for row in rows:
                    started = _parse(row["started_at"])
                    if started is None or started.timestamp() > cutoff:
                        continue
                    cycle_id = str(row["cycle_id"])
                    interrupted.append(cycle_id)
                    self._conn.execute(
                        "UPDATE autonomy_cycles SET status = 'interrupted', "
                        "finished_at = ?, last_error = ? WHERE cycle_id = ?",
                        (
                            _iso(moment),
                            "cycle exceeded the watchdog bound",
                            cycle_id,
                        ),
                    )
                for cycle_id in interrupted:
                    self._conn.execute(
                        "UPDATE autonomy_monitoring_cycles "
                        "SET status = 'failed', phase = 'cancelled', "
                        "error_code = 'WATCHDOG_TIMEOUT', "
                        "error = ?, finished_at = ? "
                        "WHERE autonomy_cycle_id = ? AND status = 'running'",
                        (
                            "the monitoring cycle exceeded the watchdog bound",
                            _iso(moment),
                            cycle_id,
                        ),
                    )
                if interrupted:
                    placeholders = ",".join("?" for _ in interrupted)
                    self._conn.execute(
                        "UPDATE autonomy_runtime SET active_cycle_id = NULL, "
                        "updated_at = ? WHERE active_cycle_id IN ("
                        + placeholders
                        + ")",
                        (_iso(moment), *interrupted),
                    )
                self._conn.commit()
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not expire stale cycles: {type(exc).__name__}: {exc}"
                ) from exc
        return interrupted

    def reconcile_active_cycle(self, *, now: datetime) -> str:
        """Clear an active pointer that no longer names a running cycle."""

        moment = _utc(now)
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT active_cycle_id FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                active = str(row["active_cycle_id"] or "") if row is not None else ""
                if not active:
                    return ""
                running = self._conn.execute(
                    "SELECT 1 FROM autonomy_cycles WHERE cycle_id = ? AND status = 'running'",
                    (active,),
                ).fetchone()
                if running is not None:
                    return ""
                self._conn.execute(
                    "UPDATE autonomy_runtime SET active_cycle_id = NULL, updated_at = ? "
                    "WHERE id = 1 AND active_cycle_id = ?",
                    (_iso(moment), active),
                )
                self._conn.commit()
                return active
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not reconcile the active cycle: {type(exc).__name__}: {exc}"
                ) from exc

    def save_control(
        self,
        owner_id: str,
        lease_token: str,
        *,
        mode: str,
        state: str,
        reason: str,
        now: datetime,
        desired_mode: str | None = None,
        control: dict[str, Any] | None = None,
    ) -> None:
        desired = mode if desired_mode is None else desired_mode
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET mode = ?, desired_mode = ?, runtime_state = ?,
                        last_reason = ?, updated_at = ?
                    WHERE id = 1 AND owner_id = ? AND lease_token = ?
                    """,
                    (
                        mode,
                        desired,
                        state,
                        reason,
                        _iso(now),
                        owner_id,
                        lease_token,
                    ),
                )
                if cursor.rowcount != 1:
                    raise AutonomyLeaseError("the runtime lease is not owned by this instance")
                if control is not None:
                    _insert_control_event(self._conn, dict(control))
                self._conn.commit()
            except AutonomyLeaseError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not persist the autonomy mode: {type(exc).__name__}: {exc}"
                ) from exc

    def append_control_event(
        self,
        *,
        operation: str,
        outcome: str,
        actor: str = "system",
        reason: str = "",
        now: datetime | None = None,
        from_mode: str = "",
        requested_mode: str = "",
        resulting_mode: str = "",
        desired_mode: str = "",
        lease_owner: str = "",
        lease_valid: bool = False,
        error: str = "",
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append one control event; it never updates the runtime row.

        Refused and no-op control attempts use this method so the attempt
        is durable without pretending the mode changed.  Successful
        transitions write their event through ``save_control`` or
        ``release_lease`` inside the same transaction as the state change.
        """

        moment = now or datetime.now(UTC)
        control = {
            "operation": operation,
            "outcome": outcome,
            "actor": actor,
            "reason": reason,
            "occurred_at": moment,
            "from_mode": from_mode,
            "requested_mode": requested_mode,
            "resulting_mode": resulting_mode,
            "desired_mode": desired_mode,
            "lease_owner": lease_owner,
            "lease_valid": lease_valid,
            "error": error,
            "details": details or {},
        }
        with self._lock, self._conn:
            _insert_control_event(self._conn, control)
        stored = dict(control)
        stored["occurred_at"] = _iso(moment)
        stored.pop("details", None)
        return stored

    def control_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        """The newest control events first; the history is append-only."""

        bounded = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomy_control_events ORDER BY seq DESC LIMIT ?",
                (bounded,),
            ).fetchall()
        return [dict(row) for row in rows]

    def release_lease(
        self,
        owner_id: str,
        lease_token: str,
        *,
        reason: str,
        now: datetime,
        control: dict[str, Any] | None = None,
    ) -> None:
        moment = _utc(now)
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                self._conn.execute(
                    "UPDATE autonomy_cycles SET status = 'interrupted', "
                    "finished_at = ?, last_error = ? WHERE status = 'running' "
                    "AND owner_id = ? AND lease_token = ?",
                    (_iso(moment), reason, owner_id, lease_token),
                )
                self._interrupt_monitoring_cycles(
                    moment, reason or "runtime lease released"
                )
                self._conn.execute(
                    """
                    UPDATE autonomy_runtime
                    SET mode = 'disabled', desired_mode = 'disabled',
                        runtime_state = 'stopped', owner_id = '',
                        lease_token = '', lease_expires_at = NULL,
                        heartbeat_at = NULL, active_cycle_id = NULL,
                        last_reason = ?, updated_at = ?
                    WHERE id = 1 AND owner_id = ? AND lease_token = ?
                    """,
                    (reason, _iso(moment), owner_id, lease_token),
                )
                if control is not None:
                    _insert_control_event(self._conn, dict(control))
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not release the autonomy lease: {type(exc).__name__}: {exc}"
                ) from exc

    # -- one active cycle ----------------------------------------------------

    def claim_cycle(
        self,
        cycle_id: str,
        cycle_key: str,
        *,
        owner_id: str,
        lease_token: str,
        now: datetime,
    ) -> dict[str, Any]:
        moment = _utc(now)
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                row = self._conn.execute(
                    "SELECT * FROM autonomy_runtime WHERE id = 1"
                ).fetchone()
                if row is None:
                    raise AutonomyStoreError("autonomy runtime row is missing")
                expires = _parse(row["lease_expires_at"])
                if (
                    str(row["owner_id"] or "") != owner_id
                    or str(row["lease_token"] or "") != lease_token
                    or expires is None
                    or expires <= moment
                ):
                    raise AutonomyLeaseError("an active runtime lease is required")
                if self._conn.execute(
                    "SELECT 1 FROM autonomy_cycles WHERE status = 'running' LIMIT 1"
                ).fetchone():
                    raise AutonomyLeaseError("another autonomy cycle is already active")
                self._conn.execute(
                    """
                    INSERT INTO autonomy_cycles
                        (cycle_id, cycle_key, owner_id, lease_token, status,
                         started_at, finished_at, last_error)
                    VALUES (?, ?, ?, ?, 'running', ?, NULL, '')
                    """,
                    (
                        cycle_id,
                        cycle_key,
                        owner_id,
                        lease_token,
                        _iso(moment),
                    ),
                )
                self._conn.execute(
                    "UPDATE autonomy_runtime SET active_cycle_id = ?, updated_at = ? "
                    "WHERE id = 1",
                    (cycle_id, _iso(moment)),
                )
                self._conn.commit()
            except (AutonomyLeaseError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except sqlite3.IntegrityError as exc:
                self._conn.rollback()
                raise AutonomyLeaseError(
                    "cycle_key or the single-active-cycle constraint was violated"
                ) from exc
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not claim an autonomy cycle: {type(exc).__name__}: {exc}"
                ) from exc
        return self.snapshot(moment)["active_cycle"] or {}

    def finish_cycle(
        self,
        cycle_id: str,
        *,
        owner_id: str,
        status: str,
        error: str = "",
        now: datetime,
    ) -> None:
        moment = _utc(now)
        if status not in {"completed", "failed", "interrupted"}:
            raise AutonomyValidationError(
                "a finished cycle must be completed, failed or interrupted"
            )
        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_cycles
                    SET status = ?, finished_at = ?, last_error = ?
                    WHERE cycle_id = ? AND owner_id = ? AND status = 'running'
                    """,
                    (status, _iso(moment), error, cycle_id, owner_id),
                )
                if cursor.rowcount != 1:
                    raise AutonomyLeaseError("this runtime does not own the active cycle")
                self._conn.execute(
                    "UPDATE autonomy_runtime SET active_cycle_id = NULL, updated_at = ? "
                    "WHERE id = 1 AND active_cycle_id = ?",
                    (_iso(moment), cycle_id),
                )
                self._conn.commit()
            except (AutonomyLeaseError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except AutonomyValidationError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not finish an autonomy cycle: {type(exc).__name__}: {exc}"
                ) from exc

    # -- AT-02 monitoring configuration and state ---------------------------

    def monitoring_config(self) -> MonitoringConfig:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM autonomy_monitoring_config WHERE id = 1"
            ).fetchone()
        if row is None:
            raise AutonomyStoreError("monitoring configuration row is missing")
        return MonitoringConfig(
            enabled=bool(row["enabled"]),
            exchange=str(row["exchange"]),
            interval_seconds=int(row["interval_seconds"]),
            max_instruments_per_cycle=int(row["max_instruments_per_cycle"]),
            retry_max=int(row["retry_max"]),
            cycle_timeout_seconds=int(row["cycle_timeout_seconds"]),
        )

    def save_monitoring_config(
        self, config: MonitoringConfig, *, now: datetime
    ) -> MonitoringConfig:
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_monitoring_config
                    SET enabled = ?, exchange = ?, interval_seconds = ?,
                        max_instruments_per_cycle = ?, retry_max = ?,
                        cycle_timeout_seconds = ?, updated_at = ?
                    WHERE id = 1
                    """,
                    (
                        1 if config.enabled else 0,
                        config.exchange,
                        config.interval_seconds,
                        config.max_instruments_per_cycle,
                        config.retry_max,
                        config.cycle_timeout_seconds,
                        _iso(now),
                    ),
                )
                if cursor.rowcount != 1:
                    raise AutonomyStoreError(
                        "monitoring configuration row is missing"
                    )
                self._conn.commit()
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not save the monitoring configuration: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
        return self.monitoring_config()

    def monitoring_state(self) -> dict[str, Any]:
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_monitoring_state
                        (id, rotation_cursor, last_cycle_id, last_completed_at,
                         last_attempt_at, last_error_code, last_error,
                         consecutive_failures, updated_at)
                    VALUES (1, 0, NULL, NULL, NULL, '', '', 0, ?)
                    """,
                    (_iso(),),
                )
                self._conn.commit()
                row = self._conn.execute(
                    "SELECT * FROM autonomy_monitoring_state WHERE id = 1"
                ).fetchone()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not read the monitoring state: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
        if row is None:
            raise AutonomyStoreError("monitoring state row is missing")
        return {
            "rotation_cursor": max(0, int(row["rotation_cursor"])),
            "last_cycle_id": row["last_cycle_id"],
            "last_completed_at": row["last_completed_at"],
            "last_attempt_at": row["last_attempt_at"],
            "last_error_code": str(row["last_error_code"] or ""),
            "last_error": str(row["last_error"] or ""),
            "consecutive_failures": int(row["consecutive_failures"]),
            "updated_at": row["updated_at"],
        }

    def _update_monitoring_state(self, sets: str, values: tuple[Any, ...]) -> None:
        with self._lock:
            try:
                self._conn.execute(
                    f"UPDATE autonomy_monitoring_state SET {sets} WHERE id = 1",
                    values,
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not update the monitoring state: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc

    def set_monitoring_attempt(self, *, now: datetime) -> None:
        self._update_monitoring_state(
            "last_attempt_at = ?, updated_at = ?", (_iso(now), _iso(now))
        )

    def set_rotation(self, cursor: int, *, now: datetime) -> None:
        self._update_monitoring_state(
            "rotation_cursor = ?, updated_at = ?",
            (max(0, int(cursor)), _iso(now)),
        )

    def note_monitoring_success(self, cycle_id: str, *, now: datetime) -> None:
        self._update_monitoring_state(
            "last_cycle_id = ?, last_completed_at = ?, consecutive_failures = 0, "
            "last_error_code = '', last_error = '', updated_at = ?",
            (cycle_id, _iso(now), _iso(now)),
        )

    def note_monitoring_failure(
        self, code: str, error: str, *, now: datetime
    ) -> None:
        self._update_monitoring_state(
            "consecutive_failures = consecutive_failures + 1, "
            "last_error_code = ?, last_error = ?, updated_at = ?",
            (str(code or ""), str(error or "")[:500], _iso(now)),
        )

    # -- AT-02 monitoring cycles ---------------------------------------------

    def _interrupt_monitoring_cycles(self, moment: datetime, reason: str) -> int:
        """Mark every non-terminal monitoring cycle failed, never completed."""

        active = tuple(sorted(ACTIVE_MONITORING_STATUSES))
        placeholders = ",".join("?" for _ in active)
        cursor = self._conn.execute(
            "UPDATE autonomy_monitoring_cycles SET status = 'failed', "
            "phase = 'cancelled', finished_at = ?, error_code = 'CYCLE_CANCELLED', "
            f"error = ? WHERE status IN ({placeholders})",
            (_iso(moment), reason, *active),
        )
        return int(cursor.rowcount or 0)

    def create_monitoring_cycle(
        self, record: dict[str, Any], *, now: datetime
    ) -> None:
        cycle_id = str(record.get("cycle_id") or "").strip()
        cycle_key = str(record.get("cycle_key") or "").strip()
        if not cycle_id or not cycle_key:
            raise AutonomyValidationError(
                "a monitoring cycle needs a cycle_id and cycle_key"
            )
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT INTO autonomy_monitoring_cycles
                        (cycle_id, autonomy_cycle_id, cycle_key, owner_id, mode,
                         exchange, trading_date, calendar_verified,
                         calendar_source, session_state, session_eligible,
                         phase, status, trigger, started_at, finished_at,
                         discovered_count, eligible_count, processed_count,
                         deferred_count, rejected_count, rotation_start,
                         rotation_end, error_code, error)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL,
                            ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cycle_id,
                        str(record.get("autonomy_cycle_id") or ""),
                        cycle_key,
                        str(record.get("owner_id") or ""),
                        str(record.get("mode") or ""),
                        str(record.get("exchange") or ""),
                        str(record.get("trading_date") or ""),
                        1 if record.get("calendar_verified") else 0,
                        str(record.get("calendar_source") or ""),
                        str(record.get("session_state") or "unknown"),
                        1 if record.get("session_eligible") else 0,
                        str(record.get("phase") or "created"),
                        str(record.get("status") or "created"),
                        str(record.get("trigger") or "scheduled"),
                        str(record.get("started_at") or _iso(now)),
                        int(record.get("discovered_count") or 0),
                        int(record.get("eligible_count") or 0),
                        int(record.get("processed_count") or 0),
                        int(record.get("deferred_count") or 0),
                        int(record.get("rejected_count") or 0),
                        int(record.get("rotation_start") or 0),
                        int(record.get("rotation_end") or 0),
                        str(record.get("error_code") or ""),
                        str(record.get("error") or "")[:1000],
                    ),
                )
                self._conn.commit()
            except sqlite3.IntegrityError as exc:
                self._conn.rollback()
                raise AutonomyValidationError(
                    "a monitoring cycle with this key already exists"
                ) from exc
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not create a monitoring cycle: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc

    _MONITORING_UPDATE_COLUMNS = frozenset(
        {
            "autonomy_cycle_id",
            "phase",
            "status",
            "session_state",
            "session_eligible",
            "calendar_verified",
            "calendar_source",
            "discovered_count",
            "eligible_count",
            "processed_count",
            "deferred_count",
            "rejected_count",
            "rotation_start",
            "rotation_end",
            "error_code",
            "error",
        }
    )

    def update_monitoring_cycle(
        self,
        cycle_id: str,
        *,
        now: datetime,
        finished: bool = False,
        **fields: Any,
    ) -> None:
        unknown = sorted(set(fields) - self._MONITORING_UPDATE_COLUMNS)
        if unknown:
            raise AutonomyValidationError(
                f"unknown monitoring cycle fields: {', '.join(unknown)}"
            )
        if not fields and not finished:
            return
        sets: list[str] = []
        values: list[Any] = []
        for key, value in fields.items():
            sets.append(f"{key} = ?")
            if key in ("session_eligible", "calendar_verified"):
                values.append(1 if value else 0)
            elif key == "error":
                values.append(str(value or "")[:1000])
            else:
                values.append(value)
        if finished:
            sets.append("finished_at = ?")
            values.append(_iso(now))
        values.append(cycle_id)
        with self._lock:
            try:
                cursor = self._conn.execute(
                    f"UPDATE autonomy_monitoring_cycles SET {', '.join(sets)} "
                    "WHERE cycle_id = ?",
                    tuple(values),
                )
                if cursor.rowcount != 1:
                    raise AutonomyStoreError(
                        f"unknown monitoring cycle {cycle_id!r}"
                    )
                self._conn.commit()
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not update a monitoring cycle: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc

    def record_monitoring_candidates(
        self, cycle_id: str, rows: list[dict[str, Any]]
    ) -> None:
        if not rows:
            return
        with self._lock:
            try:
                self._conn.executemany(
                    """
                    INSERT OR REPLACE INTO autonomy_monitoring_candidates
                        (cycle_id, instrument_id, symbol, exchange,
                         disposition, reason, rank, data_quality)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            cycle_id,
                            str(row.get("instrument_id") or ""),
                            str(row.get("symbol") or ""),
                            str(row.get("exchange") or ""),
                            str(row.get("disposition") or ""),
                            str(row.get("reason") or "")[:500],
                            int(row.get("rank") or 0),
                            str(row.get("data_quality") or "")[:40],
                        )
                        for row in rows
                    ],
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not record monitoring candidates: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc

    def monitoring_cycles(self, *, limit: int = 20) -> list[dict[str, Any]]:
        capped = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomy_monitoring_cycles "
                "ORDER BY started_at DESC LIMIT ?",
                (capped,),
            ).fetchall()
        return [dict(row) for row in rows]

    def monitoring_cycle(self, cycle_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM autonomy_monitoring_cycles WHERE cycle_id = ?",
                (cycle_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def latest_monitoring_cycle(self) -> dict[str, Any] | None:
        rows = self.monitoring_cycles(limit=1)
        return rows[0] if rows else None

    def monitoring_candidates(
        self, cycle_id: str, *, limit: int = 500
    ) -> list[dict[str, Any]]:
        capped = max(1, min(int(limit), 2000))
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomy_monitoring_candidates "
                "WHERE cycle_id = ? ORDER BY rank, instrument_id LIMIT ?",
                (cycle_id, capped),
            ).fetchall()
        return [dict(row) for row in rows]

    def recover_monitoring(self, now: datetime) -> int:
        with self._lock:
            try:
                count = self._interrupt_monitoring_cycles(
                    now, "monitoring cycle interrupted by process restart"
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not recover monitoring cycles: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
        return count

    # -- daily orchestrator: official notices --------------------------------

    def save_session_notice(self, notice: SessionNotice) -> dict[str, Any]:
        """Persist one sourced exchange notice for one date (idempotent)."""

        with self._lock:
            try:
                existing = self._conn.execute(
                    "SELECT * FROM autonomy_session_notices WHERE notice_id = ?",
                    (notice.notice_id,),
                ).fetchone()
                if existing is not None:
                    stored = _notice_from_row(existing)
                    if stored.to_dict() != notice.to_dict():
                        raise AutonomyValidationError(
                            f"session notice {notice.notice_id!r} already exists "
                            "with different content"
                        )
                    return stored.to_dict()
                self._conn.execute(
                    """
                    INSERT INTO autonomy_session_notices
                        (notice_id, exchange, trading_date, kind, opens_at,
                         closes_at, source, observed_at, reason, revoked_at,
                         revocation_reason)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        notice.notice_id,
                        notice.exchange,
                        notice.trading_date.isoformat(),
                        notice.kind_name,
                        notice.opens_at,
                        notice.closes_at,
                        notice.source,
                        _iso(notice.observed_at),
                        notice.reason,
                        _iso(notice.revoked_at) if notice.revoked_at else None,
                        "",
                    ),
                )
                self._conn.commit()
            except (AutonomyValidationError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not save a session notice: {type(exc).__name__}: {exc}"
                ) from exc
        return notice.to_dict()

    def session_notices(
        self,
        *,
        exchange: str = "",
        trading_date: date | None = None,
        include_revoked: bool = False,
    ) -> list[SessionNotice]:
        clauses: list[str] = []
        values: list[Any] = []
        if exchange:
            clauses.append("exchange = ?")
            values.append(str(exchange).strip().upper())
        if trading_date is not None:
            clauses.append("trading_date = ?")
            values.append(trading_date.isoformat())
        if not include_revoked:
            clauses.append("revoked_at IS NULL")
        sql = "SELECT * FROM autonomy_session_notices"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY trading_date, exchange, kind"
        with self._lock:
            try:
                rows = self._conn.execute(sql, tuple(values)).fetchall()
            except sqlite3.Error:
                # A read-only view of a pre-v6 store has no notice table yet;
                # that means "no notices", not "the calendar is unusable".
                return []
        return [_notice_from_row(row) for row in rows]

    def revoke_session_notice(
        self, notice_id: str, *, now: datetime, reason: str
    ) -> dict[str, Any]:
        with self._lock:
            try:
                cursor = self._conn.execute(
                    "UPDATE autonomy_session_notices SET revoked_at = ?, "
                    "revocation_reason = ? WHERE notice_id = ? AND revoked_at IS NULL",
                    (_iso(now), str(reason or "")[:500], notice_id),
                )
                if cursor.rowcount != 1:
                    raise AutonomyStoreError(
                        f"unknown or already revoked session notice {notice_id!r}"
                    )
                self._conn.commit()
            except AutonomyStoreError:
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not revoke a session notice: {type(exc).__name__}: {exc}"
                ) from exc
        stored = self.session_notices(include_revoked=True)
        for notice in stored:
            if notice.notice_id == notice_id:
                return notice.to_dict()
        raise AutonomyStoreError(f"session notice {notice_id!r} disappeared")

    # -- daily orchestrator: per-exchange day state --------------------------

    def session_state(
        self, exchange: str, trading_date: str | date
    ) -> dict[str, Any] | None:
        day = (
            trading_date.isoformat()
            if isinstance(trading_date, date)
            else str(trading_date)
        )
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT * FROM autonomy_session_state WHERE exchange = ? "
                    "AND trading_date = ?",
                    (str(exchange).strip().upper(), day),
                ).fetchone()
            except sqlite3.Error:
                return None
        return _session_state_from_row(row) if row is not None else None

    def session_states(self, *, limit: int = 40) -> list[dict[str, Any]]:
        capped = max(1, min(int(limit), 500))
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomy_session_state "
                "ORDER BY trading_date DESC, exchange LIMIT ?",
                (capped,),
            ).fetchall()
        return [_session_state_from_row(row) for row in rows]

    def save_session_state(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Upsert one exchange's persisted day state."""

        exchange = str(payload.get("exchange") or "").strip().upper()
        day = str(payload.get("trading_date") or "").strip()
        state = str(payload.get("state") or "").strip().upper()
        if not exchange or not day or not state:
            raise AutonomyValidationError(
                "a session state needs exchange, trading_date and state"
            )
        values = (
            exchange,
            day,
            state,
            str(payload.get("phase") or ""),
            str(payload.get("market_reason") or "")[:2000],
            _json(payload.get("market_payload")),
            str(payload.get("lifecycle") or "idle"),
            str(payload.get("readiness_stage") or ""),
            1 if payload.get("premarket_ready") else 0,
            1 if payload.get("activation_ready") else 0,
            str(payload.get("authorization_id") or ""),
            str(payload.get("authorization_fingerprint") or ""),
            _json(payload.get("deferred"), fallback="[]"),
            str(payload.get("last_action") or ""),
            _optional_iso(payload.get("last_action_at")),
            str(payload.get("last_error") or "")[:2000],
            str(payload.get("next_action") or ""),
            _optional_iso(payload.get("next_action_at")),
            _optional_iso(payload.get("started_at")),
            _optional_iso(payload.get("activated_at")),
            str(payload.get("activation_mode") or ""),
            _optional_iso(payload.get("closed_at")),
            _optional_iso(payload.get("reconciled_at")),
            _iso(payload.get("updated_at") or datetime.now(UTC)),
        )
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT INTO autonomy_session_state
                        (exchange, trading_date, state, phase, market_reason,
                         market_payload_json, lifecycle, readiness_stage,
                         premarket_ready, activation_ready, authorization_id,
                         authorization_fingerprint, deferred_json, last_action,
                         last_action_at, last_error, next_action, next_action_at,
                         started_at, activated_at, activation_mode, closed_at,
                         reconciled_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(exchange, trading_date) DO UPDATE SET
                        state = excluded.state,
                        phase = excluded.phase,
                        market_reason = excluded.market_reason,
                        market_payload_json = excluded.market_payload_json,
                        lifecycle = excluded.lifecycle,
                        readiness_stage = excluded.readiness_stage,
                        premarket_ready = excluded.premarket_ready,
                        activation_ready = excluded.activation_ready,
                        authorization_id = excluded.authorization_id,
                        authorization_fingerprint = excluded.authorization_fingerprint,
                        deferred_json = excluded.deferred_json,
                        last_action = excluded.last_action,
                        last_action_at = excluded.last_action_at,
                        last_error = excluded.last_error,
                        next_action = excluded.next_action,
                        next_action_at = excluded.next_action_at,
                        started_at = excluded.started_at,
                        activated_at = excluded.activated_at,
                        activation_mode = excluded.activation_mode,
                        closed_at = excluded.closed_at,
                        reconciled_at = excluded.reconciled_at,
                        updated_at = excluded.updated_at
                    """,
                    values,
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not save a session state: {type(exc).__name__}: {exc}"
                ) from exc
        stored = self.session_state(exchange, day)
        if stored is None:
            raise AutonomyStoreError("the saved session state could not be read back")
        return stored

    def record_session_action(
        self,
        *,
        action_key: str,
        exchange: str,
        trading_date: str,
        action: str,
        outcome: str,
        occurred_at: datetime,
        detail: Mapping[str, Any] | None = None,
    ) -> bool:
        """Claim one idempotent action; ``False`` means it already happened."""

        key = str(action_key or "").strip()
        if not key:
            raise AutonomyValidationError("a session action needs an action key")
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    INSERT OR IGNORE INTO autonomy_session_actions
                        (action_key, exchange, trading_date, action, outcome,
                         occurred_at, detail_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        key,
                        str(exchange).strip().upper(),
                        str(trading_date),
                        str(action),
                        str(outcome),
                        _iso(occurred_at),
                        _json(detail),
                    ),
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not record a session action: {type(exc).__name__}: {exc}"
                ) from exc
        return cursor.rowcount == 1

    def claim_session_action(
        self,
        *,
        action_key: str,
        exchange: str,
        trading_date: str,
        action: str,
        outcome: str,
        occurred_at: datetime,
        detail: Mapping[str, Any] | None = None,
        retry_before: datetime | None = None,
    ) -> bool:
        """Atomically claim an action, or re-claim a stale failed attempt.

        ``record_session_action`` is deliberately insert-only.  A retry must
        not create a second row and must not let two hosts run the same step:
        the stale row is moved back to ``running`` with a single conditional
        update, and only the one caller whose update changed a row proceeds.
        """

        if self.record_session_action(
            action_key=action_key,
            exchange=exchange,
            trading_date=trading_date,
            action=action,
            outcome=outcome,
            occurred_at=occurred_at,
            detail=detail,
        ):
            return True
        if retry_before is None:
            return False
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_session_actions
                       SET outcome = ?, occurred_at = ?, detail_json = ?
                     WHERE action_key = ?
                       AND outcome IN ('failed', 'running')
                       AND occurred_at <= ?
                    """,
                    (
                        str(outcome),
                        _iso(occurred_at),
                        _json(detail),
                        str(action_key or "").strip(),
                        _iso(retry_before),
                    ),
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not re-claim a session action: {type(exc).__name__}: {exc}"
                ) from exc
        return cursor.rowcount == 1

    def update_session_action(
        self,
        *,
        action_key: str,
        outcome: str,
        occurred_at: datetime,
        detail: Mapping[str, Any] | None = None,
    ) -> bool:
        """Update the attempt record of one claimed action; never deletes it."""

        key = str(action_key or "").strip()
        if not key:
            raise AutonomyValidationError("a session action needs an action key")
        with self._lock:
            try:
                cursor = self._conn.execute(
                    """
                    UPDATE autonomy_session_actions
                       SET outcome = ?, occurred_at = ?, detail_json = ?
                     WHERE action_key = ?
                    """,
                    (
                        str(outcome),
                        _iso(occurred_at),
                        _json(detail),
                        key,
                    ),
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not update a session action: {type(exc).__name__}: {exc}"
                ) from exc
        return cursor.rowcount == 1

    def session_action(self, action_key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM autonomy_session_actions WHERE action_key = ?",
                (action_key,),
            ).fetchone()
        if row is None:
            return None
        body = dict(row)
        body["detail"] = _loads(body.pop("detail_json", "{}"))
        return body

    def session_actions(
        self, *, exchange: str = "", trading_date: str = "", limit: int = 100
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        values: list[Any] = []
        if exchange:
            clauses.append("exchange = ?")
            values.append(str(exchange).strip().upper())
        if trading_date:
            clauses.append("trading_date = ?")
            values.append(str(trading_date))
        sql = "SELECT * FROM autonomy_session_actions"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY occurred_at DESC LIMIT ?"
        values.append(max(1, min(int(limit), 500)))
        with self._lock:
            rows = self._conn.execute(sql, tuple(values)).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            body = dict(row)
            body["detail"] = _loads(body.pop("detail_json", "{}"))
            result.append(body)
        return result

    def append_session_event(
        self,
        *,
        kind: str,
        occurred_at: datetime,
        exchange: str = "",
        trading_date: str = "",
        outcome: str = "",
        reason: str = "",
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        event_id = uuid4().hex
        with self._lock:
            try:
                self._conn.execute(
                    """
                    INSERT INTO autonomy_session_events
                        (event_id, occurred_at, exchange, trading_date, kind,
                         outcome, reason, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_id,
                        _iso(occurred_at),
                        str(exchange).strip().upper(),
                        str(trading_date),
                        str(kind),
                        str(outcome),
                        str(reason or "")[:2000],
                        _json(payload),
                    ),
                )
                self._conn.commit()
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not append a session event: {type(exc).__name__}: {exc}"
                ) from exc
        return {
            "event_id": event_id,
            "occurred_at": _iso(occurred_at),
            "exchange": str(exchange).strip().upper(),
            "trading_date": str(trading_date),
            "kind": str(kind),
            "outcome": str(outcome),
            "reason": str(reason or ""),
            "payload": dict(payload or {}),
        }

    def session_events(
        self, *, exchange: str = "", limit: int = 50
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM autonomy_session_events"
        values: list[Any] = []
        if exchange:
            sql += " WHERE exchange = ?"
            values.append(str(exchange).strip().upper())
        sql += " ORDER BY seq DESC LIMIT ?"
        values.append(max(1, min(int(limit), 500)))
        with self._lock:
            try:
                rows = self._conn.execute(sql, tuple(values)).fetchall()
            except sqlite3.Error:
                return []
        result: list[dict[str, Any]] = []
        for row in rows:
            body = dict(row)
            body["payload"] = _loads(body.pop("payload_json", "{}"))
            result.append(body)
        return result

    # -- persistent operator authorization -----------------------------------

    def grant_authorization(
        self, grant: AuthorizationGrant, *, now: datetime
    ) -> dict[str, Any]:
        """Persist an operator grant and its audit event atomically."""

        with self._lock:
            try:
                existing = self._conn.execute(
                    "SELECT 1 FROM autonomy_authorization WHERE authorization_id = ?",
                    (grant.authorization_id,),
                ).fetchone()
                if existing is not None:
                    raise AutonomyValidationError(
                        f"authorization {grant.authorization_id!r} already exists; "
                        "revoke it before granting a replacement"
                    )
                self._conn.execute(
                    """
                    INSERT INTO autonomy_authorization
                        (authorization_id, scope_json, scope_fingerprint,
                         granted_by, granted_at, effective_from, expires_at,
                         revoked_at, revocation_reason, reason, recurring,
                         paper_only, live_trading, broker_connected)
                    VALUES (?, ?, ?, ?, ?, ?, ?, NULL, '', ?, ?, ?, ?, ?)
                    """,
                    (
                        grant.authorization_id,
                        _json(grant.scope.to_dict()),
                        grant.scope.digest(),
                        grant.granted_by,
                        _iso(grant.granted_at),
                        _iso(grant.effective_from),
                        _iso(grant.expires_at) if grant.expires_at else None,
                        grant.reason,
                        1 if grant.recurring else 0,
                        1 if grant.paper_only else 0,
                        1 if grant.live_trading else 0,
                        1 if grant.broker_connected else 0,
                    ),
                )
                self._conn.execute(
                    """
                    INSERT INTO autonomy_authorization_events
                        (event_id, occurred_at, authorization_id, operation,
                         actor, reason, scope_json, outcome)
                    VALUES (?, ?, ?, 'grant', ?, ?, ?, 'applied')
                    """,
                    (
                        uuid4().hex,
                        _iso(now),
                        grant.authorization_id,
                        grant.granted_by,
                        grant.reason,
                        _json(grant.scope.to_dict()),
                    ),
                )
                self._conn.commit()
            except (AutonomyValidationError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not grant authorization: {type(exc).__name__}: {exc}"
                ) from exc
        return grant.to_dict()

    def revoke_authorization(
        self,
        authorization_id: str,
        *,
        now: datetime,
        reason: str,
        actor: str,
    ) -> dict[str, Any]:
        if not str(reason or "").strip():
            raise AutonomyValidationError("a revocation needs a reason")
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT * FROM autonomy_authorization WHERE authorization_id = ?",
                    (authorization_id,),
                ).fetchone()
                if row is None:
                    raise AutonomyValidationError(
                        f"unknown authorization {authorization_id!r}"
                    )
                if row["revoked_at"]:
                    raise AutonomyValidationError(
                        f"authorization {authorization_id!r} is already revoked"
                    )
                self._conn.execute(
                    "UPDATE autonomy_authorization SET revoked_at = ?, "
                    "revocation_reason = ? WHERE authorization_id = ?",
                    (_iso(now), str(reason)[:1000], authorization_id),
                )
                self._conn.execute(
                    """
                    INSERT INTO autonomy_authorization_events
                        (event_id, occurred_at, authorization_id, operation,
                         actor, reason, scope_json, outcome)
                    VALUES (?, ?, ?, 'revoke', ?, ?, ?, 'applied')
                    """,
                    (
                        uuid4().hex,
                        _iso(now),
                        authorization_id,
                        str(actor or "system"),
                        str(reason)[:1000],
                        str(row["scope_json"] or "{}"),
                    ),
                )
                self._conn.commit()
            except (AutonomyValidationError, AutonomyStoreError):
                self._conn.rollback()
                raise
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise AutonomyStoreError(
                    f"could not revoke authorization: {type(exc).__name__}: {exc}"
                ) from exc
        stored = self.authorization(authorization_id)
        if stored is None:
            raise AutonomyStoreError("the revoked authorization disappeared")
        return stored.to_dict()

    def authorization(self, authorization_id: str) -> AuthorizationGrant | None:
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT * FROM autonomy_authorization WHERE authorization_id = ?",
                    (authorization_id,),
                ).fetchone()
            except sqlite3.Error:
                return None
        return _grant_from_row(row) if row is not None else None

    def authorizations(self, *, limit: int = 50) -> list[AuthorizationGrant]:
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT * FROM autonomy_authorization "
                    "ORDER BY granted_at DESC LIMIT ?",
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
            except sqlite3.Error:
                return []
        return [_grant_from_row(row) for row in rows]

    def active_authorization(self, now: datetime) -> AuthorizationGrant | None:
        """The most recent grant that is currently in force, if any."""

        moment = _utc(now)
        for grant in self.authorizations(limit=200):
            if grant.revoked:
                continue
            if grant.effective_from > moment:
                continue
            if grant.expires_at is not None and moment >= grant.expires_at:
                continue
            return grant
        return None

    def authorization_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            try:
                rows = self._conn.execute(
                    "SELECT * FROM autonomy_authorization_events "
                    "ORDER BY seq DESC LIMIT ?",
                    (max(1, min(int(limit), 200)),),
                ).fetchall()
            except sqlite3.Error:
                return []
        result: list[dict[str, Any]] = []
        for row in rows:
            body = dict(row)
            body["scope"] = _loads(body.pop("scope_json", "{}"))
            result.append(body)
        return result

    def close(self) -> None:
        with self._lock, contextlib.suppress(sqlite3.Error):
            self._conn.close()


__all__ = ["AutonomyStore"]

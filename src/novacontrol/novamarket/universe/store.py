"""Durable exchange-specific rankings, user selections and universe snapshots.

The store is additive and lives beside the market-data database.  It keeps the
full scoring payload for every run so a ranking can be explained after the
market has moved, and it never deletes a historical ranking because membership
changed later.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

SCHEMA_VERSION = "1"

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS uni_meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS uni_ranking_runs (
        run_id TEXT PRIMARY KEY,
        exchange TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        market_data_at TEXT NOT NULL DEFAULT '',
        methodology_version TEXT NOT NULL,
        payload TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS uni_ranking_runs_exchange
        ON uni_ranking_runs(exchange, generated_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS uni_ranking_entries (
        run_id TEXT NOT NULL,
        exchange TEXT NOT NULL,
        kind TEXT NOT NULL,
        position INTEGER NOT NULL,
        instrument_id TEXT NOT NULL,
        score REAL NOT NULL,
        payload TEXT NOT NULL,
        PRIMARY KEY (run_id, kind, position),
        UNIQUE (run_id, kind, instrument_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS uni_ranking_entries_instrument
        ON uni_ranking_entries(instrument_id, run_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS uni_selections (
        instrument_id TEXT PRIMARY KEY,
        exchange TEXT NOT NULL,
        symbol TEXT NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        added_at TEXT NOT NULL,
        added_by TEXT NOT NULL DEFAULT '',
        payload TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS uni_universe_snapshots (
        snapshot_id TEXT PRIMARY KEY,
        exchange TEXT NOT NULL,
        generated_at TEXT NOT NULL,
        payload TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS uni_universe_snapshots_exchange
        ON uni_universe_snapshots(exchange, generated_at DESC)
    """,
)


class UniverseStore:
    """Thread-safe SQLite repository for the ranked and combined universes."""

    def __init__(self, path: str | Path, *, clock: Any | None = None) -> None:
        self._lock = RLock()
        self._clock = clock or (lambda: datetime.now(UTC))
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        with self.transaction():
            for statement in _SCHEMA:
                self._connection.execute(statement)
            self._connection.execute(
                "INSERT OR IGNORE INTO uni_meta(key, value) VALUES('schema_version', ?)",
                (SCHEMA_VERSION,),
            )

    @classmethod
    def open(cls, path: str | Path, *, clock: Any | None = None) -> UniverseStore:
        return cls(path, clock=clock)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._connection
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    # -- rankings ------------------------------------------------------------
    def save_ranking(self, result: Mapping[str, Any]) -> dict[str, Any]:
        exchange = str(result.get("exchange") or "")
        generated_at = str(result.get("generated_at") or "")
        # A refresh is an append-only run.  Two refreshes inside the same clock
        # tick must not collapse into one row, so the id carries a nonce.
        run_id = f"rank_{exchange}_{generated_at}_{uuid4().hex[:8]}"
        stored = {**dict(result), "run_id": run_id}
        body = json.dumps(stored, sort_keys=True, default=str)
        with self.transaction():
            self._connection.execute(
                "INSERT OR REPLACE INTO uni_ranking_runs("
                "run_id, exchange, generated_at, market_data_at, methodology_version, payload) "
                "VALUES (?,?,?,?,?,?)",
                (
                    run_id,
                    exchange,
                    generated_at,
                    str(result.get("market_data_at") or ""),
                    str((result.get("methodology") or {}).get("version") or ""),
                    body,
                ),
            )
            for kind in ("top", "bottom"):
                for position, entry in enumerate(result.get(kind) or (), start=1):
                    self._connection.execute(
                        "INSERT OR REPLACE INTO uni_ranking_entries("
                        "run_id, exchange, kind, position, instrument_id, score, payload) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (
                            run_id,
                            exchange,
                            kind,
                            position,
                            str(entry.get("instrument_id") or ""),
                            float(entry.get("score") or 0.0),
                            json.dumps(dict(entry), sort_keys=True, default=str),
                        ),
                    )
        return stored

    def latest_ranking(self, exchange: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM uni_ranking_runs WHERE exchange = ? "
                "ORDER BY generated_at DESC, rowid DESC LIMIT 1",
                (exchange,),
            ).fetchone()
        if row is None:
            return None
        return dict(json.loads(row["payload"]))

    def ranking_history(self, exchange: str, *, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT run_id, generated_at, market_data_at, methodology_version "
                "FROM uni_ranking_runs WHERE exchange = ? "
                "ORDER BY generated_at DESC, rowid DESC LIMIT ?",
                (exchange, max(1, min(int(limit), 200))),
            ).fetchall()
        return [dict(row) for row in rows]

    def membership(self, instrument_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT DISTINCT run_id, exchange, kind, position FROM uni_ranking_entries "
                "WHERE instrument_id = ? ORDER BY run_id DESC",
                (instrument_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    # -- selections ----------------------------------------------------------
    def selections(self, exchange: str = "") -> list[dict[str, Any]]:
        query = "SELECT payload FROM uni_selections"
        params: tuple[Any, ...] = ()
        if exchange:
            query += " WHERE exchange = ?"
            params = (exchange,)
        query += " ORDER BY added_at ASC"
        with self._lock:
            rows = self._connection.execute(query, params).fetchall()
        return [dict(json.loads(row["payload"])) for row in rows]

    def selection(self, instrument_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM uni_selections WHERE instrument_id = ?",
                (instrument_id,),
            ).fetchone()
        return dict(json.loads(row["payload"])) if row else None

    def add_selection(self, selection: Mapping[str, Any]) -> dict[str, Any]:
        body = dict(selection)
        with self.transaction():
            self._connection.execute(
                "INSERT OR REPLACE INTO uni_selections("
                "instrument_id, exchange, symbol, name, added_at, added_by, payload) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    str(body.get("instrument_id") or ""),
                    str(body.get("exchange") or ""),
                    str(body.get("symbol") or ""),
                    str(body.get("name") or ""),
                    str(body.get("added_at") or self._clock().isoformat()),
                    str(body.get("added_by") or ""),
                    json.dumps(body, sort_keys=True, default=str),
                ),
            )
        return body

    def remove_selection(self, instrument_id: str) -> bool:
        with self.transaction():
            cursor = self._connection.execute(
                "DELETE FROM uni_selections WHERE instrument_id = ?", (instrument_id,)
            )
        return cursor.rowcount > 0

    # -- combined universe ---------------------------------------------------
    def save_universe(self, snapshot: Mapping[str, Any]) -> dict[str, Any]:
        body = dict(snapshot)
        base = str(body.get("snapshot_id") or "")
        snapshot_id = f"{base}_{uuid4().hex[:8]}"
        body["snapshot_id"] = snapshot_id
        with self.transaction():
            self._connection.execute(
                "INSERT OR REPLACE INTO uni_universe_snapshots("
                "snapshot_id, exchange, generated_at, payload) VALUES (?,?,?,?)",
                (
                    snapshot_id,
                    str(body.get("exchange") or ""),
                    str(body.get("generated_at") or ""),
                    json.dumps(body, sort_keys=True, default=str),
                ),
            )
        return body

    def latest_universe(self, exchange: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM uni_universe_snapshots WHERE exchange = ? "
                "ORDER BY generated_at DESC, rowid DESC LIMIT 1",
                (exchange,),
            ).fetchone()
        return dict(json.loads(row["payload"])) if row else None

    def universe_history(self, exchange: str, *, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT snapshot_id, generated_at, payload FROM uni_universe_snapshots "
                "WHERE exchange = ? ORDER BY generated_at DESC, rowid DESC LIMIT ?",
                (exchange, max(1, min(int(limit), 200))),
            ).fetchall()
        return [
            {
                "snapshot_id": row["snapshot_id"],
                "generated_at": row["generated_at"],
                "members": len((json.loads(row["payload"]) or {}).get("members") or []),
            }
            for row in rows
        ]

"""Reversible canonical-wallet account migration.

The ledger is already correct, but it is split across operator, portfolio,
acceptance and clearing wallets.  Moving every balance into one stored wallet is
not safe in this build: ``PortfolioEngine`` reads ``portfolios.wallet_id`` as the
book's cash, so several portfolios pointed at one pooled wallet would each value
the same cash.  This migration therefore canonicalises the *account structure*
without moving ledger money:

* the operator wallet becomes the canonical cash account;
* portfolio and operator wallets are linked to it as canonical sub-ledgers;
* acceptance and clearing wallets are linked as quarantined sub-ledgers;
* the issuance wallet is linked as the system contra-account;
* a ``wallet_canonical_account`` view reports the projection by role.

Existing wallets, balances, portfolio wallet ids and every ledger entry are
left untouched.  The change is reversible by restoring the pre-migration SQLite
backup that ``apply`` writes first.  The migration refuses to open any database
under the project's live ``data/`` directory.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from novacontrol.novamarket.wallet.store import WALLET_SCHEMA_VERSION

ROOT = Path(__file__).resolve().parents[4]
LIVE_DATA_DIR = ROOT / "data"

CANONICAL_LINKS_TABLE = "wallet_canonical_links"
CANONICAL_VIEW = "wallet_canonical_account"
SIDECAR_SUFFIX = ".canonical-migration.json"

CANONICAL_META_KEYS = (
    "canonical_wallet_id",
    "canonical_migration_id",
    "canonical_migration_policy",
    "canonical_migration_applied_at",
)


class CanonicalMigrationError(RuntimeError):
    """A migration precondition or verification failed; nothing is claimed."""


@dataclass(frozen=True, slots=True)
class CanonicalMigrationPolicy:
    """Which cohorts belong to the canonical cash account."""

    name: str
    canonical_owners: tuple[str, ...]
    description: str


POLICIES: dict[str, CanonicalMigrationPolicy] = {
    "portfolio_books": CanonicalMigrationPolicy(
        name="portfolio_books",
        canonical_owners=("operator", "novamarket:portfolio"),
        description=(
            "Operator cash plus active paper portfolio books are canonical; "
            "acceptance and clearing balances remain quarantined."
        ),
    ),
    "operator_only": CanonicalMigrationPolicy(
        name="operator_only",
        canonical_owners=("operator",),
        description=(
            "Only the operator wallet is canonical; every portfolio, acceptance "
            "and clearing balance remains quarantined pending classification."
        ),
    ),
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS wallet_canonical_links (
    wallet_id TEXT PRIMARY KEY REFERENCES wallets(wallet_id),
    canonical_wallet_id TEXT NOT NULL REFERENCES wallets(wallet_id),
    role TEXT NOT NULL,
    linked_at TEXT NOT NULL,
    migration_id TEXT NOT NULL,
    CHECK (role IN ('canonical', 'quarantine', 'system'))
);

CREATE VIEW IF NOT EXISTS wallet_canonical_account AS
SELECT
    l.canonical_wallet_id AS canonical_wallet_id,
    SUM(CASE WHEN l.role = 'canonical' THEN w.balance_paise ELSE 0 END)
        AS canonical_paise,
    SUM(CASE WHEN l.role = 'quarantine' THEN w.balance_paise ELSE 0 END)
        AS quarantine_paise,
    SUM(CASE WHEN l.role = 'system' THEN w.balance_paise ELSE 0 END)
        AS system_paise,
    SUM(w.balance_paise) AS total_paise
FROM wallet_canonical_links AS l
JOIN wallets AS w ON w.wallet_id = l.wallet_id
GROUP BY l.canonical_wallet_id;
"""


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


def _connect(path: Path, *, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        connection = sqlite3.connect(
            f"file:{path.as_posix()}?mode=ro", uri=True, timeout=10
        )
        connection.execute("PRAGMA query_only = ON")
    else:
        connection = sqlite3.connect(str(path), isolation_level=None, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
    connection.row_factory = sqlite3.Row
    return connection


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }


def _wallet_rows(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in connection.execute(
            "SELECT wallet_id, owner, label, currency, status, system, "
            "balance, balance_paise, created_at, updated_at "
            "FROM wallets ORDER BY wallet_id"
        )
    ]


def _meta(connection: sqlite3.Connection) -> dict[str, str]:
    if "wallet_meta" not in _tables(connection):
        return {}
    return {
        str(row["key"]): str(row["value"])
        for row in connection.execute("SELECT key, value FROM wallet_meta")
    }


def _schema_version(connection: sqlite3.Connection) -> int:
    meta = _meta(connection)
    try:
        return int(meta.get("schema_version", "0"))
    except ValueError:
        return 0


def _ledger_state(connection: sqlite3.Connection) -> dict[str, Any]:
    entries = int(
        connection.execute("SELECT COUNT(*) FROM ledger_entries").fetchone()[0]
    )
    ledger_paise = int(
        connection.execute(
            "SELECT COALESCE(SUM(signed_amount_paise), 0) FROM ledger_entries"
        ).fetchone()[0]
    )
    unbalanced = [
        dict(row)
        for row in connection.execute(
            "SELECT transaction_id, SUM(signed_amount_paise) AS total "
            "FROM ledger_entries GROUP BY transaction_id HAVING total <> 0 "
            "ORDER BY transaction_id"
        )
    ]
    mismatches = [
        dict(row)
        for row in connection.execute(
            "SELECT w.wallet_id, w.balance_paise, "
            "COALESCE(SUM(e.signed_amount_paise), 0) AS ledger_paise "
            "FROM wallets AS w "
            "LEFT JOIN ledger_entries AS e ON e.wallet_id = w.wallet_id "
            "GROUP BY w.wallet_id "
            "HAVING w.balance_paise <> ledger_paise "
            "ORDER BY w.wallet_id"
        )
    ]
    transactions = int(
        connection.execute("SELECT COUNT(*) FROM wallet_transactions").fetchone()[0]
    )
    return {
        "transactions": transactions,
        "entries": entries,
        "ledger_paise": ledger_paise,
        "unbalanced_transactions": unbalanced,
        "balance_mismatches": mismatches,
    }


def _role_for(owner: str, system: bool, policy: CanonicalMigrationPolicy) -> str:
    if system:
        return "system"
    if owner in policy.canonical_owners:
        return "canonical"
    return "quarantine"


def _canonical_candidate(
    wallets: list[dict[str, Any]], meta: dict[str, str]
) -> str:
    existing = str(meta.get("canonical_wallet_id", "")).strip()
    known = {str(wallet["wallet_id"]) for wallet in wallets}
    if existing and existing in known:
        return existing
    operators = [
        wallet
        for wallet in wallets
        if int(wallet["system"]) == 0 and str(wallet["owner"]) == "operator"
    ]
    if operators:
        return str(operators[0]["wallet_id"])
    return ""


def _snapshot(
    connection: sqlite3.Connection,
    policy: CanonicalMigrationPolicy,
    path: Path,
) -> dict[str, Any]:
    if "wallets" not in _tables(connection):
        raise CanonicalMigrationError("the database has no wallets table")
    version = _schema_version(connection)
    if version != WALLET_SCHEMA_VERSION:
        raise CanonicalMigrationError(
            f"wallet schema is {version}, expected {WALLET_SCHEMA_VERSION}"
        )
    wallets = _wallet_rows(connection)
    meta = _meta(connection)
    canonical_id = _canonical_candidate(wallets, meta)
    links: dict[str, str] = {}
    if CANONICAL_LINKS_TABLE in _tables(connection):
        links = {
            str(row["wallet_id"]): str(row["role"])
            for row in connection.execute(
                f"SELECT wallet_id, role FROM {CANONICAL_LINKS_TABLE}"
            )
        }
    roles: dict[str, str] = {}
    for wallet in wallets:
        wallet_id = str(wallet["wallet_id"])
        roles[wallet_id] = links.get(
            wallet_id,
            _role_for(
                str(wallet["owner"]), bool(int(wallet["system"])), policy
            ),
        )
        if wallet_id == canonical_id:
            roles[wallet_id] = "canonical"
    portfolio_count = 0
    portfolios_on_canonical = 0
    if "portfolios" in _tables(connection):
        portfolio_count = int(
            connection.execute("SELECT COUNT(*) FROM portfolios").fetchone()[0]
        )
        if canonical_id:
            portfolios_on_canonical = int(
                connection.execute(
                    "SELECT COUNT(*) FROM portfolios WHERE wallet_id = ?",
                    (canonical_id,),
                ).fetchone()[0]
            )
    role_totals = {"canonical": 0, "quarantine": 0, "system": 0}
    for wallet in wallets:
        role = roles[str(wallet["wallet_id"])]
        role_totals[role] += int(wallet["balance_paise"])
    ledger = _ledger_state(connection)
    return {
        "database": str(path),
        "generated_at": _iso(datetime.now(UTC)),
        "policy": policy.name,
        "policy_description": policy.description,
        "schema_version": version,
        "wallet_count": len(wallets),
        "transaction_count": ledger["transactions"],
        "entry_count": ledger["entries"],
        "ledger_paise": ledger["ledger_paise"],
        "unbalanced_transactions": ledger["unbalanced_transactions"],
        "balance_mismatches": ledger["balance_mismatches"],
        "canonical_wallet_id": canonical_id,
        "canonical_stored_paise": next(
            (
                int(wallet["balance_paise"])
                for wallet in wallets
                if str(wallet["wallet_id"]) == canonical_id
            ),
            0,
        ),
        "canonical_projected_paise": role_totals["canonical"],
        "quarantine_paise": role_totals["quarantine"],
        "system_paise": role_totals["system"],
        "total_paise": sum(int(wallet["balance_paise"]) for wallet in wallets),
        "canonical_wallet_count": sum(
            1 for role in roles.values() if role == "canonical"
        ),
        "quarantine_wallet_count": sum(
            1 for role in roles.values() if role == "quarantine"
        ),
        "system_wallet_count": sum(
            1 for role in roles.values() if role == "system"
        ),
        "portfolio_count": portfolio_count,
        "portfolios_on_canonical": portfolios_on_canonical,
        "wallets": [
            {
                "wallet_id": str(wallet["wallet_id"]),
                "owner": str(wallet["owner"]),
                "status": str(wallet["status"]),
                "system": bool(int(wallet["system"])),
                "balance_paise": int(wallet["balance_paise"]),
                "role": roles[str(wallet["wallet_id"])],
            }
            for wallet in wallets
        ],
    }


def _table_digest(connection: sqlite3.Connection) -> str:
    payload: dict[str, Any] = {}
    for table in (
        "wallets",
        "wallet_transactions",
        "ledger_entries",
        "wallet_idempotency",
        "wallet_meta",
        "portfolios",
    ):
        if table not in _tables(connection):
            continue
        rows = [dict(row) for row in connection.execute(f"SELECT * FROM {table}")]
        rows.sort(
            key=lambda row: json.dumps(row, sort_keys=True, default=str)
        )
        payload[table] = rows
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _backup_database(source: Path, destination: Path) -> None:
    source_connection = _connect(source, readonly=True)
    try:
        destination_connection = sqlite3.connect(str(destination))
        try:
            source_connection.backup(destination_connection)
            destination_connection.execute("PRAGMA journal_mode = DELETE")
        finally:
            destination_connection.close()
    finally:
        source_connection.close()
    _verify_database(destination)


def _verify_database(path: Path) -> None:
    connection = _connect(path, readonly=True)
    try:
        result = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
    finally:
        connection.close()
    if result != "ok":
        raise CanonicalMigrationError(
            f"SQLite integrity check failed for {path}: {result}"
        )


def _restore_database(backup: Path, destination: Path) -> None:
    _verify_database(backup)
    source = _connect(backup, readonly=True)
    try:
        target = sqlite3.connect(str(destination), isolation_level=None)
        try:
            target.execute("PRAGMA foreign_keys = OFF")
            source.backup(target)
            target.execute("PRAGMA journal_mode = DELETE")
        finally:
            target.close()
    finally:
        source.close()
    _verify_database(destination)


class CanonicalWalletMigration:
    """Apply, verify or roll back the canonical-account mapping on one copy."""

    def __init__(
        self,
        database: str | Path,
        *,
        work_dir: str | Path | None = None,
        clock: Any | None = None,
    ) -> None:
        path = Path(database).expanduser().resolve()
        if not path.exists():
            raise CanonicalMigrationError(f"database does not exist: {path}")
        if path.is_relative_to(LIVE_DATA_DIR.resolve()):
            raise CanonicalMigrationError(
                "refusing to migrate the live data directory; pass a copied "
                "SQLite file outside data/"
            )
        self.path = path
        self.work_dir = (
            Path(work_dir).expanduser().resolve()
            if work_dir is not None
            else path.parent
        )
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self._clock = clock or (lambda: datetime.now(UTC))
        self.sidecar_path = path.with_name(path.name + SIDECAR_SUFFIX)

    @property
    def backup_path(self) -> Path:
        return self.work_dir / (self.path.stem + ".pre-canonical.sqlite3")

    def inspect(self, policy: str = "portfolio_books") -> dict[str, Any]:
        selected = self._policy(policy)
        connection = _connect(self.path, readonly=True)
        try:
            return _snapshot(connection, selected, self.path)
        finally:
            connection.close()

    def apply(self, policy: str = "portfolio_books") -> dict[str, Any]:
        selected = self._policy(policy)
        connection = _connect(self.path, readonly=True)
        try:
            before = _snapshot(connection, selected, self.path)
            before_digest = _table_digest(connection)
        finally:
            connection.close()
        if before["unbalanced_transactions"] or before["balance_mismatches"]:
            raise CanonicalMigrationError(
                "refusing to migrate an unreconciled ledger: "
                f"{len(before['unbalanced_transactions'])} unbalanced "
                f"transaction(s), {len(before['balance_mismatches'])} "
                "balance mismatch(es)"
            )
        meta_connection = _connect(self.path, readonly=True)
        try:
            meta = _meta(meta_connection)
        finally:
            meta_connection.close()
        if meta.get("canonical_migration_id"):
            raise CanonicalMigrationError(
                "the canonical-account migration is already applied: "
                + meta["canonical_migration_id"]
            )

        if self.sidecar_path.exists():
            existing = self._read_sidecar()
            if existing.get("status") in {"applied", "rolled_back"}:
                raise CanonicalMigrationError(
                    "a canonical migration manifest already exists at "
                    f"{self.sidecar_path}; use verify or rollback"
                )

        migration_id = "cwm_" + uuid4().hex
        backup = self.backup_path
        if backup.exists():
            raise CanonicalMigrationError(
                f"pre-migration backup already exists: {backup}"
            )
        _backup_database(self.path, backup)
        sidecar = {
            "status": "backup_created",
            "migration_id": migration_id,
            "policy": selected.name,
            "database": str(self.path),
            "backup": str(backup),
            "before": before,
            "before_digest": before_digest,
            "created_at": _iso(self._clock()),
        }
        self._write_sidecar(sidecar)

        try:
            connection = _connect(self.path)
            try:
                connection.execute("BEGIN IMMEDIATE")
                canonical_id = self._ensure_canonical(connection, before)
                self._install_mapping(
                    connection, canonical_id, selected, migration_id
                )
                after = _snapshot(connection, selected, self.path)
                self._verify_snapshot(after, canonical_id)
                connection.execute("COMMIT")
            except BaseException:
                with suppress(sqlite3.Error):
                    connection.execute("ROLLBACK")
                raise
            finally:
                connection.close()
        except BaseException as exc:
            sidecar["status"] = "failed"
            sidecar["failed_at"] = _iso(self._clock())
            sidecar["error"] = f"{type(exc).__name__}: {exc}"
            self._write_sidecar(sidecar)
            raise

        connection = _connect(self.path, readonly=True)
        try:
            after = _snapshot(connection, selected, self.path)
            after_digest = _table_digest(connection)
        finally:
            connection.close()
        sidecar.update(
            {
                "status": "applied",
                "after": after,
                "after_digest": after_digest,
                "applied_at": _iso(self._clock()),
            }
        )
        self._write_sidecar(sidecar)
        return self._result(sidecar)

    def verify(self, policy: str | None = None) -> dict[str, Any]:
        sidecar: dict[str, Any] = {}
        if self.sidecar_path.exists():
            sidecar = self._read_sidecar()
        selected = self._policy(
            policy or str(sidecar.get("policy") or "portfolio_books")
        )
        connection = _connect(self.path, readonly=True)
        try:
            snapshot = _snapshot(connection, selected, self.path)
            digest = _table_digest(connection)
        finally:
            connection.close()
        issues: list[str] = []
        if snapshot["unbalanced_transactions"]:
            issues.append("ledger has unbalanced transactions")
        if snapshot["balance_mismatches"]:
            issues.append("wallet balances do not match their ledger entries")
        if snapshot["ledger_paise"] != 0:
            issues.append(
                f"ledger sum is {snapshot['ledger_paise']} paise, not zero"
            )
        if snapshot["canonical_wallet_id"] and (
            snapshot["canonical_wallet_count"] == 0
        ):
            issues.append("canonical account has no linked wallets")
        if snapshot["wallet_count"] != (
            snapshot["canonical_wallet_count"]
            + snapshot["quarantine_wallet_count"]
            + snapshot["system_wallet_count"]
        ):
            issues.append("not every wallet is linked to the canonical account")
        status = str(sidecar.get("status", "not_applied"))
        if status == "applied":
            if sidecar.get("after_digest") != digest:
                issues.append("current database digest does not match the applied manifest")
            meta_connection = _connect(self.path, readonly=True)
            try:
                meta = _meta(meta_connection)
            finally:
                meta_connection.close()
            if sidecar.get("migration_id") != meta.get("canonical_migration_id"):
                issues.append("manifest migration id does not match wallet_meta")
        return {
            "ok": not issues,
            "status": status,
            "sidecar": str(self.sidecar_path) if sidecar else "",
            "issues": issues,
            "digest": digest,
            "snapshot": snapshot,
        }

    def rollback(self) -> dict[str, Any]:
        if not self.sidecar_path.exists():
            raise CanonicalMigrationError(
                f"no canonical migration manifest at {self.sidecar_path}"
            )
        sidecar = self._read_sidecar()
        if sidecar.get("status") == "rolled_back":
            return self._result(sidecar)
        backup = Path(str(sidecar.get("backup", ""))).expanduser().resolve()
        if not backup.exists():
            raise CanonicalMigrationError(
                f"pre-migration backup is missing: {backup}"
            )
        safety = self.work_dir / (self.path.stem + ".pre-rollback.sqlite3")
        _backup_database(self.path, safety)
        _restore_database(backup, self.path)
        connection = _connect(self.path, readonly=True)
        try:
            digest = _table_digest(connection)
        finally:
            connection.close()
        if digest != sidecar.get("before_digest"):
            _restore_database(safety, self.path)
            raise CanonicalMigrationError(
                "restored database does not match the pre-migration digest; "
                "the pre-rollback safety copy was restored instead"
            )
        sidecar.update(
            {
                "status": "rolled_back",
                "rollback_at": _iso(self._clock()),
                "rollback_digest": digest,
                "rollback_safety_backup": str(safety),
            }
        )
        self._write_sidecar(sidecar)
        return self._result(sidecar)

    # -- internals ---------------------------------------------------------

    @staticmethod
    def _policy(name: str) -> CanonicalMigrationPolicy:
        policy = POLICIES.get(str(name))
        if policy is None:
            raise CanonicalMigrationError(
                f"unknown policy {name!r}; choose {', '.join(sorted(POLICIES))}"
            )
        return policy

    def _ensure_canonical(
        self, connection: sqlite3.Connection, before: dict[str, Any]
    ) -> str:
        canonical = str(before["canonical_wallet_id"] or "").strip()
        if canonical:
            row = connection.execute(
                "SELECT wallet_id FROM wallets WHERE wallet_id = ?", (canonical,)
            ).fetchone()
            if row is None:
                raise CanonicalMigrationError(
                    f"canonical wallet {canonical} no longer exists"
                )
            connection.execute(
                "UPDATE wallets SET label = ?, updated_at = ? WHERE wallet_id = ?",
                ("Canonical cash account", _iso(self._clock()), canonical),
            )
            return canonical
        canonical = "wal_canonical_inr"
        row = connection.execute(
            "SELECT wallet_id FROM wallets WHERE wallet_id = ?", (canonical,)
        ).fetchone()
        if row is None:
            now = _iso(self._clock())
            connection.execute(
                "INSERT INTO wallets (wallet_id, owner, label, currency, status, "
                "system, balance, balance_paise, created_at, updated_at) "
                "VALUES (?, ?, ?, 'INR', 'active', 0, '0.00', 0, ?, ?)",
                (canonical, "operator", "Canonical cash account", now, now),
            )
        return canonical

    def _install_mapping(
        self,
        connection: sqlite3.Connection,
        canonical_id: str,
        policy: CanonicalMigrationPolicy,
        migration_id: str,
    ) -> None:
        for statement in _SCHEMA.split(";"):
            if statement.strip():
                connection.execute(statement)
        wallets = _wallet_rows(connection)
        now = _iso(self._clock())
        for wallet in wallets:
            wallet_id = str(wallet["wallet_id"])
            role = (
                "canonical"
                if wallet_id == canonical_id
                else _role_for(
                    str(wallet["owner"]), bool(int(wallet["system"])), policy
                )
            )
            connection.execute(
                f"INSERT INTO {CANONICAL_LINKS_TABLE} "
                "(wallet_id, canonical_wallet_id, role, linked_at, migration_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (wallet_id, canonical_id, role, now, migration_id),
            )
        for key, value in (
            ("canonical_wallet_id", canonical_id),
            ("canonical_migration_id", migration_id),
            ("canonical_migration_policy", policy.name),
            ("canonical_migration_applied_at", now),
        ):
            connection.execute(
                "INSERT OR REPLACE INTO wallet_meta (key, value) VALUES (?, ?)",
                (key, value),
            )
        connection.execute(
            "UPDATE wallets SET label = ?, updated_at = ? WHERE wallet_id = ?",
            ("Canonical cash account", now, canonical_id),
        )

    @staticmethod
    def _verify_snapshot(snapshot: dict[str, Any], canonical_id: str) -> None:
        if snapshot["unbalanced_transactions"]:
            raise CanonicalMigrationError("ledger has unbalanced transactions")
        if snapshot["balance_mismatches"]:
            raise CanonicalMigrationError(
                "wallet balances do not match their ledger entries"
            )
        if snapshot["ledger_paise"] != 0:
            raise CanonicalMigrationError(
                f"ledger sum is {snapshot['ledger_paise']} paise, not zero"
            )
        if snapshot["canonical_wallet_id"] != canonical_id:
            raise CanonicalMigrationError("canonical wallet id was not persisted")
        if snapshot["wallet_count"] != (
            snapshot["canonical_wallet_count"]
            + snapshot["quarantine_wallet_count"]
            + snapshot["system_wallet_count"]
        ):
            raise CanonicalMigrationError("not every wallet received a role link")
        if snapshot["canonical_wallet_count"] < 1:
            raise CanonicalMigrationError("canonical account has no linked wallets")

    def _read_sidecar(self) -> dict[str, Any]:
        try:
            payload = json.loads(self.sidecar_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CanonicalMigrationError(
                f"could not read migration manifest {self.sidecar_path}: {exc}"
            ) from exc
        if not isinstance(payload, dict):
            raise CanonicalMigrationError("migration manifest is not an object")
        return payload

    def _write_sidecar(self, payload: dict[str, Any]) -> None:
        temporary = self.sidecar_path.with_name(
            self.sidecar_path.name + ".tmp"
        )
        temporary.write_text(
            json.dumps(payload, indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
        temporary.replace(self.sidecar_path)

    @staticmethod
    def _result(sidecar: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": sidecar.get("status"),
            "migration_id": sidecar.get("migration_id"),
            "policy": sidecar.get("policy"),
            "database": sidecar.get("database"),
            "backup": sidecar.get("backup"),
            "before": sidecar.get("before"),
            "after": sidecar.get("after"),
            "before_digest": sidecar.get("before_digest"),
            "after_digest": sidecar.get("after_digest"),
            "rollback_digest": sidecar.get("rollback_digest"),
        }

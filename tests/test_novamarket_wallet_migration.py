"""Canonical-wallet migration verification against disposable SQLite copies."""

from __future__ import annotations

import sqlite3
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from novacontrol.novamarket.portfolio.models import (
    PortfolioHorizon,
    PortfolioRecord,
    PortfolioStatus,
)
from novacontrol.novamarket.portfolio.store import PortfolioStore
from novacontrol.novamarket.wallet import (
    EntryDirection,
    EntryType,
    LedgerLeg,
    PostingRequest,
    TransactionType,
    WalletStore,
)
from novacontrol.novamarket.wallet.migration import (
    CANONICAL_LINKS_TABLE,
    CANONICAL_VIEW,
    LIVE_DATA_DIR,
    CanonicalMigrationError,
    CanonicalWalletMigration,
)


def _deposit(store: WalletStore, wallet_id: str, amount: str) -> None:
    value = Decimal(amount)
    store.post(
        PostingRequest(
            transaction_type=TransactionType.DEPOSIT,
            wallet_id=wallet_id,
            amount=value,
            legs=(
                LedgerLeg(
                    store.system_wallet_id,
                    EntryDirection.DEBIT,
                    value,
                    EntryType.DEPOSIT,
                ),
                LedgerLeg(wallet_id, EntryDirection.CREDIT, value, EntryType.DEPOSIT),
            ),
        )
    )


def _fixture(path: Path, *, operator: bool = True) -> dict[str, str]:
    store = WalletStore(path)
    ids: dict[str, str] = {}
    try:
        if operator:
            ids["operator"] = store.create_wallet(
                "operator", wallet_id="wal_operator"
            ).wallet_id
            _deposit(store, ids["operator"], "5000.00")
        ids["portfolio"] = store.create_wallet(
            "novamarket:portfolio", wallet_id="pfw_book"
        ).wallet_id
        _deposit(store, ids["portfolio"], "2000.00")
        ids["acceptance"] = store.create_wallet(
            "acceptance", wallet_id="wal_acceptance"
        ).wallet_id
        _deposit(store, ids["acceptance"], "1000.00")
        ids["clearing"] = store.create_wallet(
            "novamarket", wallet_id="pfw_market_clearing"
        ).wallet_id
        _deposit(store, ids["clearing"], "3000.00")
    finally:
        store.close()

    moment = datetime(2026, 1, 2, tzinfo=UTC)
    portfolio_store = PortfolioStore(path)
    try:
        portfolio_store.create_portfolio(
            PortfolioRecord(
                portfolio_id="pf_book",
                name="Book",
                horizon=PortfolioHorizon.SHORT,
                funding_wallet_id=ids.get("operator", ""),
                wallet_id=ids["portfolio"],
                initial_capital=Decimal("2000.00"),
                status=PortfolioStatus.ACTIVE,
                created_at=moment,
                updated_at=moment,
            )
        )
    finally:
        portfolio_store.close()
    return ids


def _query(path: Path, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        return list(connection.execute(sql, params))
    finally:
        connection.close()


def _digest(path: Path) -> str:
    from novacontrol.novamarket.wallet.migration import _table_digest

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        return _table_digest(connection)
    finally:
        connection.close()


class CanonicalMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "copy.sqlite3"
        self.ids = _fixture(self.path)
        self.migration = CanonicalWalletMigration(
            self.path, work_dir=Path(self.tmp.name)
        )

    def test_apply_links_canonical_and_quarantined_cohorts_without_moving_money(
        self,
    ) -> None:
        before = self.migration.inspect()
        self.assertEqual(before["wallet_count"], 5)
        self.assertEqual(before["canonical_projected_paise"], 700_000)
        self.assertEqual(before["quarantine_paise"], 400_000)
        self.assertEqual(before["ledger_paise"], 0)

        result = self.migration.apply()
        self.assertEqual(result["status"], "applied")
        after = result["after"]
        self.assertIsNotNone(after)
        assert after is not None
        self.assertEqual(after["wallet_count"], before["wallet_count"])
        self.assertEqual(after["transaction_count"], before["transaction_count"])
        self.assertEqual(after["entry_count"], before["entry_count"])
        self.assertEqual(after["ledger_paise"], 0)
        self.assertEqual(after["canonical_wallet_count"], 2)
        self.assertEqual(after["quarantine_wallet_count"], 2)
        self.assertEqual(after["system_wallet_count"], 1)
        self.assertEqual(after["canonical_projected_paise"], 700_000)
        self.assertEqual(after["quarantine_paise"], 400_000)
        self.assertEqual(after["system_paise"], -1_100_000)
        self.assertEqual(after["total_paise"], 0)
        self.assertEqual(after["canonical_wallet_id"], self.ids["operator"])
        before_balances = {
            wallet["wallet_id"]: wallet["balance_paise"]
            for wallet in before["wallets"]
        }
        after_balances = {
            wallet["wallet_id"]: wallet["balance_paise"]
            for wallet in after["wallets"]
        }
        self.assertEqual(after_balances, before_balances)
        portfolio_rows = _query(
            self.path, "SELECT portfolio_id, wallet_id FROM portfolios"
        )
        self.assertEqual(
            [(str(row["portfolio_id"]), str(row["wallet_id"])) for row in portfolio_rows],
            [("pf_book", self.ids["portfolio"])],
        )
        self.assertEqual(after["portfolios_on_canonical"], 0)

        roles = {
            str(row["wallet_id"]): str(row["role"])
            for row in _query(
                self.path, f"SELECT wallet_id, role FROM {CANONICAL_LINKS_TABLE}"
            )
        }
        self.assertEqual(roles[self.ids["operator"]], "canonical")
        self.assertEqual(roles[self.ids["portfolio"]], "canonical")
        self.assertEqual(roles[self.ids["acceptance"]], "quarantine")
        self.assertEqual(roles[self.ids["clearing"]], "quarantine")
        self.assertEqual(roles["wal_issuance_inr"], "system")

        view = _query(
            self.path,
            f"SELECT canonical_paise, quarantine_paise, system_paise, total_paise "
            f"FROM {CANONICAL_VIEW}",
        )[0]
        self.assertEqual(int(view["canonical_paise"]), 700_000)
        self.assertEqual(int(view["quarantine_paise"]), 400_000)
        self.assertEqual(int(view["system_paise"]), -1_100_000)
        self.assertEqual(int(view["total_paise"]), 0)
        self.assertEqual(self.migration.verify()["ok"], True)

    def test_apply_is_refused_twice(self) -> None:
        self.migration.apply()
        with self.assertRaises(CanonicalMigrationError):
            self.migration.apply()

    def test_rollback_restores_the_exact_pre_migration_database(self) -> None:
        before_digest = _digest(self.path)
        self.migration.apply()
        self.assertNotEqual(_digest(self.path), before_digest)
        result = self.migration.rollback()
        self.assertEqual(result["status"], "rolled_back")
        self.assertEqual(_digest(self.path), before_digest)
        self.assertFalse(
            any(
                str(row[0]) == CANONICAL_LINKS_TABLE
                for row in _query(
                    self.path,
                    "SELECT name FROM sqlite_master WHERE type = 'table'",
                )
            )
        )
        self.assertFalse(
            any(
                str(row[0]) == CANONICAL_VIEW
                for row in _query(
                    self.path,
                    "SELECT name FROM sqlite_master WHERE type = 'view'",
                )
            )
        )
        self.assertEqual(self.migration.verify()["status"], "rolled_back")
        self.assertEqual(self.migration.inspect()["canonical_projected_paise"], 700_000)

    def test_operator_only_policy_quarantines_portfolio_books(self) -> None:
        result = self.migration.apply("operator_only")
        after = result["after"]
        assert after is not None
        self.assertEqual(after["canonical_projected_paise"], 500_000)
        self.assertEqual(after["quarantine_paise"], 600_000)
        roles = {
            str(row["wallet_id"]): str(row["role"])
            for row in _query(
                self.path, f"SELECT wallet_id, role FROM {CANONICAL_LINKS_TABLE}"
            )
        }
        self.assertEqual(roles[self.ids["portfolio"]], "quarantine")
        self.assertEqual(roles[self.ids["operator"]], "canonical")
        verified = self.migration.verify()
        self.assertTrue(verified["ok"])
        self.assertEqual(verified["snapshot"]["policy"], "operator_only")
        self.assertEqual(
            verified["snapshot"]["canonical_projected_paise"], 500_000
        )

    def test_a_created_canonical_wallet_is_used_when_no_operator_wallet_exists(
        self,
    ) -> None:
        other = Path(self.tmp.name) / "no-operator.sqlite3"
        ids = _fixture(other, operator=False)
        migration = CanonicalWalletMigration(other, work_dir=Path(self.tmp.name))
        result = migration.apply()
        after = result["after"]
        assert after is not None
        self.assertEqual(after["canonical_wallet_id"], "wal_canonical_inr")
        self.assertEqual(after["canonical_projected_paise"], 200_000)
        self.assertEqual(after["wallet_count"], 5)
        self.assertEqual(
            _query(
                other,
                "SELECT owner FROM wallets WHERE wallet_id = 'wal_canonical_inr'",
            )[0]["owner"],
            "operator",
        )
        self.assertEqual(ids["portfolio"], "pfw_book")

    def test_an_unreconciled_ledger_is_refused_before_a_backup_is_written(
        self,
    ) -> None:
        connection = sqlite3.connect(self.path)
        try:
            connection.execute(
                "UPDATE wallets SET balance_paise = balance_paise + 1 "
                "WHERE wallet_id = ?",
                (self.ids["operator"],),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(CanonicalMigrationError):
            self.migration.apply()
        self.assertFalse(self.migration.backup_path.exists())
        self.assertFalse(self.migration.sidecar_path.exists())

    def test_the_live_data_directory_is_always_refused(self) -> None:
        live = LIVE_DATA_DIR / "novamarket.sqlite3"
        with self.assertRaises(CanonicalMigrationError):
            CanonicalWalletMigration(live)
        self.assertTrue(live.exists())


if __name__ == "__main__":
    unittest.main()

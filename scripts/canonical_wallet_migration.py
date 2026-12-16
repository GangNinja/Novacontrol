"""Apply, verify or roll back the canonical-wallet account migration on a copy.

This command refuses every database under the project's live ``data/`` tree.
Use the SQLite backup API to make a copy first, then point ``--database`` at the
copy.  ``--apply`` writes a verified pre-migration backup and a JSON manifest,
``--verify`` checks the current copy against that manifest, and ``--rollback``
restores the backup and checks its logical digest.

Usage::

    PYTHONPATH=src python scripts/canonical_wallet_migration.py \
        --database .runtime/wallet-migration-verify/live-snapshot.sqlite3 \
        --apply --policy portfolio_books

    PYTHONPATH=src python scripts/canonical_wallet_migration.py \
        --database .runtime/wallet-migration-verify/live-snapshot.sqlite3 \
        --verify

    PYTHONPATH=src python scripts/canonical_wallet_migration.py \
        --database .runtime/wallet-migration-verify/live-snapshot.sqlite3 \
        --rollback
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from novacontrol.novamarket.wallet.migration import (  # noqa: E402
    POLICIES,
    CanonicalMigrationError,
    CanonicalWalletMigration,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Reversible canonical-wallet account migration for a copied "
            "NovaMarket SQLite database. The live data/ tree is refused."
        )
    )
    parser.add_argument(
        "--database",
        required=True,
        type=Path,
        help="copied novamarket.sqlite3; must be outside data/",
    )
    parser.add_argument(
        "--policy",
        choices=sorted(POLICIES),
        default=None,
        help=(
            "which wallets form the canonical account (apply default: "
            "portfolio_books; verify default: the applied manifest's policy)"
        ),
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="apply the mapping after writing a verified backup",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="verify the current mapping and reconciliation",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="restore the pre-migration backup and verify its digest",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="also write the complete JSON result to this path",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    actions = [args.apply, args.verify, args.rollback]
    if sum(1 for action in actions if action) != 1:
        parser.error("choose exactly one of --apply, --verify or --rollback")
    migration = CanonicalWalletMigration(args.database)
    try:
        if args.apply:
            result = migration.apply(args.policy or "portfolio_books")
        elif args.rollback:
            result = migration.rollback()
        else:
            result = migration.verify(args.policy)
    except CanonicalMigrationError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    body = json.dumps(result, indent=2, sort_keys=True, default=str)
    print(body)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

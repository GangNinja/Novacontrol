"""Select the intended paper portfolio in each isolated C7 environment.

The selection is derived from existing evidence only: a stored portfolio that is
active, funded, INR, horizon-valid and alone in its exchange environment. The
script refuses an ambiguous environment, never creates or funds a portfolio, and
records the before/after configuration plus database checksums.

Dry run (default) prints the proposal. ``--apply`` backs the store up first,
then writes the selection through the validated autonomy-store path.

Usage::

    PYTHONPATH=src python scripts/c7_select_paper_portfolios.py \
        --store XNSE=tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3 \
        --store XBOM=tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3 \
        --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from novacontrol.novamarket.autonomy.portfolio_config import (  # noqa: E402
    apply_portfolio_selection,
    select_paper_portfolios,
)


def _parse_store(value: str) -> tuple[str, Path]:
    mic, _, path = str(value).partition("=")
    mic = mic.strip().upper()
    if not mic or not path.strip():
        raise argparse.ArgumentTypeError("--store expects MIC=PATH")
    return mic, Path(path.strip())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _checkpoint(path: Path) -> None:
    """Fold the WAL into the main file so a checksum describes the store."""

    conn = sqlite3.connect(str(path), timeout=10)
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.commit()
    finally:
        conn.close()


def _config_row(path: Path) -> dict[str, Any]:
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM autonomy_config WHERE id = 1").fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", action="append", required=True, type=_parse_store)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=ROOT
        / "tmp"
        / "stage_c_c7_blocker_remediation_2026_11_30"
        / "backups",
    )
    parser.add_argument(
        "--evidence",
        type=Path,
        default=ROOT
        / "tmp"
        / "stage_c_c7_blocker_remediation_2026_11_30"
        / "portfolio_selection.json",
    )
    parser.add_argument("--now", default="")
    args = parser.parse_args(argv)

    now = datetime.fromisoformat(args.now) if args.now else datetime.now(UTC)
    proposals: dict[str, dict[str, Any]] = {}
    for mic, path in args.store:
        proposals[mic] = select_paper_portfolios(path, mic=mic)

    identifiers = {
        row["portfolio_id"]: mic
        for mic, proposal in proposals.items()
        for row in proposal["candidates"]
    }
    overlap: list[str] = []
    for mic, proposal in proposals.items():
        for row in proposal["candidates"]:
            owner = identifiers.get(row["portfolio_id"])
            if owner and owner != mic:
                overlap.append(f"{row['portfolio_id']} appears in {owner} and {mic}")

    record: dict[str, Any] = {
        "generated_at": now.isoformat(),
        "applied": False,
        "stores": {},
        "cross_environment_overlap": overlap,
    }
    blocked: list[str] = []
    for mic, path in args.store:
        proposal = proposals[mic]
        stores = record["stores"]
        stores[mic] = {
            "path": str(path),
            "proposed_portfolio_id": proposal["proposed"],
            "ambiguous": proposal["ambiguous"],
            "reason": proposal["reason"],
            "candidates": proposal["candidates"],
        }
        if proposal["proposed"] is None:
            blocked.append(f"{mic}: {proposal['reason']}")
    if overlap:
        blocked.append("a portfolio id appears in more than one environment")

    if args.apply and not blocked:
        args.backup_dir.mkdir(parents=True, exist_ok=True)
        for mic, path in args.store:
            proposal = proposals[mic]
            _checkpoint(path)
            before_row = _config_row(path)
            before_sha = _sha256(path)
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            backup = args.backup_dir / f"{mic}_{path.stem}_{stamp}.sqlite3"
            shutil.copy2(path, backup)
            assert _sha256(backup) == before_sha, "backup does not match the source"
            result = apply_portfolio_selection(
                path,
                mic=mic,
                portfolio_ids=[proposal["proposed"]],
                now=now,
            )
            _checkpoint(path)
            after_row = _config_row(path)
            record["applied"] = True
            record["stores"][mic].update(
                {
                    "backup": str(backup),
                    "backup_sha256": before_sha,
                    "sha256_before": before_sha,
                    "sha256_after": _sha256(path),
                    "config_before": {
                        "config_version": before_row.get("config_version"),
                        "portfolio_ids_json": before_row.get("portfolio_ids_json"),
                        "updated_at": before_row.get("updated_at"),
                        "auto_start": before_row.get("auto_start"),
                        "lease_seconds": before_row.get("lease_seconds"),
                        "max_cycle_seconds": before_row.get("max_cycle_seconds"),
                    },
                    "config_after": {
                        "config_version": after_row.get("config_version"),
                        "portfolio_ids_json": after_row.get("portfolio_ids_json"),
                        "updated_at": after_row.get("updated_at"),
                        "auto_start": after_row.get("auto_start"),
                        "lease_seconds": after_row.get("lease_seconds"),
                        "max_cycle_seconds": after_row.get("max_cycle_seconds"),
                    },
                    "store_result": result,
                }
            )

    record["blocked"] = blocked
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(
        json.dumps(record, indent=2, default=str), encoding="utf-8"
    )
    print(json.dumps(record, indent=2, default=str))
    if blocked:
        print("REFUSED:", "; ".join(blocked), file=sys.stderr)
        return 2
    if not args.apply:
        print("DRY RUN — re-run with --apply to write the selection", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Validated paper-portfolio selection for one isolated exchange environment.

The 30 November 2026 C7 campaign found both isolated autonomy stores with
``portfolio_ids = []`` although each held exactly one prepared, funded INR
100,000 paper portfolio. The runtime falls back to every active portfolio when
the selection is empty, so the intended book was never explicitly chosen.

This module is the ONE door for that selection. It validates against the stored
books before anything is written:

* the portfolio exists and is active;
* its horizon is a horizon the decision pipeline actually evaluates;
* its wallet is an active INR wallet with a positive balance;
* it carries a funding ledger entry;
* the environment holds only its own exchange's instruments (isolation).

It never creates a portfolio, never funds one and never changes capital. It
refuses an ambiguous environment instead of guessing.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from novacontrol.novamarket.autonomy.models import HORIZON_MAPPING
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.contracts import ConfigurationError


class PortfolioSelectionError(ConfigurationError):
    """The requested selection is not a valid paper portfolio for this store."""


@dataclass(frozen=True, slots=True)
class PortfolioCandidate:
    """One stored portfolio with the evidence the selection rules need."""

    portfolio_id: str
    name: str
    status: str
    horizon: str
    currency: str
    balance: str
    initial_capital: str
    funding_amount: str
    instrument_mics: tuple[str, ...]
    issues: tuple[str, ...]

    @property
    def valid(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict[str, Any]:
        return {
            "portfolio_id": self.portfolio_id,
            "name": self.name,
            "status": self.status,
            "horizon": self.horizon,
            "currency": self.currency,
            "balance": self.balance,
            "initial_capital": self.initial_capital,
            "funding_amount": self.funding_amount,
            "instrument_mics": list(self.instrument_mics),
            "valid": self.valid,
            "issues": list(self.issues),
        }


def _connect(path: str | Path) -> sqlite3.Connection:
    target = Path(path)
    if not target.exists():
        raise PortfolioSelectionError(f"store does not exist: {target}")
    conn = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _decimal(value: object) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return result if result.is_finite() else None


def _instrument_mics(conn: sqlite3.Connection) -> tuple[str, ...]:
    try:
        rows = conn.execute(
            "SELECT DISTINCT mic FROM market_instruments ORDER BY mic"
        ).fetchall()
    except sqlite3.Error:
        return ()
    return tuple(str(row["mic"] or "") for row in rows)


def _isolation_issues(mics: tuple[str, ...], mic: str) -> list[str]:
    if not mics:
        return ["the environment holds no instrument"]
    foreign = sorted({item for item in mics if item and item != mic})
    if foreign:
        return [
            "the environment holds another exchange's instrument(s): "
            + ", ".join(foreign)
        ]
    return []


def _candidate(
    conn: sqlite3.Connection, row: sqlite3.Row, mics: tuple[str, ...], mic: str
) -> PortfolioCandidate:
    issues: list[str] = []
    portfolio_id = str(row["portfolio_id"])
    status = str(row["status"] or "")
    horizon = str(row["horizon"] or "")
    if status.lower() != "active":
        issues.append(f"portfolio status is {status or 'unknown'!r}, not active")
    if horizon not in HORIZON_MAPPING:
        issues.append(f"horizon {horizon or 'unknown'!r} is not evaluated by NM-03")
    wallet = conn.execute(
        "SELECT currency, status, balance FROM wallets WHERE wallet_id = ?",
        (str(row["wallet_id"] or ""),),
    ).fetchone()
    currency = str(wallet["currency"] or "") if wallet else ""
    balance = str(wallet["balance"] or "0") if wallet else "0"
    if wallet is None:
        issues.append("the portfolio wallet is missing")
    else:
        if currency.upper() != "INR":
            issues.append(f"wallet currency is {currency or 'unknown'!r}, not INR")
        if str(wallet["status"] or "").lower() != "active":
            issues.append(f"wallet status is {wallet['status']!r}, not active")
        amount = _decimal(balance)
        if amount is None or amount <= 0:
            issues.append(f"wallet balance {balance!r} is not positive")
    funding = conn.execute(
        "SELECT amount FROM portfolio_capital WHERE portfolio_id = ? "
        "AND direction = 'funding' ORDER BY at LIMIT 1",
        (portfolio_id,),
    ).fetchone()
    funding_amount = str(funding["amount"] or "") if funding else ""
    if funding is None:
        issues.append("no funding ledger entry exists for the portfolio")
    else:
        funded = _decimal(funding_amount)
        if funded is None or funded <= 0:
            issues.append(f"funding amount {funding_amount!r} is not positive")
    issues.extend(_isolation_issues(mics, mic))
    return PortfolioCandidate(
        portfolio_id=portfolio_id,
        name=str(row["name"] or ""),
        status=status,
        horizon=horizon,
        currency=currency,
        balance=balance,
        initial_capital=str(row["initial_capital"] or ""),
        funding_amount=funding_amount,
        instrument_mics=mics,
        issues=tuple(issues),
    )


def read_candidates(path: str | Path, *, mic: str) -> tuple[PortfolioCandidate, ...]:
    """Every stored portfolio with its validation issues; read-only."""

    conn = _connect(path)
    try:
        mics = _instrument_mics(conn)
        rows = conn.execute(
            "SELECT portfolio_id, name, status, horizon, wallet_id, initial_capital "
            "FROM portfolios ORDER BY portfolio_id"
        ).fetchall()
        return tuple(_candidate(conn, row, mics, mic) for row in rows)
    finally:
        conn.close()


def validate_selection(
    path: str | Path, *, mic: str, portfolio_ids: tuple[str, ...] | list[str]
) -> tuple[str, ...]:
    """Every reason the selection is not a valid paper book for this store."""

    selected = [str(item or "").strip() for item in portfolio_ids]
    if not selected or any(not item for item in selected):
        return ("no portfolio is selected",)
    if len(set(selected)) != len(selected):
        return ("a portfolio is selected twice",)
    conn = _connect(path)
    try:
        mics = _instrument_mics(conn)
        issues = list(_isolation_issues(mics, mic))
        for portfolio_id in selected:
            row = conn.execute(
                "SELECT portfolio_id, name, status, horizon, wallet_id, initial_capital "
                "FROM portfolios WHERE portfolio_id = ?",
                (portfolio_id,),
            ).fetchone()
            if row is None:
                issues.append(f"{portfolio_id}: no such portfolio in this environment")
                continue
            issues.extend(
                f"{portfolio_id}: {issue}"
                for issue in _candidate(conn, row, mics, mic).issues
                if issue not in issues
            )
        return tuple(dict.fromkeys(issues))
    finally:
        conn.close()


def select_paper_portfolios(path: str | Path, *, mic: str) -> dict[str, Any]:
    """The unambiguous selection, or an explicit ambiguity report."""

    candidates = read_candidates(path, mic=mic)
    valid = [row.portfolio_id for row in candidates if row.valid]
    if not valid:
        return {
            "mic": mic,
            "proposed": None,
            "ambiguous": False,
            "reason": "no stored portfolio satisfies the paper-portfolio rules",
            "candidates": [row.to_dict() for row in candidates],
        }
    if len(valid) > 1:
        return {
            "mic": mic,
            "proposed": None,
            "ambiguous": True,
            "reason": (
                f"{len(valid)} valid paper portfolios exist; the intended one is "
                "ambiguous and requires operator clarification"
            ),
            "candidates": [row.to_dict() for row in candidates],
        }
    return {
        "mic": mic,
        "proposed": valid[0],
        "ambiguous": False,
        "reason": "exactly one valid paper portfolio exists",
        "candidates": [row.to_dict() for row in candidates],
    }


def apply_portfolio_selection(
    path: str | Path,
    *,
    mic: str,
    portfolio_ids: tuple[str, ...] | list[str],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Validate, then persist the selection through the autonomy store."""

    moment = now or datetime.now(UTC)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise PortfolioSelectionError("portfolio selection needs a tz-aware timestamp")
    issues = validate_selection(path, mic=mic, portfolio_ids=portfolio_ids)
    if issues:
        raise PortfolioSelectionError("; ".join(issues))
    store = AutonomyStore(Path(path))
    try:
        before = store.config()
        after = store.set_portfolio_ids(tuple(portfolio_ids), now=moment)
        # Fold the WAL back so a file checksum recorded after the change
        # describes the stored state, not only the log beside it.
        store.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        store.close()
    return {
        "mic": mic,
        "before": before.to_dict(),
        "after": after.to_dict(),
        "changed": before.portfolio_ids != after.portfolio_ids,
    }


__all__ = [
    "PortfolioCandidate",
    "PortfolioSelectionError",
    "apply_portfolio_selection",
    "read_candidates",
    "select_paper_portfolios",
    "validate_selection",
]

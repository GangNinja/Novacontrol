"""Read-only NovaCoin wallet and portfolio classification decision sheet.

Why this exists
---------------
The ledger reconciles, but eight portfolio books, six leftover ``acceptance``
funding wallets and a large ``paper execution clearing`` balance have never been
classified or approved by the operator.  Consolidating them without that decision
would turn test fixtures into apparent spendable capital and could double-count a
portfolio's cash, so this tool produces the evidence-backed decision sheet first.

Safety contract
---------------
* The store is opened with ``mode=ro`` **and** ``PRAGMA query_only=ON``.  There is
  no INSERT/UPDATE/DELETE anywhere in this file, no migration and no money movement.
* A balance whose ownership or purpose the records do not establish is reported as
  ``UNCLASSIFIED``.  An inferred fixture is named as an inference, never as a fact.
* Every proposed disposition is a proposal.  ``approved`` stays false and the
  sign-off fields stay blank until the operator supplies them.

Usage::

    PYTHONPATH=src python scripts/wallet_classification_report.py \
        --store .runtime/nvm-final/data/novamarket.sqlite3 \
        --json-out docs/evidence/novamarket_wallet/classification/wallet-classification.json \
        --markdown-out docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md

Exit code 0 means the sheet was generated and the ledger reconciled.  Exit code 2
means the store could not be read or the ledger did not reconcile; the report is
still written (when possible) so the failure is visible rather than hidden.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import quote

CENT = Decimal("0.01")
INR = "INR"
UNCLASSIFIED = "UNCLASSIFIED"
SYSTEM_OWNER = "novamarket:issuance"


def _text(value: object) -> str:
    return str(value or "").strip()


def _amount(value: object) -> str:
    try:
        return format(Decimal(str(value)).quantize(CENT), "f")
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"not a decimal amount: {value!r}") from exc


def _decimal(value: object) -> Decimal:
    return Decimal(_amount(value))


def _quantity(value: object) -> Decimal:
    """A share quantity, which carries more precision than a money amount."""
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"not a decimal quantity: {value!r}") from exc
    if not parsed.is_finite():
        raise ValueError(f"quantity must be finite: {value!r}")
    return parsed


def _quantity_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _inr(value: object) -> str:
    """A display amount.  The ledger is INR, and 1 NC is exactly 1 INR."""
    return f"INR {_amount(value)}"


def _crore(value: object) -> str:
    return f"INR {(_decimal(value) / Decimal('10000000')):.2f} crore"


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


def _parse_iso(value: object) -> datetime | None:
    text = _text(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _read_only_connection(path: Path) -> sqlite3.Connection:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"wallet store not found: {resolved}")
    uri = f"file:{quote(resolved.as_posix(), safe='/:')}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def _fetch(
    connection: sqlite3.Connection, sql: str, params: tuple[object, ...] = ()
) -> list[sqlite3.Row]:
    return list(connection.execute(sql, params))


def _wallet_history(connection: sqlite3.Connection, wallet_id: str) -> list[dict[str, Any]]:
    rows = _fetch(
        connection,
        """
        SELECT transaction_id, transaction_type, status, amount, description,
               reference, created_at, counterparty_wallet_id,
               reverses_transaction_id
        FROM wallet_transactions
        WHERE wallet_id = ? OR counterparty_wallet_id = ?
        ORDER BY created_at, transaction_id
        """,
        (wallet_id, wallet_id),
    )
    return [
        {
            "transaction_id": _text(row["transaction_id"]),
            "type": _text(row["transaction_type"]),
            "status": _text(row["status"]),
            "amount": _amount(row["amount"]),
            "description": _text(row["description"]),
            "reference": _text(row["reference"]),
            "created_at": _text(row["created_at"]),
            "counterparty_wallet_id": _text(row["counterparty_wallet_id"]),
            "reverses_transaction_id": _text(row["reverses_transaction_id"]),
        }
        for row in rows
    ]


def _wallet_history_summary(history: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for row in history:
        counts[row["type"]] = counts.get(row["type"], 0) + 1
    return {
        "transactions": len(history),
        "by_type": dict(sorted(counts.items())),
        "first_at": history[0]["created_at"] if history else "",
        "last_at": history[-1]["created_at"] if history else "",
    }


def _wallet_row(wallet: sqlite3.Row) -> dict[str, Any]:
    return {
        "wallet_id": _text(wallet["wallet_id"]),
        "owner": _text(wallet["owner"]),
        "label": _text(wallet["label"]),
        "status": _text(wallet["status"]),
        "system": bool(int(wallet["system"])),
        "balance": _amount(wallet["balance"]),
        "currency": _text(wallet["currency"]),
        "created_at": _text(wallet["created_at"]),
        "updated_at": _text(wallet["updated_at"]),
    }


def _reserved_cash(connection: sqlite3.Connection, portfolio_id: str) -> Decimal:
    """Active NM-10 cash reservations for one book (read-only)."""
    rows = _fetch(
        connection,
        """
        SELECT COALESCE(SUM(remaining), 0) AS reserved
        FROM execution_reservations
        WHERE portfolio_id = ? AND kind = 'cash' AND status = 'active'
        """,
        (portfolio_id,),
    )
    return _decimal(rows[0]["reserved"] if rows else 0)


def _portfolio_positions(
    connection: sqlite3.Connection, portfolio_id: str, as_of: datetime
) -> list[dict[str, Any]]:
    rows = _fetch(
        connection,
        "SELECT * FROM portfolio_positions WHERE portfolio_id = ? ORDER BY instrument_id",
        (portfolio_id,),
    )
    positions: list[dict[str, Any]] = []
    for row in rows:
        quantity = _quantity(row["quantity"])
        last_price = _text(row["last_price"])
        average_cost = _decimal(row["average_cost"])
        market_value = (
            (quantity * _decimal(last_price)).quantize(CENT) if last_price else Decimal("0.00")
        )
        cost_basis = (quantity * average_cost).quantize(CENT)
        priced_at = _parse_iso(row["priced_at"])
        price_age_days = None if priced_at is None else (as_of - priced_at).days
        positions.append(
            {
                "instrument_id": _text(row["instrument_id"]),
                "quantity": _quantity_text(quantity),
                "average_cost": _amount(average_cost),
                "last_price": _amount(last_price) if last_price else "",
                "priced_at": _text(row["priced_at"]),
                "market_value": _amount(market_value),
                "cost_basis": _amount(cost_basis),
                "unrealized_pnl": _amount(market_value - cost_basis),
                "price_age_days": price_age_days,
                "price_is_stale": price_age_days is None or price_age_days > 1,
                "closed_at": _text(row["closed_at"]),
            }
        )
    return positions


def _classification(
    *,
    code: str,
    evidence_level: str,
    ownership: str,
    purpose: str,
    rationale: str,
    evidence: list[str],
    missing_evidence: list[str],
    proposed: str | None,
) -> dict[str, Any]:
    return {
        "code": code,
        "evidence_level": evidence_level,
        "ownership": ownership,
        "purpose": purpose,
        "rationale": rationale,
        "evidence": evidence,
        "missing_evidence": missing_evidence,
        "proposed_classification": proposed,
    }


def _book_classification(
    book: sqlite3.Row,
    funding_wallet: dict[str, Any],
    funding_transaction: dict[str, Any] | None,
) -> dict[str, Any]:
    name = _text(book["name"])
    funding_owner = funding_wallet["owner"]
    funding_id = funding_wallet["wallet_id"]
    funding_tx = funding_transaction
    if name.lower().startswith("acceptance") or funding_owner.startswith("acceptance"):
        return _classification(
            code="ACCEPTANCE_FIXTURE_UNCLASSIFIED",
            evidence_level="inferred",
            ownership=UNCLASSIFIED,
            purpose="acceptance test fixture (inferred; not approved)",
            rationale=(
                "The book is named 'Acceptance book', its funding wallet is owned by "
                "'acceptance', and it was created in a rapid sequence on 2026-11-04. "
                "The records do not contain an operator approval or an external source "
                "for the funding deposit, so neither ownership nor purpose is established."
            ),
            evidence=[
                f"portfolio name: {name!r}",
                f"funding wallet owner: {funding_owner!r}",
                f"created_at: {_text(book['created_at'])}",
                (
                    f"funding transaction: {funding_tx['transaction_id']} "
                    f"({funding_tx['description'] or 'no description'})"
                    if funding_tx
                    else "funding transaction: not recorded"
                ),
            ],
            missing_evidence=[
                "operator statement that this book is a test artifact",
                "source and ownership of the original funding deposit",
                "disposition instruction for the residual funding-wallet balance",
            ],
            proposed=None,
        )
    if funding_owner == "operator":
        return _classification(
            code="OPERATOR_PAPER_CAPITAL",
            evidence_level="verified_origin",
            ownership="operator (recorded wallet owner)",
            purpose="short-term simulated paper book",
            rationale=(
                "The funding wallet is owned by 'operator', its deposit is described as "
                "coming from the standalone NovaMarket desk, and the unfunded remainder "
                "was withdrawn back to that wallet.  The book is still simulated paper "
                "capital, not real cash."
            ),
            evidence=[
                f"funding wallet owner: {funding_owner!r}",
                "funding wallet history includes the desk deposit, the book funding and "
                "the residual withdrawal",
                f"initial capital: {_inr(book['initial_capital'])}",
            ],
            missing_evidence=[
                "operator confirmation that this paper book should be retained",
                "per-book cash allocation if cash is ever pooled",
            ],
            proposed="OPERATOR_PAPER_CAPITAL",
        )
    if funding_id == "pfw_market_clearing":
        return _classification(
            code="PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED",
            evidence_level="verified_transfer_authority_unconfirmed",
            ownership=UNCLASSIFIED,
            purpose="medium-term simulated paper book (recorded name and horizon)",
            rationale=(
                "The funding transfer from 'paper execution clearing' is recorded with "
                "the portfolio reference and description, but no operator approval for "
                "allocating this amount to the book exists.  The transfer is a fact; the "
                "authority and beneficial ownership are not."
            ),
            evidence=[
                f"funding wallet label: {funding_wallet['label']!r}",
                f"funding transaction: {funding_tx['transaction_id']}"
                if funding_tx
                else "funding transaction: not recorded",
                f"initial capital: {_inr(book['initial_capital'])}",
            ],
            missing_evidence=[
                "operator approval of the clearing-to-book allocation",
                "confirmation that the book is a permanent paper book",
                "per-book allocation if clearing cash is ever pooled",
            ],
            proposed="PAPER_BOOK_ALLOCATION_PENDING_APPROVAL",
        )
    return _classification(
        code="UNCLASSIFIED_PORTFOLIO_BOOK",
        evidence_level="unclassified",
        ownership=UNCLASSIFIED,
        purpose=UNCLASSIFIED,
        rationale="No classification rule covers this book and its funding trail.",
        evidence=[f"funding wallet: {funding_id}", f"funding owner: {funding_owner}"],
        missing_evidence=["owner, purpose and approval for this book"],
        proposed=None,
    )


def _external_classification(wallet: dict[str, Any]) -> dict[str, Any]:
    wallet_id = wallet["wallet_id"]
    owner = wallet["owner"]
    if wallet["system"] or owner == SYSTEM_OWNER:
        return _classification(
            code="SYSTEM_ISSUANCE",
            evidence_level="verified",
            ownership="NovaMarket simulated issuance account",
            purpose="the negative side of every deposit and withdrawal",
            rationale=(
                "The issuance wallet is the simulated system account.  Its negative "
                "balance is the mirror of NC in circulation and makes the ledger sum zero."
            ),
            evidence=["wallet.system = 1", f"owner = {owner!r}"],
            missing_evidence=[],
            proposed="SYSTEM_ISSUANCE",
        )
    if wallet_id == "pfw_market_clearing":
        return _classification(
            code="SYSTEM_PAPER_LIQUIDITY",
            evidence_level="verified",
            ownership="NovaMarket paper execution (not operator cash)",
            purpose="simulated market-maker liquidity for paper fills",
            rationale=(
                "The only deposit into this wallet is recorded as 'NM-10 paper "
                "market-maker liquidity'.  It funds simulated fills; it is not trader "
                "capital and must not be consolidated into an operator balance."
            ),
            evidence=[
                "deposit reference: NM-10 paper market-maker liquidity",
                f"recorded balance: {_inr(wallet['balance'])}",
            ],
            missing_evidence=[
                "operator confirmation that the clearing balance stays system-only",
            ],
            proposed="SYSTEM_PAPER_LIQUIDITY",
        )
    if owner == "operator":
        return _classification(
            code="OPERATOR_FUNDING_WALLET",
            evidence_level="verified",
            ownership="operator",
            purpose="source and destination for the Core paper book",
            rationale=(
                "The wallet is owned by 'operator' and its history records the desk "
                "deposit, the Core book funding and the residual withdrawal.  Its "
                "recorded balance is zero."
            ),
            evidence=["owner = 'operator'", "deposit/withdrawal descriptions recorded"],
            missing_evidence=[],
            proposed="OPERATOR_FUNDING_WALLET",
        )
    if owner == "acceptance":
        return _classification(
            code="ACCEPTANCE_FIXTURE_UNCLASSIFIED",
            evidence_level="inferred",
            ownership=UNCLASSIFIED,
            purpose="acceptance test fixture (inferred; not approved)",
            rationale=(
                "The wallet is owned by 'acceptance', was created during the repeated "
                "acceptance-book setup, and its deposit has no description, reference or "
                "idempotency key.  The residual balance is test-shaped, but the records "
                "do not establish who owns it or what it is for."
            ),
            evidence=[
                f"owner = {owner!r}",
                f"recorded balance: {_inr(wallet['balance'])}",
                "funding deposit has no external reference",
            ],
            missing_evidence=[
                "operator statement that the wallet is a test fixture",
                "source and ownership of the deposit",
                "instruction to archive, withdraw or retain the residual",
            ],
            proposed=None,
        )
    if owner == "acceptance-nm14-reversal":
        return _classification(
            code="TEST_FIXTURE_ZERO_BALANCE",
            evidence_level="verified",
            ownership="NovaMarket test fixture",
            purpose="NM-14 reversal acceptance fixture",
            rationale=(
                "The wallet is labelled 'NM-14 acceptance reversal fixture' and its "
                "deposit was fully reversed.  It holds no balance."
            ),
            evidence=["label: NM-14 acceptance reversal fixture", "balance = 0.00"],
            missing_evidence=[],
            proposed="TEST_FIXTURE_ZERO_BALANCE",
        )
    return _classification(
        code="UNCLASSIFIED_WALLET",
        evidence_level="unclassified",
        ownership=UNCLASSIFIED,
        purpose=UNCLASSIFIED,
        rationale="No classification rule covers this wallet.",
        evidence=[f"owner = {owner!r}"],
        missing_evidence=["owner, purpose and approval"],
        proposed=None,
    )


def _decision(
    *,
    reference: str,
    item: str,
    amount: str,
    status: str,
    action: str,
    options: list[str],
    blocking: bool,
    recommendation: str,
) -> dict[str, Any]:
    return {
        "reference": reference,
        "item": item,
        "amount": amount,
        "status": status,
        "required_action": action,
        "options": options,
        "blocking": blocking,
        "recommendation": recommendation,
        "approved": False,
        "approved_by": None,
        "approved_at": None,
        "allocation_inr": None,
        "operator_notes": None,
    }


def _proposed_allocation(
    classification_code: str, cash: Decimal
) -> dict[str, Any]:
    """A disposition proposal, never an executed allocation."""
    if classification_code == "OPERATOR_PAPER_CAPITAL":
        return {
            "action": "RETAIN_IN_CURRENT_BOOK",
            "amount": _amount(cash),
            "applied": False,
            "reason": "verified operator paper capital; no pooling",
        }
    if classification_code == "ACCEPTANCE_FIXTURE_UNCLASSIFIED":
        return {
            "action": "NO_ALLOCATION_UNTIL_CLASSIFIED",
            "amount": None,
            "applied": False,
            "reason": "ownership and purpose are UNCLASSIFIED",
        }
    if classification_code == "PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED":
        return {
            "action": "HOLD_IN_CURRENT_BOOK_PENDING_AUTHORITY",
            "amount": None,
            "applied": False,
            "reason": "recorded transfer, operator authority unconfirmed",
        }
    return {
        "action": "NO_ALLOCATION",
        "amount": None,
        "applied": False,
        "reason": "no approved classification",
    }


def _build_report(
    connection: sqlite3.Connection, store: Path, generated_at: datetime
) -> dict[str, Any]:
    wallets = {
        _text(row["wallet_id"]): _wallet_row(row)
        for row in _fetch(connection, "SELECT * FROM wallets")
    }
    transactions = _fetch(connection, "SELECT * FROM wallet_transactions ORDER BY created_at")
    entries = _fetch(connection, "SELECT * FROM ledger_entries ORDER BY created_at, sequence")

    entry_totals: dict[str, int] = {}
    for row in entries:
        wallet_id = _text(row["wallet_id"])
        entry_totals[wallet_id] = entry_totals.get(wallet_id, 0) + int(row["signed_amount_paise"])
    transaction_counts: dict[str, int] = {}
    for row in transactions:
        for key in ("wallet_id", "counterparty_wallet_id"):
            wallet_id = _text(row[key])
            if wallet_id:
                transaction_counts[wallet_id] = transaction_counts.get(wallet_id, 0) + 1

    ledger_paise = sum(entry_totals.values())
    issues: list[dict[str, Any]] = []
    for wallet_id, wallet in wallets.items():
        expected = int((_decimal(wallet["balance"]) * 100).to_integral_value())
        actual = entry_totals.get(wallet_id, 0)
        if expected != actual:
            issues.append(
                {
                    "code": "balance_mismatch",
                    "wallet_id": wallet_id,
                    "stored_paise": expected,
                    "ledger_paise": actual,
                }
            )
    for transaction in transactions:
        transaction_id = _text(transaction["transaction_id"])
        total = sum(
            int(row["signed_amount_paise"])
            for row in entries
            if _text(row["transaction_id"]) == transaction_id
        )
        if total != 0:
            issues.append(
                {
                    "code": "unbalanced_transaction",
                    "transaction_id": transaction_id,
                    "total_paise": total,
                }
            )
    if ledger_paise != 0:
        issues.append({"code": "ledger_not_zero_sum", "ledger_paise": ledger_paise})

    portfolio_wallets = {
        wallet_id
        for wallet_id, wallet in wallets.items()
        if wallet["owner"] == "novamarket:portfolio"
    }
    portfolio_cash = sum(
        (_decimal(wallets[wallet_id]["balance"]) for wallet_id in portfolio_wallets),
        Decimal("0.00"),
    )
    all_non_system = sum(
        (_decimal(wallet["balance"]) for wallet in wallets.values() if not wallet["system"]),
        Decimal("0.00"),
    )
    external_balance = all_non_system - portfolio_cash
    system_balance = sum(
        (_decimal(wallet["balance"]) for wallet in wallets.values() if wallet["system"]),
        Decimal("0.00"),
    )

    books: list[dict[str, Any]] = []
    book_rows = _fetch(connection, "SELECT * FROM portfolios ORDER BY created_at, portfolio_id")
    for book in book_rows:
        portfolio_id = _text(book["portfolio_id"])
        wallet_id = _text(book["wallet_id"])
        funding_wallet_id = _text(book["funding_wallet_id"])
        book_wallet = wallets.get(wallet_id)
        funding_wallet = wallets.get(funding_wallet_id)
        if book_wallet is None or funding_wallet is None:
            raise ValueError(f"portfolio {portfolio_id} references a missing wallet")
        history = _wallet_history(connection, funding_wallet_id)
        capital_rows = _fetch(
            connection,
            "SELECT * FROM portfolio_capital WHERE portfolio_id = ? ORDER BY at",
            (portfolio_id,),
        )
        funding_transaction = None
        if capital_rows:
            transaction_id = _text(capital_rows[0]["transaction_id"])
            transaction_row = next(
                (
                    row
                    for row in transactions
                    if _text(row["transaction_id"]) == transaction_id
                ),
                None,
            )
            if transaction_row is not None:
                funding_transaction = {
                    "transaction_id": _text(transaction_row["transaction_id"]),
                    "type": _text(transaction_row["transaction_type"]),
                    "amount": _amount(transaction_row["amount"]),
                    "description": _text(transaction_row["description"]),
                    "reference": _text(transaction_row["reference"]),
                    "created_at": _text(transaction_row["created_at"]),
                }
        positions = _portfolio_positions(connection, portfolio_id, generated_at)
        market_value = sum((_decimal(row["market_value"]) for row in positions), Decimal("0.00"))
        cost_basis = sum((_decimal(row["cost_basis"]) for row in positions), Decimal("0.00"))
        cash = _decimal(book_wallet["balance"])
        reserved = _reserved_cash(connection, portfolio_id)
        classification = _book_classification(book, funding_wallet, funding_transaction)
        books.append(
            {
                "portfolio_id": portfolio_id,
                "name": _text(book["name"]),
                "horizon": _text(book["horizon"]),
                "status": _text(book["status"]),
                "is_simulated": True,
                "initial_capital": _amount(book["initial_capital"]),
                "cash_balance": _amount(cash),
                "reserved_cash": _amount(reserved),
                "available_cash": _amount(max(Decimal("0.00"), cash - reserved)),
                "invested_market_value": _amount(market_value),
                "portfolio_value": _amount(cash + market_value),
                "value_change_vs_initial": _amount(
                    cash + market_value - _decimal(book["initial_capital"])
                ),
                "realized_pnl": _amount(book["realized_pnl"]),
                "position_cost_basis": _amount(cost_basis),
                "unrealized_pnl": _amount(market_value - cost_basis),
                "wallet_id": wallet_id,
                "wallet_status": book_wallet["status"],
                "funding_wallet_id": funding_wallet_id,
                "funding_wallet_owner": funding_wallet["owner"],
                "funding_wallet_label": funding_wallet["label"],
                "funding_wallet_balance": funding_wallet["balance"],
                "funding_transactions": history,
                "funding_history_summary": _wallet_history_summary(history),
                "capital_events": [
                    {
                        "transaction_id": _text(row["transaction_id"]),
                        "direction": _text(row["direction"]),
                        "amount": _amount(row["amount"]),
                        "at": _text(row["at"]),
                    }
                    for row in capital_rows
                ],
                "positions": positions,
                "classification": classification,
                "proposed_allocation": _proposed_allocation(
                    classification["code"], cash
                ),
                "decision_required": (
                    "Confirm whether this book is retained, archived, or reallocated. "
                    "No allocation is applied by this report."
                ),
            }
        )

    wallet_inventory: list[dict[str, Any]] = []
    for wallet_id in sorted(wallets):
        wallet = wallets[wallet_id]
        classification = _external_classification(wallet)
        if wallet_id in portfolio_wallets:
            wallet_book = next(
                (row for row in books if row["wallet_id"] == wallet_id),
                None,
            )
            classification = _classification(
                code="PORTFOLIO_BOOK_CASH",
                evidence_level="verified",
                ownership=(
                    UNCLASSIFIED
                    if wallet_book is None
                    else wallet_book["classification"]["ownership"]
                ),
                purpose="cash sub-ledger for one portfolio book",
                rationale=(
                    "This wallet is the book's own cash balance.  It is not a second "
                    "user wallet, and pooling it without per-book allocation would make "
                    "every book value the same shared balance."
                ),
                evidence=[
                    f"portfolio: {wallet_book['portfolio_id']}"
                    if wallet_book
                    else "no book found"
                ],
                missing_evidence=[] if wallet_book else ["the owning portfolio record"],
                proposed="PORTFOLIO_BOOK_CASH",
            )
        wallet_inventory.append(
            {
                **wallet,
                "ledger_balance": _amount(Decimal(entry_totals.get(wallet_id, 0)) / 100),
                "transaction_count": transaction_counts.get(wallet_id, 0),
                "classification": classification,
            }
        )

    decisions: list[dict[str, Any]] = []
    for book_record in books:
        code = book_record["classification"]["code"]
        if code == "ACCEPTANCE_FIXTURE_UNCLASSIFIED":
            decisions.append(
                _decision(
                    reference=f"book:{book_record['portfolio_id']}",
                    item=f"{book_record['name']} ({book_record['portfolio_id']})",
                    amount=book_record["cash_balance"],
                    status="UNCLASSIFIED",
                    action=(
                        "Confirm whether this is an acceptance fixture.  If yes, approve "
                        "a paper-only archive and state where its cash and any position go."
                    ),
                    options=[
                        "CONFIRM_TEST_FIXTURE_AND_ARCHIVE",
                        "RETAIN_AS_PAPER_BOOK",
                        "RECLASSIFY_WITH_EVIDENCE",
                        "LEAVE_UNCLASSIFIED",
                    ],
                    blocking=True,
                    recommendation="No allocation until the fixture status is confirmed.",
                )
            )
        elif code == "OPERATOR_PAPER_CAPITAL":
            decisions.append(
                _decision(
                    reference=f"book:{book_record['portfolio_id']}",
                    item=f"{book_record['name']} ({book_record['portfolio_id']})",
                    amount=book_record["cash_balance"],
                    status="VERIFIED_OPERATOR_PAPER_CAPITAL",
                    action="Confirm retention of this operator-funded paper book.",
                    options=["RETAIN", "ARCHIVE_AFTER_CONFIRMATION", "REALLOCATE_AFTER_APPROVAL"],
                    blocking=False,
                    recommendation="Retain; origin is documented and the balance reconciles.",
                )
            )
        elif code == "PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED":
            decisions.append(
                _decision(
                    reference=f"book:{book_record['portfolio_id']}",
                    item=f"{book_record['name']} ({book_record['portfolio_id']})",
                    amount=book_record["cash_balance"],
                    status="ALLOCATION_AUTHORITY_UNCONFIRMED",
                    action=(
                        "Approve or reject the clearing-to-book allocation.  If approved, "
                        "record the allocation reference; if rejected, approve a paper "
                        "return to clearing."
                    ),
                    options=[
                        "APPROVE_CLEARING_ALLOCATION",
                        "RETURN_TO_CLEARING",
                        "LEAVE_UNCLASSIFIED",
                    ],
                    blocking=True,
                    recommendation="Confirm the allocation authority before any consolidation.",
                )
            )

    for wallet in wallet_inventory:
        if wallet["classification"]["code"] != "ACCEPTANCE_FIXTURE_UNCLASSIFIED":
            continue
        decisions.append(
            _decision(
                reference=f"wallet:{wallet['wallet_id']}",
                item=f"Acceptance funding wallet {wallet['wallet_id']}",
                amount=wallet["balance"],
                status="UNCLASSIFIED",
                action=(
                    "Confirm this is a test fixture and approve its disposition.  Closing "
                    "a wallet requires a zero balance, so a paper transfer or withdrawal "
                    "must be approved first."
                ),
                options=["CONFIRM_FIXTURE_AND_ARCHIVE", "RETAIN", "RECLASSIFY_WITH_EVIDENCE"],
                blocking=True,
                recommendation="No movement; the deposit source is not recorded.",
            )
        )

    clearing = next(
        (wallet for wallet in wallet_inventory if wallet["wallet_id"] == "pfw_market_clearing"),
        None,
    )
    if clearing is not None:
        decisions.append(
            _decision(
                reference="wallet:pfw_market_clearing",
                item="Paper execution clearing",
                amount=clearing["balance"],
                status="VERIFIED_SYSTEM_PAPER_LIQUIDITY",
                action=(
                    "Confirm that the clearing balance remains system-only and is never "
                    "treated as operator cash."
                ),
                options=["KEEP_AS_SYSTEM_LIQUIDITY", "RECLASSIFY_WITH_EVIDENCE"],
                blocking=False,
                recommendation="Keep system-only; the deposit reference names paper liquidity.",
            )
        )

    fixture_position = next(
        (
            position
            for book in books
            for position in book["positions"]
            if position["instrument_id"] == "XNSE:ACCEPT"
        ),
        None,
    )
    if fixture_position is not None:
        decisions.append(
            _decision(
                reference=f"position:{fixture_position['instrument_id']}",
                item="XNSE:ACCEPT fixture position",
                amount=fixture_position["market_value"],
                status="UNCLASSIFIED",
                action=(
                    "Confirm that XNSE:ACCEPT is a synthetic acceptance instrument and "
                    "decide whether the stale fixture position is retained or paper-disposed "
                    "of once a legitimate price exists."
                ),
                options=["RETAIN_FIXTURE", "PAPER_DISPOSE_WHEN_PRICED", "LEAVE_UNCLASSIFIED"],
                blocking=True,
                recommendation="No forced sale; the position is priced at a stale fixture mark.",
            )
        )

    unclassified_amounts = [
        {
            "code": "ACCEPTANCE_BOOK_CASH",
            "amount": _amount(
                sum(
                    (
                        _decimal(book["cash_balance"])
                        for book in books
                        if book["classification"]["code"] == "ACCEPTANCE_FIXTURE_UNCLASSIFIED"
                    ),
                    Decimal("0.00"),
                )
            ),
            "reason": "six books named Acceptance book; ownership and purpose unconfirmed",
        },
        {
            "code": "ACCEPTANCE_FUNDING_RESIDUAL",
            "amount": _amount(
                sum(
                    (
                        _decimal(wallet["balance"])
                        for wallet in wallet_inventory
                        if wallet["classification"]["code"]
                        == "ACCEPTANCE_FIXTURE_UNCLASSIFIED"
                        and not wallet["system"]
                        and wallet["owner"] == "acceptance"
                    ),
                    Decimal("0.00"),
                )
            ),
            "reason": "six acceptance funding wallets with unrecorded deposit sources",
        },
        {
            "code": "FIXTURE_POSITION_VALUE",
            "amount": fixture_position["market_value"] if fixture_position else "0.00",
            "reason": "stale XNSE:ACCEPT fixture position; synthetic instrument",
        },
        {
            "code": "CLEARING_ALLOCATION_TO_SWING",
            "amount": next(
                (
                    book["cash_balance"]
                    for book in books
                    if book["portfolio_id"] == "pf_dfd5930e0cf2f0b3d67b"
                ),
                "0.00",
            ),
            "reason": "clearing-to-book transfer is recorded; operator authority is not",
        },
    ]

    return {
        "generated_at": _iso(generated_at),
        "store": str(store.resolve()),
        "read_only": True,
        "paper_only": True,
        "currency": INR,
        "nova_coin_per_inr": "1",
        "summary": {
            "wallets_total": len(wallets),
            "system_wallets": sum(1 for wallet in wallets.values() if wallet["system"]),
            "non_system_wallets": sum(
                1 for wallet in wallets.values() if not wallet["system"]
            ),
            "portfolio_books": len(books),
            "transactions": len(transactions),
            "ledger_entries": len(entries),
            "ledger_sum": _amount(Decimal(ledger_paise) / 100),
            "system_balance": _amount(system_balance),
            "all_non_system_balance": _amount(all_non_system),
            "portfolio_cash": _amount(portfolio_cash),
            "external_balance_excluding_portfolio_books": _amount(external_balance),
            "portfolio_invested_market_value": _amount(
                sum((_decimal(book["invested_market_value"]) for book in books), Decimal("0.00"))
            ),
            "portfolio_total_value": _amount(
                sum((_decimal(book["portfolio_value"]) for book in books), Decimal("0.00"))
            ),
        },
        "integrity": {
            "ok": not issues,
            "issues": issues,
            "wallet_balances_match_ledger": not any(
                issue["code"] == "balance_mismatch" for issue in issues
            ),
            "all_transactions_balance": not any(
                issue["code"] == "unbalanced_transaction" for issue in issues
            ),
            "ledger_sums_to_zero": ledger_paise == 0,
        },
        "books": books,
        "wallets": wallet_inventory,
        "unclassified_amounts": unclassified_amounts,
        "operator_decisions": decisions,
        "confirmation_requirements": [
            "Confirm that every balance in this report is simulated paper ledger money, "
            "not real cash.",
            "Confirm whether the six 'Acceptance book' portfolios and their funding "
            "wallets are test fixtures; if so, approve a paper-only archive and state the "
            "destination of residual balances.",
            "Confirm the Core short-term book remains operator paper capital.",
            "Approve or reject the INR 1,000,000 clearing-to-Swing allocation.",
            "Confirm the clearing balance remains system-only paper liquidity.",
            "Confirm XNSE:ACCEPT is a synthetic instrument and decide the stale fixture "
            "position's disposition without forcing a sale.",
            "If cash is ever pooled, provide a per-book allocation; the portfolio engine "
            "reads each book's own wallet, so a shared pool would double-count cash.",
            "Record the approver's name, role, date/time, scope and an authorization "
            "reference.  No decision is applied by this report.",
        ],
        "not_authorised": [
            "No transfer, withdrawal, deposit, consolidation or allocation is performed.",
            "No portfolio is archived, closed or re-pointed at another wallet.",
            "No position is sold, written off or repriced.",
            "No database row is created, updated or deleted.",
        ],
    }


def _markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    integrity = report["integrity"]
    external_total = _decimal(summary["external_balance_excluding_portfolio_books"]) + _decimal(
        summary["portfolio_cash"]
    )
    lines: list[str] = [
        "# NovaCoin wallet classification and operator decision sheet",
        "",
        f"Generated: **{report['generated_at']}**  ",
        f"Store (read-only): `{report['store']}`  ",
        "Mode: **simulated paper ledger** (1 NC = INR 1); no real money and no broker.",
        "",
        "> This is a decision sheet, not an allocation. No balance was moved, no "
        "portfolio was archived or re-pointed, and no row was written. Amounts marked "
        "**UNCLASSIFIED** must not be treated as spendable capital.",
        "",
        "## 1. Verified ledger facts",
        "",
        "| Fact | Value |",
        "|---|---:|",
        f"| Wallets (including issuance) | {summary['wallets_total']} |",
        f"| System wallets | {summary['system_wallets']} |",
        f"| Non-system wallets | {summary['non_system_wallets']} |",
        f"| Portfolio books | {summary['portfolio_books']} |",
        f"| Wallet transactions | {summary['transactions']} |",
        f"| Ledger entries | {summary['ledger_entries']} |",
        f"| Ledger-wide signed sum | {_inr(summary['ledger_sum'])} |",
        f"| System issuance balance | {_inr(summary['system_balance'])} |",
        f"| All non-system wallets | {_inr(summary['all_non_system_balance'])} |",
        f"| Portfolio book cash | {_inr(summary['portfolio_cash'])} |",
        f"| External balance (excluding portfolio books) | "
        f"{_inr(summary['external_balance_excluding_portfolio_books'])} |",
        f"| Invested market value | {_inr(summary['portfolio_invested_market_value'])} |",
        f"| Portfolio total value | {_inr(summary['portfolio_total_value'])} |",
        "",
        f"Reconciliation: **{'PASS' if integrity['ok'] else 'FAIL'}** — every wallet "
        "balance equals its own ledger sum, every transaction balances, and the whole "
        "ledger sums to zero."
        if integrity["ok"]
        else f"Reconciliation: **FAIL** — {len(integrity['issues'])} issue(s) recorded.",
        "",
        "The external balance plus portfolio cash equals the absolute issuance balance:",
        "",
        f"`{_inr(summary['external_balance_excluding_portfolio_books'])} + "
        f"{_inr(summary['portfolio_cash'])} = {_inr(external_total)}`",
        "",
        "## 2. Eight portfolio books",
        "",
        "| # | Portfolio | Name | Status | Cash | Invested | Total | Change vs initial | "
        "Classification |",
        "|---:|---|---|---|---:|---:|---:|---:|---|",
    ]
    for index, book in enumerate(report["books"], start=1):
        lines.append(
            f"| {index} | `{book['portfolio_id']}` | {book['name']} | {book['status']} | "
            f"{_inr(book['cash_balance'])} | {_inr(book['invested_market_value'])} | "
            f"{_inr(book['portfolio_value'])} | {_inr(book['value_change_vs_initial'])} | "
            f"**{book['classification']['code']}** |"
        )
    lines.extend(
        [
            "",
            "### 2.1 Per-book detail",
            "",
        ]
    )
    for index, book in enumerate(report["books"], start=1):
        classification = book["classification"]
        lines.extend(
            [
                f"#### {index}. {book['name']} (`{book['portfolio_id']}`)",
                "",
                "| Field | Value |",
                "|---|---|",
                f"| Horizon | {book['horizon']} |",
                f"| Status | {book['status']} |",
                f"| Initial capital | {_inr(book['initial_capital'])} |",
                f"| Cash balance | {_inr(book['cash_balance'])} |",
                f"| Invested market value | {_inr(book['invested_market_value'])} |",
                f"| Portfolio value | {_inr(book['portfolio_value'])} |",
                f"| Change vs initial capital | {_inr(book['value_change_vs_initial'])} |",
                f"| Realized P&L | {_inr(book['realized_pnl'])} |",
                f"| Unrealized P&L (position cost basis) | {_inr(book['unrealized_pnl'])} |",
                f"| Book wallet | `{book['wallet_id']}` ({book['wallet_status']}) |",
                f"| Funding wallet | `{book['funding_wallet_id']}` "
                f"(owner `{book['funding_wallet_owner']}`) |",
                f"| Funding wallet balance now | {_inr(book['funding_wallet_balance'])} |",
                f"| Funding history | {book['funding_history_summary']['transactions']} "
                f"transaction(s): {book['funding_history_summary']['by_type']} |",
                "",
                f"**Classification: `{classification['code']}`** "
                f"(evidence: {classification['evidence_level']})",
                "",
                f"- Ownership: **{classification['ownership']}**",
                f"- Purpose: **{classification['purpose']}**",
                f"- Rationale: {classification['rationale']}",
                f"- Proposed classification: "
                f"**{classification['proposed_classification'] or 'UNCLASSIFIED'}**",
                "",
                "Evidence:",
                *[f"- {item}" for item in classification["evidence"]],
                "",
                "Missing evidence:",
                *([f"- {item}" for item in classification["missing_evidence"]] or ["- none"]),
                "",
            ]
        )
        if book["positions"]:
            lines.extend(
                [
                    "Positions:",
                    "",
                    "| Instrument | Quantity | Average cost | Last price | Market value | "
                    "Unrealized | Priced at |",
                    "|---|---:|---:|---:|---:|---:|---|",
                ]
            )
            for position in book["positions"]:
                lines.append(
                    f"| `{position['instrument_id']}` | {position['quantity']} | "
                    f"{_inr(position['average_cost'])} | {_inr(position['last_price'])} | "
                    f"{_inr(position['market_value'])} | {_inr(position['unrealized_pnl'])} | "
                    f"{position['priced_at']} |"
                )
            stale = [
                position
                for position in book["positions"]
                if position["price_is_stale"]
            ]
            if stale:
                lines.append("")
                for position in stale:
                    age = position["price_age_days"]
                    age_text = "no price timestamp" if age is None else f"{age} day(s) old"
                    lines.append(
                        f"Stale mark: `{position['instrument_id']}` uses "
                        f"{_inr(position['last_price'])} priced at "
                        f"{position['priced_at']} ({age_text}); it is disclosed, not "
                        "revalued or sold."
                    )
            lines.append("")
        else:
            lines.extend(["Positions: none recorded.", ""])
        lines.extend(
            [
                f"**Operator decision required:** {book['decision_required']}",
                "",
            ]
        )

    total_cash = sum(
        (_decimal(book["cash_balance"]) for book in report["books"]), Decimal("0.00")
    )
    total_reserved = sum(
        (_decimal(book["reserved_cash"]) for book in report["books"]), Decimal("0.00")
    )
    total_available = sum(
        (_decimal(book["available_cash"]) for book in report["books"]),
        Decimal("0.00"),
    )
    lines.extend(
        [
            "### 2.2 Available vs reserved capital",
            "",
            "| Book | Cash | Reserved (active NM-10 cash) | Available in book | "
            "Verified operator capital? |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for book in report["books"]:
        code = book["classification"]["code"]
        if code == "OPERATOR_PAPER_CAPITAL":
            verified = "YES — paper only"
        elif code == "PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED":
            verified = "NO — authority unconfirmed"
        else:
            verified = "NO — UNCLASSIFIED"
        lines.append(
            f"| {book['name']} (`{book['portfolio_id']}`) | "
            f"{_inr(book['cash_balance'])} | {_inr(book['reserved_cash'])} | "
            f"{_inr(book['available_cash'])} | {verified} |"
        )
    lines.extend(
        [
            f"| **Total** | **{_inr(total_cash)}** | **{_inr(total_reserved)}** | "
            f"**{_inr(total_available)}** | only the Core book |",
            "",
            "Available here means the book's own cash minus active NM-10 cash "
            "reservations. It is usable by that book's paper engine; it is not a "
            "withdrawal, consolidation or pooling entitlement. Only the Core book's "
            "INR 20,000.00 is verified operator paper capital; the other books' cash "
            "stays in its own wallet until the operator decides.",
            "",
            "### 2.3 Proposed per-book allocation (not applied)",
            "",
            "| Book | Proposed disposition | Proposed amount | Applied? |",
            "|---|---|---:|---|",
        ]
    )
    for book in report["books"]:
        proposal = book["proposed_allocation"]
        amount = (
            _inr(proposal["amount"]) if proposal["amount"] is not None else "—"
        )
        lines.append(
            f"| {book['name']} (`{book['portfolio_id']}`) | "
            f"`{proposal['action']}` | {amount} | **No** |"
        )
    lines.extend(
        [
            "",
            "No allocation is executed by this report. The clearing wallet is not a "
            "portfolio and is not allocated to any book; its proposed disposition is "
            "`KEEP_AS_SYSTEM_LIQUIDITY`. The six acceptance wallets are proposed as "
            "`NO_ALLOCATION_UNTIL_CLASSIFIED`.",
            "",
            "## 3. Funding, clearing and acceptance wallets",
            "",
            "| Wallet | Owner | Label | Balance | Transactions | Classification |",
            "|---|---|---|---:|---:|---|",
        ]
    )
    for wallet in report["wallets"]:
        lines.append(
            f"| `{wallet['wallet_id']}` | {wallet['owner']} | {wallet['label']} | "
            f"{_inr(wallet['balance'])} | {wallet['transaction_count']} | "
            f"**{wallet['classification']['code']}** |"
        )
    lines.extend(
        [
            "",
            "The clearing wallet's only deposit is recorded as **NM-10 paper "
            "market-maker liquidity**. It is simulated fill liquidity, not trader cash. "
            "The six `acceptance` wallets each received an INR 50,000 deposit with no "
            "description, reference or idempotency key, funded one INR 20,000 book, and "
            "retain INR 30,000. Their ownership and purpose are not established by the "
            "records.",
            "",
            "## 4. Amounts that are not approved for allocation",
            "",
            "| Code | Amount | Why it is not spendable |",
            "|---|---:|---|",
        ]
    )
    for row in report["unclassified_amounts"]:
        lines.append(
            f"| `{row['code']}` | {_inr(row['amount'])} | {row['reason']} |"
        )
    lines.extend(
        [
            "",
            "These rows are deliberately not summed into one 'available cash' number: "
            "they are different kinds of unresolved money, and adding them would imply "
            "an entitlement the records do not support.",
            "",
            "## 5. Operator decision sheet",
            "",
            "Every row starts **unapproved**. Enter the decision, approver, date and "
            "allocation (where applicable) in the operator's own change record; do not "
            "edit this generated sheet to look approved.",
            "",
            "| Ref | Item | Amount | Status | Decision required | Blocking? | "
            "Operator decision / approver / date |",
            "|---|---|---:|---|---|---|---|",
        ]
    )
    for decision in report["operator_decisions"]:
        options = " / ".join(f"`{option}`" for option in decision["options"])
        lines.append(
            f"| `{decision['reference']}` | {decision['item']} | "
            f"{_inr(decision['amount'])} | {decision['status']} | "
            f"{decision['required_action']} Options: {options} | "
            f"{'BLOCKING' if decision['blocking'] else 'not blocking'} | "
            "________________ |"
        )
    lines.extend(
        [
            "",
            "## 6. Confirmation requirements",
            "",
            *[
                f"{index}. {requirement}"
                for index, requirement in enumerate(
                    report["confirmation_requirements"], start=1
                )
            ],
            "",
            "## 7. What this report does not authorise",
            "",
            *[f"- {item}" for item in report["not_authorised"]],
            "",
            "Consolidation remains **BLOCKED** until the operator explicitly approves "
            "the classifications and per-book allocations. A general 'clean up the "
            "wallets' instruction is not a per-book allocation.",
            "",
            "## 8. Reproducibility",
            "",
            "```bash",
            "PYTHONPATH=src python scripts/wallet_classification_report.py \\",
            "  --store .runtime/nvm-final/data/novamarket.sqlite3 \\",
            "  --json-out docs/evidence/novamarket_wallet/classification/"
            "wallet-classification.json \\",
            "  --markdown-out docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md",
            "```",
            "",
            "The tool opens the store with `mode=ro` and `PRAGMA query_only=ON`; it "
            "contains no write statement. Machine-readable evidence is the JSON file "
            "named above.",
            "",
            "## 9. Operator sign-off",
            "",
            "| Field | Value |",
            "|---|---|",
            "| Operator name | ____________________ |",
            "| Role | ____________________ |",
            "| Date and time | ____________________ |",
            "| Scope approved | ____________________ |",
            "| Authorization reference | ____________________ |",
            "| Per-book allocation attached | Yes / No |",
            "",
            "Signed approval is required before any paper cash is transferred, any book "
            "is archived, or any wallet is re-pointed.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--markdown-out", type=Path, default=None)
    parser.add_argument(
        "--now",
        default="",
        help="generation instant (ISO-8601, timezone-aware); defaults to the real clock",
    )
    args = parser.parse_args(argv)

    generated_at = datetime.fromisoformat(args.now) if args.now else datetime.now(UTC)
    if generated_at.tzinfo is None:
        print("--now must be timezone-aware", file=sys.stderr)
        return 2

    try:
        connection = _read_only_connection(args.store)
    except (OSError, sqlite3.Error) as exc:
        print(f"cannot open the wallet store read-only: {exc}", file=sys.stderr)
        return 2

    try:
        report = _build_report(connection, args.store, generated_at)
    except (ValueError, sqlite3.Error) as exc:
        print(f"cannot build the classification report: {exc}", file=sys.stderr)
        return 2
    finally:
        connection.close()

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    if args.markdown_out is not None:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(_markdown(report), encoding="utf-8")

    integrity = report["integrity"]
    print(
        json.dumps(
            {
                "generated_at": report["generated_at"],
                "books": len(report["books"]),
                "wallets": report["summary"]["wallets_total"],
                "ledger_sum": report["summary"]["ledger_sum"],
                "integrity_ok": integrity["ok"],
                "integrity_issues": len(integrity["issues"]),
                "unclassified_amounts": [
                    row["code"] for row in report["unclassified_amounts"]
                ],
                "operator_decisions": len(report["operator_decisions"]),
            },
            indent=2,
        )
    )
    return 0 if integrity["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

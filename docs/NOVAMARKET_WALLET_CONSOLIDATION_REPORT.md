# NovaMarket Unified Wallet — Inventory, Reconciliation and Migration Plan

Status: **COPY-VERIFIED CANONICAL ACCOUNT MAPPING — LIVE CASH CONSOLIDATION BLOCKED**  
Store inspected read-only: `data/novamarket.sqlite3`  
Audit timestamp: 2026-12-02T08:41:17Z  
Copy-migration verification: 2026-12-04 and final rerun 2026-12-05 (see §10 and §12); live store untouched.

## 1. Executive finding

NovaMarket currently has **18 wallets** and a correct double-entry ledger, but no
single user-facing account. Every wallet's stored balance equals the sum of its
ledger entries, so the problem is **fragmentation**, not missing or invented
ledger money.

The 18 wallet balances net to **₹0.00** because the issuance wallet carries the
negative contra-balance. Positive wallet balances total **₹1,000,320,000.00**,
exactly offset by `wal_issuance_inr` at **−₹1,000,320,000.00**. This is an
important safety fact: consolidating by simply summing positive balances would
move the entire paper issuance into one wallet and silently legitimise every
test allocation.

No balances, wallets or ledger entries were changed in the original audit. A
later copy-only migration (§10) mapped the account structure without moving any
ledger money; the live store was not opened for writes. Cash consolidation
remains blocked because the portfolio engine reads each portfolio's own wallet
balance, so pooling those balances would double-count cash across books.

## 2. Wallet inventory

| Wallet | Owner | System | Balance (INR) | Ledger entries | Ledger sum (INR) | Reconciled |
|---|---|---:|---:|---:|---:|---|
| `pfw_31198029410129e5f227` | portfolio | 0 | 17,998.32 | 3 | 17,998.32 | yes |
| `pfw_62653c668cad904846d4` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_769a851683bb48ff494a` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_bb52b018cfa98070a8f0` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_ccc0cebaba1a2a1b0d24` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_dfd5930e0cf2f0b3d67b` | portfolio | 0 | 1,000,000.00 | 1 | 1,000,000.00 | yes |
| `pfw_ea97744c11f62f833a27` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_f31d9ae6928598ab66ac` | portfolio | 0 | 20,000.00 | 1 | 20,000.00 | yes |
| `pfw_market_clearing` | novamarket | 0 | 999,002,001.68 | 4 | 999,002,001.68 | yes |
| `wal_022b4ec8aebf402eb742bf4a0e6b47d1` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_0447b334284940a687d55c648a50558d` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_15d1d2853912415e8a5e39bba20df343` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_4db07d4302274b4ab900c171f510b249` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_9a256f18df114217a40f5276689d3ec8` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_eee2cedadbdf4bc4965e3e92fa98aef6` | acceptance | 0 | 30,000.00 | 2 | 30,000.00 | yes |
| `wal_83b4040b2bd24bb3a1d4540cfc2e09fa` | acceptance-reversal | 0 | 0.00 | 2 | 0.00 | yes |
| `wal_fe93d738a8ee479c8dd28052f8f1509a` | operator | 0 | 0.00 | 3 | 0.00 | yes |
| `wal_issuance_inr` | issuance | 1 | −1,000,320,000.00 | 11 | −1,000,320,000.00 | yes |

Totals:

| Cohort | Wallets | Balance (INR) |
|---|---:|---:|
| All wallets | 18 | 0.00 |
| Positive balances | 15 | 1,000,320,000.00 |
| System issuance | 1 | −1,000,320,000.00 |
| Portfolio books | 8 | 1,137,998.32 |
| Acceptance cohorts | 7 | 180,000.00 |
| Operator | 1 | 0.00 |
| Clearing | 1 | 999,002,001.68 |

Ledger controls:

- `wallet_transactions`: 21 rows.
- `ledger_entries`: 42 rows.
- Every wallet: `balance_paise = SUM(ledger_entries.signed_amount_paise)`.
- Ledger-wide signed sum: **0 paise** (balanced double entry).
- Every transaction has two entries (`entry_count = 2`).

## 3. Why the current UI is fragmented

`web/src/pages/Records.tsx` renders a wallet chooser and a "New wallet" action.
The chooser includes operator, system issuance, clearing, acceptance and
portfolio wallets. This mirrors the store rather than a user account.

The portfolio service creates a separate `pfw_*` wallet for each portfolio and
funds it from another wallet. That is a valid **accounting attribution** model,
but it conflicts with the product requirement of one wallet.

## 4. Canonical target architecture

### One account

- One canonical **user cash account** with a stable id and currency INR.
- One authoritative UI balance: `available` and `reserved` (reserved shown
  separately), plus `total = available + reserved`.
- `total` is the sum of settled cash and reservations, not a sum of unrelated
  wallets.

### One ledger, many dimensions

Keep `ledger_entries` as the only money ledger. Portfolio, exchange, strategy
and P&L remain **dimensions/references** on entries and positions, never
separate wallets.

Required entry identity (already largely present):

- immutable `entry_id`, `transaction_id`, `wallet_id`
- `entry_type`, `direction`, signed amount, currency
- `created_at`, `reference`, `description`
- `balance_after_paise`, `sequence`
- `idempotency_key` on the transaction
- reversal link (`reverses_transaction_id`)
- portfolio/strategy/exchange reference (add where absent)

### Controls

- Atomic transaction writes; duplicate idempotency key credits once.
- No negative available balance unless an existing documented rule explicitly
  permits it (the issuance contra-account is system-only).
- Reversals add entries; posted history is never edited.
- All reads go through the canonical wallet service.
- NovaCoin remains pegged at ₹1; all values remain INR.

## 5. Classification before migration

The current store cannot be migrated by arithmetic alone. Each cohort needs an
operator decision:

| Cohort | Amount | Recommended classification | Reason |
|---|---:|---|---|
| Operator `wal_fe93…` | 0.00 | Canonical account seed | Only wallet owned by `operator`. |
| Clearing `pfw_market_clearing` | 999,002,001.68 | **Hold / quarantine** | Paper clearing balance; likely test issuance, not personal cash. |
| Portfolio books (8) | 1,137,998.32 | Migrate with positions, preserve attribution | Real paper allocations if the portfolios are accepted. |
| Acceptance wallets (6) | 180,000.00 | **Quarantine / archive** | Named acceptance; repeated test runs. Do not count as user funds. |
| Reversal wallet | 0.00 | Retain as audit evidence | Zero balance, reversal history. |
| Issuance | −1,000,320,000.00 | Keep as system contra-account | Must not become a user wallet; preserves double entry. |

Two honest opening-balance scenarios exist:

1. **Strict operator-only opening:** ₹0.00. Correct if all acceptance/clearing
   balances are test artifacts and the operator has not deposited real paper
   capital.
2. **Accepted paper books opening:** ₹1,137,998.32 (portfolio books) with
   attribution retained, if the operator confirms those books are real accepted
   simulations and wants them consolidated.

Neither scenario is safe to choose automatically. The difference is over ₹1.1
million in paper capital and changes every portfolio's available cash.

## 6. Cash-consolidation design (not executed)

> The copy run in §10 implements the account mapping only. Steps 5–8 below
> describe moving ledger money and re-pointing portfolios; they are deliberately
> **not executed** because the portfolio engine would double-count a pooled cash
> balance.

1. **Freeze writes** through the existing service/lease mechanism; do not stop
   the host by killing a process.
2. **Back up** the SQLite database with the SQLite backup API and verify the
   backup opens read-only and contains the same table counts/checksums.
3. **Snapshot** all wallets, transactions and ledger entries; store a manifest
   with row counts and SHA-256 digests.
4. **Create** the canonical wallet id (for example the existing operator
   wallet id) and record its opening balance from the chosen scenario.
5. **Post one transfer transaction per source wallet** to the canonical wallet,
   with `reference` naming the source wallet and purpose. Never edit historical
   entries. Leave system issuance untouched.
6. **Zero** legacy wallet balances only through posted transfers; retain the
   wallet rows and all entries. Mark them `status='archived'` only after
   verification.
7. **Re-point** portfolios to the canonical account as their funding source.
   Keep portfolio attribution fields; do not delete portfolios or positions.
8. **Reconcile:** opening canonical balance + credits − debits = closing;
   ledger-wide sum remains zero; every archived wallet balance is zero; no
   transaction has an unbalanced entry set.
9. **Verify UI:** one available balance, one reserved balance, one ledger;
   legacy wallets visible only under an audit view.
10. **Rollback:** restore the verified backup and remove the new canonical
    transfers if any control fails. Rollback is acceptable only before real
    operator activity resumes.

## 7. Dry-run result

The read-only dry run established:

- All 18 wallets reconcile exactly to their ledger entries.
- The ledger is balanced at zero.
- Positive balances exactly offset the issuance contra-account.
- Migrating all positive balances would produce a canonical opening balance of
  ₹1,000,320,000.00, of which ₹999,002,001.68 is clearing and ₹180,000.00 is
  acceptance money. That is **not** an acceptable automatic outcome.
- Migrating only operator + accepted portfolio books would produce ₹1,137,998.32,
  but requires the operator to confirm the books are accepted.

No write, transfer, archive, deletion or schema change was performed.

## 8. Required operator decisions

Before any **live cash-consolidation** migration (the account mapping in §10 is
already copy-verified):

1. Which cohort is real user paper capital?
2. Should clearing and acceptance balances be quarantined or written off as test
   artifacts?
3. Should portfolio books remain as attribution dimensions under one wallet?
4. Approve the exact opening balance and the backup/rollback window.

Until these are answered, live cash consolidation and the canonical-only UI
remain **BLOCKED**; the app must not claim that the live store already has one
unified spendable wallet.

## 9. Test evidence

- `python -m pytest tests/test_novamarket_wallet.py tests/test_novamarket_wallet_migration.py -q`
  → **83 passed, 22 subtests passed** in 43.11s.
- The dedicated migration suite is **7 passed** in 1.66s; it covers apply,
  idempotent refusal, exact rollback, both policies, canonical-wallet creation,
  an unreconciled-ledger refusal, and the live-data-directory guard.
- `ruff check` and `mypy` are clean for the migration module, CLI and tests.
- Ledger reconciliation was computed read-only against
  `data/novamarket.sqlite3` and again against the copy before/after §10.

## 10. Copy migration verification — 2026-12-04

The live store was snapshotted through SQLite's read-only backup API into
`.runtime/wallet-migration-verify/live-snapshot.sqlite3`. The source file was
not opened for writes. Its size, mtime and WAL size were identical at snapshot
time and after the copy apply/rollback:

| Source control | Value |
|---|---:|
| `data/novamarket.sqlite3` size | 101,613,568 bytes |
| mtime (ns) | 1,796,220,993,937,084,400 |
| WAL size | 6,077,032 bytes |

### What was applied

The migration establishes the operator wallet
`wal_fe93d738a8ee479c8dd28052f8f1509a` as the canonical cash account and adds:

- `wallet_canonical_links` — one role per wallet (`canonical`, `quarantine` or
  `system`) with the canonical account id and migration id.
- `wallet_canonical_account` — a read-only projection with canonical,
  quarantine, system and total paise columns.
- Four `wallet_meta` keys recording the canonical wallet, migration id, policy
  and application timestamp.

The copy used the `portfolio_books` policy **as an explicit verification
assumption** that operator cash plus the eight active paper books are the user
cohort. The `operator_only` policy is also implemented and tested; it leaves
portfolio balances quarantined. No live classification is implied.

Command:

```text
PYTHONPATH=src python scripts/canonical_wallet_migration.py \
  --database .runtime/wallet-migration-verify/live-snapshot.sqlite3 \
  --apply --policy portfolio_books
```

### Reconciliation before and after

| Control | Before | After mapping |
|---|---:|---:|
| Wallets | 18 | 18 |
| Wallet transactions | 21 | 21 |
| Ledger entries | 42 | 42 |
| Ledger sum | ₹0.00 | ₹0.00 |
| Unbalanced transactions | 0 | 0 |
| Stored-balance mismatches | 0 | 0 |
| Canonical wallet stored balance | ₹0.00 | ₹0.00 |
| Canonical account projection | ₹1,137,998.32 | ₹1,137,998.32 |
| Quarantined balances | ₹999,182,001.68 | ₹999,182,001.68 |
| Issuance / system contra-balance | −₹1,000,320,000.00 | −₹1,000,320,000.00 |
| Canonical / quarantine / system wallets | — | 9 / 8 / 1 |
| Portfolio wallet ids | 8 × `pfw_*` | unchanged, 0 on canonical |

Every wallet's balance and every ledger row is byte-for-byte unchanged by the
mapping. The canonical projection is ₹1,137,998.32: the operator wallet plus
the eight portfolio books. The ₹999,182,001.68 of clearing and acceptance money
is explicitly quarantined, and the system issuance balance remains the contra
side. No test money was moved into the canonical account.

### Reversibility

The apply wrote `live-snapshot.pre-canonical.sqlite3` through the SQLite backup
API before opening a write transaction. The rollback command restored it:

```text
PYTHONPATH=src python scripts/canonical_wallet_migration.py \
  --database .runtime/wallet-migration-verify/live-snapshot.sqlite3 --rollback
```

| Rollback control | Result |
|---|---|
| Pre-migration logical digest | `099208ea6afc415bd96fe9dbe8afa09e93a5bd3371f587833caae4ce461f8dc2` |
| Post-rollback logical digest | identical |
| `wallet_canonical_links` / view / meta after rollback | absent |
| Wallet / transaction / entry counts after rollback | 18 / 21 / 42 |
| Ledger sum after rollback | ₹0.00 |

The sidecar `live-snapshot.sqlite3.canonical-migration.json` preserved the
before/after manifests, backup path and both digests during the run. The
migrated copy was verified with `--verify` before rollback; the result was
`ok: true` with no issues. Machine-readable evidence is retained in
`.runtime/wallet-migration-verify/before.json`, `apply.json`,
`verify-applied.json`, `rollback.json` and `verify-rolled-back.json`; the final
`--verify` after rollback also returned `ok: true`, status `rolled_back`, with
18/21/42 and ledger ₹0.00. The 100 MB SQLite snapshot and its backups were
removed after the evidence was captured; `inspect_snapshot.py` recreates the
read-only snapshot if the run needs to be repeated.

### Why cash was not moved

`PortfolioEngine._wallet_balance` reads `portfolios.wallet_id` as that book's
cash. Re-pointing the eight books at one pooled wallet would make every book
value the whole canonical balance, and a close/withdraw would drain the shared
account. The safe migration is therefore an account mapping: it preserves the
ledger, the portfolio sub-ledgers and every existing wallet address. A later
cash-consolidation migration needs per-portfolio cash allocation (and a UI/API
change) before it can be applied to the live store.

## 11. Remaining live work

1. Operator confirms whether the eight portfolio books are accepted paper
   capital and whether clearing/acceptance balances are test artifacts.
2. Add per-portfolio cash allocation before pooling cash into the canonical
   account; otherwise portfolio valuations would double-count the pool.
3. Wire the canonical account into the wallet UI and manual-trading path; the
   current UI still lists the legacy wallets.
4. Only then run the same apply/verify/rollback sequence against an approved
   live backup, with a write freeze and a fresh reconciliation.

## 12. Final acceptance rerun — 2026-12-05

- Isolated store reconciliation: **18 wallets, 21 transactions, 42 entries**;
  every wallet balance equals its own ledger sum; every transaction balances;
  ledger-wide signed sum **₹0.00**; duplicate fill ids **0**. The API returned
  `/market/wallet/reconcile` `ok:true`.
- Portfolio valuation: cash ₹1,137,998.32 + invested ₹2,000.90 = total
  ₹1,139,999.22; one stale position is disclosed, not repriced.
- Fresh copies were migrated under both policies and each verified and rolled
  back to the exact pre-migration digest:

| Policy | Canonical | Quarantine | System | Verify |
|---|---:|---:|---:|---|
| `portfolio_books` | ₹1,137,998.32 (9 wallets) | ₹999,182,001.68 (8) | −₹1,000,320,000.00 (1) | ok, no issues |
| `operator_only` | ₹0.00 (1) | ₹1,000,320,000.00 (16) | −₹1,000,320,000.00 (1) | ok, no issues |

- The verify-policy defect is fixed: `--verify` reads the applied manifest's
  policy, not a default. Regression added to the migration suite; full wallet
  tests **83 passed, 22 subtests**; mypy and ruff clean on the module/CLI/tests.
- Disclosure: the dashboard now labels the sum of non-system wallets as
  **unconsolidated**, and the wallet page states this is an inventory, not one
  spendable account. No financial record was edited to make the label true.
- **Live cash consolidation remains BLOCKED** on the operator decision in §11.
  No classification, transfer, archive or balance edit was performed.

## 13. Operator classification decision sheet — 2026-12-05

The non-mutating classifier `scripts/wallet_classification_report.py` prepared
the evidence-backed decision sheet:

- `docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md` — 16 decision rows.
- `docs/evidence/novamarket_wallet/classification/wallet-classification.json` —
  exact balances, transaction/ledger references and decision fields.

Verified: the Core short-term book (₹20,000) is operator paper capital; the six
`Acceptance book` books (₹117,998.32 cash), their six funding-wallet residuals
(₹180,000.00), the ₹1,000,000 clearing-to-Swing allocation (authority
unconfirmed) and the stale ₹2,000.90 `XNSE:ACCEPT` position are **UNCLASSIFIED**.
Clearing (₹999,002,001.68) is documented system-only paper liquidity. None of
the unclassified amounts is presented as spendable, and no allocation is
applied.

**Consolidation remains BLOCKED** until the operator approves each row. The
classifier opened the store read-only (`mode=ro`, `PRAGMA query_only=ON`); the
wallet/transaction/ledger counts and zero ledger sum were unchanged.

Evidence: `docs/evidence/novamarket_wallet/reconciliation.json`,
`migration-verification.json` and `classification/wallet-classification.json`.

## 14. Implemented single-wallet funding policy — 2026-12-09

**Status: IMPLEMENTED AND LIVE-VERIFIED FOR REFUSAL PATHS; CONSOLIDATION STILL
BLOCKED.** The live store now presents one primary operator wallet and keeps
the portfolio books as accounting records. The six acceptance books and their
six funding wallets remain in the store but are excluded from normal funding
and normal operator totals.

- `purpose=funding` returns only active `primary_operator` or `user` wallets.
  The live result is one wallet, `wal_fe93d738a8ee479c8dd28052f8f1509a`, with
  ₹0.00.
- `purpose=operator` includes primary, user, portfolio and clearing records and
  excludes acceptance, service and system accounts.
- Portfolio creation validates the selected wallet's own balance before it
  creates the book wallet. It rejects insufficient funds and ineligible
  sources; a failed request leaves no wallet or portfolio behind.
- A second primary operator wallet is rejected. The existing historical orphan
  `pfw_ea1d3e0018166d579b38` is preserved, not deleted.
- The consolidated page reports current book value, not the sum of initial
  capital. Operator capital is ₹20,000 (primary cash plus operator-funded book
  value), clearing-funded paper capital is ₹10,00,000, and total paper capital
  is ₹10,20,000. The earlier ₹10,40,000 figure double-counted the ₹20,000
  Core→long-term internal transfer.
- `portfolios_list` now adds `funding_role` and `is_test` from the persisted
  funding-wallet role. The six acceptance books are excluded from the normal
  workspace summary and normal portfolio lists; the raw API keeps them with
  `is_test=true` for diagnostics.
- Live refusals returned `422` for ₹1 from the ₹0 primary wallet and for a
  portfolio-book source. No financial record changed.

No merge, delete, transfer, re-point or migration was performed. The decision
rows in §13 still require explicit operator approval. The 2026-12-10 session
remains pending; see
[WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md](WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md).

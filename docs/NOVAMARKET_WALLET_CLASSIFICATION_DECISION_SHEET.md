# NovaCoin wallet classification and operator decision sheet

Generated: **2026-12-05T12:29:16.240153+00:00**  
Store (read-only): `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl\novamarket\.runtime\nvm-final\data\novamarket.sqlite3`  
Mode: **simulated paper ledger** (1 NC = INR 1); no real money and no broker.

> This is a decision sheet, not an allocation. No balance was moved, no portfolio was archived or re-pointed, and no row was written. Amounts marked **UNCLASSIFIED** must not be treated as spendable capital.

## 1. Verified ledger facts

| Fact | Value |
|---|---:|
| Wallets (including issuance) | 18 |
| System wallets | 1 |
| Non-system wallets | 17 |
| Portfolio books | 8 |
| Wallet transactions | 21 |
| Ledger entries | 42 |
| Ledger-wide signed sum | INR 0.00 |
| System issuance balance | INR -1000320000.00 |
| All non-system wallets | INR 1000320000.00 |
| Portfolio book cash | INR 1137998.32 |
| External balance (excluding portfolio books) | INR 999182001.68 |
| Invested market value | INR 2000.90 |
| Portfolio total value | INR 1139999.22 |

Reconciliation: **PASS** — every wallet balance equals its own ledger sum, every transaction balances, and the whole ledger sums to zero.

The external balance plus portfolio cash equals the absolute issuance balance:

`INR 999182001.68 + INR 1137998.32 = INR 1000320000.00`

## 2. Eight portfolio books

| # | Portfolio | Name | Status | Cash | Invested | Total | Change vs initial | Classification |
|---:|---|---|---|---:|---:|---:|---:|---|
| 1 | `pf_769a851683bb48ff494a` | Core short-term book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **OPERATOR_PAPER_CAPITAL** |
| 2 | `pf_ea97744c11f62f833a27` | Acceptance book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 3 | `pf_f31d9ae6928598ab66ac` | Acceptance book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 4 | `pf_ccc0cebaba1a2a1b0d24` | Acceptance book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 5 | `pf_bb52b018cfa98070a8f0` | Acceptance book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 6 | `pf_62653c668cad904846d4` | Acceptance book | active | INR 20000.00 | INR 0.00 | INR 20000.00 | INR 0.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 7 | `pf_31198029410129e5f227` | Acceptance book | active | INR 17998.32 | INR 2000.90 | INR 19999.22 | INR -0.78 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 8 | `pf_dfd5930e0cf2f0b3d67b` | Swing | active | INR 1000000.00 | INR 0.00 | INR 1000000.00 | INR 0.00 | **PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED** |

### 2.1 Per-book detail

#### 1. Core short-term book (`pf_769a851683bb48ff494a`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_769a851683bb48ff494a` (active) |
| Funding wallet | `wal_fe93d738a8ee479c8dd28052f8f1509a` (owner `operator`) |
| Funding wallet balance now | INR 0.00 |
| Funding history | 3 transaction(s): {'deposit': 1, 'transfer': 1, 'withdrawal': 1} |

**Classification: `OPERATOR_PAPER_CAPITAL`** (evidence: verified_origin)

- Ownership: **operator (recorded wallet owner)**
- Purpose: **short-term simulated paper book**
- Rationale: The funding wallet is owned by 'operator', its deposit is described as coming from the standalone NovaMarket desk, and the unfunded remainder was withdrawn back to that wallet.  The book is still simulated paper capital, not real cash.
- Proposed classification: **OPERATOR_PAPER_CAPITAL**

Evidence:
- funding wallet owner: 'operator'
- funding wallet history includes the desk deposit, the book funding and the residual withdrawal
- initial capital: INR 20000.00

Missing evidence:
- operator confirmation that this paper book should be retained
- per-book cash allocation if cash is ever pooled

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 2. Acceptance book (`pf_ea97744c11f62f833a27`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_ea97744c11f62f833a27` (active) |
| Funding wallet | `wal_9a256f18df114217a40f5276689d3ec8` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:11:48.682037+00:00
- funding transaction: txn_ccac538dabba470a9226cc681d0b6a8a (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 3. Acceptance book (`pf_f31d9ae6928598ab66ac`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_f31d9ae6928598ab66ac` (active) |
| Funding wallet | `wal_0447b334284940a687d55c648a50558d` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:14:52.091929+00:00
- funding transaction: txn_1c27d6f47a124365916b7fb8eaf2802b (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 4. Acceptance book (`pf_ccc0cebaba1a2a1b0d24`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_ccc0cebaba1a2a1b0d24` (active) |
| Funding wallet | `wal_022b4ec8aebf402eb742bf4a0e6b47d1` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:16:02.474797+00:00
- funding transaction: txn_2db934dc30924bd6ba7136b1a1f61629 (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 5. Acceptance book (`pf_bb52b018cfa98070a8f0`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_bb52b018cfa98070a8f0` (active) |
| Funding wallet | `wal_4db07d4302274b4ab900c171f510b249` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:18:48.584451+00:00
- funding transaction: txn_785bb41c516342b4adc361d18be9e0ee (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 6. Acceptance book (`pf_62653c668cad904846d4`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 20000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 20000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_62653c668cad904846d4` (active) |
| Funding wallet | `wal_15d1d2853912415e8a5e39bba20df343` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:20:58.376522+00:00
- funding transaction: txn_ff0d06d9d0ce4d51a65830dc12e06240 (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 7. Acceptance book (`pf_31198029410129e5f227`)

| Field | Value |
|---|---|
| Horizon | short_term |
| Status | active |
| Initial capital | INR 20000.00 |
| Cash balance | INR 17998.32 |
| Invested market value | INR 2000.90 |
| Portfolio value | INR 19999.22 |
| Change vs initial capital | INR -0.78 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR -0.75 |
| Book wallet | `pfw_31198029410129e5f227` (active) |
| Funding wallet | `wal_eee2cedadbdf4bc4965e3e92fa98aef6` (owner `acceptance`) |
| Funding wallet balance now | INR 30000.00 |
| Funding history | 2 transaction(s): {'deposit': 1, 'transfer': 1} |

**Classification: `ACCEPTANCE_FIXTURE_UNCLASSIFIED`** (evidence: inferred)

- Ownership: **UNCLASSIFIED**
- Purpose: **acceptance test fixture (inferred; not approved)**
- Rationale: The book is named 'Acceptance book', its funding wallet is owned by 'acceptance', and it was created in a rapid sequence on 2026-11-04. The records do not contain an operator approval or an external source for the funding deposit, so neither ownership nor purpose is established.
- Proposed classification: **UNCLASSIFIED**

Evidence:
- portfolio name: 'Acceptance book'
- funding wallet owner: 'acceptance'
- created_at: 2026-11-04T20:22:39.413802+00:00
- funding transaction: txn_66922dd401d84954901203cfdb9f2373 (fund Acceptance book)

Missing evidence:
- operator statement that this book is a test artifact
- source and ownership of the original funding deposit
- disposition instruction for the residual funding-wallet balance

Positions:

| Instrument | Quantity | Average cost | Last price | Market value | Unrealized | Priced at |
|---|---:|---:|---:|---:|---:|---|
| `XNSE:ACCEPT` | 14.9589 | INR 133.81 | INR 133.76 | INR 2000.90 | INR -0.75 | 2026-11-20T09:04:00+00:00 |

Stale mark: `XNSE:ACCEPT` uses INR 133.76 priced at 2026-11-20T09:04:00+00:00 (15 day(s) old); it is disclosed, not revalued or sold.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

#### 8. Swing (`pf_dfd5930e0cf2f0b3d67b`)

| Field | Value |
|---|---|
| Horizon | medium_term |
| Status | active |
| Initial capital | INR 1000000.00 |
| Cash balance | INR 1000000.00 |
| Invested market value | INR 0.00 |
| Portfolio value | INR 1000000.00 |
| Change vs initial capital | INR 0.00 |
| Realized P&L | INR 0.00 |
| Unrealized P&L (position cost basis) | INR 0.00 |
| Book wallet | `pfw_dfd5930e0cf2f0b3d67b` (active) |
| Funding wallet | `pfw_market_clearing` (owner `novamarket`) |
| Funding wallet balance now | INR 999002001.68 |
| Funding history | 4 transaction(s): {'deposit': 1, 'transfer': 3} |

**Classification: `PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED`** (evidence: verified_transfer_authority_unconfirmed)

- Ownership: **UNCLASSIFIED**
- Purpose: **medium-term simulated paper book (recorded name and horizon)**
- Rationale: The funding transfer from 'paper execution clearing' is recorded with the portfolio reference and description, but no operator approval for allocating this amount to the book exists.  The transfer is a fact; the authority and beneficial ownership are not.
- Proposed classification: **PAPER_BOOK_ALLOCATION_PENDING_APPROVAL**

Evidence:
- funding wallet label: 'Paper execution clearing'
- funding transaction: txn_479c6ba8382a4c6bb71666a612daa9ec
- initial capital: INR 1000000.00

Missing evidence:
- operator approval of the clearing-to-book allocation
- confirmation that the book is a permanent paper book
- per-book allocation if clearing cash is ever pooled

Positions: none recorded.

**Operator decision required:** Confirm whether this book is retained, archived, or reallocated. No allocation is applied by this report.

### 2.2 Available vs reserved capital

| Book | Cash | Reserved (active NM-10 cash) | Available in book | Verified operator capital? |
|---|---:|---:|---:|---|
| Core short-term book (`pf_769a851683bb48ff494a`) | INR 20000.00 | INR 0.00 | INR 20000.00 | YES — paper only |
| Acceptance book (`pf_ea97744c11f62f833a27`) | INR 20000.00 | INR 0.00 | INR 20000.00 | NO — UNCLASSIFIED |
| Acceptance book (`pf_f31d9ae6928598ab66ac`) | INR 20000.00 | INR 0.00 | INR 20000.00 | NO — UNCLASSIFIED |
| Acceptance book (`pf_ccc0cebaba1a2a1b0d24`) | INR 20000.00 | INR 0.00 | INR 20000.00 | NO — UNCLASSIFIED |
| Acceptance book (`pf_bb52b018cfa98070a8f0`) | INR 20000.00 | INR 0.00 | INR 20000.00 | NO — UNCLASSIFIED |
| Acceptance book (`pf_62653c668cad904846d4`) | INR 20000.00 | INR 0.00 | INR 20000.00 | NO — UNCLASSIFIED |
| Acceptance book (`pf_31198029410129e5f227`) | INR 17998.32 | INR 0.00 | INR 17998.32 | NO — UNCLASSIFIED |
| Swing (`pf_dfd5930e0cf2f0b3d67b`) | INR 1000000.00 | INR 0.00 | INR 1000000.00 | NO — authority unconfirmed |
| **Total** | **INR 1137998.32** | **INR 0.00** | **INR 1137998.32** | only the Core book |

Available here means the book's own cash minus active NM-10 cash reservations. It is usable by that book's paper engine; it is not a withdrawal, consolidation or pooling entitlement. Only the Core book's INR 20,000.00 is verified operator paper capital; the other books' cash stays in its own wallet until the operator decides.

### 2.3 Proposed per-book allocation (not applied)

| Book | Proposed disposition | Proposed amount | Applied? |
|---|---|---:|---|
| Core short-term book (`pf_769a851683bb48ff494a`) | `RETAIN_IN_CURRENT_BOOK` | INR 20000.00 | **No** |
| Acceptance book (`pf_ea97744c11f62f833a27`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Acceptance book (`pf_f31d9ae6928598ab66ac`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Acceptance book (`pf_ccc0cebaba1a2a1b0d24`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Acceptance book (`pf_bb52b018cfa98070a8f0`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Acceptance book (`pf_62653c668cad904846d4`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Acceptance book (`pf_31198029410129e5f227`) | `NO_ALLOCATION_UNTIL_CLASSIFIED` | — | **No** |
| Swing (`pf_dfd5930e0cf2f0b3d67b`) | `HOLD_IN_CURRENT_BOOK_PENDING_AUTHORITY` | — | **No** |

No allocation is executed by this report. The clearing wallet is not a portfolio and is not allocated to any book; its proposed disposition is `KEEP_AS_SYSTEM_LIQUIDITY`. The six acceptance wallets are proposed as `NO_ALLOCATION_UNTIL_CLASSIFIED`.

## 3. Funding, clearing and acceptance wallets

| Wallet | Owner | Label | Balance | Transactions | Classification |
|---|---|---|---:|---:|---|
| `pfw_31198029410129e5f227` | novamarket:portfolio | Acceptance book (short_term) | INR 17998.32 | 3 | **PORTFOLIO_BOOK_CASH** |
| `pfw_62653c668cad904846d4` | novamarket:portfolio | Acceptance book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_769a851683bb48ff494a` | novamarket:portfolio | Core short-term book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_bb52b018cfa98070a8f0` | novamarket:portfolio | Acceptance book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_ccc0cebaba1a2a1b0d24` | novamarket:portfolio | Acceptance book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_dfd5930e0cf2f0b3d67b` | novamarket:portfolio | Swing (medium_term) | INR 1000000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_ea97744c11f62f833a27` | novamarket:portfolio | Acceptance book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_f31d9ae6928598ab66ac` | novamarket:portfolio | Acceptance book (short_term) | INR 20000.00 | 1 | **PORTFOLIO_BOOK_CASH** |
| `pfw_market_clearing` | novamarket | Paper execution clearing | INR 999002001.68 | 4 | **SYSTEM_PAPER_LIQUIDITY** |
| `wal_022b4ec8aebf402eb742bf4a0e6b47d1` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_0447b334284940a687d55c648a50558d` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_15d1d2853912415e8a5e39bba20df343` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_4db07d4302274b4ab900c171f510b249` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_83b4040b2bd24bb3a1d4540cfc2e09fa` | acceptance-nm14-reversal | NM-14 acceptance reversal fixture | INR 0.00 | 2 | **TEST_FIXTURE_ZERO_BALANCE** |
| `wal_9a256f18df114217a40f5276689d3ec8` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_eee2cedadbdf4bc4965e3e92fa98aef6` | acceptance |  | INR 30000.00 | 2 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| `wal_fe93d738a8ee479c8dd28052f8f1509a` | operator |  | INR 0.00 | 3 | **OPERATOR_FUNDING_WALLET** |
| `wal_issuance_inr` | novamarket:issuance | NovaCoin issuance | INR -1000320000.00 | 0 | **SYSTEM_ISSUANCE** |

The clearing wallet's only deposit is recorded as **NM-10 paper market-maker liquidity**. It is simulated fill liquidity, not trader cash. The six `acceptance` wallets each received an INR 50,000 deposit with no description, reference or idempotency key, funded one INR 20,000 book, and retain INR 30,000. Their ownership and purpose are not established by the records.

## 4. Amounts that are not approved for allocation

| Code | Amount | Why it is not spendable |
|---|---:|---|
| `ACCEPTANCE_BOOK_CASH` | INR 117998.32 | six books named Acceptance book; ownership and purpose unconfirmed |
| `ACCEPTANCE_FUNDING_RESIDUAL` | INR 180000.00 | six acceptance funding wallets with unrecorded deposit sources |
| `FIXTURE_POSITION_VALUE` | INR 2000.90 | stale XNSE:ACCEPT fixture position; synthetic instrument |
| `CLEARING_ALLOCATION_TO_SWING` | INR 1000000.00 | clearing-to-book transfer is recorded; operator authority is not |

These rows are deliberately not summed into one 'available cash' number: they are different kinds of unresolved money, and adding them would imply an entitlement the records do not support.

## 5. Operator decision sheet

Every row starts **unapproved**. Enter the decision, approver, date and allocation (where applicable) in the operator's own change record; do not edit this generated sheet to look approved.

| Ref | Item | Amount | Status | Decision required | Blocking? | Operator decision / approver / date |
|---|---|---:|---|---|---|---|
| `book:pf_769a851683bb48ff494a` | Core short-term book (pf_769a851683bb48ff494a) | INR 20000.00 | VERIFIED_OPERATOR_PAPER_CAPITAL | Confirm retention of this operator-funded paper book. Options: `RETAIN` / `ARCHIVE_AFTER_CONFIRMATION` / `REALLOCATE_AFTER_APPROVAL` | not blocking | ________________ |
| `book:pf_ea97744c11f62f833a27` | Acceptance book (pf_ea97744c11f62f833a27) | INR 20000.00 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_f31d9ae6928598ab66ac` | Acceptance book (pf_f31d9ae6928598ab66ac) | INR 20000.00 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_ccc0cebaba1a2a1b0d24` | Acceptance book (pf_ccc0cebaba1a2a1b0d24) | INR 20000.00 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_bb52b018cfa98070a8f0` | Acceptance book (pf_bb52b018cfa98070a8f0) | INR 20000.00 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_62653c668cad904846d4` | Acceptance book (pf_62653c668cad904846d4) | INR 20000.00 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_31198029410129e5f227` | Acceptance book (pf_31198029410129e5f227) | INR 17998.32 | UNCLASSIFIED | Confirm whether this is an acceptance fixture.  If yes, approve a paper-only archive and state where its cash and any position go. Options: `CONFIRM_TEST_FIXTURE_AND_ARCHIVE` / `RETAIN_AS_PAPER_BOOK` / `RECLASSIFY_WITH_EVIDENCE` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `book:pf_dfd5930e0cf2f0b3d67b` | Swing (pf_dfd5930e0cf2f0b3d67b) | INR 1000000.00 | ALLOCATION_AUTHORITY_UNCONFIRMED | Approve or reject the clearing-to-book allocation.  If approved, record the allocation reference; if rejected, approve a paper return to clearing. Options: `APPROVE_CLEARING_ALLOCATION` / `RETURN_TO_CLEARING` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |
| `wallet:wal_022b4ec8aebf402eb742bf4a0e6b47d1` | Acceptance funding wallet wal_022b4ec8aebf402eb742bf4a0e6b47d1 | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:wal_0447b334284940a687d55c648a50558d` | Acceptance funding wallet wal_0447b334284940a687d55c648a50558d | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:wal_15d1d2853912415e8a5e39bba20df343` | Acceptance funding wallet wal_15d1d2853912415e8a5e39bba20df343 | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:wal_4db07d4302274b4ab900c171f510b249` | Acceptance funding wallet wal_4db07d4302274b4ab900c171f510b249 | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:wal_9a256f18df114217a40f5276689d3ec8` | Acceptance funding wallet wal_9a256f18df114217a40f5276689d3ec8 | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:wal_eee2cedadbdf4bc4965e3e92fa98aef6` | Acceptance funding wallet wal_eee2cedadbdf4bc4965e3e92fa98aef6 | INR 30000.00 | UNCLASSIFIED | Confirm this is a test fixture and approve its disposition.  Closing a wallet requires a zero balance, so a paper transfer or withdrawal must be approved first. Options: `CONFIRM_FIXTURE_AND_ARCHIVE` / `RETAIN` / `RECLASSIFY_WITH_EVIDENCE` | BLOCKING | ________________ |
| `wallet:pfw_market_clearing` | Paper execution clearing | INR 999002001.68 | VERIFIED_SYSTEM_PAPER_LIQUIDITY | Confirm that the clearing balance remains system-only and is never treated as operator cash. Options: `KEEP_AS_SYSTEM_LIQUIDITY` / `RECLASSIFY_WITH_EVIDENCE` | not blocking | ________________ |
| `position:XNSE:ACCEPT` | XNSE:ACCEPT fixture position | INR 2000.90 | UNCLASSIFIED | Confirm that XNSE:ACCEPT is a synthetic acceptance instrument and decide whether the stale fixture position is retained or paper-disposed of once a legitimate price exists. Options: `RETAIN_FIXTURE` / `PAPER_DISPOSE_WHEN_PRICED` / `LEAVE_UNCLASSIFIED` | BLOCKING | ________________ |

## 6. Confirmation requirements

1. Confirm that every balance in this report is simulated paper ledger money, not real cash.
2. Confirm whether the six 'Acceptance book' portfolios and their funding wallets are test fixtures; if so, approve a paper-only archive and state the destination of residual balances.
3. Confirm the Core short-term book remains operator paper capital.
4. Approve or reject the INR 1,000,000 clearing-to-Swing allocation.
5. Confirm the clearing balance remains system-only paper liquidity.
6. Confirm XNSE:ACCEPT is a synthetic instrument and decide the stale fixture position's disposition without forcing a sale.
7. If cash is ever pooled, provide a per-book allocation; the portfolio engine reads each book's own wallet, so a shared pool would double-count cash.
8. Record the approver's name, role, date/time, scope and an authorization reference.  No decision is applied by this report.

## 7. What this report does not authorise

- No transfer, withdrawal, deposit, consolidation or allocation is performed.
- No portfolio is archived, closed or re-pointed at another wallet.
- No position is sold, written off or repriced.
- No database row is created, updated or deleted.

Consolidation remains **BLOCKED** until the operator explicitly approves the classifications and per-book allocations. A general 'clean up the wallets' instruction is not a per-book allocation.

## 8. Reproducibility

```bash
PYTHONPATH=src python scripts/wallet_classification_report.py \
  --store .runtime/nvm-final/data/novamarket.sqlite3 \
  --json-out docs/evidence/novamarket_wallet/classification/wallet-classification.json \
  --markdown-out docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md
```

The tool opens the store with `mode=ro` and `PRAGMA query_only=ON`; it contains no write statement. Machine-readable evidence is the JSON file named above.

## 9. Runtime classification and funding policy — 2026-12-09

This decision sheet remains the historical, read-only inventory of the live
store. The code now enforces the following at read and creation time:

| Class | Normal funding source | Normal operator view |
|---|---|---|
| `primary_operator` | Yes, if active | Yes |
| `user` | Yes, if active | Yes |
| `portfolio` | No | Yes |
| `clearing` | No | Yes |
| `acceptance` | No | No; isolated diagnostic only |
| `service` | No | No; isolated diagnostic only |
| `system` | No | No |

Live `purpose=funding` returns one primary wallet with ₹0.00. Six acceptance
books (₹1,17,998.32) and six acceptance funding wallets (₹1,80,000.00) remain
outside the normal funding path; clearing (₹2,001.68) and the historical orphan
`pfw_ea1d3e0018166d579b38` are preserved. No row was reclassified or moved.

**Sign-off is still required for any merge, delete, transfer or migration.** The
runtime policy only prevents new misuse; it does not approve the historical
balances.

## 10. Operator sign-off

| Field | Value |
|---|---|
| Operator name | ____________________ |
| Role | ____________________ |
| Date and time | ____________________ |
| Scope approved | ____________________ |
| Authorization reference | ____________________ |
| Per-book allocation attached | Yes / No |

Signed approval is required before any paper cash is transferred, any book is archived, or any wallet is re-pointed.

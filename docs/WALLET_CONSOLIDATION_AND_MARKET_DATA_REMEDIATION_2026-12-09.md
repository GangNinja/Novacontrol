# Wallet Consolidation and Market-Data Remediation — 2026-12-09

Generated: **2026-12-10T04:50Z** (10:20 IST), after the final API restart.
Scope: the NovaMarket paper environment only. No broker, real money, live
order, migration, merge, delete or transfer was performed.

## 1. Result

| Area | Result |
|---|---|
| 2026-12-09 official NSE/BSE catch-up | **PASS** — one target-session bar per exchange, exact source SHA-256, no duplicate/conflict/rejection |
| Financial isolation of the catch-up | **PASS** — before/after wallet, ledger and portfolio snapshots identical |
| Single normal funding source | **PASS** — one primary operator wallet; portfolio books, clearing, acceptance and service accounts are not funding choices |
| Atomic, selected-wallet-only funding | **PASS in isolated tests** — balance checked before the portfolio book exists; no cross-wallet borrowing; idempotent replay |
| Live funding refusal | **PASS** — ₹1 from the ₹0 primary wallet and a portfolio-book source both returned `422`, with no state change |
| Consolidated wallet UI | **PASS at 1440×900** — ₹10,20,000 total, ₹20,000 operator-funded, ₹10,00,000 clearing-funded |
| Mobile wallet layout | **PASS with a capture limitation** — DOM at 390 CSS showed one primary funding option, disabled submit and no horizontal overflow; exact-390 screenshot capture was not reliable (see §7) |
| Full wallet merge/delete/transfer | **NOT EXECUTED — BLOCKED** on explicit operator approval |
| Successful live funding | **NOT EXECUTED** — not authorised; only refusal paths were exercised live |
| 2026-12-10 real NSE/BSE session | **PENDING** — market OPEN, both exchanges `awaiting_authorization`, premarket ready, activation not ready |

No full consolidation or full-session acceptance is claimed.

## 2. Market-data catch-up

Executed through the existing validated bhavcopy importers, with one fetch per
exchange, SHA-256 verification, expected-trade-date checks, `max_sessions=1` and
the persistent checkpoints. Source URLs and hashes:

| Exchange | Source | SHA-256 | Source rows | Target bar | Close | Provider | Action |
|---|---|---|---:|---|---:|---|---|
| XNSE | `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_09122026.csv` | `7339d2d133e167f1d22bad0e8a69477055d31767ab25540325c90438f0011a4a` | 2,969 | 2026-12-09 | ₹1,324.90 | `nse_bhavcopy` | `passed` |
| XBOM | `https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_20261209_F_0000.CSV` | `c423f01a276afb8ab167bd89e2d161972cbbcae521b1d4d6d717b6ba2c9cb281` | 5,093 | 2026-12-09 | ₹1,321.20 | `bse_bhavcopy` | `passed` |

For both exchanges: duplicate `0`, conflict `0`, rejected `0`; the target
session inserted one bar. The importer's session log also registered the
expected prior session `2026-12-07` (XNSE 2,974 source rows, XBOM 5,248), one
bar each, with the same zero duplicate/conflict/rejection counts. The target
bar is stored with `observed_at=2026-12-09T10:00:00+00:00`; the deferred-session
detail was preserved and the session actions moved to `passed`.

The import touched only the official market-data stores. A financial snapshot
taken before and after the import and after the API restart is identical:
`integrity_ok=true`, 19 non-system wallets, 9 portfolio books, portfolio cash
₹1,137,998.32, and ledger signed sum ₹0.00.

## 3. Wallet inventory and why the old UI was wrong

At the start of this remediation the live store contained 20 wallets (19
non-system plus one system issuance wallet):

| Class | Count | Balance |
|---|---:|---:|
| Primary operator (`wal_fe93d738a8ee479c8dd28052f8f1509a`) | 1 | ₹0.00 |
| Normal portfolio books | 3 | ₹10,20,000.00 |
| Acceptance portfolio books | 6 | ₹1,17,998.32 |
| Acceptance funding wallets | 6 | ₹1,80,000.00 |
| Paper clearing | 1 | ₹2,001.68 |
| Historical orphan (`pfw_ea1d3e0018166d579b38`) | 1 | ₹0.00 |
| NM-14 fixture (`wal_83b4040b2bd24bb3a1d4540cfc2e09fa`) | 1 | ₹0.00 |

The normal books are Core (initial ₹20,000; current ₹0), Swing (₹10,00,000,
funded from clearing) and long-term (₹20,000, funded from Core). The total
normal-book value is therefore ₹10,20,000, not the ₹10,40,000 that summing
initial capital produced: the ₹20,000 Core→long-term internal transfer was
counted twice. The consolidated page now uses **current book value** for the
total and labels each book's **initial capital** separately.

The root causes were:

- no wallet role beyond `system`; portfolio books, acceptance fixtures and the
  clearing account all looked like normal funding sources;
- the funding picker listed every non-system wallet, including six identical
  acceptance books;
- portfolio creation created the book wallet before checking the source
  balance, so an under-funded request could leave an orphan;
- duplicate `primary_operator` wallets were not rejected;
- the aggregate summed initial capital instead of current book value.

## 4. Implemented corrections

### 4.1 Wallet classification and API filters

- `wallet/models.py` classifies `primary_operator`, `user`, `portfolio`,
  `clearing`, `acceptance`, `service`, `system`, with `funding_eligible` and
  `is_primary_operator` exposed in `to_dict()`.
- `wallet/store.py` implements `purpose=funding` and `purpose=operator`.
  - `funding` = active primary operator or user wallets only.
  - `operator` = normal operator view: primary, user, portfolio and clearing;
    it excludes acceptance, service and system accounts.
- `wallet/engine.py` rejects a second primary operator wallet.
- `GET /market/wallets` accepts `purpose`.
- `/market/wallet/overview` reports `funding_role`; normal aggregates exclude
  acceptance and service books.

### 4.2 Funding gate and atomicity

- `service.portfolio_create` rejects an ineligible source **before** the engine
  is called.
- `portfolio/engine.py` validates the selected wallet's own available balance
  before creating the book wallet. An insufficient request leaves no new
  wallet, portfolio or ledger entry.
- Funding is one existing atomic transfer with the deterministic idempotency
  key `pf-fund-<portfolio_id>`; a replay cannot move the money twice.
- A portfolio book cannot be used as a funding source; the selected wallet
  cannot borrow from another wallet or from clearing.

### 4.3 UI

- Portfolio funding uses `purpose=funding`; exactly one option is shown for
  this store: **Primary operator wallet · ₹0.00**.
- The dialog validates paise, shows available and remaining amounts, explains
  that the amount is not available, and disables **Create and fund**.
- The wallet page presents one primary wallet, total paper capital, allocated
  capital, unallocated cash, allocation by horizon, provenance cards, the
  portfolio-book table, recent primary-wallet transactions, reconciliation and
  an isolated internal-accounts diagnostic. Portfolio books and clearing are
  not offered as normal funding sources.
- The normal transaction/ledger selectors use `purpose=operator`; the
  diagnostic view keeps acceptance, clearing, the orphan and the fixture
  visible with an explicit internal/test label.
- `allocated_capital` now sums current book value; initial capital is a
  separate per-row label. The live total is ₹10,20,000, not ₹10,40,000.
- The floating Nova companion is hidden at widths ≤760 px because it covered
  wallet cards; the sidebar companion dock remains available. Desktop is
  unchanged. This closes the mobile part of FD-08 for this page, but FD-08 is
  still recorded as a global presentation issue until the remaining routes are
  visually re-checked.

### 4.4 Key files

Backend: `wallet/models.py`, `wallet/store.py`, `wallet/engine.py`,
`portfolio/engine.py`, `service.py`, `api/app.py`.
Frontend: `pages/Records.tsx`, `pages/Portfolios.tsx`,
`pages/walletOverview.ts`, `pages.css`, `extras.css`.
Tests: `tests/test_novamarket_wallet.py`,
`tests/test_novamarket_portfolio.py`.
Documentation: this report; `NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md`;
`NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`;
`NM07_CAPITAL_ALLOCATION.md`; `NM07_PORTFOLIO_ACCOUNTING.md`;
`API_GUIDE.md`; `API.md`; `FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md`;
`STAGE_C_ACCEPTANCE_MATRIX.md`; `STATUS.md`; `DEVELOPMENT_LOG.md`.

## 5. Verification

### 5.1 Isolated tests

Added regressions cover:

- insufficient funding leaves no new wallet or portfolio;
- an acceptance wallet or a portfolio book is rejected as a funding source;
- the selected wallet cannot borrow from another wallet;
- a second primary operator wallet is rejected;
- `purpose=funding` excludes subsystems; `purpose=operator` includes portfolio
  and clearing but excludes acceptance;
- the wallet overview separates primary cash from book value.

Final run (`tmp/wallet_consolidation_and_market_data_remediation_2026-12-09/final-checks.log`):

| Check | Result |
|---|---|
| Wallet + portfolio + API suite | **206 passed, 375 subtests passed**, exit 0 (7m05s) |
| Host suite | **26 passed**, exit 0 |
| Focused mypy | **no issues in 14 source files**, exit 0 |
| Frontend build (`tsc -b && vite build`) | exit 0 |
| `git diff --check` | exit 0 |

### 5.2 Live API

- API `8035` was restarted after the backend changes; the final process is PID
  29808, health `ok`, started `2026-12-10T04:31:53Z`, instance
  `c93c7710088e4ba8a9a497643438b5f7`. The process was restarted once more while
  the final test run was active; the wallet, ledger and portfolio data did not
  change.
- `/market/wallets?purpose=funding` returned **one** wallet:
  `wal_fe93d738a8ee479c8dd28052f8f1509a`, available ₹0.00.
- `/market/wallets?purpose=operator` returned 12 records, roles only primary,
  portfolio and clearing; no acceptance.
- Live rejected funding:
  - primary ₹0 + ₹1 → `422`;
  - a portfolio-book source → `422`.
  Wallet, portfolio, ledger and status were unchanged after both refusals.
- Final overview: `allocated_capital=1020000.00`,
  `total_capital=1020000.00`, `portfolio_value=1020000.00`,
  `portfolio_cash=1020000.00`, `portfolio_invested=0.00`.

The live financial database still contains the historical acceptance books
and their funding wallets; the normal overview excludes them. Their cash is
**not** part of the ₹10,20,000 normal total.

### 5.3 Live UI

- Desktop 1440×900: one primary wallet, total ₹10,20,000, allocated ₹10,20,000,
  operator-funded ₹20,000, clearing-funded ₹10,00,000, unallocated ₹0. The
  allocation and book tables show initial capital and current book value
  separately.
- The funding dialog shows one option and the exact wallet id, available ₹0,
  remaining ₹0, "Cannot fund this amount", and a disabled submit. The live
  successful path was not clicked.
- Mobile 390 CSS: with the navigation drawer closed, the main column is
  381 px, `scrollWidth=381`, no horizontal page overflow; the floating
  companion is hidden; the funding dialog still has one option and a disabled
  submit.
- The exact-390 screenshot surface returned desktop-sized frames after the
  final restart. The 390 measurements above are DOM measurements, and the
  earlier mobile funding-dialog capture remains valid because the primary
  balance and funding controls did not change. Do not treat the mis-sized
  screenshot as a 390 visual acceptance of the new totals.

### 5.4 Host and session

At `2026-12-10T04:22:41Z` (09:52 IST), re-checked at `04:40Z` (10:10 IST):

- service `svc_12808_1796831019`, PID **12808**, status `running`, heartbeat
  age 6.37 s at 04:22Z and 5.96 s at 04:40Z; one host tree (launcher 1964 →
  host 12808);
- XNSE and XBOM: market `OPEN`, lifecycle `awaiting_authorization`,
  `premarket_ready=true`, `activation_ready=false`;
- XNSE reason: "the operator authorization is missing, expired or revoked";
- no `next_operation` remained scheduled, no runtime/order/fill/authorization
  action occurred, and no grant was created.

The host was not restarted during this remediation.

## 6. Blocked work (explicit approval required)

These are **not** safe defaults and were not performed:

| Work | Why blocked | Exact records |
|---|---|---|
| Merge, delete or transfer any wallet | financial mutation beyond the funding refusal tests | primary ₹0; 3 normal books ₹10,20,000; clearing ₹2,001.68; acceptance books/funding ₹2,97,998.32; orphan ₹0; fixture ₹0 |
| Apply a classification/migration to the live store | changes ownership/accounting and needs a signed decision for each row | see `NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md` |
| Fund a portfolio successfully in the live store | primary balance is ₹0 and a funded live operation was not authorised | primary `wal_fe93…`; Swing is already ₹10,00,000 clearing-funded |
| Treat acceptance or clearing money as operator cash | it is internal/test paper liquidity | 6 acceptance books + 6 funding wallets + clearing |

The historical orphan `pfw_ea1d3e0018166d579b38` is preserved. The acceptance
books, their funding wallets and the NM-14 fixture are preserved. No wallet was
merged, deleted, re-pointed or transferred.

## 7. Remaining limitations

1. **No live successful funding.** Atomicity, idempotency and the no-borrowing
   rule are proven in isolated tests and by live refusals, not by a successful
   live transfer.
2. **No consolidation.** The page consolidates for reporting only; the wallets
   remain separate ledger accounts.
3. **Mobile screenshot capture.** The preview surface did not produce a fresh
   exact-390 frame after the restart. The 390 DOM checks passed, but a new
   visual sign-off of the corrected totals on a physical 390-wide browser is
   still open.
4. **FD-08 global companion.** The floating companion is hidden on phone widths
   and desktop is unchanged, but the 19-route global visual pass was not
   repeated. The defect register entry is updated, not closed.
5. **2026-12-10 session.** Market is open and both exchanges are waiting for
   authorization. It is not a completed or accepted session.

## 8. Evidence

Directory:
`novamarket/tmp/wallet_consolidation_and_market_data_remediation_2026-12-09/`

| File | Contents |
|---|---|
| `official-catchup-result.json` | Both official imports, URLs, SHA-256, row/session counts, checkpoints |
| `live-finance-pre-restart.json`, `live-finance-post-restart.json` | Identical financial snapshots around the catch-up/API restart |
| `live-rejected-funding.json` | Both live `422` refusals and unchanged-state fields |
| `verify_live_funding_rejection.py` | Re-runs the live refusal checks |
| `host-status-final.json` | Host heartbeat and awaiting-authorization state at 04:22Z |
| `final-overview.json` | Corrected ₹10,20,000 overview |
| `ui-wallet-desktop-final-1440.png` | Desktop consolidated wallet after the total correction |
| `ui-funding-dialog-desktop-1440.png`, `ui-funding-dialog-mobile-390.png` | One-option, disabled funding dialog |
| `ui-wallet-mobile-390.png`, `ui-wallet-mobile-allocations-390.png` | Earlier mobile layout captures (pre-total-correction) |
| `final-checks.log` | Focused tests, host tests, mypy, build and diff check |
| `api-restart-final.log` | Final API restart |

No evidence file contains the admin token or any credential.

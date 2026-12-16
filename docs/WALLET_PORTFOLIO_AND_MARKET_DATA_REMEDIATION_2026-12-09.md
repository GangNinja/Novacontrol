# Wallet, Portfolio and Market-Data Remediation — 2026-12-09

Generated: **2026-12-10T05:00Z** (10:30 IST).
Scope: the NovaMarket paper environment only. No broker, real money, live order,
migration, merge, delete, reversal or transfer was performed.

## 1. Verdict

**PASS WITH LIMITATIONS.**

The unexpected long-term portfolio is explained and preserved. The normal
wallet surface now shows one primary operator wallet, separates operator capital
from clearing-funded paper liquidity, and hides acceptance/test books from
normal portfolio and funding views. The 2026-12-09 official NSE/BSE catch-up was
already complete and was not repeated. The remaining limitations are a missing
request-level access-log identity for the external portfolio creation, the
intentionally unmerged historical wallets, no successful live funding, and the
still-pending 2026-12-10 real session.

## 2. Unexpected long-term portfolio

The portfolio was created by an authenticated `POST /market/portfolios` call,
not by a scheduler. The persisted rows prove the API path and the exact money
movement:

| Field | Value |
|---|---|
| Portfolio | `pf_ab036c73f37d851bebc3` |
| Name / horizon | `long term` / `long_term` |
| Created | `2026-12-09T15:43:11.842689Z` |
| Book wallet | `pfw_ab036c73f37d851bebc3` (created after the portfolio row) |
| Funding wallet | `pfw_769a851683bb48ff494a` — Core short-term book |
| Funded | `20000.00` at `2026-12-09T15:43:13.385550Z` |
| Transaction | `txn_f7a10917e380465b907cd70f0f44b216` |
| Idempotency key | `pf-fund-pf_ab036c73f37d851bebc3` |
| Decision | `pdec_23866b102925a574` |

Financial consequence: the Core short-term book moved from `20000.00` to
`0.00`; the long-term book moved from `0.00` to `20000.00`; the primary operator
wallet stayed at `0.00`. Total portfolio capital did not change, the ledger
signed sum stayed `0`, and no new money was created. The transfer is an internal
book-to-book movement, not an operator deposit.

The old code created the book wallet before the portfolio row. That produced
the historical orphan `pfw_ea1d3e0018166d579b38` at
`2026-12-09T15:42:32.886865Z`, balance `0.00`, with no portfolio row. The new
code creates the portfolio row first and the wallet only after the funding
validation succeeds.

A separate `999000000.00` withdrawal at `2026-12-09T15:38:47.340313Z` moved
funds from `pfw_market_clearing` to the issuance wallet
(`txn_25317cf37e784648aa526f1d4729cee4`). It is not part of the long-term
portfolio funding and was not reversed.

### 2.1 Changed rows

Nine financial tables changed at the time of the external portfolio creation:

| Table | Change |
|---|---:|
| `portfolios` | +1 |
| `wallets` | +2 |
| `wallet_transactions` | +2 |
| `ledger_entries` | +4 |
| `portfolio_capital` | +1 |
| `portfolio_decisions` | +1 |
| `portfolio_lifecycle` | +1 |
| `portfolio_valuations` | +1 |
| `wallet_idempotency` | +2 |

No row was deleted or reversed. The external portfolio and the orphan wallet
remain intact.

## 3. Root causes

1. The old funding picker listed every non-system wallet, including portfolio
   books, clearing and acceptance fixtures.
2. The backend accepted a portfolio book as a funding source.
3. The book wallet was created before the source balance was checked, leaving
   an orphan on a refused request.
4. The old aggregate summed initial capital, counting Core's `20000.00`
   internal transfer twice.
5. Acceptance/test books were included in normal portfolio lists and in the
   workspace portfolio summary.

## 4. Corrections

### 4.1 Backend

- `wallet/store.py`: `purpose=operator` and `purpose=funding` filters.
- `wallet/engine.py`: an explicit `wallet_id` cannot bypass the one-primary-
  operator rule.
- `portfolio/engine.py`: funding eligibility is checked before the book wallet
  exists; the selected wallet's own ledger balance is checked again inside the
  transaction.
- `service.py`:
  - `wallet_overview()` is read-only and reports `funding_kind` and
    `funding_label` for each book.
  - `operator_capital` = primary cash + operator-funded book value.
  - `clearing_funded_capital` is separate paper liquidity.
  - `total_paper_capital` is the reporting total, not operator cash.
  - `portfolios_list()` adds `funding_role` and `is_test` from the persisted
    funding wallet role. A book is test only when its funding wallet role is
    `acceptance`, `service_environment` or `system`; the name is not used.
  - `_portfolio_summary()` excludes `is_test` books from the normal workspace
    summary.
- `api/app.py`: `GET /market/wallet/overview`.

### 4.2 Frontend

- `pages/Records.tsx`: one primary wallet, operator capital, allocated operator
  capital, unallocated cash, allocation by horizon with operator/clearing split,
  portfolio books with backend funding provenance, recent primary transactions,
  reconciliation and an internal-accounts diagnostic.
- `pages/Portfolios.tsx`: funding list uses `purpose=funding`; the selected
  wallet's available balance and remaining amount are shown; invalid, negative,
  zero, comma and over-precision amounts are refused; the submit button is
  disabled when the selected wallet cannot cover the amount.
- `pages/PortfolioManagement.tsx` and `pages/Portfolios.tsx`: `is_test` books are
  excluded from normal selection and counts; the management page states how
  many test books are hidden.
- `pages/walletOverview.ts`: pure funding-source, role and preview helpers.
- `lib.ts`: `swing` and `day` route aliases resolve to the medium/short API
  horizons, so `/#/portfolios/swing` no longer shows an unknown-horizon error.
- `pages.css`: full-width book/allocation layout and a four-column allocation
  row that collapses to two columns on phone widths.

### 4.3 Normal UI rules

- One primary operator wallet is the only spendable account.
- Portfolio books are accounting records below it, not extra wallets.
- Acceptance/test, clearing, service and system accounts are diagnostic only.
- Clearing-funded book capital is internal paper liquidity, not operator cash.
- The screen adds records for reporting but does not merge them into one legal
  or accounting wallet.

## 5. Live state after remediation

| Item | Value |
|---|---|
| Primary operator wallet | `wal_fe93d738a8ee479c8dd28052f8f1509a`, available `0.00` |
| Operator capital | `20000.00` |
| Allocated operator capital | `20000.00` |
| Unallocated cash | `0.00` |
| Clearing-funded paper capital | `1000000.00` |
| Total paper capital | `1020000.00` |
| Normal books | Core short-term `0.00`; Swing `1000000.00` (clearing); long term `20000.00` (operator chain) |
| Funding choices | exactly one: the primary operator wallet |
| Wallet inventory | 19 non-system wallets: 1 primary, 10 portfolio-book records (3 normal + 6 acceptance + 1 orphan), 7 acceptance, 1 clearing |
| Ledger | 46 entries, signed sum `0` |

The long-term book's funding chain is `long term → Core short-term book →
primary operator wallet`, so it is reported as operator-funded. The Swing book
is reported as clearing-funded. The Core short-term book is `0.00` after the
internal transfer.

The normal workspace portfolio summary now reports **3 books** and
`1020000.00`; the six acceptance books are excluded. The raw
`/market/portfolios` response still returns them with `is_test=true` for
diagnostics.

## 6. Market data

The authorized 2026-12-09 catch-up was already complete. It was verified, not
repeated.

| Exchange | Action | Source rows | Target bar | Close | SHA-256 | Result |
|---|---|---:|---|---:|---|---|
| XNSE | `ingest_official` | 2,969 | 2026-12-09 | `1324.90` | `7339d2d1…1a4a` | `passed` at `2026-12-09T16:15:29.144244Z` |
| XBOM | `ingest_official` | 5,093 | 2026-12-09 | `1321.20` | `c423f01a…b281` | `passed` at `2026-12-09T16:15:29.144244Z` |

Both inserted one bar, with duplicate `0`, conflict `0` and rejected `0`. The
checkpoints are `data/service/xnse/official_ingest_checkpoint.json` and
`data/service/xbom/official_ingest_checkpoint.json`. The target bars are stored
with `observed_at=2026-12-09T10:00:00Z`.

The main ranking store still uses Yahoo-sourced daily bars for 2026-12-09 (101
NSE, 49 BSE); the official bhavcopy bars are in the host service stores. This is
a data-source split, not a missing catch-up.

## 7. Verification

### 7.1 Automated

| Check | Result |
|---|---|
| `tests/test_novamarket_api.py`, `test_novamarket_wallet.py`, `test_novamarket_portfolio.py` | **206 passed, 375 subtests passed**, exit 0 |
| Node `wallet-overview` + `rankings-health` | **17 passed**, exit 0 |
| Focused mypy (wallet, portfolio, service, API) | no issues, exit 0 |
| `npm run build` | exit 0 |
| `git diff --check` | exit 0 |

The new regressions cover the operator-purpose filter, one-primary-wallet
uniqueness, funding eligibility, no cross-wallet borrowing, the overview
operator/clearing split, `is_test` filtering, the swing route alias and the
funding preview validation.

### 7.2 Live API

- `GET /health` → `200`.
- `GET /market/wallet/overview` → `200`; totals above; three normal books.
- `GET /market/wallets?purpose=funding` → one primary wallet, `0.00`.
- `GET /market/portfolios?horizon=short_term` → six acceptance books with
  `is_test=true` and the Core book with `is_test=false`.
- `GET /market/overview` → 3 normal books, `1020000.00`; acceptance books
  excluded.
- API listener PID **41632**, port `8035`; host PID **12808** was not restarted.

### 7.3 Live UI

- **1440×900:** wallet page shows one primary wallet, operator capital
  `20000.00`, allocated operator capital `20000.00`, unallocated cash `0.00`,
  clearing-funded `1000000.00`, and three normal books. The funding dialog
  shows only the primary wallet, available `0.00`, remaining `0.00`, the
  no-borrowing message and a disabled **Create and fund** button.
- **390×844 wallet page:** DOM main column `381 px`,
  `document.scrollWidth=381`, no page horizontal overflow. The allocation row
  collapses to two columns; the portfolio-book and transaction tables scroll
  inside their own containers. The floating companion is hidden at phone
  widths.
- **Routes:** `/#/wallet`, `/#/portfolios/short`, `/#/portfolios/swing`,
  `/#/portfolios/long` render the expected one normal book each. The `swing`
  alias now resolves to `medium_term`.
- **Capture limitation:** the preview screenshot surface returned a fixed
  2560×1440 frame even after a 390×844 viewport resize, and a reload reset the
  viewport to 1440. The wallet-page 390 check above is a DOM measurement. The
  portfolio routes were verified at desktop width; their 390 layout is not
  claimed as visually accepted.

### 7.4 Financial isolation

A read-only snapshot before and after the remediation has:

- identical financial-table counts and hashes for all 18 financial tables;
- 20 wallet rows, 46 ledger entries, signed sum `0`;
- identical wallet balances and `portfolio_capital` rows.

Non-financial host tables changed during the window (autonomy cycles,
prediction stages, market observations and bars). Those are host activity, not
wallet, ledger or portfolio mutations.

### 7.5 Host

At `2026-12-10T04:59:22Z`:

- service `svc_12808_1796831019`, PID **12808**, status `running`, heartbeat age
  `6.75 s`, no `next_operation`;
- XNSE and XBOM market `OPEN`, verified calendar, session close
  `15:30 IST`;
- both authorizations `MISSING`; `activation_ready=false`;
- no runtime, order, fill, preview, broker call or authorization action.

## 8. Blocked and not executed

| Work | Reason |
|---|---|
| Merge, delete, re-point or transfer any wallet | financial mutation outside the approved scope; explicit operator approval required |
| Reverse the long-term portfolio or the orphan wallet | no financial reversal/deletion is authorized |
| Successful live funding | primary balance is `0.00`; only refusal paths were exercised |
| New exchange authorization | no grant was created; both remain `MISSING` |
| 2026-12-10 real session acceptance | session is open but not authorized; remains **PENDING** |
| Exact request ID for the 15:43 creation | no API access log was preserved; the persisted transaction and decision rows prove the API path |

The historical orphan `pfw_ea1d3e0018166d579b38`, the six acceptance books, their
funding wallets, the clearing account and the NM-14 fixture are preserved. No
wallet was merged, deleted or re-pointed.

## 9. Evidence

Directory:
`novamarket/tmp/wallet_portfolio_and_market_data_remediation_2026-12-09/`

| File | Contents |
|---|---|
| `finance-before.json`, `finance-after.json` | Read-only financial snapshots; financial tables identical |
| `api-wallet-overview-final.json` | Final operator/clearing split and three normal books |
| `funding-wallets-final.json` | One eligible funding wallet at `0.00` |
| `market-status-final.json` | API lifecycle/health |
| `host-status-final.json` | Host heartbeat, exchange state, authorizations, catch-up evidence |
| `wallet-1440x900-books-final.png` | Desktop wallet after the split |
| `funding-dialog-1440x900.png` | One-option, disabled funding dialog |
| `wallet-390x844.png` | Mobile capture attempt; fixed-frame limitation noted above |
| `final-tests.log`, `final-node-tests.log`, `final-build.log`, `final-mypy.log` | Final checks |
| `snapshot.py` | Read-only snapshot script |

No evidence file contains the admin token or any credential.

## 10. Remaining limitations

1. No successful live funding; atomicity and no-borrowing are proven in
   isolated tests and by live refusals.
2. No consolidation; the page reports across separate ledger accounts without
   merging them.
3. The 390 visual sign-off is DOM-based because the preview screenshot surface
   did not produce an exact-390 frame.
4. The 2026-12-10 real session is still pending authorization and acceptance.
5. The external long-term portfolio and orphan wallet remain by design; no
   reversal or deletion was authorized.

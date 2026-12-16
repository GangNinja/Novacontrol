# Wallet and Portfolio Final Acceptance — 2026-12-10

Generated: **2026-12-10T17:45Z** (23:15 IST). Scope: the NovaMarket simulated
paper environment. No broker, real money, live order, transfer to a real
account, authorization bypass or official-data ingestion was performed.

## 1. Verdict

**PARTIAL.** The wallet and portfolio technical work passes. The December 10
real session remains blocked by missing NSE/BSE authorization and the market is
now closed, so real-session acceptance cannot be claimed. Operator visual
sign-off of the new 390 px screenshots also remains with the operator.

| Item | Status | Reason |
|---|---|---|
| Host, API, database and Git inspection | **PASS** | State recorded before writes |
| December 10 real-session status | **BLOCKED** | No authorization, no session row, market closed |
| Successful funding through the primary wallet | **PASS** | ₹1,000.00 round trip; all four API calls returned 200 |
| Source/destination balances, ledger, provenance and reconciliation | **PASS** | Balanced; funding link exact; release-link defect fixed for future closes |
| Orphan wallet investigation | **PASS** | Root cause proved; record retained, not changed |
| Acceptance-book and clearing-account governance | **PASS** | Enforced read/funding policy; decisions still require operator sign-off |
| 390 px wallet and portfolio visual acceptance | **PASS** | Exact 390×844 captures; no page overflow; one active book on each portfolio route |
| API, wallet, portfolio, frontend, type and financial checks | **PASS** | Results in §7 |
| Operator visual sign-off | **PENDING** | The operator must accept the supplied screenshots |
| Commit, push or deployment | **NONE** | None performed |

## 2. State before changes

- No listener was present on API port `8035`.
- The stored autonomy runtime row was stale: heartbeat
  `2026-12-10T04:43:17Z`, lease expired `04:44:17Z`.
- The host service store was last modified `2026-12-10T04:53:11Z`.
- Authorizations: **0**. Session-state rows: **0**. The last session event was
  `2026-12-01`.
- Main database: 20 wallets, 23 transactions, 46 ledger entries, 9 portfolios,
  ledger signed sum `0`. Primary wallet `0.00`.
- Git had many pre-existing modified and untracked files. No commit, reset,
  stash, clean or revert was made. The worktree was not cleaned.

A controlled API was started on `127.0.0.1:8011` for the acceptance work. The
existing Vite server on `5175` was left untouched because its `/health` returned
HTTP 500 and pointed at the wrong backend. A separate Vite server on `5176`
used the correct API.

## 3. December 10 real session

**BLOCKED. No authorization was bypassed and no official ingest was triggered.**

- `autonomy_authorization`: **0 rows**.
- `autonomy_session_state`: **0 rows**.
- Latest monitoring cycle: `mon_727c1db23a5449b7bfcc974385c1deb1`,
  `2026-12-10T17:37:29Z`, status `deferred`, error
  `OUTSIDE_TRADING_SESSION` ("the exchange is closed"). The earlier cycle
  `mon_08f494f10b1241379bef8951f902b50a` at `16:44:47Z` deferred for the same
  reason.
- The December 10 NSE/BSE session closed at 15:30 IST. The current UI reports
  "NSE/BSE MARKET CLOSED".
- The 2026-12-09 official catch-up remains complete and was not repeated.

The runtime heartbeat was fresh while the test API was running, but it had no
authorization and no session to activate. This is fail-closed behavior, not a
successful real session.

## 4. Successful funding test

### 4.1 Authorization and scope

The operator request authorized a controlled test amount. The amount used was
**₹1,000.00** of simulated NovaCoin. The source was the active primary operator
wallet `wal_fe93d738a8ee479c8dd28052f8f1509a` only. No clearing, acceptance,
portfolio or service account was used as a funding source.

### 4.2 Exact sequence

| Step | Operation | Amount | Transaction | Result |
|---|---|---:|---|---|
| 1 | Deposit from issuance to primary wallet | 1,000.00 | `txn_dd83585aaf6c41d7a3880e9d53c2c8e0` | 200 |
| 2 | Create and fund book `pf_fef01a167945734d37f4` | 1,000.00 | `txn_33bd76a28aaf4103947d029d9d4db28f` | 200 |
| 3 | Close book and release capital to primary wallet | 1,000.00 | `txn_c63f86b1839d4df98d718032c9540dad` | 200 |
| 4 | Withdraw test capital from primary wallet to issuance | 1,000.00 | `txn_021748376a7c4f7e9078f34ba1eb243e` | 200 |

Book: `Final acceptance test 2026-12-10`, horizon `short_term`, created
`2026-12-10T16:45:58.673423Z`, closed `16:46:28.633163Z`. It had no positions,
and its wallet ended at `0.00`.

### 4.3 Balance and ledger result

| Control | Before | After funding | After close/withdraw |
|---|---:|---:|---:|
| Primary wallet | 0.00 | 1,000.00 | **0.00** |
| Test book wallet | 0.00 | 1,000.00 | **0.00** |
| Issuance wallet | −1,320,000.00 | −1,321,000.00 | **−1,320,000.00** |
| Clearing wallet | 2,001.68 | 2,001.68 | **2,001.68** |
| Ledger entries | 46 | 50 | **54** |
| Ledger signed sum | 0 | 0 | **0** |

The funding transaction debited the primary wallet and credited the book wallet
by exactly `1,000.00`. The close transaction reversed that movement. The
withdrawal returned the test capital to issuance. No net capital remains.

Portfolio reconciliation after funding returned `ok: true`, funded `1,000.00`,
released `0.00`, no discrepancies. Final wallet reconciliation returned
`ok: true`, 54 entries, 27 transactions, 21 wallets, ledger sum `0.00`.

### 4.4 Provenance defect found and fixed

The funding row in `portfolio_capital` carries the real transfer ID
`txn_33bd76a28aaf4103947d029d9d4db28f`. The close path previously stored the
synthetic key `pf-release-pf_fef01a167945734d37f4` instead of the real release
transaction ID. The code now stores the actual transfer ID. A regression test
pins the real release link.

The already-created test row was **not edited**; it keeps the synthetic
reference as immutable evidence of the defect. Future closes record the real
transfer. This is the only remaining provenance limitation.

## 5. Orphan wallet investigation

`pfw_ea1d3e0018166d579b38`

| Check | Result |
|---|---|
| Owner / label | `novamarket:portfolio` / `long term (long_term)` |
| Created | `2026-12-09T15:42:32.886865Z` |
| Balance / status | `0.00` / `active` |
| Ledger entries | 0 |
| Wallet transactions | 0 |
| Idempotency rows | 0 |
| Portfolio that references it | none |

The wallet was created 30 seconds before the real long-term portfolio
`pf_ab036c73f37d851bebc3` and its wallet `pfw_ab036c73f37d851bebc3`. The old
code created the book wallet before the portfolio record; the failed request
left the zero-balance wallet behind. The current code creates the portfolio
record first and the wallet only after funding validation succeeds.

The orphan is retained. It was not deleted, merged, re-pointed or archived. It
holds no capital, so it changes no total. Archiving it needs explicit operator
authorization.

## 6. Governance and lifecycle

| Class | Funding source | Normal view | Lifecycle |
|---|---|---|---|
| Primary operator wallet | Yes, only when active | Yes | Spendable; do not duplicate |
| Active operator-funded book | Yes, from the primary wallet | Yes | Active, paused, suspended, or closed |
| Closed book | No | No; kept in the raw portfolio API | Terminal; capital released, wallet at zero |
| Acceptance book / funding wallet | No | No | Test fixture; retain or archive only with operator sign-off |
| Clearing account | No | Diagnostic only | System paper liquidity; never operator cash |
| Service/system wallet | No | No | Isolated system record |
| Orphan wallet | No | Diagnostic only | Zero-balance artifact; retain until authorized |

The normal wallet and portfolio views now exclude closed books as well as
`is_test` books. The raw portfolio API still returns both with their status and
funding role for audit. The six acceptance books (₹1,17,998.32 cash), their six
funding wallets (₹1,80,000.00), the ₹2,001.68 clearing balance and the orphan
remain unchanged. No merge or consolidation is authorized.

## 7. Verification results

| Check | Result |
|---|---|
| `pytest tests/test_novamarket_api.py tests/test_novamarket_wallet.py tests/test_novamarket_portfolio.py` | **207 passed, 375 subtests passed**, exit 0, 11 min 18 s |
| `pytest tests/test_novamarket_portfolio.py` | **63 passed**, exit 0 |
| Node `wallet-overview` + `rankings-health` | **18 passed**, exit 0 |
| Focused mypy (wallet, portfolio, service) | no issues, exit 0 |
| `npm run build` | exit 0 |
| `git diff --check` | exit 0 |
| Final API `/health` | 200 |
| Final `/market/wallet/overview` | 200; 3 active books, primary 0.00 |
| Final ledger reconciliation | 54 entries, 27 transactions, 21 wallets, sum 0.00 |

The new regressions cover closed-book exclusion from the active overview,
real transaction provenance on close, test/closed book filtering in the
portfolio UI, and chart measurement on a narrow viewport.

## 8. Visual acceptance at 390 px

Captured with headless Chrome DevTools at an exact 390×844 CSS viewport, not
the preview panel. Every route reported `innerWidth=390`, page
`scrollWidth=390`, and no backend-mismatch banner.

| Route | Active books | Visual result |
|---|---:|---|
| `/#/wallet` | 3 | Primary 0.00, operator capital 20,000, allocated 20,000, clearing-funded 10,00,000, reconciled |
| `/#/portfolios/short` | 1 | Core short-term only; closed test book absent |
| `/#/portfolios/swing` | 1 | Swing 10,00,000 |
| `/#/portfolios/long` | 1 | Long-term 20,000 |

The 1440×900 captures also report `scrollWidth=1440` and the same book counts.
At 390 px, the portfolio-book and transaction tables keep their columns at
680 px and scroll inside their own containers; the page itself does not
overflow. This is a deliberate table behavior, not a hidden page overflow.

The valuation chart now measures its card (358 px at this viewport), uses a
mobile left axis margin, and does not draw an area trend for a single stored
snapshot. Before this fix the labels clipped and a single point looked like a
trend.

## 9. Database changes

New rows only; no historical financial row was deleted, reversed, merged or
re-pointed.

| Table | Change |
|---|---:|
| `wallets` | +1 (test book wallet, 0.00) |
| `portfolios` | +1 (closed test book) |
| `wallet_transactions` | +4 |
| `ledger_entries` | +8 |
| `portfolio_capital` | +2 |
| `portfolio_decisions` | +2 |
| `portfolio_lifecycle` | +2 |
| `portfolio_valuations` | +1 |
| `wallet_idempotency` | +4 |

Existing balances are unchanged: primary `0.00`, issuance `−1,320,000.00`,
clearing `2,001.68`, all acceptance and historical book wallets unchanged. The
historical ₹20,000 long-term transfer and its provenance are intact.

## 10. Remaining defects and dependencies

1. **Real session acceptance is blocked.** Both exchange authorizations are
   missing and the December 10 session is closed. Do not bypass this.
2. **Operator visual sign-off is pending.** The screenshots are supplied; the
   operator must accept them before closure is called complete.
3. The test book's `portfolio_capital` release row keeps the old synthetic
   reference. The code fix applies only to future closes.
4. The closed test book's wallet is still `status=active` with a zero balance.
   It is not a funding source, is not shown in normal views, and is an audit
   record. Marking it closed would be a separate lifecycle change.
5. The orphan, six acceptance books, acceptance funding residuals and clearing
   balance remain. No merge, archive, delete or transfer is authorized.
6. 390 px data tables scroll horizontally inside their cards; there is no page
   overflow. This is accepted as the table pattern, not as a sign-off of every
   column without a swipe.
7. The 2026-12-09 report's earlier "no successful live funding" limitation is
   closed by this test. Its other historical limitations remain.

## 11. Evidence

Directory: `novamarket/tmp/wallet_portfolio_final_acceptance_2026-12-10/`

| File | Contents |
|---|---|
| `finance-before.json`, `finance-after.json` | Read-only before/after financial snapshots |
| `deposit-response.txt`, `create-response.txt`, `close-response.txt`, `withdraw-response.txt` | Exact API responses and transaction IDs |
| `overview-final.json` | Three active books, reconciled, primary 0.00 |
| `reconcile-final.txt` | 54 entries, 27 transactions, 21 wallets, sum 0.00 |
| `final-tests.log`, `final-node-tests.log` | Regression output |
| `ui/wallet-390x844.png`, `ui/wallet-390x844-full.png` | 390 wallet viewport and full page |
| `ui/portfolios-short-390x844.png`, `ui/portfolios-swing-390x844.png`, `ui/portfolios-long-390x844.png` | 390 portfolio routes |
| `ui/*-390x844-full.png` | Full-page 390 evidence |
| `ui/*-1440x900.png` | Desktop regression captures |
| `ui/capture-390-summary.json`, `ui/capture-1440x900-summary.json` | Viewport, overflow, title and chart measurements |
| `ui/capture_390.py` | Reproducible Chrome DevTools capture script |

No evidence file contains the admin token or any credential.

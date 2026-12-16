# Wallet and Portfolio Mobile Visual Remediation — 2026-12-11

**Scope:** NovaMarket paper environment, 390×844 viewport. This work fixes the
two confirmed mobile visual defects and verifies the table-scroll requirement.
It changes frontend source and adds one test file. It changes no wallet,
portfolio, ledger entry, capital move, decision, authorization or order.

**Verdict: REMEDIATED — live visual acceptance PASS (2026-12-12).**
The two defects are fixed and verified with fresh screenshots and measurements
from the live host on 8035 through the live frontend on 5175. See §13 for the
final campaign and the new evidence set. Overall closure is not claimed: the
real-session evidence is still blocked (no NSE/BSE authorization). No financial
or runtime state changed.

## 1. Root causes

### 1.1 Wallet showed "No primary wallet"

Evidence: the withdrawn December 10 capture
(`tmp/wallet_portfolio_final_acceptance_2026-12-10/ui/capture-390-summary.json`)
contains:

- `"No primary wallet"`, `"— ledger accounts"`, `"Create primary wallet"`;
- `"0 primary"`, `"0 portfolio books"`, `"0 acceptance/test"`, `"0 clearing"`.

A second capture of the same page, a few minutes earlier in the same session
(`ui/capture-390-final.log`), shows the correct state: `"Primary wallet"`,
`"20 ledger accounts"`, `"₹ 0.00NC"`, primary `wal_fe93d738a8ee479c8dd28052f8f1509a`.

The database was never empty. There are two causes:

1. **Race in the capture.** The capture waited only for the static page title
   `"One primary wallet"`. That title renders before `/market/wallet/overview`
   answers, so the image was taken while `overview.data` was still `null`.
2. **UI defect.** The page treated `primary === null` as "no wallet exists". The
   header always printed "No primary wallet" and always offered "Create primary
   wallet" until data arrived. The body printed the empty state as soon as
   `loading` became false, and the internal-accounts card printed zero counts
   from an empty object. A loading, failed or shape-less response was therefore
   indistinguishable from a confirmed empty backend.

The earlier capture proves the race: the same build, database and route showed
the correct primary wallet when the request had completed.

### 1.2 Swing showed Dashboard tabs

The deep link was `#/portfolios/swing`. Nav ids are `portfolios/short`,
`portfolios/medium` and `portfolios/long`. `workspaceForPage()` matched
`portfolios/swing` against no workspace and fell back to `WORKSPACES[0]`, which
is Dashboard. The page content was correct (the horizon alias already maps
`swing` to the medium-term API horizon), but the tab bar and breadcrumb came
from the Dashboard workspace. The breadcrumb showed `"Portfolio"` instead of
`"Swing Trading Portfolio"`.

## 2. Fixes

### 2.1 Wallet readiness is explicit

`web/src/pages/walletOverview.ts` — new `walletOverviewState()`:

| Input | State |
|---|---|
| `needs_primary === true` from the API | `empty` |
| `primary_wallet` object present | `ready` |
| body present but neither | `unavailable` |
| no body, request loading | `loading` |
| no body, request failed or ended | `unavailable` |

`web/src/pages/Records.tsx` — `WalletPage`:

- The create action renders only when the state is `empty`, i.e. only when the
  backend explicitly confirms that no primary wallet exists.
- Loading shows `LoadingBlock`; unavailable shows an explicit
  "The primary wallet could not be confirmed" card with a retry action. Neither
  offers wallet creation.
- The header meta reads "Checking wallet…", "Wallet data unavailable" or
  "Primary wallet" instead of always saying "No primary wallet".
- The internal-accounts card renders only when a payload exists, so it never
  shows invented zero counts.
- The page publishes `data-wallet-state` for deterministic acceptance capture.

### 2.2 Portfolio routes always use Portfolio navigation

`web/src/nav.ts`:

- `portfolioSectionId()` maps route aliases: `day`, `short-term`, `short_term`
  → `short`; `swing`, `medium-term`, `medium_term` → `medium`; `long-term`,
  `long_term` → `long`.
- `activePageId()` uses the mapped id.
- `workspaceForPage()` returns the Portfolio workspace for any `portfolios`
  route, even for an unknown horizon, and never falls back to Dashboard.
- `titleForRoute()` uses the mapped id, so the breadcrumb is
  "Swing Trading Portfolio" on `#/portfolios/swing`.

The route is not hidden with CSS and no page content changed. `Portfolios.tsx`
only gains `data-panel="portfolio"` for capture readiness.

## 3. API and database identity checks

The controlled test stack ran on the same source tree as the live system:

| Item | Value |
|---|---|
| Frontend | `http://127.0.0.1:5176` (Vite dev, port 5176) |
| API origin | `http://127.0.0.1:8012`, instance `ba44c7cdb1a142f9a39f25274f7c6041` |
| UI version | `cd63315e8459` |
| Data source | consistent SQLite backup of `.runtime/nvm-final/data` |
| Auth mode | `local_admin`, explicit loopback admin token for this stack |

The frontend proxy target and the backend target were both port 8012, so the
page and the API used one database. Every database was copied with the SQLite
backup API over a read-only connection; no live database was written.

Financial comparison, live database, before and after the capture:

- 18 financial tables: identical count and SHA-256.
- 21 wallets: identical rows, balances and statuses.
- Ledger: 54 entries, identical.
- All counts match `finance-after.json` from 2026-12-10.

The live host (`127.0.0.1:8035`) kept running. The test API and Vite instances on
8012/5176 were started for the first capture and stopped after it. The live
frontend was later restarted on operator request for the live recapture in §10;
its process was replaced, not its source tree.

## 4. Before and after

| Screen | Before (2026-12-10, withdrawn) | After (2026-12-11) |
|---|---|---|
| Wallet | "No primary wallet", "— ledger accounts", "Create primary wallet" | "Primary wallet", "20 ledger accounts", `₹ 0.00` available cash, primary `wal_fe93…`, three active books, no create action |
| Swing | Dashboard tabs: Overview / Atrium / Market Overview; breadcrumb "Portfolio" | Portfolio tabs active on "Swing Trading"; breadcrumb "Swing Trading Portfolio"; Swing book `₹ 10,00,000.00` |
| Day Trading | Correct | Correct, unchanged: Core short-term book `₹ 0.00`, `-100.00%` |
| Long-Term | Correct | Correct, unchanged: long term book `₹ 20,000.00`, `0.00%` |

## 5. Screenshots

All are exact 390×844 CSS pixels, truncated to the viewport. Full-page copies
exist for the charts. The final, live-captured set is in the `live/` subfolder
(see §10); the same five files in the parent folder are the first snapshot pass.

- `tmp/wallet_portfolio_mobile_remediation_2026-12-11/wallet-390x844.png`
- `tmp/wallet_portfolio_mobile_remediation_2026-12-11/portfolios-short-390x844.png`
- `tmp/wallet_portfolio_mobile_remediation_2026-12-11/portfolios-swing-390x844.png`
- `tmp/wallet_portfolio_mobile_remediation_2026-12-11/portfolios-long-390x844.png`
- `tmp/wallet_portfolio_mobile_remediation_2026-12-11/wallet-table-scrolled-390x844.png`
- Matching `*-full.png` files.
- Measurements: `capture-390x844-summary.json`.

I opened every PNG directly. Results:

| Screenshot | Visible content | Result |
|---|---|---|
| Wallet | Portfolio tab bar, "Primary wallet", "20 ledger accounts", AVAILABLE CASH `₹ 0.00` NC, `wal_fe93d738a8ee479c8dd28052f8f1509a`, Deposit / Withdraw / Open ledger. No "No primary wallet", no "Create primary wallet". | **PASS** |
| Day Trading | Day Trading tab active, Core short-term book, `₹ 0.00`, `-100.00%` | **PASS** |
| Swing | Swing Trading tab active, breadcrumb "Swing Trading Portfolio", Swing book, `₹ 10,00,000.00`, `0.00%` | **PASS** |
| Long-Term | Long-Term tab active, long term book, `₹ 20,000.00`, `0.00%` | **PASS** |
| Table scrolled | Portfolio books table, 3 rows, right end of the table visible inside the card; first column scrolled out, STATE fully visible; "Recent transactions" below is also clipped by its own card | **PASS** |

The wallet capture waited for `data-wallet-state="ready"` and the
`AVAILABLE CASH` block, so it cannot repeat the December 10 race. The wallet
summary also contains the three books (`Core short-term book`, `Swing`,
`long term`) and their values.

## 6. Table horizontal scrolling

Table measured: "Portfolio books" on the wallet page, inside its card.

| Measurement | Value |
|---|---|
| Viewport width | 390 |
| Document `scrollWidth` before scroll | 390 |
| Document `scrollWidth` after scroll | 390 |
| `body.scrollWidth` | 390 |
| Card right edge | 375 |
| Table container client width | 358 |
| Table container scroll width | 680 |
| `overflow-x` | `auto` |
| `scrollLeft` start → end | 0 → 322 |
| Columns / rows | 6 / 3 |
| First column at start | BOOK at x=16 (visible) |
| Last column at start | STATE at x=607–696 (outside the container) |
| Last column at end | STATE at 285–374 (inside container right edge 374) |
| First column at end | BOOK at x=-306 (scrolled out, reachable by scrolling back) |

The table scrolls inside its card. The document stays 390 wide, so the page does
not overflow. Header and cell left edges stay aligned (cell lefts at end:
-306, -200, -33, 83, 184, 285 against the same column boundaries). The
navigation bar and card borders are not displaced.

## 7. Regression results

| Check | Command | Result |
|---|---|---|
| Node frontend tests, all 7 files | `node --test tests/*.test.ts` (run per file) | **170 passed, 0 failed** |
| TypeScript app typecheck | `npx tsc -p tsconfig.app.json --noEmit` | **exit 0** |
| `git diff --check` | — | **exit 0**, no whitespace errors |
| Live financial tables | read-only probe, before/after | **no change** |
| Live host and restarted frontend | health checks after the live capture | **8035 and 5175 both return 200** |

New tests:

- `only a confirmed backend empty flag may show the create-wallet state`
  (loading, error, empty body, ready, confirmed empty).
- `a portfolio deep link never falls back to Dashboard tabs` (swing alias,
  short/medium/long, unknown horizon, titles).

Not run: the Python suites and the frontend build. No Python source changed. The
build writes `web/dist`, which is a live artifact, so it was not overwritten.

## 8. Remaining limitations

1. **Live screenshot set restored.** The §10 PNG loss is closed: §13 captured a
   new live set in
   `tmp/wallet_portfolio_final_live_acceptance_2026-12-12/`. The older snapshot
   and first-pass sets are kept unchanged in their own folders.
2. **Admin token files disagree.** `.runtime/admin-token` holds a 64-hex value
   that the running host returns 401 for. The host accepts the
   `NOVACONTROL_ADMIN_TOKEN` value from the project `.env` (21 characters). The
   restarted frontend uses that value only in its process environment. No token
   value is recorded in this report or in any evidence file. The operator should
   align `.runtime/admin-token` with the host, or keep launching through the
   `.env` value, before the next restart.
3. **Wallet count label.** The overview reports "20 ledger accounts" while the
   database has 21 wallets. This is unchanged backend list semantics, not part
   of this fix.
4. **Operator acceptance.** The operator must accept or reject the five new
   screenshots in writing. This report does not declare visual acceptance.
5. **Real session.** Still blocked: no NSE/BSE authorization, no session rows,
   market closed. The plan in the final closure audit is unchanged.

## 9. Files changed

- `web/src/pages/walletOverview.ts` — `walletOverviewState()`.
- `web/src/pages/Records.tsx` — explicit loading, unavailable and empty states;
  create action gated on `needs_primary`; internal-accounts card gated on data;
  `data-wallet-state`.
- `web/src/nav.ts` — portfolio section aliases, Portfolio workspace fallback,
  route titles.
- `web/src/pages/Portfolios.tsx` — `data-panel="portfolio"`.
- `web/tests/wallet-overview.test.ts` — state-map, deep-link and alias-parity
  regression tests.
- This report, plus an addendum in
  `docs/WALLET_PORTFOLIO_FINAL_CLOSURE_AUDIT_2026-12-11.md`.
- Evidence scripts, logs and live screenshots in
  `tmp/wallet_portfolio_mobile_remediation_2026-12-11/`.
- `.runtime/web-5175.out.log` and `.runtime/web-5175.err.log` — startup logs of
  the restarted live frontend (no token values).

## 10. Live recapture after the frontend restart (2026-12-11)

After the operator asked for a live recapture, the live frontend was restarted
and the five screenshots were taken again from the live host.

### 10.1 Why the restart was needed

The running host on `127.0.0.1:8035` reported
`admin_credential_source: "environment"`. A direct exchange with the 64-hex
value in `.runtime/admin-token` returned **401**. The value in the project
`.env` (`NOVACONTROL_ADMIN_TOKEN`, 21 characters) returned **200**. The
long-running Vite process had started before that value was in use, so its proxy
injected a token the host refused.

### 10.2 What was done

1. Stopped the old Vite process on 5175 (PID 32188).
2. Started a new Vite process on 5175 with the host's accepted token in its own
   environment, `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035`, and the same
   `--host 127.0.0.1 --port 5175 --strictPort` arguments. Logs:
   `.runtime/web-5175.out.log` and `.runtime/web-5175.err.log`.
3. Confirmed the proxy exchange through 5175 returns
   `{"status":"ok","mode":"local-session","expires_in":3600}`.
4. Captured the five screenshots at 390×844 against 5175, so every API read came
   from the live host on 8035 and the live database.
5. Confirmed the live host and the new frontend are still healthy.

No token value is stored in the capture script, its log or this report. The
capture passed its exchange token through the environment only.

### 10.3 Live screenshots

**Result seen on the live host:**

- Wallet — **PASS**: "Primary wallet", 20 ledger accounts, `₹ 0.00`,
  `wal_fe93…`, three books, no create action.
- Day Trading — **PASS**: Core short-term book, `₹ 0.00`, `-100.00%`.
- Swing — **PASS**: Portfolio tabs with Swing Trading active,
  `₹ 10,00,000.00`, breadcrumb "Swing Trading Portfolio".
- Long-Term — **PASS**: long term book, `₹ 20,000.00`.
- Table scrolled — **PASS**: contained horizontal scroll.

Every image was opened directly. Every page reported
`document.documentElement.scrollWidth = 390`.

**File status:** these five live PNGs no longer exist. The recapture that ran
when the live stack stopped overwrote them with browser error pages. Those files
are kept in `live/failed-after-review/` and are not UI evidence. The first-pass
snapshot images in `tmp/.../` are intact. Run the capture again after the host is
restarted to restore the live set.

### 10.4 Live table measurements

| Metric | Value |
|---|---|
| Viewport / document `scrollWidth` | 390 / 390 |
| Table container client / scroll width | 358 / 680 |
| `scrollLeft` 0 → end | 0 → 322 |
| Columns / rows | 6 / 3 |
| Last column at end | STATE at 285–374, container edge 374 |
| First column at start | BOOK at x=16 |

### 10.5 Live financial comparison

Read-only probe of the live database immediately before and after the live
capture (`live/finance-before-live.json`, `live/finance-after-live.json`):

- 18 financial tables: **no changed tables**, identical count and SHA-256.
- 21 wallets: **identical** rows, balances and statuses.
- Ledger: **54 entries**, identical.
- All counts match the 2026-12-10 baseline.

The capture only used authenticated GET requests against the live host. It made
no API write call and changed no wallet, portfolio, ledger entry, capital move,
decision, authorization or order.

### 10.6 Post-review recapture: the live stack stopped

At about 01:29 the host on 8035 and the Vite server on 5175 both exited. The
Vite log shows `ECONNREFUSED 127.0.0.1:8035` from 01:29:10, then 5175 stopped
serving. Neither process was stopped by this work after the 00:40 restart, and
neither was started again: the host is the operator's process. A recapture that
ran at that moment produced five browser error pages. They are preserved in
`live/failed-after-review/` with their summary and log, and they replace nothing
that is still needed except the live PNG set itself. Start the stack again, then
rerun `capture_390.py` with `NM_CAPTURE_BASE`, `NM_CAPTURE_OUT` and
`NM_CAPTURE_ADMIN_TOKEN` as in §10.2.

## 11. No financial or runtime state changed

- No wallet, portfolio, ledger entry, capital move, decision, reconciliation,
  authorization or order record was created, changed or deleted.
- No funding, withdrawal or transfer was made.
- No API write endpoint was called. The capture only used authenticated GET
  requests.
- The live database was opened read-only. The test stack used a copy, which was
  deleted after the capture.
- The historical ₹20,000 transfer, the orphan wallet and the closed test book
  are untouched.
- The live host was never started, stopped or restarted. The live frontend was
  restarted once on operator request (§10.2) and later exited with the host
  (§10.6).
- No commit, push, deployment, migration or reset was made; the dirty worktree
  is preserved.

## 12. Review pass (2026-12-12)

A second read of the two changes removed four things and added three checks.
No financial behavior changed.

### 12.1 Simpler state mapping

`walletOverviewState` now takes `{data, loading}` only. The old `error` input
never changed the answer: with no body, an error was already `unavailable`.
The `Array.isArray` guard also went: an array body has no `primary_wallet`, so
it already fell through to `unavailable`.

### 12.2 Edge cases fixed

- **Real wallet beats a false empty flag.** A usable `primary_wallet.wallet_id`
  now wins over `needs_primary: true`. The old order could offer "Create primary
  wallet" while a wallet was on screen.
- **Wallet object without an id.** It is `unavailable`, not `ready`. The hero
  card and the deposit/withdraw actions need an id, so the page no longer
  renders a wallet with no id.
- **One error message, not two.** A failed first load showed the `ErrorBlock`
  banner and the unavailable card together. The banner now appears only when
  last-good data is still on screen; otherwise the detail is in the card.
- **Alias set.** The explicit 9-row portfolio alias table is gone. Nav now uses
  the same prefix rule as the page content: `day`/`short*` → `short`,
  `swing*`/`medium*` → `medium`, `long*` → `long`, unknown text unchanged,
  empty → `short`. A route such as `#/portfolios/swing-trading` now highlights a
  tab instead of leaving every tab inactive.

### 12.3 Tests now cover what matters

`web/tests/wallet-overview.test.ts` pins:

- loading, no body, `{}`, ready, empty;
- a real wallet over a contradictory empty flag;
- a wallet object with no id;
- `#/portfolios/` with empty and unknown sections, plus unknown titles;
- alias parity with the page content (`horizonSlug`) for 10 inputs, known and
  unknown;
- the API horizon (`short_term` / `medium_term` / `long_term`) agreeing with the
  active tab.

All 171 web tests pass; `tsc -p tsconfig.app.json --noEmit` exits 0;
`git diff --check` exits 0.

## 13. Final live visual acceptance (2026-12-12)

This section is the final acceptance campaign. It supersedes §10 as the current
live evidence. The earlier sections and their findings are preserved.

### 13.1 Preflight

Both services were stopped before this campaign. Ports 8035 and 5175 had no
listener, and both health checks returned `000`.

| Item | Value |
|---|---|
| Branch / HEAD | `feature/novamarket` / `f742379` |
| Dirty worktree | 218 entries, preserved; no commit, reset or checkout |
| API data directory | `.runtime/nvm-final/data` (unchanged) |
| Live database | `.runtime/nvm-final/data/novamarket.sqlite3` |
| API launcher | `.runtime/nvm-final/launcher.py` (host `127.0.0.1`, port `8035`) |
| Frontend | Vite on `127.0.0.1:5175`, `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035` |
| Autonomous host | Not started and not touched |

The API was started once with its existing launcher and `PYTHONPATH=src` so the
live worktree source is used. The frontend was started once on its usual port.
No second instance was created and no configuration, database path or credential
was changed. The launcher no longer needs `PYTHONPATH` (2026-12-12 fix); the
exact start commands are in `docs/LIVE_STACK_START.md`.

| Service | PID | Health |
|---|---|---|
| API 8035 | 13580 | `/health` = ok, instance `9a6a29ad9c1f…` |
| Vite 5175 | 17440 | `/` = 200; proxy exchange = 200 |

### 13.2 Evidence set

`tmp/wallet_portfolio_final_live_acceptance_2026-12-12/`:

- `wallet-390x844.png`, `portfolios-short-390x844.png`,
  `portfolios-swing-390x844.png`, `portfolios-long-390x844.png`,
  `wallet-table-scrolled-390x844.png` and their `*-full.png` copies.
- `capture-390.log`, `capture-390x844-summary.json`.
- `console-network.json`, `console-network.log`.
- `health-8035.json`, `market-status.json`, `api-8035.log`, `web-5175.log`.
- `finance-before.json`, `finance-after.json`, `ledger-balance.json`.
- `ledger_balance_check.py`, `capture_console_network.py`, `acceptance.json`.

Every image was opened directly. A file on disk was not treated as a PASS.

### 13.3 Results

| Scenario | Result | Seen on the image |
|---|---|---|
| Wallet overview | **PASS** | “Primary wallet”, 20 ledger accounts, `₹ 0.00`, `wal_fe93…`, three books, no create action |
| Day Trading | **PASS** | Day Trading tab active, Core short-term book, `₹ 0.00`, `-100.00%` |
| Swing Trading | **PASS** | Swing Trading tab active, Swing book, `₹ 10,00,000.00`, `#/portfolios/swing` opened with the Portfolio tabs |
| Long-Term | **PASS** | Long-Term tab active, long term book, `₹ 20,000.00` |
| Horizontal table scrolling | **PASS** | Contained scroll, last column reachable, page width stayed 390 |

Wallet state checks: `data-wallet-state="ready"`, no “Create primary wallet”
text, no duplicate error block, and no last-good banner. The loading,
unavailable and stale-refresh paths were not triggered live because that needs
a failing API. They are covered by the state tests and the §12 code review.

Table measurements: container 358 / 680, `overflow-x: auto`, `scrollLeft`
0 → 322, 6 columns, 3 rows, STATE column at 285–374 inside the 374 container
edge, document `scrollWidth` 390 before and after.

Console and network: zero HTTP responses at 400 or above, zero failed requests.
The wallet page logged only Vite connect messages and the React DevTools notice.

### 13.4 Financial integrity

Read-only probe before and after the capture:

- 18 financial tables: **no changed tables**, same count and SHA-256.
- 21 wallets: **identical** rows, balances and statuses.
- Ledger: **54 entries**, unchanged.
- Ledger signed sum: **0 paise**; no unbalanced transaction.
- All counts match the 2026-12-10 baseline.
- No transaction, transfer, capital movement, decision, order, fill or position
  was created. No mutation API was called and no portfolio was funded or closed.

### 13.5 Regression

- All 171 frontend tests pass.
- `tsc -p tsconfig.app.json --noEmit` exits 0.
- `git diff --check` exits 0.
- No source file was changed for this campaign.

### 13.6 Verdict

| Acceptance area | Verdict |
|---|---|
| Wallet overview | **PASS** |
| Day Trading | **PASS** |
| Swing Trading | **PASS** |
| Long-Term | **PASS** |
| Horizontal table scrolling | **PASS** |
| Frontend tests | **PASS** |
| TypeScript | **PASS** |
| Financial integrity | **PASS** |
| Overall visual acceptance | **PASS** |

Overall closure is still not declared: the real-session acceptance remains
blocked by the missing NSE/BSE authorization and closed market. This campaign
stops here.

## 14. Loading and unavailable state evidence (2026-12-12)

These states need a failing API, so they were captured on a separate frontend
that does not touch the live stack.

- Frontend: second Vite server on `127.0.0.1:5177`.
- API origin: `http://127.0.0.1:8099` (closed; nothing listening).
- Live stack: API 8035 and UI 5175 kept running and healthy throughout.
- Method: CDP Fetch paused `GET /market/wallet/overview` to hold the loading
  state, then failed that request with `ConnectionRefused` to render the
  unavailable state.

Evidence in `tmp/wallet_portfolio_state_capture_2026-12-12/`:

- `wallet-loading-390x844.png` — meta “Checking wallet…”, “Reading the primary
  wallet…” skeleton, no create action.
- `wallet-unavailable-390x844.png` — page top, meta “Wallet data unavailable”.
- `wallet-unavailable-card-390x844.png` — the single unavailable card:
  “The primary wallet could not be confirmed”, one explanation, one
  “Retry the wallet” button.
- `wallet-states.json`, `state-acceptance.json`, `finance-check.json`,
  `capture_wallet_states.py`.

Duplicate-message check on the unavailable DOM:

| Check | Result |
|---|---|
| Card title “The primary wallet could not be confirmed” | 1 |
| `.error-block` elements (the “Could not load this surface” banner) | 0 |
| “Retry the wallet” buttons | 1 |
| “Create primary wallet” buttons | 0 |
| Verdict | **PASS — one message only** |

The page also shows the identity guard banner “Wrong backend connected”,
because `/health` is unreachable on the closed port. That is a separate
page-level warning about the whole backend, not a second copy of the wallet
error. No wallet record, ledger entry or live service was touched.

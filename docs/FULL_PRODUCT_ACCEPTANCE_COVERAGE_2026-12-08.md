# NovaMarket Full-Product Acceptance Coverage — 2026-12-08

**Audit window:** 2026-12-08 (IST), against worktree branch `feature/novamarket`, HEAD `f742379`.
**UI:** `http://127.0.0.1:5175` (Vite dev server, PID 10972).
**API:** `http://127.0.0.1:8035` (PID 21196); `/health` returned **200** throughout.
**Method:** read-only baseline capture, desktop and mobile route sweeps, API/UI reconciliation, safe interaction probes, and controlled fixes followed by targeted live rechecks.

This document records **what was actually exercised**. It does not infer that an untested action works because its endpoint exists.

## 1. Surface inventory

The product is organised as **9 workspaces and 44 navigable page routes** from `web/src/nav.ts` and `web/src/App.tsx`.

| # | Workspace | Pages |
|---|---|---|
| 1 | Dashboard | Overview, Atrium, Market Overview |
| 2 | Markets | Top 20 / Bottom 20, OrderBlock, TradingWatch, Watchlists |
| 3 | Research & Predictions | Prediction Workspace, Forecasts, Prediction Intelligence, Forecast Optimization, Prediction Evaluation, Financial Research, Multi-Agent Intelligence |
| 4 | Trading | Manual Trading, Paper Trading, Strategies, Risk Management, Backtesting |
| 5 | Portfolio | NovaCoin Wallet, Day Trading, Swing Trading, Long-Term, Autonomous Management, Risk Intelligence, Analytics, Optimization, Transactions, Ledger |
| 6 | Strategies & Automation | Autonomy, Shadow Mode, Adaptive Learning, Adaptive Intelligence, RL Research, Reward Evaluation, RL Training |
| 7 | Data & Intelligence | Asset Discovery, Market Events, Event Intelligence |
| 8 | Notifications | Notifications, Activity and Audit |
| 9 | Settings & System | Settings, Service, System Health |

**Route loads:** 44 desktop + 44 mobile = **88 page loads**. All 44 routes produced their expected page shell and content on both viewports when allowed to settle. No route was missing, mis-dispatched, or stuck at a generic “surface not found” after rechecks.

## 2. Page-level coverage

Legend: **PASS** = page rendered and its read surfaces behaved; **PASS\*** = loaded only after a longer wait and is called out as slow; **PARTIAL** = page loaded but its acceptance criterion is data-blocked or a confirmed visual issue remains; **NOT EXERCISED** = no write or irreversible action was attempted.

| # | Route | Page | Desktop | Mobile | Interaction / note |
|---:|---|---|---|---|---|
| 1 | `dashboard` | Overview | PASS | PASS | Financial cards, portfolio tabs, quotes, watchlist, alerts; no mutation |
| 2 | `atrium` | Atrium | PASS | PASS | Interactive facility map; read-only layout |
| 3 | `market` | Market Overview | PASS | PASS | Search, Gainers, Losers, All stocks, Reset, Next/Previous, 3 pages |
| 4 | `rankings` | Top 20 / Bottom 20 | PARTIAL | PARTIAL | Exclusions, filters; **3/20 top and 3/20 bottom** because 98 companies are stale |
| 5 | `orderblock` | OrderBlock | PASS\* | PASS | Search, Clear filters; initial desktop render needed ~20 s |
| 6 | `tradingwatch` | TradingWatch | PASS\* | PASS | Momentum filters, Replay Play/Pause; initial desktop render needed ~20 s |
| 7 | `watchlists` | Watchlists | PASS | PASS | New-watchlist modal: blank Create disabled, named Create enabled, Cancel |
| 8 | `predictionworkspace` | Prediction Workspace | PASS | PASS | Empty by design until an instrument is chosen; no forecast generated |
| 9 | `forecasts` | Forecasts | PASS | PASS | Horizon/status surfaces; no forecast or training run |
| 10 | `predictionintel` | Prediction Intelligence | PASS | PASS | Read-only evidence/model surfaces |
| 11 | `forecastoptimization` | Forecast Optimization | PASS | PASS | Read-only selection/optimization surfaces; no run |
| 12 | `evaluation` | Prediction Evaluation | PASS | PASS | Read-only evaluation surfaces |
| 13 | `financialresearch` | Financial Research | PARTIAL | PARTIAL | Research store and completed-with-warnings state; companion overlays metric cards on mobile |
| 14 | `multiagent` | Multi-Agent Intelligence | PARTIAL | PARTIAL | Read-only agent/conflict surfaces; companion overlays metric cards on mobile |
| 15 | `manualtrading` | Manual Trading | PASS | PASS | Search RELIANCE, select `XNSE:RELIANCE`; Preview stays disabled until selection and was **not clicked** |
| 16 | `paper` | Paper Trading | PASS | PASS | 11 fills / 0 open orders; order history only |
| 17 | `strategies` | Strategies | PASS | PASS | Signal and strategy catalogue; no strategy creation/run |
| 18 | `risk` | Risk Management | PASS | PASS | Policies/decisions read-only; no risk assessment submitted |
| 19 | `backtesting` | Backtesting | PASS | PASS | Existing runs and controls; no backtest created |
| 20 | `wallet` | NovaCoin Wallet | PASS | PASS | 17 wallets, 50 transactions, 42 ledger entries; no deposit/withdraw |
| 21 | `portfolios/short` | Day Trading | PASS | PASS | 7 books; book modal blank Create disabled; wallet picker now identifies each wallet |
| 22 | `portfolios/medium` | Swing Trading | PASS | PASS | Book 1,000,000 cash; no new book or rebalance |
| 23 | `portfolios/long` | Long-Term | PASS | PASS | Legitimate empty state; no long-term book exists |
| 24 | `portfoliomanagement` | Autonomous Management | PASS | PASS | Read-only management cycle history; no cycle started |
| 25 | `riskintelligence` | Risk Intelligence | PASS | PASS | Portfolio risk overview and alerts read-only; no assessment |
| 26 | `analytics` | Analytics | PASS | PASS | Portfolio summary and performance tables |
| 27 | `optimization` | Optimization | PASS | PASS | Read-only optimization surfaces; no run |
| 28 | `transactions` | Transactions | PASS | PASS | 50 transactions; filters and count |
| 29 | `ledger` | Ledger | PASS | PASS | 42 entries; balances reconcile to wallet balances |
| 30 | `autonomy` | Autonomy | PASS | PASS | Runtime, lease, controls; **no approach/pause/resume/step** |
| 31 | `shadow` | Shadow Mode | PASS | PASS | 2 sessions; no start/pause/cancel |
| 32 | `learning` | Adaptive Learning | PASS | PASS | 4 experiments; approval queue empty; no approval |
| 33 | `adaptive` | Adaptive Intelligence | PASS | PASS after fix | Mobile overflow was 390→405 px; fixed and verified 390/390 |
| 34 | `rlresearch` | RL Research | PASS | PASS | Virtual book read-only; no step/episode |
| 35 | `rewards` | Reward Evaluation | PASS | PASS | 4 configurations, 5,023 results; no evaluation |
| 36 | `rltraining` | RL Training | PASS | PASS | 6 runs; no training start |
| 37 | `discovery` | Asset Discovery | PASS | PASS | 126 candidates; no discovery cycle |
| 38 | `events` | Market Events | PASS | PASS | 200 events; no ingestion/fetch |
| 39 | `eventintelligence` | Event Intelligence | PASS | PASS | 198 unverified / 0 conflicted; no assessment |
| 40 | `notifications` | Notifications | PASS | PASS | Alerts/inbox read-only; dismissal is local UI only |
| 41 | `activity` | Activity and Audit | PASS | PASS | 1,000 audit rows / 40 activity rows |
| 42 | `settings` | Settings | PASS | PASS | Settings forms read; no save |
| 43 | `service` | Service | PASS | PASS | Host status, dependencies, lifecycle; no control action |
| 44 | `health` | System Health | PASS | PASS | 9/9 declared dependencies available; 60 capability records |

## 3. Route-sweep results and stress conditions

- **Desktop:** 44 routes captured at 1440×900. The first burst produced **23 HTTP 429 responses** and five visible rate-limit pages (`rltraining`, `discovery`, `events`, `eventintelligence`, `notifications`), plus a partially loaded `rewards` page. Rate limit is **120 requests / 60 seconds**. This was an **audit-burst artifact**, not a route defect: all six pages loaded cleanly after a normal wait; direct rechecks were 200 with full tables.
- **Mobile:** 44 routes captured at 390×844. **243/243** API responses observed were 200 and no 429s occurred.
- **Slow primary desks:** OrderBlock and TradingWatch needed more than the sweep’s 2.3 s settle window; at ~20 s they showed the full board (desktop order block page ~7,360 px, TradingWatch ~18,732 px). Their direct API responses were ~2.6 s and ~2.7 s, but the full page render is materially slower.
- **Mobile page heights:** Market Events ~27,680 px; TradingWatch ~22,870 px; Autonomy ~13,891 px; OrderBlock ~10,779 px; Rewards ~10,026 px; Multi-Agent ~9,781 px. These are dense read surfaces, not missing states.
- **Companion:** visible on 37 desktop routes and 23 mobile routes. On 19 mobile routes its box intersects metric-card rectangles; no BUTTON/INPUT/TEXT/HEADING control interception was observed, but it visibly covers card surfaces. This remains open (FD-08).
- **Visible token leaks:** no literal `undefined`, `NaN`, `null` or `[object Object]` was found in desktop body text. Mobile OrderBlock contains the explanatory sentence “Missing inputs remain null.”, which is intentional copy.
- **Page-level overflow:** none after the Adaptive fix; desktop’s apparent −9 px is the scrollbar/gutter difference (`clientWidth 1431` vs `innerWidth 1440`), not horizontal overflow.

## 4. Interaction coverage

| Flow | What was exercised | Result |
|---|---|---|
| Market board | Gainers, Losers, All stocks, search `RELIANCE`, empty search, Reset, Next, Next, Previous | PASS. Filter rows matched signs; page 2 began at ITC, page 3 at ABB; empty search showed the designed empty state |
| Manual ticket | Search `RELIANCE`, choose `XNSE:RELIANCE` | PASS. Preview disabled before selection, enabled after; **not submitted or previewed** |
| Watchlists | New watchlist modal, blank name, valid name, Cancel | PASS. Create disabled when blank; enabled after a name; no list created |
| Portfolio book | New book modal, wallet picker, Cancel | PASS. Create disabled with blank name/wallet; wallet options now carry an 8-char wallet ID; no book created |
| OrderBlock | Search `NO_SUCH_SETUP_XYZ`, Clear filters | PASS. Filter state and recovery behaved |
| TradingWatch | Replay Play, Pause | PASS. Play/Pause state changed; no write |
| Auth | Sign out, 401 probe, reload, sign in with active server token | PASS. Sign-out produced 401 and persisted across reload; sign-in restored 200 and `API connected` |
| Auth credential hint | `.runtime/admin-token` was refused; active `NOVACONTROL_ADMIN_TOKEN` succeeded | **Configuration drift, not a broken auth boundary.** Hint fixed to name the running API’s configured token rather than a stale file |

## 5. Read-only API and financial reconciliation

Selected authenticated payloads were captured under `tmp/full_product_real_user_acceptance_2026-12-08/api-*.json`.

- `/market/overview`:
  - `portfolio_value_inr` **1,139,998.62** = sum of all seven portfolio valuations.
  - `portfolio_invested_inr` **2,000.30**, `portfolio_cash_inr` **1,137,998.32**, `portfolio_pnl_inr` **−1.35**, `portfolio_return_pct` **−0.00**.
  - `wallet_balance_inr` **999,182,001.68**; all wallets sum to **1,000,320,000.00**; portfolio wallets total **1,137,998.32**; the difference is the intended exclusion of portfolio wallets. The aggregate still includes the paper clearing wallet **999,002,001.68**. Copy now says “non-portfolio”, not “non-system”.
  - One holding, `XNSE:ACCEPT`, is **stale=true / fixture_priced=true**, priced 2026-11-20 at 133.72. The portfolio page now discloses that marks are stale or fixture-priced.
- Wallet ledger:
  - `pfw_311980...` balance 17,998.32; ledger entries reconcile (20,000.00 credit, 2,000.90 debit, 0.78 debit).
  - `pfw_market_clearing` balance 999,002,001.68; ledger entries reconcile.
  - `wal_...` balance 0.00; ledger entries reconcile.
- Market:
  - Catalogue 4,949 listings / 2,476 unique stocks; 104 stocks (154 listings) have quotes; 2,372 stocks have no stored quote.
  - Advance/decline **86/18**; average move **+4.06%**; index snapshot **2026-11-05** with quote freshness shown per row.
  - Gainers filter returned 129 positive listings covering 86 unique stocks; Losers returned 25 negative listings covering 18 unique stocks. The difference is listing-level rows vs unique-stock counters, not a wrong sign.
- Rankings:
  - `latest_ranking_at` 2026-12-08T08:40:29Z; `market_data_at` 2026-12-04T03:45:00Z.
  - **3 top / 3 bottom / 3 eligible / 98 excluded companies / 123 excluded listings**; every exclusion is `STALE_DATA` (“newest bar 2026-12-02T03:45:00+00:00 is older than 5 days”); 17 of 20 slots unavailable on each side. Ingestion is configured **off**.
- OrderBlock / TradingWatch:
  - Both report `coverage.eligible=127`, `instruments_with_bars=150`, `analysed=127`, `complete=true`, `data_state=stored_ohlcv`, `live=false`.
  - That “eligible” means “has enough validated closed bars for this desk”, **not** the rankings’ 5-day freshness gate. The two labels are currently easy to confuse (FD-09).

## 6. Tests and checks actually run

- `cd web && npm run build` — **PASS** after the fix group. Vite warned that the bundle exceeds 500 kB and that `api.ts` is both statically and dynamically imported; these are existing build warnings, not failures.
- No backend source was changed by this audit; no backend test suite was run.
- The prior Top 20 / Bottom 20 remediation test/suite claims were not re-run. This audit verified the live UI/API state, not the historical test count.

## 7. Not exercised, and why

The following were **not** run because they can mutate paper financial state, create approvals/orders, or change operating configuration, and no isolated disposable second NovaMarket environment was available:

- Manual order **preview** or **submit** (`/market/manual/preview`, confirmation), any buy/sell.
- Wallet deposit, withdrawal, transfer, adjustment, reversal or reconciliation.
- Portfolio/book creation, funding, rebalance application, status pause/resume.
- Risk assessment, strategy creation/run, backtest creation.
- Autonomy activation, pause, resume, step, approval or recovery; shadow session start/pause/cancel.
- Discovery cycle, forecast generation/training/optimization, RL step/training, reward evaluation, learning approvals.
- Event ingestion or intelligence assessment, notification mutation.
- Service controls, settings save, broker/ledger/financial operations.

No real or paper order, fill, wallet mutation, ledger change, capital change, holding change, broker activity, approval bypass, or trading authorization was performed.

## 8. Evidence index

Base directory: `novamarket/tmp/full_product_real_user_acceptance_2026-12-08/`

- `sweep-desktop.json`, `sweep-mobile.json` — 44-route measurements, network, console, controls, overflow, companion.
- `screens/desktop/` — 44 desktop PNGs; `screens/mobile/` — 44 mobile PNGs.
- `probe2-{rewards,rltraining,discovery,events,eventintelligence,notifications}.json` — post-burst reloads.
- `api-*.json` — authenticated market, portfolio, wallet, ranking and data-status payloads.
- `market-pagination.json` / `market-pagination.png` — filter and pagination trace.
- `safe-workflows.json` — modal validation, manual search/selection, OrderBlock filter, TradingWatch replay.
- `auth-scenario.json` / `auth-scenario.png` — sign-out, 401, reload persistence.
- `auth-signin-env.json` — active-credential sign-in result (no credential value retained).
- `post-fix-check.json` / `post-fix-*.png` — live verification of the fixed Delta/overflow/wallet surfaces.
- `companion-mobile.json` — companion geometry and card intersections.
- `*.mjs` — reproducible audit scripts (read-only except for the auth session exchange and safe modal clicks).

## Addendum — FD-08 / FD-09 closure coverage (2026-12-08)

This addendum adds the two residual defect checks without replacing the original
44-route / 56-payload audit record.

| Coverage item | Result |
|---|---|
| 44 routes at 1440×900 | **44/44 rendered**; 0 companion metric/control/text/chart intersections; 0 invisible hitboxes; 0 page overflow. |
| 44 routes at 390×844 | **44/44 rendered**; 0 companion metric/control/text/chart intersections; 0 invisible hitboxes; one pre-existing `rlresearch` SVG overflow. |
| 19 previously affected routes at 390, 360, 375 | **0 intersections at all three widths**; hidden companion center hits page content on every hidden route. |
| Representative 768, 1280, 1440 | **0 intersections** on all seven routes at each size. |
| Companion lifecycle | Scroll, route change, resize, dynamic text, hide/show, recovery, wheel, tap and synthetic drag checked; no protected hit in focused checks. |
| FD-09 live API/UI | Market 2,476/4,949; quoted 105/155; gainers 84/125; losers 21/30; rankings 101 considered/3 fresh companies/4 listings/127 observations/98+123 excluded; desks 128/151. All labels map to explicit API fields. |
| Stale/freshness visibility | `STALE_DATA · 98`, 123 excluded listings and the five-day gate explanation remain visible. |

Not changed or newly accepted: 98 stale companies, Top/Bottom 3 of 20, disabled
ingestion, stale/fixture portfolio marks, and all financial write workflows. No
financial state was changed and no commit/push/deploy/migration occurred.

Evidence: `tmp/novamarket_fd08_fd09_remediation_2026-12-08/`.

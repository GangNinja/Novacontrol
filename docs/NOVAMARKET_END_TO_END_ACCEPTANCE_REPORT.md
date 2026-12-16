# NovaMarket End-to-End Acceptance Report

Date: **2026-12-02**; final milestone closure **2026-12-05**  
Runtime verification: **2026-12-04** (health/UI) and **2026-12-05** (isolated API 8035 / Vite 5174)  
Audit started: `2026-12-02T08:41:17Z`  
Branch: `feature/novamarket`  
**Overall acceptance: CONDITIONALLY ACCEPTED — engineering milestones verified; live manual fill and live wallet cash consolidation remain externally blocked.**  
SMTP verification: **PASS** — one authorized provider-accepted message was confirmed received in the inbox on 2026-12-04; see §17.

This report distinguishes code/build checks from real-user operation. A passing
unit test is not recorded as a passing UI workflow.

> **2026-12-04 runtime addendum:** the feature API/UI were run against an
> isolated copy of the market store. Rankings and ingestion were visually
> verified; health-state reporting defects were found. See §15. A second run
> fixed and re-exercised all five states; see §16. This does not change the
> product-wide **NOT ACCEPTED** verdict.

> **2026-12-05 final milestone addendum:** model-backed predictions, the
> manual paper-trading lifecycle, wallet ledger reconciliation and the
> product-wide browser/restart pass were executed. Predictions, ledger and
> automated execution close; a live browser fill remains impossible on a
> closed exchange and live cash consolidation still needs the operator's
> classification/allocation decision. See §18. The prior NOT ACCEPTED verdict
> is superseded only to the extent stated there.

## 1. Environment and preconditions

| Item | State |
|---|---|
| API listener | No NovaMarket listener existed. Root `main` NovaControl PID 5188 on 8022 was a concurrent session and was preserved; the isolated feature API ran on 8033 and was stopped after capture. |
| Web listener | Isolated feature Vite UI on 5173; stopped after capture. |
| Isolated acceptance database | `.runtime/nvm-runtime-acceptance/data`, copied from the feature store; source SQLite size/mtime unchanged. |
| Approved SMTP test recipient | Persisted notification address; explicitly authorized by the operator on 2026-12-04 and masked in evidence |
| Authorized paper session | not started |
| Main store | `data/novamarket.sqlite3` (initial read-only inspection; 2026-12-02 repair appended bars and ranking snapshots only) |
| Existing processes | Root 8022, its Node helper and Chrome profile preserved; the isolated feature API/Vite were stopped after capture. |
| Secrets | not printed; `.env` values were not read |

The original 2026-12-02 pass did not submit a paper order, send email, start a
session or mutate financial data. The 2026-12-04 health addendum used an
isolated copy and still did not submit an order, send email or start a session.
The separate 2026-12-04 SMTP closure (§17) sent exactly one operator-authorized
test message and did not touch financial data.

## 2. Workflow acceptance matrix

| # | Workflow | Result | Evidence / reason |
|---:|---|---|---|
| 1 | Open dashboard, inspect market status | **PARTIAL (runtime)** | Rankings page loaded against the isolated API; dashboard itself was not inspected. |
| 2 | Load Top 20 and Bottom 20 | **PASS (data and UI, 2026-12-04)** | NSE 20 top / 18 bottom from 100 eligible; BSE 16 top / 2 bottom from 26 eligible. Missing slots are reported, not padded. Counts, labels and the excluded stale row were rendered in the isolated runtime. |
| 3 | Search an instrument | **NOT RUN** | Requires running UI/API. |
| 4 | Open instrument details and history | **NOT RUN** | Requires running UI/API. |
| 5 | Trigger a data refresh | **NOT RUN** | Would mutate the store/provider state; not authorized. |
| 6 | Inspect ingestion health/provider failures | **PASS (runtime, 2026-12-04)** | Disabled, starting, healthy, degraded, failed and stopped were exercised with real API/report data and the Vite UI. Universe 150/history survive disable and restart; coverage and timestamps reconcile. |
| 7 | Run an available prediction | **NOT RUN** | No active model/runtime verified. |
| 8 | Inspect prediction details/evaluation | **NOT RUN** | No persisted forecast created. |
| 9 | Open research/strategy workflows | **NOT RUN** | Routes exist; no UI session. |
| 10 | Create/inspect a watchlist | **NOT RUN** | Would mutate store; no isolated DB. |
| 11 | Open manual trading | **NOT RUN** | No UI session. |
| 12 | Submit valid paper order in isolated environment | **NOT RUN** | No isolated environment or authorization. |
| 13 | Test rejected/invalid orders | **NOT RUN** | No isolated environment. |
| 14 | Inspect holdings/positions | **READ-ONLY PARTIAL** | Portfolio rows read directly; UI not exercised. |
| 15 | Verify wallet debits/credits/ledger | **PASS (read-only reconciliation)** | All 18 wallets balance to ledger; ledger sums to zero. No transaction executed. |
| 16 | Verify portfolio P&L/transaction history | **PARTIAL** | 8 portfolios and 21 transactions read; UI not exercised. |
| 17 | SMTP configuration and delivery | **PASS (runtime, 2026-12-04)** | DNS, STARTTLS/TLSv1.3 and auth `235` verified; one authorized test accepted `250 2.0.0 OK`; provider response/Message-ID recorded; operator confirmed inbox receipt. |
| 18 | Inspect autonomy without starting a session | **PARTIAL** | Host unit tests pass; no live service inspected. |
| 19 | Restart/recovery in controlled environment | **PASS (isolated health runtime)** | Isolated API was disabled, re-enabled, stopped by config and restarted; the health sidecar retained the last success and a completed report. Host-lease recovery was not exercised. |
| 20 | Navigate every redesigned workspace | **NOT RUN** | Build passes; no browser walkthrough. |
| 21 | Verify every visible button/action/route | **NOT RUN** | No browser walkthrough. |
| 22 | Error/empty/offline/loading states | **PASS for health states; PARTIAL for whole app** | Starting, disabled, healthy, degraded, failed and stopped health states rendered. Full app empty/offline states were not all exercised. |
| 23 | Responsive layouts | **NOT VERIFIED** | CSS breakpoint added; not visually checked. |
| 24 | No console errors/API failures/unhandled exceptions | **PARTIAL** | Rankings browser console/network showed successful API calls and no page exception; the rest of the app was not exercised. |

## 3. Top 20 / Bottom 20 verification

**2026-12-02 repair addendum.** The earlier failure was an operational
configuration, not ranking arithmetic: `data_providers: []`, `universe: []` and
`ingestion.enabled: false`. Yahoo daily ingestion is now enabled with an hourly
worker and a universe derived from stored daily series. A bounded real refresh
inserted 2,756 bars; 149/150 tracked instruments now have a 2026-12-02 bar. The
exception is `XNSE:ACCEPT`, a fixture-only instrument with no Yahoo symbol.

Current persisted ranking evidence:

| Exchange | Generated | Scanned | Eligible | Top | Bottom | Excluded | Market data |
|---|---|---:|---:|---:|---:|---:|---|
| NSE | 2026-12-02T14:19:03Z | 127 combined | 100 | 20 | 18 | 1 | 2026-12-02T03:45:00Z |
| BSE | 2026-12-02T14:19:03Z | 127 combined | 26 | 16 | 2 | 0 | 2026-12-02T03:45:00Z |

`uni_ranking_entries` now contains 56 rows. NSE Bottom is 18 because only 18
instruments scored at or below the -20 threshold; BSE cannot fill 20 slots from
its 49 tracked instruments. `slot_report` names every unavailable slot. The
five-day freshness gate was not changed.

Conclusion: lists load from fresh bars without padding or invented values.
BSE breadth remains data-limited. **Top/Bottom data acceptance: PASS; UI
rendering: NOT VERIFIED in the original pass; see the runtime addendum below.**

**2026-12-04 runtime addendum.** The isolated feature API returned NSE
Top 20 / Bottom 18 / excluded 1 with 100 eligible, and BSE Top 16 / Bottom 2 /
excluded 0 with 26 eligible. The live UI rendered those counts, the “bar 2 days
ago” / “ranked 2 days ago” labels, and the excluded `XNSE:ACCEPT` row. The
API slot reports are exact: NSE Bottom 2 of 20 slots unavailable, BSE Top 4 of
20, BSE Bottom 18 of 20. **Top/Bottom UI acceptance: PASS for counts, labels
and exclusions; PARTIAL because non-empty slot shortfalls are not rendered.**

## 4. Prediction verification

- Focused prediction/forecast suite: `180 passed` together with wallet tests
  (including 57 subtests).
- No forecast was created in an authorized runtime, so model availability,
  persisted output, confidence, historical accuracy and UI rendering are
  **NOT VERIFIED**.
- The Prediction Workspace still limits instrument search to the first 200
  catalogue rows (register `NM-PW-PRD-001`).
- No fallback model or invented confidence was observed in code review.

**Prediction acceptance: FAIL / NOT VERIFIED.**

## 5. Manual trading verification

- Manual trading code routes preview and submission through the existing
  `/market/manual/preview` and `/market/manual/orders`, then NM-08 risk and
  NM-10 paper execution. No separate execution engine was added.
- No order was previewed or submitted. Insufficient funds, stale quote, session
  closure, duplicate submission and sell-beyond-inventory were not exercised
  end-to-end.
- The ticket depends on the fragmented portfolio-wallet model; the operator
  wallet is ₹0.00.

**Manual trading acceptance: FAIL / NOT VERIFIED.**

## 6. Data ingestion verification

- The persisted configuration now enables Yahoo, sets an hourly poll and allows
  closed-market cycles. The worker still starts only through the existing
  service `enable()` path; no second scheduler was added.
- When the configured universe is empty, the service derives it from instruments
  that already have stored daily bars. A controlled live startup reported
  `running=true`, `universe_size=150`, `universe_source=tracked_daily_bars` and
  an empty `ingestion_error`; the first cycle was `starting` when the check
  ended.
- A bounded real refresh over 150 tracked instruments completed with zero
  provider failures, inserted 2,756 bars and rejected none. The one remaining
  stale instrument is fixture-only `XNSE:ACCEPT`.
- `GET /market/data/status` now returns `ingestion_health`; Rankings shows it.
- Freshness gates were not weakened.

**2026-12-04 runtime addendum.** On an isolated copy, pre-enable status was
lifecycle `disabled` / data health `stopped` / universe 150. Enabling produced
lifecycle `running` and a real first cycle: **150 requested, 149 succeeded, 1
unavailable (`XNSE:ACCEPT`), 83 bars inserted, 31,278 duplicates, 0 rejected,
149 quotes, 0 provider failures**, finished at `03:00:59Z`. Health was
`degraded` with only `no provider supported it`. A disable/re-enable recovery
cycle produced **150 requested / 95 succeeded / 54 skipped (no quote needed) /
1 unavailable**, 0 inserted, 0 rejected, 0 provider failures. The Rankings
banner visibly showed starting, degraded, unavailable (after disable) and
starting/degraded recovery. The disabled state is misreported as unavailable,
and starting timestamps are taken from provider probes; see §15. The second
run fixed and re-verified every state; see §16.

**Ingestion acceptance: PASS (data/worker and health-state UI, runtime-verified 2026-12-04).**

## 7. SMTP verification

- Fixed: host CLI now calls `load_dotenv()` before configuration.
- Fixed: status includes value-free `smtp_diagnostics`.
- 2026-12-04 closure: the operator explicitly authorized the persisted
  notification address; one clearly labeled test message was sent through the
  production sender with retries disabled.
- Connectivity: DNS, TCP/EHLO, STARTTLS (`TLSv1.3`) and authentication (`235`)
  all passed. The probe issued no mail command.
- Provider acceptance: **`250 2.0.0 OK`**, Message-ID
  `<179640508675.25856.9472488752311410778@gmail.com>`, one attempt.
- Inbox receipt: **operator-confirmed**. Acceptance and inbox placement are
  recorded separately; this report does not treat `250` alone as inbox proof.
- Failure/retry: fake-transport tests cover auth failure, timeout, temporary
  `451`, permanent `550`, retry bounds, response capture, duplicate-key
  suppression and secret redaction. The real recipient was not retried.
- Limitation: the live send exercised the production sender directly, not the
  browser test route; one confirmed message does not establish bulk
  deliverability, SPF/DKIM/DMARC alignment or spam placement.

**SMTP acceptance: PASS for this authorized test — provider accepted and the
operator confirmed inbox receipt.** Sanitized evidence is in
`docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json`; see §17.

## 8. Wallet verification

- 18 wallets; 21 transactions; 42 ledger entries; 8 portfolios.
- Every wallet: stored balance equals ledger sum.
- Ledger-wide signed total: 0 paise.
- Positive balances total ₹1,000,320,000.00, offset by issuance
  −₹1,000,320,000.00.
- Canonical-account mapping: **COPY-VERIFIED** — applied to a read-only SQLite
  snapshot, verified with no issues, then rolled back to the exact pre-migration
  digest. Live store size/mtime/WAL unchanged.
- Before/after: 18 wallets, 21 transactions, 42 entries, ledger ₹0.00;
  canonical projection ₹1,137,998.32; quarantine ₹999,182,001.68; system
  −₹1,000,320,000.00. No balances moved and no portfolio wallet was re-pointed.

**Unified-wallet acceptance: PARTIAL — canonical account mapping verified; live
cash consolidation and canonical-only UI remain BLOCKED on operator
classification and per-portfolio cash allocation.**

## 9. Host and autonomous cycle verification

- Prior host integration report:
  `docs/AUTHORITATIVE_HOST_AUTONOMOUS_CYCLE_REPORT.md`.
- Re-ran `tests/test_novamarket_host_pipeline.py`: **20 passed**.
- Regression covers the host pipeline invocation, per-exchange isolation,
  cycle-aware status and restart identity, plus the new dotenv startup test.
- No live host process was started, no lease was acquired and no session was
  started during this pass.

**Host code acceptance: PASS (focused suite). Live host acceptance: NOT RUN.**

## 10. Navigation verification

- 9 workspaces replace 44 flat sidebar buttons.
- All 44 old page entries are mapped exactly once.
- TypeScript + Vite production build passes.
- No browser/visual/responsive walkthrough was performed.
- Portfolio has 10 contextual tabs; further screen merging was not attempted.

**Navigation shell: IMPLEMENTED; UI acceptance: NOT VERIFIED.**

## 11. Test, build and type-check evidence

| Command | Exact result |
|---|---|
| `pytest tests/test_novamarket_host_pipeline.py tests/test_novamarket_live_ops.py -q` | 26 passed, 77.17s |
| `pytest tests/test_novamarket_host_pipeline.py -q` (after final host tests) | 20 passed, 18.13s |
| `pytest tests/test_novamarket_prediction.py tests/test_novamarket_wallet.py tests/test_novamarket_forecasting.py -q` | 180 passed, 57 subtests, 65.93s |
| `pytest tests/test_env_and_admin_token.py -q` | 7 passed, 0.20s |
| `pytest tests/test_novamarket_api.py::NovaMarketStatusApiTests -q` | 3 passed, 22.54s |
| `pytest tests/test_novamarket_api.py -vv --durations=0 -o faulthandler_timeout=60` | 66 passed, 351 subtests, 385 warnings, 432.19s, exit 0; no skips or deselections |
| `pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py -q` | 81 passed, 2 skipped (deliberate `NOVAMARKET_LIVE_TESTS=1` guards), 7 subtests, 44.29s, exit 0 |
| `pytest tests/test_novamarket_api.py -q` (runtime rerun) | 66 passed, 351 subtests, 385 warnings, 343.34s, exit 0 |
| `pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | 27 passed, 18.36s, exit 0 (pre-SMTP-closure count) |
| `pytest tests/test_novamarket_live_ops.py -q` (SMTP closure) | **16 passed**, 1.46s, exit 0 |
| `mypy --follow-imports=skip ...notifications.py ...host/__main__.py` | Success, no issues |
| `cd web && npm run build` | passed; 1,434.19 kB JS, existing chunk warning |

No failing test was skipped or weakened. The full API suite is now **VERIFIED**:
all 66 tests and 351 subtests completed in **343.34s** with exit code 0 on the
runtime-verification rerun (the earlier full run took 432.19s). Earlier attempts
stopped at the 295s command boundary; the suite was slow, not hung. The focused
market-data/universe run had two deliberate live-provider skips guarded by
`NOVAMARKET_LIVE_TESTS=1`; nothing was deselected by this audit.
The cost is one full application construction and lifespan per test (about 2.5s
of route registration plus a warm lifespan per test, with a one-time optional
backend import in the first test).

## 12. Remaining risks

1. **Financial:** 18 wallets remain; the operator wallet is empty while other
   cohorts hold paper balances. The canonical mapping is copy-verified, but the
   live cash pool and manual trading journey remain incoherent until portfolio
   allocation and operator classification are resolved.
2. **Data/UI:** the tracked universe is current (149/150); BSE breadth is small,
   so BSE lists are shorter. The isolated runtime now verifies disabled,
   starting, healthy, degraded, failed and stopped states, coverage reconciliation,
   known-unsupported visibility and non-empty slot shortfalls. The broader app
   UI was not walked.
3. **Delivery:** SMTP settings are loaded and diagnosed; one authorized test
   was provider-accepted and inbox-confirmed on 2026-12-04. Bulk deliverability
   and SPF/DKIM/DMARC alignment remain untested.
4. **UX:** the nine-workspace shell is unrendered in this pass; visual and
   responsive regressions remain possible.
5. **Acceptance:** no real paper order, prediction, watchlist mutation, full
   process restart or host-lease recovery was exercised; only the ranking-focused
   isolated lifecycle was started, disabled and re-enabled.

## 13. Required next actions

1. Operator classifies wallet cohorts and approves a canonical opening balance.
2. ~~Back up and dry-run the wallet migration in an isolated copy; reconcile
   opening/closing and ledger totals.~~ **DONE 2026-12-04** for the canonical
   account mapping; live cash consolidation still needs per-portfolio
   allocation and approval.
3. ~~Repair provider authentication/scheduling; run an authorized bounded
   universe backfill; recalculate rankings.~~ **DONE 2026-12-02** for the current
   store; BSE slot shortfalls remain data-limited.
4. ~~Diagnose the existing ingestion worker/provider configuration and make
   universe-feed health fail closed in rankings.~~ **DONE 2026-12-02.** The
   isolated feature API/UI runtime check is **DONE 2026-12-04**; the follow-up
   run fixed and re-verified `NM-PW-ING-003`–`006` and `NM-PW-MKT-004`; see §16.
5. The isolated rankings runtime is **DONE 2026-12-04**. Continue with all 24
   workflows, including a valid/rejected paper order and a full process/host
   recovery.
6. ~~Provide an approved SMTP recipient and verify actual receipt.~~ **DONE
   2026-12-04** — one authorized message was accepted and the operator
   confirmed arrival; see §17.
7. Perform desktop/mobile visual review of all nine workspaces and sub-tabs.

## 14. Acceptance statement

NovaMarket does **not** pass product-wide acceptance. The app builds, focused
backend suites pass, the host dotenv and SMTP diagnostics defects are fixed, the
navigation shell is restructured, and the tracked daily universe plus
Top/Bottom rankings are current and were rendered from an isolated runtime.
The ingestion/rankings **data path**, the five targeted health-state UI defects
and this one authorized SMTP delivery pass. Model-backed predictions, manual
paper orders, one wallet and full user acceptance still remain open, blocked or
unverified.

No statement in this report should be read as “all bugs fixed” or “production
ready.”

## 15. Runtime verification addendum — 2026-12-04

### 15.1 What was run

- A pre-existing listener on 8022 belonged to the root `main` NovaControl
  worktree, not NovaMarket; it was left untouched because a concurrent session
  and Node/Chrome clients were using it.
- The feature worktree was started on **8033** against
  `.runtime/nvm-runtime-acceptance/data`, a copy of the market store, with its
  Vite UI on **5173**. The source SQLite stayed at 101,613,568 bytes with an
  unchanged mtime; its config remained `enabled: false`.
- Enable/disable used the documented lifecycle routes. No market session,
  order, wallet/ledger write, authorization change or source-store write was
  performed. The isolated processes were stopped after capture.

### 15.2 Ingestion and rankings

| Check | Result |
|---|---|
| Pre-enable | lifecycle `disabled`; data health `stopped`; universe 150; source `tracked_daily_bars` |
| First real cycle | 150 requested, 149 succeeded, 1 unavailable, 83 bars inserted, 31,278 duplicates, 0 rejected, 149 quotes, 0 provider failures; finished `2026-12-04T03:00:59.788910Z` |
| Health | `degraded`; only `no provider supported it` (`XNSE:ACCEPT`) |
| Recovery cycle | 150 requested, 95 succeeded, 54 skipped no quote needed, 1 unavailable; 0 inserted, 0 rejected, 0 provider failures; lifecycle `running`; health still degraded |
| NSE | 100 eligible, Top 20, Bottom 18, excluded 1 |
| BSE | 26 eligible, Top 16, Bottom 2, excluded 0 |
| Ranking timestamps | generated `2026-12-02T14:19:03.843232Z`; market data `2026-12-02T03:45:00Z` |
| Excluded | `XNSE:ACCEPT`, `STALE_DATA`, newest bar `2026-11-20T09:00:00Z`, older than 5 days |
| Slot reports | NSE Bottom 2/20 unavailable; BSE Top 4/20; BSE Bottom 18/20 |

NSE IDs are exclusively `XNSE:*`; BSE IDs are exclusively `XBOM:*`. All four
lists are internally unique, have no top/bottom overlap and no repeated
instrument ID across lists. Top scores are positive, bottom scores negative, and
every row carries a date. No stale bar was labelled fresh, no row was padded and
the five-day gate was unchanged.

### 15.3 Visual evidence

Captured from the real Vite UI under
`docs/evidence/novamarket-runtime-2026-12-04/`:

- `rankings-starting.png`
- `rankings-degraded.png`
- `rankings-bse-top.png`
- `rankings-bse-bottom-final.png`
- `rankings-nse-bottom-excluded.png`
- `rankings-disabled-unavailable.png`
- `rankings-recovery-starting.png`
- `rankings-recovery-degraded.png`

`rankings-bse-bottom.png` was an incorrect earlier capture and was deleted.

> **Pre-fix record:** these findings were fixed and re-exercised in §16.

### 15.4 Health states and open defects

| State | Result |
|---|---|
| Starting | **PASS visually** |
| Running | **PASS** (lifecycle and worker cycles) |
| Degraded | **PASS visually** |
| Disabled | **FAIL** — lifecycle `disabled` but data/UI shows `unavailable`, universe 0 and “infrastructure is not initialised” |
| Stopped | **API-only observation** (`stopped`, universe 150); no screenshot |
| Failed | **NOT EXERCISED** — no controlled provider failure induced |
| Healthy | **NOT REACHED** — unsupported fixture keeps reports degraded; no claim made |
| Successful recovery | **PARTIAL** — service and cycle recovered, health remained degraded |

Open UI/health defects: `NM-PW-ING-003` (disabled shown as unavailable),
`NM-PW-ING-004` (provider probe timestamps shown as ingestion attempt/success
during starting), `NM-PW-ING-005` (one unsupported fixture prevents `healthy`),
`NM-PW-ING-006` (successful/skipped coverage omitted from banner), and
`NM-PW-MKT-004` (slot shortfall reasons hidden on non-empty lists).

> **Pre-fix verdict:** superseded by §16.

### 15.5 Verdict

- **Ingestion pipeline and rankings data/API: PASS** in the isolated runtime.
- **Rankings list rendering: PASS** for counts, labels, exclusions and starting/
  degraded banners; **PARTIAL** for slot reasons and coverage counts.
- **Health-state reporting: PARTIAL/FAIL** because of the defects above.
- **This remediation overall at that point: PARTIAL — NOT ACCEPTED** (superseded by §18). The data remediation is
  runtime-verified; the health-reporting defects must be fixed and rechecked
  before a clean PASS.
- **Whole product at that point: NOT ACCEPTED** (superseded by §18). Predictions, manual paper trading, wallet
  consolidation and user acceptance remain separate; SMTP is verified in §17.


## 16. Health/UI closure run — 2026-12-04

This second isolated run used the copied store in
`.runtime/nvm-health-acceptance/data`, API **8034** and Vite **5174**. The source
store, its concurrent writer on 8011 and the 8022/5173 processes were left
untouched. No market session, order, trade, wallet/ledger mutation or
authorization change occurred.

### 16.1 State matrix

| State | Observed | Verdict |
|---|---|---|
| Disabled | lifecycle `disabled`; health `disabled`; universe 150 configured; last success retained | **PASS** |
| Starting | lifecycle running; worker running; cycle in progress; real attempt `2026-12-04T16:41:05.833211Z`; success empty | **PASS** |
| Healthy | 150 requested / 149 succeeded / 1 known unsupported / 0 failed; 215 inserted / 31,237 duplicate / 0 rejected; provider failures 0; success `2026-12-04T16:46:32.033999Z` | **PASS** |
| Degraded | 2 requested / 1 succeeded / 1 unavailable / 0 failed; provider failures 2; prior success retained; sanitized error | **PASS** |
| Failed | 1 requested / 0 succeeded / 1 unavailable / 0 failed; provider failures 2; state `failing` | **PASS** |
| Stopped | lifecycle running, ingestion configured off, worker stopped; universe 150; history retained; rechecked after process restart | **PASS** |
| Recovery | disable preserved last success; enable returned `starting`; restart retained the sidecar and last success | **PASS** |

The healthy coverage reconciles exactly: **150 = 149 + 0 skipped + 1 unavailable
+ 0 failed**. The one unavailable instrument is the known fixture
`XNSE:ACCEPT`; it is visible as unsupported and not counted as a provider
failure. The degraded/failed cycles were induced with an isolated invalid Yahoo
symbol, so the provider failures are real and sanitized.

### 16.2 Rankings

- NSE: Top 20, Bottom 18, one excluded.
- BSE: Top 16, Bottom 2, zero excluded.
- Slot reports: NSE Bottom 2/20, BSE Top 4/20, BSE Bottom 18/20.
- `XNSE:ACCEPT`: `STALE_DATA`, newest bar `2026-11-20T09:00:00Z`.

The UI renders “Showing 18 of 20…” for NSE Bottom and both BSE captions beside
the populated lists; the exclusion table still names `ACCEPT`. The five-day
gate and ranking formula were not changed and no row was padded.

### 16.3 Evidence

`docs/evidence/novamarket-runtime-2026-12-04/`:

- `health-disabled.png`, `health-starting.png`,
  `health-healthy-known-unsupported.png`, `health-degraded.png`,
  `health-failed.png`, `health-stopped.png`.
- `health-disabled.json`, `health-first-cycle.json`, `health-degraded.json`,
  `health-failed.json`, `health-disabled-after-failure.json`,
  `health-reenabled-starting.json`, `health-stopped-after-restart.json`.
- `rankings-nse-shortfall.png`, `rankings-bse-shortfalls.png`, `rankings.json`.

### 16.4 Checks

| Command | Exact result |
|---|---|
| `pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **118 passed, 2 skipped, 7 subtests**, 61.89s, exit 0 |
| `pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests**, 240.87s, exit 0 |
| `node --test tests/*.test.ts` (web) | **132 passed, 0 failed**, exit 0 |
| `npm run build` (web) | passed, exit 0 |
| `mypy` on changed Python files | Success, no issues |

The two skips are the deliberate pre-existing live-provider tests guarded by
`NOVAMARKET_LIVE_TESTS=1`; nothing was deselected or weakened.

### 16.5 Verdict

- **Five targeted defects: 5/5 PASS.**
- **Ingestion health/UI: PASS** in the isolated runtime.
- **Rankings data/API/UI: PASS** for counts, exclusion visibility and
  non-empty shortfall reasons.
- **Remediation item: PASS.**
- **Whole product at that point: NOT ACCEPTED** (superseded by §18). Predictions, manual paper trading, wallet
  consolidation and full user acceptance remain separate; the SMTP closure is
  recorded in §17.

## 17. SMTP end-to-end closure — 2026-12-04

This run sent exactly one operator-authorized message. No bulk mail, financial
store write, order, wallet/ledger change or trading authorization change was
made. Credentials were not printed or included in evidence.

### 17.1 Configuration and connectivity

- The six `NOVAMARKET_SMTP_*` variables are present in `.env`; existing process
  variables win. Loading used `load_dotenv(start=Path.cwd())`, not the
  positional directory form that silently does nothing.
- Sanitized diagnostics: `configured=true`, `valid=true`, all host/user/password/
  sender presence flags true, port `587`, `starttls`, no problems. No value was
  echoed.
- DNS resolved to one address; TCP/EHLO succeeded; STARTTLS negotiated
  **TLSv1.3** with certificate validation; authentication returned **`235`**.
  The probe sent no `MAIL FROM`, `RCPT TO` or `DATA`.
- Persisted recipient: `v***@gmail.com`, explicitly authorized for this test.

### 17.2 Delivery evidence

One message was sent through the production `SmtpEmailSender` with
`max_attempts=1`, so the real recipient could not receive a retry.

| Item | Result |
|---|---|
| Subject | `NovaMarket test notification` |
| SMTP response | **`250 2.0.0 OK  1796405093 d9443c01a7336-2f1b791c609sm15710745ad.34 - gsmtp`** |
| Message ID | `<179640508675.25856.9472488752311410778@gmail.com>` |
| Attempts | 1 |
| Provider acceptance | Yes — `250` |
| Inbox receipt | **Operator-confirmed** |

`250` is recorded as provider acceptance only. The inbox receipt confirmation
is separate evidence. Sanitized JSON:
`docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json`.

### 17.3 Failure and retry verification

Fake SMTP transports only; the real inbox was never retried. Covered:
unconfigured transport without a connection attempt; connection timeout then
success; mid-transaction timeout then success; successful response/Message-ID
capture; temporary `451` with a three-attempt bound and exponential backoff;
permanent `550` with no retry; authentication `535` with no retry and no password
leak; accepted/failed status recording; and duplicate-key suppression for
alerts.

### 17.4 Checks

| Command | Exact result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py -q` | **16 passed**, 1.46s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **36 passed**, 93.04s (pytest output); host-only rerun 20 passed, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed**, 246.04s, exit 0 |
| `python -m py_compile src/novacontrol/novamarket/notifications.py` | passed |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py` | Success: no issues found in 1 source file |
| `cd web && npm run build` | passed in 10.60s; 1,471.96 kB JS, existing chunk-size warning |

### 17.5 Verdict

**SMTP: PASS for this authorized end-to-end test** — configuration, DNS,
TLSv1.3, authentication, one provider-accepted message, operator-confirmed
inbox receipt and bounded failure/retry behavior. This does not make the whole
NovaMarket product accepted; predictions, manual paper trading, wallet
consolidation and user acceptance remain open/blocked.

## 18. Final milestone closure — 2026-12-05

Environment: isolated API `127.0.0.1:8035`, Vite `127.0.0.1:5174`, copied store
`.runtime/nvm-final/data`. Ports 8022 and 5173 (other sessions) were preserved.
No commit, reset, stash, push or deploy was performed.

### 18.1 Model-backed predictions — PASS (model provisional)

- Real XGBoost (RELIANCE) and LightGBM (AARTIIND) artifacts were trained with
  chronological **75/22/27** and **76/22/28** splits, checksum-loaded, and used
  for real 5d inference.
- Forecasts are persisted with model version, feature-schema digest, input
  timestamp, interval, freshness and validity. Confidence is `null` because the
  model reports no calibrated probability; the UI says “not reported”.
- Both models fail the project's promotion gate (coverage 29.6–46.4% against
  ~65%; direction 0–21%; MAE worse than ARIMA), so they are explicitly
  **research-only / not promoted**. This is a measured model limitation, not a
  fabricated success.
- Final persistence defect found during acceptance: the gradient lifecycle key
  was instrument+horizon, colliding with `UNIQUE(lifecycle_id, stage)`; after the
  first forecast every later one returned `persisted:false` while the API/UI
  claimed success. Fixed by keying the lifecycle on the immutable forecast id,
  applying the same fix to LSTM/ensemble, and refusing HTTP 200 on a failed
  persist. Browser history now shows two distinct stored forecasts.

### 18.2 Manual paper trading — PARTIAL (safe refusal); automated lifecycle PASS

- The manual path was traced through preview, confirmation/fingerprint, NM-08
  risk, NM-10 execution, reservation, simulated fill, portfolio position and
  double-entry ledger.
- Two new integration tests drive the real stores: a confirmed BUY fills once
  and updates the ledger/position; an identical replay returns the same order
  with no second fill. The broader manual/execution/universe suite is **108
  passed**.
- Live browser attempt while NSE/BSE is closed returned `422 EXCHANGE_CLOSED`
  and created no order/fill/reservation. No fill was forced.
- A live browser fill, pending-order cancellation and portfolio update remain
  unverified until an open NSE/BSE session.

### 18.3 NovaCoin wallet and accounting — LEDGER PASS; consolidation BLOCKED

- 18 wallets, 21 transactions, 42 entries: every wallet equals its ledger sum,
  every transaction balances, the ledger-wide signed sum is ₹0.00, and no
  duplicate fill exists. `/market/wallet/reconcile` returns `ok:true`.
- Portfolio cash ₹1,137,998.32 + invested ₹2,000.90 = total ₹1,139,999.22; one
  stale holding is reported, not silently repriced.
- Reversible canonical mapping was applied/verified/rolled back on fresh copies
  under both policies. `portfolio_books`: canonical ₹1,137,998.32, quarantine
  ₹999,182,001.68, system −₹1,000,320,000, ledger 0. `operator_only`: canonical
  ₹0, quarantine ₹1,000,320,000. The verify-policy labelling bug is fixed.
- Live consolidation is blocked on the operator's classification of the eight
  portfolio books, clearing/acceptance money, and per-portfolio cash allocation.
  The dashboard/wallet now label the aggregate as “unconsolidated”, not spendable.

### 18.4 Product-wide integration and recovery

All 19 listed routes loaded in the real browser with no unexpected page
exception. The deliberate closed-market preview produced the only expected 422.
At 390×844 there was no horizontal overflow on Dashboard, Manual Trading,
Wallet, Prediction Workspace or Health. API health was `ok`; the screener
returned 12 rows in 1.65 s after concurrent test load subsided.

The API was stopped by exact PID and restarted against the same store. Orders
(1), fills (1), ledger entries (42), ledger sum (₹0) and portfolios (8) were
unchanged; health returned `ok`. A post-restart forecast persisted and appeared
in history. Audit showed 5,000 records with 0 write failures after fixing a
retention-rewrite race that had produced `WinError 5` and misleading “record not
written” messages. The browser's DevTools buffer retained three `500` entries
from the API restart window; a fresh reload afterwards produced no errors and
the API logs contain no `500` line, so this is not reported as a runtime defect.

### 18.5 Exact checks

| Command | Result |
|---|---|
| Prediction suite (8 files, final rerun) | **279 passed, 49 warnings, 49 subtests**, 217.23 s, exit 0 |
| `pytest tests/test_novamarket_universe.py tests/test_novamarket_execution.py tests/test_novamarket_portfolio.py -q` | **108 passed, 43 warnings**, 43.63 s, exit 0 (final rerun) |
| `pytest tests/test_novamarket_wallet.py tests/test_novamarket_wallet_migration.py -q` | **83 passed, 22 subtests**, 62.83 s, exit 0 |
| `pytest tests/test_novamarket_api.py -q` | **66 passed, 385 warnings, 351 subtests**, 323.65 s, exit 0 (final rerun after backend fixes) |
| `pytest tests/test_novamarket_marketdata.py -q` | **62 passed, 2 skipped, 7 subtests**, 93.75 s, exit 0 |
| `pytest tests/test_audit.py -q` | **28 passed, 4 subtests**, exit 0 |
| `mypy` + `ruff` on manual order module and wallet migration module/CLI | clean |
| `cd web && npm run build` | passed, 18.22 s, existing chunk-size warning |

### 18.6 Final verdict and conditions

**CONDITIONALLY ACCEPTED.** The prediction, manual-execution, ledger-
reconciliation and restart engineering criteria pass with real persisted data
and browser evidence. FULLY ACCEPTED is not claimed because:

1. NSE/BSE was closed on 2026-12-05; a live browser manual fill/cancel/portfolio
   update has not been observed. Re-run on an open session.
2. The operator has not authorized a live wallet classification and per-portfolio
   cash allocation. No cash was moved.
3. The gradient models fail their own promotion gate and are research-only.
4. The 5d forecasts have no matured realised outcome; the only completed
   evaluation report is explicitly synthetic.

No known critical/high code defect remains open. The first two items are
external/operator gates, not reasons to weaken a control.

## 19. Operator acceptance closure preparation — 2026-12-05

This section records the second closure pass. It prepares both operator gates
and corrects one forecast date; it does not close either gate, so the verdict
remains **CONDITIONALLY ACCEPTED**. The standalone 13-section report is
`docs/NOVAMARKET_OPERATOR_ACCEPTANCE_CLOSURE.md`.

### 19.1 Wallet decision sheet

The read-only `scripts/wallet_classification_report.py` produced a 16-decision
sheet (`docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`) and machine
JSON (`docs/evidence/novamarket_wallet/classification/wallet-classification.json`).
It confirms 18 wallets / 21 transactions / 42 entries and a zero ledger sum.
The Core book (₹20,000) is operator paper capital; six `Acceptance book` books
(₹117,998.32 cash), six acceptance residuals (₹180,000.00), the ₹1,000,000
clearing-to-Swing allocation (authority unconfirmed) and the stale ₹2,000.90
`XNSE:ACCEPT` position are **UNCLASSIFIED**. No allocation or consolidation was
applied. The tool uses `mode=ro` and `PRAGMA query_only=ON`; counts were
unchanged after the run.

### 19.2 Open-session preflight

`scripts/open_session_preflight.py` returned **`READY_MARKET_CLOSED`** on
2026-12-05: 13 PASS, 2 WARN, 0 FAIL. Paper-only mode, 8 simulated portfolios,
provider health, wallet reconciliation, risk policies/overrides, audit and both
NSE instruments passed. Warnings: weekend session and a stale AARTIIND quote
(2026-11-05) against a 2026-12-02 manual reference. `--require-open` exits 1 with
`blocking=["session.state"]`. No order was previewed or submitted. The Monday
runbook, proposed Core-book / 1 RELIANCE scenario, approval template, browser
steps and stop conditions are in `docs/NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`.

### 19.3 Forecast correction and status

The persisted five-day forecasts target **2026-12-11T10:00:00Z**, not 2026-12-09
as §18 assumed. All three records (`gbf_c741c58f7860dc591a12`,
`gbf_46fd7a5022c1c8ed55f6`, `gbf_837dfd53ccbba85cbb05`) are
**`PENDING_TARGET_NOT_REACHED`**; no realised outcome is claimed. The evaluator
matches the completed target-session bar in `Asia/Kolkata`, never substitutes a
later bar, and never promotes. Models remain research-only. See
`docs/NOVAMARKET_FORECAST_EVALUATION_PROCEDURE.md`.

### 19.4 Checks and preservation

`ruff` and `mypy` are clean on the three new scripts; the classifier, preflight
and evaluator ran successfully against the real read-only store. The frontend
build passed (11.46 s). The final focused suites remain **279** prediction,
**108** manual/execution/portfolio, **83 + 22 subtests** wallet, **66 + 351
subtests** API, **62 + 2 skipped** market data and **28 + 4 subtests** audit; the
full repository suite was not rerun. No application code changed. Branch
`feature/novamarket` is still at `f742379` with 0 staged files; no commit, push,
reset, clean, stash or deploy was performed, and ports 8022/8035/5173/5174 were
preserved.

### 19.5 Verdict

**CONDITIONALLY ACCEPTED, unchanged.** The engineering checks pass. The live
browser paper fill/cancel and the operator's signed wallet classification and
allocation remain open. No critical/high defect is open, and no gate was
weakened to make the report look complete.

## 20. Next-session preparation — 2026-12-06

This section prepares the next open-session run; it does not close the live
browser gate. The verdict remains **CONDITIONALLY ACCEPTED**.

### 20.1 Calendar and readiness

The official NSE circular **172/2025** (`NSE/CMTR/71775`) and the BSE 2026 equity
holiday list both show **Monday 2026-12-07** as a scheduled trading day, with no
listed holiday; the last 2026 holiday is Christmas on 25 December. Continuous
session **09:15–15:30 IST**; recommended execution window **09:20–15:10 IST**.
Scheduled is not open, and the application correctly reported `weekend` during
this Sunday preparation.

The extended `scripts/open_session_preflight.py` returned
**`READY_MARKET_CLOSED`** with **18 PASS / 3 WARN / 0 FAIL** and execution
readiness **`BLOCKED_PENDING_OPERATOR_APPROVAL`**. The warnings are the closed
session, 16 unapproved wallet decisions and the missing per-order approval.
`--require-open` returned **`BLOCKED`** on `session.state` and
`operator.approval`.

### 20.2 Freshness

RELIANCE is **1,341.60 INR** at 2026-12-04T09:58:41Z (`closed_market`; the last
completed session, not a live quote). AARTIIND was refreshed through the existing
provider from the stale **443.30** (2026-11-05) to **449.00** at
2026-12-04T09:59:59Z. The synthetic ACCEPT position remains stale and
fixture-priced (sheet 133.76/2026-11-20; a live holdings read re-marked it to
133.72). No stale price is treated as a fillable quote.

### 20.3 Scenario and authorisation

The proposed scenario is the Core book `pf_769a851683bb48ff494a`, BUY 1
`XNSE:RELIANCE` market, fingerprint **`prev_d23e7f0c2297feaa36f4`**, maximum
notional **INR 1,500.00**. The cancellation scenario is a separately approved
limit BUY 1 at **1,274.50**. Core retention is still unapproved, all 16 wallet
decisions are unapproved, every proposal is `applied=false`, and
`operator-approval.json` is absent. No order was previewed, submitted or
cancelled; no cash moved.

### 20.4 Checks and preservation

The authorised refresh inserted **1 quote and 4 bars** with 0 provider failures.
The store remains 18 wallets / 21 transactions / 42 ledger entries / 1 order / 1
fill, ledger sum 0.00. `ruff` and `mypy` are clean on the preflight; the manual
fill and idempotent-replay tests are **2 passed**. The runbook, exact approval
statement and browser evidence procedure are in
`docs/NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`; evidence is in
`docs/evidence/novamarket_paper_trading/preflight-2026-12-06.json` and
`exchange-calendar-2026-12-07.json`.

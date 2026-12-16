# NovaMarket Product-Wide Bug Register

Audit started: **2026-12-02T08:41:17Z**  
Runtime verification: **2026-12-04** and final milestones **2026-12-05** (isolated API 8035 / Vite 5174)  
Repository: `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl\novamarket`  
Branch: `feature/novamarket` at `f742379` with pre-existing uncommitted work preserved  
Audit directory: `docs/audits/2026-12-02T08-41-17Z/`

**Final status 2026-12-05: CONDITIONALLY ACCEPTED.** No known critical/high
code defect remains open. The two remaining gates are external/operator: a live
browser manual fill in an open NSE/BSE session, and the operator's wallet
classification/allocation decision. See the final acceptance findings below.

## Status of this register

This is a **partial, evidence-based** product audit. It is not a declaration that
the product is complete. The wallet migration and real-user acceptance run were
not executed because the brief requires explicit operator approval for financial
migration and an approved test environment for paper orders. Email delivery was
tested on 2026-12-04 after the operator explicitly authorized the persisted
recipient.

Severity: **Critical** = money/data can be wrong or an unsafe order can execute;
**High** = a core workflow cannot complete or reports misleading state;
**Medium** = a workflow is unreliable, fragmented, or hard to operate;
**Low** = cosmetic or maintainability.

Status: **OPEN**, **IN PROGRESS**, **FIXED** (code changed and focused check
passes), **VERIFIED** (operation observed end-to-end), **RUNTIME-VERIFIED**
(operation observed in the isolated feature runtime), **BLOCKED** (requires an
external decision/environment).

## Verified application inventory

| Area | Evidence found |
|---|---|
| Frontend | 44 page entries in `web/src/nav.ts`, rendered as one flat sidebar before this pass. Routes in `web/src/App.tsx`. |
| Backend | FastAPI application in `src/novacontrol/api/app.py`; NovaMarket service in `src/novacontrol/novamarket/service.py`. |
| Main store | `data/novamarket.sqlite3` |
| Runtime stores | 14 NovaMarket SQLite stores plus `data/memory.sqlite3`, `data/service/{xnse,xbom}/novamarket.sqlite3`, `.runtime/at03-live-data/*` |
| Wallet schema | `wallets` (18 rows), `wallet_transactions` (21 rows), `ledger_entries` (42 rows), `portfolios` (8 rows) |
| Ranking schema | `uni_ranking_runs` (2 rows), `uni_ranking_entries` (0 rows) |
| Market data | Stored bars exist, but the latest NSE bar is `2026-11-06`; latest BSE run has only 1 eligible instrument. |
| Navigation | Sidebar previously exposed 44 page buttons under 7 group labels. |
| Host | Authoritative host pipeline integration exists and its focused tests pass (prior pass), but host CLI did not load `.env`. |

### Screen → endpoint → store map (principal paths)

| Screen | API | Service/store |
|---|---|---|
| Dashboard / Market Overview | `/market/overview`, `/market/status` | `NovaMarketService` |
| Top 20 / Bottom 20 | `/market/universe/rankings`, `/market/universe/status`, `/market/universe/refresh` | `universe/store.py`, `uni_ranking_runs`, `uni_ranking_entries` |
| Prediction Workspace | `/market/instruments`, `/market/forecasts` | forecasting/prediction stores |
| Prediction Evaluation | `/market/predictions/evaluation` | evaluation stores |
| Manual Trading | `/market/manual/instruments`, `/market/manual/preview`, `/market/manual/orders`, `/market/execution/orders` | `manual.py`, NM-08 risk, NM-10 paper execution |
| Wallet / Transactions / Ledger | `/market/wallet`, `/market/wallets`, `/market/ledger` | `wallet` service, `wallets`, `ledger_entries` |
| Portfolios | `/market/portfolios` | `portfolios`, portfolio wallets |
| Autonomy / Service | `/market/autonomy`, `/market/service` | autonomy runtime, host supervisor |
| Notifications | `/market/status` (`notifications`), `/market/notifications/test` | `notifications.py` |
| Data health | `/market/data/*`, `/market/providers` | market-data engine and provider probes |

## Market data and ranking findings

### NM-PW-MKT-001 — Top/Bottom lists are empty because stored universe bars are stale

- **Severity:** High
- **Screen:** Markets → Top 20 / Bottom 20
- **Reproduction:** Open `#/rankings`, choose NSE. Top and Bottom are empty; metrics show 0 eligible. Query `uni_ranking_runs` and `uni_ranking_entries`.
- **Expected:** Up to 20 eligible NSE and BSE instruments in each direction, each with its score, price, observation timestamp and exclusion caption.
- **Actual:** Latest NSE run (2026-12-01T06:50:47Z) considered 101 instruments, eligible 0, top 0, bottom 0, excluded 101. Reasons are all `newest bar 2026-11-06... older than 5 days`. BSE considered 25, eligible 1, top 0, bottom 0, 24 stale. `uni_ranking_entries` contains 0 rows.
- **Bar-level evidence:** The main store has 34,898 bars. Daily bars are stale for the universe: `XNSE:RELIANCE` latest 2026-11-11, most NSE names latest 2026-11-06, and only `XBOM:ADANIENT` has a 2026-12-01 daily bar. One-minute bars are newer (latest 2026-12-01T09:43Z), so the provider was reachable for some instruments; the universe's daily refresh is what stopped.
- **Root cause:** The ranking arithmetic is not inventing values. It correctly refuses stale bars under the existing freshness gate. Upstream daily-bar ingestion for the universe is not keeping it current; a single-symbol/manual refresh is not a substitute for a universe cycle.
- **Affected:** `src/novacontrol/novamarket/universe/{service,ranking,store}.py`, market-data ingestion, `data/novamarket.sqlite3`.
- **Dependencies:** NM-PW-ING-001, NM-PW-ING-002.
- **Proposed correction:** Repair provider scheduling/authentication and run one bounded universe backfill during an authorized maintenance window; then recalculate and verify top/bottom from fresh bars. Do not lower the five-day freshness gate to make rows appear.
- **Required test:** Isolated provider fixture with fresh bars produces 20/20; stale fixture produces zero with explicit staleness reasons; no duplicates or padded rows.
- **Repair evidence (2026-12-02):** Configured Yahoo ingestion and refreshed the tracked daily series. 149/150 instruments now have a 2026-12-02 bar; `XNSE:ACCEPT` is a fixture-only instrument with no Yahoo symbol and remains stale. Recalculation over 127 scanned instruments produced NSE Top 20 / Bottom 18 from 100 eligible and BSE Top 16 / Bottom 2 from 26 eligible, with every missing slot explained. The five-day gate and ranking formula were not changed.
- **Status:** **RESOLVED (current store); RUNTIME-VERIFIED 2026-12-04** — the isolated feature API returned NSE 20/18 and BSE 16/2 from dated bars; list counts remain data-limited on BSE; no padding.

### NM-PW-MKT-002 — UI empty state is honest but does not expose the ingestion failure

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20
- **Reproduction:** With the stale data above, the page says "No eligible instrument" and "Run a ranking refresh." Recalculate produces the same empty lists.
- **Expected:** Empty state should name the upstream cause and link to the data-health/provider screen.
- **Actual:** Exclusion reasons are visible further down, but the primary empty state suggests the operator simply has not recalculated.
- **Root cause:** Empty-state copy does not distinguish "not ranked yet" from "ranked, but every instrument excluded as stale."
- **Affected:** `web/src/pages/Rankings.tsx`.
- **Dependencies:** NM-PW-MKT-001.
- **Proposed correction:** Derive the empty-state message from `slot_report` and `excluded` reasons; add a link to Data & Intelligence → System Health/provider probes.
- **Required test:** Component test for never-ranked vs all-stale vs insufficient-eligible states.
- **Repair evidence (2026-12-02):** Rankings now reads `/market/data/status` and renders a prominent banner for `unavailable`, `disabled`, `failing`, `stopped`, `starting` or `degraded`, including last attempt/success, universe size, inserted/rejected bars and sanitized errors. The empty-state copy itself still uses `slot_report`; no component test was added.
- **Status:** **PARTIAL — upstream failure is visible; empty-state copy test remains open.**

### NM-PW-MKT-003 — No automatic first-load ranking refresh

- **Severity:** Low
- **Screen:** Top 20 / Bottom 20
- **Reproduction:** On a fresh store with no ranking run, open the page. It reads an empty result and waits for the operator to press Recalculate.
- **Expected:** A fresh store can show "not ranked yet" and offer a clear one-click refresh; it should not look like a failed load.
- **Actual:** The page does distinguish "not ranked yet" in the tab row, but the cards still say "Run a ranking refresh."
- **Root cause:** Read-only page by design; no automatic mutation on load.
- **Affected:** `web/src/pages/Rankings.tsx`.
- **Dependencies:** NM-PW-MKT-001.
- **Proposed correction:** Keep the explicit Recalculate action, but make the initial state explicit and link to the refresh action. Do not auto-submit a ranking job from a page load without operator intent.
- **Required test:** Snapshot/component state test.
- **Status:** **OPEN**.

## Ingestion findings

### NM-PW-ING-001 — Universe ingestion is disabled or failing even though the host can run an ingestion worker

- **Severity:** High
- **Screen:** Data & Intelligence / host service
- **Reproduction:** Inspect `NovaMarketService._runtime_tick` and `_start_ingestion_if_configured`. The service does start the market-data engine's background ingestion worker when `ingestion.enabled` is true; the host calls `enable()` through `prepare_hosted()`, which starts that worker. `IngestionSettings.enabled` defaults to `False`.
- **Expected:** With ingestion enabled and providers healthy, the worker keeps the NSE/BSE universe bars current. If ingestion is disabled or failing, status and rankings say so explicitly.
- **Actual:** The worker exists, but the reviewed store's universe daily bars are stale while one-minute bars for a few instruments are newer. This is consistent with an ingestion cycle that covers only selected instruments, or with a universe refresh that stopped on 2026-11-06. The exact effective configuration was not read from a running service. This is **not** evidence that the host tick needs a second ingestion scheduler.
- **Root cause:** Ingestion configuration/provider failure, not a missing ranking calculation. The host's status does not make a disabled/failing universe feed a first-class blocker for ranking acceptance.
- **Affected:** `src/novacontrol/novamarket/service.py`, `src/novacontrol/novamarket/marketdata/settings.py`, market-data provider configuration, host configuration.
- **Dependencies:** NM-PW-MKT-001.
- **Proposed correction:** Inspect the effective ingestion/provider status in a read-only runtime, repair the provider/auth/schedule failure, and surface a fail-closed "universe feed unhealthy" status on rankings. Do not create a duplicate scheduler and do not silently enable network ingestion without operator configuration.
- **Required test:** Fake provider + enabled ingestion worker refreshes the universe once per configured interval; restart does not duplicate; disabled config makes no network call and reports why; failing provider produces explicit health, not stale-as-live.
- **Repair evidence (2026-12-02):** The persisted config now has `data_providers: ["yahoo"]`, `ingestion.enabled: true`, `poll_seconds: 3600` and `run_when_closed: true`. When the configured universe is empty, the service derives it from instruments with stored daily bars and applies it to the existing worker before start; controlled live startup reported `universe_size=150`, `universe_source=tracked_daily_bars` and an empty `ingestion_error`. A focused regression test covers the empty-universe start path and the failure path remains covered.
- **Status:** **RESOLVED; RUNTIME-VERIFIED 2026-12-04** — the isolated feature API loaded the persisted configuration, enabled the worker and completed real cycles. Health-state reporting defects found in that runtime are `NM-PW-ING-003`–`006`.

### NM-PW-ING-002 — Provider failures are reported but the latest successful ingestion is not prominent on rankings

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20, Data & Intelligence
- **Reproduction:** Open rankings after stale ingestion. The page shows per-row exclusion reasons but not provider status, last success, accepted/rejected counts, or next attempt.
- **Expected:** Data health surfaces provider status, last attempt, last success, received/accepted/rejected, rejection reasons, freshness and next scheduled attempt.
- **Actual:** Provider and ingestion endpoints exist, but the ranking screen does not join them to the failure.
- **Root cause:** Screen-level data composition is missing.
- **Affected:** `web/src/pages/Rankings.tsx`, market-data status APIs.
- **Dependencies:** NM-PW-ING-001.
- **Proposed correction:** Add a compact "data health" banner using existing provider/ingestion status; link to the full health screen.
- **Required test:** API fixture with provider failure renders the failure and does not present stale bars as live.
- **Repair evidence (2026-12-02):** The status payload now includes `ingestion_health` with state, enabled/running, universe size/source, last attempt/success, requested/succeeded, inserted/rejected bars, provider failures and sanitized errors. Rankings renders it in a banner; a provider warning with a successful cycle is `degraded`, while a start-up failure or empty provider set is `failing`/`unavailable`.
- **Status:** **RESOLVED; RUNTIME-VERIFIED 2026-12-04** — the banner now includes successful/skipped coverage and non-empty slot reasons; see `NM-PW-ING-006` and `NM-PW-MKT-004`.

### NM-PW-ING-003 — Disabling NovaMarket renders as unavailable and zeroes the reported universe

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20; Data health
- **Reproduction (runtime, 2026-12-04):** `POST /market/disable`; `GET /market/data/status` reports lifecycle `disabled`, but `ingestion_health.state=unavailable`, `universe_size=0`, `universe_source=empty`, and `market-data infrastructure is not initialised`. Reloading Rankings shows **“Daily-bar feed unavailable”** and “The ingestion worker is enabled but not running.”
- **Expected:** The disabled subsystem is shown as disabled, with a clear statement that no worker is running; the last known universe should not be replaced by zero merely because the engine was closed.
- **Actual:** The early `engine is None` payload has no `enabled_providers`, so `_ingestion_health()` selects `unavailable` before it can consider the disabled lifecycle. The config still says `ingestion.enabled=true`, producing the contradictory “enabled but not running” copy.
- **Root cause:** `market_data_status()` early return plus state precedence in `_ingestion_health()`.
- **Affected:** `src/novacontrol/novamarket/service.py`, `web/src/pages/Rankings.tsx`.
- **Proposed correction:** Consult the service lifecycle/config before selecting `unavailable`; retain the last measured universe/report or state explicitly that it is unavailable; make the banner’s disabled copy authoritative.
- **Required test:** Disable → `/market/data/status` returns `disabled` (or an explicit disabled payload), not `unavailable`; UI snapshot contains the disabled state.
- **Repair evidence (2026-12-04):** Lifecycle is consulted before missing providers; the disabled payload keeps the configured universe (150), last cycle and success, and the UI renders **Daily-bar feed disabled**. Runtime: `health-disabled.png`, `health-disabled.json`; regression: `test_disabled_is_explicit_and_preserves_universe_and_last_cycle`, `test_status_reports_disabled_explicitly_and_preserves_history`.
- **Status:** **VERIFIED — RUNTIME-VERIFIED 2026-12-04**

### NM-PW-ING-004 — Starting/restart health misattributes provider-probe timestamps as ingestion success

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20 health banner
- **Reproduction (runtime, 2026-12-04):** Immediately after enable, while `last_report` was null, the banner said **“last success 3 seconds ago”**. After disable/re-enable it said **“last attempt 3 days ago · last success 4 seconds ago”** even though the new worker had not completed a cycle; provider health had a recent probe timestamp.
- **Expected:** `last_attempt_at` and `last_success_at` refer only to completed ingestion cycles. If no cycle has completed since restart, say “never since restart” or “no completed cycle”; provider probe timestamps belong in a separate field.
- **Actual:** `_ingestion_health()` falls back to the latest provider `last_success_at`/`last_failure_at`/`checked_at` when no report exists. This makes a fresh worker look like it already succeeded.
- **Root cause:** Provider-health fallback in `last_success_at` and `last_attempt_at`.
- **Affected:** `src/novacontrol/novamarket/service.py`, `web/src/pages/Rankings.tsx`.
- **Proposed correction:** Keep ingestion and provider timestamps separate; do not use provider probes as ingestion cycle evidence.
- **Required test:** Start with no report; assert `last_attempt_at`/`last_success_at` are empty (or “never”); after a completed cycle, assert the report timestamps.
- **Repair evidence (2026-12-04):** Provider probes now live only in `provider_probe_at` / `provider_last_success_at`; ingestion `last_attempt_at` is the real cycle start and `last_success_at` stays empty until a cycle finishes. Runtime: `health-starting.png`, `health-first-cycle.json`; regression: `test_provider_probes_are_not_ingestion_attempt_or_success_timestamps`, `test_health_history_survives_a_service_restart`.
- **Status:** **VERIFIED — RUNTIME-VERIFIED 2026-12-04**

### NM-PW-ING-005 — One unsupported fixture keeps the whole feed permanently degraded; healthy is unreachable

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20 health banner
- **Reproduction (runtime, 2026-12-04):** Both 150-instrument cycles returned `XNSE:ACCEPT` unavailable (`no provider supported it`) while every supported instrument was either processed successfully or legitimately skipped (first cycle 149 succeeded; recovery 95 succeeded + 54 no-work skips). `ingestion_health.state` stayed `degraded`; `healthy` requires `report.ok` true and no provider warnings, so no healthy state is reachable with the current tracked universe.
- **Expected:** A known fixture with no provider support should be reported as an explicit excluded/unsupported item without making the supported universe look unhealthy, or the health model should distinguish “degraded by known unsupported fixture” from a real provider failure. A healthy state should be reachable when every supported instrument succeeds.
- **Actual:** The unsupported fixture is counted in the 150 requested and makes the entire cycle `ok=false`; the UI shows degraded forever.
- **Root cause:** Status semantics do not classify unsupported instruments separately from provider failures.
- **Affected:** `src/novacontrol/novamarket/service.py`, universe membership for `XNSE:ACCEPT`, Rankings banner.
- **Proposed correction:** Define and test an explicit unsupported/excluded classification; exclude it from the supported denominator or name it as a known exception without suppressing healthy status for the rest.
- **Required test:** Supported universe all fresh + one known unsupported fixture → explicit exception, not a blanket degraded verdict; a real provider failure still degrades/fails.
- **Repair evidence (2026-12-04):** Known unsupported instruments are classified separately, excluded from the supported denominator and left visible; they do not fail a cycle. First real cycle: 150 requested, 149 succeeded, 1 known unsupported (`XNSE:ACCEPT`), 0 failed, 0 provider failures, state **healthy**. Regression: `test_known_unsupported_instrument_is_visible_but_not_a_provider_failure`.
- **Status:** **VERIFIED — RUNTIME-VERIFIED 2026-12-04**

### NM-PW-ING-006 — Health banner omits successful/skipped coverage

- **Severity:** Low
- **Screen:** Top 20 / Bottom 20 health banner
- **Reproduction (runtime, 2026-12-04):** The recovery cycle reported **150 requested / 95 succeeded / 54 skipped / 1 unavailable**, but the banner showed only universe, last attempt/success, bars inserted/rejected and provider failures. With 0 bars inserted, it looked as if nothing had happened.
- **Expected:** Show requested, succeeded, skipped and unavailable counts, with the skip reason, so operators can distinguish “no work needed” from failure.
- **Actual:** The API exposes the counts; the banner does not render them.
- **Root cause:** Banner copy only selects a subset of `ingestion_health`.
- **Affected:** `web/src/pages/Rankings.tsx`.
- **Proposed correction:** Add the coverage counts and a compact skip/unavailable reason.
- **Required test:** Render a completed cycle with 95/54/1 and assert the counts and reason are visible.
- **Repair evidence (2026-12-04):** API/UI expose requested, succeeded, skipped, unavailable, failed, bars inserted/duplicate/rejected, provider failures and actual attempt/success; UI coverage is rendered even when the feed is healthy. Regression: `test_http_coverage_counts_reconcile_with_the_report` and `coverage shows requested, succeeded, skipped, unavailable and provider failures`.
- **Status:** **VERIFIED — RUNTIME-VERIFIED 2026-12-04**

### NM-PW-MKT-004 — Slot shortfalls are hidden when a list is non-empty

- **Severity:** Medium
- **Screen:** Top 20 / Bottom 20
- **Reproduction (runtime, 2026-12-04):** NSE Bottom 18, BSE Top 16 and BSE Bottom 2 each carry a `slot_report` reason (2, 4 and 18 unavailable slots). The UI passes `slot_report.bottom.reason` only to the empty-state prop of `RankingList`; because each list has rows, the reason is never shown. The metrics/cards show counts only.
- **Expected:** A short list names its unavailable slots and threshold reason beside the list, even when it contains some rows.
- **Actual:** The API is explicit; the rendered page is not. An operator can mistake 18 for a complete Bottom list.
- **Root cause:** `RankingList` uses the reason only when `rows.length === 0`.
- **Affected:** `web/src/pages/Rankings.tsx`.
- **Proposed correction:** Render the slot report as a caption/badge whenever `slots_unavailable > 0`, independent of whether the list is empty.
- **Required test:** Non-empty 18/20 list renders “2 of 20 slots …”; full 20/20 list renders no warning.
- **Repair evidence (2026-12-04):** `slot_report` is emitted for every list and rendered beside populated lists. NSE Bottom shows 2/20 missing; BSE Top shows 4/20 and BSE Bottom 18/20. Runtime: `rankings-nse-shortfall.png`, `rankings-bse-shortfalls.png`; regression: `test_a_partial_list_still_reports_its_missing_slots_and_reasons`.
- **Status:** **VERIFIED — RUNTIME-VERIFIED 2026-12-04**

## Wallet findings

### NM-PW-WAL-001 — Eighteen wallets exist; there is no single canonical user wallet

- **Severity:** Critical
- **Screen:** Portfolio → NovaCoin Wallet / Transactions / Ledger
- **Reproduction:** Query `wallets`. The store contains 18 active wallets: eight `pfw_*` portfolio books, `pfw_market_clearing`, `wal_issuance_inr` (-₹1,000,320,000), six acceptance wallets, one acceptance-reversal wallet, and one operator wallet at ₹0.00.
- **Expected:** One authoritative wallet/ledger for the user; portfolios and strategies are accounting dimensions, not separate wallets.
- **Actual:** The UI lists all wallets with a chooser and a "New wallet" action. Portfolio creation creates another funded wallet. The operator wallet is empty while test/acceptance wallets hold balances.
- **Root cause:** The implemented wallet model is multi-wallet by design (funding wallet → portfolio wallet). The product requirement is a single canonical wallet, which requires a migration, not a display merge.
- **Affected:** `src/novacontrol/novamarket/wallet/*`, `service.py` wallet/portfolio methods, `uni`/portfolio stores, `web/src/pages/Records.tsx`, `data/novamarket.sqlite3`.
- **Dependencies:** NM-PW-WAL-002, NM-PW-WAL-003.
- **Proposed correction:** See `NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md`. Do not sum balances. Preserve provenance. Obtain operator approval before migration.
- **Required test:** Reconciliation fixture proves opening + credits − debits = closing for the canonical wallet; duplicate/idempotent operations credit once; legacy wallets remain auditable.
- **Status:** **PARTIAL — COPY-VERIFIED CANONICAL ACCOUNT MAPPING** — the reversible mapping was applied to a read-only SQLite snapshot, verified (`ok: true`) and rolled back to the exact pre-migration digest. Live cash consolidation and the canonical-only UI remain blocked; see `NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md` §10–§11.

  **2026-12-05 final:** 18 wallets / 21 transactions / 42 entries reconcile with ledger zero; both `portfolio_books` and `operator_only` mappings verified and rolled back. The remaining gate is the operator's cohort classification and per-portfolio cash allocation. No cash moved.

### NM-PW-WAL-002 — Ledger reconciliation currently passes wallet-by-wallet

- **Severity:** Informational (positive control)
- **Screen:** Ledger
- **Reproduction:** For every wallet, compare `wallets.balance_paise` with `SUM(ledger_entries.signed_amount_paise)` for that wallet.
- **Expected:** Each wallet balance equals its ledger sum.
- **Actual:** All 18 wallets match exactly. The ledger is internally consistent; the problem is fragmentation, not a missing ledger identity.
- **Root cause:** Not a defect; this is evidence that the existing ledger can be migrated without rewriting history.
- **Affected:** `wallets`, `ledger_entries`.
- **Dependencies:** NM-PW-WAL-001.
- **Proposed correction:** Preserve the ledger and add a canonical-account projection; never rewrite posted entries.
- **Required test:** Reconciliation report remains byte-for-byte comparable before/after dry run.
- **Status:** **VERIFIED** for the current store (read-only query).

### NM-PW-WAL-003 — Wallet UI exposes system, acceptance and legacy wallets as user choices

- **Severity:** High
- **Screen:** Portfolio → NovaCoin Wallet
- **Reproduction:** Open the wallet page. The chooser includes the issuance wallet, clearing wallet, acceptance wallets and the operator wallet; "New wallet" remains available.
- **Expected:** The user sees one available balance and one total balance, with reserved funds separate. Legacy/test wallets are not normal choices.
- **Actual:** Every wallet is selectable and presented at the same level.
- **Root cause:** UI mirrors the multi-wallet store.
- **Affected:** `web/src/pages/Records.tsx`.
- **Dependencies:** NM-PW-WAL-001.
- **Proposed correction:** After canonical-wallet approval, render the canonical account only; put legacy/test records behind an audit view. Until then, label the page as multi-wallet and do not claim consolidation.
- **Required test:** UI test that only the canonical wallet is actionable; system wallets are read-only/audit-only.
- **Repair evidence (2026-12-05):** until the operator decides, the wallet page now carries an explicit “wallet inventory, not one spendable account” warning and the dashboard labels the non-system aggregate as **unconsolidated**, not available. The underlying multi-wallet chooser is unchanged, so this is a disclosure fix, not consolidation.
- **Status:** **PARTIAL / BLOCKED** with NM-PW-WAL-001 — disclosure fixed; canonical-only action remains blocked.

### NM-PW-WAL-004 — Portfolio funding and portfolio book balances can diverge

- **Severity:** Medium
- **Screen:** Portfolio / Wallet
- **Reproduction:** `pf_311980...` has a ₹20,000 initial capital, a ₹30,000 funding wallet and a ₹17,998.32 book balance; other books show ₹20,000. This is expected after trading but is not explained as a single consolidated account.
- **Expected:** Portfolio attribution is distinct from wallet balance, and the UI explains the relationship.
- **Actual:** The values are stored separately and can look like duplicate money.
- **Root cause:** Multi-wallet design plus missing consolidated view.
- **Affected:** portfolios, portfolio wallets, `web/src/pages/Records.tsx`.
- **Dependencies:** NM-PW-WAL-001.
- **Proposed correction:** Fold into canonical-wallet reporting; preserve portfolio P&L as an attribution dimension.
- **Required test:** Consolidated report reconciles canonical cash + holdings + realized/unrealized P&L without double counting.
- **Status:** **OPEN**.

## Prediction findings

### NM-PW-PRD-001 — Prediction Workspace location search is limited to the first 200 instruments

- **Severity:** Medium
- **Screen:** Research & Predictions → Prediction Workspace
- **Reproduction:** Request `/market/instruments?limit=200`; the page filters this fixed page client-side by symbol/name. An instrument outside the first 200 cannot be selected even though it exists.
- **Expected:** Server-side symbol/name search across the catalogue, like Manual Trading's `/market/manual/instruments`.
- **Actual:** Only the first 200 loaded instruments are searchable.
- **Root cause:** The screen reuses the catalogue feed as a search index.
- **Affected:** `web/src/pages/PredictionWorkspace.tsx`, `/market/instruments`.
- **Dependencies:** None.
- **Proposed correction:** Add a query/exchange search endpoint or reuse the manual instrument-search service, then render server results.
- **Required test:** Search finds an instrument outside the first 200; no-match state is explicit.
- **Repair evidence (2026-12-05):** the catalogue query is server-side (`q`), the UI calls `/market/instruments?exchange=…&q=…`, and AARTIIND was found and selected from the real browser. Focused regression: `test_novamarket_marketdata.py` catalogue-search test passes with `exchange=NSE`.
- **Status:** **FIXED — VERIFIED 2026-12-05**.

### NM-PW-PRD-002 — Prediction success is not verifiable without an active model and fresh inputs

- **Severity:** High
- **Screen:** Prediction Workspace
- **Reproduction:** Submit a forecast against the current store. The page reports the backend error rather than a fabricated confidence. No model artifact/active-model status was verified in this pass.
- **Expected:** Model prediction, strategy signal, risk assessment and trade proposal remain distinct; an unavailable model produces a clear reason, never a fallback prediction or invented confidence.
- **Actual:** The UI preserves the distinction and shows errors, but the full end-to-end forecast was not executed because no authorized runtime/model environment was established.
- **Root cause:** Unverified runtime dependency, not proven to be a code defect.
- **Affected:** `web/src/pages/PredictionWorkspace.tsx`, forecasting/prediction services.
- **Dependencies:** NM-PW-ING-001, NM-PW-MKT-001.
- **Proposed correction:** Diagnose the active model registry and fresh feature inputs in an isolated store; show explicit model-unavailable reasons.
- **Required test:** For each supported engine/horizon, a fresh fixture produces a persisted forecast with model identity and input timestamps; a missing model returns a named error.
- **Repair evidence (2026-12-05):** real XGBoost/LightGBM training and inference were executed on an isolated store; forecasts persisted with model version, feature-schema digest, input timestamp, interval, freshness, validity and no fabricated confidence. Browser output and history were inspected. The models fail their own promotion gate and are labelled research-only; that measured limitation is not a defect in the prediction path. A separate persistence defect was found and fixed as `NM-PW-PRD-004`.
- **Status:** **FIXED — VERIFIED 2026-12-05** (model remains provisional by its own metrics).

### NM-PW-PRD-003 — Prediction Evaluation depends on persisted forecasts that may not exist

- **Severity:** Medium
- **Screen:** Research & Predictions → Prediction Evaluation
- **Reproduction:** Open evaluation with an empty forecast history. The page has an empty state, but no forecast history is available from the current stale store to evaluate accuracy.
- **Expected:** Historical evaluation reports the actual sample count and refuses to show accuracy for zero rows.
- **Actual:** Not exercised end-to-end; the existing evaluation tests pass but the product store has no verified forecast sample.
- **Root cause:** No persisted prediction sample in the reviewed store.
- **Affected:** evaluation stores/API, `web/src/pages/PredictionEvaluation.tsx`.
- **Dependencies:** NM-PW-PRD-002.
- **Proposed correction:** Seed an isolated evaluation fixture and verify sample counts, calibration and missing-data behavior. Never show a metric for an empty sample.
- **Required test:** Empty sample → no accuracy claim; populated fixture → sample count and metrics match computed values.
- **Repair evidence (2026-12-05):** the actual persisted 5d forecasts target **2026-12-11** and have no matured outcome. The Evaluation page was exercised and shows one completed **synthetic** 30-record report, explicitly labelled synthetic; no operational accuracy is claimed. Genuine out-of-sample training metrics are separately recorded. This remains a data-maturity limitation, not an untested metric path.
- **Status:** **PARTIAL — synthetic UI verified; real outcome pending target maturity**.

## Manual trading findings

### NM-PW-MAN-001 — Manual order ticket depends on a funded portfolio wallet

- **Severity:** High
- **Screen:** Trading → Manual Trading
- **Reproduction:** Open Manual Trading. The page loads portfolios and orders. Preview uses the selected/first portfolio's `portfolio_id`; the order passes through NM-08 and NM-10. With the current store, the operator wallet is ₹0 and portfolio books are separate/test balances.
- **Expected:** The user chooses one canonical cash account; preview reports available funds, reservation, fees and risk before confirmation.
- **Actual:** The ticket depends on the multi-wallet portfolio model, so the same fragmentation blocks a coherent user journey.
- **Root cause:** NM-PW-WAL-001.
- **Affected:** `web/src/pages/ManualTrading.tsx`, `manual.py`, execution engine, portfolio wallets.
- **Dependencies:** NM-PW-WAL-001, NM-PW-MKT-001.
- **Proposed correction:** Bind manual orders to the canonical wallet after migration; keep NM-08/NM-10 unchanged.
- **Required test:** Isolated paper store: valid order debits canonical cash once; insufficient funds rejects; duplicate preview/submit is idempotent; sell beyond inventory rejects.
- **Repair evidence (2026-12-05):** two new integration tests drive the real manual preview→confirm→`ExecutionEngine`→simulated fill→portfolio/ledger path and a duplicate replay; `tests/test_novamarket_universe.py tests/test_novamarket_execution.py tests/test_novamarket_portfolio.py` returns **108 passed**. A live browser order while NSE/BSE was closed returned `422 EXCHANGE_CLOSED` with no mutation; no fill was forced. The live fill/cancel/portfolio journey still needs an open session.
- **Status:** **PARTIAL — automated real-ledger lifecycle PASS; live browser fill BLOCKED (exchange closed)**.

### NM-PW-MAN-002 — Quote/session staleness can make a valid-looking ticket fail late

- **Severity:** Medium
- **Screen:** Manual Trading
- **Reproduction:** With stale universe bars, preview/submit depends on the current quote/session checks; the failure is surfaced by risk/execution rather than disabled search results.
- **Expected:** The ticket states data freshness and session state before the operator sizes the order.
- **Actual:** The page shows preview risk after the operator acts; it does not gate instrument selection on freshness.
- **Root cause:** UI composition and upstream ingestion.
- **Affected:** `web/src/pages/ManualTrading.tsx`.
- **Dependencies:** NM-PW-ING-001.
- **Proposed correction:** Show last quote/bar timestamp and session state in the ticket; disable submission when the accepted gates would reject it, while keeping the server as authority.
- **Required test:** Stale quote and closed-session fixtures produce early, explicit states and no execution.
- **Status:** **OPEN**.

### NM-PW-MAN-003 — Manual page title was missing from route titles

- **Severity:** Low
- **Screen:** Manual Trading / Prediction Workspace
- **Reproduction:** Navigate to `#/manualtrading` or `#/predictionworkspace` before this pass; the breadcrumb fell back to "NovaMarket."
- **Expected:** The page title names the screen.
- **Actual:** Missing `ROUTE_TITLES` entries.
- **Root cause:** Route title table was incomplete.
- **Affected:** `web/src/nav.ts`.
- **Dependencies:** None.
- **Proposed correction:** Add the titles.
- **Required test:** `titleForRoute` returns the expected label.
- **Status:** **FIXED** (build passes).

## SMTP and notifications findings

### NM-PW-SMTP-001 — Host CLI did not load `.env`

- **Severity:** High
- **Screen:** Notifications / Service host
- **Reproduction:** Start the detached host with SMTP values only in `.env`. The API factory called `load_dotenv()`; `host/__main__.py` did not, so the host process could report SMTP unconfigured.
- **Expected:** Both API and host processes read the same `.env`, with existing environment variables preserved.
- **Actual:** Host-side notifications could not see the configured SMTP values.
- **Root cause:** Missing `load_dotenv()` call in the host CLI startup.
- **Affected:** `src/novacontrol/novamarket/host/__main__.py`.
- **Dependencies:** None.
- **Proposed correction:** Call `load_dotenv()` at the start of `main()`.
- **Required test:** Host CLI invokes the loader before reading configuration; no secret values logged.
- **Status:** **FIXED** — focused host suite passes, including the new regression test.

### NM-PW-SMTP-002 — SMTP status did not report field-level configuration safely

- **Severity:** Medium
- **Screen:** Notifications
- **Reproduction:** Open Notifications with partial SMTP settings. The status exposed only `smtp_configured` and a host/sender summary; an operator could not see that the username/password pair was incomplete.
- **Expected:** A diagnostic reports which fields are present, TLS mode and validation problems without exposing values.
- **Actual:** Only a coarse boolean and summary were available.
- **Root cause:** `NotificationCenter.status()` did not expose the transport's diagnostics.
- **Affected:** `src/novacontrol/novamarket/notifications.py`, `web/src/pages/System.tsx`.
- **Dependencies:** None.
- **Proposed correction:** Add `EmailTransportConfig.diagnostics()` and include `smtp_diagnostics` in status; surface validation problems in Notifications; never include password or sender value.
- **Required test:** Complete and incomplete environments produce expected booleans/problems; secret values are absent from the serialized diagnostic.
- **Status:** **FIXED** — focused notification tests and the production build pass; UI rendering not visually inspected.

### NM-PW-SMTP-003 — Real delivery was unverified; no approved test recipient

- **Severity:** High
- **Screen:** Notifications
- **Reproduction:** `POST /market/notifications/test` sends to the persisted notification email. At the start of the audit no approved test recipient/account had been established.
- **Expected:** Delivery is confirmed by an actual received message, not merely a queued/OK response.
- **Actual:** On 2026-12-04 the operator explicitly authorized the persisted notification address. One message was sent through the production sender with retries disabled. The provider returned `250 2.0.0 OK` with Message-ID `<179640508675.25856.9472488752311410778@gmail.com>`. The operator confirmed the message arrived in the persisted inbox.
- **Root cause:** Authorization/evidence gap, not a code defect.
- **Affected:** SMTP provider, notification runtime.
- **Dependencies:** NM-PW-SMTP-001, NM-PW-SMTP-002.
- **Proposed correction:** Completed — authorized one controlled send, captured the sanitized provider response and message ID, and confirmed receipt.
- **Required test:** Controlled send-test with approved recipient; sanitized evidence in `docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json`.
- **Status:** **FIXED — VERIFIED 2026-12-04** (provider accepted; inbox receipt confirmed). Recipient masked in evidence.

### NM-PW-SMTP-004 — Sender claimed delivery without provider evidence or retry boundary

- **Severity:** Medium
- **Screen:** Notifications
- **Reproduction:** Inspect the pre-fix `SmtpEmailSender.send()` result: it returned only `{ok, detail, sent_at}`, used `send_message()` without exposing the final response or Message-ID, and said “delivered” for mere SMTP acceptance. No transient retry boundary existed.
- **Expected:** A result records the final SMTP code/response and Message-ID, distinguishes acceptance from inbox delivery, and retries only bounded transient failures.
- **Actual:** Operators could not audit the handoff and could mistake provider acceptance for inbox placement.
- **Root cause:** The sender discarded the protocol responses and had no retry policy.
- **Affected:** `src/novacontrol/novamarket/notifications.py`, Notifications test-success copy.
- **Dependencies:** None.
- **Proposed correction:** Use explicit `MAIL FROM`/`RCPT TO`/`DATA`, capture the final response and a unique Message-ID, retry only transient failures with a bound/backoff, and record accepted/attempts in notification status.
- **Required test:** Fake transport for unconfigured settings, connection/transaction timeout, 4xx, 5xx, auth failure, retry limit, response capture and secret redaction.
- **Status:** **FIXED** — 16 notification tests pass; real delivery separately verified under NM-PW-SMTP-003.

## Navigation and UX findings

### NM-PW-NAV-001 — 44 flat navigation buttons overwhelm the sidebar

- **Severity:** High
- **Screen:** Global navigation
- **Reproduction:** Count `ALL_NAV_ITEMS` before this pass: 44 entries under seven group labels, all rendered as a flat list.
- **Expected:** A small number of task-oriented workspaces with one level of contextual sub-navigation; every capability reachable.
- **Actual:** Every page competed for attention in the sidebar.
- **Root cause:** Navigation grew one button per backend screen.
- **Affected:** `web/src/nav.ts`, `web/src/App.tsx`, `web/src/styles.css`.
- **Dependencies:** None.
- **Proposed correction:** Nine top-level workspaces (Dashboard, Markets, Research & Predictions, Trading, Portfolio, Strategies & Automation, Data & Intelligence, Notifications, Settings & System) and workspace-local tabs for pages.
- **Required test:** Every route reachable from exactly one workspace tab; active workspace and active tab correct; responsive overflow.
- **Status:** **FIXED in code** — TypeScript and production build pass. Rendered visual review not performed.

### NM-PW-NAV-002 — Breadcrumb used the page title without workspace context

- **Severity:** Low
- **Screen:** Global topbar
- **Reproduction:** Navigate to a page; breadcrumb shows `NovaMarket / <page>` only.
- **Expected:** The workspace and page are both clear.
- **Actual:** Workspace is implicit in the sidebar.
- **Root cause:** Breadcrumb composed from `titleForRoute` only.
- **Affected:** `web/src/App.tsx`.
- **Dependencies:** NM-PW-NAV-001.
- **Proposed correction:** Include the workspace label before the page title.
- **Required test:** Breadcrumb text for portfolio subroutes.
- **Status:** **OPEN**.

### NM-PW-NAV-003 — Missing titles for new/renamed pages

- **Severity:** Low
- **Screen:** Manual Trading, Prediction Workspace
- **Reproduction:** See NM-PW-MAN-003.
- **Expected/actual:** As above.
- **Root cause:** Incomplete title map.
- **Affected:** `web/src/nav.ts`.
- **Dependencies:** NM-PW-NAV-001.
- **Proposed correction:** Add labels.
- **Required test:** Title map covers every `ALL_NAV_ITEMS` id.
- **Status:** **FIXED**.

## Cross-cutting and verification gaps

### NM-PW-SYS-001 — Full real-user acceptance was not executed

- **Severity:** High (release gate)
- **Screen:** All
- **Reproduction:** The original audit had no NovaMarket API listener on 8000/8001/8002 and no authorized isolated paper environment. The 2026-12-04 runtime was rankings/ingestion-only and did not submit an order, prediction or email.
- **Expected:** The 24 workflows in the brief are exercised through the UI with persisted results verified.
- **Actual:** Backend unit/integration suites and the production frontend build pass; the rankings UI subset was driven end-to-end, but the remaining workflows were not.
- **Root cause:** Environment/authorization gap.
- **Affected:** Release acceptance.
- **Dependencies:** NM-PW-WAL-001, NM-PW-SMTP-003, NM-PW-ING-001.
- **Proposed correction:** Provision an isolated database and approved test recipient; run the acceptance script; capture evidence.
- **Required test:** `NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md` checklist.
- **Status:** **BLOCKED** for product-wide acceptance; rankings/ingestion subset is **RUNTIME-VERIFIED 2026-12-04**.

### NM-PW-SYS-002 — No complete dependency/route deletion was performed

- **Severity:** Low
- **Screen:** All
- **Reproduction:** Static discovery found no dead route that could be safely deleted without a full reference audit; deleting "unused" screens was prohibited.
- **Expected:** Dead code is identified and only then removed with evidence.
- **Actual:** Navigation was consolidated; no routes or components were deleted.
- **Root cause:** Conservative scope control.
- **Affected:** Frontend/backend.
- **Dependencies:** None.
- **Proposed correction:** Complete route-consumer analysis before any deletion.
- **Required test:** Build plus reference search for each removed symbol.
- **Status:** **OPEN**.

## Final acceptance findings — 2026-12-05

### NM-PW-PRD-004 — Second and later gradient forecasts were silently not persisted

- **Severity:** High
- **Screen:** Research & Predictions → Prediction Workspace
- **Reproduction:** Train a model, POST two `/market/forecasts` requests for the same instrument/horizon at different cutoffs, then GET with `engine=gradient`. Both responses are 200; the first has `persisted:true`, the second `persisted:false`, and history contains only the first. The browser toast still says “Forecast generated and stored”.
- **Expected:** Every distinct forecast is immutable and stored; a write failure is an error, never a success toast.
- **Root cause:** Gradient forecasts derived `lifecycle_id` from instrument+horizon only, while `prediction_forecasts` enforces `UNIQUE(lifecycle_id, stage)` and direct forecasts use stage `initial`. `INSERT OR IGNORE` dropped all later rows. LSTM and ensemble had the same key shape.
- **Affected:** `gradient/service.py`, `lstm/service.py`, `ensemble/service.py`, `api/app.py` POST handler, `PredictionWorkspace.tsx`.
- **Repair:** lifecycle ids include the immutable forecast id (ensemble includes its cutoff); POST returns 500 when the generation reports `persisted:false`; regression asserts both distinct generations are persisted and listed. Post-fix runtime `gbf_837dfd53ccbba85cbb05` returned `persisted:true` and the browser showed 2 rows.
- **Required test:** `tests/test_novamarket_gradient.py::TestApiIntegration::test_forecast_train_generate_and_explain_routes` (now asserts persistence and two stored ids).
- **Status:** **FIXED — VERIFIED 2026-12-05**.

### NM-PW-AUD-001 — Audit retention rewrite failed with access denied and misreported the append as lost

- **Severity:** High (audit-trail degradation; no financial mutation)
- **Screen:** System → Activity and Audit / `/audit`
- **Reproduction:** Concurrent API requests trigger audit appends and cap-driven pruning. `os.replace` of the staged JSONL fails with `WinError 5` while another thread reads the same file; `record()` propagates the prune exception and logs “audit record was not written” even though the append succeeded. Stale `audit.jsonl-*.tmp` files accumulated.
- **Expected:** Serialised file operations; a durable audit row must never be reported as lost because retention failed.
- **Root cause:** No lock around append/read/prune; prune failure propagated through the successful record path.
- **Affected:** `src/novacontrol/audit/logger.py`.
- **Repair:** `RLock` serialises append, prune, delete, clear, read and report; `record()` counts a prune failure as degradation but returns the already-durable record. Regression: `test_a_failed_prune_does_not_discard_the_record_that_was_just_appended`.
- **Verification:** `28 passed, 4 subtests`; post-restart `/audit` = 5,000 records, 0 write failures, `degraded:false`; Activity page = 18 events / 1,000 audit rows.
- **Status:** **FIXED — VERIFIED 2026-12-05**.

## Verification log

| Command | Result |
|---|---|
| `python -m pytest tests/test_novamarket_host_pipeline.py tests/test_novamarket_live_ops.py -q` | 26 passed in 77.17s |
| `python -m pytest tests/test_novamarket_host_pipeline.py -q` | 20 passed in 18.13s after the final dotenv tests were added |
| `python -m pytest tests/test_novamarket_prediction.py tests/test_novamarket_wallet.py tests/test_novamarket_forecasting.py -q` | 180 passed, 57 subtests passed in 65.93s |
| `python -m pytest tests/test_novamarket_wallet.py tests/test_novamarket_wallet_migration.py -q` | 83 passed, 22 subtests passed in 43.11s |
| `ruff check` + `mypy` on the migration module, CLI and tests | clean |
| `python -m pytest tests/test_env_and_admin_token.py -q` | 7 passed in 0.20s |
| `python -m pytest tests/test_novamarket_api.py::NovaMarketStatusApiTests -q` | 3 passed in 22.54s |
| `python -m pytest tests/test_novamarket_marketdata.py -q` | 52 passed, 2 skipped, 7 subtests passed in 55.16s |
| `python -m pytest tests/test_novamarket_marketdata.py::ServiceIntegrationTests -q` | 6 passed in 16.82s |
| `python -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py -q` | 81 passed, 2 skipped (deliberate live-provider guards), 7 subtests, 44.29s, exit 0 |
| `python -m pytest tests/test_novamarket_api.py -q` (runtime rerun) | 66 passed, 351 subtests, 385 warnings, 343.34s, exit 0 |
| `python -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | 27 passed, 18.36s, exit 0 |
| `python -m pytest tests/test_novamarket_api.py -vv --durations=0 -o faulthandler_timeout=60` | 66 passed, 351 subtests passed, 385 warnings in 432.19s, exit 0 (previously cut off by the 295s command limit, not hung) |
| `python -m mypy src/novacontrol/novamarket/service.py` | Success, no issues found |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py src/novacontrol/novamarket/host/__main__.py` | Success, no issues found |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py -q` (SMTP closure) | 16 passed, 1.46s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` (SMTP closure) | 36 passed, 93.04s (pytest output); host-only rerun 20 passed, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` (SMTP closure) | 66 passed, 351 subtests passed, 246.04s, exit 0 |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py` (SMTP closure) | Success: no issues found in 1 source file |
| `cd web && npm run build` (SMTP closure) | TypeScript + Vite build passed in 10.60s; 1,471.96 kB JS bundle, existing chunk-size warning |
| `pytest tests/test_novamarket_prediction.py tests/test_novamarket_forecasting.py tests/test_novamarket_gradient.py tests/test_novamarket_lstm.py tests/test_novamarket_statistical.py tests/test_novamarket_evaluation.py tests/test_novamarket_multitimeframe.py tests/test_novamarket_ensemble.py -q` | **279 passed, 49 warnings, 49 subtests**, 217.23s, exit 0 (final rerun after persistence fix) |
| `pytest tests/test_novamarket_api.py -q` (final) | **66 passed, 385 warnings, 351 subtests**, 323.65s, exit 0 |
| `pytest tests/test_novamarket_universe.py tests/test_novamarket_execution.py tests/test_novamarket_portfolio.py -q` | **108 passed, 43 warnings**, 43.63s, exit 0 (final rerun) |
| `pytest tests/test_novamarket_wallet.py tests/test_novamarket_wallet_migration.py -q` | **83 passed, 22 subtests**, 62.83s, exit 0 |
| `pytest tests/test_novamarket_marketdata.py -q` | **62 passed, 2 skipped, 7 subtests**, 93.75s, exit 0 |
| `pytest tests/test_audit.py -q` | **28 passed, 4 subtests**, 0.75s, exit 0 |
| `mypy` + `ruff` on wallet migration module/CLI/tests | clean, exit 0 |
| `cd web && npm run build` (final UI) | passed, 18.22s, 1,473.43 kB JS, existing chunk-size warning |

## Open items summary

| ID | Severity | Status | Blocker |
|---|---|---|---|
| NM-PW-MKT-001 | High | RESOLVED (current store); RUNTIME-VERIFIED | 149/150 tracked instruments fresh; 20/18 NSE and 16/2 BSE rendered |
| NM-PW-ING-001 | High | RESOLVED; RUNTIME-VERIFIED | isolated feature API ran real cycles; targeted health defects closed |
| NM-PW-ING-003 | Medium | VERIFIED — RUNTIME-VERIFIED | disabled now explicit; universe/history preserved |
| NM-PW-ING-004 | Medium | VERIFIED — RUNTIME-VERIFIED | provider probes separated from cycle attempt/success |
| NM-PW-ING-005 | Medium | VERIFIED — RUNTIME-VERIFIED | known unsupported separate; healthy reached |
| NM-PW-ING-006 | Low | VERIFIED — RUNTIME-VERIFIED | coverage and timestamps exposed and reconciled |
| NM-PW-MKT-004 | Medium | VERIFIED — RUNTIME-VERIFIED | non-empty slot reasons rendered |
| NM-PW-WAL-001 | Critical | PARTIAL — copy-verified account mapping | live cash consolidation needs operator classification + per-portfolio allocation |
| NM-PW-WAL-003 | High | BLOCKED | canonical wallet |
| NM-PW-PRD-001 | Medium | FIXED — VERIFIED | server-side catalogue search |
| NM-PW-PRD-002 | High | FIXED — VERIFIED | real models; provisional by their own gate |
| NM-PW-PRD-003 | Medium | PARTIAL | synthetic evaluation verified; real outcomes mature 2026-12-11+ |
| NM-PW-PRD-004 | High | FIXED — VERIFIED | lifecycle-key collision; 2 forecasts persisted |
| NM-PW-MAN-001 | High | PARTIAL | automated real-ledger lifecycle PASS; live fill blocked by closed market |
| NM-PW-AUD-001 | High | FIXED — VERIFIED | audit serialised; 0 failures after restart |
| NM-PW-SMTP-003 | High | FIXED — VERIFIED | provider `250`, Message-ID recorded, operator confirmed inbox receipt |
| NM-PW-SYS-001 | High | BLOCKED | isolated acceptance environment |

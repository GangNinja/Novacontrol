# NovaMarket — Market Data Freshness, Ingestion Recovery & Coverage Acceptance

**Date:** 2026-12-08
**Scope:** NovaMarket market-data universe, provider path, ingestion, freshness, ranking coverage and operational automation
**Branch / HEAD:** `feature/novamarket` / `f742379` (worktree only; no commit, push or deploy)
**Live UI:** `http://127.0.0.1:5175` (PID 10972)
**Live API:** `http://127.0.0.1:8035` (PID 21196, launched from `.runtime/nvm-final/launcher.py`)
**Final verdict:** **PARTIAL — software/data handling is correct and fresh Yahoo data is obtainable, but active coverage remains blocked by an explicitly disabled ingestion configuration and stopped scheduler. Top/Bottom remains 3/20.**

## 1. Executive result

The 98-company shortfall is **not a provider outage and not a ranking-calculation defect**. The active runtime is configured with:

```text
data_providers = ["yahoo"]
ingestion.enabled = false
ingestion.running = false
ingestion.universe_size = 0 (configured); effective tracked universe = 151
ingestion.last_report = 1 instrument requested, 0 succeeded, 1 skipped (fixture XNSE:ACCEPT)
```

The persisted configuration is the one loaded by the live app; the `NovaMarket` Windows task last ran on 6 December with result `0xC000013A` (terminated console process), and the service log records `control.stop` / `service.stopped` with `exit_reason: "operator stop"`. No software path silently writes `enabled=false`; this is an operator/runtime stop, and it was preserved as instructed.

Direct read-only Yahoo probes show that the data itself **is available**:

| Probe | Result |
|---|---:|
| Representative NSE sample (`RELIANCE.NS`, `GLENMARK.NS`) | **2/2 companies, 7/7 bars each, 0 rejected** |
| Representative BSE sample (`RELIANCE.BO`, `GLENMARK.BO`) | **2/2 companies, 7/7 bars each, 0 rejected** |
| All 123 excluded listing observations | **122 fresh 2026-12-08 observations; 1 fixture has no Yahoo mapping** |
| Provider bars accepted / rejected | **854 / 0** |
| Latest provider timestamp | **2026-12-08T03:45:00+00:00** on every successful listing |
| Expected latest completed session | **2026-12-08** (NSE/BSE close 15:30 IST) |

The active store was not modified by these probes. The current stored ranking remains:

| Fact | Value |
|---|---:|
| Combined companies | **101** |
| NSE listing observations | **101** |
| BSE listing observations | **26** |
| Total listing observations | **127** |
| Dual-listed companies | **26** |
| Eligible companies | **3** |
| Eligible listings | **4** |
| Excluded companies | **98** |
| Excluded listing observations | **123** |
| Top / Bottom rows | **3 / 3** |
| Snapshot | **2026-12-04T03:45:00+00:00** |
| Selected source | **3 NSE / 0 BSE** |
| Snapshot mixed | **false** |
| Top/Bottom overlap | **3, disclosed** |
| Active store daily-bar instruments | **150** (151 tracked including ACCEPT) |

The 98 exclusions are **97 companies with a 2026-12-02 stored bar (6.41 days old)** and **1 fixture (`XNSE:ACCEPT`) with a 2026-11-20 mark**. The three eligible companies have 2026-12-04 bars (4.41 days old): they pass the existing five-day gate, but they are not the latest completed session. The contract was not changed.

## 2. Initial state and preservation

| Item | Observed |
|---|---|
| Repository | `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl\novamarket` |
| Branch / HEAD | `feature/novamarket` / `f742379` |
| Main worktree | `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl` at `f62b8e2` (`main`) |
| Worktree status | Pre-existing modifications and untracked files preserved; no reset/clean/checkout/stash/revert |
| Live listeners | 5175 (UI), 8035 (API), 9333 (headless Chromium); no 8011 service listener |
| Scheduled task `NovaMarket` | State Ready; last run 2026-12-06 18:44:42; result `3221225786` (`0xC000013A`); action `data/service/run-service.cmd` |
| Scheduled task `NovaMarketAcceptanceMonitor` | Ready; last result 0; read-only observer, not an ingestion worker |
| Service log | `data/service/service.log` contains `control.stop` and `service.stopped` with `exit_reason: "operator stop"` |
| Active API data dir | `.runtime/nvm-final/data` |
| Active config | `.runtime/nvm-final/data/novamarket.json` |
| Separate service stores | `data/service/xnse` and `data/service/xbom`; not the live API’s store |
| Service checkpoints | Both exchanges last completed **2026-12-07**; 2,974 NSE rows and 5,248 BSE rows in their own stores |

The active API is **not** the scheduled task instance: the process command line is `.runtime/nvm-final/launcher.py`, which calls `create_app(data_dir=BASE / "data")`. The scheduled service configuration and the live API configuration are therefore two separate operational paths.

## 3. Why ingestion is disabled

### 3.1 Evidence chain

1. The live status route returns `ingestion.enabled=false`, `running=false`, `universe_size=0`, `cycles=67`, and `ingestion_health.state="stopped"`.
2. The active persisted config has `ingestion.enabled=false`, `universe=[]`, intervals `["1d"]`, poll 3600 s and `run_when_closed=true`.
3. `IngestionSettings.enabled` defaults to **False** by design (`settings.py`): ingestion is an explicit operator decision.
4. `NovaMarketService._start_ingestion_if_configured()` stops the worker when `enabled` is false; it does not start it.
5. The scheduled host is not running; its own log records an operator stop. No scheduled task has a next run.
6. The provider is enabled and healthy (Yahoo circuit closed, last successful OHLCV at 13:00:18Z today), so missing provider configuration is not the reason.
7. Calendar state is valid: NSE/BSE are closed after the 15:30 IST session; the last completed session is 2026-12-08. The calendar is not blocking a valid close-of-day bar.
8. There is no evidence of a code defect that writes `false`: the value is persisted at 2026-12-05 and the service process was stopped by an operator action.
9. The **API runtime loop is still alive** (`task_running=true`, 3600-second plan) and performs a held-position refresh independent of `ingestion.enabled`. The only held instrument currently is `XNSE:ACCEPT` (the fixture), which is skipped before provider routing; the latest report at **2026-12-08T14:02:21Z (cycles 67)** has 0 provider attempts and 0 bars inserted. This is not a full-universe cycle and did not refresh the 98 stale companies. It is documented as MD-06, not treated as an ingestion restart.

### 3.2 Classification

**Explicitly disabled by the operator / operational stop.** Not blocked by provider availability, calendar, missing credentials, malformed configuration, or a demonstrated ingestion code defect. The setting and stopped worker were preserved.

The effective universe is **151 stored daily series**, derived by the service when the configured universe is empty. The `ingestion.universe_size=0` field reports the **configured** list, while `ingestion_health.universe_size=151` reports the effective tracked universe; this is a configuration/effective distinction, not a second scheduler. The latest report at **14:02:21Z** was a **selective runtime position refresh** for `XNSE:ACCEPT` (the held fixture), not a full universe cycle. That is why it says requested 1/succeeded 0/skipped 1 while the feed is stopped; it fetched nothing and wrote no bar.

## 4. Provider audit

### 4.1 Configured source: Yahoo Finance chart endpoint

| Property | Observed |
|---|---|
| Source class | **Third-party, unofficial, delayed**; not an official exchange feed and not a licensed real-time feed |
| Endpoint | `https://query1.finance.yahoo.com/v8/finance/chart/` |
| Credentials | None; no key or account |
| NSE mapping | `XNSE:<symbol>` → `<symbol>.NS` |
| BSE mapping | `XBOM:<symbol>` → `<symbol>.BO` |
| Intervals | 1m, 5m, 15m, 20m (exact 4×5m aggregate), 30m, 1h, 1d, 1wk, 1mo |
| Historical window | Declared 3,650 days; intraday limits are shorter and disclosed |
| Rate limit | Declared 60 requests/minute; adapter limiter and retry policy apply |
| Historical/latest OHLCV | **Verified live** for both exchanges |
| Current availability | **Available**; provider health `ok`, circuit `closed` |
| License/automation suitability | Free/delayed only; redistribution or commercial use requires a licensed provider; endpoint can change without notice |
| Known limitation | Unofficial source; not evidence of licensed real-time delivery |

### 4.2 Official exchange importers (not configured in the live API)

Resumable NSE and BSE **official bhavcopy** importers exist in the codebase and are used by the separate host campaign. The service stores hold checkpoints for **2026-12-07** (NSE 2,974 rows; BSE 5,248 rows). They are **not** registered as the live API’s `data_providers`, the live ingestion configuration does not call them, and they were not substituted for Yahoo. They are a possible official-source recovery path, not the current live path.

### 4.3 Read-only provider sample

`provider_sample_results.json` records the small first sample:

| Instrument | Provider symbol | Received | Accepted | Rejected | Latest |
|---|---|---:|---:|---:|---|
| `XNSE:RELIANCE` | `RELIANCE.NS` | 7 | 7 | 0 | 2026-12-08T03:45:00+00:00 |
| `XBOM:RELIANCE` | `RELIANCE.BO` | 7 | 7 | 0 | 2026-12-08T03:45:00+00:00 |
| `XNSE:GLENMARK` | `GLENMARK.NS` | 7 | 7 | 0 | 2026-12-08T03:45:00+00:00 |
| `XBOM:GLENMARK` | `GLENMARK.BO` | 7 | 7 | 0 | 2026-12-08T03:45:00+00:00 |

All bars were INR, source timezone `Asia/Kolkata`, UTC-aware, with positive prices, valid high/low/open/close containment and non-negative volume. The daily timestamp is **bar start** (09:15 IST = 03:45 UTC), not a close timestamp relabelled as a quote.

### 4.4 Full excluded-listing probe

`provider_coverage_results.json` and `.csv` cover all **123 listing observations** owned by the 98 excluded companies:

- **122** returned a fresh daily series whose latest bar is **2026-12-08**.
- **1** failed: `XNSE:ACCEPT`, fixture mapping only (`fixture: ACCEPT`), no Yahoo symbol. This is a known fixture, not a provider outage.
- **854** provider bars were accepted; **0** rejected.
- All 122 successful instruments had 7 valid rows in the probe window.
- Split: NSE had 98 excluded listing observations — 97 fresh and the one fixture missing; BSE had 25 — all 25 fresh.
- No provider request wrote the store; no ingestion configuration changed.

## 5. Full pipeline audit

```text
Yahoo chart → adapter parse → normalize → validate → instrument mapping
→ company identity → dedupe → append-only SQLite → freshness → ranking → API → UI
```

| Stage | Evidence | Result |
|---|---|---|
| Fetch | 4-bar sample + 123-listing probe | **PASS** |
| Parse / normalize | adapter returned Decimal/aware values; no malformed row in sample | **PASS** |
| Validate | 0 rejected in sample; active store invalid checks all 0 | **PASS** |
| NSE/BSE mapping | 4,946/4,946 non-fixture NSE/BSE instruments use correct `.NS`/`.BO`; 3 synthetic fixtures have no Yahoo symbol | **PASS** |
| Company identity | 101 companies; 26 dual-listed; 75 NSE-only; 0 BSE-only; `symbol+name`; no company-key duplicates within sections | **PASS** |
| Dedupe | 39,927 active bars; 0 duplicate `(instrument, provider, interval, observed_at)` identities | **PASS** |
| Timestamp | UTC-aware; provider source timezone recorded; 0 future timestamps | **PASS** |
| OHLCV | 0 non-positive, 0 high<low, 0 open/close outside range, 0 negative volume | **PASS** |
| Persistence | isolated temp SQLite: 40 bars inserted, 4/4 instruments succeeded | **PASS** |
| Idempotency | repeated isolated collection: 0 inserted, 10 duplicates on each repeat | **PASS** |
| Freshness | 3 selected rows at 2026-12-04, 98 excluded at 2026-12-02 or older; no stale row selected | **PASS for the existing contract** |
| Ranking snapshot | Top/Bottom same snapshot, metric, period and eligible set; `snapshot_mixed=false` | **PASS** |
| Full 20 coverage | Only 3 eligible companies / 3 rows per panel; configuration off | **BLOCKED (operational)** |

### 5.1 Store-level results

| Check | Result |
|---|---:|
| Instruments | 4,949 |
| NSE / BSE instruments | 2,476 / 2,473 |
| Bars | 39,927 |
| Daily bars | 35,010 |
| Observations | 4,247 |
| Duplicate bar identities | **0** |
| Invalid OHLCV / negative volume | **0** |
| Future-dated bars | **0** |
| Yahoo mapping suffix errors | **0** |
| Mapping missing (fixtures) | **3** (`XNSE:ACCEPT`, `XNSE:PI10VERIFY`, `XNSE:PI10LONG`) |

Latest daily-bar counts by date include six 2026-12-08 bars, six 2026-12-07 bars, nine 2026-12-04 bars, nine 2026-12-03 bars, and 150 2026-12-02 bars. The selective post-2-December retrievals explain the small newer set; they are **not** evidence of a full universe cycle.

### 5.2 The 98 excluded companies

The complete company-level table is in `excluded_company_diagnostics.json` and `.csv`. Categories:

| Category | Companies |
|---|---:|
| Fresh data available; operational ingestion disabled | **97** |
| Fixture / no provider mapping (`XNSE:ACCEPT`) | **1** |
| Total | **98** |

For 97 companies, the stored bar is 2026-12-02 while the provider had a fresh 2026-12-08 bar for the relevant NSE and/or BSE listing. For `XNSE:ACCEPT`, the stored mark is 2026-11-20 and no Yahoo mapping exists; it is correctly excluded rather than invented. The three currently eligible companies have 2026-12-04 bars and are inside the five-day gate, but are not current-session bars.

## 6. Controlled validation

### 6.1 Read-only provider probes

The sample and the 123-listing coverage probe used a direct `YahooAdapter` with `UrllibTransport`, a 1.05-second limiter, and no `MarketDataStore` instance. Nothing was written to the live store. The active store counts remained **39,927 bars / 4,247 observations / 4,949 instruments** after the probes.

### 6.2 Isolated persistence and idempotency

`isolated_pipeline.py` created a temporary SQLite store under the evidence directory and registered the same four sample instruments. It did not copy or open the live store for writes.

| Result | Value |
|---|---:|
| Requested / succeeded / failed | 4 / 4 / 0 |
| Bars inserted | 40 |
| Bars rejected | 0 |
| Integrity failures | 0 |
| Latest stored bar | 2026-12-08T03:45:00+00:00, valid, closed_market |
| Repeat collection 1 | 0 inserted, 10 duplicates, 0 rejected |
| Repeat collection 2 | 0 inserted, 10 duplicates, 0 rejected |
| Idempotent | **true** |

This proves the same fresh provider path can populate a store and is idempotent. It is not a production refresh and was intentionally not pointed at the live store.

### 6.3 What was not run

- No full-universe live ingestion worker, one-shot API ingest, market refresh or ranking recalculation was triggered by this task.
- No production configuration was edited; `ingestion.enabled` remains false and the worker remains stopped.
- No official bhavcopy download or import was run against the live API.
- No order, preview, fill, wallet, ledger, portfolio, capital, holding, approval or trading action was performed.

## 7. Live API and UI

### API (`/market/data/status`, `/market/universe/status`)

- `ingestion.state="stopped"`, `enabled=false`, `running=false`.
- Effective universe **151**; configured universe **0**; `universe_source=tracked_daily_bars`.
- Provider `yahoo` enabled, healthy, circuit closed.
- Last cycle: requested 1 / succeeded 0 / skipped 1 / unavailable 0 / failed 0; bars 0; fixture `XNSE:ACCEPT`.
- Combined: **101 companies, 3 eligible, 98 excluded, 123 excluded listings, 3 top, 3 bottom**, snapshot 2026-12-04, latest ranking 2026-12-08T08:40:29Z.

### UI (live Rankings page at 390×844 and 1440×900)

The page reports:

- `3 eligible · 101 unique companies`
- `Top 3/20 · Bottom 3/20`
- `98 companies had no eligible listing (123 listing observations)`
- `Daily-bar feed stopped`
- `requested 1 · succeeded 0 · skipped 1 · unavailable 0 · failed 0 · bars inserted 0 · provider failures 0`
- `last completed cycle …` after the fix below

The page does not present the three stale rows as current; it discloses the partial coverage, the overlap and the missing slots. The active page did not show a fabricated 20-entry list.

## 8. Software fix applied

**MD-03 (Low, observability).** The Rankings banner labelled a cycle with `succeeded=0` and `skipped=1` as the **“last successful cycle.”** The cycle was successful in the narrow sense that it completed without an exception, but no bar was collected. The correct user-facing meaning is **last completed cycle**.

- Changed `web/src/pages/rankingsHealth.ts` to say `last completed cycle`.
- Updated the pinned test in `web/tests/rankings-health.test.ts`.
- Live UI now shows `last completed cycle …` and no longer contains `last successful cycle`.
- No backend, ranking, freshness or ingestion behavior changed.

## 9. Checks

| Command | Result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **160 passed, 2 skipped, 7 subtests passed** in 64.91s, exit 0 |
| `node --test tests/rankings-health.test.ts` | **8 passed, 0 failed**, exit 0 |
| `npm run build` (web) | **passed**, exit 0; pre-existing chunk-size and dynamic-import advisories remain |
| Live API reads | 200; status/rankings payloads reconcile |
| Live UI | Rankings shows 3/3, 98/123 and stopped-feed copy; corrected last-cycle wording observed |
| Provider sample | 4/4 instruments, 28/28 bars accepted |
| Provider coverage | 122/123 listing observations fresh; 1 fixture missing mapping |
| Isolated pipeline | 4/4 instruments, 40 bars, 0 integrity failures, idempotent |
| Store validation | 39,927 bars checked; 0 duplicates, 0 invalid, 0 future |
| Full repository test suite | **Not run**; only the relevant focused suites and build were used |

## 10. Verdict and remaining blocker

**PARTIAL.**

- **Software correctness:** PASS for the tested provider, normalization, validation, mapping, dedupe, persistence, freshness and ranking path.
- **Provider availability:** PASS for Yahoo; direct live data was returned for both NSE and BSE. It is unofficial/delayed, not a licensed feed.
- **Data freshness:** FAIL for the active store. 98 companies are excluded; 97 are stale at 2026-12-02; the remaining company is a fixture at 2026-11-20. The three eligible companies pass the five-day gate at 2026-12-04 but are not current-session bars.
- **Company coverage:** PARTIAL. 3/101 eligible in the active ranking; 97/98 excluded companies have fresh data obtainable; 1 is a fixture with no mapping.
- **Listing coverage:** PARTIAL. 4/127 eligible; 122/123 excluded listing observations are fresh from Yahoo; 1 fixture is unmapped.
- **Operational automation readiness:** NOT READY. The ingestion worker is explicitly disabled, the scheduled host is not running, and no full-universe cycle after 2026-12-02 is evidenced in the status or bar distribution.
- **Full 20/20:** **BLOCKED by the operator-disabled ingestion configuration**, not by a proven provider shortage. The current 3/20 is correctly displayed; no stale row was promoted and no data was fabricated.

### Required operator decision

To make the active coverage current, an operator must explicitly authorize a **bounded data-only ingestion/refresh** (or re-enable the existing worker) against the live store. That was not done here. The provider path has been proven safe by read-only probes and an isolated idempotent store test; executing it against the live store remains a data mutation and needs authorization. No credentials or new external account are required for Yahoo. No freshness-gate, ranking-formula or ranking-order change is proposed.

## 11. Evidence

- Coverage matrix: [MARKET_DATA_FRESHNESS_VERIFICATION_MATRIX_2026-12-08.md](MARKET_DATA_FRESHNESS_VERIFICATION_MATRIX_2026-12-08.md)
- Defect register: [MARKET_DATA_INGESTION_DEFECT_REGISTER_2026-12-08.md](MARKET_DATA_INGESTION_DEFECT_REGISTER_2026-12-08.md)
- Raw evidence: `tmp/market_data_freshness_acceptance_2026-12-08/`
  - `market_data_status.json`, `market_universe_status.json`, `market_universe_rankings.json`
  - `provider_sample_results.json`
  - `provider_coverage_results.json` / `.csv`
  - `excluded_company_diagnostics.json` / `.csv`, `excluded_company_summary.json`
  - `isolated_pipeline_result.json`
  - `active_store_validation.json`
  - `pytest-marketdata.log`, `node-rankings-health.log`, `frontend-build.log`
  - provider/company/store/isolated scripts and stdout logs
  - `ui_check.json` (live UI evidence)

No financial state, order, approval, wallet, portfolio, capital, transaction or ledger was modified. No commit, push or deployment was made.

## Addendum — 2026-12-09 authorized live ingestion

**Status: PARTIAL — data acceptance PASS at 20/20; process compliance PARTIAL.**

The operator authorized one bounded live Yahoo cycle against `.runtime/nvm-final`. The full-universe request returned HTTP 200: **151 requested, 149 succeeded, 2 skipped, 282 provider attempts, 0 failures, 719 bars inserted, 30,808 duplicates, 0 rejected, 131 quotes inserted**. The store moved from **40,178 to 40,897 bars** and **4,267 to 4,398 observations**; instruments stayed at **4,949**. New rows had **0 invalid, 0 future, 0 unmapped, 0 currency or timezone mismatches**.

The supported `POST /market/universe/refresh` then produced **101 fresh ranking-eligible companies, 127 eligible listings, 20 Top and 20 Bottom**, with **0 overlap** and one excluded fixture (`XNSE:ACCEPT`). The five-day gate was unchanged. The combined panels meet 20/20; NSE Bottom is 17 and BSE Top/Bottom are 15/4 because of the existing 20-point threshold.

Two process deviations are material. A preflight Market page opened at 14:45:31Z and triggered a one-instrument `session-ui` refresh (1 provider attempt, 0 inserted, 250 duplicates). The existing runtime loop then recorded a fixture-only skip at 15:06:49Z (0 provider attempts, 0 bars). The authorized full cycle is cycle 16; the counter ended at 17. The live last-cycle banner shows the later fixture skip, not the full cycle (MD-08).

All main-database financial tables are byte-identical. The separate portfolio-management scheduler wrote one advisory `retain_cash` cycle with `financial_mutation=false`, `cash_mutation=false`, `balance_modified=false`, `order_submission=false`, and no position or rebalance change. No rollback was attempted.

Full report: [AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md](AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md). Evidence: `tmp/authorized_live_ingestion_2026-12-09/`.

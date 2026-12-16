# NovaMarket — Market Data Freshness & Coverage Verification Matrix

**Date:** 2026-12-08
**Subject:** `feature/novamarket` at `f742379`, live API `.runtime/nvm-final/data`, UI 5175 / API 8035
**Verdict legend:** PASS = verified in the live system or an isolated equivalent where explicitly stated; PARTIAL = truthful but incomplete coverage; BLOCKED = cannot be completed without an unperformed external action/authorization; NOT RUN = deliberately not exercised.

## A. Freshness and data-safety criteria

| # | Criterion | Result | Evidence |
|---:|---|---|---|
| 1 | No fabricated, extrapolated or placeholder market bar; synthetic fixtures are not routed to Yahoo or promoted as real prices | **PASS** | `XNSE:ACCEPT` is skipped before provider routing with `fixture=true`; no synthetic row in the ranking; 3 fixtures unmapped, not fabricated. |
| 2 | Five-day/daily freshness gate remains in force; no stale bar is eligible | **PASS** | Config `freshness.daily_stale_sessions=5`; 97 companies at 6.41 days excluded; ACCEPT at 18.19 days excluded; three 4.41-day bars eligible; no gate code changed. |
| 3 | Stale data produces explicit exclusion rather than silent replacement or a fake last price | **PASS** | 98 `STALE_DATA` exclusions in `excluded_company_diagnostics`; UI shows 98 excluded / 123 observations; no stale promotion found. |
| 4 | Valid OHLCV only; no duplicate bar identity, future timestamp or invalid range in the active store | **PASS** | 39,927 bars checked: 0 duplicates, 0 non-positive prices, 0 high<low, 0 open/close outside range, 0 negative volume, 0 future timestamps. |
| 5 | NSE and BSE remain separate instruments with correct Yahoo suffixes | **PASS** | 4,946 non-fixture instruments map correctly to `.NS`/`.BO`; 2,476 NSE / 2,473 BSE; 26 dual-listed companies retain distinct listings. |
| 6 | Canonical identity prevents NSE/BSE double-counting | **PASS** | Exact 101 companies / 127 listings / 26 dual / 75 NSE-only / 0 BSE-only; 26 duplicate company identities removed. |
| 7 | Provider data is normalized to UTC-aware, INR, Asia/Kolkata daily bars with valid shape | **PASS** | Representative 4-instrument sample: 28/28 accepted, valid OHLCV, INR, source timezone `Asia/Kolkata`, latest `2026-12-08T03:45:00+00:00`; 0 rejected. |
| 8 | Expected session is the latest completed NSE/BSE session, not a date heuristic | **PASS** | Calendar returns NSE/BSE state `closed`, `coverage=True`, last close `2026-12-08T15:30:00+05:30`, no holiday; matches expected session. |
| 9 | Provider availability is proven across the excluded universe, not only one symbol | **PASS WITH LIMITATION** | 123/123 listing observations requested; **122 fresh 2026-12-08**; **1 missing mapping = fixture ACCEPT**; 854 accepted, 0 rejected. Not a real-company outage. |
| 10 | Both official-exchange paths are considered and not silently mixed | **PASS** | Active config is Yahoo only; NSE/BSE official bhavcopy importers exist in separate service paths with 2026-12-07 checkpoints, but are not wired into the live API and were not substituted. |

## B. Ranking and coverage criteria

| # | Criterion | Result | Evidence |
|---:|---|---|---|
| 11 | Eligible universe is computed from the same snapshot for Top and Bottom | **PASS** | Both consume 3 companies; snapshot `2026-12-04T03:45:00+00:00`; `snapshot_mixed=false`; metric/period/eligible set shared. |
| 12 | No stale or ineligible company is included in the ranking | **PASS** | 3/3 entries are the eligible set; all 98 excluded companies absent from Top/Bottom; no negative/missing price used. |
| 13 | Top/Bottom counts and overlap are truthful and reconciled | **PASS** | Top 3 / Bottom 3, overlap 3 explicitly disclosed; no fabricated 20 rows; `requested`/`succeeded`/`skipped` coverage reconciles. |
| 14 | Full Top 20 / Bottom 20 coverage | **BLOCKED** | Active ranking has only **3 eligible / 3 rows per panel**; 98 companies excluded because ingestion is stopped; no authorized refresh was performed. This is not a software count bug. |
| 15 | Provider freshness can update the active ranking without weakening the gate | **BLOCKED (active); PASS (isolated)** | Direct provider probes obtained fresh data but wrote nothing; isolated pipeline inserted 40 bars for 4 instruments with 0 failures. No active ingestion/ranking refresh was authorized. |
| 16 | Ingestion and persistence are idempotent and reject duplicates | **PASS (isolated)** | Temp SQLite: 40 bars inserted; repeat collections inserted **0**, duplicate **10 each**, rejected **0**; live store 0 duplicate identities. |
| 17 | Rankings UI/API exposes excluded companies, missing slots and provider coverage honestly | **PASS** | Live UI: `3 eligible · 101 unique companies`, `Top 3/20 · Bottom 3/20`, `98 companies had no eligible listing`, `requested 1 · succeeded 0 · skipped 1`, `last completed cycle`; no 20-row fabrication. |
| 18 | Provider failures remain visible rather than suppressed | **PASS** | Status exposes provider attempts/failures, `known_fixtures`, coverage reconcile; fixture skip is labelled `skipped`, not success; no errors swallowed. |
| 19 | Confirmed observability defect is fixed | **PASS (fixed)** | `last successful cycle` → `last completed cycle`; Node test **8/8**, build passed, live page observed with corrected copy. |

## C. Operational, verification and safety criteria

| # | Criterion | Result | Evidence |
|---:|---|---|---|
| 20 | Ingestion is operational and recovers automatically after a stopped process | **BLOCKED** | `ingestion.enabled=false` persisted; configured worker stopped; `NovaMarket` last result `0xC000013A`, no next run; 8011 absent; no automatic enable. The API runtime loop also performs a held-position refresh (fixture skipped, 0 bars; MD-06), but that is not a full-universe ingestion worker. |
| 21 | Full source/test/build regression for the changed path | **PASS with stated scope** | Focused market-data suites: **160 passed, 2 skipped, 7 subtests**; Rankings Node test **8 passed**; web build passed. Full repository suite not run. |
| 22 | Full 20/20 acceptance can be signed off as PASS | **BLOCKED** | 3/20 per panel; full coverage requires an explicitly authorized data-only ingestion. Provider data is obtainable for 97/98 excluded companies; the remaining one is a fixture. |
| 23 | No financial or trading state changed | **PASS** | No orders, approvals, portfolio/wallet/ledger/capital/holding/broker or trading route was called; read-only probes and isolated store only. |
| 24 | No production configuration, schedule or data was mutated by this task | **PASS** | Active config unchanged (`enabled=false`, Yahoo, empty configured universe); live store counts unchanged at 39,927 bars / 4,247 observations; no commit/push/deploy. |

## D. Test evidence

| Check | Command | Result |
|---|---|---|
| Market-data, universe, live-ops, host-pipeline | `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **160 passed, 2 skipped, 7 subtests passed**, 64.91s, exit 0 |
| Rankings health | `node --test tests/rankings-health.test.ts` | **8 passed**, 0 failed |
| Web production build | `npm run build` (in `web`) | **passed**, exit 0 |
| Active store read-only validation | `tmp/.../store_validation.py` | **39,927 rows; 0 duplicate/invalid/future** |
| Provider sample | `tmp/.../provider_sample.py` | **28 accepted / 0 rejected** |
| Full excluded-listing probe | `tmp/.../provider_coverage.py` | **122 fresh / 1 fixture / 0 real failures** |
| Isolated pipeline | `tmp/.../isolated_pipeline.py` | **4/4 success; 40 bars; 0 integrity failures; idempotent** |
| Live API | GET `/market/data/status`, `/market/universe/status`, `/market/universe/rankings` | 200; counts reconcile |
| Live UI | Rankings at 1440×900 and 390×844 | 3/20 disclosure, excluded coverage, stopped feed; corrected copy observed |

## E. Matrix conclusion

**PARTIAL.**

- The data-handling and ranking software tested here is correct and does not fabricate or promote stale data.
- Yahoo currently provides fresh, valid NSE/BSE daily observations for **122/123** excluded listing observations; one fixture has no real mapping.
- The active ranking remains **3/101 companies, 3 Top and 3 Bottom**, because the live ingestion worker is explicitly stopped. That is an operational/authorization blocker, not a proven provider shortage or ranking-calculation defect.
- The **full 20/20 acceptance is BLOCKED** until an operator authorizes a bounded live data refresh. The full acceptance verdict must not be upgraded to PASS on the strength of the read-only probes or isolated pipeline.

## F. Addendum — 2026-12-09 authorized live ingestion

**Data result: PASS. Process result: PARTIAL.**

| # | Criterion | Result | Evidence |
|---:|---|---|---|
| 14 | Full Top 20 / Bottom 20 coverage | **PASS (combined)** | 20 unique Top and 20 unique Bottom; 101 eligible companies; 127 eligible listings; 0 overlap; `rankings-final.json`; UI 40 rows. NSE Bottom 17 and BSE Top/Bottom 15/4 remain threshold-limited. |
| 15 | Provider freshness updates the active ranking without weakening the gate | **PASS** | One full cycle inserted 719 bars; snapshot `2026-12-09T03:45:00+00:00`; five-day gate unchanged; fixture excluded. |
| 16 | Ingestion and persistence are idempotent and reject duplicates | **PASS (live)** | 30,808 duplicate bars not inserted; 0 duplicate bar IDs; 719 new rows exactly match the report. |
| 17 | Rankings UI/API exposes exclusions and coverage honestly | **PASS with MD-08** | UI shows 101/102, Top 20/20, Bottom 20/20, 1 excluded fixture; last-cycle banner shows the later runtime skip, not the full cycle. |
| 20 | Ingestion is operational after a stopped process | **PASS (manual)** | Manual full cycle succeeded; configured worker remains `enabled=false`, `running=false`; no scheduler activation. |
| 22 | Full 20/20 acceptance can be signed off as PASS | **PARTIAL** | Data/ranking acceptance passes; exact-one-cycle process condition and last-cycle banner do not. |
| 23 | No financial or trading state changed | **PASS with advisory-record note** | All 18 main financial tables byte-identical; PM scheduler wrote one advisory `retain_cash` cycle with `financial_mutation=false`; no balances, holdings, orders or fills changed. |
| 24 | No production configuration, schedule or data was mutated by this task | **PASS** | Ingestion remains disabled; Yahoo only; no scheduled task; no commit/push/deploy/migration. |

Evidence: `tmp/authorized_live_ingestion_2026-12-09/`; report: `AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md`.

## G. Addendum — MD-08 and cycle-accounting remediation (2026-12-09)

| # | Criterion | Result | Evidence |
|---:|---|---|---|
| 25 | The full-universe cycle remains visible after a later partial operation | **PASS** | `ingestion_health.last_full_cycle` = 151 requested / 149 succeeded / 2 skipped / 282 provider attempts / 719 bars; `last_operation` = fixture-only skip. |
| 26 | Partial operations cannot replace the full-cycle coverage | **PASS** | Persisted `last_full_cycle` and `last_full_success`; banner reads them; Node tests cover session-UI, fixture and multiple-full cases. |
| 27 | Operation types and statuses are explicit | **PASS** | `operation_type` and `operation_status`; full scope from effective-universe comparison; `failed`, `interrupted`, `skipped`, `completed`, `empty`. |
| 28 | Failed and interrupted full cycles are unambiguous | **PASS** | Focused tests: failed attempt keeps `last_full_success`; cancelled attempt records `interrupted` and keeps the last success. |
| 29 | Repeated lifecycle delivery does not duplicate records | **PASS** | `operation_id` dedupe; test replays the same snapshot and keeps two full cycles from two distinct operations. |
| 30 | Live API and UI use the corrected definitions | **PASS** | `GET /market/data/status` returns full-cycle and latest-operation fields; Rankings 1440×900 and 390×844 show both; no page overflow. |
| 31 | PM advisory cycle is independent and non-financial | **PASS** | Runtime-hosted `maybe_run`; cycle `pmc_8a003c56e9a63d12f4a7f210` is scheduled, `financial_mutation=false`, `cash.balance_modified=false`, `order_submission=false`, empty positions, zero rebalance changes; PM counts unchanged. |
| 32 | Financial invariants for this remediation | **PASS WITH LIMITATION** | No financial write during the restart or verification; the external `long term` portfolio created at 15:43Z is outside the task and was left intact. |
| 33 | Focused regression and build | **PASS** | Backend 167 passed, 2 skipped, 7 subtests; Node 11 passed; web build passed; `git diff --check` passed. |

**Addendum verdict: PASS WITH LIMITATIONS.** The full-cycle banner and operation accounting are correct in the live API/UI. The main database contains an external portfolio creation that predates the remediation restart and was not changed by this task.

Report: `MD08_CYCLE_ACCOUNTING_AND_PM_SCHEDULER_REMEDIATION_2026-12-09.md`.

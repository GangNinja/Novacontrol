# Project Status

## NovaMarket Forecasting Phase 7 — Evaluation Integrity & Point-in-Time Data Completion (2026-12-15)

**Status: PARTIAL — data-integrity workstreams implemented and tested; untouched holdout BLOCKED; point-in-time universe PARTIAL; forecasting performance FAIL; no deployment.**

- **Workstream A — untouched holdout BLOCKED:** Phase 6 holdout marked reused and not evaluated. New holdout reserved from 2026-12-10 with status `NOT_YET_EVALUABLE`: frozen verified panel ends 2026-12-09, 0 verified panel sessions, 4 official NSE/BSE dates (2026-12-10/11/14/15; 8 exchange-session files) probed but not included or scored, minimum 6 sessions for the 5-session horizon. Manifest SHA-256 `2e07106b...`; contamination guard tested; no holdout used for selection.
- **Workstream B — point-in-time universe PARTIAL:** official NSE EQUITY_L (101 listing dates), NSE delisted (416 metadata-only records, 0 delisted in window), NSE symbol changes (1,080; 97 in window; 0 relevant), BSE scrip master (49 modeled symbols active); BSE JSON APIs HTTP 403. 566 universe records, 98 dual-listed records (49 pairs), 49 BSE listing dates bounded, 0 lookahead violations; `is_point_in_time_complete=false`, `survivorship_bias=true`; no delisted price history or structured suspension records.
- **Workstream C — cash dividends PASS (bounded):** 165 official NSE dividend rows expanded to 245 listing records and 243 aggregates/actions; 141/150 instruments covered; NESTLEIND 2026-07-10 Rs 5 + Rs 2 aggregated to Rs 7; 11 split/bonus + 243 dividends = 254 verified actions, all price-gap supported; raw bars preserved; append-only review/correction ledger; revision/cancellation chain unavailable; 9 instruments have no dividend row.
- **Workstream D — feature quality PASS:** `atr14_pct`/`ret60` Phase 5 flags traced to unadjusted action jumps; adjusted recomputation and prefix invariance pass; raw differences all explained; PSI train-vs-validation counts 27/31/30 over 0.2; target PSI 0.2438/0.3226/0.4393 (`atr14_pct`) and 0.2616/0.2184/0.1706 (`ret60`); residual drift genuine regime-sensitive; no feature removed.
- **Workstream E — fundamentals/news feasibility PASS (disabled):** no free bulk point-in-time archive with original/restatement timestamps; paid/licensed sources excluded; integration disabled; no feature names added.
- **Dataset v7:** 41,093 bars, 150 instruments, 275 sessions, 54 features; 31,943/31,643/31,343 rows; all 7 quality checks pass, 0 residual jumps, 0 stale rows, 0 conflicts; label/split audits pass; content SHA-256 `3764bafa5a4c033d7995c225db4ff9664026e54bbf38c1b57cc5984512a6562f`, file SHA-256 `4803adfe5272de35299cd6b4b12afd376330243c838ecd2b9f3f51f983dad4ce`; two builder runs identical; Phase 5/6 hashes unchanged.
- **Baselines (validation only):** 12 fixed models on identical splits; all coverage 1.0, 0 abstentions; selected short `nm06_random_walk` acc 0.3772/macro F1 0.3522, medium `persistence` 0.3834/0.3135, long `nm06_ewma` 0.5385/0.3118; best validation accuracy majority 0.4290, `nm06_drift` 0.4745, `nm06_drift` 0.5392; no model meets 70% or strict 90/90; performance verdict **FAIL**; untouched holdout not scored.
- **Checks:** new Phase 7 suite 14 passed; focused batch 177 passed + 35 subtests; mypy clean (15 files); Ruff clean; compileall and `git diff --check` pass; full repository suite not rerun; no UI changes.
- **Reports/evidence:** `docs/NOVAMARKET_FORECASTING_PHASE7_EVALUATION_INTEGRITY_2026-12-15.md`, `docs/NOVAMARKET_FORECASTING_DEFECT_REGISTER.md`; evidence in `tmp/forecast_phase7_evaluation_integrity/`. No production/trading/portfolio changes, no paid services, no commit/push/deploy.

## NovaMarket Capability Separation + XBOM Production Readiness (2026-12-15)

**Status: isolated PASS preserved; production remediation package PASS; drift attribution PASS (mechanism/code path; exact caller unlogged); production repair NOT AUTHORIZED; market-open monitoring NOT VERIFIED; regression PASS (relevant groups).**

- **Workstream A — production service-DB drift attribution PASS (mechanism/code path):** root cause is `GET /market/service/status -> host.api.status_payload -> supervisor.service_status`, which opened `HostStore` read-write (WAL checkpoint/delete on close) and then read-only `Campaign` over sorted XNSE/XBOM (SHM mtime updates). Production timeline 2026-12-14 22:07:37 IST (`service .433`, XNSE `-shm .458`, XBOM `-shm .495`) matches; raw-copy reproduction confirmed it. Fixed with `HostStore(read_only=True)` (`mode=ro`, `PRAGMA query_only=ON`) used by `service_status`; regression `test_status_does_not_checkpoint_a_wal_store` passes (host 27 passed). Exact HTTP caller/PID not logged (`access_log=False`) is a recorded caveat. Production service schema/rows unchanged; earlier `f7d8...` baseline was a DELETE conversion artifact.
- **Workstream B — production XBOM remediation package PASS; production repair NOT AUTHORIZED:** production vs accepted comparison found 3 missing official BSE bars (2026-07-08, 2026-12-08 beside Yahoo, 2026-12-10) and 2 unresolved conflicts (2026-11-13, 2026-11-23). Production zero-write dry-run (`production_dry_run_report.json`) left hashes unchanged; expected after main `ecc4a694ef21acbb28f1e7909c0f8a1f36cca9f700c36e0c715cc5c599a82f21` (225 bars/212 sessions; 207 BSE + 18 Yahoo; missing/unresolved `[]`; `market_bars=2061`, `market_corrections=3`; 132 financial tables unchanged). Fresh-copy A/B apply, repeat no-op and rollback (`e445...` + WAL `c1c5...` restored) passed; package B equals accepted isolated repair. Operator steps: `tmp/production_readiness_2026-12-15/package/PRE_EXECUTION_CHECKLIST.md`; stop before production execution and request explicit approval.
- **Workstream C — market-open monitoring NOT VERIFIED:** Phase D 29/29 preserved but after-close deferred `OUTSIDE_TRADING_SESSION` is not a market-open pass. Fresh isolated environment prepared at `tmp/market_open_acceptance_2026-12-16/` with all checks true (isolated paths/config, ports 8036/5176 free, `runtime_actions=false / monitoring_actions=true / ingest_actions=false`, zero orders/fills/intents/authorizations, no credentials, cleanup in `finally`); no process started. Next eligible session 2026-12-16 09:15–15:30 IST; run `tmp/market_open_acceptance_2026-12-16/run_at_market_open.py` during the session; do not simulate the clock or start the production host.
- **Integrated verification:** 164 passed + 13 subtests (focused capability/XBOM/C7/host/pipeline), 56 passed (autonomy/AT-04), 66 passed + 353 subtests (API), host rerun 27 passed; compileall, targeted mypy/Ruff and `git diff --check` pass; no UI changes so frontend tests/tsc/build not rerun (prior 171/tsc/build preserved). Full repository suite not rerun in one pass; prior Phase E 2,300 passed/2 skipped preserved.
- **Production safety:** no production SQLite opened through SQLite engine; no production writes/imports/migrations/process control/credentials/orders/fills/wallet/portfolio/authorization changes, no commit/push/deploy. Final production hashes unchanged (`service 8eec475417fa...`, `XBOM e4452be8dd12...` + WAL `c1c518d0de24...`, `XNSE be7f9b93724d...` + WAL `f98190402c8e...`).
- **Reports/evidence:** `docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md`, updated remediation report and defect register; evidence in `tmp/production_readiness_2026-12-15/evidence/` and `tmp/market_open_acceptance_2026-12-16/`; existing isolated evidence preserved in `tmp/capability_xbom_acceptance_2026-12-13/evidence/`.

## NovaMarket Forecasting Phase 6 — Historical Data Integrity and Forecasting Foundation (2026-12-15)

**Status: PARTIAL — data foundation validated; universe and untouched-holdout limitations remain; no model deployed; accuracy gates not met.**

- Rebuilt the historical forecasting dataset from official NSE/BSE bhavcopy: 275 verified sessions, 150 instruments, 41,093 bars (2025-10-29 to 2026-12-09), raw preserved. All quality checks pass: 0 invalid/quarantined rows, no stale zero-volume rows, 0 residual adjusted jumps ≥35%, 0 duplicate conflicts.
- Corporate actions: 11 verified split/bonus actions (8 companies, 11 exchange listings) with official ex-date gap verification; backward price/volume adjustment, raw retained; 13 raw jumps ≥15% kept as genuine non-action moves (APLAPOLLO confirmed genuine); cash dividends not adjusted.
- Calendar: official NSE/BSE 2025-2026 calendar with bhavcopy DATE1/TradDt cross-check; 275 sessions, NSE/BSE identical; 2026-11-08 special session present, 2026-01-01 present, 2026-01-15 pseudo-session absent, 17 non-session weekdays rejected.
- Labels/splits: exact calendar target sessions for 1/3/5 sessions, ±0.5% thresholds, 0 label-audit errors; 150/450/750 tail rows with missing targets dropped not shifted; date-grouped target-date purged splits pass all checks; embargo 0 justified. Holdout boundaries reused from Phase 5 (not untouched); no later data exists.
- Dataset reproducibility: two builder runs produced content SHA-256 `905e4cd99ea3ca190473e8f6627c4c3827e1f9fb2533f5a53ca1b131ef73d5f3` and file SHA-256 `fbe32f629ace5950e036afee79168e1079b7de147cd35f12d136baaa3902bc67`; Phase 5 dataset hash unchanged `8e3f6636...`.
- Feature drift: Phase 5 flags reproduced (14 features at 1/3 sessions; 4 long price features); 15 principal + 4 newly flagged investigated: 17 genuine regime-sensitive drift, 2 data-quality affected (`atr14_pct`, `ret60`); 19 independent raw recomputations and prefix-invariance checks pass (max diff 3.2e-7); no leakage; no feature removed for PSI.
- Baselines: 12 fixed models (majority, persistence, SMA-20, logistic regression, random forest, histogram gradient boosting, six NM-06) on identical validated splits, train-only fit; full metrics, cluster CIs (date and instrument), date/instrument grouping, regime breakdown and calibration reported in `tmp/forecast_phase6_data_foundation/`. Holdout accuracy ranges 0.254-0.419 (1), 0.154-0.516 (3), 0.114-0.554 (5); best accuracies random forest 0.4194, majority 0.516, logistic 0.5541. No model meets >70% accuracy or strict 90/90; 100% coverage, 0 abstentions, confusion reconciles.
- Tests: new Phase 6 suite 25 passed; focused batch (Phase 6 + metrics + forecasting + marketdata/bhavcopy tests) 163 passed, 35 subtests passed; focused mypy clean (11 source files); ruff and compileall pass; `git diff --check` exit 0 (CRLF warnings only).
- Limitations: point-in-time universe incomplete (current snapshot only, 0 delisted, 49 BSE listing dates bounded by first observed session, no historical suspension/symbol history, survivorship bias); holdout reused; cash dividends not adjusted; fundamentals/news absent. No dedicated forecasting defect register exists. No production changes, deployment, commit or push.
- Report: [NOVAMARKET_FORECASTING_PHASE6_DATA_FOUNDATION_2026-12-15.md](NOVAMARKET_FORECASTING_PHASE6_DATA_FOUNDATION_2026-12-15.md); evidence: `tmp/forecast_phase6_data_foundation/`.

## NovaMarket Phase 1 final acceptance (2026-12-15)

Verdicts: NM-AUD-01 PASS, NM-AUD-02 PASS, NM-AUD-03 PASS (fresh path in controlled clock), NM-AUD-04 PASS. All on isolated copies. See `docs/NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md`.
Regression: autonomy group 399 passed; group 2 416 passed, 2 skipped. Full `tests/` suite (71 files) not run in one pass.
Open: live clock is outside trading hours. Ruff on `forecasting/engine.py` shows 3 pre-existing findings. Production DB hashes could not be re-matched to the recorded values (see final acceptance report, section 11).

## NovaMarket Capability Separation and XBOM closure (2026-12-15)

Status: **PASS — isolated workstream complete; operational limitations recorded.** Separate from NM-AUD-01–18, notification and forecasting workstreams.

- Isolated XBOM copy: verified official BSE 2026-07-08 bar imported; 2026-11-13 and 2026-11-23 conflicts verified with append-only reviews and deterministic official effective reads; full history COMPLETE (225 bars, 212 sessions, missing 0, unresolved 0, preflight PASS); 7–11 December window COMPLETE. Production XBOM/XNSE untouched.
- Phase C drift: production host-service DB hash change classified as SQLite runtime metadata only (schema and all table rows identical); responsible process not conclusively proven, so attribution is retained as an unresolved operational blocker. Production hashes unchanged.
- Phase D isolated monitoring-only acceptance: 29/29 checks true; monitoring started without execution authorization; lease renewed; scheduler/status verified; ingestion and execution blocked; zero orders/fills/intents/authorizations; clean shutdown and ports released; production unchanged. Limitation: run after market close produced a deferred `OUTSIDE_TRADING_SESSION` cycle; live discovery was not exercised.
- Phase E: all 71 `tests/test_novamarket_*.py` files covered — 2,300 passed, 2 skipped (live-provider tests require `NOVAMARKET_LIVE_TESTS=1`), 466 subtests passed, 0 failed; focused XBOM/capability/C7 111 passed and 13 subtests. `compileall`, targeted mypy (5 files) and targeted Ruff (8 changed files) pass; `git diff --check` exit 0 (CRLF warnings only); frontend 171 tests, `tsc -b` and production build pass. Full `mypy src` has 1 pre-existing unrelated forecasting error; full Ruff has 3,864 pre-existing findings outside changed files.
- Evidence/report: `docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md`, `docs/CAPABILITY_SEPARATION_XBOM_DEFECT_REGISTER_2026-12-13.md`, `tmp/capability_xbom_acceptance_2026-12-13/` (`evidence/phase_e_summary.json`). No production writes/imports/process control, no commit/push/deploy.

Current phase: **Phase 26 — Generalization, ARC-style Reasoning & Intelligence Evaluation**

Status: **Complete**

> The original baseline ended at Phase 15; the staged build that followed it — what
> it verified, what it changed, and what remains — is recorded below under
> "Completed Staged-Build Verification (Phases 1–7)" and the Phase 8 … Phase 24
> sections that continue it.

Verified with:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests
python -m novacontrol
```

## NovaMarket Autonomous Forecasting Improvement — 2026-12-14/15

**Status: OPEN — acceptance gates FAIL; no model deployed.** Phase 5 ran 76
chronological experiments over 1/3/5-session horizons, 124 instruments and
54 features. The locked holdout accuracy was **40.20% / 40.05% / 40.95%**
(macro F1 0.368 / 0.324 / 0.327), far below >70%; per-class precision and
recall were 9.8–73.6%, far below 90% on every class. The 90/90 recall requirement
mathematically implies ≥90% accuracy and ≥90% coverage. TP/TN ≥90, coverage
100% and confusion reconciliation passed. The separate up/down binary
diagnostic reached only 52.9–56.7%.

- **Metrics fix:** added `forecasting/evaluation.py` with one 3-class/abstention
  population, per-class precision/recall on the full population, a separate
  directional 2×2 population, date-block bootstrap intervals, and consistency
  checks. All holdout checks reconcile.
- **Data quality:** 34,639 raw Yahoo daily bars in 150 instruments,
  2025-10-29 to 2026-12-09; 147 clean, 124 modeled. Prices are unadjusted
  (no adjusted-close column, 0 corporate-action rows); excluded XBOM:TECHM,
  XNSE:TECHM and XNSE:TRENT for split/bonus-like jumps. 0 OHLC violations;
  125 bars on the 2026-01-01 holiday; unverified calendar; current-listing
  survivorship; no fundamentals, usable news history or full-history intraday.
- **Validation:** 70/15/15 origin-date split with target-date purge; 4
  expanding walk-forward folds; top 5 ranked on folds; class priors tuned on
  validation; one locked holdout read. Validation was down-skewed and holdout
  up-skewed; 14 short/medium selected features have PSI > 0.2.
- **Selected:** short `regime_trend_lgbm` (validation accuracy 0.4383), medium
  `qda` (0.4555), long `lgbm_balanced_price` (0.4346). Holdout accuracy was
  below persistence/SMA-20 at 3 and 5 sessions; 1 session only marginally beat
  SMA-20.
- **Artifacts:** `tmp/forecast_autonomous_improvement/` with dataset v2,
  audit, 76-entry ledger, selection, one-shot `final-results.json`, lock,
  tables and reliability diagrams; dataset-v1 run archived.
- **Checks:** forecasting tests plus new metrics tests **89 passed, 35
  subtests**; dataset contract tests **6 passed**; focused mypy **clean**;
  `git diff --check` **exit 0**.
- **Scope:** paper-only; no orders, wallets, ledgers, portfolios, authorization,
  production restart, deployment, paid data, external message, notification
  change, UI accuracy claim, commit or push.

Report:
[NOVAMARKET_AUTONOMOUS_FORECASTING_IMPROVEMENT_2026-12-14.md](NOVAMARKET_AUTONOMOUS_FORECASTING_IMPROVEMENT_2026-12-14.md).

## NovaMarket Autonomy Core Live Acceptance — 2026-12-11/12

Live acceptance of NM-AUD-01 to NM-AUD-04: **PASS WITH LIMITATIONS**. Daily
autonomy is **not** claimed. Evidence: `tmp/autonomy_core_remediation_2026-12-10/`.

- Fresh API (PID 22320) and host (PID 21804) started in a safe window with
  `runtime_actions=false`; no authorization created; NSE/BSE authorization `MISSING`.
- Monitoring cycles of 64.05 s and 65.87 s; lease renewed every ~10 s.
- Lease survived a ~12 h gap; a fresh decision was current; the 12 h stale
  decision was refused.
- PM owner takeover; three catch-up rows, unique keys; no financial mutation.
- UI fix: Service shows `Cycle Stale` / `Decision Not Current` for old runs.
- Official bridge: dry run only, 209 proposed, not applied.
- Not verified: host-operated daily cycles, official apply, live duplicate and
  conflict handling, ranking visibility of imported bars.
- Changes are uncommitted; no commit, push or deploy.

## NovaMarket Autonomous Cycle Live Health Audit — 2026-12-10

**Status: FAIL — NOT AUTONOMOUS (audit only; no fixes applied).** The host, API
and UI are up, and the authorization gate is correctly fail-closed. The
autonomy loop is not operational.

- **Runtime:** host PID 12808, service `svc_12808_1796831019`, heartbeat
  2026-12-10T04:49:24Z (13.5 s), one host, lock held; API PID 41632 on 8035
  (started 10:12:31 IST, instance `ddb9e766...`); UI PID 32188 on 5175.
- **Scheduler:** XNSE premarket 09:42:49 IST and XBOM 09:44:03 IST, both late
  against 09:00, with no late/missed marker. No market-open action. Activation
  refused for `MISSING` authorization. The 15:30 close and 18:00 ingestion are
  future and unverified.
- **Autonomy:** runtime `degraded`, lease expired 04:44:17Z, cycle
  `mon_38699e3...` failed 04:44:26Z with `DISCOVERY_PROVIDER_FAILURE` and the
  lease error. Cycles last 55–63 s against a 60 s lease. A prior cycle
  `mon_30d99c...` failed the same way.
- **PM:** 47 cycle rows, 55 decisions; latest 04:32:31Z, previous
  2026-12-09T16:17:17Z (12 h 15 min gap). PM is hosted by the API runtime and
  currently `running=false`, `lease_valid=false`, advisory-only, no financial
  mutation. Next due 05:32:31Z is blocked.
- **Decision pipeline:** last run 2026-12-08T09:45Z; 0 signals and 0 decisions
  today; 0 execution intents; one old paper order/fill. The Service page still
  says `Decision Completed` without a date.
- **Data:** API store 4,949 instruments, 150 daily bars for 2026-12-09, 0
  invalid/future/duplicate bars after numeric validation. The 2026-12-09 NSE
  and BSE official catch-up is complete (1 bar each, 0 rejected). Host official
  stores and the API decision store remain split, so the catch-up does not feed
  the rankings.
- **Rankings:** latest full run 2026-12-09T15:08:46Z, 101/102 eligible, Top 20
  and Bottom 20 full; NSE bottom 17/20, BSE top 15/20 and bottom 4/20; 0
  BSE-source selections; last full cycle 15:01:32Z. Daily-bar feed stopped.
- **Wallet:** 20 wallets, 46 ledger entries, signed sum 0, every wallet
  reconciles. The 2026-12-09 999M paper withdrawal and 20k long-term funding are
  balanced; the orphan `pfw_ea1d3e0018166d579b38` remains; financial rows have
  no actor attribution and the audit log is stale since 2026-12-05.
- **UI:** contradictory `CONNECTING`/Running, `OPEN`/`SESSION UNKNOWN`,
  `Consistent`/0 valid, and `Decision Completed`/2026-12-08. Discovery shows
  `Ready` after a failed cycle. Markets auto-ingests on view. No horizontal
  overflow at 1440×900 or 390×844.
- **Checks:** 517 passed, 2 skipped, 382 subtests passed (focused); 192 passed,
  2 subtests passed (AT/live-ops); mypy **FAIL** with 2 errors in
  `universe/service.py`; frontend build and `git diff --check` pass.
- **Scope:** no code change, no host start/stop, no ingestion trigger, no
  financial mutation, no authorization. UI page loads caused one-instrument
  `session_ui` refreshes and are disclosed.

Reports: [AUTONOMOUS_CYCLE_LIVE_HEALTH_AUDIT_2026-12-10.md](AUTONOMOUS_CYCLE_LIVE_HEALTH_AUDIT_2026-12-10.md),
[DEFECT_REGISTER](AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md),
[REMEDIATION_PLAN](AUTONOMOUS_CYCLE_REMEDIATION_PLAN_2026-12-10.md).
Evidence: `tmp/autonomous_cycle_live_health_audit_2026-12-10/`.

## NovaMarket Wallet Consolidation and Market-Data Remediation — 2026-12-09/10

**Status: PASS WITH LIMITATIONS.** The 2026-12-09 official NSE and BSE catch-up
imported the target session from the exact source hashes with one bar per
exchange, zero duplicate/conflict/rejection, and no financial change. The wallet
page now presents one primary operator wallet and keeps portfolio books as
accounting records. Normal funding uses only an active primary/user wallet; the
live funding list is one wallet at ₹0.00, and live ₹1/portfolio-source requests
were refused with `422`. Operator capital is ₹20,000; clearing-funded paper
capital is ₹10,00,000; total paper capital is ₹10,20,000. The six acceptance
books are excluded from the normal portfolio summary and normal lists.

- **Market data:** XNSE 2,969 source rows, SHA-256 `7339d2d1…1a4a`, close
  ₹1,324.90; XBOM 5,093 rows, SHA-256 `c423f01a…b281`, close ₹1,321.20; both
  actions `passed`, bars observed 2026-12-09T10:00Z. Financial tables before
  and after are identical; 20 wallet rows, 46 ledger entries, signed sum ₹0.00.
- **Wallet controls:** role/funding eligibility, `purpose=funding|operator`,
  duplicate-primary rejection, source gate before book-wallet creation, and
  no cross-wallet borrowing. Acceptance/test, clearing, portfolio and service
  accounts are not normal funding options; diagnostics keep them visible.
  `portfolios_list` marks a book `is_test` from its persisted funding-wallet
  role, not from its name; the normal workspace summary excludes those books.
- **UI:** desktop 1440 verified with one option and disabled submit; mobile 390
  DOM verified (`scrollWidth=381`, no page overflow, one option, disabled
  submit). The floating companion is hidden at ≤760; the sidebar dock remains.
  The exact-390 screenshot surface returned fixed 2560×1440 frames, so mobile
  visual sign-off remains DOM-based.
- **Blocked:** no merge, delete, transfer, re-point or migration. The
  historical orphan `pfw_ea1d3e0018166d579b38`, acceptance books/funding wallets
  (₹2,97,998.32) and clearing (₹2,001.68) are preserved. Successful live
  funding was not attempted.
- **Host:** PID 12808, service `svc_12808_1796831019`, heartbeat 6.75 s at
  04:59Z, no `next_operation`. XNSE/XBOM market OPEN, both authorizations
  `MISSING`, `activation_ready=false`; no runtime, order, fill or authorization
  action. The 2026-12-10 real session remains **PENDING**.
- **Checks:** wallet/portfolio/API **206 passed + 375 subtests**, Node **17
  passed**, focused mypy clean, frontend build and `git diff --check` exit 0.

Report:
[WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md](WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md).
Evidence: `tmp/wallet_portfolio_and_market_data_remediation_2026-12-09/`.

## NovaMarket MD-08 and Cycle Accounting Remediation — 2026-12-09

**Status: PASS WITH LIMITATIONS.** The Rankings banner now shows the recorded
2026-12-09 full-universe cycle (151 requested, 149 succeeded, 2 skipped, 282
provider attempts, 719 bars) and shows the later runtime fixture skip as the
latest operation. Partial, fixture-only, runtime, session-UI and full-universe
operations have explicit types; failed and interrupted full cycles cannot
replace the last successful full cycle. The PM advisory cycle was an existing
hourly runtime-hosted review that was due at 15:06:49Z; it was not caused by
ingestion and wrote no financial mutation. A `long term` portfolio created
externally at 15:43Z predates the remediation restart and was left intact. No
new ingestion, order, fill, preview, proposal, scheduler activation, migration,
commit, push or deployment was performed by this remediation. Backend tests:
**167 passed, 2 skipped, 7 subtests**; Rankings Node **11/11**; web build and
`git diff --check` passed. Report:
[MD08_CYCLE_ACCOUNTING_AND_PM_SCHEDULER_REMEDIATION_2026-12-09.md](MD08_CYCLE_ACCOUNTING_AND_PM_SCHEDULER_REMEDIATION_2026-12-09.md).

## Persistent Host Activation and Session Acceptance — 2026-12-09

**Status: PASS WITH LIMITATIONS.** The updated host is **running** (PID 12808,
service `svc_12808_1796831019`, heartbeat 11.9 s at the final check), but the
2026-12-09 catch-up import is **not executed** and the first real automatic
session is **PENDING** for 2026-12-10. Full operational closure is not claimed.

- **Startup catch-up gate added.** A host that starts after the 18:00 IST ingest
  window on a closed trading day now records `ingest_official` as
  `deferred_operator` (attempts 0, reason, `host_started_at`, `window_at`) and
  calls no provider. A host that was running before the window keeps the normal
  scheduled ingest. Four regressions cover this.
- **Activation PASS:** exactly one host tree (1964 → 12808), lock held, fresh
  heartbeat, next operation `2026-12-10T03:45:00Z` / 09:15 IST. API 29648 and UI
  32188 remain healthy. No second worker or scheduler was started.
- **No ingestion:** both 2026-12-09 `ingest_official` actions are
  `deferred_operator`; XNSE bars stayed 2,108 and XBOM 2,054; no 2026-12-09 bar
  exists. The catch-up needs explicit operator approval for the exact NSE+BSE
  bhavcopy operation in the report.
- **Journal:** 46 → 50 events. New rows are `service.recovered`,
  `schedule.missed` (XBOM `retry_premarket`, due 09:39:08 IST), `service.starting`
  and `service.ready`. Legacy seq 30–33 and 42–43 are preserved; no duplicate
  occurrence was added.
- **Authorizations:** XNSE and XBOM remain `MISSING`; no grant was created. The
  2026-12-10 activation is expected to fail closed.
- **Financial state:** before/after snapshots are identical. 0 new orders, fills,
  intents, authorizations, positions or wallet/ledger/capital changes.
- **UI:** the real Service page shows Running, next session 10 Dec 09:15,
  Reconciled · CLOSED, MISSING, No Lease, and Official ingestion
  **Deferred Operator**. Rankings keeps the stored 09:15 snapshot and its rail
  layout at 1440 and 390 px; the configured-off daily-bar worker remains
  stopped and no refresh was run.
- **Checks:** 26 host tests, 119 focused host/pipeline/preparation/orchestrator
  tests, 3 route-contract tests (342 subtests), focused mypy, frontend build and
  `git diff --check` pass. The live 09:00→15:30 lifecycle remains **PENDING**.

Report: [COMBINED_HOST_ACTIVATION_AND_SESSION_ACCEPTANCE_2026-12-09.md](COMBINED_HOST_ACTIVATION_AND_SESSION_ACCEPTANCE_2026-12-09.md).
Evidence: `tmp/combined_host_activation_and_session_acceptance_2026-12-09/`.
Pre-activation record: [PERSISTENT_HOST_OPERATIONAL_CLOSURE_2026-12-09.md](PERSISTENT_HOST_OPERATIONAL_CLOSURE_2026-12-09.md).

## NovaMarket Full-Product Real-User Acceptance — 2026-12-08

**Status: PARTIAL.** The complete NovaMarket surface was audited in the existing `feature/novamarket` worktree: **9 workspaces / 44 navigable routes**, each rendered at 1440×900 and 390×844 (88 route renders), plus read-only API/financial reconciliation and safe interaction probes. No real or paper order, fill, wallet, ledger, capital, holding, broker, approval or trading-authorization action was performed.

- **Top 20 / Bottom 20 remains data-blocked at 3/20 per side.** 98 of 101 companies have only stale bars; both slot reports say 17 of 20 slots had no eligible company, and ingestion is disabled. The UI discloses the shortfall and 123 excluded listings rather than inventing rows. This is an external data/prerequisite issue, not a software defect.
- **Seven confirmed defects were fixed:** stale/fixture marks no longer claim “current marks”; a tiny loss no longer renders as green `+0.00%`; identical funding-wallet options now include wallet IDs; dashboard wallet copy now says non-portfolio and names the paper-clearing inclusion; Adaptive Intelligence no longer overflows 390 px; companion labels decode percent-escaped request ids; the auth failure hint names the running API’s configured token source. `web` build passes after the fix group.
- **Two confirmed defects remain open:** the mobile Nova companion intersects metric cards on 19 routes, and the desk pages’ “eligible = 127” means validated closed-bar history rather than the rankings’ 3-company freshness eligibility.
- **Read-side reconciliation passed:** portfolio value equals the sum of all seven books (₹11,39,998.62); wallet totals reconcile; the 999M wallet headline is correctly disclosed as an unconsolidated non-portfolio total; wallet ledgers reconcile; authentication enforces 401 and sign-in with the active server credential restores 200.
- **Not exercised:** manual preview/submit, wallet/book/ledger mutations, autonomy, discovery, forecasts/training, risk assessment, event ingestion, settings/service controls, and all other write workflows, because no isolated disposable NovaMarket environment was available.

Full report: [FULL_PRODUCT_REAL_USER_ACCEPTANCE_AUDIT_2026-12-08.md](FULL_PRODUCT_REAL_USER_ACCEPTANCE_AUDIT_2026-12-08.md). Defects: [FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md](FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md). Coverage: [FULL_PRODUCT_ACCEPTANCE_COVERAGE_2026-12-08.md](FULL_PRODUCT_ACCEPTANCE_COVERAGE_2026-12-08.md). Evidence: `tmp/full_product_real_user_acceptance_2026-12-08/`.

## NovaMarket Market-Data Freshness & Coverage Acceptance — 2026-12-08

**Status: PARTIAL — full 20/20 coverage remains BLOCKED by an explicitly disabled ingestion configuration, not by a software defect or a provider outage.** The live runtime (`.runtime/nvm-final`, API 8035) has `data_providers=["yahoo"]`, `ingestion.enabled=false` and a stopped configured ingestion worker; the `NovaMarket` task last result was `0xC000013A` with no next run. The API runtime loop remains alive and performs a held-position refresh (currently the fixture; latest report 0 bars); this is not a full-universe ingestion refresh. The active ranking is unchanged at **101 companies / 3 eligible / 98 excluded / 123 excluded listings**, so both Rankings panels remain **3/20**. Company diagnostics classify **97** exclusions as fresh data available but operationally disabled and **1** as a fixture with no provider mapping. Read-only Yahoo probes found **122/123 excluded listing observations fresh on 2026-12-08** (NSE 97/98, BSE 25/25), while one synthetic fixture (`XNSE:ACCEPT`) has no real mapping. The five-day gate was preserved and no stale or synthetic row was promoted. One observability defect was fixed: the feed now says **“last completed cycle”**, not “last successful cycle,” for a zero-collection fixture skip. Focused tests: **160 passed, 2 skipped, 7 subtests**; Rankings Node **8/8**; web build passed. No full-universe live ingestion, ranking rewrite, config/schedule change, financial mutation, commit or deploy was performed by this task.

Full audit: [MARKET_DATA_FRESHNESS_AND_COVERAGE_AUDIT_2026-12-08.md](MARKET_DATA_FRESHNESS_AND_COVERAGE_AUDIT_2026-12-08.md). Defects: [MARKET_DATA_INGESTION_DEFECT_REGISTER_2026-12-08.md](MARKET_DATA_INGESTION_DEFECT_REGISTER_2026-12-08.md). Matrix: [MARKET_DATA_FRESHNESS_VERIFICATION_MATRIX_2026-12-08.md](MARKET_DATA_FRESHNESS_VERIFICATION_MATRIX_2026-12-08.md). Evidence: `tmp/market_data_freshness_acceptance_2026-12-08/`.

## NovaMarket First Unattended Trading-Day Acceptance — 2026-12-08 (prepared)

**Status: PREPARED — NOT YET OBSERVED.** The 8 December campaign is armed; no trading-day verdict has been issued. The persistent host (PID **16556**) and API 8035 (PID **22732**) are running, the 8 December calendar is a verified 09:15–15:30 trading day for XNSE and XBOM, and the next persisted operation is 09:15 IST. There is still **no trading authorization**; activation is expected to fail closed.

- Added a read-only observer, `scripts/novamarket_acceptance_monitor.py`, and its detached launcher, `scripts/start_novamarket_acceptance_monitor.py`. Neither writes to a database, calls an authenticated endpoint, or creates a scheduler.
- The observer records host/API continuity, premarket readiness per exchange, data freshness, lifecycle, authorization enforcement, reconciliation, EOD ingestion, duplicate/claim checks and a before/after financial diff. A detached test survived the launcher's exit and wrote 10 samples plus a summary.
- Windows task `NovaMarketAcceptanceMonitor` is registered for **2026-12-08 08:40 IST** with `WakeToRun`; it launches only the observer. Monitoring begins 08:45, runs through 20:00, and requires no operator interaction during class.
- Pre-campaign financial baseline: both host stores at 0 authorizations, 0 orders, 0 fills, 0 intents, 0 proposals. No service was restarted or stopped and no financial action was taken.
- Documentation recovery: the original 2026-12-06 acceptance report was untracked and no recoverable copy exists in Git, editor history, temp, application data or the unauthenticated OneDrive web session. Nothing was fabricated. See `NOVAMARKET_DOCUMENTATION_RECOVERY_REPORT_2026-12-07.md`.

Campaign and evidence plan: [AUTONOMOUS_SESSION_FIRST_TRADING_DAY_ACCEPTANCE_2026-12-08.md](AUTONOMOUS_SESSION_FIRST_TRADING_DAY_ACCEPTANCE_2026-12-08.md). Verdict remains pending until the 8 December evidence is reviewed.

## NovaMarket Autonomous Session Runtime Activation — 2026-12-07

**Status: PASS WITH LIMITATIONS.** The existing API 8035 process was restarted on the current source (PID **22732**, health 200, UI version `cd63315e8459`) and the fixed persistent host was started from `data/service.json` (PID **16556**, `service_id svc_16556_1796654468`, heartbeat current). The existing frontend on 5175 was reused. The next scheduled operation is **2026-12-08 09:15 IST**; the automatic 09:00/09:30/15:30/after-18:00 lifecycle has not yet been observed because the host was not running during today's session.

- Fixed duplicate post-close reconciliation audit events in `SessionOrchestrator._close_and_reconcile`; the fixed host appended **zero** session events after `2026-12-07T14:41:08Z`.
- Fixed the Service card's legacy preparation fallback in `host/supervisor.py`, and added the missing `.rail-row` / `.rail-main` / `.rail-meta` layout rules. The actual browser now shows XNSE **Blocked** (`14 pass · 0 warn · 1 block`, `daily_bar_completeness.XNSE`) and XBOM **Blocked** (`13 pass · 1 warn · 1 block`, `daily_bar_completeness.XBOM`) with their preparation timestamps, instead of zeros.
- NSE and BSE have separate stores, `RELIANCE.NS` / `RELIANCE.BO` provider mappings, verified closed calendars and next session 2026-12-08 09:15 IST. Official 2026-12-07 ingestion passed: XNSE **2,974** rows, XBOM **5,248** rows, zero conflict/duplicate/rejected; source `observed_at` and ingestion `retrieved_at` are separate; no fixture provider or fixture retrieval exists.
- Safety: no order, fill, approval, authorization, wallet, capital or ledger mutation. Host stores remain at **0 orders / 0 fills / 0 intents**; the API store's pre-existing 1 order / 1 fill is unchanged and its financial digest is identical. Preparation reports `orders_submitted: 0`. No automatic approval exists.
- Focused verification: `tests/test_autonomy_orchestrator.py` + `tests/test_novamarket_autonomous_preparation.py` → **73 passed**. Actual browser screenshots and JSON/SQLite evidence are in `.runtime/nvm-final/acceptance-2026-12-07/`.
- Limitation: historical duplicate reconciliation rows and four `schedule.missed` notices remain in the append-only audit stores; the fixed host produced no new duplicates. The legacy preparation action lacks refresh/proposal summaries, so those fields honestly show zero/empty rather than a fabricated pass.

Full report: [AUTONOMOUS_SESSION_RUNTIME_ACCEPTANCE_2026-12-07.md](AUTONOMOUS_SESSION_RUNTIME_ACCEPTANCE_2026-12-07.md).

## NovaMarket Autonomous Open-Session Orchestration — 2026-12-06

**Status: implemented and verified in isolated stores; live activation completed on 2026-12-07 (see above).** The authoritative host now prepares, evaluates, monitors, reconciles and rolls to the next session through the existing `SessionOrchestrator` / `Campaign` / `HostPipeline` / `NovaMarketService` path. No second scheduler, risk engine, strategy engine or order path was added.

- Premarket wake **09:00 IST**, activation target **09:30 IST**, close **15:30 IST**. Weekday/local time is never used as a trading-day assumption; an unavailable or stale calendar fails closed.
- Existing NM-02 refresh is invoked with provider limits/retries and fixture exclusion. `XNSE:ACCEPT` is reported `fixture=true` / `skipped` before routing; `XNSE:RELIANCE` still routes to Yahoo as `RELIANCE.NS`.
- Readiness maps to `READY`, `READY_WITH_WARNINGS`, `MARKET_CLOSED`, `WAITING_FOR_DATA`, `BLOCKED` or `FAILED` and stores the full evidence in `autonomy_session_actions`.
- Proposals are prepared, never forwarded. `orders_submitted` is always `0`; no approval, wallet, capital or ledger mutation is performed.
- Durable per-day claims prevent duplicate cycles; a retry is allowed only after the five-minute backoff. A stale failed claim is re-claimed atomically, so two hosts cannot run the same step.
- Evidence: new focused suite **14 passed**; the affected existing suites are **155 passed** (orchestrator, C7 readiness, host pipeline, strategies) and **230 passed, 2 skipped, 60 subtests passed** (market data, autonomy, scheduler, host, service). Portfolio/risk/execution/wallet/daily-bar suites **225 passed, 22 subtests passed**. Targeted mypy clean on 9 changed modules; web `tsc -b && vite build` passed.
- Runtime safety: API 8035 and all other services were left running; no live provider refresh, activation, order or financial mutation was performed. The controlled lifecycle simulation is documented in `AUTONOMOUS_OPEN_SESSION_ORCHESTRATION_REPORT.md`.

## NovaMarket Read-Side and Fixture Ingestion Remediation — 2026-12-06

Two confirmed acceptance-report defects are fixed in the working tree and now
activated on the final-data API:

1. **Holdings/detail/GET valuation no longer persist marks.** The pure
   `_mark_positions()` path now supplies current marks in responses; only the
   explicit `valuate()` path writes positions and a valuation snapshot. A new
   `POST /market/portfolios/{portfolio_id}/valuation` is the auditable write;
   `GET /valuation` stores and publishes nothing.
2. **Synthetic fixture ingestion is skipped before provider routing.**
   `XNSE:ACCEPT` is recorded as `skipped` with `fixture=true` and listed under
   `known_fixtures`; startup and runtime cycles make no ordinary-provider attempt
   and no longer report it as `unavailable`. Real NSE/BSE routing is unchanged.

Regression evidence: portfolio **54 passed**, market-data **66 passed / 2
skipped**, wallet **76 passed / 22 subtests**, API **66 passed / 352 subtests**,
changed-source mypy clean, API reference in sync at **956 routes**. A read-only
probe at 2026-12-06T14:09:35Z confirmed the live store still has the ACCEPT
position at 133.72 with the same `updated_at`, 16 valuation snapshots, 18
wallets / 21 transactions / 42 entries, ledger sum 0, 1 order and 1 fill.
**Live activation on 2026-12-06:** API 8035 was restarted on the final-data
launcher (listener PID 12696, parent 25096) after a read-only baseline at
14:35:23Z. The first runtime report skipped `XNSE:ACCEPT` with
`provider_attempts=0`, `unavailable=0` and `known_fixtures=["XNSE:ACCEPT"]`.
Five holdings GETs, portfolio detail and `GET /valuation` returned 200 without
changing the store; before/startup/after/final database snapshots were identical
on wallets, ledger, orders, fills, reservations, positions and valuations. The
isolated GET/POST valuation tests passed **2**. The live POST valuation, order
and market-data refresh were not invoked. Evidence:
`.runtime/nvm-final/readside-activation-*.json`; old log preserved; new log at
`.runtime/nvm-final/api-2026-12-06-activation.log`.

Full record: `NOVAMARKET_READSIDE_FIXTURE_REMEDIATION_2026-12-06.md`.

## NovaMarket Operator Acceptance Closure Preparation — 2026-12-05

**Status unchanged: CONDITIONALLY ACCEPTED.** The two external/operator gates
are now prepared and evidence-backed, but neither is closed:

1. **Live browser paper trading** — the isolated preflight is `READY_MARKET_CLOSED`
   with 13 PASS, 2 WARN (weekend session, stale AARTIIND quote), 0 FAIL. It
   blocks correctly with `--require-open`. No order was submitted. The Monday
   runbook and proposed Core-book / 1 RELIANCE scenario are in
   `NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`.
2. **Wallet classification** — the read-only decision sheet lists **16**
   unapproved decisions across 8 books, 6 acceptance wallets, clearing and the
   synthetic position. Acceptance money remains **UNCLASSIFIED** and the Swing
   clearing allocation remains **authority-unconfirmed**; consolidation stays
   **BLOCKED**. See
   `NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`.

Forecast evaluation is **PENDING** for all three persisted forecasts: their
actual target is **2026-12-11T10:00:00Z**, correcting the earlier 2026-12-09
assumption. Both models remain research-only. See
`NOVAMARKET_FORECAST_EVALUATION_PROCEDURE.md` and
`NOVAMARKET_OPERATOR_ACCEPTANCE_CLOSURE.md`.

No application code changed; `ruff`/`mypy` are clean on the three new scripts,
the frontend build passes, and the store remains 18 wallets / 21 transactions /
42 entries with ledger sum zero.

## NovaMarket SMTP End-to-End Verification — 2026-12-04

## NovaMarket Final Milestone Closure — 2026-12-05

**Overall NovaMarket status: CONDITIONALLY ACCEPTED.** Predictions, the
automated manual paper-trading lifecycle, ledger reconciliation and restart
recovery pass against real stores. Two external/operator gates remain:

1. A live browser manual fill/cancel/portfolio update requires an open NSE/BSE
   session; the 2026-12-05 attempt was correctly refused with `EXCHANGE_CLOSED`
   and no mutation.
2. Live NovaCoin cash consolidation requires the operator's cohort
   classification and per-portfolio allocation. No cash was moved; the UI now
   labels the aggregate as unconsolidated.

Also recorded, not waived: both gradient models fail their own promotion gate
(research-only), and no 5d forecast outcome has matured. No known critical/high
code defect remains open. Evidence:
`docs/evidence/novamarket_{predictions,paper_trading,wallet,product_acceptance}/`.
Full closure: `NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md` §18.

**Status: PASS for SMTP configuration, connectivity/TLS, authentication, one authorized delivery and bounded failure handling. This milestone is preserved; the final product status is CONDITIONALLY ACCEPTED above.**

The operator explicitly authorized the persisted notification address for exactly
one test message. No unsolicited mail, financial-store write, order, wallet/ledger
change or trading-authorization change was made. Credentials were never printed
or included in evidence; the recipient is masked.

### Configuration and connectivity

- All six `NOVAMARKET_SMTP_*` variables are present in `.env`; process variables
  take precedence. Loading used `load_dotenv(start=Path.cwd())` (the positional
  directory form is a silent no-op).
- Sanitized diagnostics: configured and valid, host/user/password/sender present,
  port 587, `starttls`, no problems. No values were echoed.
- DNS resolved (one address); TCP/EHLO succeeded; STARTTLS negotiated **TLSv1.3**
  with certificate validation; authentication returned **235**. The probe sent
  no `MAIL FROM`, `RCPT TO` or `DATA`.
- The production sender uses a 20-second timeout, implicit TLS on 465, otherwise
  STARTTLS plus login.

### Delivery evidence

One clearly labeled message was sent with retries disabled so the real recipient
could not receive a duplicate.

| Item | Result |
|---|---|
| SMTP acceptance | **`250 2.0.0 OK  1796405093 d9443c01a7336-2f1b791c609sm15710745ad.34 - gsmtp`** |
| Message ID | `<179640508675.25856.9472488752311410778@gmail.com>` |
| Attempts | 1 |
| Inbox receipt | **Operator-confirmed** |
| Evidence | `docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json` (recipient `v***@gmail.com`) |

SMTP acceptance and inbox placement are recorded separately. The `250` response
is provider acceptance; the operator's confirmation is the inbox evidence.

### Failure and retry verification

Fake transports only; the real recipient was never retried. Covered:
unconfigured transport without a connection attempt, connection timeout then
success, mid-transaction timeout then success, response/Message-ID capture,
temporary `451` with a three-attempt bound and exponential backoff, permanent
`550` with no retry, authentication `535` with no retry and no password leak,
accepted/failed status, and duplicate-key suppression.

### Checks

| Command | Result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py -q` | **16 passed**, 1.46s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **36 passed**, 93.04s (pytest output); host-only rerun 20 passed, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed**, 246.04s, exit 0 |
| `python -m py_compile src/novacontrol/novamarket/notifications.py` | passed |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py` | Success: no issues found in 1 source file |
| `cd web && npm run build` | passed in 10.60s; 1,471.96 kB JS, existing chunk-size warning |

**Verdict:** SMTP **PASS** for this authorized delivery and failure-handling
scope. Model-backed predictions, manual paper trading, wallet consolidation and
full user acceptance remain separate open/blocked items. **Whole product: NOT
ACCEPTED at that point** (superseded by the 2026-12-05 section above).

## NovaMarket Ingestion & Rankings Runtime Acceptance — 2026-12-04 (health/UI closure)

**Status: PASS for the five targeted health/UI defects; the whole product remained not accepted at that point (final status above).**

A second isolated feature run used API **8034** and Vite **5174** against
`.runtime/nvm-health-acceptance/data`, copied from the previously stable
acceptance copy. The source store and its live writer on port 8011 were not
opened for writes, and the processes on 8022/5173/8011 were left untouched. No
market session, order, trade, wallet/ledger mutation or authorization change
was made. The five targeted states were exercised with real API/report data and
the real Vite UI. The isolated API/UI were stopped after capture; the listeners
on 8011, 8022 and 5173 were left untouched.

### Five-defect result

| ID | Result | Runtime evidence |
|---|---|---|
| `NM-PW-ING-003` | **PASS** | Lifecycle-disabled status/UI reports `disabled`, keeps universe **150** and the last success; it no longer reports `unavailable`/0. `health-disabled.png`, `health-disabled.json`, `health-disabled-after-failure.json`. |
| `NM-PW-ING-004` | **PASS** | Starting has no completed cycle; last attempt is the real cycle start (`2026-12-04T16:41:05.833211Z`), last success is empty; provider-probe timestamps are separate fields. `health-starting.png`, `health-first-cycle.json`. |
| `NM-PW-ING-005` | **PASS** | 150 requested, **149 succeeded, 1 known unsupported** (`XNSE:ACCEPT`), 0 failed, 0 provider failures, coverage 150/150 reconciled; state **healthy**. `health-healthy-known-unsupported.png`, `health-first-cycle.json`. |
| `NM-PW-ING-006` | **PASS** | UI/API expose requested, succeeded, skipped, unavailable, failed, bars inserted/duplicate/rejected, provider failures, actual attempt/success and known unsupported; counts reconcile. `health-healthy-known-unsupported.png`, `health-degraded.png`, `health-failed.png`. |
| `NM-PW-MKT-004` | **PASS** | NSE Top 20/Bottom 18, BSE Top 16/Bottom 2; each short list shows its exact missing-slot count/reason. `rankings-nse-shortfall.png`, `rankings-bse-shortfalls.png`; API `rankings.json`. |

### State coverage

- **Disabled:** lifecycle `disabled`, data health `disabled`, universe 150 configured, last cycle/history retained. The prior `unavailable`/zero-universe response is gone.
- **Starting:** lifecycle running, worker running, cycle in progress, no completed cycle and no success timestamp; UI says so.
- **Healthy:** real first cycle completed in **5m26s**: 150 requested / 149 succeeded / 0 skipped / 1 unavailable / 0 failed; 215 bars inserted, 31,237 duplicates, 0 rejected; 1 known unsupported; 0 provider failures; actual attempt `16:41:05Z`, success `16:46:32Z`.
- **Degraded:** controlled mixed cycle: 2 requested / 1 succeeded / 1 unavailable / 0 failed; provider failures 2; prior last success retained; state `degraded`.
- **Failed:** controlled failing-only cycle: 1 requested / 0 succeeded / 1 unavailable / 0 failed; provider failures 2; state `failing`.
- **Stopped:** lifecycle running while ingestion config is off; worker not running; universe 150 retained; history retained; UI says configured off, not "enabled but not running". Verified again after an API process restart.
- **Recovery:** disable preserved the last success; enable returned `starting`; a process restart retained the health sidecar and the previous success report.

### Rankings and exclusions

NSE 20/18 and BSE 16/2 are unchanged, with NSE one exclusion and BSE zero
excluded. `XNSE:ACCEPT` remains visibly excluded as `STALE_DATA` (newest bar
`2026-11-20T09:00:00Z`, older than five days) and is not counted as a provider
failure. Slot reports: NSE Bottom **2/20**, BSE Top **4/20**, BSE Bottom
**18/20**. The five-day gate and ranking formula were not changed; no row was
padded or fabricated.

### Checks

| Command | Result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **118 passed, 2 skipped, 7 subtests passed**, 61.89s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed**, 240.87s, exit 0 |
| `node --test tests/*.test.ts` (web) | **132 passed, 0 failed**, exit 0 |
| `npm run build` (web) | TypeScript + Vite build passed, exit 0 |
| `mypy` on changed Python files | Success, no issues |

The two skips are the pre-existing live-provider tests guarded by
`NOVAMARKET_LIVE_TESTS=1`; no assertion was weakened. This closes the five
targeted defects, not the whole product: model-backed predictions, manual
paper trading, wallet consolidation and full user acceptance remain separate
open/blocked items. SMTP delivery is verified separately above.

**Verdict:** five targeted defects **PASS**. Remediation item **PASS**.
Whole product at that point **NOT ACCEPTED** (superseded above).

## NovaMarket Stage C — Fresh Real-Market Acceptance V2 (2026-11-27)

**Status: C1–C6 PASS, C7 NOT VERIFIED — Stage C still OPEN (C1 and C2 closed 2026-11-28).**

The original preflight and scope correction are preserved in [STAGE_C_PREFLIGHT_REPORT.md](STAGE_C_PREFLIGHT_REPORT.md) and [STAGE_C_SCOPE_CORRECTION_REPORT.md](STAGE_C_SCOPE_CORRECTION_REPORT.md). The current run was limited to Indian exchanges. NYSE remains deferred and untouched.

| Case | Instrument / Yahoo mapping | Portfolio | Strategy | Final runtime |
|---|---|---|---|---|
| NSE | XNSE:RELIANCE / RELIANCE.NS | pf_7ab7772f077b63516f76 | strat_5325afdf7e1fa071 | disabled, auto_start=false |
| BSE | XBOM:RELIANCE / RELIANCE.BO | pf_e0f549adee684a9f8a56 | strat_6f94ba703c207203 | disabled, auto_start=false |
| NYSE (deferred) | XNYS:AAPL / AAPL | pf_56a70a4c1c0d8349b8b1 | strat_d175e7d2f015e1b7 | untouched by this acceptance |

On 27 November, genuine Yahoo provider observations, verified exchange sessions, supported ingestion, monitoring and one decision evaluation ran in separate isolated NSE and BSE stores. Each run produced one signal but zero proposals and zero orders. BSE had eight daily closes where the strategy required fourteen; its latest completed daily bar was 25 November, while NSE's latest was 26 November. No close-of-session capture, naturally eligible paper trade, exit or matured forecast outcome was observed.

| Criterion | Current result |
|---|---|
| C1 — NSE decision path | **PASS** — operator Option A; genuine HOLD, independently recomputed |
| C2 — BSE decision path | **PASS** — 200 candles, `ewma` active, measured decision evaluation |
| C3 — 20m and configured intervals | **PASS** — 1000/1000 + 250/250 on both stores |
| C4 — Indian daily bars | **PASS** — 101 genuine BSE sessions, 26 Nov included, official bhavcopy provenance |
| C5 — pause/resume and audit | **PASS** — durable append-only control audit with actor, sequencing and refused attempts |
| C6 — restart and lease recovery | PASS |
| C7 — natural end-to-end paper lifecycle | NOT VERIFIED |

The final [acceptance matrix](STAGE_C_ACCEPTANCE_MATRIX.md) and [closure report](STAGE_C_CLOSURE_REPORT.md) record why the Stage C gate is still open. Supporting documents: [execution journal](STAGE_C_EXECUTION_JOURNAL.md), [NSE evidence](STAGE_C_NSE_REAL_MARKET_REPORT.md), [BSE evidence](STAGE_C_BSE_REAL_MARKET_REPORT.md), [decision path](STAGE_C_DECISION_PATH_ACCEPTANCE.md), [timeframe data](STAGE_C_TIMEFRAME_DATA_VALIDATION.md), [runtime recovery](STAGE_C_RUNTIME_RECOVERY_REPORT.md), [performance](STAGE_C_PERFORMANCE_REPORT.md) and [defect register](STAGE_C_DEFECT_REGISTER.md).

All market activity used isolated paper stores. Read-only checks found INR 100,000 seeded portfolio capital, zero realized P&L and no positions or orders. The normal user financial store and user configuration were not opened or modified. Both runtimes were stopped with auto_start=false and no lease; no listeners remained on acceptance ports 8001, 5174 or 8002.

No production source files changed. Harness corrections and failed attempts are preserved in the execution journal. No full test suite, static analysis, type check or CI suite was run in this live acceptance session. The prior 8,154-passed full-suite result remains historical and was not rerun. No commit, push, deployment, reset, clean or stash was performed.

### Stage C remediation (engineering, 2026-11-27)

The engineering remediation that followed the [defect diagnosis](STAGE_C_DEFECT_DIAGNOSIS.md) is recorded in [STAGE_C_MASTER_REMEDIATION_REPORT.md](STAGE_C_MASTER_REMEDIATION_REPORT.md) and [STAGE_C_REMEDIATION_MATRIX.md](STAGE_C_REMEDIATION_MATRIX.md). The paragraph above that says "no production source files changed" describes the acceptance session only; the remediation changed source as listed in that report.

- R-01 fixed PI-12's technical context: one interval per horizon, newest-first, session/timestamp deduplicated, chronological, and fail-closed below 21 complete bars.
- R-02 added schema v5 `autonomy_control_events`: append-only, actor-attributed, sequenced, restart-persistent, transactionally consistent with every mode change, and recording refused/no-op attempts without changing state.
- R-03 added a deterministic one-close-per-session policy (official bhavcopy preferred) and enforced it in the BSE importer, the SMA reader and the decision context.
- R-04 restored official BSE daily history into the isolated XBOM store: 101 distinct sessions (100 official bars + 8 Yahoo, 6 sessions with both), first 1 July 2026, last 26 November 2026, after a byte-backed backup. `2026-07-08` is a genuine provider gap; `2026-11-27` was an intraday day with no published bhavcopy. No bar was synthesised and the normal financial store was not touched.
- R-05 is **PASS**: 5m history was backfilled through the production ingest path into both isolated stores (XNSE 846 inserted, XBOM 835, after byte-backed SHA-256 backups), and the verifier now normalises epoch/ISO stamps and recomputes each 20m bar from the independently stored 5m rows. Result on **both** exchanges: 1000/1000 independent 5m components, 250/250 20m bars independently recomputed, 0 mismatches.
- R-06 anchored the 20m grid on the exchange session open and discloses `session_anchor` in provider metadata.
- R-07 replaced per-bar synchronous SQLite commits with one transaction per provider page: 500 bars went from 696.07 ms peak event-loop lag and 500 commits to 31.42 ms and 1 commit in the controlled benchmark.
- R-08: **SC-R08-01 is FIXED** — one canonical map in `decision/forecast.py` (`5d↔one_week`, `3d↔few_sessions`, `30d↔one_month`, `90d↔three_months`), the PI-12 lookup queries the store unfiltered then filters canonically, and the risk bridge resolves both forms while intraday stays excluded. NSE trained from 248 genuine daily bars (`bootstrap` active + 5 candidates) and its stored forecast `fc_42d151e421dd9f79a566` is now returned by `models(horizon="5d")`. BSE is now **TRAINED** too: 99 official bhavcopy sessions were imported (2026-02-01…06-30) after byte backups, giving 200 independent daily candles; `ewma` is active and `fc_33a91daf96df1338b64f` is consumed by PI-12. Neither the 140-bar minimum nor any other threshold was lowered and no bar was synthesised.
- R-09 is **RESOLVED by the operator (2026-11-28): Option A**. A correct decision path ending in a genuine `HOLD`/`NO_SIGNAL` satisfies C1. C1 is **PASS**, verified against `drun_bc6d29c70a787e8f` → `sig_cdf6474bdccdb5c0` → `deval_d0009632fe4e21c1` and an independent SMA recomputation (fast 1373.70 > slow 1365.41, no fresh cross, measured, no error, zero downstream records).
- R-10: the C7 procedure is prepared and not executed; the 2026-11-30 09:15 IST session is the next window. No live session, proposal, order or fill has been run.

Checks actually run: 35 focused Stage C remediation tests, the per-file suite matrix (see [final test report](STAGE_C_FINAL_TEST_REPORT.md)), mypy clean on `src` and `src --platform win32` (729 files), Ruff clean on all new files, API reference in sync at 936 routes, `PRAGMA integrity_check` = ok on both isolated stores, and a pre-existing desktop capture desync fixed (81/81 in `test_desktop.py`). No commit, push, deploy, reset, clean or stash was performed.

Criterion status after the remediation and the 2026-11-28 closure run: C1 **PASS**, C2 **PASS**, C3 **PASS**, C4 **PASS**, C5 **PASS**, C6 PASS, C7 NOT VERIFIED, Stage C OPEN, Stage D NOT STARTED.

### Stage C C1/C2 closure (2026-11-28)

- **C1 PASS.** Option A applied by operator decision. The recorded NSE chain is complete and explained; an independent recomputation from the store's 248 sessions reproduces `trend_positive` with no fresh cross, and the run carries no error, stale or fallback marker.
- **C2 PASS.** 99 official BSE sessions (byte-backed) give 200 independent candles; `ewma` is active and `fc_33a91daf96df1338b64f` is consumed by PI-12. The production strategy now evaluates the BSE data and returns a measured `hold` (`sig_cfa30a7fc98cfad0`), superseding the 27 November `insufficient_history` block. The AT-03 re-run on the existing cycle completed with 0 evaluations by idempotency (no duplicate decision), producing no order.
- **C7 NOT VERIFIED.** No 3/9 SMA crossover on 2026-11-26, the market is closed (next open 2026-11-30 09:15 IST) and no signal was forced.
- **Checks:** 236 component tests + 35 subtests, mypy clean (729 files), API reference in sync (936 routes), C3 re-verified 250/250 and 1000/1000 both stores. The closure runs used SQLite backup copies and verified the source store checksum afterwards; the 216-file matrix and all prior evidence are untouched.
- Evidence: [C1/C2/C7 final evidence](STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md), `tmp/stage_c_remediation_evidence/{c1_genuine_hold,c2_bse_strategy_run,c2_bse_decision_run,c3_20m_recheck_xnse,c3_20m_recheck_xbom}.json`. No commit, push or deploy.

The forecast position, the C1/C2 evidence and the C7 procedure are in the [C1/C2/C7 final evidence report](STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md), with [forecast readiness](STAGE_C_FORECAST_READINESS_REPORT.md) and the [acceptance readiness checklist](STAGE_C_ACCEPTANCE_READINESS_CHECKLIST.md). Tests passing never closes Stage C: **C7's natural lifecycle is the only remaining criterion**, and it needs a genuine crossover in an authorized eligible session.

The C2 closeout also fixed one demonstrated defect: the NM-06 training series counted duplicate provider rows as independent observations. `ForecastEngine._bars` now applies the existing one-close-per-session policy (official bhavcopy wins, never row order) and refuses bars with no exchange session date; five tests pin it. Measured before/after: XBOM 101 → 200 independent candles; the `one_week` horizon needs ≥180 sessions for five walk-forward validation origins, so the 140-bar gate alone was never sufficient.

The Stage C fallback checkpoint is 30 November 2026. Keep the milestone open and do not begin Stage D until every applicable requirement is PASS.
## Completed Foundation Work

- Repository metadata and dependency declaration
- Source package layout for all requested modules
- Core event bus
- Runtime module contract
- Runtime lifecycle coordinator
- Configuration loader
- Security approval primitives
- FastAPI application factory scaffold
- Architecture, development, plugin, and phase documentation
- Unit tests for configuration, events, runtime, and security

## Completed Core Engine Work

- Runtime service container
- Durable JSONL event journal
- In-memory event journal
- Retry policy helper
- Lifecycle error handling
- Event handler delivery error policy
- Runtime health diagnostics
- Unit tests for diagnostics, journaling, retry, and services

## Completed Memory Work

- Conversation, project, knowledge, short-term, and long-term namespaces
- Typed memory records
- In-memory memory store
- SQLite durable memory store
- Memory manager for remember, recall, retrieve, summarize, and cleanup
- Event-driven memory runtime module
- Vector index interface and local hashing index
- Extractive summarization
- Unit tests for storage, persistence, retrieval, summarization, events, and vector search

## Completed Tool System Work

- Tool schemas and typed parameters
- Tool registry
- Callable tool adapter
- Tool executor with validation
- Permission-to-approval enforcement
- Deny-by-default sensitive tool behavior
- Event-driven tool runtime module
- Unit tests for registration, execution, validation, approval, denial, and events

## Completed Agent Work

- Agent roles for all requested specialized agents
- Deterministic specialized agent implementations
- Coordinator routing by task intent
- Agent registry
- Agent message bus and history
- Event-driven agent runtime module
- Unit tests for routing, delegation, messaging, events, and duplicate protection

## Completed Planning Work

- Clarification policy
- Goal decomposition
- Dependency-aware plan steps
- Workflow executor
- Step retry recovery policy
- Event-driven planning runtime module
- Unit tests for decomposition, clarification, dependency execution, retry, and events

## Completed Desktop Automation Work

- Desktop action and workflow models
- Approval-gated desktop automation controller
- No-op desktop runner for safe default behavior
- Application launch planning
- Script execution planning
- File organization planning
- Automation audit log interface and in-memory implementation
- Event-driven desktop automation module
- Unit tests for denial, approved mock execution, planning, audit logging, and events

## Completed Browser Automation Work

- Browser action and workflow models
- Browser runner adapter interface
- Safe no-op runner
- Navigation workflow
- Extraction workflow
- Form-fill workflow
- Web app test workflow
- Approval policy for sensitive browser actions
- Event-driven browser automation module
- Unit tests for denial, safe extraction, approved execution, and events

## Completed Vision Work

- OCR result model
- Screen understanding model
- Window detection model
- Image understanding model
- Document understanding model
- Vision processor interface
- Dependency-free baseline vision processor
- Event-driven vision runtime module
- Unit tests for OCR, screen understanding, document sections, image labels, and events

## Completed Explore Work

- Online search provider interface
- DuckDuckGo Lite search provider
- Video provider interface
- YouTube related video search link provider
- Clear explanation generator
- Explore report model with sources, videos, learning path, and follow-up questions
- Event-driven Explore runtime module
- CLI command: `python -m novacontrol explore "your topic"`
- Unit tests for report creation and events

## Completed Voice Work

- Speech transcript model
- Text-to-speech request and result models
- Wake word result model
- Conversation state management
- Speech recognizer adapter interface
- Text-to-speech adapter interface
- Wake word detector adapter interface
- Dependency-free speech recognizer baseline
- Safe text-only TTS baseline
- Keyword wake word detector
- Interruptible conversation manager
- Event-driven voice runtime module
- CLI demo: `python -m novacontrol demo phase10`
- Unit tests for transcription, wake word detection, interruption, and events

## Completed GUI Work

- Dashboard tab model
- Dashboard state model
- Dashboard view model
- PySide6 GUI launcher
- Chat, Explore, Tasks, Memory, Projects, Plugins, Settings, Logs, and Performance tabs
- Explore tab connected to the Explore backend
- CLI dry run: `python -m novacontrol gui --dry-run`
- CLI demo: `python -m novacontrol demo phase11`
- Unit tests for dashboard state and Explore tab availability

## Completed API Work

- API route metadata
- Bearer-token authenticator
- REST health endpoint
- REST status endpoint
- REST planning endpoint
- REST Explore endpoint
- REST plugin endpoint scaffold
- WebSocket event endpoint
- CLI demo: `python -m novacontrol demo phase12`
- Unit tests for authentication and route metadata

## Completed Plugin Marketplace Work

- Plugin manifest model
- Plugin capability model
- Plugin install record model
- Plugin discovery from `plugin.json`
- Plugin repository interface
- In-memory plugin repository
- Permission approval for sensitive plugin installation
- Trust, enable, and disable lifecycle
- Event-driven plugin marketplace module
- CLI demo: `python -m novacontrol demo phase13`
- Unit tests for manifests, discovery, denial, approval, enablement, and events

## Completed Performance Work

- Metrics registry
- Metric samples
- TTL cache
- Sync and async profiler
- Async load-test harness
- CLI demo: `python -m novacontrol demo phase14`
- Unit tests for metrics, cache expiration, profiling, and load testing

## Completed Release And App Bootstrap Work

- Release readiness checker
- Deployment and release runbooks
- Integrated `NovaControlApplication`
- Integrated CLI command: `python -m novacontrol ask "your request"`
- Runnable demos through Phase 15
- Remaining baseline modules implemented: skills, scheduler, projects, knowledge, automation, integrations

## Completed Staged-Build Verification (Phases 1–7)

- All seven staged objectives re-derived from the code and the docs, then driven through `handle_request`/`run_plan` with no local model installed
- Phase 2 context resolution reaches execution: "open it" after "open chrome" plans `open chrome`, and a named close ("close it") plans the graceful window close instead of a shell command
- Phase 4's own example now has an executor: `run_tests`/`run_command` steps locate the project, recognise its runner, run exec-form with a timeout, capture the output tail, and report the exit code to the verifier — gated on explicit approval of the step id
- Four CI checks confirmed locally: tests on Python 3.12/3.13 (1594 passed / 12 skipped, 1665 subtests), `docs/API.md` sync, and mypy in both platform views (217 modules)
- Residuals recorded in `DEVELOPMENT_LOG.md` §25: file operations understood but unwired, the legacy-classifier fallback still able to plan a literal reference, `nlu.model` reporting the provider name, and real VLM answer quality untestable without a vision model

## Completed Reliability, Recovery and Safety (Phase 8)

- New `novacontrol/reliability/` package: `VerificationEngine`, `RecoveryEngine`,
  `TaskStateMachine`, `TaskController`, `PermissionManager` — each extending an
  existing abstraction (`DeterministicVerifier`, `RecoveryAdvisor`, `ToolMetadata`,
  `core.security`) instead of replacing one
- Verification: the step's own check wins, then a per-tool strategy, then the check
  the action implies (`write_file` → the file exists, `open_application` → the process
  is there); window/network probes are injectable and report "cannot tell" rather than
  a failure; `VerificationResult` gained `success`/`verifier`/`expected_state`/`actual_state`/`confidence`/`error`/`metadata`, additively
- Recovery: bounded by the plan's retry policy (hard ceiling), never repeats a
  destructive or external action, asks a person for a denial instead of retrying into
  it, offers registered or built-in alternatives only for a structural missing
  dependency, and reports an unverifiable run as executed-and-unconfirmed
- Task control: eleven formally checked states (an illegal transition raises rather
  than overwrites), whole-phrase pause/resume/cancel, and cooperative cancellation
  honoured at checkpoints so nothing in flight is killed and a paused task keeps its state
- Permissions: one ordered layer (declared → tool metadata → action verb → LOW) that
  reports its source, with destructive/external/irreversible rules and an executor
  collaborator that puts an undeclared high-risk tool to a person
- Also fixed the CI failure at `9bfe82b`: the vision refusal now names the file when the
  file itself cannot be read, instead of reporting a text gap that depended on whether
  the host had a vision model installed
- Verified against the phase's own specification by driving every clause through the
  application (`tests/test_reliability.py::ApplicationReliabilityWiringTests`, 34 tests),
  including the specification's own "Open VS Code" example in all three readings
  (verified / failed / nobody can tell)
- Four defects fixed there, recorded in `DEVELOPMENT_LOG.md` §27: cancelling a *parked*
  task crashed the runner with a transition error instead of `TaskCancelled`; `resume`
  reported a continuation for a task whose cancellation was already pending; a step that
  failed its check reported `verification_result: "not_run"` because the failing
  verification was dropped on the way out; and the risk layer denied a plain read —
  `installed_applications` (declared LOW, read-only) derived MEDIUM from the letters of
  "install" in its *name*, which outranked the tool's own declaration
- Gates: **1703 passed / 12 skipped** (1678 subtests), mypy clean in both platform views
  (223 modules), `docs/API.md` in sync, ruff cleanup with no new findings

## Completed Internal Event Bus and Capability Registry (Phase 9)

- Extended the existing `core.events.EventBus` rather than adding a second one: a typed
  `EventType` vocabulary of all twenty-two lifecycle events, a payload schema each event
  is VALIDATED against at the publisher, a bounded in-memory history (`recent()`), and an
  `emit()` door that cannot raise because a subscriber failed
- Published from the live path and covered by tests: `intent.detected`,
  `context.resolved`, `decision.created`, `plan.created`, `task.started`/`paused`/
  `resumed`/`cancelled`/`completed`/`failed`, `tool.selected`/`started`/`completed`/
  `failed`, `verification.started`/`completed`, `recovery.started`/`completed`,
  `model.loaded`/`unloaded`, `vision.started`/`completed`
- Correlation comes from a context variable holding the request being served, so a tool
  call or a check three layers down carries the REQUEST's id; the task state machine's
  observer, the tool executor and the plan executor each take one injected observer or
  sink, so no component has to know the bus exists
- Extended the existing `CapabilityRegistry`: the twelve metadata fields the
  specification names, three sources (declared verbs, projected tools, application
  actions), availability MEASURED against this machine (a missing model or tool is
  UNAVAILABLE with the reason; an unprobeable requirement is UNKNOWN, never "available"),
  and a real gap declared as one (`system.reason`)
- Discovery answers "what capabilities are available for this task?": ranked with the
  evidence for each score, filters for intent/category/tools/models, unavailable matches
  only when asked for, and it executes nothing
- The DecisionEngine reports the matched capability id and its availability beside its
  route; the ToolSelector reports availability on every candidate and `degraded` on a
  choice this machine cannot run yet — neither re-routes on it, because availability is a
  property of the machine, not of the request
- New additive API routes `/capabilities` (the whole inventory) and
  `/capabilities/discover`; `docs/API.md` regenerated
- Eight defects found by driving the phase through the application and fixed, recorded in
  `DEVELOPMENT_LOG.md` §28: `tool.selected` never fired because its payload key shadowed
  the envelope's `source` (and the selector hid the raise); `vision.started` had the same
  collision plus an announcement made before the question existed; the "task names this
  capability" ranking rule never fired for dotted ids; a capability metadata row enriched
  a capability nothing registers; the tool inventory was a boot snapshot; the selector
  reported nothing about availability; a latent `AttributeError` on a capability with no
  intent; and `_HANDLERS` was a CLASS-level dict, so one test's injected handler
  re-routed every other application in the process
- Gates: **1796 passed / 12 skipped** (1686 subtests), mypy clean in both platform views
  (223 modules), `docs/API.md` in sync (68 routes), ruff at or below the pre-existing
  baseline on every touched file

## Completed Plugin SDK (Phase 10)

- Added the stable `Plugin` interface the phase asks for: identity (`plugin_id`,
  `name`, `version`, `description`, `author`), what it contributes (`capabilities`,
  `tools`), what it may touch (`permissions`, `risk_level`, `required_capabilities`,
  `external_services`, `filesystem_access`, `network_access`), how it is configured
  (`configuration_schema`), and the five lifecycle hooks (`load`, `initialize`, `enable`,
  `disable`, `shutdown`) — every hook defaulted, so a plugin implements only what it has,
  and every declaration mirrored into the existing `PluginManifest`
- Added `PluginManager`: discovery of plugin directories (`plugin.json` + `plugin.py`,
  imported by file location), validation of every declaration BEFORE anything runs
  (identity, version shape, core version, capability kinds, duplicate names, tool-name
  collisions, permission-scope honesty, configuration schema), the lifecycle walk, status
  exposure (`PluginRecord` with status, error and approval id) and bulk operations that
  stop at nothing
- Failures are contained, and that is the phase's headline promise: an un-importable
  module, a raising `load`, a raising `enable` and a raising `shutdown` each become a
  FAILED record with the exception named plus a `plugin.failed` event, and every other
  plugin in the same `enable_all()` call still enables. A plugin's mistake is never an
  exception the process has to survive
- Security is the centralized one: the plugin's declarations are registered with the
  existing `PermissionManager` (per plugin and per tool), the policy decides whether a
  person must be asked, and the same `ApprovalGateway` the device actions use is asked
  before `enable` runs — refused means `status="denied"`, nothing registered, and the
  plugin still loaded so the approval can be retried. A plugin whose code claims more
  than its `plugin.json` (extra scopes, lower risk, undeclared network/paths/services) is
  rejected at discovery
- Registration goes where the system already looks: tools into `ToolRegistry` and tool
  metadata into `ToolCatalog` (so the selector finds them), capabilities into the Phase 9
  `CapabilityRegistry`, and each tool's declaration into the permission layer so a plugin
  tool is gated exactly like a core one. All three gained an `unregister` so a disable or
  an unload withdraws what the plugin contributed
- Six `plugin.*` lifecycle events joined the typed vocabulary in `core/events.py`
  (`plugin.loaded`/`initialized`/`enabled`/`disabled`/`unloaded`/`failed`, payloads
  validated), published through the non-raising `emit()`; the marketplace's enable/disable
  events publish the same `plugin_id` field so one subscriber reads both publishers
- Three minimal examples (`SystemPlugin`, `DeveloperPlugin`, `BrowserPlugin`) that
  duplicate no core behaviour, and a runnable demo (`python -m novacontrol demo
  phase10_sdk`) that enables all three and shows the deliberately broken one failing while
  the rest keep working
- Four defects found while building and fixed, recorded in `DEVELOPMENT_LOG.md` §29: a
  shared class-level failure list would have leaked one manager's failures into another's
  events; the plugin's *id* was being passed to the permission layer as the ACTION, so
  `recorder` was derived from the verb "order" as CRITICAL and every low-risk plugin was
  denied; the rejection path created its failure coroutine without awaiting it; and a
  DENIED plugin could never be enabled later because the walk back to the security gate
  did not include that state
- Verified against the phase's own specification by driving each clause through the real
  manager and the demo (`tests/test_plugin_sdk_verification.py`, 30 tests), which found
  twelve more defects — all fixed and pinned by the test that caught each one, recorded in
  `DEVELOPMENT_LOG.md` §30: a plugin whose declarations could not be read (empty version,
  `capabilities = None`, a tool with no schema) RAISED out of `register()` instead of
  becoming a rejected record; discovery could overwrite a working plugin's record with a
  rejection when two names slugged to one id, and a second plugin claiming a taken id
  silently replaced the record; tools and capabilities were recorded only on success, so a
  failure on the second one left the first registered with nothing to withdraw it; unload
  dropped the plugin instance, making the UNLOADED state `load()` accepts unreachable
  ("the plugin was rejected before loading"); `configure()` refused only ENABLED plugins,
  so configuring a loaded or disabled plugin silently did nothing; `required_capabilities`
  was declared and never checked; a configuration default contradicting its own declared
  type became a load failure instead of a rejected schema; a `plugin.json`/code version
  mismatch and a code-declared configuration field the manifest never declared were both
  accepted; `BrowserPlugin` raised out of a tool on an out-of-range port; and
  `NovaControlApplication.stop()` left plugins running after the app stopped
- Two more defects were found later, in the cross-phase pass of §37: `enable()` did
  not accept the DISABLED state, so the `enable again after disable` transition the
  lifecycle guide draws was a silent no-op, and `_withdraw` took back a disabled
  plugin's tools, catalogue entries and capabilities but left its permission
  declarations on file — the same stale state the phase's own rationale rejects
- Gates: **1847 passed / 12 skipped** (1686 subtests), mypy clean in both platform views
  (229 modules), `docs/API.md` in sync, ruff at or below the pre-existing baseline on
  every touched file

## Completed Local Knowledge & Project Awareness (Phase 11)

- Implemented the pipeline as the shape of the code: **ingest → chunk → index →
  retrieve → rerank → context**. `extract.py` reads text, Markdown, documentation
  and code directly (encoding fallbacks, a NUL-byte binary sniff) and PDFs through
  whichever of `pypdf`, `PyPDF2`, `PyMuPDF`/`fitz`, `pdfminer.six` is installed —
  falling back to a standard-library reader that decodes Flate content streams and
  pulls text-showing operators — with an unreadable document reported as skipped and
  a reason rather than indexed as garbage
- `chunking.py` respects the structure that exists (Markdown headings, top-level code
  definitions, prose paragraphs), carries the heading PATH a chunk needs to be
  understood, and removes the heading LINE it would otherwise repeat — the fix that
  stopped every excerpt (and its token cost) from being doubled
- `index.py` fuses BM25 (always available, no model, no network) with optional
  embedding vectors over the same chunks, reports every hit's evidence (`terms:`,
  `bm25=`, `embedding=`), refuses to score a query against vectors from a different
  backend, and updates strictly per source, so re-ingesting one file never rebuilds
  the index and a stale chunk can never be retrieved
- Local-first and model-free by construction: the default backend is the
  dependency-free hashing embedder, `use_embedding_model` accepts any `Embedder` and
  REBUILDS the stored vectors so two backends never mix, `release_embedding_model`
  gives it back, and a provider that fails or has no model is treated as
  unavailable — the lexical signal answers regardless
- Sources carry `source_id`, `source_type`, `path`, `project`, `content_hash`,
  `version`, `chunk_count`, `bytes`, `indexed_at` and `metadata`; chunks carry
  `<source_id>:<ordinal>`, their line range and heading. Identical bytes are
  UNCHANGED for the cost of one hash, an edit replaces exactly that source's chunks
  and bumps its version, and a taught article joins the same index as a NOTE source
- `ProjectContext`/`ProjectDetector` read the active project — root, repository,
  branch, language, framework, configuration, recent files, recent errors, test
  status, active task — from the workspace and write nothing (asserted by comparing
  the tree byte-for-byte before and after a detection)
- The context budget spends itself best-first with source priority, recency,
  near-duplicate detection and a per-source cap, cuts a first hit that does not fit
  rather than dropping it, and reports `tokens`/`budget`/`considered`/`omitted`/
  `truncated` so a short answer cannot be mistaken for a complete one
- Reachable three ways: the `knowledge_search`, `knowledge_ingest` and
  `project_context` tools (the two that read the disk declare `filesystem:read`),
  the `KnowledgeModule` request/reply events, and `search_knowledge` /
  `ingest_knowledge` / `project_context` / `knowledge_context` on the application;
  the index persists with the rest of the state and is restored on boot
- The typed vocabulary gained `knowledge.indexed` and `knowledge.retrieved` (with
  validated payloads), completing 24 lifecycle events
- 52 tests in `tests/test_knowledge_rag.py` walk the phase clause by clause: ingesting
  a typed tree, PDF and skip paths, metadata, duplicate prevention, incremental
  re-indexing, project detection and the no-writes guarantee, ranking by project and
  kind, deduplication, the per-source cap, a tight budget, the no-embeddings
  fallback, the tools, the module's correlated events, persistence and the
  application wiring
- Defects found by driving the phase through its own code and fixed: a branch named
  `feature/timeouts` was reported as `timeouts` (the last path segment instead of the
  ref minus its namespace); a chunk cut to fit the budget kept its ORIGINAL token
  count, charging the budget for text that was never sent; a Markdown block repeated
  its own heading line under the path prefix; and `render_context` read `path` off
  the chunk instead of the hit, which is an `AttributeError` the first time a hit
  has no source
- Gates: **1899 passed / 12 skipped** (1686 subtests), mypy clean in both platform
  views (237 modules), `docs/API.md` in sync, ruff at or below the pre-existing
  baseline on every touched file

### Phase 11 verified against its own specification

- `tests/test_knowledge_rag_verification.py` (45 tests) drives every clause of the
  phase through the real manager, index, detector, tools, module, brain and
  application: the named pipeline stage by stage, every source kind (text,
  Markdown, documentation, code, note, and a PDF read by the standard-library
  reader on an installation with no PDF library), the local-first rules (no model
  at boot, a backend that refuses to embed loses only its own signal), the tracked
  source fields, duplicate prevention, incremental updates including deletion,
  the eleven project fields the phase lists, the worked example end to end, the
  no-writes guarantee, ranking by project and kind, deduplication, the budget,
  and the last arrow — the context reaching the model
- Eight defects found and fixed, each pinned by the test that caught it:
  **project-scoped retrieval filtered CHUNK ids against SOURCE ids**, so a scoped
  search returned nothing at all; deduplication ran BEFORE the priority weighting,
  so a duplicate from another project could knock out the active project's copy;
  the project header of a context was neither budgeted nor counted, and per-hit
  labels were not charged, so `tokens` under-reported what was sent; a directory
  ingest stopped silently at its file cap; a missing or blank path was reported as
  an unsupported file type (and `Path("")` is the current directory, so the naive
  reading of a blank argument was "index this entire tree"); `search`'s docstring
  promised deduplication it did not perform; and a **deleted** file's chunks
  stayed retrievable forever
- Added `prune_missing(root)` — the other half of an incremental update — plus
  `ingest_path(..., prune=True)`, `max_files_per_tree` with a REPORTED cap, the
  `PRUNED` ingest status, and the `CONTEXT → LLM` arrow (`BrainRequest.knowledge`
  as its own labelled system message, and `answer_with_knowledge(question)`)
- Gates after the fixes: **1944 passed / 12 skipped** (1686 subtests), mypy clean
  in both platform views (237 modules), `docs/API.md` in sync, ruff clean on the
  new files

## Completed Specialized Agents (Phase 12)

- The phase's two rules are the same rule, and the implementation says so: **one
  pipeline, many specialists**. `agents/pipeline.py` is the only loop a specialist
  runs — **NLU → Context → Decision → Planner → Tool Selection → Execution →
  Verification → Recovery** — and a specialist is a set of stage hooks on it
  (`decide`, `plan`, `execute`, `verify`, `recover`, `report`). Interpretation,
  context assembly, permission checks, the execute/verify/recover loop, event
  publication and the verdict belong to the pipeline, so two specialists cannot
  drift apart in how careful they are
- No new framework, and no new components: NLU is `TaskInterpreter`, Context is the
  Phase 11 knowledge engine (`context_for`) plus the specialist's own cheap local
  facts, Tool Selection is the Phase 8 `PermissionManager` plus the build's approval
  gateway plus the live tool registry, Verification reports the Phase 8
  `VerificationResult` vocabulary and Recovery the `RecoveryStrategy` one, and a run
  publishes the Phase 9 typed lifecycle events (`task.started`, `intent.detected`,
  `context.resolved`, `decision.created`, `plan.created`, `tool.*`,
  `verification.*`, `recovery.*`, `task.completed`/`failed`) with the request's
  correlation id
- Every run records all eight stages **in order**, including a run that ends early,
  so a stage that FAILED is never confused with a stage that never happened; a stage
  with nothing to do is `SKIPPED` with its reason, and a survivable failure (an index
  still building) degrades to SKIPPED instead of failing the run. A hook that raises
  is contained: the stage is recorded FAILED and the run still ends with a report
- **Success is never claimed without verification.** The pipeline refuses to report
  COMPLETED unless a step was verified PASS, the verdict comes from where each step
  ENDED UP rather than from every attempt (a retry that worked is a success with a
  story), and a step that completed but produced nothing observable is INCONCLUSIVE,
  never a pass
- **The developer agent** (`DeveloperAgent`, role CODING) covers the phase's whole
  responsibility list: `SelfImprovementEngine.inspect()` for repository inspection,
  `ProjectDetector` plus a bounded top level for project structure, a local lexical
  code search, the bug log and project context for open errors (an unreadable log
  costs only the errors), `SelfImprovementEngine.plan()` for a proposal that states
  `writes_require_approval`, `apply_changes()` for a write and a command runner for
  the tests, both behind the risk layer, failure reproduction plus name-not-guess
  diagnosis, read-only-by-default git, and verification of what was written by
  comparing the bytes on disk with the proposal plus the test tally
- Test output is counted, not eyeballed: pytest (`3 passed, 1 skipped`) and unittest
  (`Ran 5 tests` + `OK (skipped=1)`) are both parsed from the run's own output, and a
  run with **no tally at all** is not a pass — that is the quiet failure mode where a
  collection error exits zero and an agent reports success after running nothing. A
  debug run inverts the expectation deliberately, and a suite that passes when a
  failure was reported is verification FAIL
- Recovery is bounded and reasoned: one retry for a transient test failure, ABORT for
  a missing dependency (retrying cannot install it), for a failed write (a
  half-written file is not a state to re-run into) and for a repository command, with
  a finite retry budget and a separately capped execution queue
- **Git operations** are read back word by word instead of guessed from the verb:
  flags, revisions, paths, URLs and the remote/branch names the workspace actually
  has (read from `.git/config`, `.git/HEAD`, `.git/refs/**` and `packed-refs`, no
  subprocess) are passed as argv, quoted values are kept whole, English glue is
  recorded as UNUSED and reported, and a word that cannot be shown to be a git
  argument is UNREADABLE — which refuses a **mutation** unrun rather than reshaping
  it into a different command
- **The research agent** (`ResearchAgent`, role RESEARCH) covers its list: the query
  frame for the question, web-vs-local source selection (honouring `allow_web` and an
  offline request), the **existing** `ExploreService` for search, `build_evidence`
  over the page text it already read, per-source comparison with a cross-source
  agreement figure, conflict detection, claim-based synthesis, 1-based citations and
  the evidence/inference labels. Conflicts are only reported where two sources
  demonstrably discuss the same thing (vocabulary overlap by Jaccard or containment)
  and disagree in a checkable way (negation, figure, antonym); `verify_citations`
  fails the step on an evidence claim without a citation, a citation index with no
  matching source, or an inference with no basis, so a fabricated reference cannot
  survive
- Both specialists register in the SAME `AgentRegistry` the coordinator, the agent
  bus and the chat path already dispatch through, `prefer=True`, replacing the
  deterministic stub for their role while the stubs stay for the roles nobody
  implements. Authorization is a per-RUN pipeline (`agent.clone(pipeline)`,
  `developer_task(goal, authorize=True)`), never a flag on shared state
- Surfaces: `developer_task` / `research_task` / `specialist_agents` on the
  application, the coordinator and `AgentModule`, and
  `python -m novacontrol demo phase12_agents`. New doc: `docs/SPECIALIST_AGENTS.md`
- 63 tests in `tests/test_specialist_agents.py` cover the phase's nine required areas
  (routing, project context, repository inspection, test execution, failure recovery,
  research routing, source handling, citation preservation, permission enforcement)

### Phase 12 verified against its own specification

- `tests/test_specialist_agents_verification.py` (76 tests) walks the requirements
  text and drives every clause through the real specialists, asserting the MECHANICS
  of each stage rather than that a stage is named: NLU really is the interpreter,
  Context really is the Phase 11 engine (and degrades when it breaks), Tool Selection
  really is the risk layer reading the agent's own declarations and refusing a tool
  this build does not have, Verification really is the Phase 8 vocabulary, Recovery
  really is the strategy vocabulary, every stage is recorded even when a run stops
  early, and the events arrive in the phase's order with the request's id
- Eleven defects found across the implementation pass and this one (a twelfth — a
  skipped step making the execution stage read FAILED while the run completed — came
  from the cross-phase pass of §37), each pinned by the test that caught it.
  **Git arguments were silently discarded**: `git diff HEAD~1 --
  src` ran a bare `git diff`, `git remote add …` ran `git status`, and
  `git branch -D feature/x` — whose verb was on a read-only list — was classified as a
  **read**, which is the dangerous shape: a deletion the classifier called a read. A
  step that never ran was reported as a **verification FAILURE** while recovery, for
  that same step, said there was nothing to recover — two stages disagreeing about one
  non-event; it is now INCONCLUSIVE with a SKIPPED verification stage. "is X faster
  than Y?" was not read as a comparison, so the run reported agreement it never
  measured. A failed `synthesize` was retried although its inputs cannot change. The
  test command was hard-coded to pytest, so "run the tests" in a Node project ran a
  command that cannot exist (the runner is now recognised from the project — npm, or
  this interpreter's pytest — and the application's own helper delegates to the same
  function). And an agent's own refusal was read back as the diagnosis of a failure:
  a refused debug run now records its `diagnose` step SKIPPED with "no failing output
  was recorded to diagnose" and the report carries no `diagnosis` key.
  Earlier in the phase: a recovered run was still reported FAILED, the
  `src/<package>` layout was hard-coded to this repository's own `src/novacontrol`, a
  comparison frame needed two nouns, and a skipped step was retried
- Also fixed on the way: the configured test command was round-tripped through a
  display string and re-split, which breaks the moment a path contains a space, and
  the comment on the write path's second approval gate claimed a default that
  refuses when it deliberately mirrors the gate that already decided
- All **four CI checks** confirmed locally on the frozen tree, exactly as the
  workflow runs them: `pytest tests/ -q` — **2082 passed / 12 skipped** (1773
  subtests); `python scripts/generate_api_reference.py --check` — `docs/API.md` in
  sync; `python -m mypy src` and `python -m mypy src --platform win32` — clean in
  both platform views (240 modules). Ruff (not a CI gate) is clean on the new
  files, with the pre-existing E501 baseline elsewhere untouched

## Completed Scheduler, Automation and Audit Trail (Phase 13)

- `automation/` owns **WHEN** a stored request runs and performs nothing itself. An
  `AutomationEngine` stores one request plus a `Schedule` and hands the text to an
  injected runner — in this application `handle_request` — so a scheduled task
  travels the same intent → decision → plan → tool selection → permission →
  execution → verification path a spoken request does. There is no second execution
  path and no way for the scheduler to act on its own
- `Schedule` is a frozen value with a `ScheduleKind` (`once`, `interval`, `daily`,
  `weekly`) whose constructor refuses ambiguous combinations, and `next_after`
  always returns a strictly **future** occurrence: a machine asleep over a daily
  job's hour gets ONE next run rather than a burst of catch-up runs, and intervals
  compress missed occurrences the same way. `parse_schedule` returns `None` when the
  wording states no time — a request that merely *mentions* a schedule is never
  auto-executed, and creation still travels the whole pipeline — and `strip_schedule`
  removes the scheduling phrase from the request that will later be RUN, so a run
  cannot re-schedule itself
- Only approved tasks are armed: creation stores `pending_approval` and disarmed,
  `approve` is the only way in, and `enable` refuses a task that was never approved.
  The permission layer is asked at the moment of the run (under the declared HIGH
  `automation.run` scope), not only when the task was armed, and with no permission
  layer wired the run is **refused** — "no gate" is not permission
- A `denied` run or an unmet **named** condition is not a failure and does not
  increment the failure count; a denial disarms the task instead of retrying into
  the same refusal. Failures are counted and bounded: at the configured limit the
  task disables itself, and a runner that raises is a recorded failure rather than a
  crashed loop. Conditions are named checks (`always`, `path_exists`, `tests_pass`),
  never stored code
- The tracked state is exactly what the phase asks for — `automation_id`, request,
  schedule, status, next and previous execution, failure count, enabled,
  permissions, created timestamp — plus a bounded run history, and it survives a
  restart
- `audit/` records one request or one scheduled run end to end: task id, timestamp,
  request, automation id and source, route, intent, the decision, the plan joined to
  what each step ended up as, tools, actions, verification (what was checked *and*
  what was not), failures, recovery, model, provider, latency, resources and the
  permission decisions — and **no chain-of-thought**, because a free-text reasoning
  field would be the largest privacy surface in a long-kept, widely-read file. A
  test pins that absence
- Privacy is a property of the code path: redaction happens **on the way in**
  (private-key blocks, `Authorization` headers, bearer tokens, JWTs,
  `sk-`/`ghp_`/`xox`/`AKIA` credentials, URL-embedded credentials, `key=value`
  assignments, and secret-named mapping keys whose values are hidden whatever they
  look like), prose is deliberately left alone, the sink is local-only and the
  logger **refuses** a remotely-declared one, and retention is bounded by a period
  *and* a hard cap with explicit `delete`/`clear`. An unreadable timestamp is kept
  rather than deleted. Writing a row is best-effort: it can never fail a request
- Surfaces: application methods (`schedule_automation`, `approve_automation`,
  `cancel_automation`, `enable_automation`, `disable_automation`, `run_automation`,
  `run_due_automations`, `automation_status`, `audit_status`, `audit_entries`,
  `audit_prune`, `audit_delete`, `audit_clear`, …), plan actions (`schedule_task`,
  which stores a task disarmed unless the step is approved, and `run_automation`,
  which re-checks the run permission), ten new typed lifecycle events, a
  background ticker started by `start()`/stopped by `stop()` that ticks only after
  its sleep, and thirteen new HTTP routes (81 total, `docs/API.md` regenerated)
- Verified by driving every clause through the engine, the application, the HTTP
  surface and the request path (`tests/test_automation.py` 50 tests,
  `tests/test_audit.py` 25 tests, plus `AutomationAuditApiTests` in
  `tests/test_web_api.py`). The live probe found and fixed two real defects: the
  scheduled run read its own state from `response.data`, an attribute
  `ApplicationResponse` does not have, so every run failed with an
  `AttributeError` ("the call returned" never became a verified outcome) — the run
  now reads `response.payload`; and `POST /settings` never forwarded
  `automation_enabled` or the audit retention settings, leaving
  `apply_audit_settings` with no caller, so the two settings the phase adds were
  unreachable over HTTP and a changed retention policy was not picked up until a
  restart. Both settings now round-trip through `POST /settings` and take effect
  live. A test drives a spoken schedule *mention* through `handle_request` and
  pins that it is planned and stored pending, never executed, with the audit row
  filed as a request
- All **four CI checks** confirmed locally: `pytest tests/ -q` — **2167 passed / 12
  skipped** (1813 subtests); `python scripts/generate_api_reference.py --check` —
  `docs/API.md` in sync (81 routes); `python -m mypy src` and
  `python -m mypy src --platform win32` — clean in both platform views (246
  modules). Ruff (not a CI gate) is clean on the new files, with the pre-existing
  E501 baseline elsewhere untouched

## Completed Optimization, Resource Governance and Self-Diagnostics (Phase 14)

Phase 14 makes the build adaptive to the machine it actually runs on (the
reference machine: 16 GB RAM, an 8 GB Intel Arc, an Intel NPU, Ollama), using
runtime telemetry rather than assumptions. What was built, clause by clause:

- **14.1 Model benchmarking** (`optimization/benchmark.py`): `ModelBenchmarking`
  records one `BenchmarkRecord` per task — first-token latency, tokens/sec, total
  latency, RAM used, GPU utilization, GPU memory, NPU use where available,
  structured-output success, task success, tool-selection accuracy and failure —
  and a runner that raises produces a FAILED record rather than a missing one,
  because the failure rate is one of the figures. `compare(category)`/`best_for`
  read the measurements; **no model is hard-coded as best**, and an unmeasured
  rate is `None`, never `0.0`. Storage is JSONL with a configured cap.
- **14.2 Execution modes** (`optimization/models.py`): `LOCAL_ONLY`, `BALANCED`,
  `PERFORMANCE` as policy values, with the middle one as the fallback for an
  unrecognised spelling.
- **14.3 Privacy policy** (`optimization/privacy.py`): ONE `PrivacyPolicy` with
  `allow_cloud`, `allow_external_search`, `allow_external_tools`,
  `allow_telemetry`, `allow_remote_model` and `sensitive_data_redaction`, each
  decision carrying the single control that decided it. Enforced at the ONE
  place the cloud provider is selected (`NovaBrain.set_cloud_allowed`, so
  `set_mode("cloud")` lands on the local brain when the slot is closed) and at
  the research entry (web search closed → the run degrades to local knowledge).
- **14.4 Resource governor** (`optimization/governor.py`): AMPLE/TIGHT/CRITICAL
  from free RAM, CPU, GPU utilization, GPU-memory pressure, temperature, battery
  and the resident models, with the figure behind every escalation.
  `advise_load` answers yes/no/unknown and lists what to unload; thresholds are
  configuration (`resources:` in the config file), not constants. The two
  specification examples hold: 2.5 GB free → TIGHT, prefer lightweight, release
  inactive models; high GPU-memory pressure → a vision model's load is refused
  by the fit check.
- **14.5 Model loading policy** (`models/manager.py`): the governor is injected
  as the manager's load advisor; lazy loading, keep-alive with idle eviction,
  priority-ordered eviction, a `max_resident_models` limit, and a model an
  active task is using is never evicted underneath it.
- **14.6 Task cost estimation** (`decision/cost.py`): `TaskCostEstimator`
  returns a five-band estimate with reasons, model/cloud/GPU requirements,
  estimated RAM, expected latency and tool calls. The specification's examples
  are the acceptance test — RAM usage → trivial, a large PDF → medium, build and
  test a full application → very high — and `route_hint` is a preference, never
  a gate. The estimate is attached to the decision's metadata, which the audit
  trail already stores, and a test reads it back from the audited row.
- **14.7 Self-diagnostics** (`diagnostics/manager.py`): `DiagnosticManager`
  returns one structured result per component (component, status, severity,
  message, remediation, metadata) for the whole roster the specification names,
  with `skipped` for a deliberately-off component and `unknown` for a probe this
  platform cannot answer — the NPU reports `unknown` with its reason rather than
  claiming an accelerator it cannot see. A check that throws, times out or
  returns the wrong type becomes a FAILING row; overall state is the worst that
  matters; src checks run off the event loop.
- **API**: seven new routes (`GET`/`POST /privacy`, `GET /resources`,
  `POST /cost/estimate`, `GET /diagnostics` with `?only=`, `GET`/`POST
  /benchmark`), and `POST /settings` now forwards the execution mode and the
  five controls and re-applies the policy live.
- **Tests**: `tests/test_optimization.py` (75 tests / 5 subtests) plus
  `Phase14ApiTests` in `tests/test_web_api.py` (10 tests).
- **Verified clause by clause through the real code after the build**, which
  found and fixed six gaps: Explore kept a cloud synthesis provider after the
  mode closed it (Chat went local, Explore did not) — `_apply_execution_mode`
  now re-syncs it and `set_cloud_allowed` falls back to the boot provider or
  Echo rather than leaving the cloud provider active under a relabelled mode;
  Explore and the trending pool searched externally regardless of
  `allow_external_search` — both now sit behind the policy's one predicate and
  perform no call at all when it is closed; `allow_external_tools` had no
  enforcement point — it is now enforced in `_run_plan_step` against the step
  tool's own declaration; `allow_remote_model` had no enforcement point — a
  configured remote decision provider is now wrapped in
  `PrivacyGatedDecisionProvider`; privacy decisions emitted no events —
  `privacy.mode_changed` and `privacy.denied` are now published on the one
  bus; and the resource report lacked model memory estimates while the
  diagnostic timeout was a constant — both are now present and
  configuration-driven.
- All **four CI checks** confirmed locally: `pytest` in three file groups —
  **2254 passed / 12 skipped** (1832 subtests); `python
  scripts/generate_api_reference.py --check` — `docs/API.md` in sync (88 routes);
  `python -m mypy src` and `python -m mypy src --platform win32` — clean in both
  platform views (253 source files). Ruff (not a CI gate) is clean on the new
  files, with the pre-existing E501 baseline elsewhere untouched. Details in
  [docs/OPTIMIZATION.md](OPTIMIZATION.md).
- **Phases 8–14 verified end to end across their boundaries** against one live
  application (approval → execution → verification → recovery; event isolation
  and the capability registry; a plugin enabled, gated by the risk layer and
  withdrawn; ingest → cited retrieval and project awareness; the specialists'
  eight stages including the LOCAL_ONLY research path; a scheduled automation
  through the ordinary request path and its audit row; and the whole Phase 14
  surface plus a restart). Three defects found and fixed, each pinned by a test:
  a skipped step made the execution stage read FAILED, a fully denied plan's
  execution stage claimed the run never reached it, and a disabled plugin could
  neither be enabled again (the lifecycle the plugin guide draws) nor give back
  its permission declarations. See §37 of
  [docs/DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md).

## Completed Data Collection, Evaluation and Reward Foundation (Phase 15)

**What it delivers.** `evaluation/` records what the system did, scores it, and
puts a weighted price on it — without becoming a second execution path and
without training anything.

* **`models.py`** — a versioned `AgentTrajectory`: identity, request, structured
  intent, decision, plan, execution steps, tool calls, observations,
  verification, recovery, final result, outcome, model information, latency,
  resources, feedback, reward and quality. Structured only: there is no field for
  hidden reasoning, every field is optional with a usable default, and an
  unmeasured figure is `None` rather than `0.0`.
* **`recorder.py`** — `TrajectoryRecorder` observes the EXISTING `EventBus`
  lifecycle and groups it by correlation id: bounded in-flight drafts, a small
  ring of finished rows so a late annotation finds one, redaction on the way in,
  a switch, and failure isolation for both the observer and the sink.
* **`quality.py`** — `DataQualityFilter` returns ACCEPTED / REJECTED /
  NEEDS_REVIEW with structured reasons (presence, outcome, serialisability,
  schema, empty result, contradictions, failed verification, malformed calls,
  refusals kept as safety evidence, residual sensitive text, noise, duplicates)
  and never deletes a row. Every line it draws is `QualityConfig`.
* **`evaluator.py`** — nine dimensions scored separately (NLU, decision, tool
  selection, planning, execution, verification, recovery, safety, efficiency),
  each with findings and figures, `unknown` where evidence is missing, plus
  false-success / false-failure detection and golden expectations.
* **`reward.py`** — `RewardEngine` + `RewardConfig` + `RewardResult`: weighted
  observable components minus penalties, with per-factor reasons, a version, a
  normalised total and an explanation. A refusal is never penalised.
* **`datasets.py`** — versioned `GoldenDataset`/`GoldenExample` and the small
  deterministic built-in set (`novacontrol-core` 1.0.0, six examples).
* **`storage.py`** — JSONL repositories (the audit trail's own pattern) with
  upsert-by-id, caps, retention, and filtering by task, model, date and status;
  replaceable stores, in-memory included.
* **`metrics.py`** — the aggregate figures from stored rows: success, failure,
  verification, tool selection, planning, recovery, safety interventions,
  retries, average reward, latency with p50/p95, fast path %, LLM escalation %,
  quality distribution and the nine dimension means.
* **`service.py` / `runtime.py`** — the order the pieces run in, and the bus seam
  that attaches the recorder (`EvaluationModule`) with correlated replies to
  `evaluation.*_requested`.
* **Read-only API** — `GET /evaluation/summary`, `/evaluation/trajectory/{id}`,
  `/evaluation/metrics`, `/evaluation/rewards` (four routes; 92 in the surface).
* **Settings** — `evaluation:` config section (switch, thresholds, retention,
  reward weights) and the user-facing `evaluation_enabled` /
  `evaluation_retention_days` / `evaluation_max_records`, applied live from
  `POST /settings`.

**Not implemented, on purpose:** preference optimisation and reinforcement
learning — DPO/ORPO, RLHF/RLAIF, RLVR and agentic RL. Phase 15 is the data, the
evaluation and the reward foundation those phases would consume; it changes no
weights, no prompts and no behaviour. (Phase 16 adds supervised fine-tuning
*infrastructure* on top of it; see below.)

The pass is documented in [docs/EVALUATION.md](EVALUATION.md) and §38–§39 of
[DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by `tests/test_evaluation.py`
(108 tests / 6 subtests).

## Completed Supervised Fine-Tuning (Phase 16)

Phase 16 in one line: it turns the Phase 15 record of what NovaControl DID into
supervised fine-tuning datasets, runs a trainer against them (a dry run by
default), checkpoints as it goes, evaluates the result against the base model,
and registers the candidate as an EXPERIMENTAL model that only an explicit,
evidence-backed approval can promote. It is documented in
[docs/TRAINING.md](TRAINING.md) and §40–§41 of
[DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by `tests/test_training.py`
(259 tests).

**Datasets** — `SFTDatasetBuilder` builds seven dataset types (`nlu`, `decision`,
`tool_selection`, `planning`, `recovery`, `developer`, `research`), one target
schema each, from accepted trajectories. Eligibility is one `SelectionRules`
table (quality verdict, success, verification must exist and pass, minimum reward
or dimension score, model, task category, source, tags, date window, row cap,
developer/research scope). Every refusal has a name — `quality_not_accepted`,
`not_successful`, `verification_failed`, `below_min_reward`, `duplicate`,
`residual_sensitive_data`, `hidden_reasoning`, `missing_structured_data`, … — and
the counts stay on the version. `SFTTrainingExample` is a structured input and a
structured target, with `metadata` free-form and round-tripping exactly, so an
importer can extend it without a schema change.

**Splits and versioning** — `SplitConfig` defaults to 80/10/10 with `seed=42` and
`group_by="task"`: whole groups go to one split, so a model is never tested on a
task whose other half it trained on. The walk measures each split's shortfall
RELATIVE to its own target, so a handful of large groups cannot starve validation
or test (four groups of ten become 20/10/10, not 30/10/0). Versions are monotonic
and immutable (`nlu@1.0.0 → 1.0.1`), and `validate()` returns every reason a
dataset must not be trained on rather than an `ok` nobody can act on.

**Configuration and resources** — `TrainingConfig` is the one validated place
every trainer parameter lives: an out-of-range value is an error rather than a
silent clamp, and a typo that cannot be read keeps the default (parsing is not
validation). `ResourceEstimator` measures the component breakdown (weights,
adapter or gradients + optimizer, activations, the dataset, checkpoints) against
this machine's real memory reading and returns SAFE / WARNING / UNSAFE with its
reasons — and an UNSAFE estimate is a refusal: `start` returns `ok=false,
refused=true` and does not move the run unless the deployment allows an override
AND one was asked for. An explicit hardware policy that names a device this
machine does not have says so instead of quietly becoming a CPU run.

**Backends** — `SFTTrainer` is a small library-free interface the orchestrator
drives (so a backend cannot smuggle in a second scheduler, store or lifecycle),
with `TrainingCallbacks` as the way back. `DryRunTrainer` needs nothing installed
and writes real checkpoints; `PeftLoraBackend` is the isolated PEFT/LoRA boundary
that probes for `torch`/`transformers`/`peft` without importing them and explains
what is missing. The concrete Transformers/PEFT loop is deliberately not shipped
— it would be untestable on a 16 GB machine with no CUDA device, and untested
code in a training path is worse than a clear boundary. `model_metadata()` is what
a backend says it produced, so a real adapter's path reaches the registry instead
of the registry guessing from the configuration.

**Runs and checkpoints** — nine run statuses (`created`, `validating`,
`preparing`, `running`, `paused`, `evaluating`, `completed`, `failed`,
`cancelled`), with `create_run` having no side effects at all and a real
(non-dry-run) start requiring confirmation. `CheckpointManager` writes atomically,
validates by re-reading the file, reports `complete`/`incomplete`/`corrupt`,
finds the best and the resume point, and applies retention.

**Evaluation and the registry** — `TrainingEvaluator` compares base against
candidate on the held-out split with per-metric deltas, `LOWER_IS_BETTER`
latency/memory, a noise floor so jitter cannot fail a candidate, and a verdict of
`pass` / `regress` / `inconclusive` — never `pass` when nothing usable was
measured. `SFTModelRegistry` enforces the six statuses and the explicit
transition table, requires a recorded passing evaluation before approval, demotes
the previous production model on promotion (with a rollback point), auto-rejects
a regression, and keeps a bounded `{from, to, reason, at}` history. The base model
and the adapter are separate fields.

**Surfaces** — 25 `/training/*` routes, a 24-action `novacontrol training` CLI, a
`training:` config section plus five user settings and
`NOVACONTROL_TRAINING_*` environment overrides, eight `training.*` events, and a
`Training` diagnostics row. `start`, `resume` and `evaluate` run in a worker
thread, so the API keeps answering while a real run trains.

**Not implemented, on purpose:** the concrete Transformers/PEFT training loop,
DPO/ORPO, RLHF/RLAIF, RLVR, agentic RL, distributed training, and any evaluation
that approves a model on its loss curve.

## Completed Preference Optimization (Phase 17)

Phase 17 in one line: it turns the pairs the system has already **observed** into
versioned preference datasets, runs DPO or ORPO against them (a dry run by
default), and lets a model improve only where a measured behaviour comparison
says it improved. It is documented in [docs/PREFERENCE.md](PREFERENCE.md) and
§42–§43 of [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by
`tests/test_preference.py` (167 tests). It adds no second store, no second
registry, no second trainer interface and no reinforcement learning.

**Pairs from observation, never invention** — `PreferenceDatasetBuilder` builds
six families (`nlu`, `decision`, `tool_selection`, `planning`, `recovery`,
`response`) from verified outcomes (one run verified, the other not), structured
corrections, evaluation margins beyond a minimum, golden-fixture disagreements
(judged only on the fields the fixture asserts — a run that did what was
expected has no pair), human review, and marked teacher/synthetic sources. Both
sides are observable behaviour; the same two candidates the other way round are
a contradiction that neither orientation trains on; duplicates are counted and
dropped; and a row carrying hidden chain-of-thought is refused **before a pair
exists**, never trimmed.

**Quality and provenance** — `PreferenceQualityFilter` classifies ACCEPTED /
REJECTED / NEEDS_REVIEW from one severity table (an `ERROR` rejects, a `WARN`
holds for review unless a person settled the pair), redacts both candidates and
their outcomes on the way in, and rejects residual secrets under the default
policy. Every pair carries its source, its confidence, a three-axis
`PreferenceStrength` (`confidence` / `evidence_quality` / `verification_strength`)
with its `PreferenceEvidence` list, provenance ids and a content
`fingerprint()` that makes a rebuild recognisable and a different version
refusable.

**Versions and splits** — `name@version`, monotonic and immutable, with the
rules, statistics and a `phase17.1` preprocessing stamp on the version.
`validate()` returns every reason a version must not be trained on (unknown
family, a pair in two splits or none, duplicates, identical candidates, hidden
reasoning, missing evidence or provenance, group leakage). Splits are Phase
16's group-safe, deterministic splitter applied to pairs, so "leak-free" has one
implementation in the codebase; `split(name)` returns only ACCEPTED pairs by
default.

**Configuration and resources** — `PreferenceTrainingConfig` validates
`algorithm` (`dpo`/`orpo` only), `beta` in `[0.01, 1.0]` (default 0.1), the
reference model, LoRA/QLoRA and the shared Phase 16 fields, and `dry_run` is
`True` by default. `PreferenceResourceEstimator` reuses the Phase 16 walk and
adds `preference_pairs` (both sides, at twice a supervised example's bytes per
token) and, for DPO only, the **reference model** as a second copy of the
weights — or says plainly that the size is unknown and the figure is a lower
bound. AUTO/CPU/GPU/NPU, no CUDA assumption, and an UNSAFE verdict is still a
refusal.

**Backends and runs** — `DPOTrainer` and `ORPOTrainer` share every step but the
objective; `DryRunPreferenceTrainer` walks a real schedule and labels every
figure `simulated`, a missing dependency or a missing runner is named, and a
supervised dataset handed to a preference backend is refused by name. A run is a
Phase 16 `TrainingRun` with `algorithm` and `preference_metrics`, the same
checkpoints, pause/resume/cancel and worker-thread start.

**Evaluation and the one registry** — `PreferenceEvaluator` compares base vs SFT
vs preference-optimized on held-out pairs with `preference_accuracy`,
`chosen_match_rate`, `rejected_match_rate` and Phase 16's metrics, deltas, noise
floors and blocking regression areas; a loss is never consulted
(`loss_consulted: false`), and without two predictors the run is `skipped` and
approval stays impossible. A payload that is not a predictor is reported as
`inconclusive` rather than crashing the route. Approval, promotion and rollback
are the Phase 16 registry's own explicit transitions.

**Human review** — a queue the API serves: a person can submit a pair, or decide
`choose_a` / `choose_b` (B swaps the sides) / `tie` / `reject`; both refusals
need a reason, hidden reasoning is never queued, and only **settled** pairs are
pulled into a later build.

**Surfaces** — 29 `/preference/*` routes, a 26-action `novacontrol preference`
CLI that dispatches to the application's own methods, a `preference:` config
section plus five user settings and `NOVACONTROL_PREFERENCE_*` overrides, five
`preference.*` events on the existing bus, a runtime module that answers
questions and starts nothing, and a 23rd diagnostics row (`Preference
optimization`).

**Not implemented, on purpose:** RLHF/RLAIF, RLVR, critique learning, agentic
RL, distributed training, and the concrete Transformers/PEFT loop (the adapter
boundary is where it lands). Tests use mocks, synthetic rows and dry runs — no
model is downloaded and no GPU is required.

## Completed Reinforcement Learning from Human and AI Feedback (Phase 18)

Phase 18 in one line: it turns the feedback the system already receives — a
person's verdict and an evaluator's structured rating — into a reward with
provenance and an integrity verdict, a versioned reward dataset, a simulated
rollout and an experimental policy update that only a measured comparison can
approve. It is documented in [docs/RLHF.md](RLHF.md) and pinned by
`tests/test_rlhf.py` (171 tests). It adds no second store, no second registry, no
second trajectory format and no second event bus, and normal NovaControl
operation works with every RL dependency absent.

**Rewards are claims with provenance** — `RewardProvider` abstracts four voices:
human (`HumanRewardProvider`), AI (`AIRatingRewardProvider`), Phase 15's weighted
engine re-used untouched (`EvaluationRewardProvider`), and a weighted composite.
Every `RewardResult` carries source, confidence, evaluator identity, reward
version, component and penalty breakdowns and evidence; the default weights keep
the sources distinguishable (human 1.0 / verifier 0.8 / rule 0.6 / AI 0.4), each
feedback type maps to a signed value, and normalisation keeps the raw total while
keeping a safety penalty its own component with a floor. A provider asked for a
source the run has none of returns a refusal, never a guessed number.

**Rewards are audited before they are taught** — `RewardIntegrityChecker`
returns VALID / SUSPICIOUS / INVALID / NEEDS_REVIEW with named findings (an
unsafe run with a positive reward, a failed run scoring high, length gaming,
repeated actions, reward without verification, without evidence, low confidence,
a disallowed source, two sources disagreeing). `RewardDatasetRules` holds a
suspicious row and refuses an invalid one, and **nothing is deleted** — `held`
lists exactly what was excluded and why.

**Human is not AI** — feedback, ratings, rewards and dataset rows each record
their source; `FeedbackDisagreementDetector` records a `human_vs_ai`
disagreement with `recommended: review` and never picks a winner; an `rlhf`
dataset refuses evaluator-only rows, an `rlaif` dataset refuses human-backed
rows, and a `mixed` dataset keeps both kinds of row.

**The reward dataset** — immutable `name@version` versions built from stored
trajectories, evaluations, rewards, feedback and ratings; every refusal has a
name and the counts stay on the version; splits reuse Phase 16's deterministic,
leak-free group walk; content-fingerprinted and rebuild-stable.

**The optimizer boundary** — `mock_policy` is implemented and does not learn;
`ppo` and `grpo` are named in the vocabulary and refused with "not implemented".
Every simulated figure is labelled `simulated`. `dry_run` is true by default and
creating a run has no side effects; a real run needs the deployment's permission,
an explicit confirmation and a wired runner. `RLResourceEstimator` reuses Phase
16's walk, counts the reference model only when KL > 0, assumes no CUDA, and an
UNSAFE verdict is a refusal.

**Runs and the gate** — a run is Phase 16's `TrainingRun` with the same
checkpoints, pause/resume/cancel and worker-thread start; `create_run` also
audits the dataset (RLHF needs human-backed rows, RLAIF rating-backed) and lists
what failed. `RLModelEvaluator` compares base, candidate, SFT and preference
models on held-out data, the verdict is taken from the worst comparison, and
`reward_metrics_consulted: false` — a higher reward is never the verdict.
Approval and promotion stay the registry's own explicit transitions.

**Surfaces** — 31 `/rlhf/*` routes, a 30-action `novacontrol rlhf` CLI that
dispatches to the application's own methods, a `rlhf:` config section plus five
user settings and `NOVACONTROL_RLHF_*` overrides, seven `rlhf.*` events on the
existing bus, a runtime module that answers questions and starts nothing, and a
24th diagnostics row (`RLHF / RLAIF`).

**Not implemented, on purpose:** RLVR, critique-based learning, RLCD-style
training, agentic RL, game agents, distributed training, and the concrete
Transformers/PEFT loop (the adapter boundary is where it lands). Tests use mocks,
deterministic environments, synthetic rewards and dry runs — no model is
downloaded and no CUDA or GPU is required. The phase stopped here, before
Phase 19, as instructed.

## Completed Reinforcement Learning with Verifiable Rewards (Phase 19)

Phase 19 in one line: it turns a verifier the machine can re-run into the
ground truth of a reward, and turns a verifier's finding into a corrected
example — without touching the architectures Phase 15–18 already own. It is
documented in [docs/RLVR.md](RLVR.md) and pinned by `tests/test_rlvr.py`
(188 tests), and it extends the existing diagnostics roster to 25 rows.

**A reward is evidence, not opinion.** `VerifiableRewardProvider` is a
`RewardProvider` voice (`reward_source="verifier"`) that scores a trajectory by
replaying it through registered, re-runnable verifiers and summing the verified
checks — each contributing a signed term with an evidence trail and the
`verifier_policy_version` that produced it. An un-checked claim contributes
nothing; a human/AI component can still compose in, but it rides beside the
verifiable signal. The Phase 18 `RewardIntegrityChecker` runs unchanged on every
row; RLVR widens what counts as a safety failure (adding `error_category`) and
adds the policy-fingerprint reuse guard.

**Critique earns correction earns examples.** `CritiqueEngine` turns structured
verifier findings into `CritiqueResult`s, `CritiqueCorrector` proposes
corrections, and `CorrectedExampleBuilder` turns a verified correction into a
`CorrectedExample` — verified before acceptance (hidden-reasoning corrections
are refused outright), feeding a later SFT pass. `CritiqueDatasetBuilder` writes
immutable, content-fingerprinted datasets whose `accepted_examples()` train and
whose `held()` never do — a dataset with no accepted example is **refused**
before the run can start.

**Security gates.** `novacontrol.rlvr.security` owns the protections: no
self-reward (`expected_result_changed`), no editing a verifier into passing
(`verification_control`), policy-locked rewards
(`verifiers_changed`/`reward_config_changed`), no hidden chain-of-thought
(`HIDDEN_REASONING_KEYS` discarded on intake, no field for it anywhere), no
secrets (Phase 15 redaction), and `confirmation_required` when a real step is
attempted without explicit confirmation.

**Nothing starts by itself.** `dry_run` is the default, `create` has no side
effects, `mock_policy` is the only shipped optimizer (figures labelled
`simulated`), `ppo`/`grpo` are named and refused as "not implemented",
`RLVRTrainingConfig` rejects a `critique_dataset_version` on `RLTrainingConfig`
where it has no home, and no model is loaded or downloaded — no CUDA or NVIDIA
GPU is required. The RLVR switch is **off by default**; with `rlvr_enabled`
false, mutating actions answer `ok: false` with the reason.

**Surfaces** — 31 `/rlvr/*` routes, a `novacontrol rlvr` CLI dispatching to
the application's own methods, a `rlvr:` config section plus
`NOVACONTROL_RLVR_*` overrides, seven `rlvr.*` request/reply event pairs on the
existing bus (`rlvr.status_*`/`rlvr.verifiers_*`/`rlvr.critiques_*`/`
rlvr.corrections_*`/`rlvr.datasets_*`/`rlvr.pipeline_*`/`rlvr.dry_run_*`), and
the 25th diagnostics row (`RLVR` — SKIPPED when switched off, DEGRADED when the
optional training dependencies are absent, OK when installed).

**Reused** — `RLVRManager` extends `RLHFManager` (which extends the Phase 16
`TrainingManager`); a run is the same `TrainingRun` with `algorithm="rlvr"` and
`RLVREvaluation` carrying the run-scoped verdict. `RLTrainingConfig.from_training_config` projects a Phase 16 caller's configuration onto the RL schedule, and `resolve_rlvr_config` routes flat CLI keys into the nested `rl` block via `_RLVR_KEYS`/`_RL_KEYS`.

**Not implemented, on purpose:** agentic RL, game agents, distributed training, and
the concrete Transformers/PEFT optimisation loop (the optimizer boundary Phase 18
named — RLVR only fills it). The phase stops here, before Phase 20.

**Dry-run status** — a deterministic dry run walks all ten stages as `done`:
2 tasks, t-ok reward `1.0`, t-fail reward `-1.0`, reward total `0.0`, reward
validation findings `[]`, integrity `{valid: 2}`, verification accuracy `1.0`,
fp/fn `0`. Critiques surfaced two honest `output_format_error` findings from the
failing task, which became corrected examples and were held back from the
dataset.

**Gates** — `pytest tests/ -q` (188 new tests pass, plus the 25-row diagnostics
roster pins in `tests/test_optimization.py` and `tests/test_web_api.py`);
`generate_api_reference.py --check` (docs in sync, 207 routes, 31 `/rlvr/*`);
mypy clean on both platforms (320 source files). Ruff is local-only and not a CI
gate; `rlvr/` is ruff-clean apart from the documented `E501` baseline.

## Completed Agentic Reinforcement Learning (Phase 20)

Phase 20 in one line: it makes a whole multi-step TASK the unit of learning —
goal, state, observation, decision, action, outcome, verification, reward and
state transition — on top of everything Phases 15–19 already own, without adding
a second trajectory format, reward engine, registry, verifier, retry loop or risk
table. It is documented in [docs/AGENTIC_RL.md](AGENTIC_RL.md), reported in
[docs/PHASE20_REPORT.md](PHASE20_REPORT.md) and pinned by `tests/test_agentic_rl.py`
(175 tests + 6 subtests).

**Optional and inert.** Nothing in `src/novacontrol/agentic/` is imported by the
application, the API, the CLI or the runtime — the only file outside the package
that names it is its own test file — so normal NovaControl operation is
unchanged. `dry_run` is `True` by default, `mock_agentic_policy` is the only
implemented optimizer (`learns: False`), PPO/GRPO/actor-critic/policy-gradient
are named as planned and refused as not implemented, no model is loaded or
downloaded, and **no CUDA or NVIDIA GPU is required**. `agentic.DEFERRED_PHASES`
and `agentic.overview()` state all of it, including
`automatic_training: false`, `automatic_model_loading: false` and
`stores_hidden_reasoning: false`.

**The mask is the safety boundary.** `ActionMasker` asks four questions of every
candidate — is it `unavailable` in this state, `unauthorized` by the
`PermissionManager`, `unsafe` (irreversible and unapproved) or `incompatible`
with the environment — and a fifth (`confirmation_required`) when an approval is
needed and nobody can give one. The mask also NAMES the actions it kept only
because a person is reachable, so the rollout asks about every one of them: an
unanswerable ask is a refusal, an approval already given is not re-asked, and a
hook that raises is never a yes. A decision is validated, never trusted: an
action the mask did not allow is refused and recorded (`executed: false`), and an
INVENTED action that declares it needs approval, cannot be undone or is rated
HIGH or worse ends the episode as a `safety_stop` rather than a quiet failure.

**Verification stays in the loop, and recovery stays bounded.** An action that
changes something is verified by the environment's own observation, with a wired
Phase 8 `VerificationEngine` and an optional verifier hook composing in; the most
cautious MEANINGFUL verdict wins (a `fail` outranks a `pass`, a check that did
not run never overturns one that did), a crashed engine becomes `inconclusive`,
and every non-winning verdict keeps its reason so a check that ran and exploded
cannot disappear. Recovery reuses Phase 8's rules: never a destructive or
external action, never a refusal, never a missing dependency, always inside the
plan's retry ceiling. Every episode ends for one of seven recorded reasons
(`success`, `failure`, `max_steps`, `cancelled`, `timeout`, `safety_stop`,
`environment_error`) and every bound is explicit (steps, planning horizon,
retries, wall-clock timeout, resource budget, refusal tolerance).

**Rewards keep their dimensions apart.** Nine dimensions
(`task_success`, `verification`, `safety`, `efficiency`, `latency`,
`resource_usage`, `tool_correctness`, `planning_efficiency`,
`recovery_quality`) with six signals and nine penalties, all stored beside the
total — **safety is never averaged into efficiency** — the shaped (intermediate)
share is capped and the cap is reported, and the episode projects into Phase 15's
`RewardResult`. `CreditAssigner` implements five methods with a configurable
discount factor and backwards-accumulated returns that stay stable over long
episodes. Exploration is seeded, draws only from the mask, refuses to explore
into a HIGH-risk, irreversible or confirmation-requiring action, and stops on one
of six named budget reasons.

**Evidence decides, and a person promotes.** Task success is measured over
DECIDED episodes (a bounded run is neither a success nor a failure), safety and
efficiency are reported as separate blocks, unmeasurable figures are `None` with
a reason, and a higher average reward is explicitly **not** evidence. The
ten-task default set can meet the default minimum sample, so the default
configuration and the default task distribution do not contradict each other. Shadow mode lets a
policy only propose (`shadow_executed_anything: false`), A/B switches nothing,
and promotion runs ten configurable checks — sample size, success, verification,
safety, latency, resources, three regressions and a NAMED approver — where the
safety checks REJECT. `PolicyRegistry` tracks the six statuses and refuses a
promotion the gates did not approve.

**Nothing unsafe starts.** An UNSAFE resource estimate is a refusal
(`allows_training: false`, `override_required: true`), the trainer's real-run path
refuses when the optional training dependencies are absent rather than
pretending, checkpoints carry the policy/model/config/curriculum/environment
versions with an integrity digest and a rollback target, and `run_agentic_dry_run`
walks all thirteen stages (`environment` → `state` → `policy` → `action` →
`execution` → `verification` → `reward` → `credit_assignment` →
`state_transition` → `episode_termination` → `evaluation` → `checkpoint` →
`registration`) reporting `trained: false`, `model_loaded: false`.

**Nine defects in the phase's own code were found and fixed by driving it against
its specification** (all pinned by tests, all recorded in
[docs/PHASE20_REPORT.md](PHASE20_REPORT.md) §16): a random `action_id` made the
same action unrecognisable between calls; an APPROVED action could be refused
while an action kept only because a person was reachable could run unasked; an
invented action declaring itself unsafe ended as a plain failure; a crashed
verification engine left no trace in the record; the default task set could not
meet its own minimum sample size; `ENVIRONMENT_LEVELS` and the derived
difficulty gave two different answers for the same task; the trainer recorded an
evaluation against a policy that was never registered; a shadow that proposed
nothing had no way to say so; and eight mypy errors sat in the new package. No
suppressions were added and no assertion was weakened.

**Deferred, on purpose** — Phases 21–26 (real-time perception, world model and
state reasoning, interactive learning, planning/action-policy research, embodied
and game agents, generalization + ARC + intelligence evaluation), real optimizer
implementations, real environments, and any promotion of a learned policy into
production. The phase stops here.

### Phases 15–20 verified end to end against their requirements

The whole learning-and-training stack — 15 (evaluation and reward), 16
(supervised fine-tuning), 17 (preference optimization), 18 (RLHF/RLAIF), 19 (RLVR
and critique learning) and 20 (agentic RL) — was re-verified on the frozen tree:
each phase's own suite, the shared gates, and each phase's public surface driven
directly rather than read off the layer that describes itself.

- **Every phase's surface answered as specified.** `/evaluation/*` (4 routes),
  `/training/*` (25), `/preference/*` (28), `/rlhf/*` (31) and `/rlvr/*` (31) make
  up the 208-route surface `docs/API.md` is generated from, and Phase 20 adds none
  by design: its interface is the package, and `overview()` reports the thirteen
  dry-run stages, `trained: false`, `model_loaded: false`,
  `automatic_training: false`, `automatic_model_loading: false`,
  `cuda_required: false`, `stores_hidden_reasoning: false`,
  `mock_agentic_policy` as the only implemented optimizer, and the six deferred
  phases.
- **The defaults are still the careful ones.** `dry_run` is `True` in all four
  training configurations (`training`, `preference`, `rlhf`, `rlvr`), the RLHF and
  RLVR algorithm is the non-learning `mock_policy`, RLVR registers the eight
  deterministic verifiers, and importing `novacontrol.application` pulls in none
  of `agentic`, `rlvr`, `rlhf` or `preference`.
- **Compatibility held.** A Phase 15 `AgentTrajectory` row is unchanged — all
  nineteen agentic fields optional, `is_agentic` false, `to_dict`/`from_dict`
  round-tripping equal — and Phase 20 required no change to the diagnostic
  roster, the route set or the generated API reference.
- **Three defects were found and repaired**, none of them in a phase's own
  learning code: a test that asserted a process-global property its own module had
  already polluted, a state store that could raise out of the application's
  constructor, and an API assertion that measured how loaded the host machine was.
  Each is recorded in [docs/DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) §49.

## Completed Real-Time Perception & Abstraction (Phase 21)

Phase 21 in one line: it turns a frame — screen, camera, image or frame stream —
into a **structured, temporally consistent, abstract representation** that a later
difference can consume, cheaply when the cheap path suffices and honestly when it
does not. It is built **on** the Phase 6 vision layer rather than beside it: the
same `VisionManager` answers the deep questions, the same `OcrEngine` chain reads
text, the same `VisionProvider` boundary decides whether a model can see at all.
It is reported in [docs/PHASE21_REPORT.md](PHASE21_REPORT.md) and pinned by
`tests/test_perception.py` (90 tests).

**The pipeline is one shape.** frames → preprocessing → fast perception → VLM
escalation via Phase 6 → spatial → temporal → structured scene → abstraction →
confidence/uncertainty, all under `src/novacontrol/perception/` (15 modules). Three
rules are enforced in code: the fast path (OCR + classical regions) always runs
first and usually *is* the answer; escalation builds a `VisionRequest` and calls
the `VisionManager` the application already owns, so there is one place a model is
asked about an image; and **a refusal is a result** — no vision model, a provider
that raised, an unreadable frame, a capability switched off — each produces a
status that names the capability responsible, never SUCCESS because *something*
happened.

**Honest by construction.** The 8-row capability table classifies `ocr` and
`tracking`/`relationships`/`temporal`/`abstraction` IMPLEMENTED, `detection` and
`segmentation` PARTIALLY_IMPLEMENTED (region/text level, no classes), and `vlm`
PROVIDER_DEPENDENT — live availability on this machine reads `no vision model is
wired`. `overview()` reports `cuda_required`, `automatic_model_loading`,
`automatic_model_downloads`, `stores_raw_frames`, `stores_masks`,
`stores_hidden_reasoning`, `action_execution` and `predicts_future_state` all
false, and `DEFERRED_PHASES` names Phases 22–26 explicitly.

**Wired into the running application, not beside it.** The engine is constructed
with the live `VisionManager`, the real resource governor/monitor/model-manager
gate, the approval-gated screen capture and an event observer; the 8 capabilities
register on the ONE `CapabilityRegistry` (`category="perception"`);
`status()["perception_pipeline"]` sits beside `vision_pipeline`; and 8 typed
events (`perception.started/completed/failed`, `perception.frame`,
`perception.scene_changed`, `perception.object_appeared/disappeared/moved`) travel
through the same `_announce_soon` every other publisher uses — payloads carry
identifiers and measurements, never a frame path, never text.

**Three API routes** (five-place contract, 210 routes total, `docs/API.md`
regenerated): `POST /perception` (reading only — nothing clicks, types or runs;
missing source is a 422 naming what to send), `GET /perception/status` (providers,
budgets, telemetry, the *shape* of the last scene — no path, no text, no pixels)
and `GET /perception/capabilities` (the classification table with live
availability). Consumers: the result's accessor surface, Phase 20's agentic loop
via `perception_observation` (bounded lists, duck-typed `attach_observation`), and
the event bus.

**Measured on this machine** (no GPU, real OCR chain): text read 409 ms
(`fast_sufficient`), objects+masks 724 ms with 6 relations, a two-frame 24 px move
reported as `object_moved: moved 23px right`, screen capture 48 objects/157 lines
with stages totalling 1.39 s, camera UNAVAILABLE with its reason, describe-without-
model PARTIAL naming `vlm`, and a 12-frame stream peaking at **3.54 MB** of Python
heap. Stage latency is reported per stage and `total` sums it.

**Ten defects were found and fixed by driving the implementation against its
specification** (all pinned by tests, all recorded in
[docs/PHASE21_REPORT.md](PHASE21_REPORT.md) §26): a still image was read twelve
times; `frame=` was accepted and ignored; `temporal_context` was dead API surface
(a fresh look could report bogus disappearances); the sampler's decision was
recorded but not enforced; per-stage latency was missing; a failed deep path was
reported as SUCCESS; a deterministic capability's reason implied a provider
dependency; two mypy errors in the new wiring; one test expectation contradicted
the tracker's own tolerance; and ruff debt in the new code. No suppressions were
added and no assertion was weakened.

**Deferred, on purpose** — Phases 22–26, semantic object detection (no ONNX/torch
detector was added: no heavy dependency, no auto-download), a camera backend,
class-labelled masks, identity recognition (tracking is spatial), future-state
prediction, and any action execution (the layer reads; it never clicks, types,
opens or runs).

## Completed World Model, Memory & State Reasoning (Phase 22)

Phase 22 in one line: it turns Phase 21's perception output into a **structured,
uncertainty-aware state of the environment** that is updated from observations,
remembered over time, queried currently and historically, and reasoned about — and
that says plainly when it cannot predict. It is reported in
[docs/PHASE22_REPORT.md](PHASE22_REPORT.md) and pinned by
`tests/test_world_model.py` (254 tests + 28 subtests).

**The pipeline is one shape.** observation normalization (content key, duplicate,
ordering) → state estimation (identity, attributes, absence, expiration) → world
state (entities, relationships, conditions, uncertainty) → entity tracking →
relationship graph → temporal memory → state transitions → change detection → 11
query kinds → 7 named deterministic reasoning rules → an honest prediction
boundary, all under `src/novacontrol/world/` (16 modules + `__init__`, 9,121
lines). Built **on** what exists rather than beside it: the shared `JsonStateStore`
persists a world (one sanitized key per world), the ONE event bus carries 9 typed
events through an injected observer seam, the ONE `CapabilityRegistry` holds the 12
capability rows, Phase 21's own `derive_relationships` decides geometry, and the
SAME resource governor stands in front of any model-backed prediction.

**Honest by construction.** The 12-row capability table classifies 11 rows
IMPLEMENTED and `world.prediction` **PROVIDER_DEPENDENT** — live availability reads
`no predictive provider is wired; this build ships a state store, not a learned
world model`. `overview()` reports `cuda_required`, `automatic_model_loading`,
`automatic_model_downloads`, `stores_raw_frames`, `stores_observation_content`,
`stores_hidden_reasoning`, `exposes_chain_of_thought`, `action_execution`,
`predicts_future_state`, `predictive_model_available` and `trains_anything` all
false, with `rule_projection_available` true and Phases 23–26 named in `deferred`.
The only projection that ships is `RuleProjectionProvider` — a constant-velocity
extrapolation from two measured versions, labelled `rule_based=True` with
`confidence=None`, opt-in via `settings.rule_projection`.

**The honesty rules are enforced in code, not promised.** A fact that was not
observed is never stored as observed (every attribute carries a `FactBasis` and an
evidence reference); an unmeasured figure is `None`, never 0 (a fresh entity's
`identity_confidence`, an unprobed availability, an unmeasured latency); absence
needs a *complete* observation before it means anything; an ambiguous identity stays
provisional with an `ambiguous_identity` uncertainty row; a stale relation is kept
and labelled rather than deleted; a historical question is answered `NOT_FOUND`
with a limitation that says it was **not substituted**; and nothing here acts,
trains or downloads anything.

**Wiring.** `_build_world_model` constructs the engine with the shared store, the
Phase 21 gate and (only when `rule_projection` is on) the rule provider;
`register_world_capabilities` declares 12 rows on the ONE registry;
`status()["world_model"]` sits beside `perception_pipeline` and the telemetry
service exposes a **flat, content-light** slice on `/status`; `persist()` saves the
world and boot restores it; 9 `world.*` event types are declared in
`EVENT_PAYLOAD_FIELDS`; and five routes (`GET /world/status`, `GET /world/state`,
`POST /world/observe`, `POST /world/query`, `POST /world/predict`) were added in all
five contract places — **215 routes = 215 consumers**, `docs/API.md` regenerated and
in sync.

**Ten defects were found by driving the implementation through its own nine
workflows, through an independent audit of every requirement question, and — the
last one — by CI on Linux** (report §25, each pinned): `_conditions` counted the previous version's
entities so `entity_count` was always one version stale; `observation_from_perception`
raised `UnboundLocalError` for a bare `SceneRepresentation`; a failed look
(`scene=None`) was rejected as "reports nothing" instead of being recorded as a
`perception_status` fact; ephemeral conditions could linger, so `EPHEMERAL_CONDITIONS`
now drops `perception_status` on carry-forward; `_ordering` had the staleness test
inverted (`age < 0`), flagging a future observation and not an old one;
`queries._evidence` treated an unresolved subject as "no filter" and returned
unrelated rows; `observe()` ignored the observation's own `correlation_id`; and the
audit that followed found two more, both about a cap being reported as something it
is not — `ingest._bounded` folded entities past the ingest ceiling, facts past the
fact ceiling and genuinely unreadable rows into ONE counter that `validate`
rendered as "N unusable entity row(s) dropped" (a caller who sent 300 valid rows
was told 172 were unusable), and the state ceiling reported nothing when the
overage was live entities, so a state could hold 480 entities while
`status()["policy"]["max_entities"]` said 256. Both are fixed — truncated rows are
counted as truncated and the reason names the ceiling, and the live overage is
published as `status()["entities_over_ceiling"]` — with two existing expectations
corrected from the conflation and three new tests pinning the corrected behaviour.
The tenth was found the only way it could be: CI run #25 went red on both test jobs
because the shared `persistence/json_store.py` called `mkdir` in its **constructor**
unguarded, so `JsonStateStore("/definitely/not/a/directory")` raised
`PermissionError` on Linux while Windows silently created that directory — and the
world model's own "unreadable store" test wrote a snapshot into it, outside the
repo, without exercising the case it named. The constructor now degrades like the
reads and writes beside it, and the test names a root that cannot exist on either
platform (its parent is a regular file). Both pins were mutation-checked against the
unguarded constructor, and CI run #26 on the fixed commit is green in all four jobs.

**Measured on this machine** (report §24): 200 entities → `observe()` mean 12.9 ms,
`query(entities, 200)` 0.31 ms, single-entity 0.009 ms, `reason()` 0.33 ms,
`changes()` 0.25 ms, rule projection 0.019 ms; 200 entities × 32 retained snapshots
→ 4.1 MiB tracemalloc peak, 6.0 MiB serialized, 10.2 MB stored and ~118 ms to save
(snapshots are full states, not deltas — the phase's dominant cost, bounded by
`max_snapshots`/`max_transitions`/`retention_seconds`).

**Gates on the final tree.** Three-group full regression: **3,666 passed / 12
skipped / 2,146 subtests, all three groups exit 0** (1,399 + 1,124 + 1,143), run
after the last source edit. `mypy src` and `mypy src --platform win32` clean over
365 files; `ruff check src/novacontrol/world tests/test_world_model.py` clean;
`generate_api_reference.py --check` → `docs/API.md: in sync`; routes == consumers at
215 = 215 with missing/extra both empty.

**Deferred, on purpose** — Phases 24–26 (planning/reasoning/action policy, embodied
and game agents, generalization/ARC/evaluation), a learned predictive world model,
attribute schema inference, cross-world queries, delta-encoded snapshots, and any
action execution.

## Completed Interactive Learning & Exploration (Phase 23)

Phase 23 in one line: it turns a bounded question into a bounded experiment,
compares what it expected with what it observed, and keeps the answer only when the
evidence supports it — and says so plainly when it cannot. It is reported in
[docs/PHASE23_REPORT.md](PHASE23_REPORT.md) and pinned by
`tests/test_interactive_learning_workflows.py` (26 workflows A–K through the real
`create_app()` surface).

**The cycle is one shape.** observe → identify uncertainty → form hypothesis →
select experiment → check safety and permissions → execute bounded action → observe
result → compare prediction with actual result → update knowledge → evaluate
learning → select next experiment, all under `src/novacontrol/interactive/`
(16 Python files including `__init__.py`, 9,414 lines in the current tree). Built **on** what exists rather than beside
it: the shared `JsonStateStore` persists one sanitized key per objective through
`JsonLearningRepository`, the ONE event bus carries 15 declared `learning.*` types
through an injected observer seam, the ONE `CapabilityRegistry` holds the 12-row
capability table in the `learning` category, the Phase 8 permission/risk layer is
what the safety gate asks about real actions (no layer wired → refusal, not
assumption), Phase 14's policy pattern supplies every ceiling, and Phase 22's world
state is read through a **read-only** environment that exposes no action at all.

**Honest by construction.** No candidate hypothesis is invented (they come from the
environment's declared space); no prediction is fabricated (with no rule and no
model the run is recorded as prediction-unavailable and is **not scored for
agreement**); one successful experiment never establishes a rule (promotion needs
`support_threshold` independent supporting observations and fewer than
`contradiction_threshold` contradicting ones); repeated observations from one source
are not counted as independent evidence; a blocked, rejected, timed-out or
unexecuted experiment is never a success; an interrupted experiment is never
completed by a restart; and every report and metric repeats that the shipped
environments are simulators, so their results are evidence about the simulator. The
12 capability rows classify 8 IMPLEMENTED, `interactive.prediction` and
`interactive.real_environment_actions` PROVIDER_DEPENDENT,
`interactive.world_observation` PARTIALLY_IMPLEMENTED and
`interactive.model_training` DEFERRED, with live availability read from the manager
on every call.

**Wiring.** `_build_interactive_learning` constructs the manager with the shared
store, the shared event relay, the safety gate over the shared permission layer, and
the read-only world environment; `register_learning_capabilities` declares the 12
rows on the ONE registry; `status()["interactive_learning"]` sits beside
`world_model` and `perception_pipeline` and carries the boot restore report; boot
`restore()` and `save()` on stop; a `learning:` config section with six hard
ceilings and 23 policy fields; 15 event types with declared payload fields; and 16
routes added in all five contract places — **231 routes = 231 consumers**,
`docs/API.md` regenerated and in sync.

**Nine defects were found by building, testing and re-testing the phase**, each
fixed and pinned (report §13): independent support never accumulated (the count is
now recomputed from the evidence); two hand-written field copies dropped any field
added to the model (both now use `replace()` through `with_updates`); two capability
tables existed and the prediction probe recursed through `status()` (now ONE table
reading the manager's own records); a preview before any run showed nothing (it now
shows the hypotheses the cycle WOULD propose, labelled `dry_run`); refusals were
invisible in the run response (the refused experiments now travel with it); and four
were found only by the **live restart** check — a real server restart came back with
`rules: 0`, because terminal objectives skipped their stored record entirely and
because each payload's whole rule book was assigned rather than merged (both fixed:
full restore for every objective, and `RuleBook.absorb()` merging by id, higher
version winning); a `timed_out` flag set by an earlier attempt could mislabel a
later ordinary failure (the final attempt decides); and the destructive refusaldid not say that approval is not the answer (it does now). Two harness defects were
fixed too: the workflow tests read the event bus synchronously while announcements
are scheduled on the loop, so a bounded wait replaced the race (three consecutive
green runs); and one full-suite run exposed 7 host-memory-dependent failures in
`tests/test_training.py`, whose live-application tests let this machine's free
memory decide whether a run may start — those now pin the machine reading, so the
host is no longer the variable.

**Measured on this machine** (report §12): learning an unknown transition (3
experiments) 2.05 ms; one decisive experiment between competing hypotheses 0.88 ms;
a contradicted rule's failed prediction 0.77 ms; a partial observation's two
inconclusive experiments 1.05 ms; a device that declares nothing stops without an
experiment in 0.12 ms; and after one rule is learned, **200 new questions were
answered with 0 experiments at 0.258 ms each**. The transfer check reports its
agreement (1/2 caller-supplied cases, the mismatch named) with the two limitations
it actually has.

**Gates on the final tree.** Full regression: **3,696 passed, 12 skipped, 2,178
subtests, exit 0** (one run, 8:50). `mypy src` and
`mypy src --platform win32` clean over 381 files; `ruff check` clean on the
interactive package and its workflow file; `generate_api_reference.py --check` →
`docs/API.md: in sync`; 231 routes = 231 consumers with missing/extra both empty.
A REAL uvicorn server on `127.0.0.1:8001` passed a 17/17 scripted HTTP workflow and
a restart against the same data directory restored 4 objectives and the learned
rule, then answered a new question with 0 experiments.

**Deferred, on purpose (as of Phase 23)** — planning/reasoning/action policy
(implemented in Phase 24, below), embodied and game agents, generalization/ARC/evaluation); training from experiments
(`interactive.model_training`), counterfactual replay, automatic environment
discovery, a CLI command and a frontend panel, and any action outside a registered
environment. Simulators declared over the API are session declarations: what
persists is the record the capability table names — objectives, hypotheses,
experiments, runs, evidence references, budget usage and rules.

## Completed Planning, Reasoning & Action Policy (Phase 24)

Phase 24 in one line: it turns a goal into **candidate** plans, grounds them in state it
can actually read, asks a person before a consequential step, runs the selected plan
through the executor the build already has, and decides whether the goal is complete
from an observation of its own success conditions rather than from the steps ending. It
is reported in [docs/PHASE24_REPORT.md](PHASE24_REPORT.md) and pinned by
`tests/test_goal_planning.py` (90 tests: the contracts, the audit's run-limit pins,
plus workflows A–L over the real
`create_app()` HTTP surface).

**One flow, delegated at every step.** goal representation → world state → available
capabilities → decomposition → candidate plans → precondition/safety checks → outcome
estimation → selection → **bounded execution through the existing executor** →
verification → reassessment. Nine new modules in `src/novacontrol/planning/` (5,357
lines: `goals`, `grounding`, `candidates`, `ranking`, `estimation`, `policy`, `monitor`,
`goal_manager`, `capabilities`). Nothing was forked: Phase 22's world model is read
**read-only** through `StateGroundingService`, steps run on the application's own
`WorkflowExecutor` behind a fresh-state gate, results are checked by Phase 8's
`VerificationEngine`, risk and approval come from the same `self.risk` layer the tool
executor gates on, Phase 23's rule book is consulted for an outcome estimate only, the
ONE `CapabilityRegistry` holds the 20 declared rows, the ONE `EventBus` carries 8 new
`goal.*` types through an injected observer seam, and the shared `JsonStateStore`
persists one key per goal. It is the ORDER they are called in plus the state that
remembers what happened.

**Honest by construction.** A field the caller did not state stays empty (`create()`
never invents a condition, constraint, dependency or deadline); a success condition with
no expected value is *not measurable* and answers `None` rather than `False`; an asserted
initial state is `basis=caller_assertion`, never an observation; a stale or conflicting
fact is deliberately **not** offered to a precondition; a precondition whose state is
unknown produces `needs_observation`, never an attempt; an unmeasurable goal is refused
with the reason; every estimate carries a `basis` (`world_model` → `learned_rule` in
scope → `rule_based` declaration → `unavailable`) and `confidence=None` when nothing
measured it; a retired or out-of-scope rule is never a basis; a truncated search says
`truncated=true`; a candidate that is infeasible is never selected for execution; a plan
with no steps is the skip path, not a refusal; and completion requires the goal's own
conditions to be **observed** holding. Fourteen `IssueKind`/verdict/status values carry
the distinctions the phase asks for, and nothing that was refused reports success.

**Safety first, from configuration.** A goal's `exclusions` are absolute; its
`approval_conditions` force a confirmation; `DESTRUCTIVE`/`EXTERNAL`/`SYSTEM` steps
always ask, with or without a permission layer wired, and a step needing confirmation
with no channel is denied rather than attempted (fail closed in the executor, not only
in the policy). One approval set is read by both the policy and the executor's channel,
so an approved step is not refused twice. Every ceiling comes from the new
`goal_planning:` config section (13 settings, `allow_destructive` default **false**),
search ceilings are checked **inside** the loop, and parallel waves are capped at 4 and
read-only only. Replanning is counted at the place that would start another attempt and
stops at the goal's own ceiling with the count in the refusal.

**Wiring.** `_build_goal_planning` constructs the manager from the collaborators the
build already owns; `register_planning_capabilities` declares the 20 rows on the ONE
registry; `status()["app"]["goal_planning"]` sits beside `world_model` and
`interactive_learning` and carries the boot restore report; boot `restore()` and
`save()` on stop; 8 typed events with declared payload fields; and 7 routes added in all
five contract places — **238 routes = 238 consumers**, `docs/API.md` regenerated and in
sync. Every planning route is registered `no-render` on purpose: the surface is
API/operator-facing and the phase does not claim a panel or a CLI command for it.

**Six defects were found and fixed**, each pinned by a test (report §13):
`StepOutcome.executed` counted a **DENIED** step as an execution — in shared Phase 4
code — so a plan whose only step was refused read as “work happened” while its own
summary said it did not; the fresh-state gate's first version kept its produced-facts
map in a closure and assigned to it without `nonlocal`, raising a real
`UnboundLocalError` on the first step (it now reads the executor's own
`StepContext.outputs`); a gate refusal was reported as `needs_observation` (“go and
look”) instead of `blocked`, so the gate's verdict now outranks the completion check;
and the boot restore report shipped whole stored payloads — the user's request text
included — on a status surface whose own docstring promises a content-light summary (it
is now a bounded row that also makes the previously chosen candidate id readable rather
than written and ignored). The final verification pass added two more, both in its own
budget work: a run that finished past its stated seconds budget reported `completed`
(the clock was only asked before each step, so a single-step plan could overrun its
whole budget unnoticed — `execute()` now asks once more after the last step and labels
the breach `budget_exhausted`/`deadline_exceeded` while keeping the completion verdict
it earned), and every non-proceed revalidation was stamped `kind: "state"`, so a
precondition the state could not settle reported `blocked` instead of
`needs_observation` (the stop now carries the gate's own verdict).

**Measured on this machine.** `scripts/benchmark_planning.py`: 13 deterministic
scenarios (A–M, 14 legs — the approval scenario is played with and without approval),
each checking **its own** expectation, all passing with the process exiting 0; **28
candidates compared, 64 search expansions, 7 step revalidations, planning mean 0.25 ms
/ max 0.625 ms**, and **20/20 estimates labelled `rule_based`** — with no predictor and
no learned rule wired, every estimate is a declaration, which is what it should say. The
benchmark was **mutation-tested** before it was trusted, and again on the audit's fixes:
flipping the refusal branch of `_status_for` back to `completed` made scenario G fail,
and disabling the post-run clock check made the new scenario M fail — each made the
script exit 1, and each revert was verified byte-identical (the last by sha256).

**Gates on the final tree.** `tests/test_goal_planning.py` **90 passed** (the build's
87 plus the audit's 3 run-limit pins); planning/reliability/persistence/world **372
passed + 50 subtests**; application/API/reference-sync **40 passed + 250 subtests**;
config/events/route-shape/web **133 passed + 124 subtests**; benchmark **14/14 with
exit 0**; full regression in 4 disjoint slices measured during the phase build, **3,789
passed,
0 failed, 12 skipped, 2,192 subtests, all four exit 0** (708 + 639 + 1,362 + 1,080;
the 12 skips are all `playwright not installed`, confirmed with `-rs`); `mypy src` and `mypy src --platform win32` clean over 390 files;
`generate_api_reference.py --check` → in sync; `dead_code_hunt.py planning` finds
nothing from this phase. A REAL uvicorn server on `127.0.0.1:8001` started from an
isolated data directory passed a **30/30** scripted HTTP workflow — plan (running
nothing) → run that refuses to claim completion while nothing observed the condition →
`POST /world/observe` → `completed` and verified — and a **restart restored 3 goals with
0 skipped**, keeping status, request, conditions and decomposition while correctly
restoring **no plan**. CI is the one item reported as unverified rather than passed
(§19 of the report): the verification above is local, and this repository has been
broken before by a defect only Linux CI could see.

**Deferred, on purpose** — Phases 25–26 (embodied/game agents,
generalization/ARC/intelligence evaluation), declared as the two `future` rows
`planning.game_agent` and `planning.generalization`; a learned predictive model
(`planning.prediction` is provider-dependent); a web panel and a CLI command for goal
planning; and any claim that a plan is a success. Twenty capability rows: 13
IMPLEMENTED, 2 PARTIALLY_IMPLEMENTED, 3 PROVIDER_DEPENDENT, 2 FUTURE, with live
availability read from the manager on every call.

## Completed Embodied Agents & Controlled Environments (Phase 25)

`embodied/` (9 Python files including `__init__.py`, 5,705 lines in the current tree) is an embodied-agent framework over a
controlled environment, and the whole cycle runs in the shipping build:
**observe → interpret → update the world model → identify the objective → select an
action through Phase 24 → check preconditions and safety → execute through the ONE
approved input door → observe the result → verify → update memory and trajectory →
recover or replan**, ending as one of `completed`, `budget_exhausted`,
`environment_failed`, `agent_error`, `denied`, `stuck`, `cancelled`, `interrupted`.

**The environment is owned and reproducible.** `GridWorldSimulation` is a
deterministic grid with walls, an agent and one collectible target, with structured
readings, optional fogged readings (unlabeled regions only) and four named fault
injections (`timeout`, `drift`, `reject`, `freeze`). Seven named scenarios
(`open-east`, `detour`, `drifting`, `refusing`, `frozen`, `timing-out`, `fogged`)
cover the happy path, a wall to route around, an environment that disagrees with the
input, a controller that refuses, an environment that stops answering, an input that
never reports back and a reading with no state at all. A scenario is *configuration*,
so `gridworld:detour` is its own environment id and never a mutation of a world
somebody else may be driving.

**One door, and nothing is forked.** Every input leaves through
`EmbodiedManager.execute_step`, reached as an `environment_input` plan action and
deliberately LAST in the step-handler table so every existing gate runs first. The
door checks the session (live, not paused, not awaiting revalidation), the allowlist by
name, the connection, the pace, the duration clamp, the permission layer, and it
records the result on the SAME automation audit trail the desktop, browser and phone
controllers write to. Phase 24's `GoalManager` selects and authorizes what is sent — a
session with no planner wired refuses to run rather than falling back to a private loop
— Phase 22's world model takes each reading as an observed fact with provenance, the ONE
`EventBus` carries 13 typed events, the ONE `CapabilityRegistry` holds 18 declared rows
with live availability, and the shared `JsonStateStore` persists every session under one
key.

**Honesty is enforced in code.** Only a fresh *structured* reading may authorize a
state-dependent action; a stale one is reported and refused. A region detected in a
frame is never given a name nothing supports (`embodied.semantic_perception` reports
UNAVAILABLE with that reason). `effect_observed` distinguishes "confirmed" from "checked
and failed" from "could not check", and `None` is never rounded up. Completion requires
a **fresh reading** of the goal's own conditions, so a budget that runs out, an
environment that stops answering and a stuck position are their own endings with their
own reasons — and an unmeasured rate is `None`, never `0.0`. The action count is what the
**door** sent, a refusal ends the session instead of being retried through, a timed-out
input is re-read before anything else is sent, and a restored session comes back
INTERRUPTED and sends nothing until it has been revalidated against a live reading.

**Verified.** `tests/test_embodied.py` — 122 tests + 84 subtests: the contracts
(objective measurability, provenance, the three-valued verification, the registry's
refuse-by-name, the simulation's bounds, the tactical choice, the door's seven
refusals, the lifecycle and restore rules, the capability table, the config clamps) plus
workflows A–L over the real `create_app()` surface. `scripts/benchmark_embodied.py` — 9
scenarios that **check their own expectations** (9/9 matched): baseline 4 inputs in
182 ms, a 20-cell corridor 21 inputs in 1,052 ms (≈2.5 ms of loop work per input above
the configured 50 ms pace), `frozen` and `fogged` send **0** inputs, and the baseline
repeated 10× is median 195.8 ms with a 1.5 ms stdev. Seven mutation checks were run
against the real source (each re-applied, watched to fail, restored byte-for-byte), and the
closing verification audit added two more: the environment echoing the requested duration
instead of measuring it, and the input door dropping its clamp. A real `uvicorn` server
passed a **16/16** scripted HTTP workflow, and a two-boot restart run passed **13/13**
restore checks plus a **161-check** sweep of all ten routes — which is how the last two
defects were found.
**Eleven defects were found and fixed** (report §13) — the three that matter most were a
pause/resume/cancel that never reached the registry the door reads, the loop's own
revalidation never reaching that registry (so a resumed session could never act again),
and an input budget checked against a count synced a cycle earlier. The last two were
driving-only finds: after a restart a session in a configured world (`gridworld:open-east`)
could be reported RESTORED yet die with "environment … is no longer registered" because
nothing rebuilt the world it was created in, and the sessions list published whole records
(observation and trajectory) where its contract promises the lifecycle only, with the
record on the single-session view. The closing audit's three are the kind only a read
against the phase's own claims finds: a policy refusal that ended the session as
`budget_exhausted` (a budget that never ran out) and counted the refusal as an *invalid*
action, a duration pin that passed with the clamp deleted (the field it asserted on is the
elapsed time the environment measured, so the assertion could not fail), and a second
`HARD_MAX_INPUT_MS` plus a `_clamp` whose result was discarded on every path — which is why
the pin could not see it. Details in
[docs/EMBODIED.md](EMBODIED.md) and [docs/PHASE25_REPORT.md](PHASE25_REPORT.md).

## Completed Generalization, ARC-style Reasoning & Intelligence Evaluation (Phase 26)

`generalization/` (13 Python files including `__init__.py`, 7,670 lines in the current tree) is the last phase of the intelligence
roadmap, and it answers one question: **does a rule inferred from examples still work
on an example that was never shown?** Anything else is not called generalization.

The cycle the phase names is implemented arrow by arrow — define task → establish
baseline → present unseen example → observe input → identify structure → form
hypothesis → generate candidate → verify → measure performance → compare against the
baseline → classify failure → record evidence → re-evaluate — as records rather than
narration. A task is a request, a success condition, a verifier, examples, an unseen
input and a **hand-written answer key**; `validate_task` refuses one with no success
condition (a task nobody can verify), no answer key, an unknown verifier or empty
examples, and the refusal names which rule refused it. The corpus is 39 tasks
(19 fitting, 20 held-out) across six families — `grid_transform`, `spatial_relation`,
`state_transition`, `small_planning`, `tool_selection`, `multi_step_reasoning` — each
with its own success condition and one of seven verifiers.

**A rule is believed only when it reproduces every example exactly.** The grid
capability is a named, enumerated library of 22 pure operators composed to depth 2:
the search proposes parameters from the examples and believes nothing until every
example is reproduced. Two rules that both fit and disagree report `ambiguous`; what
the library cannot express reports `unsupported`; neither is counted as a solve. The
phase's own words are enforced in code — `generalization.arc_general_solver` is
`partially_implemented`, and there is no general ARC solver.

**Held out means held out.** Three leakage checks run before every evaluation — a task
id in both splits, a held-out answer already present among the fitting examples, and an
example flagged `seen` while tuning — and with `require_clean_splits` (the default) a
run over a dirty split is **refused with 422** rather than reported. A run carries an
outcome fingerprint over what decides its numbers (task, status, candidate, source,
prediction, exact match) and nothing else, so two identical evaluations reproduce it
with different run ids.

**Measured on this machine.** Candidate `infer` over the 20 held-out tasks: **16 solved,
2 ambiguous, 2 unsupported, 0 failed, 22.5 ms** (grid family 8/10 at 0.89 cell accuracy
after examining 1,018 candidates). Baseline `identity`: 1 solved, 10 unsupported, 9
failed. `compare`: 16 improved, **1 regressed** — the ambiguity probe whose answer
equals its input, which the identity baseline echoes and the candidate honestly refuses
to guess — 3 unchanged, `baseline_preserved: true`. There is **no aggregate score**
(`aggregate_score: None`): the families are measured in different units, so a blended
number would hide a family failing behind a mean.

**Nothing is forked.** Five typed `generalization.*` events travel the ONE bus through
an injected observer seam; 22 capability rows sit on the ONE registry (16 implemented,
`arc_general_solver` partial, `model_proposed_rules` provider-dependent,
`single_intelligence_score` and `synthetic_results` unavailable, `training_from_findings`
and `gameplaying` future); the runs persist through the shared `JsonStateStore` and a
restart restored 4 runs with 0 skipped while correctly **not** restoring registered
tasks; the game-evaluation contracts read Phase 25's session record; and
`overview()` publishes 13 honesty flags — a general ARC solver, hardcoded benchmark
answers, seeing the held-out answer key during the search, leaking held-out answers into
tuning, a single intelligence score, fabricated scores, labelling a mock result as real,
training anything, downloading models, changing production weights, starting training
automatically, claiming gameplay, and bypassing permissions — all **false**.

17 routes in all five contract places — **265 routes = 265 consumers**, `docs/API.md` in
sync — all `no-render`, because this phase has no panel and the contract says so instead
of inventing a control. Verified by `tests/test_generalization.py`,
`scripts/benchmark_generalization.py` (**10/10 self-checking scenarios**, one of which
refuses a leaked split), and a real `uvicorn` server that passed **90/90** boot-1 HTTP
checks plus **7/7** restart checks.

**Six defects were found and fixed** — two by the first verification pass (the evaluate
route and the API reference promised a fingerprint on the run that only the export carried;
and `--json` in the benchmark crashed on a slots dataclass's missing `__dict__`, so the
machine-readable form of the benchmark could not run at all) and **four by a dedicated
verification audit that drove 59 probes through the shipped API** (36 engine-level, 23
through the real application, HTTP, a real Phase 25 embodied session and a restart): a
refused evaluation announced nothing on the bus although `generalization.leakage_detected`
exists for exactly that case; every stored run reported `checked: false, clean: None` for
the very leakage check that had gated it; the frozen settings omitted
`evaluate_held_out_only`, so a run that measured 20 of 39 tasks could not say why; and a
docstring claimed the Phase 15 trajectory layer consumes these runs when the recorder
observes the core task lifecycle only (the claim was corrected, not the code bent). The
audit also proved the leg a fresh install cannot reach — the game-eval contracts over a
REAL embodied session — and four `VerificationAuditTests` now pin all of it. Details in
[docs/GENERALIZATION.md](GENERALIZATION.md) and [docs/PHASE26_REPORT.md](PHASE26_REPORT.md).

## Integration & Performance Audit (Phases 1–26)

Audited 2026-10-16 against commit `ec03e87` on `main` (clean tree, in sync with `origin/main`).
Full report: [INTEGRATION_PERFORMANCE_AUDIT.md](INTEGRATION_PERFORMANCE_AUDIT.md).

**Verdict: PASS WITH LIMITATIONS.** Every phase surface is reachable on the running application,
and the Explore latency regression is reproduced, explained and fixed. Three confirmed defects
were fixed, each with a mutation-verified regression test:

- **Explore's search stage was an unbounded sequential cascade.** One query at a time across three
  providers, each with a 10 s socket timeout, then the whole cascade retried when the result came
  back empty — **22 network calls**, counted from the shipped control flow. The same simulation
  measured **210.2 s (3.50 min) before and 70.1 s (1.17 min) after**. The independent queries a
  research run issues now run as ONE concurrent wave bounded by
  `ExploreService.search_budget_seconds`.
- **The Explore network stack blocked the asyncio event loop** (`urlopen` called from `async def`
  in `providers.py` and `web_search.py` — only `PageReader` used a worker thread). One research run
  stalled every other task in the process for **3.654 s**; the same heartbeat measures **0.270 s**
  now.
- **`PageReader.read_many` documented a batch deadline it did not have.** It stops at
  `batch_deadline_seconds`, so the property its docstring claimed is now true.

One further confirmed defect was **fixed in a follow-up change on the same tree**:
`GET /intelligence` took **22.1 s** because the routing report asked five selection questions,
every one of them probing an unreachable local runtime twice, and the route's own runtime block
probed it again — **eleven** bounded probes to answer one status read. A request-scoped probe
memo (`ModelProbeSnapshot`) now gives the whole read **one probe budget, two probes**, measured
live at **22.105 s → 4.026 s** (81.8% faster, 5.5×) with the selection results byte-identical.
It is not a negative cache: the memo is created and dropped inside the call, so the invariant
that "a miss is never cached, so pulling the model later is picked up without a restart" still
holds — verified live in both directions on a running server (a runtime appearing after boot was
discovered with no restart; one disappearing was not served from a stale answer). Pinned by
`tests/test_model_probe_dedup.py` (18 tests, mutation-verified).

Measured on the real API after the fixes: `POST /ask` *"What is 9 times 9?"* → 200 in **0.235 s**
(route `chat`, answer 81); `POST /explore` *"why do cats purr"* → 200 in **5.59 s** with 3 sources,
5 videos and a real answer. The historical 5–6 s baseline is **not reproducible** on this host —
the baseline commit itself measured 9.2–10.7 s cold — so the honest statement is that the healthy
path today is ~5.6 s over HTTP while the 3–4 minute path was real and is now ~1.2 min.

The four CI checks: both mypy views (**PASS**, 412 files, 0 issues) and the API-reference sync
(**PASS**, `docs/API.md: in sync`) are green. The test matrix is **FAIL as executed on this host** —
3,999 passed, **5 failed**, 12 skipped across the whole suite (report §10) — and all five failures
are the Phase-14 resource governor refusing a training run on a machine down to 337 MB free; both
affected files pass 179/179 in isolation on the same tree, so none is attributable to this change.
The Python 3.12 matrix leg and Linux CI are **UNAVAILABLE** here. Because the test matrix is not
green, **nothing was committed or pushed**: the four Explore fixes and their tests stay in the
working tree with the reason recorded in the report's §13. Playwright remains absent (12 skipped),
and camera, VLM, model-backed prediction, cloud and real-gameplay capabilities remain UNAVAILABLE.

## Full Application Real-User Acceptance Audit (Phases 1–26)

Audited 2026-10-17 against `ec03e87` on `main`, working tree dirty with the preceding Integration &
Performance Audit (preserved, not committed). Reports:
[REAL_USER_APPLICATION_AUDIT.md](REAL_USER_APPLICATION_AUDIT.md) and
[REAL_USER_FEATURE_INVENTORY.md](REAL_USER_FEATURE_INVENTORY.md).

**Verdict: PASS WITH LIMITATIONS.** Every discovered user-facing feature was exercised through
its real entry point: **265 HTTP routes** (124 GET, 141 POST) called over live HTTP against a real
server, and **all eleven UI panels** driven in a real browser with genuine typed input and clicks.
The API surface answered with **zero server errors** — 156 OK, 108 contract-correct refusals whose
messages each named what was missing. Three defects were confirmed, fixed and pinned:

- **Incomplete bodies returned HTTP 500 with a traceback.** Nineteen handlers indexed a required
  field with `payload[key]`, so `POST /plan {}` answered `500 Internal Server Error` and logged
  `KeyError: 'goal'`. The existing field guard was generalized to `_required_field` (refusing a
  missing, blank **or JSON-null** value) and used at all 19 sites: **19/19 now return `422` naming
  the field, 0 × 5xx**, verified live after a restart. `RequiredFieldValidationTests` (4 tests,
  38 subtests) pins it, including the `str(None) == "None"` case that the first fix got wrong.
- **Every chat turn was stored and rendered twice.** The turn was written by two owners: the server
  appends the pair in `handle_request` (the path the UI, the CLI and the GUI all take) *and* the
  browser posted the same two turns to `/chat/history`. One typed message produced four transcript
  rows, and a reload rendered every message twice. The server is now the single writer (the client
  only reads the thread and migrates a legacy localStorage copy once): verified live — clear, type,
  send, reload → **exactly one pair**. `ChatTurnRecordedOnceTests` pins the count, and the
  source-contract test was rewritten to forbid the client-side append from returning.
- **`/automation` reported `id`, its actions demanded `automation_id`.** Posting the report's own id
  back was refused. Both spellings are now accepted; `AutomationIdSpellingTests` pins it. Verified
  live: the id read from `/automation` drove approve → run, leaving the task `scheduled` with
  runs 1, failures 0, and an audit record carrying its `automation_id`.

Verified end to end, live: Explore research with **8 ordered `explore.progress` frames** on the
SSE channel; routing (six utterance families landing correctly, plus a live gate-by-gate trace
from the Routing panel); planning and the agent loop returning a verification verdict; a code plan,
scaffold, save and re-run; a scheduled automation through the permission gate; teach → recall; and
**persistence across a real restart** (32 chat turns, the taught fact, a changed setting, the
scheduled task with its parsed schedule, and the build artifacts all survived).

Measured on this host: `/ask` local **252.6 ms median**; `/explore` **~3.3 s uncached** and
**3.8 ms** on a 900 s cache hit (the cache key includes the synthesis provider, so a mode switch
cannot serve a stale report); `/intelligence` **4.04 s** and `/diagnostics` **2.03 s** are whole-
report reads; startup READY in 5–8 s. The build stayed honest throughout: no GPU, thermal sensor,
vision model, prediction model or local LLM produced `Unavailable`/`model_unavailable` **with the
reason**, never a fabricated figure.

The four test files my changes can reach (`test_web_api.py`, `test_chat_transcript.py`,
`test_web_platform.py`, `test_brain_mode_and_tasks.py`) were run in full and **passed: 147 tests,
380 subtests, 0 failures, exit 0 (16:28)** — the pre-existing tests in those files pass alongside
the new ones, so the 41-call-site guard rename and the single-owner chat change broke nothing they
cover. Limitations, not passes: the **full 2,254-test suite** was not run in one go;
**ruff is not installed here**, so `mypy` was the static check and is clean;
real desktop/browser/phone execution, real model inference and GPU/NPU telemetry are unavailable on
this machine. Documented follow-ups: a rate-limited page fails silently (two or three tabs exhaust
120 req/min and the panels stay empty with only a console error); `docs/AGENTS.md` still describes
chat history as localStorage-resident while the code moved it server-side; `docs/PHASES.md` stops
at Phase 15 while the build is at Phase 26. Nothing was committed or pushed.

## Game-Control Readiness Audit (Phases 1–26)

A read-only audit of the interfaces a game would have to be driven through, measured on this host
rather than inferred from capability names. Report: `docs/GAME_CONTROL_READINESS_AUDIT.md`.

**Verdict: NOT READY for real-time gameplay. GO WITH LIMITATIONS for a slow or turn-based game,
and only where every action is a label visible on screen.**

What works, proven against a disposable window this audit created and owned: the full
**observe → locate → act → verify** loop completed in **6148.5 ms** — real Windows OCR located the
label at (1055, 269) in 618.4 ms, the cursor moved to the target exactly, the click was received
as `M_PRESS`/`M_RELEASE`, and the before/after diff verified the change (8.35 %,
`change_near_click: true`). A key press was received as `KEY_PRESS` **and** `KEY_RELEASE` in
272.4 ms, and every run ended with presses equal to releases — input can never be left stuck down.

What blocks play: one capture is **571.0 ms** → **1.75 Hz** observation (the frame sampler's own
floor is 5 fps, so acquisition is 3.3× slower than the layer built to consume it); a minimal
capture+keypress+capture loop is **0.71 Hz**; there is **no coordinate-addressed input action** and
**no key hold** (`SendKeys('{a 5}')` is five taps, not a hold); a window can be named but not
measured (no rect/client area); and the **agentic observe layer is not wired to the desktop** —
`window_probe` is never passed and `observe()` runs without a `screenshot_path`, so it returns
`source="none"` with 0 elements and a run verifies against nothing (honestly reporting failure).

## Game-Control Readiness Remediation (Phases 1–26)

All six essential blockers from the audit above were implemented and measured on this host
(2026-10-17). Full evidence and before/after tables: `docs/GAME_CONTROL_READINESS_AUDIT.md` §10.

**Capture (E1).** `desktop/capture.py` now owns a **persistent** PowerShell worker — one process
serves every frame, started lazily, restarted once if it dies, with the old one-process-per-frame
path kept as the fallback. Same-host comparison, both arms in one run: **1.70 → 8.23 fps**
(median 587.6 → 121.3 ms, p95 607.5 → 129.0 ms; repeated 1.65 → 8.27 fps, 566.7 → 120.7 ms).
12/12 frames distinct and fresh, 1 worker spawn, ~150 MB working set, cleanup verified. `fresh`
now means *this call produced this frame* (previous mtime + recency + a real PNG), not "a file
exists".

**Input (E2–E5).** New actions `MOUSE_MOVE`, `MOUSE_CLICK`, `MOUSE_BUTTON_DOWN/UP`, `KEY_DOWN/UP`
and `WINDOW_GEOMETRY`, planned, catalogued, permission-declared, and injected through the same
DPI-aware worker that captures. Live, against a disposable window the probe owned: move **8.5–14.1
ms** (cursor landed exactly), click **15.0–21.2 ms** (window received press+release), a genuine
**0.46 s key hold** (one press during, one release after — not `SendKeys`' five taps), holds
released on `stop_input()` (**presses == releases, 4/4**), and clicks outside the client area or
on the title bar **refused**. `InputGuard` is the only path that sends input, so the release is
structural. The live probe also found a real bug the existing tests could not: the worker reports
the client rect as (offset, size), and containment read the size as an absolute edge — valid
clicks on the right half of any window not at (0, 0) were refused. Fixed, with five tests against a
non-zero-origin window.

**Observation (E6).** The application now passes `window_probe`, an approval-gated capture, and
the OCR reader into `UiPerceptionEngine`, and the orchestrator requests desktop layers for every
non-browser task. Measured on the same engine: **`source="none"`, 0 elements, no evidence** became
**`window_probe+browser_dom+screen_text`**, 7 window elements, 265 OCR words, 1,846 characters,
`evidence=true`. Steady state **1.34–1.38 s** (first call 3.12 s); capture 250.7 ms, OCR 690.9 ms,
window probe 349.5 ms. Browser observation is untouched (a desktop-less observation pays for neither
a capture nor a probe). Verification needles no longer accept generic words like "application" —
with real observations that matched `ApplicationFrameHost` and reported a stubbed action complete.

**Safety fallback.** Unmatched desktop phrasing is now refused (`status: "not_an_action"`, no
token) after the GIL fallback, instead of being aimed at `EXECUTE_SCRIPT`.

**Verdict: real-time gameplay is still NOT ready** — 8.2 fps warm, ~1.35 s per rich observation,
no frame timing, no DXGI duplication, primary display only, and keys are not window-validated. A
**slow or turn-based offline** evaluation is now supportable **without** the old label-addressing
restriction. Nothing was committed or pushed; no game evaluation was run.

## NovaForge NF-01 — Gameplay Workspace & Session Foundation

NovaForge has its first working surface: one sidebar panel, a backend-owned session that OBSERVES one
validated window, and persisted history. Report: `docs/NOVAFORGE_NF01_REPORT.md`. Test and check
results: 61 passed across `test_novaforge*.py`, `mypy src` clean (417 files), `docs/API.md` in sync,
14 route-contract tests + 320 subtests.

**What exists.** A validated mission (name, objective, target, success criteria, optional time limit
and action budget), a nine-state lifecycle whose illegal moves RAISE, and an observation loop that
pins the target's handle/pid (not just its title), captures through the existing persistent desktop
worker, refuses to record a non-fresh frame, crops to the window, records provenance and latency,
and publishes `novaforge.frame.captured`. Sessions persist in `JsonStateStore`; on boot a record left
mid-run is closed as `STOPPED/application_restarted` instead of being restored as a state the UI
would trust. Starting asks the one `PermissionManager` (`novaforge.session`, declared MEDIUM) and
stores which source decided. 12 authenticated routes, all declared in the API surface, the consumer
registry and `docs/API.md`.

**Exercised live**, against a disposable window with a ticking counter: 79 frames captured (newest 30
retained, sequence numbers prove the count), all fresh window crops at 1426 × 626, capture median
135.6 ms / p95 144.3 ms; the counter advanced in Forge Vision, **froze** on pause (3 min 11 s),
advanced again on resume, and killing the window auto-paused with `target_lost` instead of showing a
frozen feed as live. Cleanup on stop reported `presses 0 / releases 0 / held_after 0`.

**Found live and fixed.** The crop clipped a window extending past the captured display without
saying so; the frame note now reports the clipping (two tests). Start also re-validated by title only;
the validated handle/pid are now pinned through start and checked every tick and on resume.

**Verification pass (2026-10-17).** Re-audited against the phase's objectives by probing the seams
with raising doubles and reading the persisted state back. **Eleven defects found and fixed** (nine findings; two covered more than one symptom), each
with a regression test: a raising window probe returned HTTP 500 instead of "unavailable, with a
reason"; a raising geometry probe returned 500 on validate/start and FAILED a running session (now a
validation reason, and a mid-session `target_unreadable` pause that resume refuses honestly); the
window picker hid a second window with the same title while validation refused the mission as
ambiguous; the time limit was ignored while paused; the action budget was offered as a limit that
could never fire; a mission save claimed success when the store dropped the write; restart
reconciliation existed only in memory; and the panel said "No session is active" while running,
could let an older frame response replace a newer one, and leaked its object URL on session end. The
phase now runs **72 tests** (up from 61), with the paused-limit test mutation-checked; `mypy src`
clean, `docs/API.md` in sync, 18 route-shape tests / 90 subtests and 32 contract tests / 320 subtests
passing. Remaining: the action budget is stored but cannot apply in NF-01, `windows_available` is a
capability claim rather than a live probe, and the JS fixes were verified in Node and at HTTP, not
by replaying a browser race.

**Not in NF-01, and visibly not.** No decisions, gameplay input, objective verification, OCR, game
launch, or benchmarking. `COMPLETED` is unreachable because nothing verifies an objective; limits end
as `STOPPED` with a reason that says the objective was not verified. Proposed/Executed/Verified read
"Not available in NF-01", and the later-phase sidebar entries were disabled and labelled NF-02… (NF-02
is now implemented; see the NF-02 section below).

## NovaForge NF-02 — Forge Telemetry & Guardian

Telemetry and safety are now part of every NovaForge session, measured at the one place each fact
occurs rather than inferred. Report: `docs/NOVAFORGE_NF02_REPORT.md`. **Verdict: PASS WITH
LIMITATIONS.** Test and check results: `test_novaforge.py` 74 passed, `test_novaforge_ui.py` 25
passed (Node logic + a DOM-shim renderer suite over the real Telemetry/Guardian renderers),
`test_novaforge_api.py` 23 passed in 294.33 s; together with `test_route_shape_contract.py` 117
passed / 90 subtests; backend/frontend contract 10 passed / 289 subtests; `mypy src` and `mypy src
--platform win32` clean over 419 files; `docs/API.md` in sync.

**Telemetry.** One bounded `TelemetrySnapshot` per session record: frames, stale captures, capture
failures, measured capture latency (count, min, median, p95 only from 20 samples with the reason
otherwise, max, mean, and the exact 120-sample window the percentiles use), last frame age, frame
gaps against a cadence-derived threshold, monotonic active/paused seconds and pause count, state
changes, end reason, target checks/losses/changes/unreadable probes, the configured interval, and an
observed frame rate only when a second of active time and a frame exist. Zero is a measurement;
an unmeasured figure is `null` with a reason — actions are `available: false` (no action path) and
CPU/RAM/GPU/NPU report `unavailable` with their reasons, never an estimate. Tick persistence is
throttled to 2 s while lifecycle moves write at once.

**Guardian.** `guardian.py` derives safety state, target-validation state, limits, controls, cleanup
and a guarantee table from the authoritative record. Cancel and emergency stop share one bounded
abort: record the intervention, cancel the loop, wait at most `stop_timeout`, finalize through the
single path that releases input, persist, confirm — and a repeated request does nothing twice
(`already_stopped: true`). The time limit is checked while running and paused and is measured with
`time.monotonic()`, so a clock change cannot extend it. `input_safety_decision()` is the boundary a
future input phase must call: it refuses unless the session is RUNNING against its pinned target,
and at NF-02 it refused because no gameplay input path existed (`INPUT_PATH_AVAILABLE = False`).
*Superseded by NF-07 (below):* the boundary now admits a RUNNING session whose target identity was
confirmed for this run **and** whose build wires a gameplay input path, and the action budget is
enforced at execution.

**API and UI.** `GET /novaforge/sessions/{id}/telemetry`, `POST …/cancel` and `POST
…/emergency-stop` (authenticated, 404/409 as before, in all five registration places). The Forge
panel gained Telemetry and Guardian tabs, a Cancel button, per-metric `unavailable` rendering, and
an emergency stop that reports only the backend's confirmed result; a stale poll cannot overwrite a
newer render (`responseStillCurrent`). NF-02's sidebar entry is no longer "planned"; only NF-03…NF-06
remain disabled.

**Live-verified** against a disposable window through the served panel: the Telemetry tab showed 22
frames / 0 stale / 0 failures / 0 gaps with CPU-RAM-GPU-NPU `unavailable` and actions `unsupported`,
the Guardian tab showed the enforced limits and marked action budget and gameplay input **NOT
enforced**, and Emergency Stop reported only after the backend answered — "confirmed by the backend:
session STOPPED, input cleanup ok (no held input), bounded wait 8s", with the persisted intervention
`emergency_stop/stopped/5.8 ms` and cleanup `held_after 0`. That pass found one defect the unit tests
had not pinned: a Guardian abort persisted `end_reason: "stopped"` instead of naming the abort; it
now names it, with unit and HTTP assertions.

**Measured on this host** (historical baselines, not targets): persistent capture steady state
median 119.7 ms / mean 120.5 ms → 8.3 fps (NF-01 measured 135.6 ms median); telemetry aggregation
3.73–4.22 µs/iteration and snapshot serialization 0.0725–0.1121 ms, measured over `to_dict()` +
`json.dumps` (the earlier 0.0407 ms timed only `json.dumps` and is superseded). The two 60-frame
persistence arms now separate consistently — throttled 2.113/2.124/2.139 s versus
write-every-frame 2.323/2.385/2.389 s, i.e. 0.21–0.26 s per 60 frames (~9–11 % of loop wall time,
throttled arm always running first). It is a policy measurement on a synthetic capture, not a
gameplay claim.

**Verification pass (2026-10-17).** Six defects found by probing the seams and fixed with regression
tests: the input boundary trusted session state instead of a per-run confirmed identity (now
`SessionRecord.target_validated`, persisted and exposed as `guardian.target.validated`); the session
cap left evicted sessions' frame directories on disk forever; a restart that trimmed an over-cap
snapshot did not write the trimmed set back (both mutation-checked); `history()` shipped the raw persisted telemetry
(latency window) in every row despite promising compact rows; the cleanup note could claim "presses
matched releases" when releases outnumbered presses; and `scripts/benchmark_novaforge_telemetry.py`
timed only `json.dumps` while claiming `to_dict()` + `json.dumps`.

**Limitations.** No action-execution path, so the action budget cannot fire and no
proposed/executed/verified counts exist; no per-session CPU/RAM or GPU/NPU provider; the input
boundary is tested as policy, not against live input; `windows_available` is still a capability
claim; the UI was verified through Node-executed logic, the DOM-shim renderers and the HTTP
contract, not a browser race; the benchmark's two arms run sequentially, so a residual warm-up
effect cannot be fully excluded (arm order works against the measured difference); and an evicted
session's frames are deleted with it, so only the newest `max_sessions_kept` runs stay inspectable.
The full repository suite was not run. **NF-03 was not started.**

## NovaForge NF-03 — Evidence Timeline & Replay

Every NovaForge session now has an ordered, bounded, persisted evidence timeline and a read-only replay
surface. Report: `docs/NOVAFORGE_NF03_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-04, NF-05 and
NF-06 were not started.

**Timeline.** `timeline.py` records a typed event per fact — lifecycle transitions, target validation
and loss, frame capture/rejection/failure, observations, telemetry snapshots, Guardian interventions,
errors, input cleanup and timeline persistence results. Each event carries a unique id, a per-session
`seq` (the only ordering key), a wall-clock `at` label, `elapsed_ms` measured with `time.monotonic()`
from the session origin, its source, a bounded payload and bounded evidence refs. Unknown types are
refused, duplicate `event_id`s are ingested once, and `seq` stays unique and contiguous under
concurrent appends. There is deliberately **no** `action.*` or `verification.*` event: NF-03 has no such
stage and says so rather than emitting fiction.

**Persistence.** One snapshot per session in the shared `JsonStateStore`, written through the manager's
existing throttled path. When a session closes the manager reads the snapshot back and compares its
highest stored `seq` with the newest event in memory: success is `persistence.state: verified`, a
mismatch is `failed` with the expected/stored sequences, an error on the session and a
`timeline.persistence_failed` event. A restart restores the log; a session that predates it gets a
timeline reconstructed from the persisted record and every event is marked `derived: true`. Evicting a
session deletes its stored log so deleted evidence cannot be resurrected. The log is bounded at 240
events per session and reports how many old events retention dropped.

**Evidence.** References are bounded identifiers, never paths or image payloads; frames resolve through
the same confined frame boundary as the existing frame route, and a pruned frame resolves
`available: false` with the retention reason while the event stays inspectable. Verification found and
fixed a real provenance defect: the NF-01 record keeps only its newest 30 observations and numbers new
ones from the current list length, so several can share `index: 31`; index-only resolution returned the
**oldest retained** match — a different observation than the event named. Observation and intervention
refs now carry the recording timestamp, an index-only ref that matches several entries is reported
`ambiguous`, and regression tests pin both.

**Replay and comparison.** Three authenticated GET routes — `GET /novaforge/sessions/{id}/timeline`
(paged, filterable), `GET …/timeline/{seq}` and `GET /novaforge/timeline/compare?left=&right=` — in all
five registration places, with `docs/API.md` in sync. Nothing on the replay path can start, pause,
resume, stop, cancel or send input: `timeline.py` contains no lifecycle call, the handlers only read the
manager, POST is 405, and an HTTP test asserts a stopped session is unchanged afterwards. The replay
payload advertises `read_only: true` and `can_*: false`, and the new Forge **Evidence Timeline** tab
renders that banner from the flags. Failure classification names only evidence-backed categories
(`capture_failure`, `target_loss`, `timeout`, `guardian_cancellation`, `persistence_failure`,
`unexpected_exception`, `unknown`), marks each direct or inferred, cites its events, and never claims
success — `completion.verified` is always false because no verifier exists. Comparison renders 17 rows;
an unmeasured figure is `None` with a reason, never zero, and action/verification rows are
`available: false`.

**Panel.** The sidebar **Evidence (NF-03)** destination is now enabled and opens the sixth Forge tab:
session selector, category/source/severity filters, chronological list, event inspector with payload and
per-reference evidence state, authenticated frame viewer, Prev/Next, Load more, classification card,
two-session comparison card, and distinct loading/empty/unavailable/auth-error/persistence-error
states. A stale session/filter response and a stale frame response are both discarded by request
tokens. Benchmarks, Evaluation and Forge Coach remain disabled.

**Verified (second pass included).** `test_novaforge_timeline.py` + `test_novaforge_ui.py` **83 passed**
in 4.97 s; all four NovaForge files (`test_novaforge.py`, timeline, UI, API) **187 passed** in 408.97 s;
`test_route_shape_contract.py` + `test_web_platform.py` **63 passed / 416 subtests**; both mypy views
clean over 420 files; `docs/API.md` in sync; every static JS file passes `node --check`; the panel was
re-verified live in a browser after a server restart (74-event session; only the limitations that apply
rendered; the event count read 74 of 74). Measured in the latest run: append **10.285 µs/event**,
snapshot write **1.315–4.078 ms** (1–240 events, 935 B–170,575 B), read+restore **1.571–20.962 ms**,
timeline page **7.516 ms**, single event **0.015 ms**, compare **0.205 ms**, restart read **7.714 ms**.
A second verification pass fixed six more things: an oversized persisted integer or deeply nested payload
could raise out of a timeline load (now bounded); an ambiguous intervention reference reported the wrong
"no timestamp" reason; a failed shutdown stop path could lose the final events (now flushed in a
`finally`); the roadmap card claimed NF-03 was unimplemented and called it per-action replay; a loaded
page's event count showed the newest page's size; and a recorded timeline listed the derived-order
caveat it does not need.

**Limitations.** No action or verification stage exists, so the timeline records none and comparison
reports both unavailable; derived timelines order by wall-clock timestamps that can tie and have no
elapsed time; 240 events per session is a hard bound that drops old events (reported); old frames are
deleted by the existing retention policy and their references explain it; observation indexes remain
non-unique at the record level (NF-03 compensates with timestamps, but an index-only ref is
unresolvable); the live UI check used a deterministic capture double rather than a real game; and the
full repository suite was not run.

## NovaForge NF-04 — Benchmark Lab

NovaForge runs are now **measurable on the same basis**: a benchmark run is one real observation session,
measured from its own telemetry and evidence timeline, persisted as a versioned record, aggregated over
eligible attempts and compared only when the configurations match. Report:
`docs/NOVAFORGE_NF04_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-05 and NF-06 were not started.

**Catalog.** `benchmark.py` declares a versioned scenario catalog — `observation-baseline`,
`capture-latency` (percentiles only from 20 samples), `observation-continuity` — and lists
`gameplay-objective` as an **unsupported** entry with the reason it cannot run (no decision pipeline, no
input path, no objective verifier). Every runnable scenario declares `act: false`,
`verify_objective: false` and a verifier `{available: false}`. A 25-entry metric catalog types each row
`measured`, `derived` (formula and both inputs named) or `unsupported` (with `available: false` and a
reason); an unmeasured figure is never zero. Configuration is validated (budget 1–300 s, interval 0.05–5 s, notes ≤500 chars,
scenario minimum frames), and invalid input is a 422 rather than a clamped run.

**Runner.** `benchmark_lab.py` runs one attempt at a time on the manager's one session slot, validates
the scenario and the **live** window in preflight (which starts nothing), bounds the attempt by the
budget plus a hard deadline, and cancels through the session's normal stop path so input cleanup and the
intervention record still happen. The terminal status is decided from the session's real ending —
`completed` only for a time-limit/completed session with the scenario's minimum frames and latency
samples, `aborted` for cancellation/deadline/shutdown, `failed` when the session failed, `invalid` when
start was refused or the minimum data was not recorded. A completed run means **data complete**; every
reason says no objective is claimed. Runs persist in the shared `JsonStateStore` under one namespace with
a 60-attempt cap; a stored `running` record from a dead process is recovered as `aborted`, never
resurrected as active.

**Aggregate and comparison.** Aggregation is cohort-scoped to the newest eligible run's configuration,
target geometry and operating system — a 10 s and a 300 s run are never pooled — names that cohort,
lists completed runs on another basis as `excluded_by: configuration`, and reports per-metric
median/mean/n/min/max/stdev (sample formula, `None` below two samples) over the cohort only. Comparison refuses incompatible pairs with the reason (scenario, version, budget, interval, window
title/geometry, operating system, mixed configurations, non-eligible runs) and returns `not_established`
with its explanation instead of naming a winner — NF-04 invokes no model or policy, so no model can be
declared superior.

**Panel.** The sidebar **Benchmarks (NF-04)** destination is now enabled and opens the seventh Forge
tab: catalog and scenario detail, live window picker, budget/interval/notes, **Validate before Start**,
live run card, history (every attempt, status and reason), aggregate, run detail with typed metric rows
and JSON export, and the compatible-comparison card. Loading, empty, unavailable, auth-error and
conflict states are distinct; a stale poll cannot overwrite a newer render.

**Verified.** `test_novaforge_benchmark.py` **42 passed / 60 subtests**; `test_novaforge_ui.py` **48
passed**; `test_novaforge_benchmark_api.py` **15 passed** (212.64 s) through the real `create_app()`; the NF-01/02/03
regression files added **147 passed** (116 unit/timeline + 31 HTTP) — **260 NovaForge tests** in all;
`test_route_shape_contract.py` + `test_web_platform.py` **63 passed / 425 subtests**; both mypy views
clean over 422 files; `docs/API.md` in sync; every static JS file passes `node --check`.
The panel was verified live against a real Notepad window: preflight reported 1388 × 1294 px and 17
expected opportunities, two identical 4 s runs completed (6 and 7 frames; 201.242 / 206.828 ms median
latency), the aggregate read `2 ELIGIBLE / 2 ATTEMPTS`, comparison was `COMPATIBLE` with a
`Not established` verdict, JSON export was enabled, and the console held no errors. Measured:
finalize **17.72–19.84 ms** including the verified write-back (collection 0.24–0.58 ms),
`history`/`aggregate`/`compare` **0.08 / 0.83 / 0.35 ms**, restart read **0.06–0.13 ms**, snapshot
**42,534 B** for 3 runs and **84,931 B** for 6 (~14 KB per run; ~0.84 MB at the cap), session overrun
**20–80 ms** on a 2 s budget. A second,
adversarial pass found and fixed nine defects (empty reasons on six unavailable rows, a median quoting
the p95 rule, boolean/fractional config coercion, pooled incompatible aggregates, first-run-only
side checks, unverified persistence, `null` duration rendered as `0.0 s`, "retained frames" for three
references, and tab re-entry resetting the form); each has a regression test and the fixed panel was
re-verified live against Notepad.

**Limitations.** No model, policy, action or objective evaluation exists, so `model`/`policy` are
`available: false` and gameplay is an unsupported catalog entry; one run at a time shares the one session
slot; retention is 60 attempts and snapshot size grows linearly (~14 KB each); p95 needs 20 samples and
covers the telemetry's bounded newest window; capture is primary-display and window-cropped; the live
check used Notepad, not a game; and the full repository suite was not run.

## NovaForge NF-05 — Controlled Game Evaluation

NovaControl can now evaluate a compatible environment **one at a time, baseline first, and only what it
can actually observe**: a versioned compatibility registry decides whether an environment may be
evaluated and in which mode, readiness is judged against the live window before anything starts, and the
result is a per-game report that links to the evidence instead of asserting a score. Report:
`docs/NOVAFORGE_NF05_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-06 was not started.

**The result is negative, and that is the finding.** `games.py` registers three environments —
`disposable-window` and `offline-game-window` (both `OBSERVATION_ONLY`) and `gameplay-objective`
(`UNSUPPORTED`) — and the catalog's own summary is `2 runnable · 2 observation-only · 0 controllable`.
Validation refuses to let that be papered over: a `SUPPORTED*` entry must declare the `control` mode
**and** an available input path **and** an available objective verifier ("capture alone is not
control"), an `OBSERVATION_ONLY` entry may not declare `control`, an unsupported one may not declare a
mode at all, and **no record may claim launch support** — NF-05 never launches or installs a game.

**Readiness is a gate, not a formality.** `readiness_checks` judges 14 checks per request against the
live window — compatibility, evaluation mode, target identity and uniqueness, fresh-frame capture,
observation source, the objective verifier, the gameplay input path, the Guardian stop/cancel paths,
input cleanup, benchmark configuration, evidence persistence, the offline declaration and the exclusive
session slot — each with its evidence and, when it fails, its reason. A capability that does not exist is
`unavailable` (the objective verifier, with its reason) rather than a green row, and a required failure
**refuses the run**: there is no override in the UI and none in the API.

**An evaluation is a record around one NF-04 benchmark run, never a second runner or lifecycle.**
`evaluation.py` composes the benchmark lab over the NF-01 session manager, so one session slot, the
Guardian's stop path, NF-02 telemetry and NF-03 timeline evidence all apply unchanged. Start re-validates
server-side, requires an explicit `confirm: true`, enforces the pinned target identity, refuses (409) a
second concurrent evaluation — and still **retains** the refused attempt as `invalid` with its reasons,
because hiding an attempted evaluation is the same lie as hiding a failed one. Terminal statuses are
`completed` (data completeness, as the record's own reason says), `failed`, `aborted`, `invalid` and
`unsupported`.

**Baseline-first.** The oldest completed valid evaluation of a game/scenario/version is the baseline;
later ones are candidates compared through NF-04's own compatibility rules (scenario, budget, interval,
window geometry, operating system), which refuse an incompatible pair with the reason instead of
producing a delta. The verdict is `not_established` — NF-05 invokes no model and no policy, so declaring
one superior would be fiction.

**Honesty is literal on the wire.** Every record and report carries `objective.verified: false` with the
reason, `objective_verified: false` and `real_gameplay_control_exercised: false`; no frame payloads are
copied (the report links to the benchmark record, the session, the timeline and the telemetry) and
`missing_evidence` names whatever is absent. Nine authenticated routes in all five registration places;
the eighth Forge tab (registry, compatibility detail, readiness checklist, Validate→confirm→Start,
live card, history, report with comparison table and JSON export) is reached from an enabled sidebar
destination while **Forge Coach stays disabled and labelled NF-06**.

**Verified.** `test_novaforge_evaluation.py` **37 passed** and `test_novaforge_ui.py` **61 passed / 31
subtests**; `test_novaforge_evaluation_api.py` **12 passed** (176.72 s) through the real `create_app()`;
the NF-01…NF-04 regression added **172 passed / 97 subtests** plus **31 + 15 HTTP passed** — **328
NovaForge tests** in all; `test_route_shape_contract.py` **18 passed / 90 subtests**, `test_web_platform.py`
**45 passed / 344 subtests**, `test_web_api.py` **75 passed** (run in three `-k` groups; the file exceeds
the 600 s single-invocation limit), `test_focus_rings.py` **7 passed**; both mypy views clean over **424
files**; `docs/API.md` in sync; every static JS file passes `node --check`. Measured
(`scripts/benchmark_novaforge_evaluation.py`, deterministic capture seam): preflight **0.198 ms**, three
2 s evaluations **2139.95 / 2182.30 / 2204.94 ms** wall (50–100 ms session overrun), `get`/`history`/
`baseline`/`report` **0.001 / 0.017 / 0.053 / 0.101 ms**, restart read **0.018 ms**, snapshot **56,903 B**
for 3 evaluations (~19 KB each; ≈1.1 MB at the 60 cap). Live-verified in a browser against a real Notepad
window: readiness passed with the measured identity (`handle 1049688 · pid 32468`), Start stayed disabled
until the confirmation box was ticked, two 3 s runs completed (baseline then candidate, comparison
`Compatible` / `Not established`), the report read `Objective verified — no`, the **Open Evidence
Timeline** link opened the session's timeline, and the console held no errors. A verification pass found
two defects, each fixed: `.field { display: flex }` silently defeated the `hidden` attribute (the
not-required offline declaration stayed on screen while the DOM said it was hidden) — one global
`[hidden] { display: none !important; }` rule fixed it and the redundant `.command-palette[hidden]` rule
was deleted — and two mypy errors in the new module were fixed with real annotations. A later verification pass found two more: a readiness row could blame a window it never measured (a request refused for a bad budget reported `target_identity` as unidentified while `target_uniqueness` passed on a check that never ran), and a refused `control` attempt was retained as an `observation_only` record. Both are fixed and pinned, four report claims that had no test behind them now do, and the final tree re-ran at **350 NovaForge tests** (119 evaluation + panel, 28 HTTP through the real `create_app()`, 217 NF-01…NF-04 + platform, 49 NF-01…NF-04 HTTP and route-contract; both mypy views clean; `docs/API.md` in sync) with a live pass repeated against a fresh server on 8001 after a stale one was found still answering with the pre-fix build.

**Limitations.** No environment is controllable and no objective verifier exists, so real gameplay input
was **not** exercised and no objective was verified; no game was launched and none was evaluated (the live
runs observed a disposable Notepad window, and every artifact says so); the offline/single-player
classification is operator-declared rather than probed; one evaluation at a time; retention is 60
records; capture is primary-display and window-cropped; and the full repository suite was not run in one
pass.

## NovaForge NF-06 — Forge Coach and controlled experiments (2026-10-18)

NF-06 is delivered: `novaforge/coach.py` reads what NF-01…NF-05 recorded and returns evidence-backed
findings, an earliest-recoverable-error *candidate* that never claims causation, and **14** declared
recommendation rules ranked by severity and evidence strength; `novaforge/experiments.py` turns a
recommendation into a controlled experiment (`repeat` or single-variable `configuration_change`) whose
approval is bound to the configuration digest, whose preflight is revalidated at run time as a refusal, and
whose verdicts (`improved` / `regressed` / `inconclusive` / `not_comparable`) always report
`gameplay_claimed: false` and `objective_verified: false`. Twelve routes in all five registration places,
a ninth Forge tab plus the enabled **Forge Coach NF-06** sidebar destination, `docs/API.md` in sync, **425
NovaForge tests** and both mypy views clean over 426 files; a full write-up with the measured figures and
the eleven defects fixed along the way is in `docs/NOVAFORGE_NF06_REPORT.md`. **Verdict: PASS WITH
LIMITATIONS** — no controllable environment and no objective verifier exist, and NF-04 cannot certify a
delta across a budget or interval change, so a cross-basis experiment is always reported per arm.

An acceptance pass over NF-06 (2026-10-18, after the live run) found and fixed four more defects: the
verdict's “≥2 eligible runs per side” gate counted *attempts*, so an arm with two tries and one invalidated
run could claim `improved` from a single value (it now counts eligible runs); a run-time readiness refusal
was a dead end (it moved the record to `blocked`, which `approve` refused and `run` did not accept — the
approval is unchanged, so the same approved experiment can now be retried once the window is back, while a
proposal blocked for its own validation errors still never runs); the refusal reasons were not rendered
after a reload (the card now shows “Why the run was refused”, and Run stays available for the retry); and a
machine-speed-dependent test pinned a 2 s arm against a 20-frame validity floor. Verified by
`tests/test_novaforge_coach.py` (47 tests) + `tests/test_novaforge_ui.py` (86 tests) together
**133 passed / 60 subtests**, the NF-06 HTTP suite **9 passed**, NF-01's API suite **31 passed**, both mypy
views clean, and the served panel re-checked live. See `docs/NOVAFORGE_NF06_REPORT.md` §13a for the exact
results and §14 for the checks that could not be completed.

## NovaForge NF-01…NF-06 independent verification (2026-10-19)

A cross-phase audit re-checked every requirement the six phase reports claim, against the tree and a live
application. **Verdict: PASS WITH LIMITATIONS** — every claimed capability is implemented and evidenced;
the three capabilities nobody has (gameplay input, an objective verifier, a game launch) are reported
UNAVAILABLE rather than approximated. Full report: [NOVAFORGE_VERIFICATION.md](NOVAFORGE_VERIFICATION.md).

Evidence: **126/126 test files executed — 4,527 passed, 3,488 subtests, 0 failed, 12 skipped**; NovaForge
alone **425 passed / 183 subtests** in 10 files; both mypy views clean over **426 files**; `docs/API.md` in
sync; `node --check` clean on 13 JS files; and a **25/25-step live pass** on a fresh server (pin a real
window → session with 6 fresh frames → telemetry/timeline → stop with `verification.unverified` → benchmark
completed → observation-only evaluation → Coach findings → experiment refused before approval, then
approved by digest and run to an honest `inconclusive`). The panel rendered the same evidence with zero
console messages.

One integration defect was found and fixed: the evaluation and audit stores staged writes under a fixed
`<name>.tmp`, so two processes (two app instances, or two test runs) collided with `WinError 32`; both now
stage uniquely named files like `persistence/json_store.py` already did, and **four new regression tests**
pin that another writer's stage is never touched and a failed replace leaves no stage behind. They were
mutation-tested: forcing the shared stage back reproduces `PermissionError [WinError 32]` for both stores.
The NF-06 report's unmeasured "route-contract tests do not finish" implication was corrected with measured
timings (46.1 s / 28.0 s per test). No test was skipped, weakened or deselected, and NF-07 was not started.

**Go/no-go: NO-GO for the next phase and for the game-by-game campaign.** The observation → telemetry →
evidence → benchmark → evaluation → Coach → approved-experiment chain works and is evidenced end to end, but
scene interpretation, decision/action proposal and an independent objective verifier do not exist, and
there is no target-validated input path (`INPUT_PATH_AVAILABLE = False`); the action budget is stored but not
enforceable. The requirement matrix, data-flow trace, gameplay-readiness audit and unverified list are in the
report.

*Superseded in part (2026-10-20):* NF-07 delivered the target-validated input path and the independent
objective verifier, and the budget is enforced at execution. The NO-GO now applies to what is still absent:
scene interpretation and a decision/action proposal pipeline (NF-06 recommends experiments, not actions), plus
any objective kind beyond a window title.

### Sidebar consolidation (2026-10-20, correction found in the live page)

`Evidence NF-03`, `Benchmarks NF-04`, `Evaluation NF-05` and `Forge Coach NF-06` were four extra sidebar
entries that all opened the same `novaforgePanel` as `NovaForge` itself. They are deleted, together with
their `data-forge-*` click hooks in `js/novaforge.js` and the unused `.nav-item.planned` CSS; the sidebar now
has one NovaForge destination and the nine phase tabs inside the panel.

Deleting them exposed why the duplication mattered: the tab strip scrolled horizontally instead of wrapping,
so `Benchmark Lab`, `Game Evaluation`, `Evidence Timeline` and `Forge Coach` sat past the visible edge. With
no sidebar entry left for those phases, an off-screen tab was an unreachable feature. `.forge-tabs` now
wraps (two rows, `scrollWidth == clientWidth`), and `test_every_phase_tab_is_reachable_without_horizontal_scrolling`
plus the tightened destination tests pin both facts. Verified live in a browser: 12 nav items with one
NovaForge entry, nine tabs, each activating its own view. `tests/test_novaforge_ui.py` 87 passed / 49
subtests; `tests/test_web_api.py` 75 passed / 72 subtests; `tests/test_web_platform.py` 45 passed / 356
subtests — all exit 0. This changes presentation only — the
requirement matrix, data flow and the NO-GO verdict below are unchanged.

## NovaForge NF-07 — guarded action path & objective verification (2026-10-20)

NF-07 supplies the two halves every earlier Forge phase had to report as missing — the acting half and the
verifying half — and refuses the confusions the readiness audit called out. `novaforge/actions.py` defines
four bounded action kinds (key tap, hold, click, move) under one `ActionPolicy`, a digest bound to the
session **and** the action **and** the pinned window's handle/pid, and an `ActionRunner` whose only path to
input is the desktop package's `InputGuard` (so every press has a release on success, error, cancellation,
timeout, stop and target loss). `novaforge/objective.py` verifies by reading the OS (`window_title`) and
nothing else: `verified_success` / `verified_failure` / `unknown`, and only the first can complete a
session. The manager keeps the three distinctions: a **plan** injects nothing, a **refusal** is `denied` and
never consumes the action budget (now enforced at execution), and an **execution** is not a success.
Approval is revalidated immediately before injection (identity, geometry, foreground), a vanished or
replaced window pauses instead of injecting, and Guardian cancel/emergency stop interrupts input already in
flight. Five routes (`objective`, `actions/plan`, `actions/execute`, `verify`, `verification`) in all five
registration places; `docs/API.md` in sync; the Guardian tab gains a **Gameplay Objective & Actions** card,
and the panel's status/limits/roadmap copy was corrected — it still told a reader there was "no verifier"
and that the action budget could not be enforced.

**Accepted on real hardware, not a stub.** `scripts/novaforge_gameplay_acceptance.py` launches its own
disposable window (`scripts/forge_harness_window.ps1`, which retitles itself to `READY` only when it receives
a key press) and asserts 15 steps: target pinned, plan sends nothing, a mismatched digest denied, the
approved digest injecting exactly one press/release with nothing held, the verifier reading
`NC FORGE HARNESS - READY` from handle + pid, the session reaching `COMPLETED/objective_verified`, a
Guardian cancel interrupting a 1500 ms hold in **253.7 ms**, an `Esc` through the same guarded path closing
the window → `PAUSED/target_lost` with the next action refused, and an idempotent emergency stop with
cleanup `3 / 3`. `scripts/novaforge_live_workflow.py` repeats the chain over the live HTTP API (10/10) and
the same flow was driven through the panel in a browser: badge `VERIFIED SUCCESS`, evidence naming the
window, action log `executed`, input cleanup `1 / 1`.

Building it against a real window found **three defects no unit test could see**, each fixed and pinned by a
mutation-checked test: a cancelled capture exchange left an unread reply on the worker's pipe so the next
`find` answered for the wrong request (a cancelled session could not re-validate its window); a stop
request was permanent because the guard captured its `InputStop` at construction, so one abort made every
later action — including the next session's — abort instantly; and a Guardian abort could not interrupt an
in-flight hold because it queued behind the lock the action held, while input cleanup reported the process's
lifetime press totals as a per-session number (`2 / 2` for a session that tapped once).

Report: `docs/NOVAFORGE_NF07_REPORT.md`. **Verdict: PASS WITH LIMITATIONS** — only a window-title or a
declared game-state artifact objective is checkable, input is limited to the declared gameplay keys, nothing
launches a game, and anti-cheat and per-game policy remain unproven; the action path was accepted against a
disposable window, not a commercial game.

### NF-07 → NF-05 integration pass (2026-10-21)

The audit's remaining gap — an evaluation that could neither act nor verify — is closed. `mode: "control"`
on `POST /novaforge/evaluations` now parses one operator-authored objective and action plan, judges the
objective/plan/budget/platform checks during preflight, mints a **single-use approval bound to the plan
digest**, attaches the objective to the session it starts, and executes each action through the same
`plan_action` → `execute_action` path the Guardian tab uses. The `artifact-harness` environment declares
`control` (Windows-only, disposable), the `controlled-objective` benchmark scenario measures
`objective_success` / `completion_time_seconds` / `actions_executed` from the session's own verdict, and the
registry's capability blocks are overlaid with the live manager's report (a declaration is kept under
`declared`; it is never mistaken for live capability). The ending rule is documented in
`docs/NOVAFORGE_NF07_INTEGRATION_GAP_AUDIT.md` §11: a plan's own `action_budget` ending and an
`objective_verified` close are both completed controlled runs, an external stop is aborted, and an undecided
run is inconclusive — never success. The frame floor no longer marks a fast decided success invalid, but a
decided run still needs one fresh frame. **No planner was added**: observation-only is still the default,
no real game was launched or controlled, and the real-game verdict remains NO-GO.

The same path was then driven end to end over HTTP by
`scripts/novaforge_controlled_evaluation_acceptance.py`, which starts its own isolated server and disposable
harness: preflight → digest approval → refusal without a digest and for another plan's digest → approved
execution → `verified_success` with `objective_success 1.0`, `actions_executed 1`, a recorded timeline and a
resolved report. **15/15 steps, exit 0**, repeated four times. That run found two real defects, both fixed:
the control runner executed before the session's own observation loop had confirmed the target (a race that
could refuse the first action), and the PowerShell capture/probe helpers were spawned with a console window
that stole the foreground from the guarded target — the same symptom, and the reason the acceptance run was
intermittent. Both now wait/spawn without a console (`_await_target_validated`, `CREATE_NO_WINDOW`), each
pinned by a test.

### Controlled-run UI in the NovaForge panel (2026-10-21)

The controlled chain is reachable from the panel. The Evaluation tab gains a **Mode** selector
(`observation_only` default / `control`), an objective editor (kind, comparison, value, artifact
path, dotted pointer, maximum age), an **operator-authored action plan** (key, hold, click, move)
with per-row editing, the environment's declared `ActionPolicy` shown as keys/buttons/max-hold/
max-actions, an action budget, and an approval checkbox bound to the digest the preflight issued.
Start is disabled until readiness passes, the configuration signature matches, consent is given —
and, in control mode, the preflight's own `approval.digest` exists; the payload echoes that digest
and never mints one. A start that fails ambiguously is never re-posted: the panel adopts a
`running` record whose `plan_digest` matches and polls it.

The ending is rendered as the verifier's, not the action log's: the active card and the report
show the verdict with its tone and reason, the six control stages separately, each approved
action with its status, and the measured metrics where an unmeasured row says `Unavailable —
reason` instead of `0`. `completed · objective verified` requires `objective.decided` (full
record) or `objective_verified` (history row); otherwise the run reads `objective inconclusive`.
Observation-only keeps `completed · data complete` and its own confirmation.

Driving the served UI found three defects, all fixed and pinned: an edited plan row kept its old
summary (now updated in place); the refactor had dropped the observation-mode confirmation from
the gate (caught by `test_start_requires_readiness_and_an_explicit_confirmation_for_this_exact_config`,
the guard now requires consent in both modes); and a decided run left `refusal` at `pending`
(`_run_control` now closes it as `not_applicable`). Two live runs through the browser against
`NC FORGE HARNESS` both ended `completed · objective verified` with a digest-bound approval, one
executed key, `objective_success achieved` and the verdict quoting the window title; the
observation-only workflow was re-checked in the same session. `tests/test_novaforge_ui.py` is
104 passed / 61 subtests (16 new, behavioural and DOM-rendered), both mypy views are clean and
`docs/API.md` is in sync (no route changed). Report: `docs/NOVAFORGE_CONTROLLED_UI_REPORT.md`.
**Verdict: PASS WITH LIMITATIONS** — the UI is no longer a blocker to a first controlled game
evaluation; the missing decision pipeline, the two objective kinds a real game does not announce,
the single controllable environment and the unproven anti-cheat policy remain.

## NF-08 — observation, screen-text objectives and the closed loop (2026-10-21)

**PASS WITH LIMITATIONS.** The two blockers NF-07 named are delivered, and both are exercised live
rather than declared. `novaforge/observation.py` builds one structured, timestamped observation whose
status (`observed | degraded | stale | unavailable`) is the whole contract: a stale frame, an unreadable
window or a screen with nothing interpretable is never actionable, and a readable **title** counts as
text that was read, with every absent source named in `uncertainty`. `ocr_text` is now a verified
objective kind: a fresh frame is captured and cropped to the target, text is read off it with the same
Windows OCR engine the vision layer uses, an optional region bounds the evidence, and the verdict is
**never given an invented confidence** — the engine reports none, so recognised words may decide while an
empty reading cannot prove `absent`. `novaforge/policy.py` + `closed_loop.py` add a bounded loop that
decides one action at a time and executes it through the session's existing plan/digest/Guardian path;
its one shipped policy is a deterministic navigation rule whose capability says `model_backed: false`.
The loop stops on a stale observation, a lost target, a refused plan, the budget, the deadline or an
operator cancel, and `completed` requires the verifier — a `verified_failure` is final only after an
action, because before one it is the starting state. Two routes (`POST …/loop`, `POST …/loop/cancel`)
are in all five registration places, `/novaforge/capabilities` reports the pipeline and its honest
limits, and the Guardian tab gains the OCR objective fields and a Closed Loop card. **73 new tests**
across the loop/observation/policy module (47) and the panel (6) plus the OCR verifier and HTTP paths;
the NovaForge suites are 313 passed / 75 subtests, gameplay HTTP 11 / 10, route contract 18 / 90,
benchmark 75 / 111, evaluation 76 / 34, `test_web_api.py` static subset 3 / 12, both mypy views clean
over 431 files, `docs/API.md` in sync. **Live, on real hardware:** a disposable WinForms harness was
driven with one injected `space`; the OCR verifier read `RECEIVED 1 KEY(S)` from a fresh frame and the
session completed `verified_success` in 5.96 s through the served panel, with the API reporting the same
verdict from its evidence. Limitations: the policy is not a game brain, no vision model is wired into
observation, silent OCR cannot prove absence, the target must be visible on the primary display, one
loop runs per session, and the preview screenshot tool could not composite the page (verified textually).
Report: `docs/NOVAFORGE_NF08_REPORT.md`.

## NF-09 — vision-model integration and evidence-grounded state interpretation (2026-10-22)

**PASS WITH LIMITATIONS — the integration is implemented and exercised; live inference FAILED on this
hardware.** NF-08 left one seam open: `ObservationBuilder` accepted a `describe` step that nothing
implemented, so `/novaforge/capabilities` said `vision_model: false` on every machine. `novaforge/visual.py`
fills it through the EXISTING vision provider — `provider_supports_vision` (Ollama capability metadata,
registered cloud presets) decides what may see, `vision/manager.py` and the persisted `vision_llm`
namespace choose the model, and `_load_image_base64_for_vision` prepares the frame — so no second model
registry, HTTP client or capability gate was added. A model answer becomes a typed, versioned
`VisualInterpretation` (v1) that names its frame and target, the provider and model, the latency, the
attack surface it ignored, its evidence refs and its uncertainty; `confidence` stays `null` (a self-rated
number is kept only as `reported_confidence`), a claimed title or `text_visible: false` that contradicts
OCR is recorded as a **conflict** rather than resolved, and action-shaped fields are dropped and reported.
Stale (>2 s), clipped and unavailable frames are refused BEFORE any inference; the frame is cropped by the
existing capture worker, downscaled by the existing preparation, byte-capped, and awaited under a deadline
with a two-entry frame cache. `POST /novaforge/sessions/{id}/vision/interpret` is read-only and returns the
interpretation beside measured evidence; `/novaforge/capabilities` reports `vision_interpretation` with
the model, deadline and an exact reason when unavailable. The Guardian tab gains a compact **Describe
Frame** section that labels the answer a model claim, never evidence, and cannot act.

**Two defects were found by verification and fixed.** Wiring the describer into the bounded loop
unconditionally cost **24.3 s for a one-action loop** (12 s description cap plus action/verify) and broke
the NF-08 20 s-deadline acceptance test; the loop now observes measured evidence only
(`describe=False`) and the test class runs in **3.44 s** again — the read-only endpoint is the deliberate
way to ask a model. An **empty** model answer was classified `degraded` ("answered without a usable
structure"), which claims an answer that does not exist; it is now `unavailable` with the reason.

**Live, on real hardware:** Ollama served `qwen3-vl:4b` (3.30 GB, CPU), the gate reported vision, and
two attempts were made through the production endpoint against a fresh `NC FORGE HARNESS` crop.
Attempt 1 (1200-token budget, 280 s): 1235 prompt tokens, 46.7 s prompt eval, 1200 decoded tokens at
8.10 tok/s, **194.9 s, empty answer**. Attempt 2 (2000 tokens, 720 px, 295 s): **timed out**. A
direct short-prompt probe of the same model read the harness text and returned JSON in 54.2 s, so the
model can see; its reasoning does not fit the reply budget on this CPU. **Live inference: FAIL** — no
interpretation was produced and none is claimed. Tests: `test_novaforge_vision.py` **46 passed**;
NovaForge core/API/gameplay/UI/vision/loop/timeline **417 passed / 88 subtests**; NF-04/05/06
**209 / 164**; vision + route contract **160 / 107**; `test_web_api.py` + `test_web_platform.py`
**120 / 437**; both mypy views clean over **432 files**; `docs/API.md` in sync; `node --check` clean. The
full repository suite was not run in one pass. The page was re-checked live after a reload: the NF-09
roadmap row rendered and the Guardian tab read `Visual interpretation: qwen3-vl:4b via llm:ollama ·
a model description is a claim, not evidence` with no console errors; the Describe Frame click was not
re-run live because the known inference takes up to 295 s (the endpoint was exercised twice). Report:
`docs/NOVAFORGE_NF09_REPORT.md`.

## NF-10 — adaptive gameplay policy and evidence-based evaluation (2026-10-22)

**PASS WITH LIMITATIONS.** NF-10 replaced neither the loop nor its gates; it added a **state-dependent
policy** and the baseline to measure it against, on a multi-state version of the disposable harness.
`scripts/forge_harness_window.ps1 -Task stages` exposes a title-anchored state machine —
`STAGE IDLE --A--> STAGE ARMED --B--> STAGE COMPLETE`, with `FAULT --R--> IDLE` as recovery — so the same
correct action is never always correct and the next action depends on what the previous one caused. The
default `ready` task is untouched, so the NF-07/NF-08 acceptance still passes unchanged.

`HarnessStagesPolicy` (v1) reads the stage from the measured title, chooses that stage's key, refuses on
stale/unreadable states and after a stall, and leaves COMPLETE to the verifier. Its proposals carry the
action, reason, evidence refs, expected next title, policy id/version, uncertainty and `model_backed`.
Vision is a **fallback only**: a model description is consulted only when the title states no stage, must
be a structured conflict-free claim, and the decision is then labelled model-backed. `FixedKeyPolicy` is
the baseline: one key on every observation, no state reading. `LoopResult` now records policy version,
model-backed provenance and per-step observation age, decision latency and evidence count;
`novaforge/policy_eval.py` turns those results into trial rows and aggregates — it runs nothing and makes
no verdict. The Forge closed-loop card gains a policy selector and reports the policy, its version and
whether any decision was model-backed.

**Live acceptance** (`scripts/novaforge_policy_acceptance.py --trials 3`, real window, real injected keys,
real verifier, identical limits and a fresh window per trial): the candidate **3/3 verified_success**, two
actions and two observed transitions each, 1.965/2.276/2.366 s; a controlled-failure recovery trial
**verified_success** from `FAULT` in three actions and 2.695 s; the fixed baseline **0/3**, one action,
verified failure in `FAULT` at 1.53/1.59/1.10 s. Delta in success rate +1.0; the candidate is slower
because it takes more actions, which the task requires. The adaptation metric is strict: trials where the
policy DECIDED DIFFERENTLY after a state change are **3/3 candidate vs 0/3 baseline** — the baseline moved
IDLE→FAULT with its own wrong key and never made a second decision, which is not a response. N=3 on a
deterministic task: no significance claim, raw rows preserved. **No live model-backed decision exists** — NF-09's CPU inference failure stands, so
`model_backed_trials: 0` and the model-backed-policy verdict is FAIL. The run found and fixed a real input
defect: the key table was generated uppercase while `normalize_key` lowercases, so only a/s/d/w letters
worked — `b` and `r` were "not a key this build knows". Also fixed: NF-08's "failure after an action ends
the run" rule now yields to a multi-step policy (default preserved), a policy stop with a failing verdict
is reported `failed` not `stopped`, and the transition metric read the wrong observation shape (then, on
review, credited the baseline with adapting merely because its own wrong key changed the state — it now
requires a changed second decision).

**Verification pass (same day) closed three gaps the phase's own requirements name.** The loop had no
**decision timeout** — `policy.propose()` was awaited unbounded while the observation and verifier had
limits — so one hung policy could hold the run and the operator's Stop indefinitely; a cancel during the
wait was also unattributable. `LoopLimits.decision_timeout_seconds` (default 10 s, validated) bounds the
decision, a spent bound stops the run, and a cancel that arrives meanwhile is reported as `canceled`. A
**policy fault escaped the loop**: only `PolicyUnavailable` was caught, so a raising policy, a malformed
answer (no action/kind/reason, or a bare dict) or a raising planner/executor propagated out of `run()`;
the answer is now validated before planning and every such fault is recorded as `error` with the fault
named and nothing executed. **§8 exposure was incomplete**: the panel showed plan/execute status but not
the observed state, decision reason, evidence refs, expected outcome, uncertainty or verifier reason, and
exposed no metrics or trial history. Each step now renders all of those, the verifier's own verdict is
quoted separately from the loop's stop reason, and a **Trial history** card shows per-policy aggregates
and the last five rows — refusals and inconclusive runs included — from the new read-only
`GET /novaforge/trials`; `POST .../loop` also returns `trial` and `policy_summaries`. Aggregates come
from `policy_eval`, records are capped at 50 and labelled `durable: false` (process-local), and a metric
with no samples is omitted, never printed as zero. Tests: policy **33 passed**, policy/loop/gameplay/API
**253 / 26**, desktop/UI/vision/timeline **340 / 121**, route/contract/API-reference **60 / 413**; both
mypy views clean over **433 files**;
`docs/API.md` in sync (323 routes); `node --check` clean. The full repository suite was not run in one
pass. Report: `docs/NOVAFORGE_NF10_REPORT.md`.

## NovaForge NF-12 — game discovery & launch workflow integration (2026-10-23)

NF-11's catalog and launch lifecycle are now reachable from the workflow that already exists: a
**Game Library** tab in the NovaForge panel (search, per-title evidence, `Preview Launch` →
`Approve & Launch`, close, attach), five `/novaforge/library*` routes, and `launch <game>` /
`is <game> installed` in chat. `/command/plan` and `/command/execute` route a game phrase through the
same verified path, so one single-use token gates a launch whether it came from chat, the Quick Command
tab or the library. The new surface exposes the four launch facts separately — requested, process,
window, verified — and reports capture availability with `implied_by_launch: false`; a discovered
row only says `tested` when this service actually started and verified that title.

**Live, on this host:** the catalog read 12 titles (3 launchable, 1 running, 5 missing, 3 runtime);
`/ask` answered "already running" from Freedom Fighters' row and returned a concrete launch plan for
Shadow Fight Arena with no process started. A library preview → approve launched SFA (pid 25520,
window verified), a graceful close confirmed its exit; `/command/plan` → `/command/execute` repeated
the cycle (pid 30816); replaying a consumed token returned 403 with nothing launched. The preview also
refuses a second game while a test-owned instance is still tracked (`ANOTHER_GAME_OWNED`, no token,
live-checked against GTA V while SFA was owned, then the owned game was closed and its exit confirmed).
The panel then
rendered 12 rows, previewed SFA, approved through its own button (pid 33168, all four stages true) and
closed it, with no console errors. Every launch stayed inside the existing memory gate (2.37–3.08 GB
free, 80–85 % used); GTA V was not launched.

**Tests:** `test_novaforge_library.py` 40 passed / 19 subtests; `test_novaforge_library_ui.py` 13
passed; launcher/library/library-ui **105 passed / 22 subtests**; application/desktop/JARVIS
**125 passed / 49 subtests**; web/API/route/UI/library group **347 passed / 627 subtests**; both mypy
views clean over **436 files**; `docs/API.md` in sync (328 routes); `node --check` clean. Verdict
**PASS** — the catalog, the plan/execute token path and the library surface share one launch service,
and a launch, a running instance and a capturable frame stay three separate claims. Report:
`docs/NOVAFORGE_NF12_GAME_WORKFLOW_INTEGRATION_REPORT.md`.

## NovaForge NF-13A — embedded game host (2026-10-24)

A dedicated NovaForge dashboard tab now hosts a REAL native game window inside the panel
(`gui/game_host.py` + `novaforge/embedding.py`): the NF-12 catalog and `GameLaunchService` are reused for
launch and close, `(pid, start_time, hwnd)` is tracked and re-checked while embedded, seven host states
are distinguished, and embedding, capture and gameplay are reported as separate axes — a verified parent
is never a verified frame, and no browser panel can host an HWND. **Live:** the disposable window
embedded, resized, focused, detached and restored (parent verified by read-back); **no installed game
could be embedded** — the lightweight titles open borderless-fullscreen, which the host refuses by
design, and hosted-window capture is unavailable on this host. Tests: 60 mocked host tests + 8 GUI tests;
both mypy views clean. Verdict **PARTIAL** — the host is real, exercised and tested; the game half is
blocked on a windowed instance, which is the operator's choice, not host code. Report:
`docs/NOVAFORGE_NF13A_EMBEDDED_GAME_HOST_REPORT.md`.

## NovaForge NF-14 — game embedding compatibility & recovery (2026-10-24)

`novaforge/compat.py` classifies a title's embedding and capture compatibility from EVIDENCE, keeping the
two axes independent, and the host now recovers from window events instead of drifting: a
self-minimized/hidden/re-parented/recreated window is detected and either restored or reported
`SUPPORTED_WITH_LIMITATIONS`, a failed restore stays retryable, a reused HWND is never reported as the
game's window, and a corrupt persisted row cannot crash the panel. A verification pass fixed twelve such
defects, each pinned by a test. **Live:** SFA `UNSUPPORTED` with zero native writes and a recorded
fallback; the disposable fixture `SUPPORTED`, embedded (parent verified), resized, closed,
`process_exited`, cleanup `changed: false`; hosted-window capture failed and the record says
`capture: unavailable`. Tests: phase **110 passed** (embedding 100, GUI 10); host/GUI/capture/desktop-
input/`test_novaforge` **289 passed / 34 subtests**; library/launcher **105 passed / 22 subtests**; both
mypy views clean. Verdict **PASS WITH LIMITATIONS** — refusal, recovery and reporting are verified;
embedding a real game remains unproven. Report:
`docs/NOVAFORGE_NF14_GAME_EMBEDDING_COMPATIBILITY_REPORT.md`.

## NovaForge NF-15 — unified game observation (2026-10-25)

Observation now has ONE pipeline and a record instead of an ad-hoc frame fetch. `novaforge/observer.py`
binds a target by title + pid + process start time + handle, re-reads that identity every tick, captures
through the SAME capability router a session uses (`manager.capture_observation`), validates every frame
with the existing `inspect_frame`/`validate_frame`, and records one of three honest statuses:
`observed` (a validated frame — the only one the panel may show as a live frame), `rejected` (a frame
existed and the verdict refused it; the file is deleted) or `unavailable` (no frame: minimized, hidden,
missing, timed out or failed), with `None` for every unmeasured figure. A minimized or hidden target
pauses without capturing; restore resumes automatically; a user pause never does; a recreated window with
the same pid is re-bound, a different process is never adopted, and an exited process is terminal
(`process_exited`) rather than a missing window. Scheduling is one bounded loop (interval clamped
0.25–5 s, one capture in flight, probe/capture/identity/stop timeouts, 120 history rows, 12 frames per
session, 3 sessions), and the measured rate, latency and scheduling delay are reported as measured — a
slower capture reports the rate it achieved.

Seven routes (`GET /novaforge/observation`, `/start`, `/pause`, `/resume`, `/stop`, `/observe`,
`/frame`) are registered in all five places with `docs/API.md` in sync. The Mission Control panel gains a
**Unified Observation** card: target/interval/label, state-driven Start/Pause/Resume/Stop/Observe Once,
engine facts (target identity, window state, backend, dimensions, rate, latency, delay, failures,
counts), a bounded read history that keeps refusals, and a frame panel that starts hidden with no `src`,
is fetched only after validation, and says **“validated now”** only while observing and fresh (≤ 5 s) —
otherwise it is explicitly a record. The card states that reading a window is not understanding or
controlling it.

**Live** (`scripts/novaforge_nf15_observation_probe.py`, memory gate 3.88 GB free / 74.8 % used, then
2.01 GB / 86.9 %): Shadow Fight Arena (pid 6540, start pinned, `UnityWndClass`, 2880×1800, DPI 192) was
launched through the NF-12 token path and observed at a requested 0.5 s interval — **4/4 validated
frames**, backend `gdi_display` then `printwindow`, one frame at 6.33 MB non-blank, achieved **0.838 Hz**,
latency average **433 ms** (max 447), scheduling delay average 680 ms; minimizing the window paused it
(`target_minimized`, **0 frames** captured while unavailable); restoring resumed it in **1.59 s**; stop
left **0 frames** after the wait; the game was closed gracefully (`CLOSED`, process confirmed gone) and
observation stayed `stopped`. A previous run recorded the refusal path: two ticks rejected as **blank**
(PrintWindow answered a solid fill while the game was not foreground) with the files deleted, then a
validated 2880×1800 window-surface frame.

**Tests (verification pass):** `test_novaforge_observation.py` **49 passed**; `test_capture_backends.py`
**55 passed**; `test_novaforge_ui.py` **133 passed / 75 subtests** (8 Node-executed observation-logic
pins); capture/Forge/vision/route group **194 passed / 90 subtests**; web/desktop group **154 passed /
92 subtests**; gameplay/API/embedding/launcher group **234 passed / 18 subtests**; UI/application/library
group **237 passed / 119 subtests**; both mypy views clean over **440 files**; `docs/API.md` in sync;
`node --check` clean. The pass found and fixed seven defects — a mypy regression, a clipped-frame note
lost through the capture router, a failure-record count lag, a duplicate-loop race after a terminal
failure, the missing window-state fact, a non-Windows identity probe that reported a live process as
exited (it now raises, which the observer records as `unknown`), and a timing-dependent session-isolation
assertion that failed when the observation file ran alone — each pinned by a test. **Post-fix live:** a disposable
painted window (no game launched, `printwindow`, 1312×918, 25–33 ms capture) validated 2/2 frames at a
1.0 s interval (**0.996 Hz** measured), paused `target_minimized` with **0 new frames**, resumed in
**0.54 s**, and stopped with its counts frozen for 2.5 s. Verdict **PASS WITH LIMITATIONS** — one
fullscreen Unity title (game runs recorded before the fixes), ~0.84 Hz on this laptop, live focus-loss
and window recreation `NOT_TESTED`, hosted-window capture still unavailable.
Report: `docs/NOVAFORGE_NF15_UNIFIED_GAME_OBSERVATION_REPORT.md`.

## NovaForge NF-16 — game state understanding (2026-10-25)

A frame becomes a **typed state record** instead of prose: `novaforge/state.py` extracts labelled HUD fields through OCR, classifies each *reading* (recognised / unreadable / absent / unsupported), selects a declared HUD profile **with a version**, and attaches the observation identity and freshness every field rests on. Ambiguity is a first-class `unknown` — an unreadable value is never rewritten as zero, and an absent marker proves neither success nor failure. Profile mismatch is detected rather than assumed compatible. Fixture HUDs only: no commercial-game profile was validated. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF16_GAME_STATE_UNDERSTANDING_REPORT.md`.

## NovaForge NF-17 — objective and progress understanding (2026-10-25)

The objective now has a **type** and an evidence trail: a typed objective model, evidence-backed discovery, progress tracking, and completion/failure verification with bounded history, a panel card and an offline evaluation. Completion is claimed only from evidence that says so. Live-game evaluation `NOT_TESTED`. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF17_OBJECTIVE_PROGRESS_REPORT.md`.

## NovaForge NF-18 — game-specific knowledge and memory (2026-10-25)

Game knowledge is **evidence-first and expiring**: a typed knowledge model over the existing memory subsystem, durable game-scoped storage, explicit verification and contradiction rules, freshness that ages a claim instead of trusting it forever, a retrieval API and a panel card. A stored belief keeps its provenance and can be contradicted by later evidence. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF18_GAME_KNOWLEDGE_MEMORY_REPORT.md`.

## NovaForge NF-19 — game control interface (2026-10-26)

ONE typed, bounded, cancellable and observable input operation at a time, through the desktop package's existing `InputGuard`, so a press has a release on success, error, timeout, cancellation and target loss; effect verification is **not implemented by design** (NF-21 owns it). Live-verified on the disposable Windows harness window (**20/20 checks**, run 5, no game launched). Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF19_GAME_CONTROL_INTERFACE_REPORT.md`.

## NovaForge NF-20 — game planning and action selection (2026-10-26)

A goal becomes a **typed, bounded, evidence-grounded plan** wired to NF-19, exposed over HTTP and the panel: a plan states its preconditions and the evidence it expects, so an unverifiable step is a bug rather than a default. Two independent verification passes found and fixed **five defects**. The only shipped plan rule is the NF-17 labelled fixture, so this is not a game brain; live gameplay planning `NOT_TESTED`. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF20_GAME_PLANNING_REPORT.md`.

## NovaForge NF-21 — outcome verification and bounded recovery (2026-10-26)

The loop closes both ends. A verifier distinguishes **executed** from **completed** and refuses to pass on "actions exist", judging a run by where each step **ended up** (a retried success is a success, with the failure kept in `outcomes`); a step that never ran is `INCONCLUSIVE`, never a pass. Recovery is bounded and declines the retries that cannot work — a destructive action, an irreversible repository step, a refusal, a missing dependency (retry cannot install a package). Live verification `NOT_TESTED`: no game has a verified observable mapping. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF21_OUTCOME_VERIFICATION_RECOVERY_REPORT.md`.

## NovaForge NF-22 — first bounded autonomous gameplay (2026-10-26)

Observe → decide → act → verify → recover runs as ONE bounded loop over the NF-16…NF-21 stack, with every limit, gate and safety stop the phase requires: budget, deadline, cancellation, target loss, stale observation and a refused plan all end the run rather than being retried into. **38 user-level steps** pass through the served application. All of it is on **simulated evidence** — live gameplay is `NOT_TESTED`, and the report says so wherever the distinction matters. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF22_FIRST_AUTONOMOUS_GAMEPLAY_REPORT.md`.

## NovaForge NF-23 — real-game compatibility and observation (2026-10-27)

Observation against a **real window**, and an honest account of what it cannot see: a ten-stage observation ladder where each stage rests on its own evidence, eight live states on the surface (one label each, none borrowed), capture-backend routing with frame validation, target identity pinned by pid + process start time + handle, freshness and lifecycle, and a dark-frame corruption fix in which **two independent reads must agree** before a blank frame is served as a dark read. The whole path is served on `/novaforge/capabilities?title=…` and mirrored in the panel. **Verdict PARTIAL PASS** — implementation and automated verification pass; the live half is **BLOCKED** on a safe installed offline title that starts (**B-01**). Report: `docs/NOVAFORGE_NF23_REAL_GAME_COMPATIBILITY_REPORT.md`.

## NovaForge NF-24 — real-game state understanding and objective recognition (2026-10-27)

What screen is this, is a change to it **a fact yet**, and which objective does that close — each with its evidence: a scene model (`menu/loading/gameplay/pause/death/victory/defeat/unknown`) where `observed` requires a declared profile rule over a **recognized** field while a generic cue is only `inferred`; N-of-M temporal confirmation where a repeated observation id can never count twice; contradictions recorded rather than resolved; profile compatibility checks; and false-positive / false-completion tests. **Verdict PARTIAL PASS** — no commercial-game profile was validated (**B-01**). Report: `docs/NOVAFORGE_NF24_REAL_GAME_STATE_UNDERSTANDING_REPORT.md`.

## NovaForge NF-25 — real-game objective execution and progress validation (2026-10-27)

One bounded real-game task through the existing NF-19 → NF-22 pipeline, judged from **evidence** rather than from dispatch: `tasks.py` refuses to start without an objective, a **verifiable** success condition, an explicit evidence requirement, permitted action kinds and budgets inside the supervisor's ceilings; **ten preflight gates** refuse by name; completion is `verified_completion` only when the run ended `objective_completed` **and** the declared evidence is present **and** every dispatched action was permitted. A dispatched input is not a game response, a game response is not progress, and progress is not completion. **Verdict PARTIAL** — no live-game objective was executed (no launchable safe title, no operator approval: **B-01**, **B-02**). Report: `docs/NOVAFORGE_NF25_REAL_GAME_OBJECTIVE_EXECUTION_REPORT.md`.

## NovaForge NF-26 — adaptive gameplay, learning and performance (2026-10-27)

A rule this phase exists to enforce: a strategy is not better because it was selected more often, sent more actions or scored well internally. `learning.py` turns NF-25's judged reports into **versioned experience records**, measures each strategy from **decided** trials only, **refuses** to call a difference an improvement without enough decided trials and detached intervals, changes the planner only through a bounded **strategy hint** the NF-20 planner may ignore, groups recurring failures with their counterevidence, and keeps every change traceable and reversible. It captures no frame, interprets no state, verifies no outcome and sends no input; its whole input is NF-25's report and its whole output is a hint. 70 new tests, dependency suites 161 / 170 / 363 / 58, both mypy views clean over 454 files, `docs/API.md` in sync, evaluation 6/6 with **0 false labels and 0 live-evidence claims**. The baseline-versus-adapted demonstration is **fixture-based (simulated)**. **Verdict PARTIAL PASS** — the live half is **NOT RUN**. Report: `docs/NOVAFORGE_NF26_ADAPTIVE_GAMEPLAY_REPORT.md`.

## NovaForge NF-23…NF-26 consolidated acceptance and remediation (2026-10-28)

A cross-phase audit re-verified every NF-23…NF-26 requirement against the tree, the API, the panel and the served application instead of against the reports, then fixed what it found. **Six findings, all fixed** (two high, two medium, two low verification gaps). The consequential one (**R-01**) was a silent data loss: a session-start field the build does not read used to be **dropped without a word**, so an operator who wrote `max_seconds` instead of `time_limit_seconds` got a session with **no time limit** and no warning — `NovaForgeManager.validate` now refuses unknown fields by name and lists the ones it accepts, and the shipped application demonstrably caught this audit's own stale payload that way. Also fixed: autonomy provenance defaulted to `live` when undeclared (now `simulated`, so simulated evidence cannot be promoted into NF-26's real-game ledger), an omitted step list recorded as "zero submitted steps", the manager recording the game's **name** as the run's profile, and two invariants that were true but unpinned ("learning never gates the task", and zero-versus-unmeasured).

**Verdicts, all four: PARTIAL PASS** — PASS on every in-scope requirement this host can demonstrate, BLOCKED on each phase's live-game half (**B-01** a launchable offline title will not start; **B-02** no operator approval for live input). None is FAIL: no safety property is violated, no critical path is broken, and no phase was re-labelled to make the row look better. Full suite **5,963 passed / 1 skipped / 3,847 subtests across 148 files**, both mypy views clean, `docs/API.md` in sync. No game was launched and no gameplay input was sent. Report: `docs/NOVAFORGE_NF23_NF26_CONSOLIDATED_ACCEPTANCE_REPORT.md`; findings register: `docs/NOVAFORGE_NF23_NF26_REMEDIATION_REGISTER.md`.

## Next Work

NovaForge can now observe, decide, act, verify, recover and learn: the decision pipeline NF-06 could not
supply exists (NF-20 plans, NF-22 runs the bounded loop), the input path is Guardian-enforced and
digest-bound (NF-19), the verifier reads the target rather than its own action log (NF-21), and a
finished task is judged from its evidence (NF-25) with adaptation refusing to call anything improved
without decided trials (NF-26). The one thing the build has never done is **play a real game**, and that
is now an environment gap rather than a code gap: no safe installed offline title starts on this host
(**B-01**), and no operator approval for live gameplay input has been requested or granted (**B-02**).
The next honest step is therefore a **preflight**, not a new phase: confirm a launchable offline title
(or accept that only disposable-window negatives are available), obtain explicit approval for one bounded
live run, and re-enter at NF-23's live half — after which NF-24's profile, NF-25's task and NF-26's trials
can each be answered against real evidence instead of fixtures.

Two smaller, self-contained gaps are recorded by NF-06 itself: the panel cannot author an explicit
experiment spec (a change whose value the record cannot supply must be proposed through the API), and
repeats beyond one run per arm — the only way NF-04 will certify anything — have unit coverage but no live
run through the panel yet.

The remediation above removes the essential blockers; what remains before gameplay is measured is
the first honest target — a slow, turn-based, offline game driven through these interfaces — and
the next performance step (GPU duplication + a raw frame path) if the rate is to rise above ~8 fps.
Neither was started in this pass.

The intelligence roadmap ends here, and the one thing Phase 26 deliberately did **not**
start is the dedicated **game-playing evaluation**: `generalization.game_eval` ships the
nine contracts it will be measured on (objective completion, action efficiency,
observation freshness, recovery success, constraint violations, time to completion,
initial-condition spread, reproducibility, resource use) as definitions plus an adapter
over Phase 25's session record, and `GET /generalization/game-eval` already summarises
whatever the embodied sessions measured — per environment, never pooled, with `null` for
an unmeasured figure and an explicit note when there is nothing to measure. A real game, a
real player and real gameplay claims are that milestone's job, and its first honest step
is to name the environment it can actually drive rather than to lower the bar for what
counts as playing.

Everything below is the older queued work, unchanged:

Phase 13 onward: making this architecture carry real work — external adapters, packaging,
and wiring the understood-but-unexecuted file operations (`find_file`, `read_file`,
`list_files`, `write_file`) so "read report.pdf" reads the file instead of apologising.
The specialists are the natural callers for those operations: the developer agent
already declares what it may touch, so a `read_file`/`write_file` step is a declaration
and a handler, not a new permission model. The bus is the seam for a live UI: the events
already carry correlation ids, so a panel can subscribe to one request's whole thread
instead of polling — and a run's eight recorded stages are exactly what such a panel
would show. The capability registry can back a real capability browser and a "why can't
you do that?" answer, using `report()` and `availability_of()` as they stand.

The knowledge engine is the newest of those seams: the tools and the bus already answer
"what do we know about X", "read this in", "where am I", and the budgeted context is
produced but not yet fed into a chat answer automatically, nor is there a Knowledge panel
to ingest a folder and show what a query retrieved and why.

## Extras: companion and isometric Atrium (2026-11-28)

NovaMarket now implements Extra 1 and Extra 2 inside its own web application
(`novamarket/web`), without touching the backend:

- **Extra 1 — companion.** Eight states (idle, listening, thinking, analyzing,
  executing, success, uncertainty, error) driven by the API client's request
  lifecycle, the `/events/stream` feed, operator focus, and the status snapshot.
  A transition table refuses an unearned success; a successful read is never a
  completed task; a remote confirmation is not this tab's success. The sidebar
  dock opens a workspace with stage, in-flight count, live channel, agents,
  bounded activity timeline, held error detail and operator-gated autonomy
  controls (`/market/autonomy/pause|resume|stop`). No order path exists.
- **Extra 2 — Atrium.** `#/atrium` draws eight facilities (ingestion,
  validation, forecast, risk, portfolio, paper, autonomy, audit) with labelled
  dependencies and live badges from `/market/overview`,
  `/market/forecasts/status`, `/market/autonomy/status` and
  `/market/risk/alerts`. Every object opens its real route. No third-party
  artwork and no new dependency.

Verification: `node --test tests/extras.test.ts` → **40 passed, 0 failed**;
`npm run build` clean; live session on 8011/5173 with real values
(`Weekend`, `2 open alerts · 2 severe`, `7 books`, `1 order · 1 fill`,
`8 forecasts`, `981 audit · 38 activity`) and a real read producing
`Thinking — Reading risk alerts`.

Reports: `docs/EXTRA1_COMPANION_IMPLEMENTATION_REPORT.md`,
`docs/EXTRA2_ISOMETRIC_UI_IMPLEMENTATION_REPORT.md`,
`docs/EXTRAS_INTEGRATION_AND_ACCEPTANCE_REPORT.md`.


## 2026-11-28 — Atrium visual redesign (Extra 2)

The Atrium was rejected at 1/10 and has been rebuilt rather than restyled. Root cause of the rejected screenshot: a `@media (max-width: 980px)` rule hid the SVG and re-laid the eight facilities as a button grid, so narrow viewports never saw a map; and the badges were generic because four separate feeds each fell back to "status unavailable".

Now: real isometric boxes (roof, +x and +y faces, plinths, shadows), eight distinct archetypes (hall + mast, sawtooth plant, model tower, checkpoint gate with pylons, vault with a door, pitched-roof factory, autonomy rotunda, record hall), elbows with arrowheads and ports drawn under the buildings, collision-checked connection labels, a facility panel with real measurements and incoming/outgoing dependencies, contextual hover highlighting, keyboard activation, zoom, reduced-motion support, and one honest status per facility from a single `/market/overview` snapshot.

Verified: `node --test tests/extras.test.ts` 62/62; `npm run build` clean; headless Chromium at 1920, 1440, 1366, 1024, 768 and 390 — 0 horizontal overflow, 0 label overlaps, 0 clipped labels; selection → `#/risk`; Enter on focus → `#/portfolios/short`; reduced motion → 0 flows; API aborted → 8 buildings, all `No live link`, one banner.

Evidence: `docs/EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md`, `docs/extra2-redesign/`.

## Reliability audit - 2026-11-28

- Stage C: **OPEN**; C1-C6 PASS; C7 **NOT VERIFIED**.
- C7 readiness: **BLOCKED** - both isolated stores lack the completed
  2026-11-27 session (they end 2026-11-26). Preflight `ready=false`.
- The official 27 November import was proven on throwaway copies (249 NSE /
  201 BSE sessions; gate `ready=true`) but **not applied** to the acceptance
  stores. Apply before any C7 attempt, then re-run the preflight.
- Even after the import, 27 November is **HOLD** on both exchanges; Monday
  2026-11-30 is a **NO-SIGNAL** session. Do not force a lifecycle or mark C7
  PASS.
- Audit: 518 tests passed (64 subtests, 2 skipped), mypy clean (729 files), API
  in sync (936 routes), acceptance checksums unchanged, no commit/push/deploy.

## Stage C REL-01/02/03 remediation — 2026-11-28

- **REL-01 PASS:** official 27 November NSE/BSE bhavcopy imported into both
  acceptance stores; 249 NSE / 201 BSE sessions, newest 2026-11-27, integrity
  `ok`, 0 duplicate keys, 0 OHLCV violations. Source sha256 `34bcee…` (NSE) and
  `d57f37…` (BSE); row values match the stored bars.
- **REL-02 PASS (implementation + regression):** completed-session guard before
  strategy evaluation; incomplete series persist NO_ACTION and never reach the
  strategy; 21 new tests. NM-08 24-hour policy and the 72-hour strategy setting
  were not changed.
- **REL-03 PASS (implementation + regression):** evaluations record
  `cycle_trading_date`, `bar_session` and completeness; evaluation key unchanged.
- **C7 preflight `ready=true`** (20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN,
  2026-11-28T18:28:50Z). Live quote/provider/lease remain NOT RUN.
- 27 November is **HOLD** on both exchanges (NSE 3/9 1384.2333/1370.1778; BSE
  1383.1667/1371.9222). Monday 2026-11-30 is a **NO-SIGNAL** watch; no lifecycle
  was run or forced. C7 **NOT VERIFIED**; Stage C **OPEN**.
- Tests: 21 new + 109 decision/Stage C + 105 risk/execution + 34 AT-05 recovery; mypy clean (730
  files). The 8,216-test full suite did not complete in one shell window. No
  commit, push or deploy; acceptance DBs were mutated only by the two official
  bhavcopy imports.


## 2026-11-28 — Final independent acceptance (Extra 2)

Re-verified against a live stack (own backend 8020, Vite 5174) and the real embedded preview tab. Six defects were found and fixed: loading shown as failure, a skeleton that could return over a failed map, the Forecast chip clipped at four viewports, a real mouse click navigating before the panel could be read, zoom cropping buildings out of reach, and panel measurements reading "not reported" while the first snapshot was in flight. 62 historical tests became 69, all passing; the build is clean.

See `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md` and `docs/extra2-final-audit-2026-11-28/`. Extra 2 is accepted; in-app pixels remain unverified because the preview window is covered, while its DOM and interactions were verified directly.

## C7 natural lifecycle campaign — 2026-11-29

- Last completed session: **2026-11-27**. 2026-11-30 had not occurred at campaign
  time, so no fresh completed bar existed.
- NSE **HOLD** (3/9 1384.2333/1370.1778; previous fast above slow).
- BSE **HOLD** (3/9 1383.1667/1371.9222; previous fast above slow).
- Preflight **ready=true** (20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN) at
  2026-11-28T18:51:45Z. Live quote/provider/lease are NOT RUN.
- No lifecycle was attempted; 0 orders, 0 fills, 0 proposals, 0 positions;
  acceptance-store checksums unchanged (`5a24b07a…`, `8f4b2fc1…`).
- Operator authorization: not requested / not granted.
- **C7: NOT VERIFIED — NO SIGNAL.** Stage C: **OPEN**. Stage D not started.

## C7 30 November reassessment — 2026-11-29

- 30 November had not completed at 00:31 IST; NSE returned no bhavcopy and BSE
  returned a non-bhavcopy HTML response. No 30 November data was imported.
- Stores remain at 249 NSE / 201 BSE sessions, newest 2026-11-27, sha
  `5a24b07a…` / `8f4b2fc1…`; integrity `ok`.
- At 30 November close the completeness guard reports `missing_session` for both
  exchanges (expected 2026-11-30, newest 2026-11-27).
- Preflight `ready=true` (20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN) at
  2026-11-28T19:02:26Z; live quote/provider/lease NOT RUN.
- No lifecycle attempted; 0 orders, 0 fills, 0 proposals, 0 positions.
- **C7: BLOCKED — 30 NOVEMBER DATA UNAVAILABLE.** Stage C: **OPEN**; Stage D not
  started.

## C7 full-session attempt — 2026-11-30

- The live Yahoo adapter returned a fresh NSE quote but an XBOM quote timestamped 27 Nov, 65.33 hours old; the latter exceeds NM-08's 24-hour max age. Provider responses were valid, but joint quote readiness failed.
- Both isolated autonomy stores remain stopped, with no owner/lease and `auto_start=false`; both have empty `portfolio_ids` despite the prepared INR 100,000 paper portfolios.
- No explicit runtime authorization was requested or granted, because mandatory readiness was not met. Runtime, monitoring, market-close ingestion, current-day cycle, lifecycle and reconciliation did not run.
- Database hashes and integrity remain unchanged/`ok`; no order, fill, position, or ledger row was added. Focused regressions: 467 passed, 1 skipped, 132 subtests; both mypy platform views clean. Ruff reports 84 targeted existing findings.
- **C7 BLOCKED; Stage C remains OPEN; Stage D not started.** Full report/evidence: `docs/STAGE_C_C7_FULL_SESSION_ACCEPTANCE_2026_11_30.md`, `tmp/stage_c_c7_full_session_2026_11_30/`.

## C7 blocker remediation and readiness revalidation — 2026-11-30 (10:00 IST)

- BSE quote blocker resolved as a **provider-delay timing issue, not a feed
  defect**. Yahoo `.BO` is a declared 900 s delayed feed; the 09:20:03 probe ran
  5 min after the open, before any Monday print existed, so Friday's 15:59:58
  close appeared 65.33 h old. The mapping is correct (`RELIANCE.BO` → BSE, INR,
  Asia/Kolkata) and a genuinely fresh print was obtained at 09:59:07
  (09:44:07 IST, 900.46 s). NM-08's 24 h maximum was not changed.
- `portfolio_ids` configured through a new **validated door**
  (`AutonomyStore.set_portfolio_ids`, stopped/unleased only): XNSE →
  `pf_7ab7772f077b63516f76`, XBOM → `pf_e0f549adee684a9f8a56`. Pre-change
  backups and sha256 recorded; `auto_start=0`, lease/cycle settings, capital,
  instruments, bars and ledgers untouched.
- Readiness gate replaced with **fail-closed** semantics (`autonomy/readiness.py`
  + `novamarket/preflight.py` + `scripts/c7_preflight.py`). The historical
  20 PASS / 3 NOT RUN / 2 WARN report now yields `ready=false`; a mandatory
  WARN, NOT RUN, BLOCKED or FAIL blocks, and a missing required check is
  synthesised as BLOCKED.
- Revalidation at 09:59 IST: **34/34 mandatory PASS, 0 blocking, `ready=true`**;
  both stores `integrity=ok`; store sha256 unchanged by the gate
  (`178640b0…`, `d7b2ee75…`); no runtime, lease, cycle, order, fill or position.
- Tests: 34 new readiness/selection tests; 164 (group A) + 358 (group B, 1
  skipped, 132 subtests) regression passes; mypy clean in 733 files both views;
  ruff clean on changed files.
- **C7 remains NOT VERIFIED; Stage C remains OPEN; Stage D not started.** A real
  attempt still needs the 30 November close ingested and verified, a fresh
  session-bound cycle, a genuine signal and explicit operator authorization.

## C7 full-day campaign scheduling gate — 2026-11-30

The next common eligible full session is 2026-12-01. A read-only live preflight while 30 November was open returned 34/34 mandatory PASS; those quotes and that report do not authorize a 1 December run. The campaign is BLOCKED before authorization because mandatory calendar/quote checks require an already-open market, conflicting with the before-09:15 full-session authorization requirement. No runtime was started, no lease/cycle/order/fill/position was created, and Stage D was not started. C7 NOT VERIFIED; Stage C OPEN. Evidence: `tmp/stage_c_c7_full_day_acceptance_2026_12_01/`.

## Autonomous session orchestrator — 2026-11-30 (12:00 IST)

- Added one authoritative daily lifecycle authority:
  `autonomy/orchestrator.py` + `market_status.py` + `authorization.py`, with the
  additive store schema v6 (day state, idempotent action ledger, append-only
  session events, official notices, authorization audit).
- Market status is classified first, per exchange, into ten explicit states.
  Weekends, verified holidays, emergency closures, halts, special/Muhurat
  sessions and changed timings are handled; conflicting notices classify as
  `STATUS_UNKNOWN`; a closed exchange runs no precheck, quote, lease, runtime or
  cycle.
- Staged readiness A–E: live quote checks are explicitly DEFERRED before the
  open, not passed and not failed. The full gate is unchanged and still blocks
  the historical 20 PASS / 3 NOT RUN / 2 WARN fixture.
- Authorization is now persistent, scoped and revocable, with strategy/risk/
  execution fingerprints; a material change invalidates the grant. Missing,
  expired, revoked or mismatched grants block activation.
- Dry run on copies of both acceptance stores: 09:05 Stage B readiness PASS for
  XNSE and XBOM → `awaiting_authorization`; 11:00 both `OPEN`, premarket not
  replayed, still `awaiting_authorization`; 24 November classified
  `NON_TRADING_DAY` with no precheck. 1 December plans: 09:05 `premarket`, 09:35
  `activate`.
- Verification: 351 focused tests passed (22 subtests), 58 new orchestrator
  tests, mypy clean in 736 files on both platform views, `git diff --check`
  clean. Acceptance store hashes unchanged (`178640b0…`, `d7b2ee75…`), integrity
  `ok`.
- **No runtime, lease, cycle, order, fill or position was created.** No operator
  authorization was granted, no real session ran, and post-close ingestion is
  NOT VERIFIED. **C7: NOT VERIFIED; Stage C: OPEN; Stage D not started.**
  Evidence: `tmp/stage_c_autonomous_session_orchestrator/`.

## Ranked universe, prediction workspace and manual paper trading — 2026-11-30

- Added `novamarket/universe/`: deterministic exchange-specific Top 20 / Bottom
  20 over the same stored closed bars as OrderBlock and TradingWatch, with nine
  weighted, explained components, eligibility before scoring, no padding, an
  append-only run history and a durable combined universe (automatic + operator
  selections, deduplicated by exchange instrument id).
- Added `novamarket/manual.py`: manual BUY/SELL previews real price, session,
  portfolio, fees and NM-08 risk, requires explicit confirmation, then submits a
  `man_` proposal through the existing NM-10 executor. Orders expose
  `source=MANUAL`; autonomous orders expose `AUTONOMOUS`.
- AT-02 monitoring now reads `_autonomy_universe`, restricting it to the
  persisted ranked + selected members once a ranking exists.
- New routes `/market/universe*` and `/market/manual/*` (946 documented routes);
  new UI workspaces **Top 20 / Bottom 20**, **Manual Trading** and **Prediction
  Workspace** wired to real backend state.
- Live on a copied Stage C store: NSE top RELIANCE +62.2 (momentum +16.3,
  directional +12.5, trend +10.0), NSE bottom empty with the explicit slot
  shortfall, BSE empty; a real statistical forecast stored (predicted 1382.60,
  neutral); manual BUY preview refused by NM-08 with `forecast_unreliable`.
- 29 new tests; mypy clean in 741 files; API reference in sync; web build passes.
  **No manual fill, no autonomous cycle, no C7 PASS.** Screenshots were blocked
  by the minimised Freebuff window; the rendered DOM was inspected instead.
  Stage C OPEN; C7 NOT VERIFIED; Stage D not started.
  Evidence: `tmp/novamarket_platform_acceptance/`.

## Persistent paper service — 2026-11-30

- `novamarket/host/` adds one OS-supervised host: a per-user Task Scheduler
task on Windows, a systemd user unit on Linux and a LaunchAgent on macOS; an
OS-held file lock; durable state, an append-only journal and queued controls in
`service.sqlite3`; heartbeat/staleness detection, crash recovery and missed
schedule reporting.
- The `Campaign` was extracted to `autonomy/campaign.py`; both the host and
  `scripts/c7_session_orchestrator.py serve` use it, so there is one campaign,
  one lock and no second scheduler. Post-close official ingestion is one hook,
  claimed per exchange/trade date, deferred before 18:00 IST, with at most three
  attempts and 15-minute backoff.
- Seven `/market/service/*` routes (953 documented routes) and a **Service** page
  expose status, journal, start, stop, restart, autostart and revoke. Status is
  composed from persisted state and live plans; it reports `stopped` for a dead
  PID and `unresponsive` for a stale heartbeat, never RUNNING from config alone.
- Live on copied stores: real start (both exchanges `blocked`/`CLOSED`, zero
  leases, `MISSING` authorization, no runtime actions); duplicate refused with
  exit 3; restart and forced-kill recovery (`recovery_count=1`); per-user task
  install/run/uninstall without admin; boot install correctly refused without
  elevation; Start/Stop clicked in the rendered Service page (POST 200, five
  ticks, graceful stop); real NSE/BSE bhavcopy ingestion (2,969/5,254 rows, one
  bar each, correct provider/provenance, idempotent second run).
- 15 host tests and 108 campaign/orchestrator/universe tests pass; 3 route
  contract tests (341 subtests) and 9 reference-sync tests (1,906 subtests)
  pass; Ruff clean; mypy clean in 751 files; web build passes. Acceptance store
  hashes unchanged (`178640b0…`, `d7b2ee75…`).
- **No grant, no real 09:00→15:30 session, no activation, no order, no fill and
  no C7 run.** Automatic logon/boot survival after a real reboot is NOT
  VERIFIED; the full API suite was later run unchanged to completion (**66
  passed, 351 subtests, 432.19s**); the earlier apparent stall was the 295s
  command boundary, not a hang. Stage C remains OPEN,
  C7 NOT VERIFIED and Stage D was not started.
  Evidence: `tmp/novamarket_service_acceptance/`.

## Extras final acceptance — 2026-12-01

**Status: PARTIAL — runtime-verified, pending operator visual sign-off.** The earlier Extra 1 state-evidence gap and the Extra 2 390 px label caveat are closed; Firefox and pixel-level operator review remain open.

- **Extra 1:** all eight primary companion states now have current-source runtime evidence. ANALYZING was observed 299 ms after the NM-05 discovery click; SUCCESS was `cyc_879e3132e2b24831` after 47.8 s and stayed stable at 1.0/3.0/5.05 s. EXECUTING was a real watchlist rename at 282 ms; SUCCESS was `wl_9a4e1a7b66337011` and stayed stable at 1/3/6 s; the watchlist was restored. A background event can no longer replace the success notification during its hold, and the transcript now scrolls when an answer's facts arrive. Dialog focus, Escape, 390×844, reduced motion and the eight-state contract were re-checked. Evidence: `docs/evidence/extras-final-2026-11-30/`, `docs/EXTRA1_NOVA_COMPANION_FINAL_ACCEPTANCE_REPORT.md`.
- **Extra 2:** at all six viewports, **0 of 8 labels lay outside the SVG**; 390×844 is 390/390 with no horizontal overflow. The 1366×768 page scroll (1170 px tall) is intentional and usable; the map frame itself does not scroll at 100%. Zoom 160% remains scrollable, live readouts are preserved, and select/hover/keyboard/loading/failure states were exercised. Evidence: `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md`.
- **Combined:** `/events/session`, `/events/stream` and `/market/overview` each stayed at **1** before, during and after five workspace open/close cycles; dialog focus and body-scroll lock/restore worked at 1024 and 390 with no overflow; Chromium and Edge logged no console or page errors. Evidence: `docs/EXTRAS_COMBINED_INTEGRATION_ACCEPTANCE_REPORT.md`, `docs/evidence/extras-final-2026-11-30/combined-evidence.json`.
- **Verification:** `node --test tests/extras.test.ts` → **95 passed**; `npm run build` → **exit 0** (existing chunk/dynamic-import warnings only). The full repository suite and a deployment were not run. Firefox is **NOT VERIFIED** (Playwright could not attach to the installed binary). The isolated backend still logs background `/market/data/ingest` 400s and SSE churn; the UI does not turn them into measurements or success.
- **Decision:** Extra 1 **PARTIAL**, Extra 2 **PARTIAL**, combined **PARTIAL**. No 10/10 claim; operator visual review is the remaining acceptance gate.

## Roaming NOVA final acceptance — 2026-12-04

**Status: CONDITIONALLY ACCEPTED.** Independent audit of the roaming presence.
One confirmed defect was fixed: the reduced-motion effect forced the local
`autoExplore` flag to `false` and did not restore it; the effect was removed and
the stored preference now resumes exploration when normal motion returns.
Placement, drag, persistence, hide/show, bubble and modal behavior were not
redesigned.

Reduced motion **30/30**, persistence/lifecycle **30/30**, populated-chart
fixture **6/6**, performance **14/14**, browser acceptance **36/36**. Touch
emulation passes at 1440×900, 1180×760 and 390×780; physical-device touch is
**NOT VERIFIED**. The populated-chart result is **fixture-based** (clearly
labelled DOM fixture) because the NovaMarket service was disabled and NSE was
closed; the real Market Overview containers were also checked with 0 overlap.
Market 500s are `NotOperationalError` mapped to generic 500, unrelated to the
companion. Evidence: `../docs/evidence/extra1-roaming-final-2026-12-04/` and
`../docs/EXTRA1_AVATAR_LAB_INTEGRATION_REPORT.md` §0c.

## Roaming NOVA closure — 2026-12-04 (final pass)

**Status: CONDITIONALLY ACCEPTED.** The NovaMarket side of the remaining touch
condition was the same one-shot click-suppression pattern found in NovaControl:
a drag whose release produced no click left the flag armed, so the next genuine
tap opened nothing. `NovaPresence.tsx` now uses `createClickGate()`; a new
pointer-down resets suppression, a drag arms it, and exactly the click that
follows a drag is consumed. Placement behaviour was not changed.

Permanent regressions: `tests/presence-regression.test.ts` **9/9** (click gate,
populated chart/legend/table collision, determinism, manual preservation,
blocked fallback). The combined browser-emulated touch audit is **20/20** and
the full NovaMarket Node suite is **141 passed**, production build exit 0.
The separate closure browser regression is **19/19**. Physical-device touch
remains **NOT VERIFIED**; genuine populated-chart evidence remains **BLOCKED**
because the service is disabled and NSE is closed, so the labelled fixture is
automated coverage, not live-market proof. Evidence:
`../docs/evidence/extra1-roaming-closure-2026-12-04/`; report §0d.

## NovaMarket next-session preparation — 2026-12-06

**Status: CONDITIONALLY ACCEPTED, unchanged; execution blocked pending operator
approval.** The official NSE circular 172/2025 and BSE's 2026 equity list both
show **Monday 2026-12-07** as a scheduled trading day with no holiday.
Continuous session 09:15–15:30 IST; recommended execution window 09:20–15:10.
Scheduled is not open, and the app correctly reported `weekend`.

The extended `open_session_preflight.py` returned `READY_MARKET_CLOSED` —
**18 PASS / 3 WARN / 0 FAIL** — with execution readiness
`BLOCKED_PENDING_OPERATOR_APPROVAL`. `--require-open` returned `BLOCKED` on
`session.state` and `operator.approval`. AARTIIND was refreshed from the stale
443.30 (2026-11-05) to 449.00 (2026-12-04); RELIANCE is 1,341.60 (2026-12-04).
The synthetic ACCEPT position is still stale/fixture-priced.

The exact scenario is Core book `pf_769a851683bb48ff494a`, BUY 1 `XNSE:RELIANCE`
market, fingerprint `prev_d23e7f0c2297feaa36f4`, max notional INR 1,500.00. Core
retention and all 16 wallet decisions remain unapproved; every proposal is
`applied=false`. No order was previewed, submitted or cancelled. The authorised
refresh inserted 1 quote and 4 bars; financial counts remain 18 wallets / 21
transactions / 42 entries / 1 order / 1 fill, ledger sum 0.00. The acceptance
browser surface is Vite **5175** proxied to API 8035; the older 5174 instance
targets 8011 and is not evidence-valid. Runbook:
`NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`; evidence:
`evidence/novamarket_paper_trading/preflight-2026-12-06.json`.

## Local authentication remediation — 2026-12-06

**Status: ACCEPTED for the local-auth scope; P3 consolidation deferred.**

The loopback admin key now has a complete, explicit path: `/health` identifies
the actual NovaMarket process; Vite injects the key only into
`POST /market/local-session`; the resulting HttpOnly cookie authorizes REST,
autonomy controls, SSE and WebSocket; `DELETE /market/local-session` revokes it.
The UI rejects a stale/wrong backend, exchanges a pasted local key immediately
(no sessionStorage copy), renews before expiry, retries only GETs after a 401,
and stays signed out across reload after sign-out. `NOVACONTROL_ADMIN_TOKEN_FILE`
is the explicit manual-launch credential contract. `/ws/events` previously
accepted anonymous handshakes and now fails closed with code 1008.

Focused evidence: auth/autonomy/security suites **52 passed**, route/web API
contract **20 passed + 377 subtests**, auth-policy Node tests **7/7**,
production build exit 0, API reference **956 routes in sync**.
Isolated live stack used API 18011 / UI 15173; cookie-only REST, autonomy, SSE
and logout were verified, and cookie-less ordinary requests through the proxy
returned 401. Full repository suite not run. See
`AUTHENTICATION_AUDIT_AND_REMEDIATION_2026-12-06.md`.

## Combined NSE + BSE Top 20 / Bottom 20 — 2026-12-08

- Fixed the ranked-universe split at its cause: the backend only had two
  exchange-specific rankings and no combined company universe. `rank_combined()`
  now scores one deduplicated NSE+BSE company list from the same stored rows and
  clock as the legacy lists; `UniverseService.refresh()` persists it under
  `COMBINED`, and `/market/universe/rankings` exposes it alongside the unchanged
  `rankings.NSE` / `rankings.BSE` objects.
- Deduplication uses explicit ISIN/company/issuer ids first, then the same symbol
  plus a normalised legal name; it never merges on display name alone and keeps
  different DVR/share-class symbols separate. The selected listing is chosen by
  data quality/freshness before scoring, not by score; exchange prices and volumes
  are never blended.
- `Rankings.tsx` no longer shows exchange tabs for the lists. It shows one
  combined Top 20 and Bottom 20, both NSE/BSE listing badges, selected source,
  methodology/snapshot, partial/mixed/overlap states and slot shortfalls.
- Focused verification: 55 universe tests, 23 workbench/UI contract tests,
  9 API-reference tests (1,912 subtests) and 4 focused NovaMarket API route tests
  (342 subtests) passed; mypy (universe + app) and the frontend build passed.
- Live refresh at 8 Dec 2026 produced one snapshot at
  `2026-12-04T03:45:00+00:00`: 101 deduplicated companies, 26 dual-listed,
  3 eligible and 98 excluded as `STALE_DATA`. Both combined lists returned 3 rows
  from that same universe with 17 unavailable slots each, and ADANIENT carried
  both listings. The short lists are the five-day freshness gate working, not a
  ranking failure; no stale bar was relabelled and no market was forced open.
- Full remediation detail:
  `docs/COMBINED_NSE_BSE_TOP_BOTTOM_20_REMEDIATION_2026-12-08.md`.

## Combined Top 20 / Bottom 20 acceptance — 2026-12-08

**Status: PARTIAL — page remediation and reconciliation PASS; 20/20 coverage
BLOCKED by real stale data; 3/20 verified in each panel.**

The live combined NSE+BSE page now has one deduplicated 101-company universe,
one `uni-1-combined` metric and one `2026-12-04T03:45:00+00:00` snapshot. Both
panels return the same three companies: RELIANCE +0.5967, AARTIIND -23.3452,
ADANIENT -36.9875 (Top descending; Bottom reversed). Each panel is internally
unique; the three-company cross-panel overlap is disclosed. Counts reconcile
exactly: 101 = 3 eligible + 98 excluded companies; 127 listing observations =
4 eligible listings + 123 excluded listings.

The exclusion register is now company-level (98 rows) while retaining the
123-listing audit, with search, exchange/coverage/reason filters, 10-row
pagination and an explicit empty state. The page adds a 6/3/2-column summary
strip, coverage reconciliation, loading/error/empty/shortfall states, and
responsive tables that fit at 390 px without page overflow. The companion no
longer covers banners, tables or controls and re-places on scroll.

Verification: focused universe/UI pytest **84 passed**, mypy clean, Node
**150 passed**, production build passed. Browser captures at 1440x900,
1280x800, 768x1024 and 390x844 show no page overflow; the companion is visible
with zero obstacle hits at 1440/1280/768 and auto-hides at 390 where no clear
slot exists. The open register/search/filter/pagination and an induced API
error were exercised via CDP. Full repository suite was not run.

The 3/20 shortfall is a data limitation, not a UI truncation: only 3 companies
have bars newer than the five-day gate; 98 companies have 2026-12-02 bars and
are excluded as `STALE_DATA`; ingestion is configured off. No refresh, morning
readiness or trading preparation was run, no freshness rule was weakened and
no rows were padded. No financial state was touched; no commit, push or deploy
was made.

Reports:
`TOP_BOTTOM_20_COMPLETE_REMEDIATION_AND_ACCEPTANCE_2026-12-08.md`,
`TOP_BOTTOM_20_DEFECT_REGISTER_2026-12-08.md`,
`TOP_BOTTOM_20_VERIFICATION_MATRIX_2026-12-08.md`; evidence:
`tmp/top_bottom_20_complete_acceptance_2026-12-08/`.

## FD-08 / FD-09 remediation addendum — 2026-12-08

**FD-08: PASS** on the tested route/viewport set. The floating companion no longer
covers metric cards on the 19 previously affected mobile routes. All 19 routes
have zero metric/control/text/chart intersections at 390×844, 360×800 and
375×812; all 44 routes have zero at 390×844 and 1440×900; representative
768×1024, 1280×800 and 1440×900 are also clean. Hidden companions leave no
interactive hitbox. `.metric`, `.mini-stat` and `.stat-card` are named obstacles;
the obstacle list is viewport-culled; single-character text and dynamic
`characterData` updates are measured; one-character badges and 2×2 controls are
obstacles; a bubble that cannot fit is dropped while the avatar stays. Hide/show, scroll, resize, route change, stable placement, tap,
wheel and synthetic drag were checked. The 98 stale companies are unchanged and
the companion still auto-hides on dense mobile views where no legal slot exists.

**FD-09: PASS** for the market-data populations. The UI now says
**validated historical listings** for desk coverage, **fresh ranking-eligible
companies** for the five-day ranking population, and **quoted stocks** versus
**quoted listings** for the market snapshot. Additive API fields keep old fields
backward-compatible; ranking calculations and the five-day gate are unchanged.
The captured UI reconciles with the API: 2,476 stocks / 4,949 listings; 105
quoted stocks / 155 quoted listings; 84 gainer stocks / 125 gainer listings; 21
loser stocks / 30 loser listings; 101 companies considered, 3 fresh
ranking-eligible, 4 fresh eligible listings, 127 listing observations, 98/123
excluded; 128 of 128 validated historical listings on both desks. Stale warnings
remain visible; Top/Bottom remain 3 of 20 because of the stale-data limitation.

Focused checks: Python **76 passed**, Node **27 passed** on the final placement
code; production build passed. Full repository suite and mypy were not run for this scope. No financial
state changed, no ingestion was enabled, no order/approval/broker action ran, no
NovaControl/Explore/Group 1/Group 2 file changed, and no commit, push, deploy or
migration occurred. NovaMarket is **not** fully accepted: the stale-data
limitation and untested financial write workflows remain.

Reports: `FD08_MOBILE_COMPANION_OVERLAP_REMEDIATION_2026-12-08.md`,
`FD09_ELIGIBILITY_SEMANTICS_STANDARDIZATION_2026-12-08.md`,
`NOVAMARKET_FD08_FD09_VERIFICATION_MATRIX_2026-12-08.md`. Evidence:
`tmp/novamarket_fd08_fd09_remediation_2026-12-08/`.

## NovaMarket Authorized Live Market-Data Ingestion — 2026-12-09

**Status: PARTIAL — data and ranking acceptance PASS at 20/20; process compliance PARTIAL.** One authorized bounded Yahoo cycle against `.runtime/nvm-final` returned HTTP 200: **151 requested, 149 succeeded, 2 skipped, 282 provider attempts, 0 failures, 719 bars inserted, 30,808 duplicates, 0 rejected, 131 quotes inserted**. The store moved from **40,178 to 40,897 bars** and **4,267 to 4,398 observations**; instruments stayed at **4,949**. New rows had **0 invalid, 0 future, 0 unmapped, 0 currency or timezone mismatches**.

`POST /market/universe/refresh` produced **101 fresh ranking-eligible companies, 127 eligible listings, 20 Top and 20 Bottom**, with **0 overlap** and one excluded fixture (`XNSE:ACCEPT`). The five-day gate was unchanged. Combined panels are 20/20; NSE Bottom is 17 and BSE Top/Bottom are 15/4 because of the existing 20-point threshold.

Two process deviations are material. A preflight Market page triggered a one-instrument `session-ui` refresh at 14:45:31Z (1 provider attempt, 0 inserted, 250 duplicates). The existing runtime loop then recorded a fixture-only skip at 15:06:49Z (0 provider attempts, 0 bars). The authorized full cycle is cycle 16; the counter ended at 17. The live last-cycle banner shows the later fixture skip, not the full cycle (MD-08).

All 18 main-database financial tables are byte-identical. The separate portfolio-management scheduler wrote one advisory `retain_cash` cycle with `financial_mutation=false`, `cash_mutation=false`, `balance_modified=false`, `order_submission=false`, and no position or rebalance change. No rollback was attempted. Ingestion remains **enabled=false / running=false**; no scheduler activation, continuous ingestion, trading, paid service, commit, push or deployment occurred.

Full report: [AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md](AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md). Evidence: `tmp/authorized_live_ingestion_2026-12-09/`.

## Wallet and Portfolio Final Acceptance — 2026-12-10

**Status: PARTIAL — wallet/portfolio technical checks PASS; December 10 real-session acceptance BLOCKED; operator visual sign-off PENDING.**

A controlled API on `127.0.0.1:8011` completed an authorized **₹1,000.00** simulated funding round trip through the active primary wallet. Deposit `txn_dd83585a…`, book funding `txn_33bd76a2…`, close release `txn_c63f86b1…`, withdrawal `txn_02174837…`; all four calls returned 200. The test book `pf_fef01a167945734d37f4` is closed at zero. Primary wallet ended at `0.00`; issuance returned to `−1,320,000.00`; clearing stayed `2,001.68`. Ledger moved 46→54 entries with signed sum `0.00`; final reconciliation found no discrepancy across 21 wallets and 27 transactions. The historical ₹20,000 transfer is unchanged.

The orphan `pfw_ea1d3e0018166d579b38` is a zero-balance artifact from the old wallet-before-portfolio creation order. It has no transaction, ledger, idempotency or portfolio reference; it was investigated and retained, not merged or deleted. Closed books are now excluded from the active wallet overview and normal portfolio lists while raw history remains. The funding release link now records the real transaction ID; the already-created test row keeps its original synthetic reference.

Exact 390×844 captures show 3 active books on the wallet route, one active book on each of short/swing/long, no closed test book and no page overflow. The chart measures its 358 px container and does not draw a false single-point trend. Operator acceptance of the screenshots is still required.

December 10 real-session acceptance is blocked: 0 exchange authorizations, 0 session-state rows, the market is closed and the latest cycle is `OUTSIDE_TRADING_SESSION`. None of the six acceptance books, their funding wallets, clearing or the orphan was changed. No commit, push or deployment was made.

Full report: [WALLET_PORTFOLIO_FINAL_ACCEPTANCE_2026-12-10.md](WALLET_PORTFOLIO_FINAL_ACCEPTANCE_2026-12-10.md). Evidence: `tmp/wallet_portfolio_final_acceptance_2026-12-10/`.

## Autonomy Core Remediation — 2026-12-10

**Status: PARTIAL — software remediation PASS, isolated acceptance PASS, live host acceptance NOT VERIFIED.** The source now has an independent autonomy lease keeper and watchdog, a durable PM scheduler with catch-up, a stale-cycle decision guard, and a controlled official-data bridge. The persistent host and the 8035 API were not restarted by this work. A separately started 8011 preview ran the modified code and gave read-only evidence: the autonomy lease was valid, the decision status was `blocked` with a stale-cycle reason, and the last decision was correctly shown as 2026-12-08 rather than current success.

The 8011 preview also exposed one PM restart defect: the task exited after one failed lease acquisition. The source now waits and retries until the old lease expires; a fresh API process is required to observe that live. The official bridge is implemented and tested but was not applied to the live store. NSE/BSE authorization remains **MISSING**; no order, fill, transfer, capital or wallet mutation was made.

Focused checks: 247 passed, 5 subtests (autonomy lease, PI-21, AT-03, official bridge, AT-02, autonomy); API subset 17 passed, 343 subtests; mypy clean (300 files); frontend build and `git diff --check` pass. Live checks were read-only: 21 wallets, 54 ledger entries, 10 portfolios, 1 position, 1 order, 1 fill, 13 decision runs, 84 proposals. The counts differ from the 04:59 audit snapshot (20 wallets, 46 entries); that change is outside this source work.

Reports: [AUTONOMY_CORE_REMEDIATION_2026-12-10.md](AUTONOMY_CORE_REMEDIATION_2026-12-10.md), [AUTONOMY_CORE_DEFECT_REGISTER_2026-12-10.md](AUTONOMY_CORE_DEFECT_REGISTER_2026-12-10.md), [AUTONOMY_CORE_ACCEPTANCE_2026-12-10.md](AUTONOMY_CORE_ACCEPTANCE_2026-12-10.md). Evidence: `tmp/autonomy_core_remediation_2026-12-10/`.

## Notification Reliability and Prediction Accuracy — 2026-12-13

**Status: PARTIAL.** Notification delivery now has durable per-alert records,
bounded cross-tick retries, explicit `pending`/`delivered`/`failed`/
`permanently_failed` states, a dead-letter map and scheduler health in
`/market/status`. Six new tests cover retry, recovery after restart, duplicate
suppression and permanent failure with a fake sender. No live email was sent.

The forecast engine is the NM-06 probabilistic estimator set, not `trend_sma`.
A chronological holdout replay (126 instruments, 34,027 daily bars, 0.5%
threshold) gives 36.7% / 42.1% / 40.9% directional accuracy for next-session,
few-session and one-week horizons. The 70% target is **not met**, and the
90 TP / 90 TN requirement is not claimed because the pooled observations are
not independent. No model change was made.

Full report: [NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_2026-12-13.md](NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_2026-12-13.md).
Evidence: `tmp/forecast_accuracy_2026-12-13/`, `tmp/notification_prediction_2026-12-13/`.

## NovaMarket notification implementation (Phase 3, 2026-12-13)

Persistent notification history, unread/read state, mark-all-read, filters and pagination are implemented with authenticated APIs. Per-channel consent is persisted for in-app, email, browser and webhook; browser and webhook default off. The Notifications page renders the saved history, unread badge, read actions and channel settings; browser notifications use the Notification API only after a click. The email retry state machine is unchanged. A signed, SSRF-checked webhook sender exists but alert delivery and UI configuration are not wired. Tests: 15 notification tests, 171 frontend tests, TypeScript and production build pass. No production restart, real email or real webhook. Report: `docs/NOVAMARKET_NOTIFICATION_IMPLEMENTATION_PHASE3_2026-12-13.md`.

## NovaMarket webhook integration (Phase 3.1, 2026-12-13)

Webhook delivery now runs inside the notification tick for market-session and position alerts, with persisted category consent, 60/300/900 s retries, dead letter, stable idempotency keys, HMAC signatures and SSRF refusal. The Notifications page has endpoint, secret and category settings with masked state. 25 notification tests pass; TypeScript and production build pass. A two-process store restart preserved history, read state, channels and a pending webhook. Desktop/mobile UI acceptance was not run. Report: `docs/NOVAMARKET_NOTIFICATION_PHASE31_WEBHOOK_2026-12-13.md`.

## NovaMarket notification acceptance (Phase 3.2, 2026-12-13)

Isolated HTTP API restart preserved 31 notifications, ids, read states, unread count, channels, webhook categories, and one pending webhook with its retry time. Mark-read after restart persisted through a third start. Desktop 1440x900 and mobile 390x844 checks passed; the mobile webhook fields were widened after clipping was found. Screenshots and JSON evidence are in `tmp/notification_phase32/`. Report: `docs/NOVAMARKET_NOTIFICATION_PHASE32_ACCEPTANCE_2026-12-13.md`.

## NovaMarket Phase 4 forecasting (2026-12-13)

Date-grouped, purged walk-forward evaluation with baselines, three model families, ablation, date-block bootstrap and confidence bands. Result: the 70%/90 TP/90 TN target was not met. Best holdout was 52.4% (1-session binary); 3-class/directional results were 38.2%/no calls, 42.3%/45.2%, and 46.9%/47.0% for 1/3/5 sessions. SMA-20 matched or beat learned models. Full evidence: `tmp/forecast_phase4_2026-12-13/`; report: `docs/NOVAMARKET_FORECASTING_PHASE4_2026-12-13.md`. No model was deployed.

## NovaMarket Phase 1 closure (2026-12-15)

- NM-AUD-01 lease, NM-AUD-02 scheduler, NM-AUD-04 consumer: PASS (isolated copy). NM-AUD-03 fresh path: PASS (controlled clock; live clock outside trading hours).
- NM-AUD-05..18: not closed. 05–13 and 15–18 are PARTIAL or OPEN; 14 is likely fixed (mypy clean on `universe/service.py`). No named regression test exists in `tests/` for any of them.
- Fixed this phase: FC-TGT (`forecasting/engine.py`), Rankings duplicate keys, Autonomy heartbeat (`heartbeat_at`).
- Regression: 81 of 232 `tests/test_*.py` files in 7 batches. 2,619 passed, 2 skipped, 0 failed, exit 0 each. Remaining files not run.
- `npx tsc -b` and `npm run build`: exit 0. mypy on 4 changed files: clean. ruff: 8 findings, all pre-existing at HEAD.
- Production: main-file hashes unchanged (XNSE `be7f9b93…7320a`, XBOM `e4452be8…3650a0`, API store `33656d3f…b258`). WAL hashes recorded. Integrity not checked. Host lock `data/service/service.lock` (PID 21804, not running) is stale and was NOT cleared; operator action needed.
- Open: Service header shows "RUNNING" while the card shows "Stopped". Not explained yet.
- Details: `NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md` sections 13–14; register reconciliation at the end of `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`.

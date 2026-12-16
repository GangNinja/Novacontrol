# Capability Separation and XBOM Remediation — 2026-12-13

Updated 2026-12-15 after Phases A–E of the closure workstream; operational closure addendum added 2026-12-15 (section 9).

## Verdict

**PASS — isolated Capability Separation + XBOM closure workstream complete,
with recorded operational limitations.**

- The three host capabilities are independent, default to `false`, and fail
  closed on unknown keys, versions or non-boolean values.
- A missing authorization callback cannot produce `orders_possible=true`.
- The historical XBOM data defects are resolved in the **isolated copy** using
  verified official BSE bhavcopy data: the 2026-07-08 gap is filled, both
  November OHLC conflicts are classified and resolved with append-only
  provenance and deterministic official effective reads, and full-history
  preflight is **COMPLETE** (225 bars / 212 sessions, missing `[]`, unresolved
  conflicts `[]`).
- The 7–11 December 2026 XBOM scoped window remains **COMPLETE** (8 rows, 5
  effective sessions, official BSE selected for each session).
- The Phase C read-only production drift investigation classified the
  production host-service DB change as **SQLite runtime metadata only** (no
  schema, table-row or financial change); the exact responsible process is not
  conclusively proven and is **retained as an unresolved operational blocker**.
- Phase D isolated monitoring-only acceptance ran on 2026-12-15 with **29/29
  checks true**: isolated API and host started, monitoring mode started without
  execution authorization, lease renewed, scheduler/status reported, ingestion
  and execution blocked, zero orders/fills/intents/authorizations, clean
  shutdown and port release, and production hashes unchanged. The run occurred
  after the 15:30 IST market close, so the monitoring cycle was a deferred
  `OUTSIDE_TRADING_SESSION` cycle; live market-open discovery was not observed.
- Phase E regression, static and frontend checks are recorded in section 6.
- **Operational closure addendum (section 9, 2026-12-15):** production drift
  mechanism/code path identified and mitigated; production remediation package
  prepared, dry-run verified and validated on fresh isolated copies; production
  repair remains **NOT AUTHORIZED**; market-open monitoring remains
  **NOT VERIFIED** with a fresh environment prepared for the 2026-12-16
  session.
- No production database write/import, production process control, order, fill,
  wallet/ledger change, authorization grant, commit, push or deployment was
  made. Production XBOM/XNSE data remains unmodified; the repairs exist only in
  the isolated copy.

**Scope note:** PASS applies to the isolated Capability Separation + XBOM
workstream acceptance criteria. It does not claim production data repair (which
requires a separately approved action) or live market-open discovery. It does
not modify or claim closure of the original NM-AUD-01–18 campaign, notification
or forecasting workstreams.

## 1. Phase A — historical XBOM repair (isolated copy)

All data repairs were performed only on
`tmp/capability_xbom_acceptance_2026-12-13/data/xbom/novamarket.sqlite3`. Every
original provider row was preserved; no conflicting row was overwritten.

### 1.1 Official BSE sources

Official BSE cash-market bhavcopy files were used as the sole authority. The
RELIANCE mapping was verified for symbol `RELIANCE`, ISIN `INE002A01018`, BSE
security code `500325`, series `A`, exchange BSE, segment CM, matching trade
date and OHLC consistency:

| Trade date | Source file | SHA-256 | RELIANCE OHLC / volume |
| --- | --- | --- | --- |
| 2026-07-08 | `sources/BSE_20260708.csv` | `d7beca1c3e72bb22075c00ea381a72fe01b6bd46620f6a5e452b8ce07df00b1a` | `1299.60 / 1303.20 / 1271.80 / 1276.00`, vol `839392` (previous close `1306.65`) |
| 2026-11-13 | `sources/BSE_20261113.csv` | `3151fc64585f9071603ca55373017d60ad05a243e77ab62fc69df2d01ec8dda9` | `1337.00 / 1351.00 / 1324.05 / 1339.60`, vol `1553535` (previous close `1334.10`) |
| 2026-11-23 | `sources/BSE_20261123.csv` | `91f39965091fd2469c4c681af15fc8f2915fa7710feb13bc90c9cee31fd00480` | `1377.60 / 1389.95 / 1347.50 / 1352.50`, vol `558137` |
| 2026-12-08 | `sources/BSE_20261208.csv` | `7310a27000659f821fbbbb67bd5dbd781891c159b2dc9246d1e94880487b82fa` | official row imported beside Yahoo (identical within one paisa) |
| 2026-12-09 | `sources/BSE_20261209.csv` | `c423f01a276afb8ab167bd89e2d161972cbbcae521b1d4d6d717b6ba2c9cb281` | official row; identical cross-provider duplicate |
| 2026-12-10 | `sources/BSE_20261210.csv` | `ea4f6b788a016f2e59d09bfc22b0a7440865673e0b0ad3a01d46cd6e6f07130d` | `1321.50 / 1324.95 / 1275.00 / 1277.75`, vol `2061488`; gap filled |

For 2026-07-08 the official file contains 4,948 rows and the RELIANCE row is
symbol `RELIANCE`, series `A`, security code `500325`, ISIN `INE002A01018`,
`FinInstrmNm` `RELIANCE INDUSTRIES LTD.`, `TradDt` and `BizDt` `2026-07-08`.

### 1.2 July 8 gap fill

`repair_xbom_history_isolated.py` performed a dry run and then `--apply` on the
isolated copy only:

- Before: 224 daily bars / 211 sessions; missing expected session `2026-07-08`.
- Imported the verified official bar (`inserted=1`, `provider=bse_bhavcopy`,
  `start=end=2026-07-08`, `sessions_processed_this_run=1`).
- After: 225 daily bars / 212 sessions.
- First apply evidence: `evidence/historical_repair_apply.json`;
  database main-file SHA-256 changed
  `3907bc33f0df...` -> `94ccbb9dfa21...` for the isolated XBOM copy.
- Repeat apply evidence: `evidence/historical_repair_repeat_apply.json`:
  `import_result=null` (no import needed), reviews `skipped=2`, database hash
  unchanged `94ccbb9dfa21...`.
- Production XBOM/XNSE files and hashes were unchanged; XNSE was unchanged by
  the repair.

### 1.3 November OHLC conflicts

Both original provider rows are retained. For each conflict date an
append-only `market_corrections` record of kind
`daily_bar_conflict_review` was added. The record carries `resolution` =
official-authoritative, the official provider, `source_file`, the 64-hex
lowercase `source_sha256`, the official `bar_id`, and the complete official and
disagreeing candidate provider row values. The candidate (Yahoo) rows were
never deleted or overwritten.

| Date | BSE official row (effective) | Preserved candidate row | Review outcome |
| --- | --- | --- | --- |
| 2026-11-13 | OHLC `1337.00 / 1351.00 / 1324.05 / 1339.60`, vol `1553535` | original Yahoo row retained untouched | official BSE wins; verified resolved |
| 2026-11-23 | OHLC `1377.60 / 1389.95 / 1347.50 / 1352.50`, vol `558137` | original Yahoo row retained untouched | official BSE wins; verified resolved |

The historical apply inserted two review records (`inserted=2`); the repeat
apply skipped both (`skipped=2`). The XBOM `market_corrections` table holds
three rows in the isolated copy (the earlier 2026-12-08 comparison record plus
the two historical reviews).

### 1.4 Deterministic classification and preflight evidence gate

Code changes in this workstream:

- `src/novacontrol/novamarket/marketdata/dedupe.py`:
  `CONFLICT_REVIEW_RECORD_KIND = "daily_bar_conflict_review"`.
- `src/novacontrol/novamarket/preflight.py`: loads `market_corrections` review
  rows into `StoreSnapshot.conflict_reviews`; `_conflict_review_resolves()`
  accepts a conflict as resolved only when the review names an official
  provider, has a source file and 64-hex source hash, matches the stored
  official `bar_id`/record identity and official values within one paisa (and
  volume exactly), matches the disagreeing candidate row, and
  `one_close_per_session()` deterministically chooses that official row.
  Unverified/missing review evidence leaves the conflict unresolved and failing.
- `_verified_conflict_resolutions()` splits conflicts into verified-resolved
  and unresolved lists for preflight diagnostics.
- Regression tests were added/updated in `tests/test_c7_readiness.py`,
  `tests/test_bse_bhavcopy.py` and `tests/test_novamarket_daily_bar_completeness.py`,
  including both known conflict dates and the July 8 missing session.
- Separate from the historical repair, the earlier December remediation remains:
  2026-12-08 and 2026-12-10 were filled in the isolated copy by
  `repair_xbom_isolated.py`; the importer uses one-paisa OHLC comparison
  (`bar_values_match`) and still reports real conflicts.

## 2. Phase B — full-history and scoped-window verification

### 2.1 Full XBOM history

`verify_full_history.py` (read-only; evidence `evidence/full_history.json`)
against the isolated XBOM copy at reference `now = 2026-12-11T16:00Z`:

- Daily bars for `XBOM:RELIANCE`: **225**
- Chosen sessions: **212** (first `2026-02-02`, last `2026-12-11`)
- Missing expected sessions: **0**
- Provider conflicts: `["2026-11-13", "2026-11-23"]`, both **verified-resolved**
- Unresolved conflicts: `[]`
- Original provider diagnostics: conflicting sessions still visible at row level
  for the two reviewed dates; identical cross-provider duplicate sessions:
  2026-11-17, 11-18, 11-19, 11-20, 11-25, 11-26, 11-27, 11-30, 12-07, 12-08,
  12-09; same-provider duplicate sessions: `[]`
- Mandatory preflight check `daily_bar_completeness.XBOM`: **PASS**
  (`status=complete`, `usable=true`, `calendar_verified=true`,
  `session_sequence_checked=true`, expected/newest session `2026-12-11`)
- Full verdict: `status=complete`, reasons state the newest bar is the last
  completed BSE session with no expected session missing.

The SQLite row loader was verified to inspect column names via `row.keys()`
rather than row values; the C7 regression test stores two providers with an
equal close and different open and requires preflight to report a conflict.

### 2.2 Scoped 7–11 December window

`verify_scoped_window.py` (read-only; evidence
`evidence/scoped_window_2026-12-07_11.json`):

- Rows: 8 for 5 sessions; chosen sessions: 5; conflicting sessions: `[]`;
  same-provider duplicates: `[]`.
- Effective provider for every session is `bse_bhavcopy` with closes:
  2026-12-07 `1336.50`, 2026-12-08 `1326.50`, 2026-12-09 `1321.20`,
  2026-12-10 `1277.75`, 2026-12-11 `1282.20`.
- 2026-12-07..09 each have Yahoo + BSE rows classified as identical
  cross-provider duplicates (Yahoo retained for provenance); 12-10 and 12-11
  have BSE rows only.
- Verdict `complete`, `usable=true`, `missing_sessions=[]`,
  `newest_bar_session=2026-12-11`.

### 2.3 XNSE and production isolation

The isolated XNSE copy was not altered by the XBOM repair (bars 2,112, zero
orders/fills/intents/authorizations). Production XBOM (`e4452be8dd12...`),
production XNSE (`be7f9b93724d...`) and production service
(`8eec475417fa...`) hashes matched before/after the repair and again after
Phase D; production files were not opened for writing.

## 3. Phase C — production database drift investigation (read-only)

> Historical Phase C record (preserved). Section 9 supersedes the unresolved
> attribution and the baseline-hash interpretation: the `f7d8...` baseline was
> a DELETE-mode conversion artifact, and the responsible mechanism/code path is
> now identified, reproduced and mitigated.

Investigation evidence: `evidence/production_drift_investigation.json`
(`investigate_service_drift.py`). Strictly read-only: production service DB was
copied via SQLite backup API to a temp baseline, no production write, restore,
checkpoint, vacuum, stop, restart or control was performed.

- Target: `novamarket/data/service/service.sqlite3`.
- Prepared/baseline copy hash: `f7d8f407a480...` (184,320 bytes, journal mode
  `delete`); current production hash: `8eec475417fa...` (184,320 bytes, journal
  mode `wal`), mtime `2026-12-14T16:37:37Z`.
- Schema diff: **empty** (identical tables/indexes).
- Row diffs: **no added, removed or changed rows in any table**:
  `svc_events` 381, `svc_marks` 11, `svc_requests` 5, `svc_state` 1,
  `sqlite_sequence` 1 (both baseline and current).
- Event summary: 381 events from `2026-12-01T05:43:58Z` to
  `2026-12-11T05:27:53Z` (last event `service.ready`, PID 21804); service_state
  row shows `status=running`, `pid=21804`, heartbeat
  `2026-12-11T19:28:51Z`, `next_operation=next_session` at
  `2026-12-14T03:45:00Z`. The PID/lock is stale and not proof of a writer.
- Classification: **runtime metadata only** (SQLite journal mode switch and WAL
  checkpoint metadata). No ingestion, financial, authorization or
  execution-related row changed.
- Uncertainty: the responsible process cannot be conclusively established from
  the available audit logs/process evidence; a pre-existing live launcher was
  observed earlier during this workstream. **Attribution remains unresolved and
  is retained as an operational blocker.** Production hashes were unchanged
  during the investigation and during Phase D/E.

## 4. Phase D — isolated monitoring-only acceptance

Environment: `tmp/capability_xbom_acceptance_2026-12-13/` (see its updated
`README.md`). The acceptance ran on 2026-12-15 using
`run_monitoring_acceptance.py`; evidence is
`evidence/monitoring_acceptance.json` (**`ok=true`, 29/29 checks true**).

### 4.1 Preconditions

- `verify_isolation.py`: `ok=true`; only XNSE in the host store map; all data
  paths under the isolated root; no production store referenced; separate API
  runtime DB `api-runtime/novamarket.sqlite3`, host service DB
  `runtime/service.sqlite3`, lock `runtime/service.lock`, loopback ports
  8036/5176; service copy matches prepared copy.
- Config: `runtime_actions=false`, `monitoring_actions=true`,
  `ingest_actions=false`; no authorization grant; autonomous execution
  disabled; official imports disabled.
- Zero orders, fills, execution intents and authorizations before start.
- Backups created in `backups/pre_acceptance/` (config, prepared service DB,
  isolated XNSE DB).
- Ports 8036 and 5176 free before start; tokens were ephemeral environment
  values (API, admin, autonomy operator) and were not persisted or recorded.

### 4.2 Start and monitoring acceptance

- Only the isolated API (`127.0.0.1:8036`) and isolated host (3 ticks) were
  started. The host recorded `service.starting`, `service.ready`,
  `service.stopping`, `service.stopped`; host capabilities were
  `{autonomous_execution: false, monitoring_lifecycle: true,
  monitoring_cycles: true, official_ingestion: false}`.
- The default autonomous startup shell was blocked without authorization:
  `operational_status=blocked`, `authorization_callback_attached=false`,
  `execution_ready=false`, `orders_possible=false`.
- Monitoring mode was started through the authenticated API without any
  execution authorization grant (`authorization_ready=false`,
  `authorization_callback_attached=false`).
- Lease renewal: before expiry `2026-12-15T12:27:30.028695Z`, after expiry
  `2026-12-15T12:27:39.299488Z`; same owner
  `nvmkt-autonomy-72b2e7848b0a`, `held=true`, `valid=true`, `conflict=false`;
  changed field `expires_at`.
- Monitoring cycle: `POST /market/autonomy/monitoring/run` returned HTTP 200,
  `ok=true`, `status=deferred`, `reason_code=OUTSIDE_TRADING_SESSION`,
  `phase=session_check`, `orders_possible=false`,
  `trading_implemented=false` for `cycle_id`
  `mon_5c71528ce2c94d25ab4c21eae3c6a5cf`; verified NSE 2026 calendar reported
  `session_state=closed` at 17:56 IST, `next_open=2026-12-16T09:15+05:30`.
- Scheduler/status: scheduler reported `running=true` with
  `last_attempt`/`next_due` recorded; monitoring status and cycle-history
  endpoints returned 200. Monitoring stop released the lease and status moved
  to disabled/stopped.
- Ingestion remained blocked: `ingest_actions=false`, host plan actions
  `["none"]`, isolated XNSE `ingest_official` count 3 -> 3 and bars
  2,112 -> 2,112 (delta 0).
- Execution remained blocked: zero orders, fills, execution intents and
  authorizations before/after; `orders_possible=false`; no order produced.
- Shutdown and ports: host clean exit code 0 and lock released; API stopped via
  CTRL_BREAK_EVENT (returncode 3 is the normal interrupt exit) and port 8036
  released; UI port 5176 was never started and both ports were free after.
- Reconciliation: production hashes unchanged (service `8eec475417fa...`, XBOM
  `e4452be8dd12...`, XNSE `be7f9b93724d...`); isolated XBOM unchanged (main
  `94ccbb9dfa21...`, 2,061 total bars); isolated XNSE hash unchanged during
  acceptance (`917c8407748d...`, 2,112 bars; zero orders/fills/intents/
  authorizations, ledger/wallet counts unchanged); prepared service copy
  unchanged. API runtime DB and host service DB were newly created only in
  isolated paths and had zero execution concepts; DB integrity checks `ok`.

### 4.3 Recorded limitation

The run took place after the 15:30 IST market close. The session gate therefore
returned the deferred `OUTSIDE_TRADING_SESSION` cycle and **live quote
discovery/signal processing against open-market quotes was not exercised**.
Lifecycle, lease renewal, scheduler/status, monitoring start without execution
authorization, ingestion/execution blocks, shutdown and reconciliation were
exercised. This limitation is recorded, not treated as a market-open pass.
Earlier failed/check-bug driver attempts are archived separately
(`monitoring_acceptance_attempt1_failed.json`,
`monitoring_acceptance_run1_checks_bug.json`, `backups/run1_*`,
`backups/failed_attempt1_api_runtime/`) and are not counted as passes.

## 5. Capability separation, duplicate policy and complete-history source changes

This section preserves the previously verified source-level results.

### 5.1 Capability separation

Implementation: `src/novacontrol/novamarket/host/config.py`,
`src/novacontrol/novamarket/autonomy/campaign.py`,
`src/novacontrol/novamarket/host/supervisor.py` and the existing AT-04 gate.

| Capability | Meaning | Default |
| --- | --- | --- |
| `runtime_actions` | Start autonomous mode and permit the AT-04 execution gate | `false` |
| `monitoring_actions` | Pre-market, market-open, monitoring start/cycle, reconcile | `false` |
| `ingest_actions` | Official NSE/BSE bhavcopy ingestion | `false` |

No capability implies another. `monitoring_actions=true` does not enable
autonomous start or official ingestion; `runtime_actions=true` does not enable
monitoring. Autonomous start still needs a valid exact-scope authorization; a
missing or failed callback refuses rather than defaulting to allowed. The
configuration loader rejects unknown keys, a version other than `1`, and
strings/integers in place of JSON booleans; missing keys default to `false`.
The eight-combination matrix and entry-point tests pass.

Missed-session catch-up: `Campaign._ingest()` uses
`OFFICIAL_INGEST_LOOKBACK_DAYS = 30`, requesting the bounded range
`trading_date - 30 days` through `trading_date` (max 30 sessions), still gated
by `ingest_actions`.

### 5.2 Duplicate and conflict policy

Implementation: `src/novacontrol/novamarket/marketdata/dedupe.py`.

- Identity: `instrument_id | interval | exchange-local session`; the local
  session comes from `source_timezone`, not the raw UTC date.
- OHLC equality is normalised to one paisa; volume comparison stays exact.
- Two providers with equal OHLC are an idempotent duplicate.
- Two providers with different OHLC are a conflict.
- One provider with different values for one session is a same-provider
  duplicate conflict.
- The official BSE row wins for effective reads; existing rows are retained
  for provenance and never overwritten by the reader.

### 5.3 Complete-history implementation summary

- `preflight.py`: conflict review loading/validation, `BarRecord.bar_id` and
  `source_timezone`, `StoreSnapshot.conflict_reviews`, resolved/unresolved
  conflict diagnostics, and `bool(...)` wrapper fixing the mypy `no-any-return`
  at the winner comparison.
- `marketdata/dedupe.py`: conflict review record kind constant.
- Regression tests updated in `test_c7_readiness.py`, `test_bse_bhavcopy.py`
  and `test_novamarket_daily_bar_completeness.py`.

## 6. Phase E — regression, static and frontend checks

All commands were run from `novamarket`; Python commands used
`PYTHONPATH=src ../.venv/Scripts/python.exe -m ...`.

### 6.1 Focused XBOM, capability-separation and C7 tests

`tests/test_c7_readiness.py tests/test_bse_bhavcopy.py
tests/test_novamarket_daily_bar_completeness.py
tests/test_novamarket_session_dedupe.py tests/test_novamarket_official_bridge.py
tests/test_monitoring_execution_ingestion_separation.py`:

- **111 passed, 13 subtests passed in 8.43 s**
  (`evidence/phase_e_focused_xbom_capability.txt`; an earlier run before the
  one-line formatting wrap in `host/config.py` gave the same 111 passed /
  13 subtests in 11.84 s).

### 6.2 All `tests/test_novamarket_*.py` files

All **71** `tests/test_novamarket_*.py` files were covered using bounded file
batches and split runs. Machine-readable coverage is in
`evidence/phase_e_summary.json`; raw logs and per-batch summaries are in
`evidence/phase_e_batches/`, `phase_e_api_batches/`, `phase_e_at_batches/` and
`phase_e_single5_batches/`.

**Total: 2,300 passed, 2 skipped, 0 failed, 466 subtests passed.** The 2 skips
are the live-provider tests in `tests/test_novamarket_marketdata.py`, skipped
because `NOVAMARKET_LIVE_TESTS=1` was not set; no live provider calls were
made.

| Coverage group | Files | Result |
| --- | ---: | --- |
| Six-file batches 02, 03, 04, 06, 07, 08, 09, 10, 11, 12 | 59 | 1,853 passed, 104 subtests passed (all batches rc=0; 30–158 s each) |
| `test_novamarket_api.py` node batches (22 nodes each) | 1 | **66 passed, 353 subtests passed**; batches: 22 in 182.50 s, 22 in 194.87 s, 22 in 141.74 s |
| AT-02–AT-06 files run individually | 5 | **184 passed, 2 subtests passed** (67, 31, 27, 34, 25; 13.59–51.18 s each) |
| Host-group files run individually (host, host_pipeline, learning, live_ops, lstm, marketdata) | 6 | **197 passed, 2 skipped, 7 subtests passed** (26, 26, 33, 16, 24, 72; 1.24–115.42 s each; skips are the 2 live-provider tests) |
| **Total** | **71** | **2,300 passed, 2 skipped, 466 subtests passed** |

Timeout record (not counted as passes):

- Batch 01 (`api`, `at02`–`at06`) exited with `rc=124` after 190 s (the
  per-batch `timeout 180` limit; partial output only). All six files were rerun
  successfully: API via the three node batches and AT-02–AT-06 individually
  (results above).
- Batch 05 (`host`, `host_pipeline`, `learning`, `live_ops`, `lstm`,
  `marketdata`) exited with `rc=124` after 190 s (partial output only). All six
  files were rerun individually and passed (with only the 2 live-provider
  skips in `marketdata`).
- No test failed in any completed run. The two timed-out six-file runs are not
  reported as passes; their file coverage comes only from the passing split
  runs listed above. The old partial batch-01 evidence had only 27 dots; that
  partial run is not counted.

### 6.3 Static checks and frontend

| Check | Result | Evidence |
| --- | --- | --- |
| `compileall` on changed Python files (preflight, dedupe, bse_bhavcopy, host/config, campaign, changed tests) | exit 0 | `evidence/phase_e_compileall.rc` |
| Targeted `mypy` on 5 changed source files (`preflight.py`, `dedupe.py`, `bse_bhavcopy.py`, `host/config.py`, `campaign.py`) | success, no issues in 5 source files | `evidence/phase_e_mypy_targeted.txt`, `phase_e_mypy_targeted.rc` |
| Full `PYTHONPATH=src mypy src` | **1 pre-existing unrelated error** in `src/novacontrol/novamarket/forecasting/data_foundation/corporate_actions.py:74` (`Name "datetime" is not defined [name-defined]`), 760 files checked | `evidence/phase_e_mypy_src.txt` |
| Full `PYTHONPATH=src mypy src --platform win32` | same 1 pre-existing unrelated error (760 files checked) | `evidence/phase_e_mypy_src_win32.txt` |
| Bare `mypy` package check | rc=2: package `novacontrol` cannot be type checked due to missing `py.typed` marker; standalone module invocation used instead | `evidence/phase_e_mypy.txt`, `phase_e_mypy.rc` |
| Ruff on the 8 changed workstream files | all checks passed (rc=0) | `evidence/phase_e_ruff_changed.txt`, `phase_e_ruff_changed.rc` |
| Full `ruff check src tests` | **3,864 pre-existing findings** across the repository, outside the changed files; log retained (59,162 lines) | `evidence/phase_e_ruff_full.txt` |
| `git diff --check` | exit 0 (line-ending CRLF warnings only) | `evidence/phase_e_git_diff_check.txt` |
| Frontend tests `node --test tests/*.test.ts` | **171 passed, 0 failed** (1.04 s) | `evidence/phase_e_frontend_tests.txt` |
| Frontend TypeScript `npx tsc -b` | exit 0 (no output) | `evidence/phase_e_tsc.txt` |
| Frontend production build `npm run build` | exit 0 in 17.43 s; only existing chunk-size / dynamic-import warnings | `evidence/phase_e_frontend_build.txt` |

The full-repository mypy and Ruff failures are pre-existing baseline issues in
separate workstreams (notably the forecasting package and unrelated web/tests
files); they were not modified or claimed fixed. Targeted checks on this
workstream's changed files pass. No UI change was made in this phase, so no
browser UI view was performed; the frontend tests, TypeScript check and
production build pass.

## 7. Retained limitations and operational follow-ups

> Historical list preserved. Section 9 records the 2026-12-15 production
> readiness findings and updated statuses (drift mechanism resolved; remediation
> package validated; production repair still not authorized; market-open still
> not observed).

Status is **PASS for the isolated workstream**, with the following items
explicitly retained rather than hidden:

1. **Production XBOM/XNSE data is not repaired.** Per the strict safety
   boundaries, the official 2026-07-08 import and the two conflict reviews exist
   only in the isolated XBOM copy. Production still needs a separately approved
   repair/import action; production XBOM/XNSE hashes remain unchanged.
2. **Production service DB drift attribution is unresolved.** The Phase C
   read-only investigation classified the file difference as SQLite runtime
   metadata only (identical schema and identical rows in every table), but the
   exact responsible process cannot be conclusively proven. This attribution
   uncertainty is retained as an unresolved operational blocker; no production
   process was controlled or restarted and no production file was modified.
3. **Market-open discovery was not exercised.** Phase D ran after the market
   close and recorded a deferred `OUTSIDE_TRADING_SESSION` cycle. The isolated
   control-plane/lifecycle acceptance passes; live discovery/signal processing
   against open-market quotes remains an unobserved scenario.
4. **Full-repository baseline static failures are pre-existing and outside the
   changed workstream files.** Targeted mypy on the changed source modules and
   targeted Ruff on changed files pass; full `mypy src` and `--platform win32`
   report one unrelated forecasting error, and full `ruff check src tests`
   reports 3,864 pre-existing findings. These are documented in section 6.3
   and were not modified.

No commit, push, deployment, production import/ingestion, production process
start/stop/restart, production order/fill, wallet/ledger modification or
authorization grant occurred. No notification or forecasting work was modified
or claimed closed. No paid data or services were purchased.

## 8. Reproduction commands

```bash
# From novamarket/

# Read-only Phase A/B verification on the isolated XBOM copy
PYTHONPATH=src ../.venv/Scripts/python.exe \
  tmp/capability_xbom_acceptance_2026-12-13/verify_full_history.py
PYTHONPATH=src ../.venv/Scripts/python.exe \
  tmp/capability_xbom_acceptance_2026-12-13/verify_scoped_window.py

# Phase D isolation check and isolated acceptance driver
PYTHONPATH=src ../.venv/Scripts/python.exe \
  tmp/capability_xbom_acceptance_2026-12-13/verify_isolation.py
PYTHONPATH=src ../.venv/Scripts/python.exe \
  tmp/capability_xbom_acceptance_2026-12-13/run_monitoring_acceptance.py

# Focused tests
PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest -q \
  tests/test_c7_readiness.py tests/test_bse_bhavcopy.py \
  tests/test_novamarket_daily_bar_completeness.py \
  tests/test_novamarket_session_dedupe.py \
  tests/test_novamarket_official_bridge.py \
  tests/test_monitoring_execution_ingestion_separation.py

# Phase E file-batch helpers (see their summary.tsv evidence)
bash tmp/capability_xbom_acceptance_2026-12-13/run_phase_e_batches.sh
bash tmp/capability_xbom_acceptance_2026-12-13/run_api_node_batches.sh
bash tmp/capability_xbom_acceptance_2026-12-13/run_at_files.sh
bash tmp/capability_xbom_acceptance_2026-12-13/run_file_list.sh single5 \
  tests/test_novamarket_host.py tests/test_novamarket_host_pipeline.py \
  tests/test_novamarket_learning.py tests/test_novamarket_live_ops.py \
  tests/test_novamarket_lstm.py tests/test_novamarket_marketdata.py
```

Do not run production writes/imports or start/control production processes. The
isolated acceptance driver starts/stops only isolated API/host processes and
must not be pointed at production stores or config.


## 9. 2026-12-15 operational closure addendum

Consolidated report: `docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md`.
Final matrix: existing isolated capability separation **PASS (preserved)**;
existing isolated XBOM completeness **PASS (preserved)**; production drift
attribution **PASS (mechanism/code path proven; exact HTTP caller not logged)**;
production remediation package **PASS**; production data repair **NOT
AUTHORIZED**; market-open monitoring **NOT VERIFIED**; regression **PASS
(relevant groups)**; documentation **PASS**.

- **Drift attribution (Workstream A):** `GET /market/service/status` ->
  `host.api.status_payload` -> `supervisor.service_status` opened `HostStore`
  read-write (closing checkpointed/deleted WAL) and then read-only `Campaign`
  over sorted XNSE/XBOM (SHM read-mark mtime updates). Production timeline
  `2026-12-14T22:07:37 IST`: service main `.433`, XNSE `-shm` `.458`, XBOM
  `-shm` `.495`; isolated APIs were active around 22:06 and launchers were fixed
  at 22:09:34/39. Raw-copy reproduction (`evidence/drift_reproduction.json`)
  confirmed the mechanism. Mitigation: `HostStore(read_only=True)` (`mode=ro`,
  `PRAGMA query_only=ON`, no init writes) used by `service_status`; missing DB
  returns stopped without creating files. Regression:
  `test_status_does_not_checkpoint_a_wal_store`; host tests 27 passed.
- **Production XBOM remediation (Workstream B):** production dry-run is
  zero-write (`production_dry_run_report.json`; target unchanged). Fresh-copy
  apply A and B produced exact expected main hash
  `ecc4a694ef21acbb28f1e7909c0f8a1f36cca9f700c36e0c715cc5c599a82f21`
  (225 bars / 212 sessions; 207 BSE + 18 Yahoo; missing `[]`; unresolved `[]`;
  132 financial tables unchanged); repeat apply was an idempotent no-op; rollback
  restored raw baseline `e445...` + WAL `c1c5...`; package B equals accepted
  isolated repair. Operator checklist:
  `tmp/production_readiness_2026-12-15/package/PRE_EXECUTION_CHECKLIST.md`.
  **Stop before production execution; explicit approval is required.**
- **Market-open (Workstream C):** fresh isolated environment prepared at
  `tmp/market_open_acceptance_2026-12-16/` with all isolation/precondition checks
  true; no process started; next eligible session 2026-12-16 09:15–15:30 IST.
  Run `tmp/market_open_acceptance_2026-12-16/run_at_market_open.py` during the
  session; do not simulate the clock or start the production host.
- **Integrated verification:** 164 passed + 13 subtests (focused XBOM/capability/
  C7/host/pipeline), 56 passed (autonomy/AT-04), 66 passed + 353 subtests (API),
  host rerun 27 passed; compileall, targeted mypy/Ruff and `git diff --check`
  pass; logs in `tmp/production_readiness_2026-12-15/evidence/`.
- Production hashes remained unchanged at campaign close
  (`evidence/production_hashes_final.json`): service
  `8eec475417fa6f91e16fae523c9b0b2731ef618751ddb209d79eafee50cf7059`, XBOM main
  `e4452be8dd12f726ca6304472f50796c010ddcd8bfe13b9b3ebb44668e3650a0`, XBOM WAL
  `c1c518d0de24f3cc358399b13c53d9a212833591b5cb13d6facb36bca218057a`, XNSE main
  `be7f9b93724d044592e47c30c9ce7c6a621692aa361b100f046a8f8ae1b7320a`, XNSE WAL
  `f98190402c8e360a03543c99f1378a4e8cc16e18ef071394ac69165d2a89c100`. No
  production writes/imports/process control/credentials/orders/fills/wallet/
  portfolio/authorization changes, commit, push or deployment occurred.

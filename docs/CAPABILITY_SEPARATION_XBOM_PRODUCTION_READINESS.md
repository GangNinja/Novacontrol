# Capability Separation + XBOM Production Readiness — 2026-12-15

Scope: operational closure of the Capability Separation + XBOM workstream.
All work in this campaign was read-only against production, except isolated
copies and the safe source-code mitigation for the status read path. Production
data repair and production process control were not executed.

**Production safety statement:** no production SQLite database was opened with a
SQLite engine for this campaign; production files were raw-copied or raw-hashed
only. No production bar was imported, no production migration/rollback was run,
no production configuration or process was changed, no credentials were used,
and no order, fill, wallet, portfolio, ledger or authorization record was
created or modified. No commit, push or deployment was made. Historical reports
and earlier isolated results are preserved.

## Final acceptance matrix

| Workstream | Final verdict | Evidence summary |
| --- | --- | --- |
| Existing isolated capability separation | **PASS (preserved)** | Three independent flags default false; 8-combination separation tests pass; monitoring works without execution authorization; execution/ingestion blocked. |
| Existing isolated XBOM completeness | **PASS (preserved)** | Isolated XBOM 225 bars / 212 sessions; official BSE 2026-07-08 imported; 2026-11-13 and 2026-11-23 conflict reviews append-only; missing `[]`; unresolved `[]`; preflight PASS. |
| Production drift attribution | **PASS (mechanism/code path proven; exact HTTP caller not logged)** | Root cause identified in `GET /market/service/status` -> `status_payload` -> `service_status`; reproduced on a raw production copy; safe read-only fix and regression test pass. |
| Production remediation package | **PASS** | Zero-write production dry-run unchanged; isolated applies A/B produce exact expected hash `ecc4a694...`; repeat apply idempotent; rollback restores raw baseline; package output equals accepted repaired dataset; financial tables unchanged. |
| Production data repair | **NOT AUTHORIZED** | No production write/import/migration was run. Package stops before production execution; explicit operator approval is required. |
| Market-open monitoring | **NOT VERIFIED** | Current time after close; isolated environment prepared and preserved; next eligible session 2026-12-16 09:15–15:30 IST. Earlier Phase D 29/29 was after close and not a market-open pass. |
| Regression | **PASS (relevant groups)** | Focused capability/XBOM/C7/host/API/autonomy/AT-04 groups pass; static checks pass. Full repository suite was not rerun in one pass; prior Phase E 2,300 passed / 2 skipped remains preserved. |
| Documentation | **PASS** | This consolidated report added; remediation, defect register, status and development log updated; historical evidence preserved. |

## 1. Existing isolated PASS (preserved)

The previously accepted isolated workstream is unchanged and remains PASS:

- Isolated XBOM repair copy (`tmp/capability_xbom_acceptance_2026-12-13/data/xbom/novamarket.sqlite3`,
  SHA-256 `94ccbb9dfa21c73cbfb3b87023c96adb66e068c6006778ae8bba5e78ae937659`):
  **225 daily RELIANCE bars / 212 sessions**, provider counts **207 bse_bhavcopy +
  18 yahoo**, no missing sessions, no unresolved OHLCV conflicts, deterministic
  official effective reads, 3 `market_corrections` rows (1 old bar correction +
  2 append-only conflict reviews).
- Official BSE 2026-07-08 bar imported; 2026-11-13 and 2026-11-23 conflicts
  resolved through verified append-only `daily_bar_conflict_review` records;
  preflight conflict-review provenance gate passes.
- Phase D isolated monitoring-only acceptance: **29/29 checks true**
  (`tmp/capability_xbom_acceptance_2026-12-13/evidence/monitoring_acceptance.json`):
  isolated API/host only, monitoring started without execution authorization,
  lease renewed, scheduler/status verified, ingestion and execution blocked,
  zero orders/fills/intents/authorizations, clean shutdown and ports released,
  production hashes unchanged.
- Prior regression baseline: NovaMarket tests **2,300 passed, 2 skipped**;
  frontend **171 passed**; TypeScript and production build passed; targeted
  mypy/Ruff passed. These results are preserved and not invalidated by the
  remaining operational limitations.
- Isolated XNSE was untouched during XBOM repair and acceptance:
  `917c8407748d42290149c1aad003f1977883b686d0b65a85dc98fe4390c2cb46`,
  2,112 bars, zero execution concepts.

## 2. Workstream A — production database drift attribution

### 2.1 Authoritative paths and access candidates

- Production service database: `novamarket/data/service/service.sqlite3`.
- Production stores in service status: `novamarket/data/service/xnse/novamarket.sqlite3`
  and `novamarket/data/service/xbom/novamarket.sqlite3`.
- Production API config default fallback: `Path.cwd() / "data" / "service.json"`
  (`novamarket/data/service.json` when started from the repository root).
- Code path: `GET /market/service/status` -> `host.api.status_payload` ->
  `host.supervisor.service_status`. Before the mitigation, `service_status`
  opened `HostStore(config.db_path)` read-write, then constructed
  `Campaign(list(config.stores), read_only=True)` in sorted `XNSE`, `XBOM` order.
- Processes that can access these files: production API/host processes, any
  script or acceptance launcher importing `create_app`/`status_payload` without
  an isolated `NOVACONTROL_SERVICE_CONFIG`, host service status/control CLI,
  backup/verification scripts, and tests using the default config path.
- Evidence recorded during Phase C/E: the production host PID in `svc_state`
  (21804) was stale; `status= running` was not proof of a live writer.
- Consumer trace showed isolated API processes on 8001/8002 active around
  22:06 IST; `run_api_isolated.py` and `run_api_baseline.py` were rewritten at
  22:09:34/39 IST to set `NOVACONTROL_SERVICE_CONFIG` to the isolated host
  config with the comment “The host-service screens read this isolated config,
  never the production one.” Before that fix, the default production config
  fallback was reachable from those API launches.

### 2.2 Correction of the earlier baseline claim

The earlier Phase C comparison used a prepared copy (`f7d8f407...`) produced by
`prepare.py:92`, which forced `PRAGMA journal_mode=DELETE`. That copy was a
conversion artifact, not a byte snapshot of pre-drift production. Raw pre-drift
production files recorded in `prepare.json` were main `487ff1f1...`
(167,936 bytes) plus WAL `5e4f8c44...` (2,888,152 bytes) plus SHM 32,768 bytes.
Opening `HostStore` on that prepared baseline produced `1b7c...`, not the
current `8eec...`. The current production service DB `8eec4754...` (184,320
bytes, WAL mode, schema_cookie 6, no WAL file) has identical schema and rows to
the historical data; the difference from `f7d8...` was therefore not evidence of
a data mutation.

### 2.3 Timeline, causation and reproduction

- **2026-12-14 22:07:37 IST / 16:37:37 UTC**: production `service.sqlite3`
  changed at `.433`, then XNSE `novamarket.sqlite3-shm` at `.458`, then XBOM
  `novamarket.sqlite3-shm` at `.495` (same path below). This ordering matches the
  legacy status code path exactly: host store opened read-write and closed
  (WAL checkpoint into main, WAL deleted), then read-only campaigns over sorted
  XNSE then XBOM updated SHM read marks.
- The exact HTTP request/PID at `.433` was not logged because API access logging
  is disabled (`access_log=False`). The mechanism, timestamp signature, active
  isolated API timeline and subsequent launcher fix identify the code path and
  process class; the exact caller remains a logging caveat, not an invented
  process name.
- Isolated reproduction: `tmp/production_readiness_2026-12-15/reproduce_service_drift.py`
  on a raw copy of production produced `evidence/drift_reproduction.json`:
  - Legacy path: `service_main_changed=true`, `service_wal_removed=true`,
    `service_rows_unchanged=true`, `service_schema_unchanged=true`;
    XBOM/XNSE main+WAL unchanged; both SHM mtimes changed.
  - With read-only fix: `service_main_changed=false`,
    `service_wal_removed=false`, `service_rows_unchanged=true`,
    `service_schema_unchanged=true`; SHM mtime change remains a SQLite read-only
    WAL reader artifact, not a main/WAL/data change.

### 2.4 Mitigation and regression

- `src/novacontrol/novamarket/host/store.py`: `HostStore(..., read_only=True)`
  opens with URI `mode=ro` and `PRAGMA query_only=ON`; it skips mkdir, schema
  creation/bootstrap writes and initialization inserts.
- `src/novacontrol/novamarket/host/supervisor.py`: `service_status` uses the
  read-only store when the DB exists; if the DB is missing it returns the
  default stopped state without creating files. This prevents a status read
  from checkpointing/deleting a live WAL.
- Regression: `tests/test_novamarket_host.py::StatusTests::test_status_does_not_checkpoint_a_wal_store`;
  full host test file `27 passed`; `StatusTests` 6 passed in the focused run.
- Production hashes were unchanged throughout all operations; see section 7.

**Workstream A verdict: PASS** for identification of the responsible mechanism
and code path, causation by isolated reproduction, mitigation and regression.
Exact HTTP caller/PID was not logged and is recorded as a caveat.

## 3. Workstream B — production XBOM historical remediation package

### 3.1 Production vs accepted isolated comparison

Evidence: `tmp/production_readiness_2026-12-15/evidence/production_vs_accepted_comparison.json`.

| Item | Production raw snapshot | Accepted isolated repaired dataset |
| --- | --- | --- |
| XBOM total bars | 2,058 (204 BSE + 18 Yahoo) | 2,061 (207 BSE + 18 Yahoo) |
| XBOM daily RELIANCE | 222 bars / 209 sessions | 225 bars / 212 sessions |
| Corrections | 1 (old bar correction) | 3 (1 old + 2 conflict reviews) |
| Missing sessions | 2026-07-08, 2026-12-10 | `[]` |
| Unresolved conflicts | 2026-11-13, 2026-11-23 | `[]` |
| XNSE | 2,112 bars (5 nse_bhavcopy + 258 yahoo), 0 corrections | unchanged |
| Financial tables | 132 tables | all 132 unchanged |

Bars present only in the accepted dataset: official BSE 2026-07-08,
2026-12-08 (beside existing Yahoo row), and 2026-12-10. Proposed review records
cover 2026-11-13 and 2026-11-23.

### 3.2 Package and authoritative provenance

Package: `tmp/production_readiness_2026-12-15/package/` (`xbom_production_remediation.py`,
`rollback_xbom_remediation.py`, five official BSE CSVs, and
`PRE_EXECUTION_CHECKLIST.md`). The package embeds source hashes, parses the CSVs,
verifies BSE symbol/ISIN `INE002A01018`/security code `500325`/series `A`/source
segment/trade date, verifies the exchange calendar, uses append-only inserts
only, and uses fixed review time `2026-12-15T19:00:00+00:00` for deterministic
output.

| Date | Action | Official BSE source SHA-256 | Official OHLCV |
| --- | --- | --- | --- |
| 2026-07-08 | Append official bar | `d7beca1c3e72bb22075c00ea381a72fe01b6bd46620f6a5e452b8ce07df00b1a` | `1299.60 / 1303.20 / 1271.80 / 1276.00`, vol `839392` |
| 2026-12-08 | Append official bar beside existing Yahoo row | `7310a27000659f821fbbbb67bd5dbd781891c159b2dc9246d1e94880487b82fa` | `1330.00 / 1341.40 / 1321.40 / 1326.50`, vol `977802` |
| 2026-12-10 | Append official bar | `ea4f6b788a016f2e59d09bfc22b0a7440865673e0b0ad3a01d46cd6e6f07130d` | `1321.50 / 1324.95 / 1275.00 / 1277.75`, vol `2061488` |
| 2026-11-13 | Append conflict review `XBOM:RELIANCE|1d|2026-11-13` | `3151fc64585f9071603ca55373017d60ad05a243e77ab62fc69df2d01ec8dda9` | Official `1337.00 / 1351.00 / 1324.05 / 1339.60`, vol `1553535` |
| 2026-11-23 | Append conflict review `XBOM:RELIANCE|1d|2026-11-23` | `91f39965091fd2469c4c681af15fc8f2915fa7710feb13bc90c9cee31fd00480` | Official `1377.60 / 1389.95 / 1347.50 / 1352.50`, vol `558137` |

No prices or volumes are fabricated. Existing Yahoo and BSE rows are preserved;
no silent overwrite occurs. Conflict-review records include source file, hash,
official bar identity/values and disagreeing candidate values; deterministic
effective reads select official BSE rows.

### 3.3 Production dry-run (zero writes)

Evidence: `tmp/production_readiness_2026-12-15/evidence/production_dry_run_report.json`.
Target: production XBOM path. Mode `dry_run`, `production_path=true`,
`writes_performed=false`, `target_unchanged=true`. Before/after raw hashes are
identical:

- Main: `e4452be8dd12f726ca6304472f50796c010ddcd8bfe13b9b3ebb44668e3650a0`
  (6,021,120 bytes)
- WAL: `c1c518d0de24f3cc358399b13c53d9a212833591b5cb13d6facb36bca218057a`
  (4,128,272 bytes)
- SHM: `a8ca4b80cb3a9f47f0732befc76ccae271055041307f0afeb6569bde51d5e38c`
  (32,768 bytes)

Expected after apply (no pending WAL): main
`ecc4a694ef21acbb28f1e7909c0f8a1f36cca9f700c36e0c715cc5c599a82f21`
(6,066,176 bytes), WAL empty; `market_bars=2,061`,
`market_corrections=3`; XBOM RELIANCE daily **225 bars / 212 sessions**;
provider counts **207 BSE + 18 Yahoo**; missing `[]`; unresolved `[]`;
resolved `["2026-11-13","2026-11-23"]`; 132 financial tables unchanged;
changed tables only `market_bars` and `market_corrections`.

### 3.4 Isolated validation, idempotency and rollback

- Copy A: `package_A_dry_run3.json` (zero-write dry run, target unchanged);
  `package_A_apply.json` (apply succeeded, actual main hash matched simulation
  `ecc4...`, raw baseline backup `backup_A/` main `e445...` + WAL `c1c5...`,
  3 bars + 2 reviews appended, preflight PASS, financial tables unchanged);
  `package_A_repeat.json` (idempotent no-op, writes false, target bytes
  unchanged); `package_A_rollback.json` (raw baseline restored exactly,
  `restored_matches_manifest=true`).
- Copy B: `package_B_apply.json` and `package_B_repeat.json` repeat the same
  result on an independent fresh raw copy (hash `ecc4...`; repeat no-op).
- `package_B_vs_accepted.json`: package B daily bars equal accepted repaired
  dataset (225 bars / 212 sessions; provider counts 207/18; bar digest
  `570351737d7c24bce4fa64f6314342a8b68d4fe068c5b03013497894a4368a97`);
  effective reads equal; reviews equal excluding identity/timestamps (3
  `market_corrections` rows: 2 `daily_bar_conflict_review` + 1 old `bar`).
- `postfmt_A_dry_run.json` confirms the same expected hash after script
  formatting.

### 3.5 Proposed production execution and rollback

`package/PRE_EXECUTION_CHECKLIST.md` records exact before/after hashes, counts,
proposed changes, verification checks and the stop point. Production apply is
guarded by `--allow-production` and is **not authorized**. Rollback restores
the raw main+WAL backup and verifies manifest hashes; it does not stop processes
and also requires `--allow-production` on the production path. Operator commands
are in the checklist and are not executed in this campaign.

**Workstream B verdict: PASS** for the prepared, verified and reversible
remediation package. **Production data repair: NOT AUTHORIZED.**

## 4. Workstream C — market-open monitoring-only acceptance

Prepared fresh isolated environment: `tmp/market_open_acceptance_2026-12-16/`
(copies of accepted isolated repaired XBOM `94cc...`, XNSE `917c...`, service
copy `f7d8...`, isolated config, API launcher, verification script and
monitoring acceptance driver). Preparation evidence:
`tmp/production_readiness_2026-12-15/evidence/market_open_environment_preparation.json`.

Checks all true:

- Isolated root contains all copies; only XNSE is configured as a host store.
- Independent capabilities: `runtime_actions=false`, `monitoring_actions=true`,
  `ingest_actions=false`.
- Isolated API config/launcher sets `NOVACONTROL_SERVICE_CONFIG` to the isolated
  config; no production path is referenced in the isolated config; no tokens,
  secrets or credentials persisted.
- Ports 8036 (API) and 5176 (UI) free; isolated lock and host service DB absent;
  API runtime absent; no process started.
- Zero orders, fills, execution intents and authorizations in isolated XNSE
  (and XBOM), and zero financial mutations.
- Driver contains clean shutdown and emergency cleanup in `finally`
  (`_stop_process` for API and host); `run_at_market_open.py` refuses to run
  outside an official trading day/session so a deferred cycle cannot be
  misreported.
- Preparation time: **2026-12-15T19:06:22+05:30 / 13:36:22 UTC** (after market
  close). Next eligible official session: **2026-12-16 09:15–15:30 IST /
  03:45–10:00 UTC**; 2026-12-16 verified as a trading day by the exchange
  calendar.
- Production hashes were unchanged before/after preparation; no production
  host or process was started.

**Market-open monitoring verdict: NOT VERIFIED.** The earlier Phase D 29/29
result was an after-close deferred `OUTSIDE_TRADING_SESSION` cycle and is not a
market-open pass. No clock was simulated. The environment is preserved; the next
concrete action at the next eligible session is:

```bash
# From novamarket/, only during the official 2026-12-16 09:15-15:30 IST session
PYTHONPATH=src ../.venv/Scripts/python.exe \
  tmp/market_open_acceptance_2026-12-16/run_at_market_open.py
```

After the run, verify the new isolated evidence under
`tmp/market_open_acceptance_2026-12-16/evidence/monitoring_acceptance.json` and
re-check raw production hashes. Do not start the production host.

## 5. Integrated verification

Commands run from `novamarket/` with `PYTHONPATH=src ../.venv/Scripts/python.exe`:

| Command scope | Result | Log / exit |
| --- | --- | --- |
| `pytest -q tests/test_monitoring_execution_ingestion_separation.py tests/test_c7_readiness.py tests/test_bse_bhavcopy.py tests/test_novamarket_daily_bar_completeness.py tests/test_novamarket_session_dedupe.py tests/test_novamarket_official_bridge.py tests/test_novamarket_host.py tests/test_novamarket_host_pipeline.py` | 164 passed, 13 subtests passed, 0 failed, 0 skipped, 64.14s | `evidence/regression_focused_host_xbom.txt`, rc 0 |
| `pytest -q tests/test_novamarket_autonomy.py tests/test_novamarket_at04.py` | 56 passed, 0 failed, 0 skipped, 75.44s (139 warnings) | `evidence/regression_autonomy_at04.txt`, rc 0 |
| `pytest -q tests/test_novamarket_api.py` | 66 passed, 353 subtests passed, 0 failed, 0 skipped, 265.75s (385 warnings) | `evidence/regression_api.txt`, rc 0 |
| `pytest -q tests/test_novamarket_host.py` after the typing-only annotation cleanup | 27 passed, 0 failed, 16.77s | host rerun, rc 0 |
| `compileall` on changed source/test and new package/acceptance scripts | passed | `evidence/static_checks_final.txt`, rc 0 |
| targeted mypy on `host/store.py`, `host/supervisor.py`, `tests/test_novamarket_host.py` | Success: no issues in 3 source files | `evidence/static_checks_final.txt`, rc 0 |
| targeted Ruff on changed project/test files and new package/acceptance scripts | All checks passed | `evidence/static_checks_final.txt`, rc 0 |
| `git diff --check` | rc 0 (CRLF warnings only) | `evidence/static_checks_final.txt`, rc 0 |

No test batch timed out. No UI code changed in this campaign, so frontend
tests/TypeScript/build were not rerun; the prior frontend 171 passed, `tsc -b`
and production build results remain preserved. Full repository tests were not
rerun in a single pass; the prior Phase E 2,300 passed / 2 skipped baseline is
preserved. **Regression verdict: PASS for the required relevant groups.**

## 6. Remaining operator approvals and follow-ups

1. **Production XBOM data repair — NOT AUTHORIZED.** Requires explicit approval
   before running the package apply/rollback. Use
   `package/PRE_EXECUTION_CHECKLIST.md`; a separate approval is needed to stop/
   start the production host through approved process control. Do not clear
   locks or terminate processes.
2. **Production service DB runtime metadata.** The status read code is mitigated
   and tested; no production DB change is needed for the data integrity result.
   Any operator request to normalize/checkpoint the production service DB is a
   separate production write/process-control action and is not authorized here.
3. **Market-open acceptance — NOT VERIFIED.** Run the preserved isolated
   environment during the next eligible session (2026-12-16 09:15–15:30 IST)
   using the command in section 4. A deferred/OUTSIDE_TRADING_SESSION result is
   not a pass; do not simulate the clock.
4. **No production deployment, commit or push** was made. All changes remain
   uncommitted in the worktree; production hashes are recorded in section 7.
5. Production ingestion and autonomous execution remain disabled/blocked;
   zero production orders, fills, intents, authorizations or financial changes.

## 7. Production hash confirmation (campaign close)

Recorded raw at **2026-12-15T19:21:35+05:30 / 13:51:35 UTC** in
`evidence/production_hashes_final.json`; all values were unchanged throughout
the campaign:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `data/service/service.sqlite3` | 184,320 | `8eec475417fa6f91e16fae523c9b0b2731ef618751ddb209d79eafee50cf7059` |
| `data/service/xbom/novamarket.sqlite3` | 6,021,120 | `e4452be8dd12f726ca6304472f50796c010ddcd8bfe13b9b3ebb44668e3650a0` |
| `data/service/xbom/novamarket.sqlite3-wal` | 4,128,272 | `c1c518d0de24f3cc358399b13c53d9a212833591b5cb13d6facb36bca218057a` |
| `data/service/xbom/novamarket.sqlite3-shm` | 32,768 | `a8ca4b80cb3a9f47f0732befc76ccae271055041307f0afeb6569bde51d5e38c` |
| `data/service/xnse/novamarket.sqlite3` | 6,701,056 | `be7f9b93724d044592e47c30c9ce7c6a621692aa361b100f046a8f8ae1b7320a` |
| `data/service/xnse/novamarket.sqlite3-wal` | 4,124,152 | `f98190402c8e360a03543c99f1378a4e8cc16e18ef071394ac69165d2a89c100` |
| `data/service/xnse/novamarket.sqlite3-shm` | 32,768 | `72b71345c24f2f0785b9c3f2c552ca182bf20ee14be07b349dc5f2652ddb5cc3` |

## 8. Evidence index

| Evidence | Path |
| --- | --- |
| Consolidated report | `docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md` |
| Drift reproduction | `tmp/production_readiness_2026-12-15/evidence/drift_reproduction.json` |
| Raw production copy bootstrap | `tmp/production_readiness_2026-12-15/evidence/production_copy_bootstrap.json` |
| Production vs accepted comparison | `tmp/production_readiness_2026-12-15/evidence/production_vs_accepted_comparison.json` |
| Production dry-run | `tmp/production_readiness_2026-12-15/evidence/production_dry_run_report.json` |
| Isolated package A/B/rollback evidence | `tmp/production_readiness_2026-12-15/evidence/package_A_*.json`, `package_B_*.json`, `postfmt_A_dry_run.json`, `backup_A/`, `backup_B/` |
| Package matches accepted isolated | `tmp/production_readiness_2026-12-15/evidence/package_B_vs_accepted.json` |
| Operator checklist | `tmp/production_readiness_2026-12-15/package/PRE_EXECUTION_CHECKLIST.md` |
| Market-open environment preparation | `tmp/production_readiness_2026-12-15/evidence/market_open_environment_preparation.json`; `tmp/market_open_acceptance_2026-12-16/` |
| Regression logs | `tmp/production_readiness_2026-12-15/evidence/regression_*.txt` and `.rc` |
| Static checks | `tmp/production_readiness_2026-12-15/evidence/static_checks_final.txt` |
| Production final hashes | `tmp/production_readiness_2026-12-15/evidence/production_hashes_final.json` |
| Existing isolated PASS | `tmp/capability_xbom_acceptance_2026-12-13/evidence/` (`phase_e_summary.json`, `monitoring_acceptance.json`, `historical_repair_apply.json`, `full_history.json`, etc.) |

# NovaMarket Phase 1 — Final Acceptance (NM-AUD-01 to NM-AUD-04)

**Date:** 2026-12-15 (IST session; live clock is outside trading hours)
**Scope:** isolated copies only. No commit, push, deploy, reset or clean.
No real or paper order, wallet, ledger, portfolio or authorization change.
**Supersedes:** `NM_PHASE1_HIGH_SEVERITY_REMEDIATION_2026-12-13.md` and
`NM_WEEKEND_AUDIT_01_04_REMEDIATION_2026-12-13.md` (both PARTIAL).
**Defect register:** `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md` (18 defects).
**Per-item reports:** `NM_AUD_01_LEASE_REPORT_2026-12-15.md`,
`NM_AUD_02_SCHEDULER_REPORT_2026-12-15.md`,
`NM_AUD_03_FRESH_DECISION_REPORT_2026-12-15.md`,
`NM_AUD_04_CONSUMER_INTEGRATION_REPORT_2026-12-15.md`.

## 1. Verdict

| Item | Verdict | Main evidence |
|---|---|---|
| NM-AUD-01 lease and takeover | PASS | `tmp/nm_acceptance/lease_evidence.json`, `nm01_lease.log` |
| NM-AUD-02 scheduler restart | PASS | `tmp/nm_acceptance/scheduler/*.json` |
| NM-AUD-03 fresh and stale decisions | PASS (fresh path in controlled clock) | `tmp/nm_acceptance/fresh_path_evidence.json` |
| NM-AUD-04 consumer integration | PASS (isolated copy) | `tmp/nm_api_isolated/consumer_trace.json`, `api_store_evidence.json` |
| Desktop and mobile UI | PASS for the layout and error checks; see section 8 | `tmp/nm_acceptance/ui/*.png`, `ui_evidence.json` |

Limit: the live clock is outside trading hours. The fresh-decision success
path ran in a controlled-clock harness. The live API covers restart,
persistence, staleness and UI. This is stated, not hidden.

## 2. Root causes and fixes

| Defect | Root cause | Fix |
|---|---|---|
| NM-AUD-01 | The autonomy lease expired during a long monitoring cycle; renewal was not run on the cycle path. | Renewal runs on the cycle path and in a keeper thread. Lease is not raised. Forced DB lock is retried and recovers. |
| NM-AUD-02 | PM depended on the API runtime and lease. A restart could re-run or drop a catch-up cycle. | Scheduler restart is idempotent: one catch-up cycle, deferred outside session, no duplicate on second restart. |
| NM-AUD-03 | The decision pipeline was idle, and the UI showed `Decision Completed` with no fresh data. | Fresh cycle completes and records a decision. Stale data is labelled stale. Execution gate still refuses. |
| NM-AUD-04 | Official bridge bars (209) were not in the store the API reads, so consumers saw `STALE_DATA`. | 209 bridge bars imported into the isolated API store. Re-import gives 209 duplicates, 0 conflicts. |
| FC-TGT | Forecast target calculation in `forecasting/engine.py`. | Fixed. Forecasting and statistical tests pass (121). |
| Rankings UI | Duplicate React keys. | Deduped on `code|detail` in `web/src/pages/Rankings.tsx`. |
| Autonomy heartbeat | `status()` did not return `heartbeat_at`, so the reliability view showed `—` while the lease was held. | `heartbeat_at` added to the status body in `autonomy/runtime.py`. Live reliability now returns the value. |

## 3. Files changed in this phase

- `src/novacontrol/novamarket/forecasting/engine.py` (FC-TGT)
- `src/novacontrol/novamarket/autonomy/runtime.py` (heartbeat in status)
- `web/src/pages/Rankings.tsx` (duplicate keys)
- `tmp/nm_api_isolated/prepare_api_store.py` (bridge import, isolated only)
- `tmp/nm_acceptance/*.py` (evidence harnesses, isolated only)

Changed files are not committed. Existing dirty entries and untracked files were kept.

## 4. Database backup and import evidence

- Isolated store: SQLite backup of production `data/novamarket.sqlite3`, plus a patched JSON config (`enabled=true`, `mode=observe`, universe `XNSE:RELIANCE`, `XBOM:RELIANCE`; ingestion and gateway off).
- Import: 209 bridge bars inserted into the same isolated file. `market_bars` 37906 → 38115.
- Re-import: 209 duplicates, 0 conflicts.
- Evidence: `tmp/nm_api_isolated/api_store_evidence.json`.

## 5. Process lifecycle

- Isolated host run: exit 0, 2 ticks. Log shows starting, ready, stopping, stopped (`tmp/nm_acceptance/host_run.log`).
- Isolated API on 8001 restarted several times; each start reached `Uvicorn running`. Port 8000 was never touched.
- Baseline API on 8002 returns `STALE_DATA` for the same symbol.

## 6. Lease and takeover (NM-AUD-01)

- 75 s cycle with the lease valid throughout.
- Delayed renewal recovered.
- Forced `database is locked` error, then recovery.
- Second owner refused.
- Takeover after 60.7 s; old owner fenced.
- Duplicate replay refused.
- Execution gate returns `AUTHORIZATION_UNAVAILABLE`.
- Clean restart reacquired the lease.
- Durable rows in `autonomy_control_events`.
- Run twice; both PASS.

## 7. Scheduler restart (NM-AUD-02)

- Stop, restart and second restart.
- Exactly one catch-up cycle, deferred by `OUTSIDE_TRADING_SESSION`.
- Second restart created no new cycle.
- Lease owner changed correctly.
- Financial counts identical before and after: wallets 18, ledger 42, positions 1, history 1, orders 1, fills 1, authorization 0, intents 0.

## 8. Fresh and stale decisions, consumer integration (NM-AUD-03, NM-AUD-04)

- Fresh cycle `mon_6bd615a7130b4fa582bf41ac8a05f7c9` completed.
- Decision `drun_7a5137ccec2ca014` completed with 0 signals. It is blocked by `technical_context_insufficient bars=0 required=21`. This is a correct refusal, not a fake success.
- Execution refused. Financial counts unchanged.
- Consumer trace: 8001 XNSE close 1284.70 on 2026-12-11, eligible in rankings. XBOM 1282.2. Baseline 8002 returns `STALE_DATA`.
- Service page `last decision` uses the host pipeline `last_run` (2026-11-26 XNSE, 2026-11-27 XBOM). It is a real older run, not the latest decision. It is an honest age label, not a fake fresh result.

## 9. UI evidence

- Screenshots: `tmp/nm_acceptance/ui/desktop_1440_{service,autonomy,rankings}.png` and `mobile_390_{service,autonomy,rankings}.png`.
- Overflow 0 at both widths. Console errors 0.
- Autonomy desktop and mobile, and Service mobile, were viewed: content loads.
- Not verified by eye: the Service desktop capture was not re-viewed after the final run. The user should open it.
- Autonomy heartbeat: the field now carries a value from the API. The screenshot was taken before this change; re-capture is needed to show it.

## 10. Regression results

| Run | Result | Log |
|---|---|---|
| Autonomy baseline group (10 files) | 399 passed, 5 subtests, exit 0 | `tmp/nm_acceptance/pytest_baseline359_rerun.log` |
| Group 2 (12 files: lease, bridge, completeness, host, pipeline, scan, marketdata, api, prep, forecasting, statistical, at03) | 416 passed, 2 skipped, exit 0 | `tmp/nm_acceptance/pytest_groups2_rerun.log` |
| `npx tsc -b`, `npm run build` | exit 0 | — |
| `git diff --check` | exit 0 | — |
| `ruff check` bridge test | passes | — |
| `mypy` on `forecasting/engine.py` | clean | — |
| `ruff check` on `forecasting/engine.py` | 3 findings, same count as HEAD (pre-existing) | — |

Not run in this phase: the full `tests/` suite (71 files) in one pass. Only the groups above were run. The remaining files were not run and are not claimed here.

## 11. Production hashes

Before (from `tmp/nm_host_daily_2026-12-12/isolated_prepare.json`):
- Host XNSE DB: `be7f9b93724d…7320a`
- Host XBOM DB: `e4452be8dd12…3650a0`
- API store `data/novamarket.sqlite3`: `33656d3f436e…b258`

After: recomputed in section 13.

## 12. Per-defect verdicts

The 18 defects are in `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`. The four audit items (NM-AUD-01..04) and the UI and FC-TGT items are PASS as stated in section 1. Any of the other register entries that were not re-checked in this phase keep their original status and are not claimed here.

## 13. Production hashes after and state

Read-only check, 2026-12-15. No writes, checkpoint, vacuum, restore or lock change.

- XNSE main file `data/service/xnse/novamarket.sqlite3`: `be7f9b93724d…7320a`, 6,701,056 B. Same as before.
- XBOM main file `data/service/xbom/novamarket.sqlite3`: `e4452be8dd12…3650a0`, 6,021,120 B. Same as before.
- API store `data/novamarket.sqlite3`: `33656d3f436e…b258`. Unchanged.
- WAL files recorded: XNSE `f9819040…c100`, XBOM `c1c518d0…8057`. A WAL can hold committed pages not yet in the main file, so main-file hashes alone do not prove the live state.
- SQLite integrity check was NOT run. Production integrity is not confirmed.
- Host lock `data/service/service.lock` names PID 21804, which is not running. The lock is stale. It was NOT cleared. Clearing it or restarting the host needs operator action.

## 14. Final verdicts (2026-12-15)

| Scope | Verdict |
|---|---|
| NM-AUD-01..04 | PASS (isolated copy). NM-AUD-03 fresh path ran in a controlled clock. Production not proven. |
| NM-AUD-05..18 | OPEN or PARTIAL. No named regression test exists in `tests/`. See the register. |
| Full 18-defect campaign | NOT CLOSED |
| Production main-file and WAL evidence | PARTIAL. Hashes recorded; no integrity check; stale host lock not resolved. |
| Autonomy UI | PASS WITH LIMITATIONS. Held, Running, heartbeat, valid owner and Recovery No shown on desktop and mobile. Stale, stopped, monitoring and blocked states not exercised. |
| Service UI | PASS WITH LIMITATIONS. Desktop and mobile show Cycle Stale, Decision Not Current and "last decision 18 days ago", and the host card reads Stopped. The page header text (captured) reads "RUNNING", and the Service page copy says it never reports RUNNING. This header label is not yet explained and is open. Mobile top region viewed: no clipping. No overflow or console errors. Lower mobile sections not viewed. |
| Regression coverage | PARTIAL. 81 of 232 `tests/test_*.py` files run in 7 batches; all passed. Remaining 151 files not run. |
| Documentation completeness | PARTIAL. Register reconciled; STATUS and DEVELOPMENT_LOG updated; NM-AUD-05..18 still open. |

### Regression batches (2026-12-15, `tmp/nm_acceptance/regression/`)

| Batch | Result | Exit | Duration |
|---|---|---|---|
| 1 | 559 passed, 445 subtests | 0 | 630 s |
| 2 | 277 passed, 7 subtests | 0 | 197 s |
| 3 | 404 passed, 2 skipped, 42 subtests | 0 | 326 s |
| 4 | 291 passed, 10 subtests | 0 | 137 s |
| 5 | 470 passed | 0 | 107 s |
| 6 | 469 passed, 30 subtests | 0 | 183 s |
| 7 | 149 passed, 22 subtests | 0 | 51 s |

Total: 2,619 passed, 2 skipped, 0 failed. Scope is the 81-file NovaMarket and related set, not the whole suite.

### Other checks

- `npx tsc -b`: exit 0.
- `npm run build`: exit 0. `web/package.json` has no test script, so no frontend test run.
- `mypy` on the 4 changed Python files: `Success: no issues found in 4 source files`, exit 0.
- `ruff check`: exit 1, 8 findings. All 8 also appear at HEAD. `autonomy/monitoring.py` (no diff vs HEAD): 3 SIM105 and 1 UP041. `autonomy/runtime.py`: 1 I001 (also at HEAD). `forecasting/engine.py`: 3 (UP035, two F401; same count as HEAD). Not fixed in this phase.
- `py_compile` on the 4 files: exit 0.
- `git diff --check`: exit 0. Line-ending warnings only (CRLF).

Not run: full `tests/` suite, end-to-end browser tests, live market data checks.

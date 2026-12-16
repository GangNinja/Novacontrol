# NovaMarket Phase 1 — High-Severity Remediation (NM-AUD-01 to NM-AUD-04)

Date: 2026-12-13 (report written 2026-12-12 at the isolated-preparation stage)
Branch: `feature/novamarket`, HEAD `f742379`. Nothing committed, pushed or deployed.

Verdict summary: **all four defects PARTIAL.** Source paths exist and pass focused
tests. No live or isolated-runtime proof of restart, takeover or the integrated chain
exists yet. Phase 1 is **not closed**.

## 1. Original defects and root causes

- **NM-AUD-01 (monitoring lease):** the monitoring lease could expire during a long
  cycle, so a second worker could take over.
- **NM-AUD-02 (PM scheduler):** the PM scheduler was not reliably persistent across
  API restarts.
- **NM-AUD-03 (decision execution):** a completed monitoring cycle could be reported as
  a completed decision, with no real decision evaluation.
- **NM-AUD-04 (official data):** official bars could be imported without proof that the
  rejection paths (conflict, invalid timestamp, missing session) hold.

## 2. Previous implementation and why it was insufficient

- **NM-AUD-01:** `autonomy/runtime.py` already has an independent lease keeper thread
  (`_lease_keeper_loop`, `renew_or_recover`), token fencing and an expired-own-lease
  recovery path. The lease is 60 s by default. It was not proven with a cycle longer
  than 60 s in an isolated run.
- **NM-AUD-02:** `portfolio_management/scheduler.py` has a durable PM lease
  (`pm_scheduler_lease`), takeover after expiry, bounded catch-up (3 cycles) and
  restart reuse. It is hosted as an in-process asyncio task in `service.py`
  (`_start_pm_scheduler`). Restart with a running API was not proven.
- **NM-AUD-03:** earlier work added stale refusal and idempotency
  (`tests/test_novamarket_at03.py`, 31 pass). The isolated copies show a stale latest
  cycle (2026-11-27) and 0 execution intents. The UI was not viewed.
- **NM-AUD-04:** `marketdata/official_bridge.py` has preview, apply, a ledger and
  duplicate/conflict handling. Before this phase, it had no test for naive or missing
  timestamps and bad OHLCV values. It skips such rows into a `skipped` list.

## 3. Source changes

- `novamarket/tests/test_novamarket_official_bridge.py`: new test
  `test_invalid_timestamp_or_ohlcv_rows_are_skipped_never_inserted`. It forces three
  cases on a copy of the source: naive timestamp, empty timestamp, non-numeric close.
  Each must give `inserted == 0`, one `skipped` entry, and no target rows.
- Earlier in this weekend work: `forecasting/engine.py` `_target_at` fix (FC-TGT),
  with regression test `test_weekday_pre_open_cutoff_targets_that_days_session` in
  `tests/test_novamarket_forecasting.py`.
- No change was made to the lease code, the PM scheduler or the decision pipeline in
  this phase. The baseline showed they already exist, so no new code was needed for a
  claim I could not yet prove.

## 4. Database and schema changes

None. No migration was added. Production DBs were not touched.

## 5. Tests and exact results

- Baseline, lease/scheduler/decision set (`test_novamarket_autonomy.py`,
  `_at02`, `_at03`, `_at04`, `_at06_runtime_integration`, `_pi21`, `_scheduler`,
  `test_autonomy_orchestrator.py`): **359 passed, 2 subtests passed**, exit 0.
- `test_novamarket_official_bridge.py` after the new test: **6 passed, 3 subtests passed**.
- Earlier: `test_novamarket_forecasting.py` + `test_novamarket_statistical.py`: 121 passed.
- Earlier: `test_novamarket_at03.py`: 31 passed.

Not yet run for the required cases: a cycle longer than 60 s with live renewal, delayed
renewal, temporary renewal failure with recovery, process restart with takeover, and a
forced decision-pipeline failure with retry. Those need new focused tests or isolated runs.

## 6. Isolated runtime evidence

- NM-AUD-04 bridge (`tmp/nm_aud04_bridge_isolated/bridge_results.json`): dry run 209
  proposed; first apply 209 inserted, 0 conflicts; repeat apply 0 inserted, 209
  duplicates, 0 conflicts. Two instruments created in the scratch target only.
- NM-AUD-03 stale check (`tmp/nm_aud03_stale_isolated/stale_check_evidence.json`):
  latest completed monitoring cycle 2026-11-27 for both exchanges, stale at
  2026-12-12T18:31Z. 0 execution intents, 0 execution orders, 1 decision run each.
- Weekend forecast (`tmp/monday_opening_forecast_2026-12-14/forecast_evidence.json`):
  XNSE and XBOM RELIANCE forecasts generated on copies.
- No isolated API or host was started. Restart evidence is missing.

## 7. Cross-defect integration evidence

Not proven. The chain (data → scheduler → lease → cycle → decision → ranking → UI) needs
a running isolated API and correlated IDs. Not run.

## 8. UI verification

Not done. The Service and Autonomy pages were not viewed on desktop or mobile.

## 9. Financial integrity comparison

- The bridge sets `financial_mutation: false` and `orders_possible: false` in its
  ledger.
- Isolated copies show 0 execution intents and 0 execution orders after the decision run.
- No broker action, authorization, transfer or real-money path was touched.
- Monitoring and ingestion were not separated by a new flag test in this phase.

## 10. Remaining limitations and operator approvals

Per defect:

- **NM-AUD-01: PARTIAL.** Needs focused tests for the listed cases and an isolated
  restart run.
- **NM-AUD-02: PARTIAL.** Needs an isolated API restart to prove scheduled work is not
  lost. **Operator approval needed** to start an isolated API.
- **NM-AUD-03: PARTIAL.** Needs a fresh eligible cycle that runs a real decision, plus
  restart and forced-failure tests, plus a UI view. **Approval needed** for an isolated
  run and the Monday window.
- **NM-AUD-04: PARTIAL.** Conflict, invalid timestamp and invalid OHLCV rejection are
  covered. Invalid session and missing historical session are **not covered**
  (the bridge has no session or completeness check). The decision and ranking
  consumption of the 209 bars is **not proven**.

Not done in this phase:

- The integrated chain and UI checks.
- Updates to the 18-bug register, the remediation report, the NM-AUD reports, `STATUS.md`
  and `DEVELOPMENT_LOG.md`. These are still to do.
- Monday live session: not started, needs operator approval and the market window.

Operator approvals needed before closure: start an isolated API and host for restart
and takeover tests; a fresh decision-cycle run on copies; a UI view of the Service and
Autonomy pages.

---

> **Superseded (2026-12-15).** Replaced by `NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md` and the per-item NM_AUD reports dated 2026-12-15. The verdicts in this 2026-12-13 report (PARTIAL) are historical and are kept unchanged above.

# Stage C — Final Independent Reliability Audit (2026-11-28)

## 1. Verdict

**The stored system is reliable, but C7 is NOT READY for the 2026-11-30 session.**

- C1–C6 remain **PASS**; the natural C7 lifecycle remains **NOT VERIFIED**.
- One **blocking** finding: both isolated stores stop at **2026-11-26**, but
  **2026-11-27 was a completed NSE/BSE session**. A C7 run now would evaluate a
  bar series that is missing a completed session.
- The gap is **reproducibly fixable**: importing the official 27 November
  bhavcopy on throwaway copies produced 249 NSE and 201 BSE sessions, integrity
  OK, and the weekend quote then classified as `closed_market` instead of
  `stale`. It was **not applied** to the acceptance stores during this audit.
- Even after the gap is closed, **27 November was a HOLD on both exchanges**
  (fast SMA above slow, no fresh cross). **Monday 30 November is therefore a
  NO-SIGNAL session**, not a lifecycle-acceptance session.

This audit did not start C7, create an order, fill, position or ledger entry,
or modify either acceptance database (checksums unchanged).

## 2. Scope and method

Read-only inspection of both isolated stores, the production strategy, decision,
risk, execution, portfolio, ledger, reconciliation, autonomy and calendar code,
plus bounded test execution on fixtures. The only writes were to `tmp/` audit
script outputs and a throwaway probe copy per exchange.

| Activity | Result |
|---|---|
| Acceptance DB checksums before/after | unchanged (`68c75f86…`, `4734330a…`) |
| Audit checks | **55 checks, 52 passed, 3 failed** (all session-completeness) |
| C7 preflight | **25 gate items: 16 PASS, 4 FAIL, 3 NOT RUN, 2 WARN — `ready=false`** |
| Tests | **518 passed, 64 subtests, 2 skipped** |
| mypy | clean, 729 files |
| API reference | in sync, 936 routes |
| Ruff | 2,573 pre-existing findings repo-wide (no ruff gate; not remediated) |

## 3. Repository integrity

- Branch `feature/novamarket`, HEAD `d5a4780`.
- No commit, push, deploy, reset, clean or stash.
- Uncommitted work preserved: the Stage C docs, the prior
  `forecasting/engine.py` dedupe fix and its tests, plus unrelated `web/` and
  `docs/EXTRA*` changes from parallel work that this audit did not touch.
- New audit artifacts live under `novamarket/tmp/stage_c_reliability_audit/` and
  `novamarket/tmp/stage_c_remediation_evidence/`.

## 4. Execution dependency map (actual code)

| Stage | Owned by | Contract / persistence | Failure / idempotency | Evidence |
|---|---|---|---|---|
| Provider fetch | `MarketDataEngine.run_ingestion`, `ingest_history` | provider symbols → normalized observations/bars; `market_retrieval_log` | circuit breaker, retry budget; upsert keyed by instrument+provider+interval+timestamp | 58 market/session tests |
| Bar validation | `marketdata/models.py` (`OhlcvBar`), `quality.assess_bar` | OHLCV → quality/freshness flags | invalid bars rejected; partial excluded | audit: 0 violations, 0 partials |
| Calendar/session | `marketdata/calendar.py` (`ExchangeCalendar`) | exchange + moment → state, coverage, `last_session_close` | uncovered year reported, never assumed | session-schedule tests |
| Interval construction | multi-timeframe service | 5m components → 20m bars | recompute equality | 250/250 both stores |
| Indicators | `strategies/indicators.sma_series` | ordered closes → SMA series | pure function | audit SMA matrix |
| Strategy | `strategies/catalog.evaluate_trend` | `StrategyContext` → `SignalDecision` | insufficient history → `NO_SIGNAL`; never raises into a HOLD | strategy tests + 9-branch matrix |
| Decision | `AutonomyDecisionPipeline.run_cycle` | cycle + candidate → `strategy_signals`, `decision_evaluations`, `decision_proposals` | key = digest(cycle, strategy, version, portfolio, instrument, cutoff) | key reproduced exactly |
| Advisory forecast | `decision/forecast.py` | models → advisory refs | `forecast_authorizes_action=false` | 6 one_week models, 8/8 C2 checks |
| Risk NM-08 | `RiskEngine.assess` | proposal + snapshot → `risk_decisions` | fail-closed; data/forecast age, exposure, cash | 64 risk/execution negative tests |
| Execution NM-10 | `ExecutionEngine.submit`, `_submit_locked`, `process` | order → `execution_orders`, reservations, fills | replay by id; partial unique constraints | replay/timeout/restart tests |
| Portfolio/ledger | `PortfolioEngine`, `wallet/store.post` | fills → positions, `ledger_entries`, `wallet_transactions` | deterministic idempotency keys | 81 DB/wallet tests |
| Exits | autonomy exit records + execution | stop/target/trailing → one exit order | duplicate-exit suppression | AT-05/AT-06 scenarios |
| Reconciliation | `ExecutionReconciler.run`, `ExecutionEngine.reconcile` | orders/fills/ledger → `execution_reconciliations` | mismatch is an issue, never a pass | AT-04/AT-06 |
| Audit | `autonomy_execution_events`, `decision_events`, `execution_order_transitions` | append-only evidence | every run start/stop recorded | C1/C2 drivers 10/10, 8/8 |
| Runtime/lease | `autonomy/runtime.py` | lease ownership → `autonomy_runtime` | foreign/expired lease refused | C5/C6 evidence |

## 5. Previous defects reviewed

| ID | Defect | Root cause | Fix / test | Status |
|---|---|---|---|---|
| R-01 | BSE refused training at 161 sessions | 140-candle minimum alone does not supply 5 walk-forward origins (needs 180) | official bhavcopy to 200 sessions; refusal at 161 retained | resolved |
| R-02 | Forecast horizon mismatch | `5d` vs `one_week` labels | one canonical map, both directions | resolved |
| R-03 | Duplicate provider sessions counted | per-row count instead of per-session dedupe | 7 overlap sessions dedupe to 200; 5 tests | resolved |
| R-04 | 20m bars not session-anchored | interval bucket origin | 250/250 anchors, 1,000/1,000 components | resolved |
| R-05 | Per-bar writes blocked the loop | commit per bar | batch writer; latency measured | resolved |
| R-06 | Duplicate sessions | no session key | unique key; 0 duplicate rows | resolved |
| R-07 | Restart/lease recovery | stale lease could forward | C6 lease tests | resolved |
| R-08 | Zero-evaluation AT-03 rerun | cycle+cutoff already evaluated | idempotent by design; tested | resolved |
| R-09 | Stale BSE strategy signal | 14-close minimum on a new instrument | 200-candle evaluation `sig_cfa30a7fc98cfad0` | resolved |
| R-10 | C1 PARTIAL | NO_SIGNAL conflated with broken pipeline | Option A; 10 genuineness checks | resolved |

No previous fix regressed under the 518 tests run here.

## 6. New findings

### REL-01 — Missing completed session (BLOCKING, operational)

- XNSE: 248 sessions, last **2026-11-26**. XBOM: 200 sessions, last 2026-11-26.
- Exchange calendar: 27 November 2026 was **open/eligible**; `last_session_close`
  on Saturday is **2026-11-27 15:30 IST**.
- Consequence: a weekend quote from 26 November is correctly **`stale`**, and a
  C7 run would evaluate a bar series missing Friday.
- Remediation proven on copies with the official importers: XNSE **249**
  sessions, XBOM **201** sessions (208 bars), both integrity OK, 27 November
  closes 1382.60 / 1380.00, weekend freshness **`closed_market`**.
- Not applied to the acceptance stores. This is the release-blocking item.

### REL-02 — No session-completeness guard (HIGH)

The strategy evaluates the newest stored bar. NM-08's short-term data-age policy
is 24h but measures the **price observation's** age; with a live quote it passes
even when the daily bar series is missing a session. The active strategy's
`max_data_age_hours` is 72h, and at Monday 09:20 the stored 26 November bar is
**65.8h** old—inside that window. Therefore neither the strategy nor NM-08
detects a skipped completed session. A cross that occurred on the missing
session is invisible; conversely an older cross can remain "current" and be
executed on a later live quote.

Mitigation added: `tmp/stage_c_reliability_audit/c7_preflight.py` refuses
readiness unless the newest stored daily session equals the exchange's last
completed session. Recommended Stage D hardening: a first-class
`bars_current` precondition in monitoring/decision, with the bar session date
(not the quote time) as the evaluated cutoff.

### REL-03 — Cycle provenance is not date-bound (MEDIUM)

`DecisionPipeline` binds an evaluation to the supplied monitoring cycle and its
cutoff, but does not require the cycle's `trading_date` to equal the decision's
data session. The C2 replay is valid (it ran on the 27 November cycle whose
last completed bar was 26 November), but C7 must assert both dates explicitly.
The preflight records the cycle and the gap; the operator procedure requires a
fresh cycle for the acceptance session.

### REL-04 — HOLD with a flat portfolio (LOW, semantic)

`evaluate_trend` returns `HOLD` when fast > slow with no fresh cross even when
`held=false`; with fast < slow and flat it returns `NO_SIGNAL`. Both are
non-actionable in the pipeline, so there is no safety effect, but the label
"hold" on a flat book is imprecise. Do not change before C7 (it would alter C1
and BSE evidence); record as a Stage D cleanup.

### REL-05 — Two age limits (INFO)

The strategy declares `max_data_age_hours: 72` while the short-term NM-08 policy
is 24h. NM-08 is the sole authority for proposals; the strategy value does not
grant execution permission. Documented so operators do not read 72h as an
execution allowance.

### REL-06 — Ruff debt (LOW)

`ruff check src` reports 2,573 findings repo-wide. There is no ruff gate in CI;
mypy is the static gate and is clean. Not remediated here to avoid unrelated
churn.

## 7. Defects fixed in this audit

**None in product code.** No critical, reproducible product defect was found in
the reviewed paths. The blocking item is missing market data, not a code fault;
the new controls are the preflight gate and this audit harness. No test was
weakened and no threshold changed.

## 8. NSE verification

- 248/248 unique completed daily sessions; 0 duplicate rows, 0 OHLCV
  violations, 0 partial bars, 0 non-INR bars, monotonic per provider.
- Instrument `XNSE:RELIANCE`, exchange NSE, INR, Asia/Kolkata.
- Genuine HOLD (Option A) preserved: 10/10 checks, no proposal/order/fill.
- After the 27 November probe import: 249 sessions; HOLD, fast 1384.2333 >
  slow 1370.1778, previous already above; no fresh cross.

## 9. BSE verification

- 200 unique sessions / 207 rows; 7 sessions have two providers and dedupe to
  one session; 0 duplicate (instrument, provider, interval, timestamp) rows.
- `XBOM:RELIANCE`, exchange BSE, INR, Asia/Kolkata.
- 200 sessions satisfy 140 candles and ≥180 sessions for five walk-forward
  origins. 6 `one_week` models; `models("5d")` = 6; bridge `["one_week"]`.
- After the probe import: 201 sessions; HOLD, fast 1383.1667 > slow 1371.9222,
  previous already above; no fresh cross.

## 10. Forecast verification

Canonical map verified both directions: `1d↔next_session`, `3d↔few_sessions`,
`5d↔one_week`, `30d↔one_month`, `90d↔three_months`; intraday labels unchanged.
The BSE advisory forecast `fc_33a91daf96df1338b64f` remains retrievable;
`forecast_authorizes_action` is hard-coded `false`; no proposal was created from
a forecast in either store.

## 11. Risk and authorization

- NM-08 is the sole risk authority (`RiskEngine.assess`); NM-10 is the sole
  paper-execution authority (`ExecutionEngine`).
- Negative paths passed: insufficient cash, excessive size, restricted
  instrument, stale data, missing authorization, expired proposal, paused and
  stopped runtime, duplicate request, invalid lease, rejection not overridable.
- All negative cases fail closed. No limit was lowered.
- `risk_decisions=0`, `proposals=0`, `orders=0`, `fills=0`, `positions=0` in
  both stores.

## 12. Database and transaction integrity

- `pragma integrity_check`: `ok`, both stores.
- Unique constraints and deterministic ids prevent duplicate orders/fills/
  ledger entries; 81 database-resilience and wallet tests passed, including
  busy/locked writes, replay and rollback.
- Restart/timeout paths reconcile before retry; a pending fill is reversed on
  restart; a timeout after NM-10 commit does not create a second order.
- No partial workflow left an ambiguous terminal state in the tested scenarios.

## 13. Idempotency and retry

The stored evaluation key was independently reproduced with
`digest_payload({cycle, strategy, version, portfolio, instrument, cutoff})`, and
a changed cutoff yields a different id. The previous HOLD therefore suppresses
only the same cycle+cutoff; a new 30 November cycle produces a new evaluation.
The zero-evaluation AT-03 rerun is correct idempotency, not a stuck pipeline.

## 14. C7 dry-run (no financial mutation)

| Case | Expectation | Evidence | Result |
|---|---|---|---|
| A. Genuine HOLD | decision persists, no order/fill/mutation | C1/C2 evidence + zero counts | PASS |
| B. Actionable fixture | full paper entry/exit accounting | AT-04/05/06 entry, stop, target, partial, learning | PASS |
| C. Missing/stale data | fail closed, diagnostic | execution/risk/AT-04 stale tests | PASS |
| D. Risk rejection | recorded, no execution | risk rejection/over-capital tests | PASS |
| E. Duplicate request | one order/fill/ledger entry | replay tests | PASS |
| F. Interrupted workflow | recover without duplicate | timeout/restart/pending-fill tests | PASS |
| G. Reconciliation mismatch | detected, lifecycle not complete | reconciler + AT-06 runtime test | PASS |

The dry-run is software-path verification on fixtures; it is **not** natural
market acceptance evidence.

## 15. Failure injection results

- Timeout before/after commit: recovered, no duplicate (AT-04, AT-05).
- Restart after intent: no second order; pending fill reversed (AT-04/execution).
- Duplicate exit trigger: suppressed; partial exit keeps correct remainder.
- Paused mode: entries blocked, protective exit allowed.
- Database busy/locked: bounded retry/refusal, no partial commit.
- Lease expiry/foreign owner: refused (C5/C6).
- All injected failures left a diagnosable error code or reconciliation record.

## 16. Performance and resources

Measured on this host, no invented targets:

| Operation | Median | p95 |
|---|---|---|
| 3/9 evaluation, 200 closes | 0.61 ms | 1.88 ms |
| Horizon canonicalization | 0.0003 ms | 0.0006 ms |
| SQLite daily scan (207 rows) | 8.64 ms | 10.11 ms |

These are bounded microbenchmarks only. No app-level event-loop soak, memory
profile, queue-depth measurement or connection-leak test was run; those remain
**unverified**. No performance target was invented.

## 17. Exact test commands and counts

```
PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_novamarket_execution.py tests/test_novamarket_risk.py \
  tests/test_novamarket_portfolio.py tests/test_novamarket_at04.py \
  tests/test_novamarket_at05.py -q -p no:cacheprovider
# 182 passed

PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_novamarket_at06.py tests/test_novamarket_at06_end_to_end.py \
  tests/test_novamarket_at06_runtime_integration.py \
  tests/test_novamarket_strategies.py tests/test_novamarket_forecasting.py \
  tests/test_stage_c_remediation.py -q -p no:cacheprovider
# 197 passed, 35 subtests passed

PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_market_session_schedule.py tests/test_novamarket_marketdata.py \
  -q -p no:cacheprovider
# 58 passed, 7 subtests passed, 2 skipped

PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_novamarket_database_resilience.py tests/test_novamarket_wallet.py \
  -q -p no:cacheprovider
# 81 passed, 22 subtests passed
```

**Total this audit: 518 passed, 64 subtests, 2 skipped.** Both skips are live
provider verification and require `NOVAMARKET_LIVE_TESTS=1`; they were not
converted to passes and no live provider call was made. The earlier 216-file matrix (8,189 passed / 6,426 subtests / 3 skipped)
is historical and was not re-run.

## 18. Before/after checksums

| Store | Before | After |
|---|---|---|
| XNSE | `68c75f86c613c1245d1e2b9942b1c8389bb89e79a4ad93d0eb6027e9efb37704` | same |
| XBOM | `4734330a43892ffd9ec772d9630d1ec2b6dc88b02d0cdbf7803ac46adb141c2f` | same |

## 19. 2026-11-30 readiness

**NOT READY** as a lifecycle-acceptance session:

1. Both stores lack the completed 27 November session (REL-01).
2. With the correct session added, 27 November is a HOLD on both exchanges, so
   Monday is a **NO-SIGNAL** session by the strategy's own rule.
3. A live quote, provider availability and lease ownership were not tested here
   (`NOT RUN`), and must be checked on the day.

The correct action for Monday is either to ingest 27 November and record an
honest NO-SIGNAL session, or to wait for a session whose completed bar produces
a genuine crossover. C7 remains NOT VERIFIED either way.

## 20. Final matrix

| Area | Result |
|---|---|
| C1 NSE | PASS |
| C2 BSE | PASS |
| C3 intervals | PASS |
| C4 daily bars | PASS (stored data); completeness FAIL for 27 Nov |
| C5 pause/resume | PASS |
| C6 restart/lease | PASS |
| C7 readiness | **BLOCKED** (REL-01); Monday expected NO SIGNAL |
| Financial safety | PASS (no broker, no real money) |
| Data integrity | PASS for stored rows; completeness blocked |
| Risk authorization | PASS |
| Idempotency | PASS |
| Database consistency | PASS |
| Recovery | PASS (tested scenarios) |
| Regression tests | PASS (518) |
| Documentation | PASS (this audit + three reports) |
| Repository integrity | PASS (uncommitted, nothing destructive) |

## 21. Residual risks

- A long holiday gap can still hide a missing session; only the preflight gate
  checks completeness today (REL-02).
- Cycle provenance is not date-bound (REL-03).
- Live provider, websocket/quote freshness and a full session soak were not
  exercised.
- The 216-file matrix and multi-hour resource soak were not repeated.
- No zero-failure guarantee is implied; these are the known, bounded risks.

## Post-remediation update — 2026-11-28 18:28 UTC

The findings above are preserved as the audit record. Remediation status now:

- **REL-01 PASS.** Official 27 November NSE/BSE bhavcopy imported into both
  isolated acceptance stores through the existing importers. NSE 249 sessions,
  BSE 201 sessions (208 provider bars); both newest 2026-11-27; integrity `ok`;
  zero duplicate keys and zero OHLCV violations. Source checksums and row-level
  verification: `STAGE_C_REL01_DATA_COMPLETENESS_REMEDIATION_REPORT.md`.
- **REL-02 PASS (implementation + regression).** Typed
  `marketdata/completeness.py` guard integrated before `StrategyEngine.evaluate`;
  incomplete series persist NO_ACTION and never reach the strategy. 21 new tests.
- **REL-03 PASS (implementation + regression).** Evaluations now record
  `cycle_trading_date`, `bar_session` and the typed completeness payload; the
  evaluation key and duplicate suppression are unchanged.
- **C7 preflight `ready=true`** (20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN,
  generated 2026-11-28T18:28:50Z). The NOT RUN items are live quote, live
  provider and runtime lease; they are not passes.
- 27 November remains **HOLD** on both exchanges (NSE 3/9 1384.2333/1370.1778;
  BSE 1383.1667/1371.9222; prior bars also fast-above-slow). Monday 30 November
  is a **NO-SIGNAL** watch. C7 natural lifecycle **NOT VERIFIED**; Stage C
  **OPEN**.

# Stage C — REL-02 Completed-Bar Freshness Guard

**Date:** 2026-11-28
**Result:** **PASS (implementation + regression)** — production decision
evaluation now refuses a stale daily-bar series even when the quote is fresh.
**Not changed:** NM-08's 24-hour price-age policy, the strategy's 72-hour
`max_data_age_hours`, SMA periods, risk limits and data-quality thresholds.

## 1. Root cause

NM-08 measures the age of a **price observation**. A live quote obtained today
can therefore pass while the newest completed **daily bar** is from an earlier
exchange session. The strategy's 72-hour window makes that worse across a
weekend or holiday: a bar from Thursday is still "72 hours old" at Monday's
open, so the strategy can evaluate a series that is missing Friday's completed
session. Quote freshness and bar completeness are different facts and need
different checks.

## 2. Design

Two layers, both in the production package:

1. **Pure policy** — `src/novacontrol/novamarket/marketdata/completeness.py`
   - `BarCompletenessStatus`: `complete`, `missing_session`, `no_bars`,
     `incomplete_current_candle`, `future_session`, `duplicate_session`,
     `invalid_timestamp`, `unverified_exchange`, `unverified_calendar`,
     `unknown_exchange_state`.
   - `DailyBarCompleteness`: exchange, status, `usable`, expected session,
     newest bar session, bar count, session state, calendar-verified flag and
     human-readable reasons.
   - `assess_daily_bar_completeness(instrument, bars, now, calendar=None)` uses
     the instrument's real `ExchangeCalendar`; weekends and exchange holidays
     resolve to the prior completed session, so a valid holiday is not treated
     as missing data. Unknown exchange, missing calendar coverage, an unverified
     session state, a naive/invalid timestamp, a duplicate session, a future bar
     and an incomplete current candle all fail closed.
2. **Production integration** — `AutonomyDecisionPipeline`
   - Before calling `StrategyEngine.evaluate`, candidates are partitioned by
     `_daily_bar_completeness`.
   - Bars are deduped by **exchange-local session date** (using the instrument
     timezone); two providers on one BSE session are one session, not a
     duplicate.
   - Only complete series are put in the `instrument_ids` passed to the
     strategy. If none are complete, the strategy is not called at all.
   - An incomplete candidate is persisted as a `DecisionEvaluation` with
     `outcome=NO_ACTION`, `signal_id=""`, `data_quality=stale|unavailable`,
     explicit `daily_bars_incomplete` conditions (status, expected session,
     newest bar session) and an `evaluation.no_action` event carrying the typed
     completeness payload. No signal, proposal, order, fill or ledger entry is
     created.
   - A fresh quote cannot mask the stale series because the guard never consults
     quote freshness; NM-08 still runs afterwards and remains the sole risk
     authority.

The guard is deliberately **before** the strategy call. Filtering afterwards
would still let the strategy consume stale history and could produce a signal
from it.

### Legacy-adapter boundary

`_daily_bar_completeness` returns `None` only when the injected adapter has no
instrument lookup at all (a legacy/test double). If the lookup exists but the
instrument is missing, unreadable or has no `mic`/`asset_class`, the result is
`unverified_exchange` and the candidate is refused. The production
`MarketDataEngine` exposes the lookup and exchange metadata, so its path is
fail-closed. The no-lookup boundary is a documented residual, not a production
switch.

## 3. Behaviour matrix

| Situation | Verdict | Decision effect |
|---|---|---|
| Newest bar is the last completed session | `complete` | Strategy evaluates |
| Newest bar is one completed session behind | `missing_session` | Refused, NO_ACTION persisted |
| Weekend, Friday bar present | `complete` | Strategy evaluates |
| Exchange holiday, prior session bar present | `complete` | Strategy evaluates |
| Current session open, prior close present | `complete` | Strategy evaluates on prior close |
| Current-session partial candle present | `incomplete_current_candle` | Refused |
| Fresh quote, stale daily series | `missing_session` | Refused (quote is irrelevant to this check) |
| Exchange calendar coverage missing | `unverified_calendar` | Refused |
| Naive/invalid bar timestamp | `invalid_timestamp` | Refused |
| Two bars resolving to one session | `duplicate_session` | Refused (unless deduped by local date in the pipeline) |
| Unknown exchange/mic | `unverified_exchange` | Refused |
| Unknown session state | `unknown_exchange_state` | Refused |
| No bars | `no_bars` | Refused |

## 4. Test evidence

New file: `tests/test_novamarket_daily_bar_completeness.py` — **21 passed**.

Pure-policy cases (14): latest completed session present; latest missing;
weekend; real NSE 2026 holiday; current session open; incomplete candle; stale
bar with fresh quote; missing calendar coverage; invalid timestamp; duplicate
session; unknown exchange; unknown state; no bars; UTC↔IST date boundary.

Pipeline cases (7): incomplete bars never reach `StrategyEngine.evaluate` and
persist NO_ACTION with the expected/newest sessions; a missing/unregistered
instrument is refused with `unverified_exchange`; complete bars do reach it; two
providers on one session are not a duplicate; the same cycle and cutoff produce
the same evaluation id; a new cycle produces a new id; digest-key semantics are
unchanged.

Focused suites re-run green:

- Latest combined affected run (new file + decision/Stage C): **130 passed**
  (21 new + 109 existing `test_stage_c_remediation`, `test_novamarket_at03`,
  `test_novamarket_strategies`).
- `tests/test_novamarket_risk.py tests/test_novamarket_execution.py
  tests/test_novamarket_at04.py tests/test_novamarket_at06_runtime_integration.py`
  — **105 passed**.

## 5. Limitations

- The guard is integrated in the **decision pipeline**, not in monitoring. A
  monitoring-only snapshot can still be stale; it cannot authorize a decision
  through this path.
- Forecast-primary (PI-12) decisions are not routed through this daily-bar
  guard; C7 is the trend strategy. If forecasts are later used to authorize
  entries, they need an equivalent binding.
- The full 8,216-test repository suite was not completed in one shell window
  (it was still at 6% after 270 s). The affected suites above were run.
- No live provider call or live C7 evaluation was made, so the guard is unit and
  integration tested, not live verified.

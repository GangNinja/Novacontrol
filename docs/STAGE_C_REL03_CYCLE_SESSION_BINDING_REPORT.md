# Stage C — REL-03 Decision-Cycle / Bar-Session Binding

**Date:** 2026-11-28
**Result:** **PASS (implementation + regression)** — every trend-strategy
evaluation now records the decision cycle date and the exact completed bar
session it consumed, without changing duplicate-prevention semantics.
**Scope:** paper-only India NSE/XNSE and BSE/XBOM.

## 1. Problem

The decision cycle and the evaluated daily bar were not explicitly bound. An
evaluation carried its cutoff and provenance, but a reader could not tell which
**exchange session** the bar belonged to, nor whether the cycle date and the bar
date were the same eligible session. A cycle could therefore be persisted
against an older bar series without that relationship being auditable.

## 2. Implementation

`DecisionEvaluation` (`src/novacontrol/novamarket/decision/models.py`) gains
three fields, stored in the existing evaluation payload JSON (no schema
migration, no key change):

| Field | Meaning |
|---|---|
| `cycle_trading_date` | The monitoring cycle's `trading_date` (decision-cycle date) |
| `bar_session` | The exchange-local date of the newest completed bar actually evaluated |
| `session_eligible` | Whether the monitoring cycle was eligible for its market session |
| `daily_bar_completeness` | The typed guard result: status, usable, expected session, newest session, state, reasons |

They are populated in both persistence paths:

- `_evaluate_instrument` (normal strategy evaluation, including HOLD/NO_SIGNAL);
- `_record_incomplete` (REL-02 refusal: NO_ACTION with no signal).

Existing provenance remains: run id, monitoring cycle id, strategy id/version,
config digest, portfolio, instrument, exchange, horizon, market-data cutoff,
data quality, outcome, signal id, explanation, conditions and creation time.
An incomplete evaluation therefore preserves both the cycle date and the stale
bar's session, which is what makes the refusal auditable.

## 3. Idempotency semantics preserved

The evaluation key is unchanged:

```
digest(cycle_id, strategy_id, strategy_version, portfolio_id,
       instrument_id, cutoff)
```

- The same cycle and cutoff produce the same `evaluation_key` and the same
  `evaluation_id`; the store's existing `INSERT OR IGNORE` remains the duplicate
  guard.
- A genuinely new cycle (new `cycle_id`) produces a new key and a new
  evaluation, even if the bar session is unchanged.
- The guard does not replace, relax or bypass the store's duplicate prevention.
- The new fields are payload data only; they are not part of the key.

## 4. Tests

`tests/test_novamarket_daily_bar_completeness.py` (21 passed) includes:

1. Same cycle + cutoff → identical evaluation id (called twice, same id).
2. New cycle → different evaluation id, and each row records its own
   `cycle_trading_date` (2026-11-28 vs 2026-11-30).
3. `bar_session` is recorded as `2026-11-27` for a complete NSE series and
   `2026-11-26` for the refused stale series.
4. A cycle cannot silently evaluate stale bars: incomplete bars never reach the
   strategy and are persisted as NO_ACTION.
5. Timezone boundary: `2026-11-27T10:00Z` is 15:30 IST on 27 November (complete);
   `2026-11-27T19:00Z` is 00:30 IST on 28 November (future session for the
   27 November expectation, refused).
6. Digest-key semantics: same input same key; changed cutoff or changed cycle
   different key.

## 5. Limitations

- Historical evaluations written before this change have empty binding fields.
  They were not backfilled; rewriting historical evidence would be worse than
  recording the gap. New evaluations carry the fields.
- The forecast-primary (PI-12) decision path does not use these three fields;
  it is not the C7 trend path. Any future forecast-authorized entry would need
  an equivalent bar-session binding.
- No live C7 cycle was run, so this is unit/integration evidence, not live
  lifecycle evidence.

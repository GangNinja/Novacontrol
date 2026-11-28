# Stage C — Failure Mode and Recovery Matrix (2026-11-28)

Scope: the C7 paper path from market data to reconciliation. "Test" means the
cited suite passed during the 2026-11-28 audit; "observed" means the store was
checked directly. Nothing here is a natural market-acceptance result.

| ID | Failure mode | Detection | Prevention / recovery | Evidence | Status |
|---|---|---|---|---|---|
| FM-01 | A completed exchange session is missing from the bar store | `session_completeness` preflight compares stored max session to `calendar.last_session_close` | Import official bhavcopy; refuse C7 until equal | Preflight FAIL both stores; probe import 249/201 | **OPEN (blocking)** |
| FM-02 | Stale print presented as the last session's close | `assess_quote` at the last session close | classification `closed_market` only when observed day == last session | Probe: `closed_market`; stores: `stale` | Mitigated by gate |
| FM-03 | Missing session hides a genuine crossover | strategy sees last two stored bars; no completeness guard | FM-01 gate; recommended Stage D `bars_current` | 27 Nov HOLD on probe; code inspection | **OPEN (high)** |
| FM-04 | Duplicate provider rows counted as sessions | group by session, not row | one session per date; 7 overlaps dedupe | 207 rows / 200 sessions; 0 duplicate keys | Closed |
| FM-05 | Duplicate bar (instrument/provider/interval/time) | unique constraint + audit query | upsert key; duplicate check | 0 duplicates both stores | Closed |
| FM-06 | Partial/incomplete bar used as completed | `partial` flag; completed-bar filter | partial bars excluded | 0 partial bars | Closed |
| FM-07 | Out-of-order bars produce a false cross | reader sorts by timestamp | ordered read; per-provider monotonic | 0 non-monotonic | Closed |
| FM-08 | Insufficient history becomes a signal | `len(closes) < slow+5` | `NO_SIGNAL` + `insufficient_history` | 9-branch matrix | Closed |
| FM-09 | Indicator failure becomes HOLD | evaluator returns explicit `NO_SIGNAL`, never raises into HOLD | validation + error code | strategy tests; C1 `error_code ""` | Closed |
| FM-10 | Duplicate signal/evaluation for same cycle+cutoff | evaluation key digest | deterministic id; replay returns existing | Key reproduced exactly; changed cutoff → new id | Closed |
| FM-11 | Previous HOLD suppresses a future session | key includes cycle + cutoff | new cycle/cutoff → new evaluation | Probe key differs; C2 evidence | Closed |
| FM-12 | Duplicate order on retry | proposal/order id + replay | `submit` replays existing order | `test_duplicate_submission_replays…` | Closed |
| FM-13 | Timeout after NM-10 commit creates a second order | reconciliation before retry | recover, do not resubmit | `test_timeout_is_recovered_without_a_duplicate_order` | Closed |
| FM-14 | Crash after execution intent | startup reconciliation | resume/reconcile, no second order | `test_restart_after_intent…` | Closed |
| FM-15 | Pending fill after restart | inflight fill record | reverse/reconcile once | `test_pending_fill_is_reversed_after_restart_recovery` | Closed |
| FM-16 | Partial fill double-exit | position remaining + exit state | suppress duplicate exit | AT-05 partial/duplicate tests | Closed |
| FM-17 | Paused runtime still enters | runtime state gate | entries blocked; protective exit allowed | `test_paused_mode_cannot_forward`; AT-05 | Closed |
| FM-18 | Stopped/invalid lease forwards | lease check | refuse with reason | AT-04 invalid lease; C6 | Closed |
| FM-19 | Risk rejection overridden | terminal decision | cannot apply/override | `test_rejection_cannot_be_applied` / `…not_overridable` | Closed |
| FM-20 | Insufficient cash or excessive size executes | preflight NM-08 | fail closed | `test_insufficient_cash…`, position concentration | Closed |
| FM-21 | Expired/stale proposal executes | expiry check | refuse | `test_expired_proposal_fails_closed` | Closed |
| FM-22 | Stale market data executes | freshness gate | refuse execution | `test_stale_data_refuses_execution`; risk stale test | Closed |
| FM-23 | Reconciliation mismatch declared complete | `ExecutionReconciler` issues | lifecycle cannot pass with issues | AT-04 reconcile; AT-06 runtime incomplete trade | Closed |
| FM-24 | Ledger/cash/position disagree | independent totals | reconcile before completion | 81 wallet/DB tests | Closed |
| FM-25 | DB busy/locked leaves partial state | transaction boundary | retry/refuse; no partial commit | database-resilience tests | Closed |
| FM-26 | Silent exception swallowed into success | error code + run status | explicit code, no false success | C1/C2 run records; tests | Closed |
| FM-27 | Forecast treated as authorization | `forecast_authorizes_action=false` | NM-08 remains sole authority | code + C2 evidence | Closed |
| FM-28 | Horizon label mismatch hides a forecast | canonical map | both directions + intraday unchanged | audit: all mappings pass | Closed |
| FM-29 | Decision bound to a previous day's cycle | preflight records cycle date | assert cycle date == evaluation session in C7 | C2 replay valid; no guard in code | **OPEN (medium)** |
| FM-30 | HOLD on a flat book misread as "holding" | decision outcome | non-actionable; no order | 9-branch matrix | Observation (low) |

## Recovery rules

1. **Never retry before reconciling.** On any timeout or ambiguous response,
   run reconciliation for the order/portfolio first; submit again only when the
   prior attempt is proven absent.
2. **One authority per decision.** NM-08 alone approves risk; NM-10 alone
   executes paper orders; forecasts and learning records are advisory.
3. **Duplicate suppression is by key, not by timing.** Signal, evaluation,
   proposal, order, fill and ledger ids are deterministic; do not delete records
   to force a new evaluation.
4. **A missing session is a stop condition.** Do not run C7 on a bar series that
   does not reach the exchange's last completed session, even if the quote is
   live and the age gate passes.
5. **No lifecycle PASS without both sides.** An entry without a reconciled exit
   (or an exit without a prior entry) is incomplete; record it as such.
6. **Record NO SIGNAL honestly.** A HOLD/NO_SIGNAL session is not a failure and
   not a pass; it keeps C7 NOT VERIFIED.

## Open items before C7

- FM-01: import 27 November into both acceptance stores, re-run preflight.
- FM-03: keep the preflight gate mandatory until a `bars_current` check exists
  in monitoring/decision (Stage D).
- FM-29: use a fresh cycle for the acceptance day and record its `trading_date`
  with the decision evidence.

# NovaMarket — Stage C: C1 / C2 / C7 Final Evidence (closure run)

Date: 2026-11-28. Paper-only. No real-money execution, no broker order, no
synthetic bar or signal, no lowered threshold, no automatic model promotion, no
Stage D, no commit/push/deploy, and no write to the acceptance stores (every
run below executed on a SQLite backup copy and verified the source checksum
afterwards).

This report supersedes the status lines of the 2026-11-27 edition. The earlier
evidence is preserved; what changed is the **operator's C1 interpretation** and
the **completion of the BSE data/training/decision-path leg**.

## 0. Operator decision — C1 Option A (final)

On 2026-11-28 the operator selected **Option A**: a technically correct decision
path that legitimately ends in `HOLD`/`NO_SIGNAL` satisfies C1. A `HOLD` counts
only when it is the genuine output of a correctly functioning pipeline, not when
it is caused by missing data, stale data, a broken strategy, a failed indicator,
an exception, an unavailable model or an incomplete pipeline. C7 remains the
criterion that requires the natural trade lifecycle.

## 1. C1 — NSE decision path: **PASS**

### 1.1 The chain that is verified

| Layer | Record | Content |
|---|---|---|
| Monitoring cycle | `mon_026c5ce85ac44963842ad6ca921b32e0` | XNSE, calendar verified, session eligible |
| Run | `drun_bc6d29c70a787e8f` | `completed`, 1 evaluation, 0 proposals, `error_code ""`, `paper_only true`, `live_trading false`, `broker_connected false`, `orders_possible false` |
| Signal | `sig_cdf6474bdccdb5c0` | `hold`, confidence 0.50, `data_quality measured`, `freshness fresh`, `validation no_action`, `validation_error ""`, reference 1386.1, strategy `nm09-trend_sma-1.0` |
| Evaluation | `deval_d0009632fe4e21c1` | `no_action`, `data_quality good`, "The fast average remains above the slow average; no fresh cross.", `config_digest 3591909b17597ea2` |
| Downstream | — | proposals 0, risk assessments 0, orders 0, fills 0, positions 0 |

### 1.2 Independent recomputation (not read from the row)

`tmp/stage_c_closure_2026_11_28/c1_independent_hold_check.py` re-derives the
SMA(3)/SMA(9) from the store's own 248 deduplicated daily closes:

| Measure | Value |
|---|---|
| Sessions | 248 (`2025-11-25` … `2026-11-26`) |
| Fast SMA (3) | **1373.7000** |
| Slow SMA (9) | **1365.4111** |
| Previous fast / slow | 1367.4667 / 1359.1333 |
| Trend | **fast > slow (trend_positive)** |
| Fresh cross on the last session | **none** (up or down) |

The recorded `trend_positive` and "no fresh cross" are therefore the strategy's
real arithmetic, and the `HOLD` is the correct output for these bars.

### 1.3 Why this is not one of the invalid HOLDs

| Failure mode | Evidence it did not happen |
|---|---|
| Missing data | 248 complete sessions were read; the signal carries a reference price and a measured quality |
| Stale data | `freshness fresh`, `source_market_data_at` inside the same session |
| Broken strategy | the strategy is `active` at `nm09-trend_sma-1.0` and the recomputed indicators match its stated reason |
| Failed indicator | fast and slow SMA both computed; the reason names their relationship |
| Exception | `error_code ""`, `errors 0`, `validation_error ""`, evaluation present |
| Unavailable model | no forecast was needed for this entry rule; the recorded reason is the SMA rule, not a model gap |
| Incomplete pipeline | run → signal → evaluation all persisted with ids and a config digest |

Evidence: `tmp/stage_c_remediation_evidence/c1_genuine_hold.json` (10/10 checks
passed).

## 2. C2 — BSE decision path: **PASS**

### 2.1 What the 140 minimum means

| Question | Answer |
|---|---|
| 140 database rows? | **No** — the training series is one close per exchange session, so duplicate provider rows are never observations. |
| 140 unique candles? | **The first gate.** `ForecastPolicy.min_training_bars = 140` gates `len(closes)`. |
| Anything else? | **Yes** — training needs ≥5 chronological walk-forward origins after the 70/30 split. |

For `one_week` (5-session horizon, step 5):
`origins = floor((sessions − 145)/5) + 1`, `validation = max(1, int(origins·0.7))`.
Observed: **161 sessions → 4 origins → 2 validation → refused**; **200 → 12 → 8 →
trained**. The exact requirement is **≥140 independent candles and ≥180 sessions**
for this horizon. Neither number was lowered.

### 2.2 Data acquired (official BSE only)

| Run | Range | Sessions | Inserted | Conflict | Rejected | Refused (older schema) | Backup SHA-256 |
|---|---|---|---|---|---|---|---|
| 1 | 2026-04-01…06-30 | 60 | 60 | 0 | 0 | 5 | `63d836fb…5455` |
| 2 | 2026-02-01…03-31 | 39 | 39 | 0 | 0 | 3 | `23650b82…fa0f` |

99 official sessions added with 0 conflicts, 0 rejected and 0 synthesised. Eight
sessions publish an older BSE column set and were refused with an explicit
column error rather than guessed. XBOM now holds **207 rows / 200 independent
sessions** (`2026-02-02` … `2026-11-26`), 0 OHLCV violations, integrity `ok`.

### 2.3 Training and the eight required verifications

| # | Requirement | Result |
|---|---|---|
| 1 | Train | **TRAINED** on 200 candles; selected **`ewma`** |
| 2 | Register | 6 models under `one_week`: `ewma` **active**, `bootstrap`/`drift`/`historical_mean`/`random_walk` validated, `zero_return` experimental |
| 3 | Canonical horizon | `5d ↔ one_week`; lookup queries unfiltered then filters canonically |
| 4 | `models("5d")` | returns **all 6** |
| 5 | `one_week` bridge | `risk_evidence_from_forecasts` → `["one_week"]` |
| 6 | PI-12 inference | `fc_33a91daf96df1338b64f`, horizon `one_week`, model `ewma`; PI-12 returned 1 |
| 7 | Persistence | retrieved by id **true**; stored horizons `["one_week"]`; same row in `forecast_records` |
| 8 | Advisory-only | no mutating adapter method; orders 0→0, fills 0→0, ledger 4→4 (`unchanged: true`) |

`validity` is `null`: no matured outcome window exists, so no accuracy is
claimed.

### 2.4 The decision path now evaluates on sufficient BSE history

The 2026-11-27 BSE evaluation was blocked by history. The production NM-09
strategy engine now evaluates the same instrument, portfolio and observation
with 200 candles:

| | 2026-11-27 (superseded) | 2026-11-28 (current) |
|---|---|---|
| Signal | `sig_00b5e802a54bd8bd` | **`sig_cfa30a7fc98cfad0`** |
| Type | `no_signal` | **`hold`** |
| Condition | `insufficient_history` | **`trend_positive`** |
| Explanation | "8 closes are available; the trend strategy needs 14." | "The fast average remains above the slow average; no fresh cross." |
| Data quality | measured | **measured** |
| Indicators | closes 8, required 14 | close 1386.0, **fast_sma 1374.0000**, **slow_sma 1364.4056**, gap 0.0070 |
| Cutoff / price | 2026-11-27T04:44:17Z / 1386.0 | 2026-11-27T04:44:17Z / 1386.0 |

No proposal, order, fill or ledger entry was created. The evaluation ran on an
isolated SQLite backup copy
(`tmp/stage_c_closure_2026_11_28/work_strategy/data/novamarket.sqlite3`); the
acceptance store was verified byte-identical to its recorded checksum afterwards.
Evidence: `tmp/stage_c_remediation_evidence/c2_bse_strategy_run.json` (8/8
checks passed).

**AT-03 note (honest):** a re-run of the autonomy decision pipeline on the
existing cycle (`drun_ff586622193fa8ed`) completed but recorded 0 evaluations,
because the pipeline refuses to duplicate a decision for a monitoring cycle and
data cutoff it already decided (`prediction_skipped_existing: 1`). That is
correct idempotency, not a failure; it produced no new signal and no order. The
next eligible session produces the next AT-03 evaluation, and the production
strategy stage it consumes is exactly the one re-evaluated above.

### 2.5 Isolation

| Store | Own instrument | Foreign ids | Orders | Fills |
|---|---|---|---|---|
| XNSE | `XNSE:RELIANCE` | none | 0 | 0 |
| XBOM | `XBOM:RELIANCE` | none | 0 | 0 |

Both stores: `isolation_ok true`, 0 OHLCV violations, `PRAGMA integrity_check ok`.

## 3. C3–C6 — unchanged PASS, reconfirmed today

| Criterion | Evidence |
|---|---|
| C3 | Verifier re-run on both **current** stores: 250/250 20m bars reproducible, **1000/1000** independent 5m components, **250/250** independent recomputes, 0 problems (`c3_20m_recheck_{xnse,xbom}.json`) |
| C4 | NSE 248 / BSE 200 sessions, one close per session, exchange calendars verified, integrity `ok`, 0 OHLCV violations |
| C5 | Durable append-only control audit from the prior run; unchanged code, 73 execution/risk tests green |
| C6 | Restart and lease recovery from the prior probe; unchanged code |

## 4. C7 — natural paper lifecycle: **NOT VERIFIED**

### 4.1 Why

- The last completed session is `2026-11-26`. The 3/9 SMA did **not** cross on
  it: fast 1374.00 > slow 1364.41, and the previous session was also fast>slow.
  No genuine actionable signal exists in the data.
- Today is Saturday 2026-11-28 (host 21:47 IST). `evaluate_session("XBOM", now)`
  returns `weekend`, `eligible=False`; next open `2026-11-30T09:15+05:30`.
- A `HOLD` is not a trade lifecycle, and no signal, bar, order or fill was
  fabricated to force one.

### 4.2 Authorized-session procedure (prepared, ready for Monday)

Preconditions: calendar says trading day; session after the close with a
published bhavcopy; both stores ≥14 completed daily closes, integrity `ok`; both
selected models active and a retrievable `one_week` forecast; pre-run SHA-256,
row counts and `git status` captured; isolated data dir, `auto_start=false`, no
other runtime on the store.

Sequence, one exchange at a time: start runtime → `/status` honesty → capture the
close through the official path → **one** decision evaluation → only if
actionable: proposal → NM-08 → NM-10 paper order → fill → portfolio/ledger →
exit supervision → reconciliation; pause/resume/stop with audit read-back; one
restart for lease recovery; stop; post-run checksums and integrity.

Per-step evidence required: decision records, proposal, risk assessment, order +
transitions + fill, position + balanced ledger, exit decision, reconciliation,
forecast outcome (only when matured), advisory learning record, complete audit
trace.

Abort and record (never work around) if: integrity fails; a bar/price/fill would
have to be synthesised; a threshold or the meaning of "actionable" would change;
a control transition lacks its audit event; any path attempts a broker/live
order; the date has no published close.

Recovery: restore from the pre-run byte backup; the bhavcopy import is resumable
from its checkpoint; a desynchronised capture worker restarts itself; a restart
mid-session is recovered by the lease/AT-01 path.

## 5. Acceptance matrix and gate

| Criterion | Acceptance requirement | Evidence | Status |
|---|---|---|---|
| C1 | Correct NSE decision path; genuine HOLD accepted under Option A | §1; `c1_genuine_hold.json` | **PASS** |
| C2 | Complete BSE decision path with sufficient legitimate data | §2; `c2_bse_strategy_run.json`, `c2_train_xbom.json` | **PASS** |
| C3 | 20m and configured interval correctness | 1000/1000 + 250/250 both exchanges | **PASS** |
| C4 | Correct NSE/BSE daily bars | §3, integrity + session uniqueness | **PASS** |
| C5 | Pause/resume + append-only audit | prior control audit; 73 tests | **PASS** |
| C6 | Restart and lease recovery | prior recovery probe | **PASS** |
| C7 | Natural paper-trading lifecycle | **no genuine actionable signal; none forced** | **NOT VERIFIED** |
| **Stage C** | all seven PASS | C7 outstanding | **OPEN** |

Stage D is **NOT STARTED**.

## 6. Checks run for this report

| Check | Result |
|---|---|
| `test_novamarket_strategies.py`, `test_novamarket_forecasting.py`, `test_novamarket_execution.py`, `test_novamarket_risk.py`, `test_stage_c_remediation.py` | **236 passed, 35 subtests** |
| C1 independent recomputation | **10/10 checks, passed: true** |
| C2 BSE strategy evaluation | **8/8 checks, status: completed** |
| C2 BSE decision-pipeline re-run | `drun_ff586622193fa8ed` completed, 0 evaluations (idempotent), 0 orders |
| Store isolation / integrity | no foreign ids, 0 OHLCV violations, integrity `ok`, 0 orders/fills |
| 20m verifier (both current stores) | 250/250, 1000/1000, 250/250, 0 problems |
| `mypy src` | clean, 729 files |
| API reference | in sync, 936 routes |
| Source checksums | acceptance stores unchanged by every run |
| Independent closure audit | `tmp/stage_c_closure_2026_11_28/closure_audit.py` | **23 checks, 0 contradictions; C1–C6 true, C7 false, Stage C OPEN** (`closure_audit.json`) |

Not run: the 216-file matrix (left intact, not disturbed), a live session, and
any browser/UI check. No source file changed in this closure turn.

## 7. Restrictions honored

Paper only; no broker, no live order, no real portfolio mutation; no synthetic
data or signal; no threshold or acceptance-criteria change; no automatic model
promotion; no Stage D; no commit, push, deploy, reset, clean or stash.

## Post-closure reliability audit (2026-11-28)

C1 and C2 evidence above is unchanged and remains valid for its cycles. A
pre-C7 audit found that both isolated stores stop at 2026-11-26 while 2026-11-27
was a completed session. C7 is therefore **BLOCKED on data completeness**, and
with 27 November added (proven on copies) both exchanges are **HOLD**, so
2026-11-30 is a **NO-SIGNAL** session. See
`STAGE_C_C7_PRESESSION_READINESS_REPORT.md` and
`STAGE_C_FINAL_RELIABILITY_AUDIT_REPORT.md`. C7 remains NOT VERIFIED.

## Post-remediation update (2026-11-29)

The audit note above is historical. The official 27 November NSE/BSE sessions
were subsequently imported: XNSE has 249 sessions and XBOM 201 (208 provider
bars), both ending 2026-11-27, with integrity `ok`, zero duplicate keys and zero
OHLCV violations. REL-01, REL-02 and REL-03 are **PASS** with regression
evidence; C1 and C2 remain **PASS**.

C7 remains **NOT VERIFIED**. The 27 November completed session was HOLD on both
exchanges, and the 30 November reassessment was **BLOCKED — data unavailable**
because it ran before that session closed (NSE returned no bhavcopy; BSE
returned an HTML response that failed the parser). No lifecycle was attempted and
Stage C remains **OPEN**. See
`STAGE_C_C7_2026_11_30_ACCEPTANCE_REPORT.md`.

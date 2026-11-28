# Stage C — C7 Pre-Session Readiness (for 2026-11-30)

## 1. Verdict

**NOT READY** for a natural paper-lifecycle acceptance on 2026-11-30.

Two independent reasons:

1. **Data completeness (blocking).** Both isolated stores end at **2026-11-26**;
   **2026-11-27 was a completed NSE/BSE session**. The preflight gate fails
   `session_completeness` and `freshness` for both exchanges.
2. **No signal (decisive for Monday).** With the official 27 November bhavcopy
   added on probe copies, both exchanges produce **HOLD**: fast SMA above slow,
   previous session also above, no fresh cross. Monday is therefore a
   **NO-SIGNAL session**, not a lifecycle-acceptance session.

The data gap is fixable and the fix was proven (Section 5). It has **not** been
applied to the acceptance stores. C7 remains **NOT VERIFIED**.

## 2. Gate result on the acceptance stores

`tmp/stage_c_reliability_audit/c7_preflight.py` (read-only), saved to
`tmp/stage_c_remediation_evidence/c7_preflight_acceptance.json`:

| Result | Count |
|---|---|
| PASS | 16 |
| FAIL | 4 |
| NOT RUN | 3 |
| WARN | 2 |
| **ready** | **false** |

Failures:

| Gate | Detail |
|---|---|
| `session_completeness.XNSE` | stored 2026-11-26, exchange last completed 2026-11-27 |
| `freshness.XNSE` | last stored print is `stale`, not the last session's close |
| `session_completeness.XBOM` | stored 2026-11-26, exchange last completed 2026-11-27 |
| `freshness.XBOM` | last stored print is `stale`, not the last session's close |

Not run (honest): `live_quote_freshness`, `live_provider_availability`,
`runtime_lease`. Warnings: `strategy_age_gate` on both exchanges — the active
strategy allows 72h and the short-term NM-08 policy allows 24h, but both measure
**age**, not whether the newest bar is the last completed session.

## 3. The 23 preconditions

| # | Precondition | Result | Evidence |
|---|---|---|---|
| 1 | Exchange calendar | PASS | 2026-11-27 and 11-30 are open; coverage verified |
| 2 | Exchange timezone | PASS | Asia/Kolkata on instrument and bars |
| 3 | Session window | PASS | 09:15–15:30 IST; calendar state `open` at 09:20 |
| 4 | Instrument | PASS | `XNSE:RELIANCE` / `XBOM:RELIANCE`, INR |
| 5 | Isolated paper portfolio | PASS | one portfolio per store; no positions |
| 6 | Active strategy | PASS | `trend_sma`, 3/9, version `nm09-trend_sma-1.0`, active |
| 7 | Market-data source | PASS for history / NOT RUN for live | official bhavcopy import proven; no provider call made |
| 8 | Provider availability | NOT RUN | no live fetch during this audit |
| 9 | Data validation | PASS | 0 OHLCV violations, 0 partials, 0 duplicate rows |
| 10 | Sufficient candles | PASS | 248 NSE, 200 BSE (≥140 and ≥180 for `one_week`) |
| 11 | Indicator calculation | PASS | independent SMA recomputation; 9-branch matrix |
| 12 | Crossover logic | PASS | production `evaluate_trend`; BUY/EXIT/HOLD/NO_SIGNAL cases |
| 13 | Decision persistence | PASS | C1/C2 evidence; evaluation key reproduced |
| 14 | NM-08 authorization | PASS (mechanism) | 64 risk/execution negative tests; fail closed |
| 15 | NM-10 execution restriction | PASS (mechanism) | 182 execution/risk/portfolio tests |
| 16 | Paper runtime | NOT RUN | no runtime started during the audit |
| 17 | Lease ownership | NOT RUN | C5/C6 evidence only |
| 18 | Order lifecycle | PASS (mechanism) | AT-04/AT-06 entry and exit scenarios |
| 19 | Fill processing | PASS (mechanism) | partial/full, reversal, reconciliation tests |
| 20 | Portfolio and ledger | PASS (mechanism) | 81 DB/wallet tests; accounting reconciles |
| 21 | Audit persistence | PASS | run start/stop and control audits in C1/C2 |
| 22 | Restart recovery | PASS (mechanism) | timeout/restart/pending-fill scenarios |
| 23 | Abort and rollback | PASS (mechanism) | refused/expired/paused paths fail closed |

"Mechanism" means the code path and tests are verified; it is not evidence of a
natural live lifecycle. The gate emits 25 rows because the per-exchange checks
are counted separately (9 each) plus 7 global checks; the table above maps the
23 required preconditions onto them.

## 4. Missing session: exact evidence

- Store last session: XNSE 248/248, XBOM 200/200, both ending **2026-11-26**.
- Calendar `last_session_close(now)` on Saturday: **2026-11-27 15:30 IST**.
- Production freshness on the stored print: **`stale`** (correct).
- Probe import of the official 27 November bhavcopy:
  - XNSE `nse_bhavcopy`: 249 sessions, close **1382.60**, volume 12,173,225.
  - XBOM `bse_bhavcopy`: 201 sessions (208 provider rows), close **1380.00**,
    volume 779,370.
  - Weekend freshness after import: **`closed_market`** (correct).

## 5. Proven remediation commands

Run from `novamarket/`. These write only the two official sessions; the importer
rejects unknown symbols, partial data and duplicates, and checkpoints per
session. Use a **new** checkpoint path, never the acceptance checkpoint.

```bash
# NSE — 2026-11-27
PYTHONPATH=src ../.venv/Scripts/python.exe scripts/import_nse_bhavcopy.py \
  --database tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3 \
  --checkpoint tmp/stage_c_reliability_audit/nse_acceptance_checkpoint.json \
  --start 2026-11-27 --end 2026-11-27 --max-sessions 1

# BSE — 2026-11-27
PYTHONPATH=src ../.venv/Scripts/python.exe scripts/import_bse_bhavcopy.py \
  --database tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3 \
  --checkpoint tmp/stage_c_reliability_audit/bse_acceptance_checkpoint.json \
  --start 2026-11-27 --end 2026-11-27 --max-sessions 1
```

Verify, then re-run the gate:

```bash
../.venv/Scripts/python.exe -c "
import sqlite3
for p in ('tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3',
          'tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3'):
    c=sqlite3.connect(p)
    print(p, c.execute(\"select count(distinct substr(observed_at,1,10)), max(substr(observed_at,1,10)) from market_bars where interval='1d'\").fetchone())
"
PYTHONPATH=src ../.venv/Scripts/python.exe tmp/stage_c_reliability_audit/c7_preflight.py
```

**Proven on probe copies:** after the same import, the gate returns
`ready=true` with **20 PASS, 0 FAIL, 3 NOT RUN (live quote, provider, lease),
2 WARN**. On the acceptance stores it currently returns `ready=false`.

Do not run the importer against the normal user store, and do not reuse the
acceptance checkpoint files.

## 6. What Monday would do

With 27 November ingested, the production 3/9 rule sees:

| Exchange | Fast SMA | Slow SMA | Previous | Signal |
|---|---|---|---|---|
| NSE | 1384.2333 | 1370.1778 | already above | **HOLD** — no fresh cross |
| BSE | 1383.1667 | 1371.9222 | already above | **HOLD** — no fresh cross |

Therefore:

- Monday 09:15–15:30 is a **NO-SIGNAL session**. No proposal, order or fill will
  be created by a correct run.
- Do **not** force a trade, lower the 3/9 rule, or reinterpret HOLD as C7 PASS.
- Record the session as NO SIGNAL and keep C7 **NOT VERIFIED**.

The next possible entry is a genuine crossover on **Monday's completed bar**,
evaluated after Monday's close and executed on **Tuesday**. The same applies to
later sessions.

## 7. Acceptance procedure (when a real cross appears)

**T-1 (after the prior close):**

1. Import the completed session with the official importer.
2. Confirm session count increased by one; 0 duplicates; integrity `ok`.
3. Run the preflight; require `ready=true` and 0 FAIL.
4. Confirm the cycle for the execution day exists or will be created fresh;
   never reuse a previous day's cycle.
5. Confirm paper-only flags, no broker path and an empty lifecycle.

**T (during 09:15–15:30 IST):**

1. Fetch a live quote and require `fresh`/`recent` (not `stale`).
2. Run monitoring + decision with the completed prior-session bars.
3. If HOLD/NO_SIGNAL: persist the decision, record NO SIGNAL, stop. No C7 PASS.
4. If BUY:
   - NM-08 must approve; a rejection is terminal, do not override.
   - Submit one paper order; verify the replay path does not create a second.
   - Process the fill at the live quote; verify cash, position and ledger.
   - Reconcile; require no issue.
   - Record the order id, fill id, decision id, risk id and reconciliation id.
5. If EXIT (only with an existing position): same authorization and accounting,
   with protective exits allowed while paused.

**T (after close):**

1. Reconcile cash, position, average cost, realized/unrealized P&L, fills and
   ledger.
2. Import the completed T session for the next evaluation.
3. Record evidence; only a fully reconciled entry **and** exit demonstrates the
   natural lifecycle for C7.

## 8. Abort conditions (any one stops the attempt)

- A completed session is missing, or the preflight reports any FAIL.
- Market data is stale, or the quote cannot be proven fresh at execution.
- Calendar/coverage is uncertain, or the instrument mapping is wrong.
- Strategy parameters are not 3/9 or the strategy is not active.
- NM-08 or NM-10 is unavailable; a rejection is overridden; authorization is
  missing.
- Duplicate lifecycle state, non-zero positions before an entry, or a duplicate
  order/fill/ledger entry.
- Database integrity is not `ok`, or reconciliation reports any issue.
- Lease is invalid/foreign, runtime is paused/stopped for entries, or a broker/
  real-money path appears.
- Any operation returns an ambiguous completion state.

## 9. Driver status

There is **no dedicated C7 acceptance driver** in the repository. The procedure
above uses the same production endpoints/pipeline as C1/C2 and the read-only
preflight. A driver that automates the sequence is Stage D work; adding one now
would create a new execution surface immediately before acceptance, which this
audit deliberately avoids.

## 10. Sign-off

- C7 readiness: **BLOCKED** (data) and **NO SIGNAL** (Monday even after data).
- C7 natural lifecycle: **NOT VERIFIED**.
- Stage C: **OPEN**.
- Operator action: ingest 27 November, re-run the preflight, then treat Monday as
  a NO-SIGNAL watch; attempt a lifecycle only after a genuine crossover.

## Post-remediation update — 2026-11-28 18:28 UTC

The BLOCKED status above is historical. After the official 27 November import:

- Preflight: **`ready=true`** (20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN /
  2 WARN), generated 2026-11-28T18:28:50Z. NOT RUN: live quote freshness, live
  provider availability, runtime lease. WARN: the 65.83-hour bar age at Monday's
  open passes the strategy's 72-hour setting but is outside the short-term NM-08
  24-hour price policy; NM-08 remains the sole risk authority and REL-02 now
  refuses a missing bar session.
- NSE 249 sessions, close 1382.60, 3/9 SMA 1384.2333/1370.1778, HOLD. BSE 201
  sessions, close 1380.00, 3/9 SMA 1383.1667/1371.9222, HOLD. Previous bars were
  also fast-above-slow; there is no fresh crossover.
- Monday 30 November remains a **NO-SIGNAL** watch. The procedure in §5/§8 still
  applies: verify the session, ingest the genuine completed bar, use a fresh
  cycle, and stop on HOLD/NO_SIGNAL. No order or lifecycle is authorized.
- C7 natural lifecycle: **NOT VERIFIED**. Stage C: **OPEN**.

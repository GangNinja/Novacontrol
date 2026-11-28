# Stage C — C7 Readiness Final Report

**Date:** 2026-11-28
**Decision:** **C7 preflight is READY (`ready=true`). C7 natural lifecycle is NOT
VERIFIED. Stage C remains OPEN.**
**Important:** readiness is not a signal. Both exchanges produced **HOLD** on the
genuine 2026-11-27 close; Monday 2026-11-30 is a **NO-SIGNAL** session on the
available data. No order, fill, proposal or position was created.

## 1. Preflight

Exact command (run from `novamarket/`):

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe tmp/stage_c_reliability_audit/c7_preflight.py
```

- Exit code: `0`.
- Generated: `2026-11-28T18:28:50Z`.
- Simulated session: `2026-11-30T09:20:00+05:30`.
- Result: `ready=true`, `blockers=[]`.
- Counts: **20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN / 2 WARN**.
- Store sha256 after: XNSE `5a24b07a6b2fd80814e6d489c7009dd211b94dafa41445c18907a4aa1426ea74`;
  XBOM `8f4b2fc174d7b1498dcdef0e3cbee21a675d3c9d8973c1448af1379bb93e7c7c`.
- Evidence: `tmp/stage_c_remediation_evidence/c7_preflight_acceptance.json`.

Mandatory checks passed on both exchanges: calendar state/coverage and last
completed session; store session completeness (`missing_sessions=0`); freshness
classification at the last session close (`closed_market`); 3/9 strategy
configuration and active version; cycle provenance; clean lifecycle (0 orders,
0 fills, 0 positions); database integrity `ok`; idempotency scope (previous and
new session evaluation keys differ); expected-signal preview; paper-only
environment (no broker module, forecast advisory-only).

The three NOT RUN items are **not passes**:

1. `live_quote_freshness` — no provider call was made.
2. `live_provider_availability` — no provider call was made.
3. `runtime_lease` — no runtime was started.

The two WARN items are the known boundary: at Monday's open the 27 November bar
is 65.83 hours old, which passes the strategy's 72-hour setting but is outside
the short-term NM-08 24-hour price policy. NM-08 remains the sole risk authority;
REL-02 now refuses a missing **session**, so the 72-hour window cannot silently
accept a stale series in the decision path. The warning is retained rather than
removed by weakening either policy.

## 2. Independent SMA recomputation (genuine acceptance stores)

Read-only, `tmp/stage_c_rel01_2026_11_28/recompute.py`; full output in
`tmp/stage_c_rel01_2026_11_28/rel01_sma_and_evidence.json`.

| | NSE / XNSE | BSE / XBOM |
|---|---:|---:|
| Sessions | 249 | 201 (208 provider bars) |
| Newest session | 2026-11-27 | 2026-11-27 |
| Close | 1382.60 | 1380.00 |
| Fast SMA (3) | **1384.2333** | **1383.1667** |
| Slow SMA (9) | **1370.1778** | **1371.9222** |
| Previous fast (3) | 1373.7000 | 1380.7000 |
| Previous slow (9) | 1365.4111 | 1370.8111 |
| Fast above slow now? | Yes | Yes |
| Fast above slow previous? | Yes | Yes |
| Fresh crossover? | **No** | **No** |
| Strategy result | **HOLD** (`trend_positive`) | **HOLD** (`trend_positive`) |
| Completeness | `complete`, usable | `complete`, usable (session-deduped) |

Both series therefore had a positive trend **before** 27 November and still do;
27 November added a genuine session but did not create a fresh 3/9 crossover.
No BUY is authorized by this state.

## 3. C7 acceptance procedure (not executed)

### 2026-11-30 during/after the session

1. Verify the actual exchange session and calendar state; do not treat a holiday
   or a closed session as an eligible entry.
2. After the close, ingest the genuine completed 30 November bhavcopy into the
   acceptance stores with the existing importer and checkpoint. Do not insert
   rows directly.
3. Verify the bar session, counts, duplicates, OHLCV, integrity and source
   checksums; re-run the completeness assessment.
4. Re-run the preflight; require `ready=true`.
5. Evaluate a **fresh** cycle (new cycle id and cutoff; do not reuse the prior
   cycle). Confirm the evaluation records `cycle_trading_date` and
   `bar_session=2026-11-30`.
6. Verify NM-08, authorization, runtime/lease and NM-10 gates.
7. Record the actual result. If it is HOLD or NO_SIGNAL, **stop**: record
   NO SIGNAL, create no proposal/order/fill/ledger entry, and do not mark C7
   PASS.
8. Only a genuine BUY produced by the strategy on a completed eligible bar, with
   all protections passing, may proceed to the natural paper lifecycle on the
   next eligible session.

### Authorization

This report does **not** authorize the C7 lifecycle. The operator must give
explicit authorization after reviewing the fresh cycle and its evidence. No
fixture, dry-run, forced crossover or threshold change counts as natural C7
acceptance.

## 4. Verification status

| Item | Status |
|---|---|
| REL-01 genuine 27 November import, both stores | **Implemented and independently verified** |
| REL-02 guard | **Implemented; 21 unit/integration tests pass**; not live exercised |
| REL-03 binding | **Implemented; idempotency/timezone tests pass**; not live exercised |
| C1–C6 | **PASS from the audit**, affected decision/risk/execution suites re-ran green; no new live C1/C2 run |
| C7 preflight | **ready=true**, 20/0/3/2 |
| C7 natural lifecycle | **NOT VERIFIED** |
| Stage C | **OPEN** |
| AT-05 recovery/atomicity suite | **34 passed** |
| Full 8,216-test suite | Not completed in one shell window (6% after 270 s); affected suites passed |
| Live provider/quote/lease | **NOT RUN** |

## 5. Remaining limitations and operator actions

- 2026-11-30 is a NO-SIGNAL watch on current data; the actual result depends on
  the genuine 30 November close. Do not pre-commit a trade.
- Live quote freshness, provider availability and a real runtime lease remain
  unverified for C7; they must be checked at execution time.
- The pipeline guard is unit/integration tested, not exercised by a live C7
  decision. The preflight checks store completeness independently.
- BSE has two providers on seven sessions; the guard dedupes by local session and
  the preflight counts sessions. This is expected, not a duplicate defect.
- No commit, push or deploy was performed. Unrelated `web/` work and NovaControl
  were untouched.

## 6. Final matrix

| Requirement | Result |
|---|---|
| REL-01 — 27 November completeness | **PASS** |
| REL-02 — completed-bar guard | **PASS (implementation + regression)** |
| REL-03 — cycle/bar binding | **PASS (implementation + regression)** |
| C1–C6 | **PASS (audit; regression suites green)** |
| C7 preflight | **ready=true** |
| C7 natural lifecycle | **NOT VERIFIED** |
| Stage C | **OPEN** |

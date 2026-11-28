# Stage C — C7 Natural Paper Lifecycle Acceptance Report

**Campaign date:** 2026-11-29 00:16–00:25 IST
**Last completed exchange session:** **2026-11-27**
**Next session:** 2026-11-30 — **not yet completed at campaign time**
**Final classification:** **C7 NOT VERIFIED — NO SIGNAL**
**Lifecycle attempted:** **No**
**Stage C:** **OPEN**

> This campaign did not manufacture a signal, order, fill, position or ledger
> event. Both exchanges produced a genuine **HOLD** on the latest completed
> session. The 30 November session had not occurred, so no fresh completed bar
> exists to evaluate. The correct safe outcome is a NO-SIGNAL classification.

## 1. Repository and database baseline

| Item | Value |
|---|---|
| Repository | `C:/Users/NARASIMHA/OneDrive/Desktop/NovaControl/novamarket` |
| Branch / HEAD | `feature/novamarket` / `d5a4780` |
| Working tree | 41 uncommitted entries; prior remediation and unrelated `web/` work preserved |
| Commits / pushes / deployments | **None** |
| NSE store | `tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3` |
| BSE store | `tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3` |
| NSE sha256 | `5a24b07a6b2fd80814e6d489c7009dd211b94dafa41445c18907a4aa1426ea74` |
| BSE sha256 | `8f4b2fc174d7b1498dcdef0e3cbee21a675d3c9d8973c1448af1379bb93e7c7c` |
| Runtime | `autonomy_runtime`: `disabled`, `stopped`, empty owner/lease |
| Orders / fills / proposals / positions | **0 / 0 / 0 / 0** in both stores |
| Ledger | 4 pre-existing funding entries per store, dated 2026-11-26 |

At **2026-11-29 00:16 IST** the exchange calendar reported `weekend`; the last
completed session was **2026-11-27** on both XNSE and XBOM. At a simulated
Monday 09:20 IST the calendar reports `open`, with the last completed session
still 2026-11-27. At Monday 16:00 IST it reports `closed` with the last
completed session 2026-11-30 — a session for which no genuine bar exists yet.

## 2. Actual acceptance session

There is **no new completed session** after 2026-11-27. 2026-11-30 has not
occurred at campaign time. Therefore:

- The acceptance session remains **2026-11-27**.
- 2026-11-30 cannot be evaluated as a completed daily bar.
- A 30 November lifecycle cannot be attempted without fabricating a bar, which
  this campaign refuses to do.

This is the precise blocker for a new natural lifecycle, in addition to the
genuine HOLD result on 2026-11-27.

## 3. Official sources and row verification

The official 27 November payloads were preserved and re-verified read-only:

| Exchange | URL | File | SHA-256 | Rows | RELIANCE match |
|---|---|---|---|---:|---|
| NSE | `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_27112026.csv` | `tmp/stage_c_c7_natural_acceptance_2026_11_27/nse_bhavdata_full_2026-11-27.csv` | `34bceee372e7153792b5f717b216654d46afa9b75abce097c3f38c3e648e0a41` | 2,963 | Yes |
| BSE | `https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_20261127_F_0000.CSV` | `tmp/stage_c_c7_natural_acceptance_2026_11_27/bse_bhavcopy_2026-11-27.csv` | `d57f379521f50b92302104b275f8b286608c681de7b7055cce620d3ea123d6f2` | 5,093 | Yes |

RELIANCE values match the stored bars field for field:

| Field | NSE | Stored XNSE | BSE | Stored XBOM |
|---|---:|---:|---:|---:|
| Open | 1393.80 | 1393.80 | 1395.05 | 1395.05 |
| High | 1398.00 | 1398.00 | 1398.00 | 1398.00 |
| Low | 1373.10 | 1373.10 | 1373.10 | 1373.10 |
| Close | 1382.60 | 1382.60 | 1380.00 | 1380.00 |
| Volume | 12,173,225 | 12,173,225 | 779,370 | 779,370 |

Stored observation `2026-11-27T10:00:00+00:00` is 15:30 IST; currency INR,
`partial=0`, `quality=valid`.

## 4. Ingestion results

No new import was performed: there was no completed session newer than
2026-11-27. The existing genuine 27 November sessions were re-verified instead
of re-imported.

| Item | NSE / XNSE | BSE / XBOM |
|---|---:|---:|
| Sessions | 249 | 201 |
| Daily bars | 249 | 208 |
| Newest session | 2026-11-27 | 2026-11-27 |
| Duplicate keys | 0 | 0 |
| OHLCV violations | 0 | 0 |
| `integrity_check` | `ok` | `ok` |
| Source row inserted earlier | 1 | 1 |
| Duplicates / conflicts / rejected earlier | 0 / 0 / 0 | 0 / 0 / 0 |

BSE's 208 bars over 201 sessions are seven legitimate two-provider sessions,
not duplicate sessions. No historical row was rewritten.

## 5. Completed-bar completeness

`assess_daily_bar_completeness` was run read-only against each store, with BSE
deduped by local session exactly as production does.

| Moment (IST) | Calendar state | Expected session | Newest bar | Verdict |
|---|---|---|---|---|
| 2026-11-29 00:16 (weekend) | `weekend` | 2026-11-27 | 2026-11-27 | `complete`, usable |
| 2026-11-30 09:20 (open) | `open` | 2026-11-27 | 2026-11-27 | `complete`, usable |
| 2026-11-30 16:00 (closed) | `closed` | 2026-11-30 | 2026-11-27 | **`missing_session`, refused** |

Both exchanges show the same pattern. The Monday-close verdict is the crucial
one: once 30 November is completed, the 27 November bar is stale and the
decision guard refuses it until the genuine 30 November bar is ingested.

A fresh quote cannot alter these verdicts; the guard does not consult quote age.

## 6. Freshness guard

`src/novacontrol/novamarket/marketdata/completeness.py` and its integration in
`AutonomyDecisionPipeline` remain active:

- Only complete series are passed to `StrategyEngine.evaluate`.
- Incomplete series produce a persisted `NO_ACTION` evaluation before the
  strategy runs.
- Missing/unreadable instruments fail closed as `unverified_exchange`.
- NM-08's 24-hour policy and the strategy's 72-hour setting are unchanged.
- `tests/test_novamarket_daily_bar_completeness.py`: **21 passed**, including
  weekend, holiday, open session, incomplete candle, stale bar/fresh quote,
  missing coverage, invalid timestamp, duplicate, unknown exchange/state,
  timezone boundary, pipeline refusal, two-provider dedupe and idempotency.

## 7. Cycle and bar-session binding

No new decision cycle or evaluation was created, because there was no new
completed session. The existing historical evaluations were left untouched and
were read only:

| Exchange | Evaluation | Cycle date field | Bar session field | Session eligible |
|---|---|---|---|---|
| XNSE | `deval_d0009632fe4e21c1` | empty (pre-REL-03 row) | empty | absent |
| XBOM | `deval_d52b08d04502267a` | empty (pre-REL-03 row) | empty | absent |

These are the expected pre-REL-03 historical rows; they were **not rewritten**
to make a new acceptance pass. New evaluations do record `cycle_trading_date`,
`bar_session`, `session_eligible` and `daily_bar_completeness`; the idempotency
key is unchanged. The 21-test suite covers same-cycle idempotency, new-cycle
freshness and timezone boundaries.

## 8. Independent strategy calculations

Read-only from the acceptance stores:

| | NSE / XNSE | BSE / XBOM |
|---|---:|---:|
| Completed sessions | 249 | 201 |
| Close | 1382.60 | 1380.00 |
| Fast SMA (3) | **1384.2333** | **1383.1667** |
| Slow SMA (9) | **1370.1778** | **1371.9222** |
| Previous fast (3) | 1373.7000 | 1380.7000 |
| Previous slow (9) | 1365.4111 | 1370.8111 |
| Fast above slow now | Yes | Yes |
| Fast above slow previous | Yes | Yes |
| Fresh crossover | **No** | **No** |
| Production result | **HOLD** (`trend_positive`) | **HOLD** (`trend_positive`) |

No parameter, threshold or historical-data requirement was changed. Forecasts
remain advisory-only (`forecast_authorizes_action=false`) and were not used.

## 9. Signal classification

- NSE: **HOLD** — no fresh crossover.
- BSE: **HOLD** — no fresh crossover.

**Neither exchange produced a genuine actionable BUY or SELL.**

## 10. C7 preflight

Command:

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe tmp/stage_c_reliability_audit/c7_preflight.py
```

- Exit code: `0`
- Generated: **2026-11-28T18:51:45Z**
- `ready=true`, `blockers=[]`
- **20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN / 2 WARN**
- Evidence: `tmp/stage_c_c7_natural_acceptance_2026_11_27/c7_preflight_acceptance.json`

The three **NOT RUN** checks are not passes:

1. `live_quote_freshness`
2. `live_provider_availability`
3. `runtime_lease`

The two WARNs are the strategy age gates: the 27 November bar is 65.83 hours
old at Monday's open, inside the strategy's 72-hour setting but outside the
short-term NM-08 24-hour price policy. NM-08 remains the sole risk authority.

## 11. Live operational readiness

- Runtime row: `mode=disabled`, `runtime_state=stopped`, empty `owner_id` and
  `lease_token`, `lease_expires_at=NULL`, `active_cycle_id=NULL`.
- No runtime was started; no lease was acquired.
- No live provider or quote call was made. Those checks remain **NOT RUN**, not
  PASS.
- Because no actionable signal exists, the lifecycle gate was never reached;
  these dependencies were not required to stop safely.

## 12. Operator authorization

**Not requested and not granted.** The campaign stopped at the genuine HOLD /
NO-SIGNAL gate before authorization could be relevant. This prompt is not
treated as prior authorization for any lifecycle. Evidence:
`tmp/stage_c_c7_natural_acceptance_2026_11_27/operator_authorization.json`.

## 13. Natural paper lifecycle attempt

**Not attempted.** No decision evaluation, proposal, risk authorization, paper
order, fill, position or ledger entry was created for C7.

| Record | XNSE | XBOM |
|---|---:|---:|
| Decision evaluations | 1 historical | 1 historical |
| Decision signals | 1 historical | 1 historical |
| Decision proposals | 0 | 0 |
| Execution orders | 0 | 0 |
| Execution fills | 0 | 0 |
| Inflight fills | 0 | 0 |
| Portfolio positions | 0 | 0 |
| Position history | 0 | 0 |
| Ledger entries | 4 pre-existing funding entries | 4 pre-existing funding entries |

The four ledger entries per store are dated 2026-11-26 and fund the paper
wallets/portfolios; none was created by this campaign.

## 14. Recovery and reconciliation

No lifecycle ran, so there was no recovery or reconciliation event to exercise
against the acceptance stores. The relevant suites were re-run in isolated test
databases:

- AT-04 / AT-05 / AT-06 runtime integration / database resilience / wallet:
  **89 + 131 tests passed** across the runtime/data and risk/execution groups.
- No acceptance-store mutation, retry, fill or reconciliation mismatch occurred.

## 15. Regression and static checks

Commands (from `novamarket/`, grouped to fit the shell window):

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_daily_bar_completeness.py \
  tests/test_stage_c_remediation.py tests/test_novamarket_at03.py \
  tests/test_novamarket_strategies.py tests/test_novamarket_forecasting.py -q
# 210 passed, 37 subtests

PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_risk.py \
  tests/test_novamarket_execution.py tests/test_novamarket_at04.py \
  tests/test_novamarket_at05.py -q
# 131 passed

PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_novamarket_at06_runtime_integration.py \
  tests/test_novamarket_database_resilience.py tests/test_novamarket_wallet.py -q
# 89 passed, 22 subtests

../.venv/Scripts/python.exe -m mypy src
# Success: no issues found in 730 source files

../.venv/Scripts/python.exe -m ruff check src/novacontrol/novamarket/marketdata/completeness.py
# All checks passed
```

Ruff on the wider changed files still reports **10 pre-existing findings** in
`decision/pipeline.py` and `decision/models.py` (import ordering/unused legacy
imports, line length, nested `if`, `asyncio.TimeoutError`, `timezone.utc`).
They predate this campaign and were not introduced by the new completeness
module; they were recorded, not mass-fixed.

The 8,216-test full suite was not run to completion in one shell window; it is
not reported as passing.

## 16. Defects and limitations

- **No new C7 defect found.** The genuine result is HOLD, not a failure.
- There is no completed 2026-11-30 bar yet; a 30 November lifecycle is
  impossible without waiting for and ingesting the genuine session.
- Monitoring-path integration and forecast-primary guard coverage remain as
  documented in the REL-02 report; they do not create a signal here.
- Historical evaluations were not backfilled; the two 2026-11-27 rows show empty
  REL-03 fields.
- Live quote, provider and lease checks remain NOT RUN.

## 17. Stage C acceptance matrix

| Requirement | Status | Evidence |
|---|---|---|
| REL-01 | **PASS** | Official 27 November import, 249/201 sessions |
| REL-02 | **PASS (implementation + regression)** | 21 tests; guard active before strategy |
| REL-03 | **PASS (implementation + regression)** | Binding fields, idempotency/timezone tests |
| C1–C6 | **PASS (existing audit)** | Unchanged historical evidence |
| C7 preflight | **ready=true** | 20/0/3/2 at 2026-11-28T18:51:45Z |
| C7 natural lifecycle | **NOT VERIFIED — NO SIGNAL** | HOLD both exchanges; no 30 Nov bar |
| Stage C | **OPEN** | C7 outstanding |

## 18. Next eligible acceptance condition

After the genuine 2026-11-30 session completes:

1. Ingest the official NSE and BSE 30 November bhavcopy into both acceptance
   stores, preserving checksums and importer results.
2. Verify completeness: expected and newest session `2026-11-30`.
3. Run the preflight and require `ready=true`; resolve the three live NOT RUN
   checks before any execution.
4. Create a fresh decision cycle with `cycle_trading_date=2026-11-30` and
   evaluate the genuine bar.
5. If the result is HOLD or NO_SIGNAL, record it and stop again.
6. If a genuine BUY exists, present the exact paper action and obtain **explicit
   operator authorization** before the lifecycle.

## 19. Safety confirmation

- India NSE/XNSE and BSE/XBOM only.
- Paper only; **no real-money execution**, no broker, no live order.
- No synthetic candle, signal, order, fill, position or ledger entry.
- No threshold, SMA period, risk limit or data-quality rule was weakened.
- NM-08 and NM-10 were not bypassed.
- No commit, push or deployment.
- Acceptance-store checksums before and after this campaign are identical:
  `5a24b07a…` (XNSE), `8f4b2fc1…` (XBOM).

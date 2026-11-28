# Stage C — C7 30 November 2026 Reassessment

**Campaign time:** 2026-11-29 00:31 IST
**Requested session:** 2026-11-30
**Final classification:** **C7 BLOCKED — 30 NOVEMBER DATA UNAVAILABLE**
**Last genuine signal:** **HOLD** on both exchanges (2026-11-27)
**Natural lifecycle attempted:** **No**
**Stage C:** **OPEN**

> 30 November 2026 is a valid exchange trading day in the calendar, but it had
> not occurred at campaign time. No genuine 30 November candle exists. NSE
> returned no bhavcopy and BSE returned a non-bhavcopy HTML response. No
> synthetic bar, signal, order or lifecycle was created.

## 1. Repository and acceptance-store baseline

| Item | Value |
|---|---|
| Repository | `novamarket` |
| Branch / HEAD | `feature/novamarket` / `d5a4780` |
| Working tree | 42 uncommitted entries; prior evidence preserved |
| NSE store | `tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3` |
| BSE store | `tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3` |
| NSE sha256 | `5a24b07a6b2fd80814e6d489c7009dd211b94dafa41445c18907a4aa1426ea74` |
| BSE sha256 | `8f4b2fc174d7b1498dcdef0e3cbee21a675d3c9d8973c1448af1379bb93e7c7c` |
| NSE newest bar | `2026-11-27T10:00:00+00:00`, close 1382.60 |
| BSE newest bar | `2026-11-27T10:00:00+00:00`, close 1380.00 |
| Runtime | `disabled`, `stopped`; empty owner/lease |

Both stores pass `PRAGMA integrity_check = ok`. Checksums before and after this
campaign are identical; no store mutation occurred.

## 2. Actual exchange session verification

At **2026-11-29 00:31 IST**, both exchange calendars reported:

| Exchange | Now | Last completed now | 30 Nov 09:20 | 30 Nov 16:00 |
|---|---|---|---|---|
| NSE / XNSE | `weekend` | 2026-11-27 | `open` | `closed`, last completed 2026-11-30 |
| BSE / XBOM | `weekend` | 2026-11-27 | `open` | `closed`, last completed 2026-11-30 |

30 November is a valid trading day, but the wall clock had not reached it. Its
session had **not** closed at campaign time, so a completed bar cannot exist.
This is not an intraday/incomplete-candle question: there is no 30 November
bar at all.

## 3. Official source retrieval

Both official sources were queried read-only for 2026-11-30 and the results
preserved:

| Exchange | URL | Result |
|---|---|---|
| NSE | `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_30112026.csv` | `BhavcopyUnavailable: 2026-11-30: NSE has no bhavcopy for this session` |
| BSE | `https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_20261130_F_0000.CSV` | HTML page (17,022 bytes), parser rejected missing bhavcopy columns |

BSE response sha256: `d3871d4abf54a694d03672b8c2cc6a0fdf8b7b64bebb00aa0fb104f61a409bfb`.
It is preserved as an **error payload**, not market data:
`tmp/stage_c_c7_natural_acceptance_2026_11_30/source/bse_2026-11-30.response.txt`.

No 30 November payload was accepted, parsed into rows or imported.

## 4. Ingestion results

| Item | NSE / XNSE | BSE / XBOM |
|---|---|---|
| 30 Nov sessions inserted | **0** | **0** |
| 30 Nov bars inserted | **0** | **0** |
| Duplicates / conflicts / rejected | n/a — no data | n/a — no data |
| Existing sessions | 249 | 201 (208 provider bars) |
| Existing newest session | 2026-11-27 | 2026-11-27 |
| Duplicate keys / OHLCV violations | 0 / 0 | 0 / 0 |
| Integrity | `ok` | `ok` |

The existing 27 November sessions remain genuine and unchanged. Historical rows
were neither overwritten nor repaired.

## 5. Completed-bar completeness and freshness

Read-only, with BSE deduped by local session exactly as production does:

| Moment | Expected | Newest | Status |
|---|---|---|---|
| 2026-11-29 00:31 (weekend) | 2026-11-27 | 2026-11-27 | `complete`, usable |
| 2026-11-30 09:20 (open) | 2026-11-27 | 2026-11-27 | `complete`, usable |
| 2026-11-30 16:00 (closed) | **2026-11-30** | **2026-11-27** | **`missing_session`, refused** |

The same pattern holds for both exchanges. Once 30 November closes, the guard
refuses the stale 27 November series. A fresh quote cannot change this; the
guard does not consult quote age. No series was passed to the strategy for
30 November.

## 6. Fresh decision cycle and session binding

**No new cycle or evaluation was created.** Creating a cycle against an
unavailable session would violate the campaign rules.

The existing historical rows were read only:

| Exchange | Evaluation | Cycle date | Bar session |
|---|---|---|---|
| XNSE | `deval_d0009632fe4e21c1` | empty (pre-REL-03) | empty |
| XBOM | `deval_d52b08d04502267a` | empty (pre-REL-03) | empty |

They were **not rewritten**. The production implementation records
`cycle_trading_date`, `bar_session`, `session_eligible` and
`daily_bar_completeness` on new evaluations, with the existing idempotency key
unchanged; that behavior is covered by the 21-test guard suite.

## 7. Independent and production strategy calculations

No 30 November calculation is possible without a genuine 30 November bar. The
last genuine completed result remains:

| | NSE / XNSE | BSE / XBOM |
|---|---:|---:|
| Last completed session | 2026-11-27 | 2026-11-27 |
| Fast SMA (3) | 1384.2333 | 1383.1667 |
| Slow SMA (9) | 1370.1778 | 1371.9222 |
| Previous fast | 1373.7000 | 1380.7000 |
| Previous slow | 1365.4111 | 1370.8111 |
| Fresh crossover | No | No |
| Result | **HOLD** | **HOLD** |

These are 27 November values, not a 30 November signal. No parameter, threshold,
historical-data requirement or signal logic was changed. Forecasts remain
advisory-only (`forecast_authorizes_action=false`).

## 8. Actual signals

For the requested 30 November session:

- NSE: **DATA_UNAVAILABLE**
- BSE: **DATA_UNAVAILABLE**

The last genuine signal remains **HOLD** on both exchanges. There is no
actionable BUY or SELL.

## 9. C7 preflight

Command:

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe tmp/stage_c_reliability_audit/c7_preflight.py
```

- Exit code: `0`
- Generated: **2026-11-28T19:02:26Z**
- `ready=true`, `blockers=[]`
- **20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN / 2 WARN**

The preflight is based on the 27 November stores and simulates a 30 November
**open**, not a post-close 30 November evaluation. It is not evidence that a
30 November bar exists.

The three NOT RUN checks remain:

1. `live_quote_freshness`
2. `live_provider_availability`
3. `runtime_lease`

The two WARNs are the strategy age gates. NM-08’s 24-hour policy and the
strategy’s 72-hour setting are unchanged.

## 10. Live readiness, runtime and lease

- Runtime: `mode=disabled`, `runtime_state=stopped`, empty owner and lease,
  `lease_expires_at=NULL`, `active_cycle_id=NULL`.
- No runtime was started; starting one solely to make a preflight green is not
  authorized or safe.
- No live provider or quote call was made; those checks remain **NOT RUN**, not
  PASS.
- With no completed 30 November data and no actionable signal, the lifecycle
  gate was never reached.

## 11. Operator authorization

**Not requested and not granted.** There is no 30 November signal to authorize.
This prompt is not treated as authorization for any lifecycle.

Evidence: `tmp/stage_c_c7_natural_acceptance_2026_11_30/operator_authorization.json`.

## 12. Natural paper lifecycle

**Not attempted.** No C7 decision, proposal, risk approval, order, fill,
position or ledger entry was created.

| Record | XNSE | XBOM |
|---|---:|---:|
| Decision proposals | 0 | 0 |
| Execution orders | 0 | 0 |
| Execution fills | 0 | 0 |
| Portfolio positions | 0 | 0 |
| Ledger entries | 4 pre-existing | 4 pre-existing |

The ledger entries are the pre-existing 2026-11-26 paper funding entries.

## 13. Recovery and reconciliation

No lifecycle ran, so there was no lifecycle recovery or reconciliation event.
The relevant recovery/atomicity suites were re-run in isolated test databases
and passed. No acceptance store was mutated.

## 14. Regression and static checks

| Group | Result |
|---|---|
| Daily-bar completeness, Stage C, decision pipeline, strategy, forecasting | **210 passed, 37 subtests** |
| Risk, execution, AT-04, AT-05 | **131 passed** |
| AT-06 runtime integration, database resilience, wallet/ledger | **89 passed, 22 subtests** |
| Total relevant tests | **430 passed** |
| mypy | **clean, 730 files** |
| Ruff on `marketdata/completeness.py` | **All checks passed** |

The wider legacy Ruff findings in `decision/pipeline.py` and
`decision/models.py` remain as previously recorded; they were not introduced by
this campaign and were not mass-fixed. The full 8,216-test suite was not
completed in one shell window and is not claimed as passing.

## 15. New defects and limitations

- **No new software defect.** The blocker is external data availability: the
  30 November session had not occurred and no official bhavcopy exists.
- The 30 November signal cannot be assessed until after that session closes and
  its official bhavcopy is published.
- Monitoring-path integration and forecast-primary guard coverage remain as
  documented in REL-02; they are not claimed fixed.
- Historical evaluations remain unbackfilled.
- Live provider, quote and lease checks remain NOT RUN.

## 16. Stage C acceptance matrix

| Requirement | Status |
|---|---|
| REL-01 | **PASS** |
| REL-02 | **PASS (implementation + regression)** |
| REL-03 | **PASS (implementation + regression)** |
| C1–C6 | **PASS (existing audit evidence)** |
| C7 30 November reassessment | **BLOCKED — data unavailable** |
| C7 natural lifecycle | **Not attempted** |
| Stage C | **OPEN** |

## 17. Next eligible acceptance condition

After the genuine 30 November 2026 session closes and official bhavcopy files
are published:

1. Retrieve and preserve the official NSE and BSE 30 November payloads with
   URLs, timestamps and SHA-256.
2. Import through the production importers and verify RELIANCE OHLCV, session
   counts, duplicates, conflicts, `partial=0`, `quality=valid` and integrity.
3. Run the completeness guard; require expected and newest session
   `2026-11-30`.
4. Re-run the preflight and independently verify the live provider, quote and
   lease checks; do not carry NOT RUN forward as PASS.
5. Create a fresh cycle bound to `bar_session=2026-11-30`.
6. If HOLD/NO_SIGNAL, stop and record it. If a genuine BUY exists, present the
   exact paper action and obtain explicit operator authorization before any
   lifecycle.

## 18. Safety confirmation

- India NSE/XNSE and BSE/XBOM only.
- Paper only; **no real-money execution**, broker or live order.
- No synthetic candle, signal, order, fill, position or ledger entry.
- No strategy, risk or data-quality threshold was changed.
- NM-08 and NM-10 were not bypassed.
- No commit, push, deployment, reset, stash or branch switch.
- Acceptance-store checksums before and after this campaign are identical.

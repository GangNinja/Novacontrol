# NovaMarket — Stage C C7 Full-Session Acceptance Campaign
## 30 November 2026 — Pre-Market Readiness and Safe Stop

**Classification:** **C7 BLOCKED — BSE quote stale; required runtime configuration is incomplete.**
**Stage C:** **OPEN.** No paper runtime was started. This report records the pre-market and live-provider checks and the reason the full-session campaign could not safely proceed.

## 1. Repository baseline and scope

- Repository: `C:/Users/NARASIMHA/OneDrive/Desktop/NovaControl/novamarket`
- Branch / HEAD: `feature/novamarket` / `f7423795e7218d30f084dace8175f4fb233e62c4`
- Timezone: Asia/Kolkata (UTC+05:30); inspection at 09:06 IST, quote checks at 09:20 IST, final baseline recheck at 09:25 IST.
- The worktree already contained five modified tracked web files and untracked NovaMarket extras/evidence/UI work. The exact initial inventory is preserved in `tmp/stage_c_c7_full_session_2026_11_30/repository_baseline.json`. None of that existing work was changed, staged, reset, stashed, or discarded by this campaign.
- Work was restricted to NovaMarket acceptance evidence and additive Stage C documentation. No code, strategy thresholds, risk limits, database rows, or runtime ownership semantics were changed.

## 2. Exchange calendar and current session

The official 2026 NSE holiday circular and BSE equity holiday notice do not list 30 November as a holiday. The campaign calendar confirms coverage for 2026 and regular hours of 09:15–15:30 IST for both XNSE and XBOM. At 09:06 IST both were in `pre_open`; the quote-time calendar assessment at 09:20 IST reported `open`. This confirms the scheduled session and calendar state; it does not claim an independent exchange status feed was queried.

Sources: [NSE circular CMTR/71775](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf), [BSE Notice 20251212-8](https://www.steelcitynettrade.com/Circulars/BSE-Trading%20Holidays%20for%20the%20Calendar%20Year%202026%20for%20Equity%20and%20Equity%20Derivatives%20Segments.pdf).

## 3. Acceptance database baseline

| Store | Daily rows / distinct local sessions | Newest bar | Integrity | SHA-256 |
|---|---:|---|---|---|
| XNSE | 249 / 249 | 2026-11-27 | `ok` | `5a24b07a6b2fd80814e6d489c7009dd211b94dafa41445c18907a4aa1426ea74` |
| XBOM | 208 / 201 | 2026-11-27 | `ok` | `8f4b2fc174d7b1498dcdef0e3cbee21a675d3c9d8973c1448af1379bb93e7c7c` |

Both stores have zero orders, fills, and positions, and four historical ledger entries. NSE/BSE paper portfolios are `pf_7ab7772f077b63516f76` and `pf_e0f549adee684a9f8a56`, each with INR 100,000.00 initial capital and INR 100,000.00 portfolio-wallet balance. The final read-only integrity/hash check matched the baseline exactly. Full details are in `repository_baseline.json`.

## 4. Production preflight

Ran from `novamarket/` using the repository venv:

```text
PYTHONPATH=src ../.venv/Scripts/python.exe tmp/stage_c_reliability_audit/c7_preflight.py
```

Result: `ready=true`, no blockers; **20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN / 2 WARN**. Its three NOT RUN checks are live quote freshness, live provider availability, and runtime lease. The warnings are the existing policy/data-age warning rows. The output generated at 08:58 IST is preserved as `pre_market_c7_preflight.json`.

The script writes to a fixed historical path. Its prior 28 November output was restored from the untouched 30 November acceptance snapshot; the restored checksum matches that snapshot. The fresh result is retained separately in this campaign folder.

## 5. Provider availability and quote freshness

The actual Yahoo adapter was called directly with the acceptance instruments, using `RELIANCE.NS` for NSE and `RELIANCE.BO` for BSE. Both responses had positive INR prices and matching exchange metadata, so Yahoo availability succeeded for both instruments at retrieval time. The provider contract declares Yahoo delayed/unofficial with a typical delay of 900 seconds; it is not an exchange-authorized licensed real-time feed.

| Exchange | Source time (IST) | Retrieved (IST) | Price | Assessment |
|---|---|---|---:|---|
| NSE | 09:19:59 | 09:20:02 | INR 1,383.60 | Fresh; age 4.057 seconds under the documented provider delay |
| BSE | 15:59:58 on 27 Nov | 09:20:03 on 30 Nov | INR 1,380.00 | Stale; age 235,205 seconds (65.33 hours), over NM-08's 24-hour maximum |

Therefore joint NSE/BSE quote readiness **fails**. The source timestamps, retrieval timestamps, values, currencies, symbols, provider contract, and freshness assessment are preserved in `provider_quote_evidence.json`. Raw wire payloads were not archived.

## 6. Runtime, lease, configuration, and paper-only checks

Read-only inspection found both autonomy runtime rows `disabled/stopped`, with empty owner, token, expiry, and active cycle. `auto_start=false`; lease duration is 60 seconds. No Python/uvicorn runtime process or listener on the checked local API ports was found. No lease acquisition or renewal was attempted.

A required configuration gap is present in both stores: `autonomy_config.portfolio_ids=[]`, despite one prepared paper portfolio in each store. The runtime cannot be accepted as loading the intended portfolios until this is resolved through the existing validated configuration path. The monitoring exchange values are isolated by store (XNSE and XBOM).

Production safety constants inspected in the runtime remain `PAPER_ONLY=true`, `LIVE_TRADING=false`, and `BROKER_CONNECTED=false`; NM-08 is the risk authority, NM-10 the paper execution authority, and forecasts remain advisory-only. No broker path was activated.

## 7. Operator authorization gate

No runtime-start authorization was requested or granted. Readiness did not satisfy the campaign gate: the BSE quote was stale, the two runtime portfolio selections were empty, and live lease acquisition/renewal remained unverified. Under the supplied rules, startup must not occur with these unresolved conditions.

The specific startup candidate, had it become eligible, would have been two isolated paper environments: XNSE `RELIANCE` / portfolio `pf_7ab7772f077b63516f76` / INR 100,000, and XBOM `RELIANCE` / portfolio `pf_e0f549adee684a9f8a56` / INR 100,000, on the existing 60-second lease configuration. The unresolved BSE freshness and portfolio configuration prevent authorization from being actionable.

## 8. Full-session monitoring and runtime lifecycle

**Not run.** No runtime startup, live lease renewal, monitoring loop, decision cycle, pause/resume/stop event, runtime audit event, or shutdown was executed. The runtime remained stopped. No recovery or restart was attempted.

## 9. Market close, official bars, and ingestion

**Not run.** The checks ended during market hours. Neither exchange close was confirmed, no 30 November official bhavcopy was fetched, no raw market-data payload or source checksum was generated, and neither importer was run. No HTML response was accepted as market data and no bar was fabricated.

## 10. Completeness, decision cycle, and strategy result

The stored daily bars still end on 27 November. At 09:20 IST, 27 November was the latest completed exchange session; a 30 November candle was still in progress and was not passed to the daily strategy. The post-close expected-session check, `expected_session == newest_bar_session == 2026-11-30`, was not eligible to run before close and was not run.

No fresh cycle or evaluation was created. No current-day 3/9 SMA values, crossover, BUY/SELL/HOLD/NO_SIGNAL result, NM-08 risk assessment, or NM-10 readiness result is claimed. The prior 27 November HOLD results remain historical only. No proposal, order, fill, position, or ledger entry was created.

## 11. Shutdown, reconciliation, and final database state

No shutdown operation was needed because neither runtime started. Reconciliation was not run. Final `PRAGMA integrity_check` returned `ok` for both stores; final hashes equal the baseline hashes above. Existing ledger entries were preserved.

## 12. Regression and static checks

The requested focused suites completed in an authorized execution context:

- **467 passed, 1 skipped, 115 warnings, 132 subtests passed** in 159.52 seconds across daily-bar completeness, Stage C remediation, decision engine, strategies, forecasting, risk, execution, AT-04, AT-05, AT-06 runtime integration/end-to-end, database resilience, wallet, and database suites.
- `python -m mypy src`: clean, 730 source files.
- `python -m mypy src --platform win32`: clean, 730 source files.
- Ruff on the full `src/novacontrol/novamarket` package: exit 1, 1,103 existing findings (406 marked fixable; 99 unsafe fixes).
- Targeted Ruff on the acceptance implementation and Stage C tests: exit 1, 84 findings (25 marked fixable; 4 unsafe fixes). No auto-fixes were applied.

The first restricted-shell async run stalled during Windows Proactor socket-pair initialization, before test bodies. The focused suite was rerun with the local-socket restriction lifted and completed successfully. No code changes were made in response.

Exact test command and static-check summary: `regression_and_static_checks.txt`.

## 13. Acceptance matrix and disposition

| Requirement | Status |
|---|---|
| REL-01, REL-02, REL-03 | PASS, preserved from existing evidence |
| C1–C6 | PASS, preserved from existing evidence |
| C7 natural lifecycle | **BLOCKED** — stale BSE quote; empty runtime portfolio selection; no startup authorization |
| Stage C | **OPEN** |
| Stage D | Not started |

No new production defect was demonstrated. The blockers are live readiness/configuration conditions. The next eligible attempt requires a fresh BSE quote within NM-08 policy, the correct portfolio IDs loaded through the validated runtime configuration path, a complete official 30 November daily bar for each exchange, a fresh bound cycle, a genuine actionable signal, all risk/execution approvals, and explicit operator authorization before any runtime/action.

## 14. Safety confirmation

No real-money execution occurred. No broker was connected. No synthetic market data, signals, orders, fills, positions, or lifecycle events were created. No commit, push, deploy, reset, stash, rebase, or discard occurred. Prior Stage C results and user changes were preserved.

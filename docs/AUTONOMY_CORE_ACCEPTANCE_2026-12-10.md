# NovaMarket autonomy core acceptance — 2026-12-10

**Scope:** acceptance of NM-AUD-01 to NM-AUD-04.

**Final status:** implementation **PASS**; isolated acceptance **PASS**; live
acceptance **PASS WITH LIMITATIONS**. The fresh session proved the lease keeper,
one monitoring cycle longer than 60 seconds, a current decision, PM catch-up,
stale refusal and UI state parity. Host operational cycles were deliberately
disabled in the safe window, and no official-bar import was applied.

**Daily autonomy is not claimed.** The host ran with `runtime_actions=false`
because NSE/BSE was open during the start window. A full host-operated session
and official import remain unverified.

## 1. Environment and safe window

The operator's acceptance request was treated as the approval for one safe
window. The window was selected because no financial execution was needed.

- Worktree: `novamarket/`; HEAD `f742379`; uncommitted remediation preserved.
- API: port `8035`, PID `22320`, instance
  `f5eec717a4894c2f9a5d8d2be4d278eb`, started `2026-12-11T05:21:30Z`.
- UI: Vite `5175`, proxied to the API; `/health` answered 200.
- Host: PID `21804`, service `svc_21804_1796966872`, started
  `2026-12-11T05:27:52.845673Z`.
- Host config: temporary `service_acceptance_safe.json` with
  `runtime_actions=false`; the existing production configuration and stores
  were not replaced.
- Safety gates: no authorization was created or granted; NSE and BSE stayed
  `MISSING`; no live broker exists; the API/PM/decision routes used are
  paper-only or read-only.
- The acceptance session ran from 05:21Z to 17:32Z. The computer was
  disconnected for about twelve hours. The API and host stayed alive; the lease
  remained valid and was renewed throughout. The gap is a limitation, not an
  implied uninterrupted market session.

Evidence: `tmp/autonomy_core_remediation_2026-12-10/`.

## 2. Pre-start safety checks

Recorded in `live_baseline.json` at 05:20Z:

- 21 wallets, balance sum `-2.27e-13` (floating zero);
- 54 ledger entries; 10 portfolios; 1 position;
- 1 execution order; 1 execution fill; 0 execution intents;
- 0 authorization rows;
- 13 decision runs; 84 proposals;
- 51 PM cycles; 60 PM decisions; 12 PM rebalances;
- host `svc_state` was stale: PID 12808 was absent; heartbeat
  `2026-12-10T08:11:55Z`;
- one expired autonomy row owned by `nvmkt-autonomy-2a38016e9ffe`.

The stale autonomy row was recovered by the fresh API store. The new owner is
`nvmkt-autonomy-331154f0b4da`. Exactly one host process tree ran
(`38452 -> 38188 -> 21804`); no second host or PM scheduler was found. The
official bridge was not run in apply mode.

## 3. Acceptance matrix

| # | Required proof | Live observation / test | Result |
|---|---|---|---|
| 1 | Lease renewal continues while a cycle runs | `mon_4134c5c7af5941cd8d0472c4eb536206` ran 65.87 s; the lease status was sampled every 10 s with `valid=true` and the same owner; expiry advanced 10 s each time | PASS |
| 2 | Expired lease recovers without an API restart | Fresh-process lease stayed valid for twelve hours; expiry recovery and degraded persistence are covered by `test_expired_own_lease_recovers_without_a_new_owner` and `test_expired_lease_marks_the_persisted_row_degraded` | PASS (isolated recovery; live continuity) |
| 3 | Two autonomy owners cannot run at once | Store guard and `test_a_second_live_owner_is_refused`; exactly one host and one API autonomy owner | PASS |
| 4 | PM scheduling survives API restart and missed slots | Live owner `pm-scheduler-22320-3154e5afc4`, valid lease, `running=true`; exactly three catch-up keys `...|scheduled:catchup:499155/499156/499157`, one row each; next due about 06:22Z | PASS |
| 5 | PM cycles remain advisory-only | Live results carry `financial_mutation=false`, `orders_possible=false`; new rebalance `pmrb_467a...` is `no_rebalancing_required`, `change_count=0`, `executes_orders=false` | PASS |
| 6 | A successful monitoring cycle triggers a decision workflow | `mon_e4abc...` completed in 64.05 s and produced `drun_cc9e...`; the 65.87 s manual cycle produced a decision current for that same source cycle | PASS |
| 7 | Failed or stale cycles cannot produce a completed decision | At 17:25Z: `decision_status=blocked`, `decision_current=false`, reason "latest monitoring cycle is stale (42936s old; limit 3600s)"; no order or execution intent was created | PASS |
| 8 | Official data reaches the downstream store | Dry run only: 209 proposed official bars, target copy unchanged, no ledger; apply/visibility test is isolated | PASS WITH LIMITATIONS |
| 9 | API and UI report the same persisted state | Live desktop/mobile screenshots: Autonomy shows `Blocked`, `Current for this cycle: No`, stale reason and timestamps; Service exchange cards show `Decision Not Current` for old host decisions; wallet and portfolio pages inspected | PASS WITH LIMITATIONS |
| 10 | No financial state changes | Before/after counts unchanged for wallets, ledger, portfolios, positions, orders, fills, intents and authorization; one advisory PM rebalance record added | PASS |

## 4. Lease and watchdog evidence

- Scheduled cycle `mon_e4abc4ba2cd84fe59a67905974f46ff0`:
  `05:23:50.843Z` to `05:24:54.897Z`, **64.05 s**.
- Manual cycle `mon_4134c5c7af5941cd8d0472c4eb536206`:
  `05:29:01.422Z` to `05:30:07.296Z`, **65.87 s**, HTTP 200.
- `live_lease_poll.jsonl`: heartbeats at `05:29:02`, `:12`, `:22`, `:32` …
  `05:30:27`; lease valid and owner unchanged while the main cycle ran.
- After the twelve-hour gap, the same owner was still valid at
  `17:26:40Z`; `live_lease_poll_after12h.jsonl` shows expiry advancing from
  `17:30:40` to `17:30:50` to `17:31:00` over 20 s.
- Expiry recovery, a running cycle surviving expiry, persisted `degraded`, the
  stale-cycle watchdog and duplicate-owner refusal are covered by
  `tests/test_novamarket_autonomy_lease.py` (isolated, passing). No live
  watchdog interruption was forced.
- Host journal: five new rows only, `service.recovered`, two
  `schedule.missed`, `service.starting`, `service.ready`. They are transitions,
  not repeated tick rows. The two missed schedules were recorded with
  `replayed=false`, not replayed.

## 5. PM scheduler evidence

Live at 05:35Z and again after the gap:

- durable owner `pm-scheduler-22320-3154e5afc4`;
- valid lease; heartbeat and expiry advanced;
- `running=true`, `waiting_for_lease=false`,
  `autonomy_lease_valid=true`;
- `financial_mutation=false`, `orders_possible=false`;
- catch-up count 3; unique deterministic keys for slots 499155, 499156 and
  499157; each key has exactly one stored row;
- next scheduled slot about 06:22Z.

Foreign-lease behavior was not forced against the live store. The controlled
tests prove a live foreign owner is refused, a task waits for an expired foreign
lease, and it takes over only after expiry
(`test_a_task_waits_for_an_expired_foreign_lease_instead_of_exiting`,
`test_scheduler_lease_refuses_a_live_foreign_owner`). PM remains API-resident;
it survives restarts through its durable lease, not an independent OS process.

## 6. Decision freshness evidence

Fresh run at 05:41Z:

- `drun_613044d83aab38cd`, status `completed`, trigger `manual`;
- source cycle `mon_4134c5c7af5941cd8d0472c4eb536206`;
- `last_decision_at=2026-12-11T05:41:35.323470Z`;
- `data_as_of=2026-12-11T05:30:07.296958Z`;
- `decision_status=completed`, `decision_current=true`;
- 0 proposals, 0 orders, `execution_allowed=false`,
  `orders_possible=false`, `paper_only=true`, `live_trading=false`.

A second run at 05:40:43Z (`drun_d8c61414d49c4f58`) also completed for the
same cycle, so the automatic tick and the explicit operator run are both
recorded. The run is idempotent by monitoring cycle.

After the twelve-hour gap, at 17:25Z:

```json
{
  "decision_status": "blocked",
  "decision_current": false,
  "decision_reason": "the latest monitoring cycle is stale (42936s old; limit 3600s)",
  "last_decision_at": "2026-12-11T05:41:35.323470+00:00",
  "source_cycle_id": "mon_4134c5c7af5941cd8d0472c4eb536206",
  "data_as_of": "2026-12-11T05:30:07.296958+00:00"
}
```

The refusal did not create an order, fill, execution intent or financial row.
The UI showed the same state and reason. A fresh decision after the gap was not
possible because the exchange was closed; the stale refusal is the correct
behavior, not a substitute for a new session.

## 7. Official-bar bridge dry run

The bridge was run with no `--apply`, against a copy of the authoritative API
store and the host's real official source stores:

- XNSE source: 5 `nse_bhavcopy` bars, `XNSE:RELIANCE`;
- XBOM source: 204 `bse_bhavcopy` bars, `XBOM:RELIANCE`;
- providers were the allowlisted official providers;
- target copy had 0 official bars for either provider;
- comparison: 209 proposed, 209 would insert, 0 duplicates, 0 conflicts;
- the target copy SHA-256 was unchanged;
- no bridge ledger was created.

The live authoritative store was not written. Duplicate and conflict behavior
is proven in `tests/test_novamarket_official_bridge.py`: reapply is a duplicate,
a changed close is a preserved conflict, and fixture/foreign-exchange sources are
refused. Live duplicate/conflict classification was not exercised because no
official rows exist in the target and no apply was allowed.

Evidence: `aud04_dry_run.json`, `aud04_compare.json`,
`aud04_hashes_before.txt`, `aud04_dry_run.err`.

## 8. UI and layout

Actual screenshots at 1440×900 and 390×844:

- Service: `ui_service_desktop.png`, `ui_service_mobile.png`;
- NovaCoin Wallet: `ui_wallet_desktop.png`, `ui_wallet_mobile.png`;
- Autonomy decision state: `ui_autonomy_desktop.png`,
  `ui_decision_desktop.png`, `ui_decision_mobile.png`.

Findings:

- Service lease card correctly reads `Attention` / `0 valid of 2` with
  `No Lease` on both exchanges. The host ran with no exchange lease.
- The Service exchange cards previously printed `Decision Completed` for
  fourteen-day-old host pipeline runs. They now apply the same 3,600-second
  freshness rule and show `Decision Not Current` plus
  `last decision 14 days ago`. `web/src/pages/Service.tsx` was changed; the
  frontend build passed and the live page was reloaded and inspected.
- Autonomy shows lease `Valid`, `Degraded` decision health, `Blocked`,
  `Current for this cycle: No`, the stale reason and the source cycle.
- The `Autostart Enabled` card reflects the production `data/service.json`, not
  the temporary safe-run config. It is a test-harness mismatch, not a claim that
  the temporary host installed autostart.
- Desktop pages fit without page-level horizontal overflow. The wallet tables
  scroll inside their own containers at 390 px; the page itself has no
  horizontal overflow. Amounts at the right edge need that inner scroll.
- The mobile Service page is readable; no clipped labels beyond the expected
  wrap and table scroll.

## 9. Regression and build checks

Final focused live-adjacent tests:

- official bridge suite;
- `tests/test_novamarket_autonomy_lease.py`;
- stale-decision test in `tests/test_novamarket_at03.py`;
- PM foreign-lease wait, bounded catch-up and foreign-owner refusal in
  `tests/test_novamarket_pi21.py`;
- unclean-restart lease retry in
  `tests/test_novamarket_at06_runtime_integration.py`.

Result: **18 passed, 3 subtests passed** in 46.40 s. Raw log:
`focused_tests_after.txt`.

API and host subset:

- `DecisionApiTests` (5 tests);
- host lock, recovery, ingestion-window and dead-PID status tests (6 tests).

Result: **11 passed** in 31.39 s. Raw log: `api_host_tests_after.txt`.

Earlier full focused acceptance remains **247 passed, 5 subtests passed**;
API contract subset remains **17 passed, 343 subtests passed**. Final
`npm --prefix web run build`: **exit 0** (1,819 modules, 11.91 s). Final
`git diff --check`: **exit 0** with CRLF warnings only. Raw log:
`frontend_build_after.txt`.

The first focused rerun used wrong class names and selected zero tests; it was
corrected, not counted as a pass. The API filter
`tests/test_novamarket_api.py -k 'autonomy or decision or service'` selected
zero tests (exit 5); it is not reported as a passing suite.

## 10. Financial-state comparison

Baseline at 05:20Z and after at 17:32Z:

| Item | Before | After |
|---|---:|---:|
| Wallets | 21 | 21 |
| Wallet balance sum | floating zero | floating zero |
| Ledger entries | 54 | 54 |
| Portfolios | 10 | 10 |
| Positions | 1 | 1 |
| Execution orders | 1 | 1 |
| Execution fills | 1 | 1 |
| Execution intents | 0 | 0 |
| Authorization rows | 0 | 0 |
| Decision runs | 13 | 16 |
| Decision proposals | 84 | 84 |
| PM cycles | 51 | 56 |
| PM decisions | 60 | 65 |
| PM rebalances | 12 | 13 |

The added decision runs, PM cycles and PM decisions are expected records from
the safe monitoring/decision/PM paths. The one added PM rebalance is
`no_rebalancing_required`, `change_count=0`, `financial_mutation=false`,
`executes_orders=false`. No wallet, ledger, portfolio, position, order, fill or
authorization row changed. `pm_rebalances` is an advisory record, not a
portfolio mutation.

No authorization was created. No live financial execution occurred. No
official bar was applied. No historical row was deleted or reversed.

## 11. Verdict

| Defect | Implementation | Live acceptance | Reason |
|---|---|---|---|
| NM-AUD-01 | PASS | PASS WITH LIMITATIONS | Fresh 65.87 s cycle renewed its lease; twelve-hour continuity. Expiry recovery/watchdog are isolated only; host runtime actions were disabled. |
| NM-AUD-02 | PASS | PASS WITH LIMITATIONS | Fresh PM owner, valid independent lease, three-slot catch-up with unique keys. Foreign-lease takeover is isolated only; PM is still API-resident. |
| NM-AUD-03 | PASS | PASS WITH LIMITATIONS | Fresh decision current for its source cycle; stale refusal and UI parity verified. No new decision after the market closed. |
| NM-AUD-04 | PASS | PASS WITH LIMITATIONS | Dry run: 209 proposed, no target copy mutation, allowlisted providers. No apply was allowed; live duplicate/conflict and ranking visibility remain unverified. |

Overall: **software PASS / isolated PASS / live PASS WITH LIMITATIONS**.

The system must not be called daily autonomous from this session. The remaining
live gate is a fresh host-operated session with `runtime_actions=true`, a
completed monitoring cycle through the host, an authorization grant if the
operator chooses, and an explicitly approved bridge dry run/apply decision.

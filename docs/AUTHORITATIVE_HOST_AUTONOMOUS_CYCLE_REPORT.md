# Authoritative Host — Autonomous Trading Cycle Remediation Report

**Date:** 2026-12-01
**Scope:** NovaMarket only (`novamarket/` worktree). No NovaControl Extras or unrelated project was modified.
**Status:** Implementation and verification complete. **Not** authorized by this work. **Stage C is not PASS.** No trading session, exchange activation, or grant change was performed.

> **Addendum — 2026-12-06.** The limitation below that the host never acquires market data is superseded by the autonomous premarket orchestration. `Campaign` now uses the same `SessionOrchestrator` premarket stage to call `HostPipeline.premarket_refresh()` / `premarket_evaluate()`, which reuse `NovaMarketService` and the existing NM-02/NM-09/NM-08 engines. The host still does not stream intraday ticks, and a live provider observation is still required at the market-open stage. See `AUTONOMOUS_OPEN_SESSION_ORCHESTRATION_REPORT.md`.
>
> **Runtime activation — 2026-12-07.** The existing API 8035 was restarted on the current source and the fixed persistent host was started from `data/service.json` (host PID 16556; next session 2026-12-08 09:15 IST). The host now records post-close reconciliation once rather than every 15 seconds; no session event was appended after the fixed host's 14:41Z start. The Service card was also corrected to display legacy preparation counts, reasons and timestamps. Today's post-close reconcile/official-ingest passed; the first complete automatic 09:00/09:30/15:30/after-18:00 lifecycle is deferred to 2026-12-08. See `AUTONOMOUS_SESSION_RUNTIME_ACCEPTANCE_2026-12-07.md`.

---

## 1. Executive summary

The persistent host did maintain the AT-01 runtime lease, but its supervision path never called the accepted monitoring, decision, or paper-execution pipeline. A healthy lease was therefore reported as a successful supervision tick, and `last_cycle_at` advanced even when no monitoring cycle existed. This was the primary Stage C blocker.

The host now drives the **existing** `NovaMarketService._runtime_tick` for each eligible exchange through one `HostPipeline`, using the host-owned `AutonomyRuntime`. The host remains the only scheduler and the only process holding runtime authority. The pipeline is prepared when the exchange session is activated; each supervision tick invokes one cycle attempt; monitoring cadence, strategy/risk/portfolio/session/execution gates, and the 20m/5m/1m hierarchy are unchanged.

No second trading engine, monitoring loop, scheduler, grant, or execution path was added. PAPER_ONLY, LIVE_TRADING=false and BROKER_CONNECTED=false are untouched.

---

## 2. Root cause

### 2.1 What actually happened

The host's loop was:

```
HostService.run
  -> Campaign.tick
    -> SessionOrchestrator.tick
      -> SessionOrchestrator._supervise
        -> hooks.runtime_status(exchange)          # lease and mode only
        -> save session state / append event
        -> return a "supervise" row
```

`SessionOrchestrator._supervise` checked that the runtime lease was valid and the mode was `autonomous` or `monitoring`, then refreshed the session state. It had **no cycle hook** and no reference to `NovaMarketService`. `Campaign` started one `AutonomyRuntime` per exchange, but it never opened the monitoring, decision, strategy, risk, portfolio, or paper-execution components.

`NovaMarketService._runtime_tick` already contained the correct integrated body:

```
notifications -> AT-02 monitoring -> AT-03 decision -> AT-04 paper execution
-> AT-05 exits -> PI-21 reviews -> outcome recording
```

but it was reachable only from the application's own `_runtime_loop`, which the host never started. The host was therefore supervising a lease around an unopened pipeline.

### 2.2 Why the UI/API hid it

`HostService.run` wrote `last_cycle_at = now` after any successful tick, without checking whether a monitoring cycle row had been created. `service_status` exposed lease and lifecycle state but not monitoring-cycle, decision-run, or execution-intent state. A lease-only tick and a real trading cycle looked the same at the host level.

---

## 3. Architecture after the fix

### 3.1 Call graph

```
HostService.run
  -> Campaign.heartbeat                         # renew each exchange's AT-01 lease
  -> Campaign.tick
       for each MIC (XNSE, XBOM), independently:
         try:
           SessionOrchestrator.tick
             -> _supervise
                 1. re-read runtime status (lease + mode)
                 2. re-verify authorization and scope fingerprint
                    - invalid: stop runtime, block lifecycle, no cycle
                 3. hooks.cycle(exchange)
                      -> Campaign cycle hook
                         -> HostPipeline.cycle
                            - runtime gate (closed / mode / lease)
                            - prepare once
                            -> NovaMarketService.hosted_tick
                               -> NovaMarketService._runtime_tick
                                  -> notifications
                                  -> AutonomyMonitoring.maybe_run       (AT-02)
                                  -> DecisionPipeline.maybe_run         (AT-03)
                                  -> AutonomyPaperExecution.maybe_run   (AT-04)
                                  -> AutonomyExits.maybe_run            (AT-05)
                                  -> PI-21 reviews
                                  -> outcome recording
                            - report cycle id, decision run, execution counts
                 4. save cycle result / refusal / failure
                 5. append lifecycle event
         except:
           record that exchange's failed cycle; continue with the next MIC
  -> HostService persists last_cycle_at only when a cycle actually executed
```

### 3.2 One authoritative path

- The host owns exactly one `AutonomyRuntime` per exchange (`Campaign._runtimes`).
- `HostPipeline` constructs one `NovaMarketService` per exchange and injects that same runtime (`autonomy_runtime=`). `NovaMarketService._ensure_autonomy` returns the injected instance; `close_hosted`/`_withdraw` does not close it. The host remains the lease owner.
- `HostPipeline` never calls `start_runtime` or starts an asyncio task. It calls `prepare_hosted()` and then `hosted_tick()`, which calls the existing `_runtime_tick` body.
- `Campaign` owns one persistent asyncio loop (`_event_loop`) and runs each pipeline coroutine with `run_until_complete`. A persistent loop is required because the pipeline's locks bind to the loop that first uses them; creating a loop per tick would break the second cycle. The loop serializes work; it is not a second scheduler.
- The application's `_runtime_loop` remains unused by the host. There is no competing monitor.

### 3.3 Activation and shutdown

- `Campaign`'s start hook starts the runtime in `autonomous` mode only through the existing authorization path, then prepares the pipeline. If preparation fails, the runtime is stopped with auto-start disabled and activation fails closed.
- Stop/shutdown closes the exchange pipeline first, then stops and closes the runtime. Stopped or closed pipelines refuse further cycles.
- On process shutdown, `Campaign.shutdown()` closes pipelines and releases leases without changing durable auto-start policy; `Campaign.close()` closes stores and the loop.

---

## 4. Scheduling and execution semantics

| Concern | Behavior |
|---|---|
| Host polling | `HostConfig.interval_seconds` (default 15 s, allowed 5–3600 s). Each poll renews leases and gives each exchange one supervision chance. |
| Monitoring cadence | `MonitoringConfig.interval_seconds` (minimum 900 s, default 900 s) is enforced by `AutonomyMonitoring.maybe_run`. A poll inside the interval returns `not_due`; it does not create a cycle. |
| Timeframe hierarchy | Unchanged. The existing strategy pipeline evaluates 20 m context, 5 m setup and 1 m timing from the configured strategy schedules. The host changes only who invokes the tick, not the horizons. |
| Multiple cycles per interval | Prevented by the monitoring store's last-attempt/interval check and the runtime's single-owner lease. A second host tick gets `executed=False`. |
| Duplicate orders | The decision pipeline and NM-10 execution keep their existing cycle/proposal/intent uniqueness and recovery checks. The host does not bypass them. |
| `last_cycle_at` | Advances only when `hosted_tick` observed a **new** `autonomy_monitoring_cycles` row. An idle/not-due poll preserves the previous value. |
| Refusals | A scheduling refusal (disabled monitoring, invalid mode/lease, closed pipeline, missing prepared pipeline) creates no cycle row and is reported as `refused`, not `idle`. The orchestrator blocks the session lifecycle and requires operator review; the host records the error. |
| Failures | A monitoring/decision/execution failure is recorded with its error, does not create a fabricated order, and does not prevent the other exchange from being ticked. |
| HOLD / NO_ACTION | Valid outcomes. They are stored by the existing decision pipeline; no order is created and the cycle is still recorded. |

---

## 5. NSE / BSE isolation

- `Campaign` has one store, runtime, orchestrator and `HostPipeline` per MIC.
- `Campaign.tick` iterates the MICs and wraps each orchestrator tick in its own `try/except`. An unexpected failure in XNSE produces a failed `cycle` result for XNSE and the loop still evaluates XBOM. This guards even store-level exceptions, not only pipeline exceptions.
- `SessionOrchestrator.tick` is per-exchange; lifecycle state, authorization, lease, monitoring config, decision runs and execution intents are all read from that exchange's store. No exchange's cycle uses another exchange's store; `HostPipeline.prepare` verifies that the store's configured MIC equals the pipeline MIC and refuses a mismatch.
- A revoked/expired grant for one exchange stops that exchange's runtime and blocks its lifecycle without changing the other exchange's state.

---

## 6. Safety invariants

The following were not changed and remain enforced by existing code and configuration:

- `PAPER_ONLY=true`, `LIVE_TRADING=false`, `BROKER_CONNECTED=false`.
- No live broker adapter, real-money path, forced BUY/SELL signal, or fabricated quote/observation/decision/proposal/order/fill was added.
- NM-08 risk and NM-10 paper-execution gates remain in the pipeline; the host calls the same `_runtime_tick` as the application.
- Quote freshness/provenance checks remain in AT-02/AT-03 and block stale or invalid candidates.
- No authorization grant was created, renewed, extended or modified. The `authorize`/`revoke` code paths were not changed.
- No exchange was activated and no intraday session was started by this work.
- The host fails closed on stopped, unauthorized, closed, unleased, stale-data or unhealthy runtime conditions. A failed pipeline preparation stops the runtime rather than leaving a healthy-looking idle lease.

---

## 7. Files changed

| File | Change |
|---|---|
| `src/novacontrol/novamarket/host/pipeline.py` | **New.** `HostPipeline` (prepare/cycle/close/status), runtime gate, read-only `pipeline_snapshot` for monitoring cycles, decision runs, execution intents/counts, and lease state. |
| `src/novacontrol/novamarket/host/supervisor.py` | `last_cycle_at` advances only on an executed cycle; exchange status includes `pipeline`; `wait_for_status` accepts `newer_than`; restart passes the previous service identity. |
| `src/novacontrol/novamarket/autonomy/orchestrator.py` | Added the `cycle` hook; `_supervise` re-verifies authorization, stops/blocks on invalid grants, invokes the cycle, records `cycle` actions/events, distinguishes idle/completed/refused/failed, and restores ACTIVE on a successful cycle. |
| `src/novacontrol/novamarket/autonomy/campaign.py` | One pipeline per exchange, persistent host event loop, start/cycle/stop hooks, fail-closed preparation, per-exchange tick isolation, safe shutdown. |
| `src/novacontrol/novamarket/service.py` | Host injection (`autonomy_runtime`), `prepare_hosted`, `hosted_tick`, `close_hosted`, cycle-id detection, monitoring refusal tracking, and refusal-aware reporting. `_withdraw` no longer closes an injected runtime. |
| `tests/test_novamarket_host_pipeline.py` | **New.** 18 regression/integration tests covering the host-to-pipeline path, isolation, safety, restart and status separation. |
| `web/src/pages/Service.tsx` | Exchange rail shows cycle status, decision status and paper-order count from the new `pipeline` status, alongside authorization and lease. |

No route was added or removed. `docs/API.md` remains in sync at 954 routes.

---

## 8. Regression tests

### 8.1 New focused tests (18)

`tests/test_novamarket_host_pipeline.py`:

- Authorized active runtime invokes the cycle.
- Active lease without a cycle is not reported as one.
- Invalid lease prevents the cycle.
- Revoked authorization stops the cycle and the runtime.
- Closed exchange receives no cycle.
- Cycle exception is recorded without an order.
- One exchange failure does not stop the other exchange.
- Both exchanges run a real cycle and record it only in their own store (`TwoExchangePipelineTests`).
- Idle tick is not a cycle, then a real cycle runs; a second tick is not due.
- Stopped/unleased runtime refuses without a cycle.
- Closed pipeline refuses further cycles.
- Pipeline exception is recorded, not raised.
- Campaign tick isolates an unexpected orchestrator failure.
- Host `last_cycle_at` stays empty for a lease-only tick.
- Host `last_cycle_at` advances for an executed cycle.
- Status separates lease, cycle, decision and execution.
- Restart passes the old service identity to the wait.
- Restart wait rejects the old process identity.

The real-service integration test (`HostPipelineTests`) seeds an `XNSE:ALPHA` instrument, replaces discovery with a controlled fake, runs `hosted_tick`, and verifies a real `autonomy_monitoring_cycles` row was created, the decision/execution snapshots are readable, and a second tick is `executed=False`.

The two-exchange integration test (`TwoExchangePipelineTests`) opens separate NSE and BSE stores, each with its own runtime and MIC-specific monitoring config, runs one real cycle through each `HostPipeline`, and verifies both cycles are `completed` with different cycle ids and each store's snapshot contains only its own exchange's last cycle.

### 8.2 Existing coverage exercised

- AT-02 stale candidate / freshness (`test_stale_candidate_produces_no_proposal`).
- AT-03 HOLD/NO_ACTION (`test_no_action_does_not_become_a_proposal`).
- AT-04 genuine proposal → NM-10 paper order/fill, duplicate execution, restart/recovery.
- AT-01 lease/stop/recovery tests.
- Strategy, risk, execution and market-data suites.
- Host lifecycle, stop/restart/start, service status, and orchestrator lifecycle tests.
- Full API suite and route-contract/reference checks.

### 8.3 Exact commands and results

All commands run from `novamarket/` on 2026-12-01.

| Command | Result |
|---|---|
| `python -m pytest tests/test_novamarket_host_pipeline.py -q` | **18 passed** (15.64 s) — final code |
| `python -m pytest tests/test_novamarket_host_pipeline.py tests/test_novamarket_host.py tests/test_autonomy_orchestrator.py -q` | **95 passed** (33.18 s) |
| `python -m pytest tests/test_novamarket_at02.py tests/test_novamarket_at03.py tests/test_novamarket_at04.py tests/test_novamarket_at05.py tests/test_novamarket_at06.py tests/test_stage_c_remediation.py -q` | **216 passed, 2 subtests passed** (96.77 s) |
| `python -m pytest tests/test_novamarket_autonomy.py tests/test_novamarket_strategies.py tests/test_novamarket_risk.py tests/test_novamarket_execution.py tests/test_novamarket_marketdata.py -q` | **192 passed, 2 skipped, 7 subtests passed** (118.49 s) |
| `python -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed** (292.29 s) |
| `python -m mypy src` | **Success: no issues found in 752 source files** |
| `python -m ruff check` on `host/`, `autonomy/campaign.py`, `autonomy/orchestrator.py`, `tests/test_novamarket_host_pipeline.py` | **All checks passed** |
| `python -m compileall -q` on changed Python modules | **OK** |
| `python scripts/generate_api_reference.py --check` | **in sync (954 routes)** |
| `npm run build` (`web/`, `tsc -b && vite build`) | **built successfully** (Vite chunk-size warning only) |
| `git diff --check` | **clean** (line-ending warnings only) |

Repo-wide `ruff check src tests` still reports **3,800 pre-existing findings** (the service module alone has 49, mostly import ordering, long legacy strings and older annotation style). The new host/campaign/orchestrator/test files are clean. No lint suppression was added for the new code; the existing baseline was not mass-rewritten because that would be unrelated to this fix.

The API reference check and full API suite confirm no route contract changed. The Web build confirms the Service-page type surface compiles; the page was **not visually inspected** in a browser.

---

## 9. Known limitations and remaining risks

1. **No live paper-acceptance session was run.** The host process was not started against the C7 stores, no authorization was granted, and neither exchange was activated. These tests prove the call path and gates, not a full market-day session.
2. **The host performs bounded premarket acquisition, not continuous intraday ingestion.** At the 09:00 IST premarket wake it refreshes the configured universe through the existing NM-02 engine, respecting provider priority, rate limits, retries and fixture exclusion. It does not stream live ticks; the market-open stage still takes its own quote observation, and freshness/provenance gates fail closed.
3. **Headless service configuration.** `HostPipeline` has no application `StateStore`, so market-data/notification settings use the service's validated defaults. Monitoring, strategy, risk and portfolio configuration are read from each exchange's own stores. If an operator setting exists only in the desktop application's StateStore, the headless host will not see it. This should be reviewed before a production host runs with non-default provider settings.
4. **Per-store monitoring MIC.** `HostPipeline.prepare` refuses a store whose persisted monitoring configuration names a different exchange. The C7 stores are correctly isolated (XNSE and XBOM), but a newly created store receives the store default `XNSE` and must be configured for `XBOM` before a BSE host can prepare it. This fails closed rather than running one exchange's configuration against another.
5. **Integration-test decision leg.** The isolated host test proves monitoring execution and cycle reporting; it does not build a funded portfolio and active strategy inside the temporary store, so it does not itself produce a completed HOLD or paper order. Those gates are covered by the existing AT-03/AT-04 suites listed above, not by a second end-to-end host fixture.
6. **UI verification is compile-only.** `Service.tsx` now reads `pipeline.monitoring.last_cycle`, `pipeline.decision.last_run` and `pipeline.execution.counts`. A browser visual check of the Service page was not performed.
7. **Repo lint baseline.** Full-repo Ruff is not clean (3,800 pre-existing findings). CI-style linting of the new/changed host files passes.
8. **Timing.** The default host poll is 15 s while the monitoring minimum is 900 s. The host will therefore report `not_due`/idle on most polls; that is intentional and is no longer reported as a cycle.

---

## 10. Readiness for separately authorized paper acceptance

The host is **functionally ready for an operator-authorized paper acceptance run**, subject to the limitations above:

- One authoritative host owns one runtime and one pipeline per exchange.
- An authorized, eligible session now calls the accepted AT-02 → AT-03 → AT-04 path.
- Lease-only ticks no longer masquerade as cycles; refusals and failures are persisted.
- NSE and BSE are independently scheduled and independently failure-isolated.
- Stop, revoke, expiry, closed-session and pipeline-preparation failures fail closed.
- Restart waits for a new process identity, and monitoring/decision/execution idempotency remains in the existing stores.

**This report does not authorize a session and does not claim Stage C PASS.** The next step is operator review and a separately authorized live paper acceptance session, with the headless-host configuration limitation in §9.3 addressed or explicitly accepted first.

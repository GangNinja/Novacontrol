# NovaMarket — Autonomous Open-Session Orchestration

**Date:** 2026-12-06 (Sunday; NSE/BSE closed)  
**Worktree:** `novamarket/` on branch `feature/novamarket`  
**Scope:** NovaMarket only. No NovaControl Extras, API 8022, UI 5175/5174, service 8003, Explore or Group 1 soak was modified. No commit, push, deployment, restart or live refresh was performed.  
**Status:** Implementation complete and verified in isolated stores and controlled simulations. **Live paper acceptance is intentionally deferred** to an authorized session. This report does not authorize trading or claim Stage C PASS.

> **Runtime activation update — 2026-12-07.** The existing API 8035 process was restarted on this source and the persistent host was activated from `data/service.json` (API PID 22732; host PID 16556; next session 2026-12-08 09:15 IST). The Service card now renders the persisted blocked preparation evidence, and a duplicate post-close reconciliation defect was fixed at runtime; the fixed host produced no repeated session events after 14:41Z. Today's post-close reconcile/official-ingest passed, but the first complete automatic 09:00/09:30/15:30/after-18:00 lifecycle is deferred to 2026-12-08. See [AUTONOMOUS_SESSION_RUNTIME_ACCEPTANCE_2026-12-07.md](AUTONOMOUS_SESSION_RUNTIME_ACCEPTANCE_2026-12-07.md).

---

## 1. What already existed and was reused

No second scheduler, lifecycle owner, risk engine, strategy engine, execution engine or ledger was introduced.

| Existing component | Reused as |
|---|---|
| `SessionOrchestrator` (`autonomy/orchestrator.py`) | The only calendar/session lifecycle state machine and the only scheduler-facing tick. It owns classification, premarket, activation, supervision, close, reconciliation and next-session rollover. |
| `Campaign` (`autonomy/campaign.py`) | The host's composition root. It owns one store/runtime/pipeline per MIC and supplies the orchestrator hooks. |
| `HostService` / `HostPipeline` | The authoritative host loop and the per-exchange service bridge. `HostService.run` already polls; it now receives real premarket work through the same `SessionOrchestrator`. |
| `NovaMarketService` (`service.py`) | The one service owning market data, portfolios, strategies, risk and paper execution. Premarket methods were added as narrow entry points over its existing engines. |
| `NovaMarketMarketDataEngine.run_ingestion()` (NM-02) | The only provider path, including priority, rate limits, retries, circuit breakers, fixture detection and source timestamps. |
| `evaluate_c7_readiness` / `_stage_report` | The fail-closed prerequisite evaluator. Premarket uses the `PREMARKET` stage, not a fabricated pass. |
| `StrategyEngine.run()` (NM-09) and `RiskEngine.assess()` (NM-08) | The only signal, conflict, proposal and risk path. |
| Verified NSE/BSE calendar (`marketdata/calendar.py`, `autonomy/market_status.py`) | The only trading-day/session authority. Weekday and local time are not substitutes. |
| `Service.tsx` | The existing exchange/lease/authorization/pipeline surface; the new preparation card was added inside it. |

The host remains the only process holding runtime authority. Premarket does **not** start the application's `_runtime_loop`, create an asyncio task, acquire a lease, or open an order path.

---

## 2. Implementation

### 2.1 Files added

| File | Purpose |
|---|---|
| `src/novacontrol/novamarket/autonomy/preparation.py` | `PreparationVerdict` / `PreparationReport` and the deterministic mapping from market state, C7 readiness, refresh evidence and proposal evidence to the six operator statuses. |
| `src/novacontrol/novamarket/host/supervisor.py` | Read-only host status extraction for per-exchange `preparation` and the earliest `next_session`. (This file was absent on the branch and is now present with the host status behavior.) |
| `tests/test_novamarket_autonomous_preparation.py` | Fourteen focused tests: verdicts, real weekend/Christmas closure, uncovered-calendar block, retry/idempotency, restart, actual durable re-claim, fixture routing, missing strategy, host status and action-claim concurrency. |
| `docs/AUTONOMOUS_OPEN_SESSION_ORCHESTRATION_REPORT.md` | This report. |

### 2.2 Files changed

| File | Change |
|---|---|
| `src/novacontrol/novamarket/service.py` | Added `prepare_premarket()`, `premarket_refresh()` and `premarket_evaluate()`; `prepare_hosted()` now enables a service that is only `READY` instead of refusing it. Added `reason_code` to rejected opportunities. |
| `src/novacontrol/novamarket/autonomy/campaign.py` | Added the premarket hook, lazy per-MIC `HostPipeline` reuse, durable per-day claims with a five-minute retry, and optional transport injection for isolated provider simulations. The same pipeline is reused at activation. |
| `src/novacontrol/novamarket/autonomy/orchestrator.py` | Retryable premarket outcomes set `retry_premarket` with `retry_at`; non-retryable failures remain `operator_review`. Premarket action detail carries the top-level `preparation` evidence. |
| `src/novacontrol/novamarket/autonomy/store.py` | Added the atomic `claim_session_action()` re-claim of a stale failed/running action. `record_session_action()` remains insert-only. |
| `src/novacontrol/novamarket/autonomy/market_status.py` | `next_session_open` on the OPEN path now points to the next session, not the current open. |
| `src/novacontrol/novamarket/host/pipeline.py` | Added `prepare_premarket()`, `premarket_refresh()` and `premarket_evaluate()` over the one service. |
| `src/novacontrol/novamarket/host/supervisor.py` | Exchange rows expose `preparation`; the top-level payload exposes `next_session`. |
| `src/novacontrol/novamarket/strategies/engine.py` | `run()` returns an additive `evaluated` list of every signal, including HOLD/NO_SIGNAL, so rejected opportunities can be reported without changing execution behavior. |
| `web/src/pages/Service.tsx` | “Next session” metric and the “Autonomous preparation” card: verdict, automated badge, blockers/warnings, readiness counts, refresh counts, source/ingestion timestamps, strategy/proposal counts, awaiting review and preparation order count. |

No route was added or removed. `docs/API.md` therefore stays in sync; the status payload gained fields, not endpoints.

---

## 3. Session lifecycle and scheduling

The host poll (`HostConfig.interval_seconds`, default 15 s) gives each exchange one idempotent `SessionOrchestrator.tick`. The orchestrator reads the verified calendar each time; it does not assume that a weekday is a trading day.

| Moment (IST) | Orchestrator behavior |
|---|---|
| Before 09:00 on a scheduled day | `SCHEDULED_SESSION`; no premarket work. |
| 09:00 | `PRE_OPEN`; premarket runs: classify, refresh, readiness, conditional proposal preparation. |
| 09:30 (activation target) | `OPEN`; the existing authorization, runtime and market-open gates run. No activation before the target. |
| Continuous session | `_supervise` re-verifies authorization and lease, then calls the existing monitoring/decision/execution pipeline at its configured cadence (minimum 900 s). |
| 15:30 | `CLOSED`; stop runtime, reconcile, record the session summary. |
| After 18:00 | Bounded official end-of-day import for the completed session, using the existing validated import path. |
| Next scheduled day | A new trading date starts a fresh premarket cycle; passed actions from prior dates are never reused. |
| Weekend/holiday | `NON_TRADING_DAY`, lifecycle `non_trading`, next action points at the next session. |
| Calendar unavailable/stale/unverified | `BLOCKED` / `operator_review`; no trading-dependent action. |
| Emergency closure / temporary halt | Existing stop/close or blocked path; no order is submitted by preparation. |

The recommended **09:20–15:10 IST operating window** remains an operational recommendation for a human reviewing a paper order. It is not the exchange's actual session boundary. The activation target is **09:30**, and the implementation never redefines the exchange's 09:15–15:30 continuous session.

Premarket is persisted before activation. `premarket_ready` is part of the durable session state, and the latest `MIC:date:premarket` action carries the full report. A restart reuses that evidence; it does not repeat a passed refresh or proposal step.

### 3.1 Verdicts

| Verdict | Meaning | Activation |
|---|---|---|
| `READY` | All mandatory premarket prerequisites passed; data and proposals prepared. | Allowed |
| `READY_WITH_WARNINGS` | Mandatory checks passed, but a documented warning, skipped instrument, unavailable non-requested data or partial proposal result exists. | Allowed, with the warning preserved |
| `MARKET_CLOSED` | Weekend, holiday, closed/emergency-closed/halted session. | Refused |
| `WAITING_FOR_DATA` | Data-family failure (quote/bar freshness/coverage/provider) or a refresh that is failed/running/backing off. | Refused; retryable |
| `BLOCKED` | Structural failure: unverified calendar, portfolio/strategy/risk/configuration, no active strategy, or missing readiness evidence. | Refused; operator review |
| `FAILED` | Exception, proposal failure, or preparation attempted an order submission. | Refused; retry/operator review |

A warning is never converted into a pass. The report includes the unmet condition names and reasons. The UI labels the card **automated** and states that it is not operator approval.

---

## 4. Market-data refresh

`NovaMarketService.premarket_refresh()` selects the enabled ingestion universe plus held instruments for the requested MIC, or an explicit instrument list, and calls the existing `ingest_market_data()` once. The engine owns provider selection, rate limits, retries, circuit breakers and duplicate handling.

Observed properties:

- **Fixture exclusion before routing.** `XNSE:ACCEPT` was reported `fixture=true`, `status=skipped`, `usable=false`; the fake transport recorded no ACCEPT URL. `XNSE:RELIANCE` routed to `RELIANCE.NS` and returned `available=1`.
- **No fabricated observation.** A failed provider result is `unavailable`, not a usable quote. If an older usable observation exists while the current refresh failed, it is marked `stale` rather than promoted to live.
- **Separate timestamps.** Each row exposes `source_observed_at` (the provider's observation), `ingested_at` (when the stored record was retrieved), and `refresh_retrieved_at` (the refresh report's retrieval timestamp). The report also provides a `source_timestamps` list.
- **No unsupported provider.** Only provider IDs already configured/enabled by the service are used; no paid or new service was enabled.
- **No live refresh in this work.** All refresh tests used temporary databases and a fake HTTP transport. The active API on 8035 was not called.

The refresh result is one of `completed`, `partial`, `skipped`, `no_instruments` or `failed`. A failed/running/backing-off refresh is `WAITING_FOR_DATA`; all-fixture skips do not invent data.

---

## 5. Paper-trading preparation and idempotency

`premarket_evaluate()` asks the existing NM-09 engine to run active strategies for each active portfolio. It returns the evaluated signals, proposals, per-portfolio status and rejected opportunities. It never calls `forward()`, `ExecutionEngine.submit()`, `PortfolioEngine.apply()`, `record_fill()` or any wallet/ledger mutation.

- **Deterministic proposal identity.** Proposal IDs derive from the signal ID, action and amount in the existing strategy engine; a repeated run replays the stored proposal rather than creating another.
- **Durable step identity.** `Campaign._premarket_step` uses `MIC:trading_date:premarket_refresh` and `MIC:trading_date:premarket_proposals`. A passed/skipped step is cached for that date.
- **Retry safety.** A failed or stale-running claim is re-claimed only through `AutonomyStore.claim_session_action()`, a single conditional `UPDATE` guarded by outcome and `occurred_at < retry_before`. Two callers cannot both claim it.
- **Bounded retry.** Retryable orchestration outcomes set `retry_premarket` five minutes ahead; the durable step uses the same five-minute backoff. A structural failure remains `operator_review`.
- **Rejected reason codes.** Rejected/HOLD/NO_SIGNAL opportunities carry `HOLD_SIGNAL`, `NO_SIGNAL`, `DATA_NOT_MEASURED`, `TIMEFRAME_REJECTED` or `TIMEFRAME_UNAVAILABLE`, with the original explanation.
- **No authorization substitution.** Preparation creates no approval, reuses no prior approval, and cannot approve Core retention, wallet consolidation, order submission/cancellation or fund movement.

The observed preparation result on every path sets `orders_submitted: 0`, `automated: true` and `operator_approval: false`.

---

## 6. Authorization boundary

Automation is limited to calendar classification, data freshness checks, authorized data refreshes, deterministic evaluation, evidence recording and proposal preparation.

It does **not**:

- create, forge or infer operator approval;
- approve Core retention or wallet consolidation;
- submit, execute or cancel an order;
- transfer funds or change wallet balances/portfolio capital;
- modify an approval file to bypass a gate;
- treat an unrelated prior approval as blanket authorization;
- weaken NM-08, NM-10 or readiness controls.

Activation still requires the existing recurring server-side authorization, a valid runtime lease and the existing market-open readiness. When authorization is missing or refused, the session is prepared and then waits; all unrelated monitoring and preparation continues.

---

## 7. Monitoring and reconciliation

Once activated, the existing `_runtime_tick` path runs monitoring → decision → paper execution → exits → outcome recording at the configured cadence. The orchestrator records each cycle's status, lease/authorization result, monitoring cycle ID, decision state and execution counts. A refusal is not reported as a completed cycle.

At close, the orchestrator stops the runtime, calls the existing reconciliation, and records the session summary. Reconciliation reports counts and mismatches; it never mutates money to make a check pass. The 18:00 IST end-of-day ingest is bounded and records a deferred/not-applicable result honestly.

A restart during an active session re-reads the persisted lifecycle. A prepared session can be activated if the authorization and lease are still valid; an active session resumes supervision; a closed session performs reconciliation; a passed premarket action is not replayed.

---

## 8. Dashboard and operator visibility

`Service.tsx` now shows:

- **Next session** — the earliest future market open from the host status, not the current open.
- **Autonomous preparation** per exchange — verdict, warning/blocker reasons, readiness pass/warn/block counts, refresh requested/available/skipped/fixture counts, source and ingestion timestamps, strategies evaluated, proposals, awaiting review, retry state and the preparation order count.
- Existing pipeline, lease, authorization and lifecycle sections remain unchanged.

The card says **automated** and **not operator approval**. A failed or waiting preparation is visually distinct from a ready one. The web bundle was type-checked and built; it was not visually inspected in a browser in this work.

---

## 9. Verification

### 9.1 Focused suite

```bash
cd novamarket
PYTHONPATH=src python -m pytest tests/test_novamarket_autonomous_preparation.py -q
```

**14 passed in 11.57 s, exit 0.**

Covered: READY/READY_WITH_WARNINGS, unverified calendar, real weekend/Christmas closure, uncovered-calendar block, data vs structural failure, exception retry, persisted premarket/no replay across a restart, actual failed-refresh retry after backoff, host status + next session, missing strategy, atomic stale-claim, fixture exclusion and normal Yahoo routing.

### 9.2 Existing regression suites

| Command scope | Result |
|---|---|
| `test_autonomy_orchestrator.py test_c7_readiness.py test_novamarket_host_pipeline.py test_novamarket_strategies.py` | **155 passed**, 19 warnings, 31.25 s, exit 0 |
| `test_novamarket_marketdata.py test_novamarket_autonomy.py test_novamarket_scheduler.py test_novamarket_host.py test_novamarket.py` | **230 passed, 2 skipped, 60 subtests passed**, 181 warnings, 142.05 s, exit 0 |
| `test_novamarket_portfolio.py test_novamarket_risk.py test_novamarket_execution.py test_novamarket_wallet.py test_novamarket_daily_bar_completeness.py` | **225 passed, 22 subtests passed**, 109 warnings, 164.14 s, exit 0 |

The two skips are the existing optional-extras skips in the market-data/autonomy scope; they are not failures and were not suppressed by this work.

### 9.3 Static checks

- `mypy` on `preparation.py`, `campaign.py`, `orchestrator.py`, `store.py`, `market_status.py`, `pipeline.py`, `supervisor.py`, `strategies/engine.py`: **Success, 8 source files**.
- `mypy` on `service.py`: **Success, 1 source file**.
- `npm run build` (`tsc -b && vite build`): **passed**; 1,817 modules transformed, 1,480.82 kB JS (existing chunk-size warning only).
- No route change; `python scripts/generate_api_reference.py --check` passed in sync at **956 routes**.

### 9.4 Controlled end-to-end simulation

`tmp/autonomous_session_simulation.py` drives the real `SessionOrchestrator`, the real `classify_market` calendar and the real `PreparationReport` through a controlled clock. Provider/runtime/monitor/reconcile hooks are deterministic fakes; no network, lease, order, wallet or ledger is involved.

Observed:

| At (IST) | State | Lifecycle | Actions |
|---|---|---|---|
| 2026-11-30 09:00 | `PRE_OPEN` | `prepared` | `premarket`, `prepare` |
| 2026-11-30 09:21 | `OPEN` | `prepared` | `activate` |
| 2026-11-30 09:30 | `OPEN` | `active` | `market_open`, `activate` |
| 2026-11-30 10:00 | `OPEN` | `active` | `cycle` |
| 2026-11-30 15:31 | `CLOSED` | `reconciled` | `close`, `reconcile`, `ingest_daily` |
| 2026-12-01 09:00 | `PRE_OPEN` | `prepared` | `premarket`, `prepare` |

Counts: premarket **2**, start **1**, cycle **1**, stop **1**, reconcile **1**, ingest **1**. Premarket verdict **READY**, preparation orders **0**, reconciliation **passed** with orders/fills/positions/wallets/ledger entries **0**, and no wallet or ledger mutation. Output: `tmp/autonomous_session_simulation.json`.

### 9.5 Isolated service smoke

`tmp/premarket_smoke.py` used a temporary SQLite store and a fake transport:

- requested **2**, available **1**, unavailable **0**, skipped **1**, fixtures **1**;
- `XNSE:RELIANCE` `ok` / usable; `XNSE:ACCEPT` `skipped` / fixture, not usable;
- transport URLs were only `.../RELIANCE.NS` (quote + bars); no ACCEPT request;
- `premarket_evaluate` returned `blocked` / “no active strategy is configured”, orders **0**.

`tmp/close_smoke.py` confirmed `close_hosted()` releases the SQLite file on Windows (`unlinked`).

---

## 10. Runtime verification performed or intentionally deferred

**Performed:** isolated stores, fake HTTP transport, controlled session clock, full orchestrator lifecycle simulation, targeted/regression tests, mypy, web build. API 8035 was inspected only as running state and was not restarted or called for refresh.

**Intentionally deferred:**

- No live provider refresh, no activation, no order, no cancellation, no approval, no wallet/capital/ledger mutation.
- No live browser acceptance session. Monday 2026-12-07 remains open for an authorized operator run.
- No full real-store market-day campaign test. Such a test would require an open session/provider and could write market data; the controlled composition plus the real service refresh test covers the two halves without touching the active runtime.
- The Service page was not visually inspected in a browser; only `tsc`/Vite build passed.

---

## 11. Remaining blockers and limitations

1. **Operator authorization is still a real gate.** The system prepares and waits; it does not create the recurring authorization or a per-order approval.
2. **Live paper acceptance has not run.** The lifecycle is demonstrated with a controlled clock and controlled hooks, not a real NSE/BSE session.
3. **Headless service settings.** The host has no application `StateStore`; market-data/notification settings use the service's validated defaults. Monitoring, strategy, risk and portfolio configuration are read from each exchange's store. Review this before running the headless host with non-default provider settings.
4. **No continuous intraday stream.** Premarket is a bounded refresh; the market-open stage takes its own quote probe. The existing monitoring cycle handles subsequent cadence.
5. **Calendar coverage is finite.** The packaged 2026 NSE/BSE calendar is authoritative for covered dates. An uncovered/unverified date fails closed; it does not fall back to weekday logic.
6. **Partial proposal preparation.** A portfolio-level evaluation failure is preserved as a warning/error in the preparation payload; it is not silently treated as a proposal. The operator must inspect the evidence.
7. **BSE store configuration.** `HostPipeline.prepare` refuses a store whose monitoring configuration names a different MIC. A new store defaults to XNSE and must be configured for XBOM before a BSE host can prepare it.
8. **No route/API changes.** The existing API payload is extended; clients that ignore unknown fields remain compatible.
9. **Full-repository lint baseline.** The repository has pre-existing Ruff findings; the targeted mypy and build checks for this change are clean.

---

## 12. Next trading day — expected behavior

For Monday **2026-12-07** (calendar: scheduled NSE/BSE trading day):

1. The host poll at/after **09:00 IST** classifies `PRE_OPEN`, refreshes the configured universe through NM-02, evaluates C7 readiness and prepares proposals only if readiness permits.
2. The Service page shows the automated verdict and evidence. `XNSE:ACCEPT` remains skipped as a fixture; `XNSE:RELIANCE` uses its Yahoo mapping.
3. At **09:30 IST** the existing activation path checks the recurring authorization, lease and market-open observation. Without them it stays prepared and does not trade.
4. During the session, the existing monitoring/decision/paper-execution path runs at its configured cadence. Preparation itself never submits or cancels an order.
5. At **15:30 IST** the runtime stops and reconciliation runs. After **18:00 IST** the bounded official end-of-day import is attempted; a not-yet-published file is reported as deferred.
6. The next session is scheduled automatically from the verified calendar; no daily manual preflight, refresh or readiness command is required for routine operation.

The manual `scripts/open_session_preflight.py` remains a fallback and independent diagnostic, not the daily trigger.

---

## 13. Completion statement

The implementation now autonomously detects an upcoming session, prepares data and readiness, evaluates eligible strategies, prepares proposals, monitors and reconciles an authorized session, recovers from restarts and retries, and exposes its state in the existing UI — without a second scheduler and without crossing the authorization boundary.

It does **not** claim a live trading session, an order, an approval, a wallet/capital change or a full-suite run that was not performed. The next step is an operator-authorized paper acceptance session against the active host, using the existing approval workflow.

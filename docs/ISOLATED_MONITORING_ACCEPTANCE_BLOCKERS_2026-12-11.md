# Isolated Monitoring Acceptance — Blocker Register — 2026-12-11

## Register rules

- A blocker is observed in current code, process state or stores.
- Severity: **High** can permit an unsafe action or prevent meaningful acceptance;
  **Medium** can mislead the operator or leave a required check unproven;
  **Low** is a checklist or reporting trap.
- This register does not authorize a fix, a restart, an ingestion or a grant.
- All live evidence is from 2026-12-11, about 17:20–17:35 UTC.

## Summary

| ID | Severity | Blocker | Status |
| --- | --- | --- | --- |
| IMA-01 | High | `runtime_actions=false` also blocks monitoring start and cycle | Open, code change required |
| IMA-02 | High | `runtime_actions=false` does not disable official ingestion | Open, code change or time-box required |
| IMA-03 | High | nvm-final runs autonomous with a valid lease and zero grants | Open, operator review |
| IMA-04 | Medium | XBOM has no 2026-12-10 daily bar; a 2026-12-11 import masks the gap | Open, data decision |
| IMA-05 | Medium | Market is closed and no safe-window approval exists | Open, operator approval |
| IMA-06 | Medium | Host has no HTTP listener; UI 5175 is not host identity | Open, isolated UI required |
| IMA-07 | Medium | Host does not start the PM scheduler; host-only acceptance cannot verify PM/PI-21 | Open, scope decision |
| IMA-08 | Low | `PRAGMA user_version=1` is not the autonomy schema version | Open, checklist fix |

## IMA-01 — `runtime_actions=false` blocks monitoring

**Severity:** High  
**Status:** Open; code change required.

**Evidence**

- `HostConfig.runtime_actions` (`host/config.py`) is passed to
  `Campaign(enable_runtime_actions=...)` by `HostService._service()`
  (`host/supervisor.py`).
- `autonomy/campaign.py::_start_runtime()` refuses every mode, including
  `monitoring`, when `_enable_runtime_actions` is false (around line 551).
- `autonomy/campaign.py::_hooks()` sets `start_monitoring=None` and `cycle=None`
  when the flag is false (around lines 706 and 715).
- `autonomy/orchestrator.py::_activate()` calls the monitoring hook only when it
  exists. Without it, a missing grant returns `awaiting_authorization`.

**Impact**

An isolated host with `runtime_actions=false` cannot demonstrate the
`Lifecycle.MONITORING` path. This defeats the central acceptance goal. Using
`runtime_actions=true` as a workaround does not meet "no execution capability"
at the configuration level; it leaves the autonomous start hook present and
relies on the missing grant and execution gate.

**Owner / action**

- Engineering: add `monitoring_actions` or `acceptance_mode="monitoring_only"`;
  allow `start_monitoring` and the monitoring `cycle` hook without enabling
  autonomous `start`.
- Operator: approve the code change and its tests.
- Do not run the current `runtime_actions=false` config and call the resulting
  blocked state an acceptance failure.

**Closure criteria**

- A host with `runtime_actions=false` and `monitoring_actions=true` starts a
  monitoring runtime.
- At least one monitoring cycle completes.
- The autonomous `start` hook remains unavailable.
- Tests assert monitoring start, no autonomous start and no order.
- The config keys are documented in `HostConfig`.

## IMA-02 — Disabled actions do not disable ingestion

**Severity:** High  
**Status:** Open; code change or a strict time box required.

**Evidence**

- `autonomy/campaign.py::_hooks()` sets
  `ingest=ingest if not self._read_only else None`. The host is not read-only.
- There is no `ingest_actions` or `data_actions` switch in `HostConfig`.
- The existing host, with `runtime_actions=false`, recorded:
  - XNSE `ingest_official` passed at 2026-12-11T17:16:45Z.
  - XBOM `ingest_official` passed at 2026-12-11T17:18:25Z.
  - XNSE and XBOM inserted the 2026-12-11 bhavcopy daily bar.
- These actions were not triggered by this audit.

**Impact**

A monitoring-only acceptance could import official market data or run a catch-up
even though runtime actions are disabled. That violates the stated restriction
and changes the isolated store, invalidating a "no market data modified"
post-check. The existing host already proves this risk.

**Owner / action**

- Engineering: add `ingest_actions=false` (or a read-only data mode) and ensure
  the ingest hook is absent. Keep premarket refresh/proposal behavior explicit.
- Operator: if no code change is made, approve only a window that ends well
  before 18:00 IST and verify no `ingest_official` action or bar insert.
- Do not use the existing host config as proof that ingestion is disabled.

**Closure criteria**

- Isolated config supports disabling the ingest hook.
- No `ingest_official` action appears during acceptance.
- Isolated store bar count and hashes stay at baseline.
- If the time-box only is used, the host is stopped before 18:00 IST and the
  absence of `ingest_official` is recorded.

## IMA-03 — nvm-final autonomous shell with zero grants

**Severity:** High operational risk; no confirmed execution bypass.  
**Status:** Open; separate operator remediation.

**Evidence**

- PID 22320, app data `.runtime/nvm-final/data`, listener 8035.
- `autonomy_runtime`: `mode=autonomous`, `runtime_state=running`, valid lease
  owner `nvmkt-autonomy-331154f0b4da`; heartbeat and expiry current at 17:31Z.
- `autonomy_authorization`: 0 rows.
- `autonomy_execution_intents`: 0 rows.
- One historical order `ord_46536bb02776c7dc7d460017`, created 2026-11-20,
  status `filled`; it predates the current process.
- `autonomy_config`: `auto_start=1`, `auto_start_mode=autonomous`.
- Control journal: `start` from `disabled` to `autonomous` at 05:22:21Z, reason
  `application start`; lease recoveries at 10:54:06Z and 17:16:37Z.
- `NovaMarketService` defaults `autonomy_authorization` to `None`; the only
  non-test callback attachment is `HostPipeline.set_authorization()`.
  `create_app(data_dir=...)` does not attach one.
- `AutonomyPaperExecution._gate()` reaches `_authorization_allowed()` with
  `None` and raises `AUTHORIZATION_UNAVAILABLE`; `maybe_run()` returns
  `skipped`.
- The API contract reports `orders_possible=true` for the paper runtime.

**Impact**

The app is a live autonomous shell with a valid lease and no grant. The
execution gate fails closed, so there is no confirmed order path. The mode and
capability fields can still mislead an operator into treating the app as
authorized. The internal lease watchdog keeps the shell alive after stalls.

**Owner / action**

- Operator: decide whether to stop/restart the app in monitoring mode, or keep
  it and accept the visibility risk.
- Engineering: attach the exact-scope callback or make autonomous mode with no
  callback report degraded/blocked. Do not use the nvm-final store as acceptance
  evidence.
- Do not exercise the gate or change the runtime during this audit.

**Closure criteria**

- Either the app runs in `monitoring` with no grant, or it runs in `autonomous`
  with an attached exact-scope callback.
- Status reports missing execution authorization distinctly from runtime mode.
- Zero new orders or execution intents after the change.
- Operator accepts the result in writing.

## IMA-04 — XBOM missing 2026-12-10 daily bar

**Severity:** Medium  
**Status:** Open; data or scope decision.

**Evidence**

- XBOM premarket retry at 2026-12-11T05:48:41Z failed with
  `daily_bar_completeness.XBOM: failed: the newest stored daily bar is not the
  exchange's last completed session`.
- At that time the last completed session was 2026-12-10; the XBOM series ended
  at 2026-12-09.
- Current XBOM daily bars: 2026-12-08 (1), 2026-12-09 (2; Yahoo and BSE,
  duplicate-session warning), 2026-12-10 (0), 2026-12-11 (1, BSE bhavcopy
  inserted by the existing host at 17:18Z).
- The readiness check compares the newest session, not every session. The
  2026-12-11 import can make the next check pass while the 2026-12-10 hole stays.
- XNSE has 2026-12-10 and 2026-12-11 daily bars.

**Impact**

XBOM analysis has a missing session. A newer import can hide it. XNSE monitoring
acceptance is independent and can proceed; XBOM acceptance cannot claim a
complete series.

**Owner / action**

- Operator: approve an official BSE bhavcopy import for 2026-12-10, or accept
  XNSE-only acceptance and defer XBOM.
- Engineering: consider checking every expected session, not only the newest.
- Do not import data or replay a schedule in this audit.

**Closure criteria**

- XBOM has the official 2026-12-10 bar and all expected sessions.
- Readiness passes for the actual session, not only the newest bar.
- If XNSE-only is chosen, the operator signs that XBOM is out of scope.

## IMA-05 — No safe window; market closed

**Severity:** Medium  
**Status:** Open; operator approval.

**Evidence**

- Audit time is about 17:30 UTC (23:00 IST); the market is closed.
- The host's next operation is 2026-12-14T03:45:00Z (09:15 IST).
- No written operator safe-window approval exists.
- The existing host and nvm-final app are both live and must not be stopped by
  this work.

**Impact**

The `Lifecycle.MONITORING` path starts only in the exchange's open phase after
readiness. A run now cannot demonstrate the lifecycle. Starting outside an
approved window would violate the operator boundary.

**Owner / action**

- Operator: approve 2026-12-14 09:15–15:15 IST, with a stop before 18:00 IST.
- Verify the calendar and provider state immediately before the run.
- Do not start a host before approval.

**Closure criteria**

- Written approval names the date, start, stop, processes, ports and stores.
- The host starts only inside the approved window.

## IMA-06 — Host has no HTTP listener; UI 5175 is not host identity

**Severity:** Medium  
**Status:** Open; isolated UI required.

**Evidence**

- PID 21804 has no listening socket.
- Port 8035 is PID 22320 (nvm-final).
- PID 32188 owns 5175; its API origin was not changed or verified.
- `/health` on 8035 reports the nvm-final instance, not the host.
- The host status is exposed by the separate app via
  `NOVACONTROL_SERVICE_CONFIG`.

**Impact**

A screenshot or health check against 8035/5175 can accidentally show the
nvm-final runtime and be presented as host monitoring evidence. This is a
process-identity error.

**Owner / action**

- Operator/engineering: start the isolated app on 8036 and UI on 5176 with
  `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8036`.
- Verify the isolated instance ID and `service_id` before screenshots.
- Do not use `/health` on 8035 as host evidence.

**Closure criteria**

- `/health` on 8036 maps to the isolated app.
- `/market/service/status` maps to the isolated host service ID.
- Screenshots show the isolated identity.
- The original 8035/5175 pair stays unchanged.

## IMA-07 — Host does not start the PM scheduler

**Severity:** Medium  
**Status:** Open; scope decision.

**Evidence**

- `service.py::prepare_hosted()` explicitly opens components without starting
  the app runtime or scheduler.
- `HostPipeline.prepare()` calls `prepare_hosted()`, not `start_runtime()`.
- `pm_scheduler_lease` and `pm_cycles` exist in
  `.runtime/nvm-final/data/novamarket_portfolio_management.sqlite3`, not in the
  host XNSE/XBOM stores.
- The existing PM lease is `pm-scheduler-22320-...`, owned by the app PID.

**Impact**

A host-only isolated acceptance cannot verify PM scheduler lease acquisition or
PI-21 cycle persistence. The app can, but that is separate app evidence and
uses a separate store. The acceptance report must not merge the two.

**Owner / action**

- Operator: accept app-side PM/PI-21 evidence, or require a host-owned scheduler
  (code change).
- Engineering: document the ownership split and keep the host and app stores
  separate.
- Do not copy the nvm-final PM database into the host store.

**Closure criteria**

- The acceptance report names the process and store for the PM lease.
- The app lease owner is the isolated app PID; expiry is valid.
- PI-21 payload shows no financial mutation and no order submission.
- If host-only is required, a host-owned scheduler exists and is tested.

## IMA-08 — Schema checklist uses the wrong version field

**Severity:** Low  
**Status:** Open; checklist fix.

**Evidence**

- Host XNSE/XBOM `PRAGMA user_version` is `1`.
- The autonomy schema is `autonomy_meta.schema_version=7`.
- `activation_mode` is present in `autonomy_session_state`.

**Impact**

An operator or script can falsely fail schema compatibility by checking
`PRAGMA user_version`, or falsely pass another schema check. This can block or
weaken acceptance.

**Owner / action**

- Engineering: use `autonomy_meta.schema_version` and the `activation_mode`
  column in the checklist.
- Do not migrate or modify live stores to change `PRAGMA user_version`.

**Closure criteria**

- Checklist reads `autonomy_meta` and the column.
- Host and isolated copies both report schema 7.
- No store migration is run for acceptance.

## Non-blockers and distinctions

- The nvm-final `lease watchdog recovery` is an internal same-owner lease keeper.
  It requires the same owner and token and cannot steal a foreign lease. It is
  not the external host watchdog proposed earlier.
- `orders_possible=true` is a contract capability flag, not live authorization.
- The host and nvm-final use separate stores and locks. There is no lock or
  database collision.
- XNSE monitoring can be tested without XBOM.
- Host XNSE and XBOM are both schema 7 with `activation_mode`.
- Zero authorization rows are not proof of safe execution; they are the input
  that makes the gate fail closed.

## Required operator decisions

1. Approve the monitoring-only and ingest-disable code change, or accept the
   `runtime_actions=true` residual-risk fallback in writing.
2. Approve the safe window for 2026-12-14 09:15–15:15 IST, with a stop before
   18:00 IST.
3. Approve isolated copies and the 8036/5176 process pair.
4. Decide whether to remediate nvm-final before acceptance.
5. Decide whether to import the official XBOM 2026-12-10 data or run XNSE-only.
6. Confirm that no authorization, order, official import, replay or stop of the
   existing processes is approved as part of this acceptance.

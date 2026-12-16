# Isolated Monitoring Acceptance Preparation — 2026-12-11

## Verdict

**BLOCKED for live acceptance.** Read-only preparation is complete.

The isolated port, stores and lock are technically possible. The current code
cannot start a monitoring lifecycle with `runtime_actions=false`. Also,
`runtime_actions=false` does not disable official-data ingestion. Both points
must be resolved before an acceptance run can meet the stated safety rules.

No live host, API or UI process was started, stopped or reconfigured by this
audit. No authorization, order, fill, position, wallet, ledger or capital record
was created or changed by this audit.

## Baseline

| Item | Observed |
| --- | --- |
| Audit time | 2026-12-11, about 17:20–17:35 UTC |
| HEAD | `f7423795e7218d30f084dace8175f4fb233e62c4` |
| Dirty worktree before this task | 207 entries |
| Host autonomy schema | `autonomy_meta.schema_version=7`; `activation_mode` present |
| Host XNSE / XBOM authorizations | 0 / 0 |
| Host XNSE / XBOM orders, fills, positions | 0, 0, 0 for each |
| Host ledger / wallets / capital | 4 / 3 / 1 for each |
| Host PID 21804 | running; heartbeat 17:25:42Z |
| nvm-final PID 22320 | running; listener on 8035 |
| UI PID 32188 | listener on 5175 |
| Ports 8036, 8037, 8038, 5176 | no listener |

SQLite `PRAGMA user_version` is `1`; that is not the autonomy schema. Check
`autonomy_meta.schema_version`.

## 1. Process identity and port ownership

| PID | Role | Parent | Start (UTC) |
| --- | --- | --- | --- |
| 21804 | host worker | 38188 | 2026-12-11T05:27:48.696Z |
| 38188 | venv launcher for 21804 | 14716 | 2026-12-11T05:27:48.680Z |
| 22320 | nvm-final app | 16044 | 2026-12-11T05:21:26.873Z |
| 16044 | venv launcher for 22320 | 13256 | 2026-12-11T05:21:26.855Z |

Commands:

- Host: `...\.venv\Scripts\python.exe -m novacontrol.novamarket.host run --config tmp/autonomy_core_remediation_2026-12-10/service_acceptance_safe.json`
- nvm-final: `...\.venv\Scripts\python.exe .runtime/nvm-final/launcher.py`

Working directories are not exposed by `Win32_Process`. Host working directory
is the configured `novamarket` root because `spawn_service()` passes
`cwd=str(config.root)`. nvm-final working directory is the `novamarket` root
because its command uses the relative launcher path. These are inferred from
the commands and spawn code, not from a direct OS current-directory query.

Host:

| Setting | Value |
| --- | --- |
| Config | `tmp/autonomy_core_remediation_2026-12-10/service_acceptance_safe.json` |
| Data directory | `data/service` |
| Stores | `data/service/xnse/novamarket.sqlite3`, `data/service/xbom/novamarket.sqlite3` |
| Lock | `data/service/service.lock` (OS-held, 10 bytes) |
| `runtime_actions` | `false` |
| HTTP listener | none |

The lock file text is unreadable while the byte range is locked. The persisted
state records PID 21804 and `service_id=svc_21804_1796966872`, with a current
heartbeat. No other host process was identified. The lock is owned by PID 21804.

nvm-final:

| Setting | Value |
| --- | --- |
| Launcher | `.runtime/nvm-final/launcher.py` |
| Data | `.runtime/nvm-final/data` |
| Main store | `novamarket.sqlite3` |
| PM store | `novamarket_portfolio_management.sqlite3` |
| Listener | `127.0.0.1:8035` |
| Host lock | none |

`netstat` shows `127.0.0.1:8035 LISTENING 22320`. PID 21804 has no listener.
`/health` on 8035 is therefore not host evidence.

The two processes coexist without store or lock collision. They use different
data directories and different locks. Only the app owns 8035. This is technical
coexistence, not a claim that the combined runtime is operationally safe.

## 2. Proposed isolated monitoring configuration

### 2.1 Hard conflict: `runtime_actions=false` blocks monitoring

`HostConfig.runtime_actions` is passed to `Campaign(enable_runtime_actions=...)`
in `host/supervisor.py` (`_service`).

In `autonomy/campaign.py`:

- `_start_runtime()` refuses every mode, including `monitoring`, when
  `_enable_runtime_actions` is false (around line 551).
- `_hooks()` sets `start_monitoring=None` and `cycle=None` when the flag is false
  (around lines 706 and 715).

In `autonomy/orchestrator.py`, `_activate()` calls the monitoring hook only when
it exists. Without it, a missing grant returns `awaiting_authorization`.

So an isolated host with `runtime_actions=false` will not start monitoring and
will not run a monitoring cycle. A different port or copied store does not fix
this. It is a code-level configuration conflict.

### 2.2 Second conflict: disabled actions do not disable ingestion

`Campaign._hooks()` sets `ingest=ingest if not self._read_only else None`. The
host is not read-only. Therefore `runtime_actions=false` leaves scheduled
ingestion enabled. Premarket refresh and proposal preparation also stay enabled.

The existing host demonstrated this during the audit:

- XNSE `ingest_official` passed at 17:16:45Z.
- XBOM `ingest_official` passed at 17:18:25Z.
- Both inserted the 2026-12-11 bhavcopy daily bar.

This audit did not trigger them. They show that `runtime_actions=false` is not a
general "no data changes" switch.

### 2.3 Required code change, not made here

A later approved change must separate three capabilities:

| Capability | Monitoring acceptance | Must stay disabled |
| --- | --- | --- |
| Start monitoring and run monitoring/decision cycle | yes | — |
| Start autonomous runtime | no | always |
| Scheduled official ingestion | no | always |
| Premarket refresh/proposals | stored-data only, no official import | unless approved |

Minimal design:

- Add `HostConfig.monitoring_actions` and `HostConfig.ingest_actions`, or one
  `acceptance_mode="monitoring_only"`.
- Pass `enable_monitoring_actions` to `Campaign`.
- Allow `start_monitoring` and the monitoring `cycle` hook when
  `monitoring_actions=true`.
- Keep autonomous `start` gated only by `runtime_actions=true`.
- Gate `ingest` with `ingest_actions`; default false for acceptance.
- Keep `AutonomyPaperExecution._gate()` as the final execution boundary.
- Add tests: monitoring starts; no autonomous start; no ingest action; no order.

`HostConfig.load()` ignores unknown keys. A config with `monitoring_actions`
before this code exists will still fail closed and will still allow ingestion.

### 2.4 Current-code fallback (not recommended)

With current code, `runtime_actions=true` is the only way to start monitoring.
The isolated stores have zero grants, so the execution gate should refuse. This
does not satisfy "no execution capability": the autonomous start hook exists and
safety depends on the missing grant and fail-closed gate. It needs a separate
operator decision.

### 2.5 Target isolated tree

```text
novamarket/tmp/isolated_monitoring_acceptance_2026-12-14/
  host.json
  service/                       # service.sqlite3, service.lock, service.log
  stores/xnse/novamarket.sqlite3
  app-data/                      # app store and app PM store
  app/launcher.py
  evidence/
```

Use XNSE only. `HostConfig` accepts one store. This avoids the XBOM data gap and
proves XNSE monitoring independently.

### 2.6 Target host configuration (after the prerequisite code change)

```json
{
  "version": 1,
  "root": "C:\\Users\\NARASIMHA\\OneDrive\\Desktop\\NovaControl\\novamarket",
  "python": "C:\\Users\\NARASIMHA\\OneDrive\\Desktop\\NovaControl\\.venv\\Scripts\\python.exe",
  "stores": {
    "XNSE": "C:\\Users\\NARASIMHA\\OneDrive\\Desktop\\NovaControl\\novamarket\\tmp\\isolated_monitoring_acceptance_2026-12-14\\stores\\xnse\\novamarket.sqlite3"
  },
  "data_dir": "C:\\Users\\NARASIMHA\\OneDrive\\Desktop\\NovaControl\\novamarket\\tmp\\isolated_monitoring_acceptance_2026-12-14\\service",
  "interval_seconds": 15,
  "runtime_actions": false,
  "monitoring_actions": true,
  "ingest_actions": false,
  "task_name": "NovaMarket isolated monitoring acceptance",
  "startup": "logon"
}
```

`monitoring_actions` and `ingest_actions` do not exist today. This file is not
ready to run until the code and tests from 2.3 exist.

### 2.7 Separate HTTP/UI identity

The host is a worker and has no HTTP listener. The status/UI app is separate.
The isolated app must use:

- A new app data directory under the isolated tree.
- `NOVACONTROL_SERVICE_CONFIG` pointing at the isolated `host.json`.
- API port 8036, verified free.
- UI port 5176, verified free.
- `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8036`.
- A local admin token from the existing local-only mechanism. Do not print it.

Disable the app's own autonomy in its copied store (`auto_start=0`, runtime
disabled/stopped). Do not copy nvm-final app data. The existing UI on 5175 must
not be used as host evidence.

## 3. Store copy and schema checks

Use the SQLite backup API, not a filesystem copy. Sources are in WAL mode and
the host may write during the backup.

Future steps:

1. Record baseline counts and SHA-256 values in `evidence/baseline.json`.
2. Open sources with `mode=ro` and `PRAGMA query_only=ON`.
3. Use `sqlite3.Connection.backup()` for each copy.
4. Run `PRAGMA integrity_check`.
5. Verify `autonomy_meta.schema_version=7`, `activation_mode` present,
   `autonomy_authorization=0`, `autonomy_execution_intents=0`, zero orders,
   fills and positions, runtime `disabled/stopped` with no lease.
6. Verify the app copy has `auto_start=0` and no active runtime.

Do not use `PRAGMA user_version` as the schema gate.

## 4. Execution-isolation review

This is a source and test review, not a live gate exercise.

| Requirement | Evidence | Test |
| --- | --- | --- |
| Monitoring starts without authorization | `orchestrator._activate()` calls `start_monitoring` when the grant is absent; `campaign._start_runtime("monitoring")` starts it without reading a grant | `test_missing_authorization_starts_monitoring_without_financial_execution`; `test_the_campaign_can_start_monitoring_without_a_grant` |
| Monitoring lease survives supervision | `_supervise()` stops only an `autonomous` runtime with invalid authorization; monitoring with a valid lease continues | Same orchestrator test; `test_a_monitoring_runtime_is_admitted_for_analysis_but_cannot_execute` |
| Monitoring cannot submit or mutate financial state | `AutonomyPaperExecution._gate()` checks `mode == "autonomous"` before authorization; any other mode raises `RUNTIME_NOT_AUTONOMOUS` | `test_monitoring_mode_cannot_forward`; `test_a_monitoring_runtime_is_admitted_for_analysis_but_cannot_execute` |
| Refusal before authorization lookup | `_gate()` order: closed → mode → lease → authorization; the test asserts the callback is not called | `test_monitoring_mode_cannot_forward` |
| Missing authorization fails closed | `_authorization_allowed()` raises `AUTHORIZATION_UNAVAILABLE` when the callback is `None` | `test_a_missing_authorization_check_fails_closed` |
| Revoked authorization fails closed | Callback false → `AUTHORIZATION_INVALID` | `test_revoked_authorization_cannot_forward`; `test_revoked_grant` |
| Expired authorization fails closed | Campaign callback uses `verify_authorization`; expired returns false | `test_expired_grant` |
| Unreadable authorization fails closed | Callback exception → `AUTHORIZATION_UNAVAILABLE` | `test_an_unreadable_authorization_fails_closed` |
| Exact scope checked before execution | `campaign.authorization()` verifies exchange, configuration fingerprint and portfolios; `_gate()` runs at `_execute_proposal()` entry and before the submit branch | `test_expired_grant`; `test_scope_mismatch_is_a_material_change`; `test_a_revoked_authorization_stops_the_cycle_and_the_runtime` |
| No alternate AT-04 submit route | `_execution.submit()` has one call site (around line 769); `maybe_run()` and `run_cycle()` call `_gate()`; host `cycle()` calls `hosted_tick()` | `test_set_authorization_forwards_to_the_open_service`; `test_a_stopped_or_unleased_runtime_refuses_without_a_cycle` |

Caveats:

- `HostPipeline._runtime_gate()` admits both `monitoring` and `autonomous` for
  analysis. This is not an execution permission; the AT-04 gate still refuses
  monitoring.
- `autonomy_contract()` reports `orders_possible=true` because paper trading is
  implemented. That is a capability flag, not live authorization.
- This review found no alternate path in the inspected files. It is not a formal
  proof over every dynamic route in the repository.

## 5. nvm-final authorization anomaly

At 17:31 UTC:

```text
mode=autonomous
desired_mode=autonomous
runtime_state=running
owner_id=nvmkt-autonomy-331154f0b4da
lease_expires_at=2026-12-11T17:32:10Z
heartbeat_at=2026-12-11T17:31:10Z
last_reason=lease watchdog recovery
autonomy_authorization rows=0
autonomy_execution_intents rows=0
```

There is one historical order, `ord_46536bb02776c7dc7d460017`, created
2026-11-20T09:04:00Z, status `filled`. It predates the current process and gate.

**Why the shell is autonomous.** `autonomy_config` has `auto_start=1` and
`auto_start_mode=autonomous`. `_auto_start_autonomy()` starts the persisted mode
at application start. The control journal records a `start` from `disabled` to
`autonomous` at 05:22:21Z, reason `application start`, actor `system`. Lease
recoveries at 10:54:06Z and 17:16:37Z use the same owner and token.

The lease watchdog is an internal same-owner keeper. It requires the same owner
ID and lease token (`autonomy/store.py`, `recover_lease`), so it cannot steal a
foreign lease. It is not the external host watchdog described earlier.

**Why no authorization is attached.** `NovaMarketService` accepts
`autonomy_authorization` and defaults it to `None` (around line 800). The only
non-test call site that attaches a callback is
`host/pipeline.py::HostPipeline.set_authorization()`. `create_app(data_dir=...)`
does not call `set_autonomy_authorization()`. The nvm-final app keeps `None`.

At execution time, `_gate()` passes the autonomous mode and lease, then
`_authorization_allowed()` raises `AUTHORIZATION_UNAVAILABLE`. `maybe_run()`
returns `skipped/AUTHORIZATION_UNAVAILABLE`; no `submit` is reached.

**Classification:** not a confirmed authorization-control bypass. It is a
**High operational risk and visibility defect**: a live autonomous shell with a
valid lease and no grant; the API contract exposes `orders_possible=true`.
Recommended separate remediation, not performed here:

- Attach an exact-scope callback; or
- Change the persisted start mode to `monitoring`; or
- Stop/restart the app in an approved window and change `auto_start_mode`;
- Report autonomous mode with no callback as degraded/blocked, not healthy.

Do not exercise the gate or change the nvm-final runtime as part of this audit.

## 6. XBOM readiness

The XBOM premarket retry at 2026-12-11T05:48:41Z recorded:

```text
daily_bar_completeness.XBOM: failed: the newest stored daily bar is not the
exchange's last completed session
```

At that time the last completed session was 2026-12-10 and the XBOM daily series
ended at 2026-12-09. `XBOM:RELIANCE` had 2026-12-08 and 2026-12-09 bars, but no
2026-12-10 BSE bhavcopy. XNSE had a 2026-12-10 bar and passed premarket.

During the audit the existing host, not this audit, recorded:

- XNSE `ingest_official` at 17:16:45Z.
- XBOM `ingest_official` at 17:18:25Z.
- XBOM inserted a 2026-12-11T10:00Z BSE bhavcopy for `XBOM:RELIANCE`.

Current XBOM daily bars:

| Session | Rows |
| --- | ---: |
| 2026-12-08 | 1 |
| 2026-12-09 | 2 (Yahoo and BSE; duplicate session warning) |
| 2026-12-10 | **0** |
| 2026-12-11 | 1 |

The newest bar now equals the last completed session for 2026-12-11, so the next
premarket check can pass the "newest equals last completed" test. The
2026-12-10 hole remains. `premarket_ready` is still 0 for 2026-12-11 because no
premarket check ran after 17:18.

This exposes a completeness-check limitation: it compares the newest session,
not every session. A missing older session can be hidden by a newer import.

**Official data needed:** BSE bhavcopy for **2026-12-10** for `XBOM:RELIANCE`
and any other configured instruments. This audit did not import it or replay a
schedule.

**XNSE independence:** yes. A single-store XNSE configuration avoids XBOM. XNSE
premarket passed and has 2026-12-10 and 2026-12-11 daily bars. This does not prove
XBOM monitoring.

## 7. Future operator-approved acceptance procedure

### 7.1 Preconditions

Do not start until all are true:

1. Written safe-window approval. Next verified session is 2026-12-14
   09:15–15:15 IST (host `next_operation=2026-12-14T03:45:00Z`). Stop before the
   18:00 IST ingestion window. Verify the calendar immediately before the run.
2. Approval for the code change in 2.3, or explicit acceptance of the
   `runtime_actions=true` residual-risk fallback. The fallback does not meet the
   full safety statement.
3. Approval to create isolated copies and start an isolated host, API and UI on
   8036 and 5176.
4. No approval to create or grant authorization. The isolated stores stay at
   zero grants.
5. No approval to import official data, replay a schedule, or stop the existing
   host or nvm-final app.
6. Separate approval for nvm-final remediation, if wanted before acceptance.

### 7.2 Baseline

1. Record HEAD and dirty-entry count.
2. Record PIDs 21804, 22320 and UI PID; confirm unchanged.
3. Record `netstat` for 8035, 8036, 5176.
4. Record host lock size and state.
5. Read-only count orders, fills, positions, authorizations, ledger, wallets,
   capital, monitoring cycles and PM cycles.
6. Record latest XNSE daily bars and the XBOM 2026-12-10 gap.
7. Confirm 8036 and 5176 are free.

Write `evidence/baseline.json`. Do not write to live stores.

### 7.3 Copy and verify

1. Create the tree from 2.5.
2. Back up XNSE to `stores/xnse/novamarket.sqlite3`.
3. Back up XNSE to `app-data/novamarket.sqlite3` for the app.
4. Do not copy nvm-final data or its PM database.
5. Run integrity and schema checks from section 3.
6. Confirm zero authorizations and zero orders in both copies.
7. Confirm the app copy has `auto_start=0` and runtime `disabled/stopped`.

### 7.4 Start isolated processes

1. Write the target `host.json` from 2.6. If the prerequisite code is absent,
   stop; do not substitute a live config.
2. Start the host:

   ```bash
   PYTHONPATH=src ../.venv/Scripts/python.exe -m novacontrol.novamarket.host start \
     --config tmp/isolated_monitoring_acceptance_2026-12-14/host.json
   ```

3. Record the new PID; it must differ from 21804 and 22320.
4. Confirm exactly one process holds the isolated lock.
5. Confirm PIDs 21804 and 22320 are unchanged.
6. Start the isolated app on 8036 with the isolated `NOVACONTROL_SERVICE_CONFIG`
   and isolated app data.
7. Start the isolated UI on 5176 with
   `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8036`.
8. Map identity: host status shows the new PID/service ID; `/health` on 8036
   shows the isolated instance; `/market/service/status` shows the new service
   ID, not `svc_21804_1796966872`; `/health` on 8035 remains nvm-final.

### 7.5 Monitoring start

The lifecycle should start monitoring automatically when the exchange is open,
premarket and market-open readiness pass, no authorization exists, and the new
`start_monitoring` flag is enabled.

Verify in isolated XNSE:

- `lifecycle=monitoring`
- `activation_mode=monitoring`
- `authorization_id=""`
- `authorization_ready=false`
- `financial_execution_ready=false`
- `autonomy_runtime.mode=monitoring`
- lease owner is the isolated host runtime
- `autonomy_authorization` count is 0

Do not create a grant.

### 7.6 Duration and lease renewal

Keep monitoring active for at least 90 seconds. Observe:

- At least two lease heartbeats with increasing `heartbeat_at`.
- `lease_expires_at` stays in the future.
- At least one `autonomy_monitoring_cycles` row with status `completed`, or a
  documented `deferred`/`no_candidates` result.
- `service.last_cycle_at` advances only when a cycle ran.
- If a literal cycle duration over 60 seconds is required, stop and report a
  scope mismatch. Do not add a synthetic delay. The meaningful 60-second check is
  session duration plus lease renewal.

### 7.7 PM scheduler and PI-21

The host does not start the PM scheduler. `prepare_hosted()` explicitly opens
components without starting the app runtime or scheduler (`service.py`,
`prepare_hosted`). The scheduler belongs to the app process.

- Verify `pm_scheduler_lease` in the isolated app's
  `novamarket_portfolio_management.sqlite3`.
- The lease owner must identify the isolated app PID; `expires_at` must be in the
  future.
- Verify a PI-21 `pm_cycles` row only if a scheduled or approved manual review is
  due. Its payload must show `financial_mutation=false` and
  `order_submission=false`.
- Verify the PI-21 Evidence Score fields (`evidence_score`,
  `evidence_score_breakdown`, `evidence_quality`) in the cycle payload. A score
  is analysis evidence, not an order permission.
- Record that this is app-side evidence, not host-side. A host-only run cannot
  satisfy the PM scheduler line item without a code change.

Do not copy the nvm-final PM database and do not use its lease as evidence.

### 7.8 Execution refusal

The live run must show no financial execution:

- `execution_orders`, `execution_fills`, `portfolio_positions` stay at baseline.
- `autonomy_execution_intents` stays empty.
- `autonomy_authorization` stays empty.
- The runtime is not autonomous.
- A monitoring cycle reports execution skipped/refused with
  `runtime_not_autonomous` or an equivalent no-order result.
- Do not force an execution attempt with a temporary grant.

### 7.9 UI screenshots

1. Open the isolated UI on 5176.
2. Take desktop 1440×900 and mobile 390×844 screenshots.
3. Confirm the service card shows the isolated host identity, monitoring
   lifecycle, valid monitoring lease, missing financial authorization and zero
   orders.
4. Confirm it does not show nvm-final or `svc_21804_1796966872`.
5. Store screenshots in `evidence/`.

This audit did not take screenshots and does not claim the UI renders the new
state.

### 7.10 Shutdown and rollback

Only after evidence capture and a separate stop approval:

1. Stop the isolated host with its CLI.
2. Confirm its PID is gone and its heartbeat is stopped.
3. Stop the isolated app and UI with normal controls.
4. Confirm the original host and nvm-final PIDs are unchanged.
5. Compare all financial counts and hashes with baseline.
6. Preserve `evidence/`; delete the isolated tree only with explicit approval.
7. If the isolated host does not stop, do not kill the original processes.

## 8. What this audit did not do

- Did not start, stop, restart or reconfigure the host, nvm-final app or UI.
- Did not acquire the service lock or start a competing host.
- Did not create, grant, revoke or change authorization.
- Did not submit, cancel or modify an order.
- Did not import official data, replay a missed schedule or run a catch-up.
- Did not activate autonomous execution.
- Did not modify an existing store, schema or financial record.
- Did not commit, push, deploy or clean the worktree.
- Did not take UI screenshots.
- Did not run the broad test suite or a frontend build.

One external change was observed: the existing host ran `ingest_official` at
17:16:45Z (XNSE) and 17:18:25Z (XBOM), and inserted the 2026-12-11 bhavcopy bars.
This audit did not trigger that activity. It is recorded because it affects XBOM
readiness evidence and shows that `runtime_actions=false` does not disable
ingestion.

## 9. Verification performed

| Check | Result |
| --- | --- |
| Process identity / port | host 21804 has no listener; 8035 is PID 22320 |
| Host schema | autonomy `schema_version=7`; `activation_mode` present |
| Authorization rows | 0 in host XNSE, host XBOM and nvm-final |
| Host financial counts | 0 orders/fills/positions in XNSE and XBOM |
| nvm-final execution intents | 0; one historical order from 2026-11-20 |
| nvm-final PM lease | `pm-scheduler-22320-...`, valid at 17:30Z |
| Focused tests | **12 passed** in 3.69 s |
| Prior broad suite | 436 passed, 3 subtests passed in 209.77 s (not rerun) |
| Prior mypy / diff check | clean on four changed modules / clean |
| Dirty worktree | 207 entries before this task; two new documents |

The focused run selected `RuntimeGateTests`, `CampaignMonitoringStartTests`,
`PipelineAuthorizationWiringTests`, `CampaignHeartbeatTests`,
`test_missing_authorization_starts_monitoring_without_financial_execution` and
`test_expired_grant`.

## 10. Required operator approvals

1. A written safe window for 2026-12-14 09:15–15:15 IST, with a stop before
   18:00 IST.
2. Approval for the monitoring-only/ingest-disable code change and its tests.
3. Approval to create isolated copies and start isolated host/API/UI processes
   on 8036 and 5176.
4. Separate approval for any nvm-final remediation.
5. No approval for authorization creation, orders, official imports, replay or
   stopping the existing processes.

## 11. Related documents

- `docs/ISOLATED_MONITORING_ACCEPTANCE_BLOCKERS_2026-12-11.md`
- `docs/EVIDENCE_SCORE_AND_AUTOMATIC_ACTIVATION_REMEDIATION_2026-12-10.md`
- `docs/EVIDENCE_SCORE_AND_AUTOMATIC_ACTIVATION_DEFECT_REGISTER_2026-12-10.md`

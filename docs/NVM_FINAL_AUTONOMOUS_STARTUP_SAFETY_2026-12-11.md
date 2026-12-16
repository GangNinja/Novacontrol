# nvm-final Autonomous Startup Safety — 2026-12-11

## Verdict

**The reportable status is now safe; the live nvm-final process was not changed.**

> **Update 2026-12-14:** Capability separation and the XBOM isolated repair are
> recorded in `docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md`. The
> live nvm-final launcher was not touched. No live acceptance was run.

The nvm-final application shell has an autonomy runtime configured for
`autonomous`, a valid lease and no attached execution-authorization callback.
Before this source change it could report autonomous mode with
`orders_possible=true` even though the AT-04 gate would refuse every submission
with `AUTHORIZATION_UNAVAILABLE`.

The service status path now distinguishes configured mode, effective mode,
operational status, authorization readiness and execution readiness. A runtime
configured for autonomous mode without a callback is reported as **blocked** and
`orders_possible=false`.

This is source-level remediation and test evidence. It is not a live acceptance
claim, and it does not change the running nvm-final configuration or process.

## 1. Observed production state at audit time

Read-only observations from the 2026-12-11 audit:

| Item | Value |
| --- | --- |
| nvm-final PID | 22320 |
| Listener | `127.0.0.1:8035` |
| Data directory | `.runtime/nvm-final/data` |
| Persisted mode | `autonomous` |
| Runtime state | `running` |
| Lease | valid, owned by the nvm-final process |
| Authorization rows | 0 |
| Execution intents | 0 |
| Historical order | `ord_46536bb02776c7dc7d460017`, 2026-11-20, filled |
| Authorization callback attached | no |

The historical order predates the current process and gate. No order, fill,
position or authorization was changed by this task.

Why the shell is autonomous:

- `autonomy_config.auto_start=1`
- `autonomy_config.auto_start_mode=autonomous`
- `_auto_start_autonomy()` starts that persisted mode at application start.

Why no callback is attached:

- `NovaMarketService` accepts `autonomy_authorization` and defaults it to
  `None`.
- The only production call site that attaches an exact-scope callback is
  `HostPipeline.set_authorization()`.
- `create_app(data_dir=...)` does not call `set_autonomy_authorization()`.

The execution gate is still fail-closed. `AutonomyPaperExecution._gate()` checks
closed → autonomous mode → valid lease → authorization. The missing callback
raises `AUTHORIZATION_UNAVAILABLE` before `execution.submit()` is reached.
The defect was therefore a **readiness and visibility defect**, not a proven
authorization bypass.

## 2. New status contract

Implementation: `src/novacontrol/novamarket/service.py`
(`autonomy_status()` and `_execution_safe_status()`), plus
`src/novacontrol/novamarket/autonomy/runtime.py` (`status()` and
`closed_status()`).

| Field | Meaning |
| --- | --- |
| `configured_mode` | The persisted/requested mode (`desired_mode`, or the current mode when no desired mode exists) |
| `effective_mode` | The mode the runtime is actually in now |
| `operational_status` | `stopped`, `paused`, `monitoring`, `ready`, `blocked`, `degraded` or `failed` |
| `authorization_callback_attached` | Whether this service has a callable exact-scope check |
| `authorization_ready` | The callback is attached and currently returns a valid grant |
| `execution_ready` | `effective_mode=autonomous`, a valid lease and `authorization_ready` |
| `orders_possible` | The implemented capability **and** `execution_ready`; false whenever the gate cannot authorize |
| `blocking_reason` | The first operator-facing reason execution is unavailable |
| `ok` / `health.state` | For autonomous mode without readiness, `ok=false` and `health.state=blocked`; a healthy lease alone is not readiness |

Evaluation order:

1. If the callback is absent, `authorization_ready=false` without calling
   anything.
2. If the callback is present, it is called read-only. An exception is treated
   as no grant.
3. `execution_ready` requires autonomous mode, a valid lease and a valid grant.
4. `orders_possible` is the runtime capability AND `execution_ready`.
5. Monitoring remains `operational_status=monitoring`, but
   `execution_ready=false`, `orders_possible=false` and the blocking reason says
   financial execution is disabled in monitoring mode.

The runtime shell's own `orders_possible` remains the implemented paper-trading
capability. The service status is the authoritative operator view and narrows it
for the attached callback. This distinction is intentional: a capability flag
must not be read as a live grant.

The AT-04 execution status was also narrowed:
`execution.status()` now reports `authorization_ready`, `execution_ready` and
`orders_possible` from the live mode, lease and callback. Its contract still
reports the implemented capability (`orders_possible=true`) because it describes
what the component can do, not whether this process currently may do it.

## 3. Startup behaviour

`_auto_start_autonomy()` is unchanged. It still starts the persisted mode when
the application's dependencies open, so this change does **not** silently convert
the production configuration to monitoring mode.

The same narrowing is applied to `autonomy_start()`, `autonomy_pause()`,
`autonomy_resume()`, `autonomy_stop()` and `_auto_start_autonomy()` responses.
A start response can no longer claim `orders_possible=true` while the
authorization callback is absent.

What changed is the report:

- Autonomous plus valid lease plus no callback → `operational_status=blocked`,
  `authorization_ready=false`, `execution_ready=false`,
  `orders_possible=false`.
- Autonomous plus callback that returns false/raises → same blocked result.
- Autonomous plus callback and valid exact-scope grant → `operational_status=ready`
  and `orders_possible=true`.
- Monitoring → `operational_status=monitoring`, never order-capable.
- Disabled → `operational_status=stopped`, never order-capable.

The application auto-start path still constructs the execution components before
the mode becomes live. If a component cannot be constructed, it fails closed and
does not start. A missing grant is handled by the gate at execution time, not by
starting a permissive mode.

## 4. Test evidence

Dedicated tests in
`tests/test_monitoring_execution_ingestion_separation.py`:

- `test_autonomous_without_a_callback_is_never_ready_or_order_capable`
  - callback absent, healthy lease and `autonomous` → blocked, false orders.
- `test_autonomous_with_a_callback_but_no_grant_is_not_ready`
  - callback returns false → not ready, false orders.
- `test_autonomous_with_callback_and_grant_can_report_ready`
  - callback returns true, valid lease → ready, orders possible.
- `test_monitoring_is_operational_but_never_order_capable`
  - monitoring → operational, execution false, orders false.

Integration evidence in
`tests/test_novamarket_at06_runtime_integration.py`:

- Application boot auto-starts autonomous mode.
- The test now asserts `authorization_callback_attached=false`,
  `authorization_ready=false`, `execution_ready=false`,
  `orders_possible=false`, `operational_status=blocked` and a callback-related
  `blocking_reason`.
- The API control tests assert that a monitoring-mode start response is
  operational, but `orders_possible=false` and `execution_ready=false` without
  an attached grant callback.

Existing execution-boundary tests in `tests/test_novamarket_at04.py` still
cover missing, revoked, expired and unreadable authorization, monitoring refusal
before the callback and zero orders on every refusal.

Final focused result: **207 passed**. The dedicated separation file alone:
**16 passed**. The group includes the execution-boundary, startup, host,
completeness and C7 files listed below.

## 5. Proposed operator remediation plan

**Not executed. This requires a separate operator decision and an approved
maintenance window.**

The live nvm-final process must not be restarted or reconfigured as part of this
source task.

### Option A — monitoring-only nvm-final shell (preferred when no execution is intended)

1. Record baseline: PID, listener, mode, lease, zero authorizations, zero
   intents and the historical order.
2. In an approved stop window, stop only the nvm-final app through its supported
   control.
3. Change the persisted auto-start mode from `autonomous` to `monitoring` using a
   reviewed operator script. Do not change the historical order or any financial
   record.
4. Start the app and verify:
   - `configured_mode=monitoring`
   - `effective_mode=monitoring`
   - `operational_status=monitoring`
   - `authorization_ready=false`
   - `execution_ready=false`
   - `orders_possible=false`
   - `blocking_reason` names financial execution as disabled.
5. Verify the lease renews and no execution intent or order is created.
6. Roll back the mode change if monitoring is not the intended production mode.

### Option B — autonomous with an exact-scope callback

1. Obtain explicit approval to attach an exact-scope authorization callback to
   the nvm-final service. This is a code/configuration change, not a grant.
2. Keep zero grants until a separate operator authorization is approved.
3. Verify startup reports `operational_status=blocked` and
   `orders_possible=false` with the callback attached but no grant.
4. Only after a separate grant approval, verify `authorization_ready=true`,
   `execution_ready=true` and `orders_possible=true`.
5. Verify a scope mismatch, expiry or revocation returns the status to blocked.
6. Do not use this option as a shortcut to place an order during acceptance.

### Option C — stop autonomous auto-start without changing history

1. Set `autonomy_config.auto_start=0` in an approved window.
2. Restart the app through its supported control.
3. Verify the runtime remains `disabled/stopped`, the lease is released and
   `orders_possible=false`.
4. This does not delete the historical order or any authorization record.

Every option requires a read-only before/after evidence capture and no change to
the ₹20,000 transfer, wallet, portfolio or other financial acceptance records.

## 6. Limitations

- No live nvm-final status was read after this source change; the running
  process still uses the old code until an approved restart.
- No nvm-final configuration or database row was changed.
- The service status now calls the authorization callback on each status read.
  In the host wiring this reads the existing grant store and does not mutate it.
  The test suite covers callback false and callback exception.
- `autonomy_contract()` intentionally remains a capability contract. Consumers
  must use the service status for readiness, not the contract flag.
- A clean process start is still required to exercise the new status fields in
  production.

## 7. Exact acceptance criteria

1. On a fresh approved boot, the status exposes all eight fields listed in
   section 2.
2. With no callback, an autonomous runtime reports `operational_status=blocked`,
   `authorization_ready=false`, `execution_ready=false` and
   `orders_possible=false`.
3. The same runtime with a callback but no valid grant stays blocked.
4. A valid exact-scope grant is the only condition that changes
   `authorization_ready` to true; a valid lease additionally changes
   `execution_ready` and `orders_possible`.
5. A revoked, expired or scope-mismatched grant returns to blocked on the next
   status read.
6. Monitoring never reports `orders_possible=true`.
7. No order, fill, position or authorization is created by a status read.
8. The live process is not called accepted until these checks are run in the
   approved window.

# Monitoring, Execution and Ingestion Separation — 2026-12-11

## Verdict

**Source-level separation implemented and tested. Live acceptance not run.**

> **Update 2026-12-14:** The follow-up work is in
> `docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md`. The host now has
> a bounded 30-day official-ingestion lookback. The focused capability/data
> regression is 322 passed. The isolated environment is prepared but not
> started; this file's 207-test count is historical.

`runtime_actions=false` no longer disables monitoring, and it no longer leaves
official ingestion enabled by accident. Three independent host capabilities now
exist:

| Capability | Meaning | Default |
| --- | --- | --- |
| `runtime_actions` | Start autonomous mode and permit the AT-04 execution gate | `false` |
| `monitoring_actions` | Pre-market readiness, market-open readiness, monitoring start, monitoring cycle, close/reconcile | `false` |
| `ingest_actions` | Official NSE/BSE bhavcopy ingestion after 18:00 IST | `false` |

No capability implies another. A host configuration that omits all three now
loads with all three disabled. Existing production configuration was not edited.

## 1. Configuration semantics

Implementation: `src/novacontrol/novamarket/host/config.py`.

- `HostConfig` adds `monitoring_actions` and `ingest_actions`.
- `HostConfig.runtime_actions` now defaults to `false`.
- Missing keys mean `false`; there is no permissive legacy default.
- Values must be real JSON booleans. `"true"` (string) is refused.
- Unknown keys are refused before any capability is derived. For example,
  `runtime_action` (singular) cannot look like an enabled capability.
- `version` must be `1` when present.
- `effective_capabilities()` exposes the four diagnostic names:
  `autonomous_execution`, `monitoring_lifecycle`, `monitoring_cycles`,
  `official_ingestion`.
- `to_dict()` writes all three fields.

CLI `host init` adds `--monitoring-actions` and `--ingest-actions`. It also adds
`--runtime-actions`; the default remains disabled. The old
`--no-runtime-actions` flag is retained as an explicit override for old scripts.

The existing safe host configuration
`tmp/autonomy_core_remediation_2026-12-10/service_acceptance_safe.json` omits
the two new keys. It therefore loads as `runtime_actions=false`,
`monitoring_actions=false`, `ingest_actions=false`. No file was changed.

## 2. Wiring and entry-point audit

Implementation: `src/novacontrol/novamarket/autonomy/campaign.py`,
`src/novacontrol/novamarket/host/supervisor.py`,
`src/novacontrol/novamarket/host/__main__.py`.

### 2.1 Effective matrix

| Host flags | Monitoring start | Monitoring cycle | Autonomous start | Official ingest |
| --- | --- | --- | --- | --- |
| all false | no | no | no | no |
| monitoring only | yes | yes | no | no |
| execution only | no | no | only with grant | no |
| monitoring + execution | yes | yes | only with grant | no |
| any flags + ingest true | unchanged | unchanged | unchanged | yes |

`monitoring_actions=true` enables the pre-market and market-open readiness hooks
because those are the stages a monitoring lifecycle needs. It does not enable
`start` (autonomous), and it does not enable `ingest`.

`runtime_actions=true` does not enable pre-market, market-open or the monitoring
cycle. The orchestrator therefore needs `monitoring_actions=true` as a
prerequisite before it can reach an autonomous activation. This is an additional
restriction, not an implicit capability grant.

### 2.2 Hook construction

`Campaign._hooks()` now sets:

- `premarket=None` and `market_open=None` when monitoring is disabled or the
  campaign is read-only.
- `start_monitoring=None` when monitoring is disabled.
- `start=None` when execution is disabled.
- `stop=None`, `cycle=None` and `reconcile=None` when both monitoring and
  execution are disabled.
- `ingest=None` unless `ingest_actions=true` and the campaign is writable.

`Campaign._start_runtime()` checks the capability for the requested mode:

- `monitoring` requires `monitoring_actions`.
- `autonomous` requires `runtime_actions` **and** a valid exact-scope grant.
  The grant is checked by the same `authorization()` closure the orchestrator
  uses, so a direct `start` hook cannot bypass it.

### 2.3 Every official ingestion entry point

The only official bhavcopy call sites are in
`Campaign._ingest()`:

- `import_nse_bhavcopy`
- `import_bse_bhavcopy`

Defences now exist at three levels:

1. `Campaign._hooks()` supplies no orchestrator `ingest` hook when
   `ingest_actions=false`. In `orchestrator._close_and_reconcile()`, a missing
   hook leaves `ingest_pending=false`; no provider is called and no
   `ingest_official` action is recorded.
2. `Campaign._ingest()` returns `{"status": "disabled", ...}` before it creates
   `MarketDataStore`, reads a checkpoint, downloads a file or writes a bar.
3. `Campaign._record_ingest()` is a no-op when ingestion is disabled, so even a
   future caller cannot write an `ingest_official` audit row.

No alternative `ingest_official` public service route was found. The host has no
HTTP listener. The general `ingest_market_data` provider refresh is not the
official bhavcopy path and does not write official files.

### 2.4 Schedule replay

`HostService._journal_missed()` records missed operations with
`"replayed": false`. It does not call any orchestrator action. The host's
after-publication ingest deferral remains a recorded operator decision, not a
catch-up import. No code in this change adds replay or catch-up.

### 2.5 PM scheduler

The host `prepare_hosted()` path does not start the application PM scheduler.
The application's `start_runtime()` starts it only when the app runtime is
running. In a monitoring-only isolated app, PM proposals remain advisory and
`autonomy_execution_run()` still reaches the AT-04 gate, which refuses every
non-autonomous mode. No PM scheduler was started or changed in this task.

## 3. Financial execution boundary

The exact-scope gate was not weakened.

- `AutonomyPaperExecution._gate()` order is:
  closed → runtime mode must be `autonomous` → valid lease → authorization.
- Monitoring is refused before the authorization callback is called.
- Missing callback raises `AUTHORIZATION_UNAVAILABLE`.
- A callback exception raises `AUTHORIZATION_UNAVAILABLE`.
- A false or unreadable grant raises `AUTHORIZATION_INVALID`.
- `_execute_proposal()` runs `_gate()` at entry and again before the one
  `self._execution.submit()` call site.
- `HostPipeline._runtime_gate()` admits monitoring for analysis only; the AT-04
  gate remains the financial boundary.
- No monitoring-only route calls `execution.submit`.

## 4. Test evidence

Command (repository `novamarket`, venv at `../.venv`):

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest \
  tests/test_monitoring_execution_ingestion_separation.py \
  tests/test_novamarket_at04.py \
  tests/test_novamarket_autonomy.py \
  tests/test_novamarket_at06_runtime_integration.py \
  tests/test_novamarket_host_pipeline.py \
  tests/test_novamarket_host.py \
  tests/test_novamarket_autonomous_preparation.py \
  -q --disable-warnings
```

The dedicated file `tests/test_monitoring_execution_ingestion_separation.py`
has **16 passed**. The final combined focused regression run has **207 passed**.
Coverage:

- defaults, missing keys, unknown keys and non-boolean values;
- monitoring-only hooks and the absence of execution/ingest hooks;
- monitoring start without a grant;
- a monitoring cycle returning `completed` with `executed=true`;
- monitoring lease renewal;
- autonomous start refusal without a grant, even when `runtime_actions=true`;
- ingestion disabled at `_ingest`, `_record_ingest`, the orchestrator hook and
  a default host tick;
- monitoring refused before the authorization callback;
- nvm-final status narrowing without a callback;
- supervisor wiring of all three flags.

Existing tests still cover:

- `tests/test_novamarket_at04.py::RuntimeGateTests`: monitoring refusal before
  the grant check, invalid lease, missing/revoked/unreadable authorization and
  zero orders.
- `tests/test_novamarket_host_pipeline.py`: host runtime gate and monitoring
  start with the pipeline prepared.
- `tests/test_novamarket_at06_runtime_integration.py`: application autonomous
  auto-start now reports `orders_possible=false` and `operational_status=blocked`
  when no callback is attached.

## 5. Isolated XNSE monitoring acceptance configuration

**Prepared only. The directory was not created, no copy was made and no process
was started. This section is the proposed configuration for a future approved
run.**

Target tree, not created:

```text
novamarket/tmp/isolated_monitoring_acceptance_2026-12-14/
  host.json
  service/                       # service.sqlite3, service.lock, service.log
  stores/xnse/novamarket.sqlite3
  app-data/                      # isolated app store and PM store
  app/launcher.py
  evidence/
```

`host.json`:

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

Fixed properties:

- XNSE only; XBOM is absent from `stores`.
- Separate SQLite database and separate `service.lock`.
- API port `8036`; UI port `5176`.
- `runtime_actions=false`; `monitoring_actions=true`; `ingest_actions=false`.
- No authorization grant, no autonomous start, no orders.
- No app auto-start of autonomy. In a copied app store verify
  `autonomy_config.auto_start=0` and runtime `disabled/stopped` before launch.
- `NOVACONTROL_SERVICE_CONFIG` points at the isolated `host.json`.
- `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8036`.
- Do not reuse the existing 5175 UI or the existing host/nvm-final data.

### 5.1 SQLite backup verification for the future copy

Do not use a filesystem copy. The sources are in WAL mode and may be written
during the copy.

1. Record source counts and SHA-256 values in `evidence/baseline.json`.
2. Open each source with `mode=ro` and `PRAGMA query_only=ON`.
3. Copy with `sqlite3.Connection.backup()`, not `cp` or `copy`.
4. Run `PRAGMA integrity_check` on every destination.
5. Verify `autonomy_meta.schema_version=7`, `activation_mode` present,
   zero authorization rows, zero execution intents, zero orders, fills and
   positions, and runtime `disabled/stopped` with no lease.
6. Verify the app copy has `auto_start=0` and no active runtime.
7. Record destination hashes and counts, then compare with the baseline.
8. Do not use `PRAGMA user_version` as the schema gate.

No copy was made in this task.

## 6. Remaining limitations and blockers

- Live monitoring acceptance is blocked by the absence of an approved market
  window and by unresolved data/authorization preconditions.
- The existing host and nvm-final processes were not stopped, restarted or
  reconfigured.
- XBOM still lacks the 2026-12-10 daily bar and has a duplicate
  2026-12-09 provider session. XNSE-only isolation avoids XBOM but does not
  repair it.
- The isolated tree does not exist. A future launch requires explicit approval.
- The application shell must be checked for `auto_start=0`; copying an app store
  with autonomous auto-start would contradict the acceptance rules.
- The PM scheduler is an application feature; the host does not start it.
  Its advisory proposals cannot submit an order while the runtime is monitoring
  or disabled.

## 7. Exact acceptance criteria for a later approved run

1. `host.json` loads with the three flags above and `HostConfig.load()` reports
   no unknown keys.
2. `Campaign` reports monitoring/cycle hooks present and `start`/`ingest` hooks
   absent.
3. Monitoring starts without any `autonomy_authorization` row and the runtime
   reports `mode=monitoring`.
4. The lease renews through more than one host tick.
5. At least one monitoring cycle records `status=completed` and
   `executed=true` while `execution_orders`, `execution_fills`,
   `portfolio_positions` and `autonomy_execution_intents` stay at zero.
6. No `ingest_official` action or bhavcopy write occurs for the isolated store.
7. No schedule replay is recorded.
8. The existing host, nvm-final app, financial stores and authorization rows
   remain unchanged.
9. No claim of live acceptance is made unless all eight checks have real
   evidence from the approved window.

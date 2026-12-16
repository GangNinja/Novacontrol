# Evidence Score and Automatic Activation Remediation — 2026-12-10

## Scope and status

This work covers the PI-21 Evidence Score and the NSE/BSE daily activation path in
`novamarket/`. It is isolated code and test work. The running host was not stopped,
restarted, reloaded or replaced. No ingestion, catch-up import, autonomous cycle,
order, authorization, wallet, ledger, position, capital or financial record was
created or changed.

**Current deployment state:** the source changes below are on disk and pass the
focused tests. The host process ran the code loaded before this work and did not
load these changes. Live acceptance of the new behavior is therefore **not
claimed**.

**Updated 2026-12-11:** this revision adds the monitoring/execution separation,
the fail-closed authorization gate, status reconciliation, the disabled-runtime
lease filter and the deterministic lease test. It also adds the watchdog design.
The host was still absent and did not load these changes.

**Final live check:** PID 12808 was alive at the baseline, but it is no longer
present. Port 8035 is not listening. The UI on port 5175 still returns HTTP 200.
The host store still says `running` with a last heartbeat of
2026-12-10T08:11:55Z, and the last events are repeated `lease.renewal_failed`
entries. There is no stop request or stop event. This work did not stop or
restart the host. The cause of the exit is not established.

During the window the live PI-21 store gained three scheduled cycles (47 to 50).
Their payloads show `financial_mutation=false` and `order_submission=false`; no
position count changed. This work did not trigger them. They occurred after the
host heartbeat stopped and are consistent with other running acceptance activity,
not with the stopped host.

## Baseline

Recorded before any change:

| Item | Value |
| --- | --- |
| Branch / HEAD | `feature/novamarket` / `f742379` |
| Dirty worktree | 181 changed or untracked entries before this work |
| Host | PID 12808, parent 1964, one host process (alive at baseline; absent at final check) |
| Host state | running; heartbeat 2.96 s at 04:48Z |
| Scheduled task `NovaMarket` | Ready; LastRunTime 09-12-2026 09:32:47; LastTaskResult `3221225786` (`0xC000013A`, process terminated); no NextRunTime |
| API 8035 | healthy |
| UI 5175 | HTTP 200 |
| XNSE | market `OPEN`; lifecycle `awaiting_authorization`; premarket ready `true`; activation ready `false`; authorization id empty |
| XBOM | market `OPEN`; lifecycle `awaiting_authorization`; premarket ready `true`; activation ready `false`; authorization id empty |
| Exact error, both exchanges | `no recurring paper-only authorization is stored; the runtime may not start` |

The live PI-21 store had 47 completed cycles, 2 position records and 0 current
opportunities at baseline. The latest scheduled cycle at that time
(`pmc_f5c8e592424b0b4f1d8c867a`) ran at 2026-12-10 04:32:31Z for the swing portfolio
with no positions; cash was retained and `evidence_errors` was empty. This shows scheduled PI-21 analysis already runs
without a financial grant. The latest historical position record is
`XNSE:ACCEPT`, score 42.0, `insufficient_evidence`, with no valid forecast and no
research or agent reference.

### Reproducible score baseline

The baseline uses the deterministic `FakeSources` fixture in
`tests/test_novamarket_pi21.py`, run through `_service` and `_run`. It does not use
live market data.

| Observation | Before | After |
| --- | ---: | ---: |
| INFY position | 92.0 (`strong_position`) | 92.0 (`strong_position`) |
| TCS position | 42.0 (`reduce_position`) | 36.0 (`reduce_position`) |
| INFY opportunity | 80.5 (eligible) | 80.5 (eligible) |
| Historical `XNSE:ACCEPT` with no forecast/research/agent | 42.0 | 23.0 (calculated from the same inputs) |

The TCS change is a real calibration change, not a cosmetic increase: its
forecast is downward while PI-19 is bullish and PI-17 says buy. The new score
shows that directional conflict and applies a −6 penalty. INFY has no conflict and
its score is unchanged.

The 23.0 value for the historical record is a calculation against the new rules,
not a replay of the live record. The record has no usable forecast, research or
agent evidence, so the missing-evidence penalties apply and the assessment remains
`insufficient_evidence`.

## Evidence Score implementation

The only implemented Evidence Score is the PI-21 score in
`src/novacontrol/novamarket/portfolio_management/analysis.py`. It is a bounded
0–100 evidence score, not a probability of profit.

### Position formula

| Component | Delta |
| --- | --- |
| Neutral base | 50.0 |
| Forecast expected return | `clamp(expected_return × 200, −15, +15)` |
| Forecast direction | up: `+12 × agreement`; down: `−20 × max(0.35, agreement)`; uncertain: `−8` |
| Forecast uncertainty | high `−8`; low `+4` |
| Forecast corroboration | `+4` when at least two distinct model/version observations agree on a direction |
| PI-19 research stance | positive `+8`; negative `−12` |
| PI-17 agent action | buy `+8`; sell `−12`; wait/abstain `−4` |
| PI-17 unresolved conflicts | `−5` |
| Stored events | negative `−2.5` each, capped at `−10`; positive `+1.5` each, capped at `+5` |
| Position weight above the management limit | `−10` |
| NM-08 position breach | `−8` soft, `−18` hard |
| NM-08 portfolio restriction | `−5` |
| Evidence-quality penalties | see below |
| Final | clamp to 0–100 |

### Opportunity formula

| Component | Delta |
| --- | --- |
| Neutral base | 50.0 |
| Forecast expected return | `clamp(expected_return × 250, −15, +20)` |
| Forecast agreement | `+10 × agreement` |
| Forecast uncertainty | high `−12`; medium `−4` |
| Forecast corroboration | `+4` for at least two distinct model/version observations |
| PI-19 research stance | positive `+7`; negative `−15` |
| PI-17 agent action | buy `+7`; sell `−18` |
| Sector fit | `+5` underweight; `−20` at/above the sector limit; `−6` limited headroom |
| Existing position at the position limit | `−15` |
| Missing liquidity observation | `−4` |
| Evidence-quality penalties | see below |
| Final | clamp to 0–100 |

### Evidence-quality penalties

These penalties are explicit components and are visible in
`evidence_score_breakdown.components` and `evidence_quality.component_deltas`.

| Condition | Delta |
| --- | ---: |
| No valid, live forecast remains | −10 |
| Forecast is stale or delayed | −4 |
| Forecast freshness is unknown | −3 |
| Some forecast observations were rejected | −3 |
| Forecast models disagree on direction | −4 |
| Provider failure (each reported source, capped) | −6 each, maximum −12 |
| No usable PI-19 research | −5 |
| PI-19 research older than `max_forecast_age_hours` (168 h) | −4 |
| PI-19 research has no observation time | −2 |
| No usable PI-17 decision | −4 |
| PI-17 path is degraded | −5 |
| PI-17 decision older than 48 h | −4 |
| PI-17 decision has no observation time | −2 |
| Directional conflict across forecast, research and agent | −6 |

A rejected stale forecast gets a zero-delta `quality.forecast_rejected_stale`
marker in addition to the missing-evidence penalty, so stale evidence stays
distinguishable from evidence that never existed. Fixture/replay rows get a
zero-delta `quality.forecast_non_live` marker after exclusion.

### Freshness, duplicates and provenance

- Forecast rows are deduplicated to one latest observation per
  `(model, model_version, horizon)`. Repeated rows from the same model are counted
  as duplicates and removed from the consensus; they cannot increase agreement,
  expected return or model count.
- A forecast is rejected when its validity is expired/invalid/failed/stale, when
  it is older than `max_forecast_age_hours` (168 h), or when it is fixture/replay
  evidence. Missing `data_freshness` does not default to “fresh”; it becomes
  `unknown` and is penalized.
- The consensus now records `observed_at`, `duplicate_rows_removed`,
  `non_live_rows_excluded` and rejected rows with reasons.
- Each position and opportunity now exposes `evidence_provenance` with forecast
  IDs/models/time, research run/as-of time, agent decision/time and the market-price
  observation time.
- `analytics.evidence_quality` now aggregates scores, completeness, missing, stale,
  conflict and duplicate counts, plus component totals.

### Consumer and display paths

- PI-21 `positions[]` and `opportunities[]` consume the score for assessment,
  eligibility, capital allocation and decision records.
- The management cycle stores the score, supporting/contradictory evidence,
  component breakdown, quality and provenance in its payload.
- `web/src/pages/PortfolioManagement.tsx` displays `evidence_score`; no visual
  change was made in this task. The richer fields are available through the
  existing API response.

## NSE/BSE authorization diagnosis

### Exact state transition

1. `SessionOrchestrator` classifies the exchange as open on a verified trading day.
2. Premarket preparation runs and sets `premarket_ready=true`.
3. Before the fix, `_activate` checked `authorization` before `market_open` and
   returned `awaiting_authorization`. The market-open readiness stage was skipped,
   and `activation_ready` could not be set.
4. `authorization` returned `AuthorizationCode.MISSING` because
   `autonomy_authorization` has no stored grant. The exact reason is:
   `no recurring paper-only authorization is stored; the runtime may not start`.
5. No runtime was started. `activated_at` stayed empty.

The current live stores confirm the same state for both exchanges:
2026-12-10, state `OPEN`, lifecycle `awaiting_authorization`, premarket ready 1,
activation ready 0, authorization id empty, authorization table row count 0.

### Permission dependency table

| Operation | Market-data provider access | Exchange session/calendar | Paper-only autonomy grant | Financial execution |
| --- | --- | --- | --- | --- |
| 09:00 premarket service preparation | required | trading day required | not required | no |
| Premarket refresh / quote readiness | required | trading day and phase required | not required | no |
| PI-21 scheduled review and paper analysis | reads stored data | open/closed state only | not required | no |
| Premarket proposal evaluation | reads stored data | phase required | not required | no orders |
| Autonomous runtime / paper decision cycle | required | open required | **required** | paper only |
| Real-money or broker execution | required | required | not present in this system | **not authorized** |

The missing permission is **not**:
1. Market-data provider access. Premarket preparation passed and the latest PI-21
   cycle completed with `data_status=available` and no provider errors. Quotes
   deferred to market open are an expected readiness diagnostic, not a credential
   failure.
2. Exchange/session operational authorization. The calendar is verified and both
   exchanges classify as open; there is no halt or exchange notice.
3. Paper decision evaluation. Premarket evaluation and scheduled PI-21 reviews run
   without the grant. At the baseline, the then-latest PI-21 cycle completed with
   `data_status=available`; the later 16:42Z audit cycles report `data_status=stale`.

It is the fourth item: a recurring, scoped, paper-only autonomy grant for the
runtime. No such grant exists. No grant was created by this work.

## Automatic activation correction

### Code changes

- `_activate` now runs the non-financial market-open readiness probe **before**
  returning for a missing authorization. A missing grant no longer hides whether
  operational dependencies are ready.
- `activation_ready` now represents **operational activation readiness**
  (premarket plus market-open readiness and a configured start path). It does not
  mean financial permission.
- Status now reports independently:
  - `operational_ready` — premarket/readiness is available.
  - `activation_ready` — the activation stage reached operational readiness.
  - `authorization_ready` — the live authorization check passed.
  - `financial_execution_ready` — operational readiness, live authorization and an
    activated runtime are all true.
  - `readiness_blockers` — explicit reasons such as `authorization:MISSING`.
- A missing grant records `next_action_at` one minute ahead, so the next retry is
  visible instead of blank. The runtime still cannot start.
- The runtime start path remains fail-closed. A missing start hook now sets
  `activation_ready=false`, not true.
- The orchestration contract declares that operational readiness is separate from
  financial authorization and that non-financial monitoring does not require the
  grant.

### Scheduler facts

The Windows scheduled task is not the live scheduler. Its last result is
`0xC000013A` (terminated) and it has no next run. The host’s 15-second loop is the
active driver. The 09:00, 09:15, 09:30, 15:30 and 18:00 stages are driven by the
market classification and host tick, subject to the existing safety and provider
constraints. No duplicate ingestion or catch-up was started.

### What can run automatically

- Premarket preparation and refresh.
- Market-open readiness probing.
- PI-21 scheduled reviews, data reads and paper-only analysis.
- Premarket proposal preparation.
- Operational status and blocker reporting.

### What cannot run automatically

- Starting the autonomous runtime and any paper decision/execution cycle. This
  still needs a valid recurring paper-only grant. The execution gate now also
  re-reads that exact grant immediately before forwarding a proposal.
- Any order, fund transfer, wallet/ledger mutation or live trading. None is enabled.
- Creating the grant. Only the operator can create it.

A non-financial monitoring runtime is now separate from autonomous execution. It
starts only when the orchestrator supplies `start_monitoring`; a missing grant no
longer stops a valid monitoring lease. The execution path still refuses every
non-autonomous mode with `runtime_not_autonomous`, before it reads the grant. This
separation is implemented and tested in source, but it is **not active live**: the
host is still absent and has not loaded this code.

## Host disappearance and runtime separation audit — 2026-12-10

### Verdict

**PARTIAL.** The audit is complete, but the service is not restored. Root cause is
**UNKNOWN**. The host was not restarted. A restart needs an explicit
operator-approved safe window. Monitoring-only runtime separation is now
**implemented and tested in source**, but it is **not active live** and has not
been run against the real host.

### Actual state at the audit

The database row is not evidence that the service is alive.

| Check | Observed |
| --- | --- |
| Host PID 12808 | absent |
| Any `novamarket.host` process | none |
| Port 8035 | not listening |
| UI port 5175 | listening (`node` PID 32188, started 2026-12-09 19:34 local) — independent of the host |
| `service_status` effective status | `stopped`, `pid_alive=false`, heartbeat age 32,095 s at 2026-12-10T17:06Z; at 2026-12-11T05:19Z: `effective_status=stopped`, `raw_status=running`, `status_reconciled=true`, heartbeat age 76,041 s |
| Raw `svc_state` | `status=running`, `pid=12808`, heartbeat `2026-12-10T08:11:55.592813Z` |
| Last stop request | 2026-12-07T14:36:50Z, consumed 14:36:52Z; none for PID 12808 |
| Lock file | contains stale `pid=12808`; the OS lock is released, so the file does not block a new process |
| Scheduled task `NovaMarket` | last run 2026-12-09 09:32:47 local, result `0xC000013A` (terminated), no next run |

The lock is an OS-held byte-range lock, not the text in the file
(`host/lock.py`). The lock file can therefore be stale without preventing a
recovery.

### Timeline (UTC unless marked local)

| Time | Event |
| --- | --- |
| 2026-12-09 05:45:27 local | Last OS boot; no reboot during the host lifetime. |
| 2026-12-09T04:04:32Z | First `lease.renewal_failed` event overall (one event, before the current host). |
| 2026-12-09T15:43:39Z | PID 12808 starts; `service.recovered`, `service.starting`, `service.ready`. No graceful stop follows. |
| 2026-12-10T04:14:22Z | First current-host lease-failure event; a 323-event cluster runs to 05:36:07Z. |
| 2026-12-10T08:11:11Z (13:41:11 local) | Windows System log records exit from Modern Standby. |
| 2026-12-10T08:11:22Z | Lease-failure cluster resumes. |
| 2026-12-10T08:11:55.592813Z | Last heartbeat and last host event. Process is absent afterwards. |
| 2026-12-10T16:42:58Z | Three scheduled PI-21 cycles complete in the live PM store; these are not host cycles. |
| 2026-12-10T16:49:42Z | Independent PM scheduler lease heartbeat (`pm-scheduler-40040-f4ba6e0fd0`); the lease expires at 16:52:42Z. |
| 2026-12-10T17:06Z | Audit status: effective `stopped`, heartbeat age 32,095 s, port 8035 closed. |

### Root cause

**UNKNOWN.** The evidence rules out several causes but does not identify the
termination event:

- No `service.stopping` or `service.stopped` event and no stop request. This was
  not a graceful operator stop.
- No OS reboot. The last boot was 2026-12-09 05:45:27 local.
- No Python `Application Error` or Windows Error Reporting entry around the exit;
  the only Application errors in the window are unrelated `IntelConnect.exe`
  crashes.
- No resource-exhaustion, memory, or bugcheck event was found.
- No replacement host process, no listener on 8035, and no duplicate process.
- The System log records exit from Modern Standby at 13:41:11 local, 44 seconds
  before the last heartbeat. This is temporal proximity, not proof of cause.

The pattern is most consistent with an **abrupt external termination** (for
example a console/session close or a forced process kill), but the available
records cannot distinguish that from another abrupt loss. The host was a
foreground process with parent PID 1964, which is also absent. It was not started
by the scheduled task and had no external watchdog.

### Lease-renewal failures

All 327 events carry the same detail: `{"renewed":{"XBOM":false,"XNSE":false}}`.
There are no `lease.renewal_recovered` events.

| Cluster | Count | Meaning |
| --- | ---: | --- |
| 2026-12-09T04:04:32Z | 1 | Before the current host; no active current lease. |
| 2026-12-10T04:14:22Z–05:36:07Z | 323 | Current host; runtimes were disabled/stopped. |
| 2026-12-10T08:11:22Z–08:11:55Z | 3 | Final ticks before the process disappeared. |

Both live `autonomy_runtime` rows are `mode=disabled`, `runtime_state=stopped`,
`owner_id=''`, and `lease_expires_at=NULL`. `Campaign.heartbeat()` calls each
runtime; `AutonomyRuntime.heartbeat()` returns `false` immediately when there is
no lease token or the mode is disabled. These events are therefore **no-lease /
disabled-runtime noise**, not evidence that a valid lease was lost. They began
about four hours before the exit and the host continued ticking, so they are not
the cause of the disappearance.

The journal records repeated failures on every tick even though the supervisor
intends to record a state transition once (`_lease_failure_active`). That is a
separate reporting defect. It must not be read as 327 separate lease losses or as
proof of multiple host processes.

### Runtime separation findings

Operational readiness is already independent of the financial grant:
premarket preparation, market-open readiness probing, premarket evaluation and
PI-21 scheduled reviews run without an authorization. The live session rows show
`premarket_ready=1`; the live PM store added cycles while the host was absent.

Monitoring **runtime** is not independent:

1. `campaign.py::start()` hardcodes `runtime.start("autonomous", ...)`. There is no
   monitoring-start path through the host campaign.
2. `orchestrator.py::_activate()` returns `awaiting_authorization` and never calls
   the start hook when the grant is missing. That is correct for autonomous
   financial execution.
3. `orchestrator.py::_supervise()` stops a runtime with a valid lease when
   authorization is invalid, for both `monitoring` and `autonomous` modes. A
   monitoring-only runtime would be stopped on the next tick while the grant is
   absent.
4. `host/pipeline.py::_runtime_gate()` already accepts `monitoring`, and
   `AutonomyRuntime.start("monitoring")` is supported without a grant. The
   execution pipeline also re-checks `mode == "autonomous"` before forwarding, so
   a monitoring runtime cannot submit a paper order.
5. However, `HostPipeline.cycle()` runs the full `hosted_tick()` path
   (monitoring → decision → execution). Monitoring mode must be explicitly
   defined as non-executing and covered at the host level before it is enabled.

**Conclusion at the audit:** separation was feasible but not safe to enable
without a distinct lifecycle, a supervision branch, and host-level tests.

### Resolution implemented on 2026-12-11

- `Lifecycle.MONITORING` and `OrchestratorHooks.start_monitoring` add a distinct
  non-financial start path. `_activate()` calls it only when authorization is
  missing and the hook exists; without the hook it still returns
  `awaiting_authorization`.
- `_supervise()` does not stop a valid monitoring lease just because the grant is
  absent. It still stops an autonomous runtime on invalid authorization.
- `Campaign._start_runtime(mode)` starts either mode and attaches the campaign's
  exact-scope authorization callback to the host pipeline. The callback checks
  the exchange, the current configuration/portfolio fingerprint and the live
  grant at execution time.
- `AutonomyPaperExecution` re-checks `mode == "autonomous"` first, then the
  callback. A revoked or expired grant raises `AUTHORIZATION_INVALID`; a missing
  or unreadable check raises `AUTHORIZATION_UNAVAILABLE`; all fail closed. Host
  tests assert that monitoring never calls the grant check and creates no order.
- `activation_mode` is persisted in autonomy schema v7 by an additive migration.
- This separation is not active live. The host is absent and no monitoring start
  was requested. No grant was created.

### Live PI-21 evidence

The live PM store now has 50 cycles and 2 positions. The latest three cycles
(`pmc_ff5f8923...`, `pmc_13780404...`, `pmc_c511a65a...`) completed at
2026-12-10T16:42:58Z with `trigger=scheduled`, `financial_mutation=false` and
`order_submission=false`. The cycle with a position (`XNSE:ACCEPT`) persisted
`evidence_score=23.0`, `assessment=insufficient_evidence`,
`quality.completeness=0.0`, explicit missing forecast/research/agent components,
and `evidence_provenance` naming the market-price time and risk authority. Its
`data_status` is `stale` (market price observed 2026-11-20). This is useful
Evidence Score persistence evidence, but it is **not** a host cycle and does not
prove host health or fresh market data.

The PM scheduler lease was held by `pm-scheduler-40040-f4ba6e0fd0` at 16:49:42Z
and expired at 16:52:42Z. The independent scheduler, not the absent host, is the
consistent source of these cycles.

### Recovery procedure (requires explicit approval)

Do not run this until the operator approves a safe window. The market is already
closed, which limits side effects, but approval is still required.

From `novamarket/`:

```bash
# 1. Read-only pre-check. Expect effective_status=stopped and pid_alive=false.
PYTHONPATH=src ../.venv/Scripts/python.exe -m novacontrol.novamarket.host status --config data/service.json

# 2. Start one detached host. The OS lock replaces the stale lock file.
PYTHONPATH=src ../.venv/Scripts/python.exe -m novacontrol.novamarket.host start --config data/service.json

# 3. Verify the new identity, heartbeat, API and absence of duplicates.
PYTHONPATH=src ../.venv/Scripts/python.exe -m novacontrol.novamarket.host status --config data/service.json
```

Expected side effects: `_recover` records `service.recovered` for the stale
`running` row, creates a new service identity and heartbeat, releases the stale
lock text, and starts normal host ticks. Missed schedules are journaled, not
replayed. No financial execution starts because no authorization exists. No
official ingestion is triggered by this recovery; normal scheduled work remains
subject to its existing time and provider gates.

Post-start checks must show a new PID (not 12808), port 8035 listening, a fresh
heartbeat, `effective_status=running`, `/health` and `/market/service/status`
healthy, and exactly one host process. Do **not** start a second host to "fix" a
failed start; the OS lock will refuse it.

Limitation: a successful autonomous lease renewal cannot be verified until a
runtime is actually started. That still requires the missing grant (not permitted
here). The new monitoring path does not need a grant, but it has not been run
against the live host. A host PI-21 cycle also cannot be forced for this check;
the independent PM scheduler is the source of the observed cycles. Automatic daily
operation is therefore **not declared restored** by a successful process start
alone.

### Financial and authorization integrity

Read-only check at 2026-12-11T05:12Z against the host stores:

| Store | Orders | Fills | Positions | Authorizations | Ledger entries | Wallets | Capital rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| XNSE | 0 | 0 | 0 | 0 | 4 | 3 | 1 |
| XBOM | 0 | 0 | 0 | 0 | 4 | 3 | 1 |

- No authorization was created, and no order or financial mutation was performed
  by this work.
- The live PI-21 cycle payloads explicitly report `financial_mutation=false` and
  `order_submission=false`.
- No wallet, ledger, position, capital or order record was changed by this work.
- No commit, push or deployment was made. The worktree remains dirty (207 entries)
  and the Evidence Score/activation changes remain uncommitted.
- The host process is still absent: PID 12808 is not present, port 8035 is closed,
  and the UI on 5175 is independent and alive. The raw `svc_state` row still says
  `running`; the derived status is the authority.

## Tests and checks

Commands were run from `novamarket/` with `PYTHONPATH` set to `src`:

| Check | Result |
| --- | --- |
| `pytest tests/test_novamarket_at04.py tests/test_novamarket_host_pipeline.py` | **53 passed** in 65.05 s |
| `pytest tests/test_novamarket_at02.py tests/test_stage_c_remediation.py` | **107 passed** in 26.91 s |
| Host lifecycle + pipeline + orchestrator + lease + AT-04 + AT-06 + PI-12 + AT-02 + schema + PI-21 + AT-06 end-to-end + autonomous preparation | **436 passed, 3 subtests passed** in 209.77 s |
| `mypy --no-incremental` on the four changed source modules | passed, no issues |
| `git diff --check` | clean |
| Full `ruff check` on the changed modules | 79 findings, mostly pre-existing style rules. A critical-only check finds 3 pre-existing forward-reference annotations in `service.py`, unrelated to this change. |

The earlier lease-degradation failure is fixed. `test_expired_lease_marks_the_persisted_row_degraded`
now stops its 0.05 s background keeper before it forces expiry, so the persisted
`degraded` transition is deterministic. It passes in the 436-test run.

Added tests cover:

- 09:00/pre-open premarket runs without financial authorization.
- Missing authorization does not block premarket or market-open readiness.
- Missing authorization still blocks autonomous runtime start and execution.
- A late grant activates without repeating premarket or the runtime start.
- Monitoring activation starts without a grant, survives supervision, and is
  refused for execution with `runtime_not_autonomous` before the grant is read.
- Revoked, missing and unreadable authorization checks fail closed at the
  execution gate; all leave the order count at zero.
- `HostPipeline.set_authorization` forwards the exact-scope callback to the open
  service.
- Disabled runtimes with no lease no longer emit renewal-failure events; an active
  runtime without a lease still reports failure.
- Lease transition events are first failure, recovery, later failure.
- Status separates raw and effective service state (`raw_status`,
  `effective_status`, `status_reconciled`, `status_reason`).
- `activation_mode` migrates additively to schema v7.
- Duplicate forecast observations do not raise the score.
- Missing, stale, provider-failure and fixture/replay evidence are explicitly
  penalized or excluded.
- Directional conflict is visible and penalized.
- Score components sum to the raw score; final score and provenance are stable.

Not run: the full repository suite, browser/end-to-end tests, and a frontend build.
No frontend source was changed. A live host restart was deliberately not done.

## Watchdog design (not active)

**Status:** design only. No watchdog code, task, service or automatic restart was
installed or enabled.

**Goal:** detect an absent host within one minute and notify the operator. Do not
restart automatically in the first version.

**Proposed design:**

1. A separate lightweight process, outside the host and the UI, runs every 30 s.
2. It reads the host status through the supported read-only path. It treats the
   derived status, not the raw `svc_state` row, as authority. The health signal is:
   process present, port 8035 listening, fresh heartbeat (age under 60 s), and one
   service identity.
3. After two consecutive failed checks, it writes one alert with the last
   heartbeat, PID presence, port state and the last host error. It does not touch
   the lock, the database or the runtime.
4. It de-duplicates alerts until the host recovers. It never starts a second host.
5. Automatic restart stays disabled. A later version may ask for an
   operator-approved restart policy, with a bounded retry count, a safe-window
   check, a single-instance lock check, and a journal entry. It must never create
   or renew a financial grant.
6. Acceptance tests: a stopped host produces one alert; a live host produces none;
   a stale raw row with no process produces an alert; two watchdog instances do
   not create two restarts.

**Why not active:** the host root cause is unknown, and an automatic restart could
mask a repeated crash. The operator must first approve a manual recovery and
observe one clean start.

## Remaining operator actions

1. **Approve and perform a safe host recovery.** PID 12808 is absent, API 8035 is
   down, and `service_status` correctly derives `effective_status=stopped` from
   the stale `running` row. The cause of the exit remains **UNKNOWN**; no crash,
   reboot, stop request or resource event explains it. Use the recovery procedure
   above only in an operator-approved safe window. This work did not start the
   host and does not have approval.
2. **Create a recurring paper-only authorization** only if autonomous paper
   decision cycles are wanted. The scope must name the exchanges, portfolios,
   instruments, and the current strategy/risk/execution fingerprints. The
   authorization table is empty. This report does not create it.
3. Monitoring-only runtime separation is implemented in source and tested but is
   not active live. It starts only when the orchestrator passes
   `start_monitoring`. A live trial still needs an operator-approved host window.
4. No market-data credential or exchange-session action is required from the
   evidence available here. If a future premarket probe reports a provider
   blocker, fix that blocker specifically; do not treat it as a financial grant.
5. Approve or reject the watchdog design above. Do not activate automatic restart
   before the host has one clean, observed manual recovery.

## Next scheduled cycle

### While the host remains down

- No scheduled cycle runs. API 8035 is not listening.
- The host store is stale (`status=running`, last heartbeat 08:11:55Z). Do not
  treat it as a live service.
- No runtime start, order or financial mutation occurs.

### After a safe host start with these changes

- 09:00: premarket preparation runs automatically; `operational_ready=true`.
- 09:15: market-open transition is classified.
- 09:30: market-open readiness runs even when the grant is missing;
  `activation_ready=true` (operational), `authorization_ready=false`,
  `financial_execution_ready=false`, blocker `authorization:MISSING`.
- During the session: premarket analysis and scheduled PI-21 reviews continue. The
  autonomous runtime does not start without the grant.
- 15:30: close transition and reconciliation follow the existing path.
- 18:00: scheduled ingestion follows the existing provider and safety rules. No
  duplicate import is triggered by this work.
- If a valid recurring paper-only grant is present, the runtime starts after the
  operational checks and `financial_execution_ready` becomes true. If it is absent,
  only the financial-execution stages stay blocked.

**Acceptance statement (PARTIAL):** the code and isolated tests support the
corrected behavior, including the monitoring/execution separation and the
fail-closed authorization gate. The host was not restarted by this work; it is
still absent, so live host acceptance is not claimed. Operator approval is still
required for a recovery start. A successful start alone will not prove autonomous
lease renewal, because no runtime authorization exists. A monitoring start can be
observed without a grant, but it was not run live.

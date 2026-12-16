# Evidence Score and Automatic Activation — Defect Register — 2026-12-10

## Register rules

- A defect is a behavior visible in the current code or records, not a guess.
- “Fixed in source” means isolated tests pass; it does **not** mean the running
  host has loaded the change.
- The running host was not restarted. Live behavior below is the behavior of the
  old process unless stated otherwise.
- Severity: **High** can hide missing evidence or block the daily cycle;
  **Medium** can mislead an operator or weaken explainability; **Low** is
  presentation or recovery polish.
- Register updated 2026-12-11. ES-14, ES-18, ES-19 and ES-20 have source fixes.
  ES-17 has a design only. ES-15 and ES-16 still need operator action.

## Summary

| ID | Severity | Defect | Status |
| --- | --- | --- | --- |
| ES-01 | High | Duplicate observations from one model could inflate forecast consensus | Fixed in source |
| ES-02 | High | Missing forecast had no explicit score penalty | Fixed in source |
| ES-03 | High | Missing freshness was reported as `fresh` | Fixed in source |
| ES-04 | High | Provider failure was not part of the score | Fixed in source |
| ES-05 | High | Fixture/replay forecasts could be counted as live | Fixed in source |
| ES-06 | Medium | Research/agent conflicts were not penalized or clearly visible | Fixed in source |
| ES-07 | Medium | No component-level score explanation | Fixed in source |
| ES-08 | Medium | No observation-time provenance for agent evidence | Fixed in source |
| ES-09 | Medium | Cycle analytics had no evidence-quality summary | Fixed in source |
| ES-10 | High | `activation_ready` combined operational and financial readiness | Fixed in source |
| ES-11 | High | Market-open readiness was skipped when authorization was missing | Fixed in source |
| ES-12 | Medium | Missing start path could set `activation_ready=true` | Fixed in source |
| ES-13 | Low | Awaiting-authorization state had no `next_action_at` | Fixed in source |
| ES-14 | Medium | Runtime monitoring shares the autonomous start gate | Fixed in source; not active live |
| ES-15 | High | Host exited after baseline and has not loaded the corrected code | Open, operator action |
| ES-16 | High | No recurring paper-only authorization exists | Open, operator action |
| ES-17 | High | No external watchdog or automatic restart after an abrupt host exit | Design complete; not active |
| ES-18 | Medium | Disabled runtimes emit a `lease.renewal_failed` event on every tick | Fixed in source |
| ES-19 | Medium | Raw `svc_state` can remain `running` after an abrupt exit | Fixed in source; live row remains stale |
| ES-20 | Medium | Lease-degradation test races its background lease keeper | Fixed, test deterministic |

## Evidence Score defects

### ES-01 — Duplicate observations could inflate the consensus

**Severity:** High  
**Evidence:** `_forecast_consensus` counted every actionable row. `model_count`
was distinct by model id, but expected return and agreement used every duplicate
row. A provider retry or repeated observation could therefore change the
consensus without new independent evidence.  
**Fix:** Keep one latest row per `(model, model_version, horizon)`. Record
`duplicate_rows_removed`. Test: duplicate INFY rows leave the score at 92.0 and
remove one row.

### ES-02 — Missing forecasts were not explicitly penalized

**Severity:** High  
**Evidence:** with no forecast, the score could still receive research and agent
credits and remain near the neutral base. The historical `XNSE:ACCEPT` record
scored 42.0 while it had no valid forecast.  
**Fix:** add `quality.forecast_missing` at −10, keep the direction/uncertainty
penalty, and mark `forecast` under `evidence_quality.missing_components`. Test:
missing INFY forecast drops to 48.0; the fully missing historical shape is 23.0
and remains `insufficient_evidence`.

### ES-03 — Missing freshness defaulted to “fresh”

**Severity:** High  
**Evidence:** the old freshness expression returned `fresh` when no
`data_freshness` state existed. Absence of evidence looked like positive evidence.  
**Fix:** return `unknown` when neither an explicit state nor a usable age exists.
Apply −3 for unknown freshness and −4 for stale/delayed. Record the observation
time. Test: stale forecast is rejected and marked under `stale_components`.

### ES-04 — Provider failure was not a score input

**Severity:** High  
**Evidence:** `EvidenceBook.errors` fed `data_status` and warnings only. A failed
forecast provider could leave a position score unchanged.  
**Fix:** add `quality.provider_failure`, −6 per reported source up to −12, and
expose `provider_errors` on every score. Test: a forecast provider exception
lowers INFY from 92.0 to 42.0 and prevents `strong_position`.

### ES-05 — Fixture/replay evidence could masquerade as live

**Severity:** High  
**Evidence:** the old consensus accepted any valid forecast row, with no check
for fixture, replay, synthetic or test provenance.  
**Fix:** exclude rows marked `fixture`/`replay`, `source_kind` fixture/replay/
synthetic/backtest/test, or freshness state fixture/replay. Record
`non_live_rows_excluded` and `quality.forecast_non_live`. Test: fixture INFY
forecast is unavailable and scores 48.0, not 92.0.

### ES-06 — Directional conflicts were not visible in the score

**Severity:** Medium  
**Evidence:** TCS had a downward forecast, bullish PI-19 research and a buy
PI-17 action. The old score was 42.0 and the contradiction listed only the
forecast direction. The score did not record the cross-source conflict.  
**Fix:** detect forecast/research/agent direction disagreement and apply
`quality.directional_conflict` at −6. Record the conflict names and add the reason
to contradictory evidence. Test: TCS is 36.0 and lists `directional_evidence`.

### ES-07 — Score was a number without component reasons

**Severity:** Medium  
**Evidence:** the old payload exposed `evidence_score` and narrative support/
contradiction lists, but no per-component delta or raw/final/clamped state.  
**Fix:** add `evidence_score_breakdown` with base, components, delta sum, raw
score, final score and clamp flag. Add `evidence_quality.completeness` and
`component_deltas`. Test: components sum to the raw score; final score matches
`evidence_score`.

### ES-08 — Agent evidence had no observation time

**Severity:** Medium  
**Evidence:** `_agent_view` read action and confidence but not `observed_at`,
`as_of`, `created_at` or `updated_at`. A stale decision could look current.  
**Fix:** read the available timestamp, penalize a decision older than 48 h, and
penalize a missing timestamp by −2. The canonical fixture now supplies an
observation time. `evidence_provenance` carries the agent decision id and time.

### ES-09 — Cycle analytics had no evidence-quality summary

**Severity:** Medium  
**Evidence:** the live cycle analytics did not include an evidence-quality object;
operators could see scores but not missing, stale, conflict or duplicate counts.  
**Fix:** add `analytics.evidence_quality` with average/minimum/maximum score,
scored observations, per-observation quality, component totals, missing/stale/
conflict counts, duplicate removals and non-live exclusions.

## Activation and readiness defects

### ES-10 — `activation_ready` mixed operational and financial readiness

**Severity:** High  
**Evidence:** `_activate` returned before market-open readiness when the grant was
missing, and `activation_ready` was only set after authorization plus start. A
false value could mean either “operational data is not ready” or “financial
permission is absent”. Both exchanges showed false with a ready premarket.  
**Fix:** define `activation_ready` as operational activation readiness. Add
independent `operational_ready`, `authorization_ready`,
`financial_execution_ready` and `readiness_blockers` fields. The runtime start
remains gated. Test: missing grant at 09:35 gives operational and activation ready
true, authorization and financial ready false, blocker `authorization:MISSING`.

### ES-11 — Market-open readiness was skipped without authorization

**Severity:** High  
**Evidence:** the old `_activate` checked authorization first and returned
`awaiting_authorization`, so quote and market-open readiness never ran. The
operator could not tell whether the exchange was operationally ready.  
**Fix:** run the non-financial market-open probe first; only then return for the
missing grant. Test: missing authorization calls `market_open` once and starts
nothing.

### ES-12 — Missing start path could report activation ready

**Severity:** Medium  
**Evidence:** the `start is None` branch saved `activation_ready=true` while
refusing activation.  
**Fix:** save `activation_ready=false` and report the missing start path. The
runtime cannot be reported ready when no start path exists.

### ES-13 — No retry time while awaiting authorization

**Severity:** Low  
**Evidence:** the awaiting-authorization state had `next_action_at = None`, so the
status showed no next attempt.  
**Fix:** set `next_action_at` one minute ahead. This is display/recovery
information only; it does not create a grant or start a runtime.

### ES-14 — Monitoring runtime still shares the autonomous start gate

**Severity:** Medium  
**Status:** Fixed in source; not active live  
**Evidence:** `campaign.py` started the runtime as `autonomous`; `_supervise`
stopped a valid monitoring/autonomous lease when authorization was absent.
Premarket and PI-21 paper analysis already ran without the grant, but a
monitoring-only runtime start was not separated.  
**Fix:** `Lifecycle.MONITORING` and `OrchestratorHooks.start_monitoring` add a
distinct start path. `_activate()` uses it only when authorization is missing and
the hook exists; without the hook it still returns `awaiting_authorization`.
`_supervise()` keeps a valid monitoring lease without a grant and still stops an
autonomous runtime with invalid authorization. `Campaign._start_runtime(mode)`
starts either mode and attaches the exact-scope grant callback to the host
pipeline. `AutonomyPaperExecution` refuses any mode other than `autonomous` with
`runtime_not_autonomous` before it reads the callback, and then fails closed on a
revoked, expired, missing or unreadable grant. `activation_mode` is persisted by an
additive schema v7 migration. Tests assert monitoring starts without a grant,
survives supervision, never calls the grant check and creates no order.  
**Not active live:** the host is absent and no monitoring start was requested. No
grant was created. The live store does not have the `activation_mode` column yet;
the additive migration runs when the host next opens it.

### ES-15 — Host exited after baseline and has not loaded the corrected code

**Severity:** High  
**Status:** Open, operator action  
**Evidence:** PID 12808 was alive at the baseline. At the final check it was
absent, API 8035 was not listening, and the UI on 5175 still returned 200. The
host store says `running` with a last heartbeat of 2026-12-10T08:11:55.592813Z.
`service_status` correctly derives `effective_status=stopped`, `pid_alive=false`,
heartbeat age about 75,700 s (2026-12-11T05:12Z). No host process, replacement
process, or 8035 listener exists. There is no stop request or stop event; the last stop
request is 2026-12-07T14:36:50Z. There was no reboot (last boot 2026-12-09
05:45:27 local), no Python crash/WER event, and no resource-exhaustion or bugcheck
event. The System log records exit from Modern Standby at 13:41:11 local, 44 s
before the last heartbeat; this is temporal proximity only. The cause remains
**UNKNOWN**; the pattern is consistent with an abrupt external termination but is
not proven. This work did not stop or restart the host. Because the process serves
the code loaded at start, the corrected code was not active in PID 12808.  
**Action:** use the approved recovery procedure in the remediation report. Start
the host at a safe time outside an active session and an official ingestion
window. Do not treat the stale `running` row as a live service.

### ES-16 — No recurring paper-only authorization exists

**Severity:** High  
**Status:** Open, operator action  
**Evidence:** both current `autonomy_session_state` rows have an empty
authorization id and the exact error
`no recurring paper-only authorization is stored; the runtime may not start`.
The `autonomy_authorization` table has zero rows.  
**Action:** if autonomous paper cycles are required, create a recurring paper-only
grant with the current exchange, portfolio, instrument and configuration
fingerprints. Do not create it automatically. If paper cycles are not required,
leave it absent; premarket and analysis still run.

### ES-17 — No watchdog or automatic restart after an abrupt exit

**Severity:** High  
**Status:** Design complete; not active  
**Evidence:** PID 12808 disappeared and no replacement host started. The Windows
task `NovaMarket` had last run on 2026-12-09 with result `0xC000013A` and no next
run, so it is not a watchdog. No OS-level restart policy or external supervisor
holds the service lock. The host stayed down for more than twenty hours while the
DB row remained `running`.  
**Impact:** an unattended daily cycle can be missed indefinitely after a crash or
forced exit. The operator must notice the stale heartbeat and start it manually.  
**Action:** the remediation report now contains a design for a separate 30 s
read-only checker with de-duplicated alerts and no automatic restart. No code,
task, service or restart policy was installed. Do not start a second host; the OS
lock must remain the single-instance authority.

### ES-18 — Disabled runtimes emit per-tick lease failures

**Severity:** Medium  
**Status:** Fixed in source  
**Evidence:** 327 `lease.renewal_failed` events, all with
`{"renewed":{"XBOM":false,"XNSE":false}}`. The current-host clusters are
2026-12-10T04:14:22Z–05:36:07Z (323 events) and 08:11:22Z–08:11:55Z (3 events).
Both `autonomy_runtime` rows are `mode=disabled`, `runtime_state=stopped`,
`owner_id=''`, `lease_expires_at=NULL`. `AutonomyRuntime.heartbeat()` returns
false immediately with no token or disabled mode. The supervisor intended one
transition record (`_lease_failure_active`) but recorded one per tick.  
**Impact:** operators can mistake expected no-lease noise for a real lease loss,
and the repeated rows hide a genuine loss. It is not evidence of multiple hosts
and did not cause the process exit.  
**Fix:** `Campaign.heartbeat()` does not call a disabled runtime that holds no
lease, and does not record a renewal failure for it. An active runtime without a
lease still reports failure. Tests cover the disabled case and the transition
sequence: first failure, recovery, later failure. Historical events remain in the
journal; they are not rewritten.

### ES-19 — Raw `svc_state` can remain `running` after abrupt exit

**Severity:** Medium  
**Status:** Fixed in source; live row remains stale  
**Evidence:** `svc_state` still reports `status=running`, `pid=12808`, heartbeat
08:11:55Z. The derived `service_status` reports `stopped` because `pid_alive` is
false. Any consumer that reads the raw row without the derived check can present
a dead service as live.  
**Impact:** direct DB reads, cached pages or scripts can report a false healthy
state.  
**Fix:** `ServiceStatus` now keeps the stored status as `raw_status`, derives
`effective_status` from process and heartbeat evidence, and exposes
`status_reconciled` and `status_reason`. The public status path uses the effective
status. The raw row is preserved as history, so the live row still says `running`
until a recovery reconciles it. Do not treat that row as proof of life.

### ES-20 — Lease-degradation test races its keeper

**Severity:** Medium  
**Status:** Fixed, test deterministic  
**Evidence:** `LeaseKeeperTests.test_expired_lease_marks_the_persisted_row_degraded`
failed in the focused run and when run alone. The test forced the lease into the
past while a 0.05 s keeper was running; the keeper could recover or renew between
`heartbeat()` returning false and the row assertion. A manual run with the keeper
not started persisted `runtime_state=degraded` and the expected `last_error`.  
**Impact:** the failure was not evidence that the host lost a valid lease, but it
weakened confidence in the lease regression suite.  
**Fix:** the test stops the keeper before it forces expiry, then asserts the
persisted `degraded` row and `last_error`. It passes in the 436-test focused run.

## Non-defects and distinctions

- **Market-data provider access is not the missing permission.** Premarket passed,
  the baseline PI-21 cycle completed with data available, and no provider error was
  recorded. The later 16:42Z audit cycles report stale stored data; that is a
  freshness limitation, not a financial-grant failure. Deferred quote diagnostics
  before the open are expected.
- **Exchange session authorization is not missing.** Both calendars are verified
  and both exchanges classify as `OPEN`.
- **Paper decision evaluation is not blocked by the grant.** Premarket evaluation
  and scheduled PI-21 reviews already run without it.
- **Financial execution is not authorized.** No order, transfer, ledger mutation,
  wallet change or live trade was attempted.

## Verification evidence

| Check | Result |
| --- | --- |
| AT-04 + host pipeline focused run | **53 passed** in 65.05 s |
| AT-02 + Stage C schema/migration run | **107 passed** in 26.91 s |
| Host + pipeline + orchestrator + lease + AT-04 + AT-06 + PI-12 + AT-02 + schema + PI-21 + AT-06 end-to-end + autonomous preparation | **436 passed, 3 subtests passed** in 209.77 s |
| `mypy --no-incremental` on the four changed source modules | clean |
| `git diff --check` | clean |
| Full `ruff check` on the changed modules | 79 findings, mostly pre-existing style rules; critical-only check has 3 pre-existing forward-reference findings in `service.py` |
| Read-only live store audit | PID absent, 8035 closed, 0 orders/fills/positions, 0 authorizations |

The full repository suite, browser tests and a frontend build were not run. No
frontend source changed. Live host acceptance is not claimed. ES-20 now passes in
the 436-test run. The pre-existing worktree has 207 dirty entries; no commit, push
or deployment was made.

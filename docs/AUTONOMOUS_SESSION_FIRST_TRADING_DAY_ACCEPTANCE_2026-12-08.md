# NovaMarket — First Unattended Trading-Day Acceptance

**Target date:** Tuesday 8 December 2026 (NSE/BSE trading day)
**Prepared:** 7 December 2026, ~20:55 IST
**Worktree:** `novamarket/` on `feature/novamarket` (uncommitted)
**Report status:** **PREPARED — NOT YET OBSERVED**
**Verdict:** **PENDING.** No PASS, PASS WITH LIMITATIONS, PARTIAL or FAIL is claimed before the 8 December events occur.

---

## 1. Purpose and honest scope

This document prepares the first complete unattended trading-day lifecycle:

```
08:45 monitor starts
09:00 premarket wake and automatic preparation
09:15 exchange session opens
09:30 activation target (policy)
09:00–12:00 operator in class; no interaction
15:30 close, stop and reconciliation
18:00+ official end-of-day ingestion window
20:00 monitor stops and writes its summary
```

The operator is unavailable from 09:00 to 12:00 IST. Nothing in this campaign requires a manual refresh, readiness evaluation, proposal preparation, approval, session trigger or UI interaction during that window. The persistent host remains the only scheduler; the acceptance observer is read-only.

**Nothing in this document is evidence that the 8 December lifecycle ran.** Every observation must be filled from the monitor's timestamped output after the events.

---

## 2. Runtime state at preparation

| Item | Verified value |
|---|---|
| API | `127.0.0.1:8035`, PID **22732**, health **200**, instance `2ecd04fb4c624b51bb826fe8b73ba301`, UI version `cd63315e8459`, started `2026-12-07T14:45:31Z` |
| UI | `127.0.0.1:5175`, PID **19412**; actual Service page rendered Running and “Next session 08 Dec 2026, 09:15 am” |
| Host | PID **16556**, `service_id svc_16556_1796654468`, started `2026-12-07T14:41:08Z`, heartbeat current, `effective_status: running` |
| Host lock | `data/service/service.lock` held by the running host; no duplicate host or scheduler |
| Next persisted operation | `next_session` at `2026-12-08T03:45:00Z` = **09:15 IST** |
| Autostart | Windows task `NovaMarket`, state Ready, logon trigger, interactive only |
| Host store | `data/service/xnse/novamarket.sqlite3`, `data/service/xbom/novamarket.sqlite3` |
| 2026-12-08 sessions | XNSE and XBOM both `is_trading_day: true`, **09:15–15:30 IST** |
| Trading authorization | **None.** Both exchanges report `allowed: false`, code `MISSING`. Expected to fail closed. |
| Financial baseline | Both host stores: 0 authorizations, 0 orders, 0 fills, 0 execution intents, 0 proposals |

Machine preconditions checked: the active power scheme has **sleep after AC = never** and **sleep after DC = never**; hibernate after DC is 57,600 s (16 h). The observer additionally requests `ES_SYSTEM_REQUIRED | ES_CONTINUOUS` while it runs, so idle sleep does not stop the host.

Pre-campaign evidence:

- `.runtime/nvm-final/acceptance-2026-12-08/preflight.json`
- `.runtime/nvm-final/acceptance-2026-12-08/pre-campaign-db.json`
- existing `.runtime/nvm-final/final-remediation-last.json` (7 December reconciliation)

No service was restarted, stopped or replaced while preparing this campaign.

---

## 3. What is implementation-verified (not a runtime claim)

| Behaviour | Evidence |
|---|---|
| Premarket wake is **09:00 IST** and activation target is **09:30 IST** | `autonomy/market_status.py`: `PREMARKET_WAKE = 09:00`, `ACTIVATION_TARGET = 09:30`, `NORMAL_CLOSE = 15:30` |
| The persistent host ticks every 15 s and classifies the exchange before acting | `host/supervisor.py`, `autonomy/orchestrator.py` |
| At `PRE_OPEN` the orchestrator runs premarket readiness, refresh and conditional proposal preparation | `SessionOrchestrator._tick_one` premarket branch |
| Activation without a stored authorization is refused, not fabricated | `Campaign` authorization check returns `MISSING`; no automatic approval path |
| A closed session reconciles once; a recorded reconcile is a no-op until the 18:00 ingest window | `_close_and_reconcile`, regression-tested on 7 December |
| Official ingest is attempted only at/after **18:00 IST**, with deferred/backoff outcomes not re-emitted as new events | `orchestrator.py` ingest branch |
| Duplicate action keys are prevented by the durable per-day action key | `autonomy_session_actions` primary key; preflight duplicate count 0 |

These are code and test facts. They do **not** prove that the 8 December ticks occurred.

---

## 4. Scheduled campaign

All times IST. The exchange calendar is authoritative; 8 December is a verified trading day for both MICs.

| Time | Expected operation | Who acts |
|---|---|---|
| 08:40 | Windows task `NovaMarketAcceptanceMonitor` starts the detached observer | OS task; no operator |
| 08:45 | Observer begins one read-only sample per minute | Observer |
| 09:00 | Host tick classifies `PRE_OPEN`; automatic premarket refresh/readiness; proposals only if readiness permits | Host |
| 09:15 | Session opens (`OPEN`); no new decisions before the activation target | Host |
| 09:30 | Activation target. With no authorization, activation must be withheld/fail closed | Host |
| 09:00–12:00 | Operator in class. No UI interaction, refresh, approval or trigger | Nobody |
| 15:30 | Session close; stop and reconcile once per exchange | Host |
| 18:00+ | Official bhavcopy ingestion window; bounded retries/backoff | Host |
| 20:00 | Observer stops, writes `end.json` and `summary.json` | Observer |
| 12:00+ and after 20:00 | Evidence review; fill this report from recorded facts | Operator |

The host's persisted `next_operation` is **09:15** because that is the next session boundary; the 09:00 premarket is phase-driven by the 15-second host tick, not a separate scheduler entry. No second wake mechanism was added.

---

## 5. Monitoring implementation

### 5.1 Limitation found

There was no existing acceptance runner that could observe the whole 08:45 → 20:00 lifecycle after the terminal closed. The 7 December acceptance used one-shot `capture_api.py` and `db_snapshot.py` scripts; they do not run unattended, sample continuity, or detect state changes. The host itself exposes durable state but does not write an acceptance journal.

### 5.2 Smallest safe correction

Two observer-only scripts were added:

| File | Purpose |
|---|---|
| `scripts/novamarket_acceptance_monitor.py` | Read-only sampler and evidence writer |
| `scripts/start_novamarket_acceptance_monitor.py` | Detaches the observer and writes `monitor.pid` |

The observer:

- opens every SQLite database with `mode=ro`;
- calls only the unauthenticated `GET /health`; no service-control, approval, proposal, order or wallet endpoint;
- never writes to a database, never invokes the host, never creates a scheduler;
- samples every 60 s, appends and `fsync`s `samples.jsonl`;
- writes `timeline.jsonl` only on state changes and failures;
- writes `start.json`, `end.json`, `summary.json` with a before/after financial diff;
- requests `ES_SYSTEM_REQUIRED | ES_CONTINUOUS` on Windows and releases it at exit;
- handles SIGINT/SIGTERM/SIGBREAK and finalises evidence.

### 5.3 Detached test (harmless disposable check)

| Check | Result |
|---|---|
| Foreground smoke test | 5 samples, exit 0, valid summary |
| Detached launcher test (`detached-test2`) | launcher PID exited; observer PID **32332** alive after 25 s; **10** samples written over the test window; process ended at `--until`; `summary.json` written |
| Scheduled-task self-test (`tests/task-test`) | temporary `NovaMarketAcceptanceMonitorSelfTest` task ran the same action under Task Scheduler, result **0**, **6** samples, `summary.json` written; task then removed |
| Evidence persistence | `samples.jsonl`, `timeline.jsonl`, `start.json`, `end.json`, `summary.json` all present |
| Clean end | exit 0, finalise path wrote the summary and released the keep-awake request |
| Finance during test | `stable_unchanged: true`; no authorization, order, fill or ledger movement |

Test output is disposable and lives under `.runtime/nvm-final/acceptance-2026-12-08/tests/`; it is not campaign evidence. The temporary self-test task no longer exists.

### 5.4 Scheduled launch

A one-shot Windows task was registered:

- name: `NovaMarketAcceptanceMonitor`;
- next run: **08-12-2026 08:40:00** local (IST);
- action: `.venv\Scripts\python.exe scripts\start_novamarket_acceptance_monitor.py ...`;
- working directory: the NovaMarket root;
- `WakeToRun: true`, `StartWhenAvailable: true`, allowed on battery, does not stop on battery, `IgnoreNew`;
- principal: current user, interactive, limited.

This task launches an observer only. It is not a trading scheduler and cannot start, approve, prepare or execute a session.

Output directory: `.runtime/nvm-final/acceptance-2026-12-08/`

---

## 6. Evidence to collect on 8 December

| Requirement | Evidence location |
|---|---|
| Host/API continuity | `samples.jsonl` → `host.pid`, `heartbeat_age_seconds`, `effective_status`; `api.ok`, `instance_id` |
| Premarket wake and preparation | `exchanges.<MIC>.state.premarket_ready`, `recent_actions` (`premarket`), `preparation` |
| NSE and BSE readiness separately | Per-MIC `preparation.readiness.counts`, `reasons`, `verdict` |
| Calendar classification | `preflight.json` calendar and each sample's `state`/`phase` |
| Data freshness and daily-bar completeness | `data.latest_bar`, `bars_for_trading_date`, `fixture_bars`; readiness `daily_bar_completeness.*` |
| Scheduled session lifecycle | `lifecycle`, `started_at`, `activated_at`, `closed_at`, `reconciled_at` |
| Authorization enforcement | `counts.autonomy_authorization`, `authorization_check`, `authorizations` |
| Close and reconciliation | `recent_actions` `reconcile`; `host.reconciliation` |
| EOD ingestion | `recent_actions` `ingest_official`; `host.ingestion` |
| Duplicate-event prevention / durable claims | `duplicate_action_keys`, `reconciliation_events_delta`, unique action keys |
| Actual Service UI state | `latest.json` is the exact status payload the Service page renders; an actual screenshot is taken during the 12:00+ review (the observer is headless) |
| Financial identity before/after | `start.json`, `end.json`, `summary.financial.stable_unchanged`; `pre-campaign-db.json`; post-campaign `db_snapshot.py` |

The financial check treats these as immutable: wallets, wallet transactions/idempotency, ledger entries, portfolio capital, execution orders/fills/reservations, and authorizations. Positions and valuations are recorded separately because marks may move with the market; proposals/intents are workflow evidence, not financial mutations.

---

## 7. Authorization and financial safety

- No trading authorization is stored. The campaign does **not** create one.
- No approval gate is bypassed.
- No order, fill, cancellation, wallet, balance, capital, position, ledger or broker operation is initiated by the campaign or the observer.
- A `MISSING` authorization at 09:30 is **correct enforcement**, not a defect.
- If any financial table changes without a corresponding fill, the summary marks `stable_unchanged: false` and the report must be classified **FAIL** pending explanation.
- The observer has no authenticated API credential and no write path.

---

## 8. Classification rules for the actual result

The report will be completed only after 20:00 on 8 December.

- **PASS** — the full scheduled lifecycle is observed and any permitted authorized operations completed.
- **PASS WITH LIMITATIONS** — automatic premarket work and the 15:30/18:00 lifecycle are observed, but activation was correctly withheld for missing authorization, or a documented external limitation (data publication, exchange calendar, machine availability) prevented full activation.
- **PARTIAL** — one or more important automatic operations failed or could not be verified (for example premarket did not run, reconciliation did not occur, EOD ingestion did not complete).
- **FAIL** — a reproducible software defect, an unauthorized action, or a financial safety invariant violation.

A readiness block caused by missing/stale daily bars is an operational limitation, not automatically a code defect. A `MISSING` authorization is not a failure. A financial mutation without a fill is a failure.

---

## 9. Operator actions before 08:45

1. Keep the laptop **powered on, logged in, and the lid open** (or otherwise prevent lid-close sleep). Sleep on AC/DC is disabled, but a closed lid still suspends the machine.
2. Do not stop, restart, replace or manually tick the host. Do not run premarket refresh, readiness, proposal or session actions.
3. Do not grant a trading authorization for this acceptance. The expected outcome is a fail-closed activation.
4. Leave the terminal closed if desired; the observer is launched by the Windows task, not by the terminal.
5. At 12:00 or later, review `.runtime/nvm-final/acceptance-2026-12-08/latest.json` and `timeline.jsonl`; after 20:00 review `summary.json`.

---

## 10. Known limitations and blockers at preparation

| Limitation | Effect |
|---|---|
| No trading authorization | Activation will be withheld at/after 09:30. Expected safe behaviour. |
| Machine must stay awake/logged in | Lid close or logoff stops the host and observer. Not software-controllable from the observer. |
| Readiness evidence from 6 December is blocked on `daily_bar_completeness` | The 8 December 09:00 run may prepare successfully or may block on the same class of data condition. Either outcome must be reported from actual evidence. |
| Observer is headless | Actual Service UI screenshot must be taken during the 12:00+ review; the observer records the exact payload the page renders. |
| OneDrive-hosted project | Sync can delay file writes; the observer uses local files and `fsync`, but sync is not evidence. |
| No historical report recovery | The original 2026-12-06 sections 1–7 remain unrecoverable; see `NOVAMARKET_DOCUMENTATION_RECOVERY_REPORT_2026-12-07.md`. |

---

## 11. Result (to be completed from 8 December evidence)

**Verdict:** PENDING — NOT YET OBSERVED.

To complete this section, record:

- first and last sample timestamps, sample count and any gaps;
- exact premarket action time/outcome for XNSE and XBOM, with readiness counts and blockers;
- session open/activation/close/reconcile timestamps;
- authorization verdict and proof no grant was created;
- EOD ingestion time, row counts and outcome;
- duplicate action-key and reconciliation-event deltas;
- financial before/after diff and whether any unauthorized mutation occurred;
- the Service page screenshot and any browser errors;
- any operation that was scheduled but did not occur.

No statement in this section may be written before the corresponding evidence exists.

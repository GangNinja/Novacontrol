# NovaMarket autonomy core remediation — 2026-12-10

**Scope:** NM-AUD-01 to NM-AUD-04 from the live audit.

**Status:** software remediation and isolated acceptance are complete. Live
acceptance is **PASS WITH LIMITATIONS**: a fresh API and host were started and
observed in a safe window (`runtime_actions=false`). Daily autonomy is **not**
claimed; host-operated cycles and official bar apply were not run.

## 1. Baseline and safety

The audit found four High defects:

| ID | Finding |
|---|---|
| NM-AUD-01 | The 60-second autonomy lease expired during normal 55–63 second monitoring cycles. The runtime row said `running` while the API computed `degraded`. |
| NM-AUD-02 | Portfolio-management (PM) scheduled work was hosted by the API tick and gated by the autonomy lease, so a bad monitoring lease silently disabled PM. |
| NM-AUD-03 | Decision runs did not fire automatically; the UI showed old success and did not expose a stale source cycle. |
| NM-AUD-04 | Official NSE/BSE bars were written only to the host stores; ranking and decision consumers read the API store. |

Safety rules used for this remediation:

- Work stayed in `novamarket/`; existing uncommitted and untracked files were
  preserved.
- The persistent host and API were not stopped, started or restarted by this
  work.
- No ingestion, catch-up import, authorization, order, fill, transfer or wallet
  mutation was performed.
- No migration was run. The only schema addition is a new `IF NOT EXISTS`
  PM scheduler-lease table, created when the PM store next opens.
- All financial checks were read-only.

## 2. Root causes

### NM-AUD-01 — lease starvation

`AutonomyRuntime._run_discovery` ran the discovery cycle on the API event loop.
The async heartbeat slept on that same loop. A discovery stage that took 55–63
seconds starved the heartbeat. `AutonomyStore.heartbeat` only renewed a lease
that had not yet expired, so the first late renewal could not recover it.
`start()` could then interrupt a running cycle, and the host journal wrote
`lease.renewal_failed` every 15 seconds.

### NM-AUD-02 — PM coupled to the autonomy lease

`NovaMarketService._runtime_tick` called `PortfolioManagementService.maybe_run`.
That method required a valid **autonomy** lease and the same API tick. A degraded
monitoring lease therefore stopped PM. Scheduled reviews had no independent
lease, no durable restart recovery, and no deterministic scheduled request key.

### NM-AUD-03 — no current decision state

`DecisionPipeline.maybe_run` consumed the latest completed monitoring cycle but
had no age guard. A 30-hour-old cycle could still be treated as current. The
status read model exposed a historical `last_run` without `last_decision_at`,
`data_as_of`, source-cycle identity or a current/stale flag. The UI could render
an old run as success.

### NM-AUD-04 — split official and API stores

The host wrote official bhavcopy bars to
`data/service/{xnse,xbom}/novamarket.sqlite3`. The API read
`.runtime/nvm-final/data/novamarket.sqlite3`. Both files have the same
`market_bars` schema, but no controlled path moved official rows into the API
store. Blindly copying the file would have mixed fixtures and duplicated
instruments.

## 3. Architecture before and after

### Before

```text
API event loop
  └─ runtime tick
       ├─ autonomy heartbeat (starved by discovery)
       ├─ AT-02 monitoring cycle (55–63 s)
       ├─ AT-03 decision.maybe_run (latest completed cycle, no age check)
       └─ PM.maybe_run (requires autonomy lease)

Host stores (official NSE/BSE)      API store (rankings/decisions)
  data/service/xnse/...       X     .runtime/.../novamarket.sqlite3
  data/service/xbom/...             Yahoo bars + 4,949 instruments
```

### After

```text
AutonomyRuntime
  ├─ monitoring worker (event loop)
  └─ lease-keeper thread (independent, same owner/token)
       ├─ renew every ~1/6 lease (10 s for a 60 s lease)
       ├─ one bounded expiry recovery + backoff
       ├─ persist degraded/running state
       └─ watchdog: interrupt cycles older than max(300 s, 5×lease)

PM scheduler task (independent of autonomy lease)
  └─ durable pm_scheduler_lease + 30 s check
       ├─ catch-up at most 3 missed hourly slots
       ├─ deterministic slot keys
       └─ wait for an expired foreign lease, never take a live one

Decision pipeline
  └─ latest completed AT-02 cycle
       ├─ 3,600 s age limit
       ├─ refuse stale/incomplete/not-eligible cycles
       └─ persist decision_status, last_decision_at, data_as_of, source cycle

Official bridge (operator-run; no boot import)
  host official store ── allowlist/read-only ──> API MarketDataStore
       ├─ only nse_bhavcopy/bse_bhavcopy/nse_official/bse_official
       ├─ same bar_id and provider
       ├─ conflict is recorded, never overwritten
       └─ append-only JSON ledger
```

## 4. Implemented changes

### NM-AUD-01 — independent lease lifecycle

Files: `src/novacontrol/novamarket/autonomy/store.py`,
`src/novacontrol/novamarket/autonomy/runtime.py`,
`src/novacontrol/novamarket/host/supervisor.py`.

- `AutonomyRuntime` starts a daemon lease-keeper thread on `start()` and
  `resume()`, and stops it on `stop()`, `recover()` and `close()`.
- The keeper renews the same owner and token. It does not run a cycle and does
  not depend on the event loop.
- `renew_or_recover()` performs one renewal. If renewal fails, it persists
  `degraded`, then attempts recovery. A failed attempt waits
  `max(2 s, lease/2)` before the next one, so a temporary store error cannot
  disable recovery forever and a dead foreign lease cannot make it spin.
- `AutonomyStore.renew_expired_own_lease()` reacquires only the same owner/token.
  A live foreign lease is never stolen.
- `AutonomyStore.set_runtime_state()` persists the real `degraded`/`running`
  state, so the API and the UI no longer disagree.
- The watchdog calls `recover_stale_cycles()` and
  `reconcile_active_cycle()`. It interrupts a cycle older than
  `max(300 s, 5×lease)` and clears a dead active pointer.
- The host supervisor writes one `lease.renewal_failed` event per failure
  transition and one `lease.renewal_recovered` event when renewal succeeds.
- Lease duration is unchanged at 60 seconds. The lifecycle is the fix.

### NM-AUD-02 — independent durable PM scheduler

Files: `portfolio_management/store.py`,
`portfolio_management/service.py`,
`portfolio_management/scheduler.py`,
`portfolio_management/__init__.py`, `service.py`.

- Added `pm_scheduler_lease` with owner, token, heartbeat and expiry.
- Added `PortfolioManagementScheduler`, an async task started by
  `NovaMarketService.start_runtime` and stopped by `stop_runtime`.
- The task acquires its own 180-second lease. It renews every 30 seconds.
- If a foreign lease is live, the task **waits and retries**. It does not exit.
  This was found in the 17:21 UTC preview check: the process started before the
  old lease expired, failed once, and never retried. The retry loop is the fix.
- `catch_up(max_cycles=3)` replays at most three missed hourly slots. Each slot
  uses `scheduled:<slot>` as its idempotency key, so a retry returns the
  persisted cycle instead of creating a duplicate.
- The autonomy tick no longer calls PM. The autonomy lease is not a PM gate.
  Mode and kill-switch remain gates.
- `scheduled_state` reports the durable PM lease, last attempt, next due,
  current cycle, and `autonomy_lease_valid` separately.
- All PM paths remain advisory-only. No order, fill, transfer, capital or
  portfolio mutation is added.

### NM-AUD-03 — current decision state and stale refusal

Files: `decision/models.py`, `decision/pipeline.py`,
`web/src/pages/Autonomy.tsx`, `web/src/pages/Intelligence.tsx`.

- Added `MONITORING_CYCLE_STALE`.
- `DecisionPipeline` has `max_cycle_age_seconds=3600`.
- `_cycle_for` checks completeness, session eligibility, calendar verification
  and age before a run.
- `maybe_run` returns `refused` with `MONITORING_CYCLE_STALE` for an old cycle.
- Status now includes:
  - `decision_status`: `completed`, `skipped`, `blocked`, `failed`, `running`
    or `never_run`
  - `decision_current`
  - `decision_reason`
  - `last_decision_at`
  - `data_as_of`
  - `source_cycle_id`
  - `max_cycle_age_seconds`
- A completed run is current only when its source cycle is the latest completed
  cycle and that cycle is not stale.
- The Autonomy page shows the persisted status, current flag, last decision,
  data time and source cycle. The Discovery page no longer defaults to `Ready`
  when no status is loaded; a failed last cycle shows `Failed`.
- The Service page labels an empty lease list `Not reported` and a lease list
  with no valid lease `Attention`, never `Consistent`.
  The PM page shows `Scheduler stopped` when the scheduler is not running.

### NM-AUD-04 — controlled official bridge

Files: `marketdata/official_bridge.py`, `service.py`.

- `OfficialBarBridge` reads a host source store in SQLite read-only mode.
- Only official providers are accepted. Fixture, replay and ordinary provider
  rows are ignored.
- The source exchange must match the instrument prefix (`XNSE:` or `XBOM:`).
- Missing target instruments are created from the source instrument row; only
  instruments referenced by an official bar are copied.
- The source `bar_id`, provider, interval, timestamps, quality and raw provenance
  are preserved.
- `MarketDataStore.append_bars` deduplicates by bar identity. A changed bar is
  reported as a conflict and the existing target row is not overwritten.
- An append-only `official_bridge_ledger.json` records the source, counts,
  bar ids, conflicts and skipped rows.
- The default is a dry run. The CLI requires `--apply`; nothing imports at boot
  or at API startup.
- `NovaMarketService.official_data_bridge()` is the explicit operator seam over
  the same authoritative `MarketDataStore`.

### Evidence Score review

The PM Evidence Score is computed from stored forecasts, research, regime and
agent evidence, not from the number of raw market bars. The official bridge does
not add an Evidence Score component and does not change weights or thresholds.
Provenance fields on positions already carry forecast ids/models, research run
and `as_of`, agent decision id, risk authority and price observation time. A
duplicate official bar is a duplicate append result, not a second corroborating
observation. No score calibration change was made in this remediation.

## 5. Files changed

Source:

- `src/novacontrol/novamarket/autonomy/runtime.py`
- `src/novacontrol/novamarket/autonomy/store.py`
- `src/novacontrol/novamarket/host/supervisor.py`
- `src/novacontrol/novamarket/service.py`
- `src/novacontrol/novamarket/portfolio_management/store.py`
- `src/novacontrol/novamarket/portfolio_management/service.py`
- `src/novacontrol/novamarket/portfolio_management/scheduler.py` (new)
- `src/novacontrol/novamarket/portfolio_management/__init__.py`
- `src/novacontrol/novamarket/decision/models.py`
- `src/novacontrol/novamarket/decision/pipeline.py`
- `src/novacontrol/novamarket/marketdata/official_bridge.py` (new)
- `src/novacontrol/novamarket/universe/service.py` (mypy correctness only)

Frontend:

- `web/src/pages/Service.tsx`
- `web/src/pages/Intelligence.tsx`
- `web/src/pages/PortfolioManagement.tsx`
- `web/src/pages/Autonomy.tsx`

Tests:

- `tests/test_novamarket_autonomy_lease.py` (new)
- `tests/test_novamarket_official_bridge.py` (new)
- `tests/test_novamarket_pi21.py` (updated expectations and new scheduler tests)
- `tests/test_novamarket_at03.py` (stale/failed/current tests and API fields)
- `tests/test_novamarket_autonomy.py` (schema-version expectation aligned to
  the existing v7 authorization-event schema)

The repository already had many unrelated uncommitted changes. They were not
reverted or reformatted.

## 6. Live observations at 17:21–17:26 UTC

These checks were read-only. The persistent API on port 8035 was not listening.
A separately started preview API on 8011 (process `api_8011.py`) was running the
modified source against the same data directory.

- Autonomy: `mode=autonomous`, `runtime_state=running`, lease valid, owner
  `nvmkt-autonomy-aaa2ccef6624`.
- Host: service row `status=running`, heartbeat `08:11:55Z`, effective status
  `stopped`, `ok=false`. The host PID 12808 was not present. The UI uses
  `effective_status`, so it does not claim a running host.
- Decision: `decision_status=blocked`,
  `decision_reason="the latest monitoring cycle is stale (200167s old; limit
  3600s)"`, `decision_current=false`, `last_decision_at=2026-12-08T09:45:29Z`,
  source cycle `mon_84e2639e291e4b369f092dfcd0567e35`.
- PM: the PM store has 50 cycles and `scheduled_last_catchup_count=3`. Three
  scheduled cycles were created at `16:42:58Z`. The current preview task could
  not take the expired lease from the previous process
  (`pm-scheduler-40040...`) because the pre-fix task exited after one failed
  acquisition. The new retry loop fixes that source defect; it was not active
  in this already-running process.
- Discovery: last cycle `status=ok` at `04:44:01Z`; the UI no longer defaults a
  missing lifecycle to `Ready`.

The 3-cycle catch-up at `16:42:58Z` is evidence that the durable PM scheduler and
catch-up path ran. It is not a substitute for observing a fresh process after
the retry fix.

## 7. Remaining limitations and operator actions

1. **Restart is pending.** The persistent API (8035) and host are not running.
   The modified source is active only in the separately started 8011 preview.
   An operator must start the host and the persistent API later and observe one
   complete session.
2. **Live lease proof is pending.** Isolated tests prove renewal for cycles
   shorter, equal to and longer than the lease. A fresh live cycle longer than
   60 seconds was not observed after the fix.
3. **PM retry fix is not live.** The preview process shows the old one-shot
   acquisition behavior. A fresh API process is required to confirm the retry
   loop takes over after the old lease expires.
4. **Official import is not applied.** The bridge was not run against the live
   API store. The December 9 catch-up remains historical evidence only.
5. **Authorization remains MISSING.** NSE/BSE authorization was not created,
   granted or changed. No exchange activation or financial execution is enabled.
6. **Financial state was not written by this remediation.** The API store mtime
   was `17:00:25Z` and the host store mtime `16:53:10Z` at the 17:26 check. The
   live counts were 21 wallets, 54 ledger entries, 10 portfolios, 1 position,
   1 order, 1 fill, 13 decision runs and 84 decision proposals. No financial
   endpoint was called. The counts differ from the earlier 04:59 audit snapshot
   (20 wallets, 46 ledger entries); that difference is outside this source
   remediation and is not attributed to it.

## 8. Verdict

- Software remediation: **PASS** for the four defect fixes in source.
- Isolated acceptance: **PASS** (see the acceptance document).
- Live acceptance: **PASS WITH LIMITATIONS**. Observed: fresh API and host
  start; a 64.05 s and a 65.87 s monitoring cycle with lease renewal; a 12 h
  lease gap survived; a fresh current decision; a 12 h stale refusal; PM owner
  takeover with unique catch-up rows; UI parity; and an official bridge dry run
  (209 proposed, no apply).
- Not verified: host-operated daily cycles, official bar apply, live duplicate
  and conflict handling, and ranking visibility of imported bars.

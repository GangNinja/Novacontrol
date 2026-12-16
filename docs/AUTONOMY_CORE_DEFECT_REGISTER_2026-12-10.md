# NovaMarket autonomy core defect register — 2026-12-10

This register covers the four High defects in the December 10 live audit. It is
separate from `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`, which records the
wider audit findings.

## Summary

| ID | Severity | Defect | Software closure | Isolated acceptance | Live acceptance |
|---|---|---|---|---|---|
| NM-AUD-01 | High | Lease expires during a normal monitoring cycle | Closed | PASS | PASS WITH LIMITATIONS: 64.05 s and 65.87 s cycles; lease renewed; survived a 12 h gap |
| NM-AUD-02 | High | PM depends on the API tick and the autonomy lease | Closed | PASS | PASS WITH LIMITATIONS: PM owner valid; catch-up rows unique; host-driven PM not run |
| NM-AUD-03 | High | Decision pipeline idle and UI reports old success | Closed | PASS | PASS WITH LIMITATIONS: fresh decision current; 12 h stale refusal; UI shows Cycle Stale |
| NM-AUD-04 | High | Official host bars are not visible to API consumers | Closed | PASS | NOT VERIFIED: dry run only (209 proposed); no official apply; duplicate/conflict live not checked |

“Closed” means the source defect has a reproducible isolated test. It does not
mean the live host has been restarted or observed.

## NM-AUD-01 — autonomy lease lifecycle

**Observed failure:** monitoring cycles took 55–63 seconds against a 60-second
lease. The persisted runtime row said `running`; the API computed `degraded`.
The host journal wrote `lease.renewal_failed` every 15 seconds.

**Root cause:** the heartbeat task shared the API event loop with the discovery
cycle and was starved. `AutonomyStore.heartbeat` refused to renew an expired
lease, so the first late renewal could not recover. `start()` could interrupt a
running cycle.

**Fix:**

- a daemon lease-keeper thread with its own cadence, started on start/resume and
  stopped on stop/recover/close;
- same owner/token renewal, never a foreign lease;
- one recovery attempt per `max(2 s, lease/2)` backoff window;
- persisted `degraded`/`running` state;
- watchdog interruption of cycles older than `max(300 s, 5×lease)` and active
  pointer reconciliation;
- transition-only host journal writes.

**Evidence:**

- `tests/test_novamarket_autonomy_lease.py`:
  - renewal while the main thread is blocked;
  - cycles of 1 s, 10.2 s and 11 s against a 10 s lease;
  - expiry recovery without a restart;
  - persisted degraded row;
  - a running cycle survives expiry recovery;
  - stale-cycle interruption;
  - duplicate owner refusal.
- Live 17:21 UTC: `runtime_state=running`, lease valid on the 8011 preview.
  A fresh >60 s live cycle after a restart was not observed.

**Residual limitation:** the persistent API/host were not restarted, so the live
keeper is not proven on the 8035 process.

## NM-AUD-02 — PM independence

**Observed failure:** PM cycles were last written at 04:32 UTC while the
autonomy lease was invalid. The PM `scheduled_state` reported `running=false`
and `lease_valid=false`. PM was hosted by the same API tick.

**Root cause:** `PortfolioManagementService.maybe_run` required the autonomy
lease, and `NovaMarketService._runtime_tick` called it. There was no PM lease,
no restart recovery and no deterministic scheduled key.

**Fix:**

- durable `pm_scheduler_lease` in the PM store;
- `PortfolioManagementScheduler` task started with `start_runtime` and stopped
  with `stop_runtime`;
- 180-second lease, 30-second renewal;
- wait/retry loop for a live foreign lease (a one-shot exit was found live and
  fixed);
- bounded three-slot catch-up with `scheduled:<slot>` idempotency keys;
- PM removed from the autonomy tick;
- mode and kill-switch remain gates;
- advisory-only flags remain in every result.

**Evidence:**

- `tests/test_novamarket_pi21.py`:
  - PM review with an invalid autonomy lease but a valid PM lease;
  - three-slot catch-up with no duplicate on a second pass;
  - live foreign-owner refusal;
  - expired-owner takeover;
  - scheduler task catches up, releases the lease, and a restarted task
    reacquires it without duplicating cycles;
  - the task waits for an expired foreign lease instead of exiting.
- Live PM store: 50 cycles, `scheduled_last_catchup_count=3`, and three cycles at
  `16:42:58Z`. The 8011 preview then showed the pre-fix one-shot failure after
  the previous process left an expired lease. That is the exact defect the new
  retry loop closes; it is not active in the already-running process.

**Residual limitation:** the scheduler still runs in the API process. It
survives API restarts through the durable lease and catch-up; it does not run
while the API is stopped. A host-resident PM runner remains a separate
architecture task.

## NM-AUD-03 — decision pipeline

**Observed failure:** the last decision run was 2026-12-08T09:45Z. No signals
were produced on December 10. The Service view could still say decision work was
complete.

**Root cause:** `maybe_run` used the latest completed cycle without an age
check. Status exposed only a historical `last_run`; there was no current flag,
data timestamp or source-cycle identity.

**Fix:**

- 3,600-second maximum cycle age;
- refusal with `MONITORING_CYCLE_STALE` for an old cycle;
- `decision_status`, `decision_current`, `decision_reason`,
  `last_decision_at`, `data_as_of`, `source_cycle_id`;
- UI shows persisted state and timestamps; no optimistic success;
- a completed run is current only for the latest non-stale completed cycle.

**Evidence:**

- `tests/test_novamarket_at03.py`:
  - current completed run is traceable to its source cycle;
  - a two-hour-old cycle is blocked and `maybe_run` refuses as stale;
  - a failed run is reported `failed`, not `completed`;
  - the API status includes the new fields.
- Live 8011 at 17:21 UTC:
  `decision_status=blocked`,
  `decision_reason="the latest monitoring cycle is stale (200167s old; limit
  3600s)"`,
  `decision_current=false`,
  `last_decision_at=2026-12-08T09:45:29Z`,
  `data_as_of=2026-12-08T09:45:29Z`,
  `source_cycle_id=mon_84e2639e291e4b369f092dfcd0567e35`.

**Residual limitation:** a fresh decision run needs a fresh completed,
session-eligible monitoring cycle. The exchange is closed and the last cycle is
deferred; no decision was forced to make the test pass.

## NM-AUD-04 — official data path

**Observed failure:** the host stores had one `XNSE:RELIANCE` official bar at
`2026-12-09T10:00:00Z`; the API store had 4,949 instruments and Yahoo bars. The
API rankings and decisions could not see the official record.

**Root cause:** the host ingestion wrote per-exchange stores; the API opened a
different store. No bridge existed, and copying the database would have mixed
fixtures and duplicated instruments.

**Fix:**

- `OfficialBarBridge` with a read-only source and official-provider allowlist;
- same bar id, provider, timestamps and raw provenance;
- conflict detection through `append_bars`; never overwrite;
- only referenced instruments are created;
- append-only JSON ledger;
- dry run by default; `--apply` required;
- a service seam over the authoritative `MarketDataStore`;
- no boot import and no live import.

**Evidence:**

- `tests/test_novamarket_official_bridge.py`:
  - preview does not write;
  - apply preserves identity/provenance and makes the bar visible in the target
    store;
  - reapply is a duplicate, not a second row;
  - changed bar is a conflict and the old close remains;
  - fixture/foreign-exchange sources are refused.
- December 9 host catch-up was used as historical context only; it was not
  reimported.

**Residual limitation:** the bridge was not applied to the live API store.
Ranking/decision live visibility is therefore not verified. The isolated test
proves the target store visibility and the authoritative consumer path.

## Cross-cutting UI corrections

| Label | Previous risk | Now |
|---|---|---|
| Discovery engine | defaulted to `Ready` with no status | `Unavailable` or `Unknown`; failed last cycle shows `Failed` |
| Service decision | old success could read as current | status, current flag, last decision, data time and source cycle |
| Runtime database | `running` while actual state was degraded | persisted `degraded`/`running` state |
| PM scheduler | cycle status `Completed` while scheduler stopped | `Scheduler stopped` when the PM task is not running |
| Lease consistency | empty lease list read as `Consistent` | `Not reported` |

## Financial boundary

No code in this remediation submits an order, creates a fill or execution
intent, transfers funds, changes capital or edits a ledger entry. The PM service
remains advisory-only. The bridge writes market bars and instruments only.

The 17:26 UTC read-only snapshot recorded:

- 21 wallets, balance sum `-2.27e-13` (floating representation of zero);
- 54 ledger entries;
- 10 portfolios, 1 position;
- 1 execution order, 1 execution fill;
- 13 decision runs, 84 decision proposals;
- 50 PM cycles, 59 PM decisions, 12 PM rebalances.

No financial endpoint was called by this remediation. The counts differ from
the 04:59 audit snapshot (20 wallets, 46 ledger entries); that change happened
outside this source work and is not attributed to it.

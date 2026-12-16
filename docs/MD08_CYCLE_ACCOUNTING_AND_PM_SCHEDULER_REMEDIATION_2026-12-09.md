# NovaMarket — MD-08, Cycle Accounting and PM Scheduler Remediation

**Date:** 2026-12-09
**Scope:** Rankings last-cycle reporting, ingestion operation accounting, and the portfolio-management (PM) advisory cycle seen during the authorized ingestion.
**Branch / HEAD:** `feature/novamarket` / `f742379` (working tree only; no commit, push or deploy)
**Live API:** `127.0.0.1:8035`, PID 25360 (restarted on the changed source)
**Live UI:** `127.0.0.1:5175`, PID 32188 (existing Vite process)
**Active store:** `.runtime/nvm-final/data/novamarket.sqlite3`
**PM store:** `.runtime/nvm-final/data/novamarket_portfolio_management.sqlite3`
**Final verdict:** **PASS WITH LIMITATIONS**

## 1. Result

| Requirement | Result |
|---|---|
| Full 151-instrument cycle remains visible | **PASS** |
| Later fixture skip cannot replace it | **PASS** |
| Operation types and statuses are explicit | **PASS** |
| Failed and interrupted full cycles are distinct | **PASS** |
| Duplicate lifecycle delivery is idempotent | **PASS** |
| Rankings banner shows the full cycle and the latest operation separately | **PASS** |
| PM cycle origin and effects understood | **PASS** |
| PM advisory cycle did not mutate financial state | **PASS** |
| Ingestion or provider collection repeated by this task | **NO** |
| Financial tables unchanged by this remediation | **PASS** |
| Financial tables unchanged across the whole session | **LIMITATION — external operator portfolio creation at 15:43Z** |
| Focused tests and build | **PASS** |
| Commit, push, deploy, migration | **NONE** |

The recovery of the 2026-12-09 full cycle used the recorded evidence file. It did not repeat ingestion. The full cycle was not falsified: its counts, trigger and timestamps are copied from `tmp/authorized_live_ingestion_2026-12-09/ingest-response.json`.

## 2. Root cause of MD-08

There were two separate causes.

### 2.1 One counter for every operation

`MarketDataEngine._run_cycle` incremented `_cycles` for every completed run. This included:

- a 151-instrument full cycle;
- a one-instrument session-UI refresh;
- a runtime held-position refresh;
- a fixture-only skip with zero provider attempts.

The process-local counter therefore advanced from 15 to 17 even though only cycle 16 was a full-universe cycle. A restart also reset the counter to zero, so it was never a durable cycle count.

### 2.2 Any `cycle_ok` overwrote the success snapshot

`NovaMarketService._remember_ingestion_snapshot` treated every report with `cycle_ok=true` as a success. The 15:06:49Z runtime report requested only the fixture `XNSE:ACCEPT`. It had one skipped instrument and zero provider attempts. It was marked `cycle_ok=true` because the fixture was deliberately skipped, and it replaced `last_success_report`.

The persisted health file then held only that fixture skip. The full cycle was still present in the evidence file, but not in the live status or banner.

## 3. Original and corrected semantics

| Field | Original meaning | Corrected meaning |
|---|---|---|
| `cycles` | Every completed run, process-local | Total completed operations in this process (kept for compatibility) |
| `full_cycles` | Absent | Durable count of full-universe operations |
| `operation_counts` | Absent | Counts by operation type |
| `last_report` | Latest run, regardless of scope | Latest completed operation |
| `last_success_at` | Latest run with `cycle_ok=true` | Preserved for compatibility; may be a partial or fixture skip |
| `last_full_cycle` | Absent | Latest full-universe attempt, including failed or interrupted attempts |
| `last_full_success` | Absent | Latest completed full-universe operation that passed coverage |
| `last_operation` | Absent | Latest operation, shown separately from the full cycle |
| `operation_status` | Absent | `completed`, `failed`, `interrupted`, `skipped` or `empty` |

Operation types:

| Type | Meaning |
|---|---|
| `full_universe` | The requested IDs equal the effective tracked universe |
| `session_ui` | A user-triggered session refresh that is not the full universe |
| `runtime` | A runtime operation that is not the full universe and is not a fixture skip |
| `fixture_only` | Every requested instrument is a synthetic fixture, so no provider is called |
| `partial` | Any other manual or partial operation |

Full-universe status is decided by comparing the requested IDs with the effective tracked universe. It is not inferred from the trigger string alone. A trigger named `session-ui` that requests the full universe is still `full_universe`.

## 4. Changes

### 4.1 Backend

`src/novacontrol/novamarket/marketdata/models.py`

- Added `operation_id`, `operation_type`, `universe_size` and `interrupted` to `IngestionReport`.
- Added `full_universe` and `operation_status`.
- `operation_status` gives `interrupted` priority, then failed, skipped, completed or empty.
- Serialization includes the new fields.

`src/novacontrol/novamarket/marketdata/engine.py`

- Generates a stable `operation_id` for each operation.
- Records every completed report through one `_record_report` path.
- Keeps `cycles` and adds `full_cycles`, `operation_counts`, `last_full_report`.
- Records a cancelled or crashed run as `interrupted` and re-raises it.
- Exposes `last_report` for the service's interruption path.
- Engine status includes the full-cycle fields.

`src/novacontrol/novamarket/service.py`

- Classifies the requested operation before it runs.
- Determines full-universe scope from the effective tracked universe.
- Detects fixture-only requests before the `runtime` or `session_ui` trigger fallback.
- Persists `last_full_cycle` and `last_full_success` separately from `last_report`.
- Deduplicates persisted operations by `operation_id`; a same-clock retry with a different operation ID is not dropped.
- Persists an interrupted report before re-raising it.
- Exposes `last_full_cycle`, `last_full_cycle_at`, `last_full_success`, `last_full_success_at`, `last_operation`, `operation_type`, `operation_status`, `full_cycles` and `operation_counts` in `ingestion_health`.

### 4.2 Frontend

- `web/src/pages/rankingsHealth.ts`
  - `fullCycle()` selects `last_full_success`, then `last_full_cycle`.
  - `coverageText()` reads the full-cycle snapshot.
  - `lastCycleText()` labels the full cycle when one exists.
  - `latestOperationText()` displays the latest operation separately.
- `web/src/pages/Rankings.tsx`
  - Renders the latest-operation sentence after the full-cycle line.
  - A later fixture skip is visible but cannot replace the full-cycle coverage.

### 4.3 Historical recovery

`tmp/md08_backfill_health.py` added the recorded full cycle to `novamarket.market_health.json`. It preserved the later fixture skip as `last_report` and `last_operation`.

Recovered record:

| Field | Value |
|---|---|
| Operation ID | `authorized-live-ingestion-2026-12-09:2026-12-09T14:55:37.922104+00:00` |
| Type / status | `full_universe` / `completed` |
| Trigger | `authorized-live-ingestion-2026-12-09` |
| Finished | `2026-12-09T15:01:32.790457+00:00` |
| Requested / succeeded / skipped | 151 / 149 / 2 |
| Provider attempts / failures | 282 / 0 |
| Bars inserted / duplicates / rejected | 719 / 30,808 / 0 |
| Universe | 151, `tracked_daily_bars` |
| Evidence source | `tmp/authorized_live_ingestion_2026-12-09/ingest-response.json` |

The original health file is preserved at `tmp/md08_health_before_backfill.json`.

## 5. Cycle-counter discrepancy

The observed sequence was:

| Time (UTC) | Operation | Cycle label in the old process | Full-universe? |
|---|---|---:|---|
| 14:45:31 | Market page session refresh, `XNSE:ABB`, 1 provider attempt | 15 | No |
| 14:55:37–15:01:32 | Authorized full cycle, 151 requested | 16 | Yes |
| 15:06:49 | Runtime held-position refresh, fixture only, 0 provider attempts | 17 | No |

The counter advanced because `_run_cycle` incremented it unconditionally. It was not evidence of three full cycles.

The old process did not persist the individual operations, only the latest report. The exact historical operation log before this fix cannot be reconstructed without inventing records. The durable forward model records each operation with an ID and type. The backfill adds only the one full cycle that has recorded evidence.

After the restart, the live status shows:

```text
full_cycles = 1
operation_counts = {"full_universe": 1, "fixture_only": 5}
last_full_success = 2026-12-09T15:01:32.790457+00:00
last_operation = fixture_only / skipped
```

The five fixture-only entries are runtime held-position skips during restarts. They requested only `XNSE:ACCEPT`, made zero provider attempts and wrote zero bars. They are correctly separated from the full cycle.

## 6. Live API and UI verification

`GET /market/data/status` returned HTTP 200 with these fields:

```text
last_full_cycle.operation_type = full_universe
last_full_cycle.operation_status = completed
last_full_cycle.instruments_requested = 151
last_full_cycle.instruments_succeeded = 149
last_full_cycle.instruments_skipped = 2
last_full_cycle.provider_attempts = 282
last_full_cycle.provider_failures = 0
last_full_cycle.bars_inserted = 719
last_full_cycle.bars_duplicate = 30808
last_full_success = 2026-12-09T15:01:32.790457+00:00
last_operation.operation_type = fixture_only
last_operation.operation_status = skipped
last_operation.instruments_requested = 1
```

Rankings banner, live at 1440×900:

```text
Universe 151 (tracked_daily_bars) · requested 151 · succeeded 149 · skipped 2 ·
unavailable 0 · failed 0 · bars inserted 719 · duplicates 30808 · rejected 0 ·
provider failures 0. Last attempt … · last full-universe cycle … .
Latest operation: fixture_only (skipped) … · requested 1.
```

The same banner was observed at 390×844. Page horizontal overflow was `false` at both sizes.

Screenshots:

- `tmp/md08_rankings_1440.png`
- `tmp/md08_rankings_1440_v2.png`
- `tmp/md08_rankings_390_banner.png`

The Rankings page was opened directly. The auto-ingesting Market page was not opened.

## 7. PM advisory cycle

### Origin

`PortfolioManagementService.maybe_run` is called by `NovaMarketService._runtime_tick`. There is no PM timer or second scheduler. The PM status reports:

```text
hosted_by = novamarket_runtime
second_scheduler = false
interval_seconds = 3600
last_attempt_at = 2026-12-09T15:06:49.892213+00:00
next_due_at = 2026-12-09T16:06:49.892213+00:00
last_cycle_id = pmc_8a003c56e9a63d12f4a7f210
financial_mutation = false
orders_possible = false
```

The full ingestion ended at 15:01:32Z. The runtime tick at 15:06:49.869Z performed the held-position fixture skip and then called `maybe_run`. The PM attempt time was 15:06:49.892Z, inside the same tick and after the ingestion call. Ingestion does not call the PM service. The PM cycle was due under the existing hourly cadence.

### Persisted record

`pmc_8a003c56e9a63d12f4a7f210`:

| Field | Value |
|---|---|
| Trigger / status | `scheduled` / `completed` |
| Portfolio | `pf_769a851683bb48ff494a` |
| Started / completed | `15:06:49.898210Z` / `15:06:49.929330Z` |
| `advisory_only` | `true` |
| `financial_mutation` | `false` |
| `capital.cash_mutation` | `false` |
| `cash.balance_modified` | `false` |
| `execution_outcome` | `not_submitted` |
| `order_submission` | `false` |
| `positions` | `[]` |
| `rebalance.change_count` | `0` |

The PM tables did not change after this cycle during verification: `pm_cycles=45`, `pm_decisions=53`, `pm_events=180`, `pm_snapshots=45`, `pm_positions=2`, `pm_rebalances=11`.

### Idempotency

- `maybe_run` records `scheduled_last_attempt_at` before doing the work. A later tick inside 3600 seconds returns `not_due` and creates no cycle. The existing test covers this.
- `run_cycle` persists a cycle keyed by portfolio and idempotency key. A replay with the same request ID returns the existing cycle with `replayed=true`. A new regression test covers this.
- The scheduled call does not supply a request ID, so its key contains a generated UUID. Idempotency in normal operation comes from the persisted attempt time and the one runtime tick, not from an event ID. This is documented, not changed.

### Expectedness

The PM cycle was expected under the existing autonomous policy. It was not caused by the ingestion request. No PM behavior was disabled or rolled back.

After the API restarts, the persisted autonomy configuration auto-started again (`auto_start=true`, `auto_start_mode=autonomous`). The scheduler was running with a valid lease at the final check. Its next due time was already past 16:06:49Z, but no new PM cycle was written during this verification. A later runtime tick may run one; that is the existing scheduler behavior.

## 8. Financial reconciliation

### PM effects

- The PM cycle wrote only to the separate PM database.
- Its payload states no capital, cash, order, position or rebalance mutation.
- `pm_positions` stayed at 2 and `pm_rebalances` stayed at 11.
- No main financial table was changed by the 15:06:49Z PM cycle.

### Main database

All 18 main financial tables were byte-identical immediately after the authorized ingestion, per `tmp/authorized_live_ingestion_2026-12-09/financial-diff.json`.

A later read-only check found an external portfolio creation:

| Table | Before | Current |
|---|---:|---:|
| `portfolios` | 8 | 9 |
| `wallets` | 18 | 20 |
| `wallet_transactions` | 21 | 23 |
| `ledger_entries` | 42 | 46 |
| `portfolio_capital` | 8 | 9 |
| `portfolio_decisions` | 15 | 16 |
| `portfolio_lifecycle` | 8 | 9 |
| `portfolio_valuations` | 16 | 17 |
| `wallet_idempotency` | 14 | 16 |

The new rows are a `long term` portfolio (`pf_ab036c73f37d851bebc3`) and its funding. Their timestamps are 15:42:32Z to 15:43:13Z. This was before the API was stopped at 15:53Z and before any remediation restart. The newest financial write is 15:43:13Z. No financial write occurred during the API restarts, the frontend checks or this investigation.

The creation is treated as external operator activity. It was not rolled back or altered.

Orders, fills, positions and proposals did not change. `portfolio_positions` stayed at 1, `execution_orders` at 1 and `execution_fills` at 1. No order, preview, proposal, fill or broker action was performed.

## 9. Regression evidence

| Check | Result |
|---|---|
| `tests/test_novamarket_marketdata.py` + `tests/test_novamarket_pi21.py` | **167 passed, 2 skipped, 7 subtests passed**, exit 0 |
| Rankings health Node tests | **11 passed, 0 failed** |
| Web production build (`tsc -b && vite build`) | **PASS**, exit 0 |
| `git diff --check` | **PASS**, exit 0 |
| Live `GET /market/data/status` | **200**, new fields present |
| Live Rankings at 1440×900 | full-cycle banner and latest operation visible; no page overflow |
| Live Rankings at 390×844 | full-cycle banner and latest operation visible; no page overflow |

Added tests cover:

- full cycle followed by a session-UI refresh;
- full cycle followed by a fixture-only skip;
- two full cycles and duplicate snapshot delivery;
- failed full cycle preserving the last successful full cycle;
- interrupted full cycle recorded and preserving the last success;
- explicit `operation_status=interrupted`;
- full-cycle and latest-operation banner selection;
- same-request PM cycle replay;
- scheduled PM cadence and no financial mutation.

The existing test that a single-instrument successful manual cycle updates `last_success_at` still passes. `last_success_at` was kept for compatibility; the banner no longer uses it for full-cycle coverage.

## 10. Runtime state

| Item | State |
|---|---|
| Ingestion enabled / worker running | **false / false** |
| Full cycle count | **1** |
| Last full cycle | **2026-12-09T15:01:32.790457Z** |
| Latest operation | fixture-only runtime skip |
| Full cycle in progress | false |
| PM scheduler | running, autonomous, lease valid |
| PM cycle count | 45 (unchanged during this verification) |
| API | HTTP 200 on 8035, PID 25360 |
| UI | HTTP 200 on 5175, PID 32188 |
| Commit / push / deploy / migration | none |

## 11. Limitations

1. The full cycle was recovered from the recorded evidence file, not from a new database record made in 2026-12-09. The recovery is auditable and the original health file is preserved.
2. The operation log before this fix is not complete. The old process persisted only the latest report. The report does not reconstruct the 14:45 session refresh or the 15:06 fixture skip as their original objects.
3. Five fixture-only runtime skips were recorded during API restarts. They requested only the synthetic `XNSE:ACCEPT`, made zero provider attempts and wrote zero bars. They are not full cycles.
4. The main database contains an external `long term` portfolio created at 15:43Z, before the remediation restart. It is outside the PM cycle and this task did not create, change or remove it.
5. The PM scheduler is overdue at the final check (next due 16:06:49Z, no cycle written yet). It can run on a later runtime tick under the existing autonomous policy. This was not forced by this task.
6. No live failed or cancelled full ingestion was deliberately run. Those paths are covered by isolated tests and by the recorded failure/interruption status model.

## 12. Final statement

MD-08 is fixed. The Rankings banner now shows the recorded 151-instrument full cycle and shows the later fixture-only skip as the latest operation. Partial, fixture-only, runtime and session-UI operations have explicit types. Failed and interrupted full cycles cannot replace the last successful full cycle.

The PM advisory cycle was an existing hourly runtime-hosted review. It was due at 15:06:49Z, was not caused by ingestion, and wrote no financial mutation. The main financial changes seen after the earlier evidence came from an external portfolio creation at 15:43Z, before the remediation restart; no financial write occurred during this remediation.

**Verdict: PASS WITH LIMITATIONS.**

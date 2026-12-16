# NovaMarket — Market Data Ingestion Defect Register

**Date:** 2026-12-08
**Scope:** Live NovaMarket API `.runtime/nvm-final`, its Yahoo market-data path, freshness gate and Rankings coverage.
**Status:** **PARTIAL — no critical or high-severity software defect found. Two operational blockers and one fixed observability defect remain material to acceptance.**

## Method

Read-only API/SQLite queries, the active configuration, service logs and scheduled-task state; two direct Yahoo probes; an isolated temporary SQLite pipeline; the focused market-data test suites; and live UI inspection. No live ingestion, ranking rewrite, financial mutation or configuration change was made.

| Severity | Count |
|---|---:|
| Critical software | 0 |
| High software | 0 |
| Medium software | 0 |
| Low software (fixed) | 1 |
| Operational / acceptance blockers | 2 |
| Known data/provider limitations | 2 |

## MD-01 — Active ingestion is explicitly disabled and the scheduled host is stopped

**Severity:** High operational / acceptance blocker
**Area:** Ingestion configuration and automation
**Software defect:** **No** (the false value is persisted and is honored by design)
**Status:** **OPEN — requires explicit operator authorization**

### Evidence

| Signal | Value |
|---|---|
| Active config | `.runtime/nvm-final/data/novamarket.json` → `config.ingestion.enabled=false` |
| Active config universe | `config.universe=[]` |
| Active API status | `ingestion.enabled=false`, `running=false`, `state="stopped"` |
| Effective tracked universe | 151 daily-bar series (`universe_source="tracked_daily_bars"`) |
| Configured universe reported | 0 |
| Scheduled task `NovaMarket` | State Ready; last run 2026-12-06 18:44:42; result `3221225786` (`0xC000013A`); no next run |
| Service listener 8011 | Not listening |
| Service log | `control.stop` / `service.stopping` / `service.stopped`; `exit_reason: "operator stop"` |
| Provider | Yahoo enabled, healthy, circuit closed; last successful OHLCV 2026-12-08T13:00:18Z |
| Calendar | NSE/BSE valid and closed after the 2026-12-08 15:30 IST session |
| Code default | `IngestionSettings.enabled` defaults to `False`; the worker only starts on an explicit true |
| API runtime loop | `task_running=true`, plan interval 3600 s; latest held-position refresh 2026-12-08T14:02:05Z, latest ingestion report 14:02:21Z (cycles 67), holdings = `XNSE:ACCEPT` only, 0 provider attempts, 0 bars |

### Impact

No full-universe ingestion cycle runs. The store remains at its 2026-12-02 full snapshot plus small selective post-2-December retrievals. Rankings therefore has only three eligible companies with 2026-12-04 bars. This is the direct cause of the 3/20 Top and 3/20 Bottom result.

### Why this is not a software defect

The provider is reachable and valid, the calendar is valid, the configuration is readable, and the worker correctly honors the disabled flag. There is no evidence of an exception, schema failure, mapping failure or scheduler code that flips the flag. The persisted false value and the operator stop are the authoritative state. Turning it on would mutate live market data and was deliberately not done. The separate runtime held-position refresh is documented in MD-06; it only skipped the fixture and wrote nothing.

### Resolution

An operator must explicitly authorize a **bounded data-only ingestion / refresh** (or re-enable the existing worker) against `.runtime/nvm-final`. No code change or credential is required. Until then, the correct verdict is **BLOCKED for full coverage**, not PASS.

## MD-02 — 98 companies excluded from the active ranking

**Severity:** High data / acceptance blocker
**Area:** Freshness and company coverage
**Software defect:** **No**; consequence of MD-01
**Status:** **OPEN — blocked by MD-01**

### Evidence

| Fact | Value |
|---|---:|
| Eligible companies / listings | **3 / 4** |
| Excluded companies / listings | **98 / 123** |
| Excluded with stored 2026-12-02 bar | **97** |
| Excluded fixture `XNSE:ACCEPT` (2026-11-20) | **1** |
| Stored age of the 97 | **6.41 days** |
| Stored age of ACCEPT | **18.19 days** |
| Five-day stale gate | `freshness.daily_stale_sessions=5`; unchanged |
| Provider-fresh excluded listings | **122 / 123** |
| Provider-fresh excluded companies | **97 / 98** |
| Provider unavailable for real companies | **0** |
| Fixture with no provider mapping | **1** |

The 98 exclusions are genuine under the existing gate. No stale row was promoted, no placeholder was inserted, and no fixture received a fabricated move.

### Resolution

MD-01 must be resolved with authorization before a complete ranking can be computed. The one fixture must remain excluded unless a real instrument mapping is intentionally introduced; it must not be replaced with a synthetic bar.

## MD-03 — “last successful cycle” labelled a zero-collection skip as success

**Severity:** Low (observability / user-facing copy)
**Area:** Rankings health banner
**Software defect:** **Yes, confirmed and fixed**
**Status:** **FIXED — Node test and web build pass; live UI shows corrected wording**

### Evidence

The active feed was:

```text
state=stopped, enabled=false
last_report: requested=1, succeeded=0, skipped=1, bars_inserted=0
known_fixtures=["XNSE:ACCEPT"]
```

This is a cycle that **finished without an exception** but collected no bar. The UI called it the “last successful cycle,” which overstates freshness and makes a stopped fixture-only cycle look like a successful market refresh.

### Fix

- `web/src/pages/rankingsHealth.ts`: **“last successful cycle” → “last completed cycle.”**
- `web/tests/rankings-health.test.ts`: updated the pinned assertion.
- No backend behavior, ranking rule or freshness threshold changed.

### Verification

- `node --test tests/rankings-health.test.ts` → **8 passed, 0 failed**.
- `npm run build` → **passed**.
- Live Rankings shows **“last completed cycle …”**; the phrase **“last successful cycle”** is no longer present.

## MD-04 — Known fixture without a real provider mapping

**Severity:** Low data limitation
**Area:** Instrument catalogue / provider mapping
**Software defect:** **No**
**Status:** **Accepted limitation; correctly excluded**

`XNSE:ACCEPT` is a synthetic fixture with `provider mapping: fixture`, not a Yahoo symbol. It has a stored mark at 2026-11-20 and is excluded from the ranking. Other synthetic fixtures in the catalogue (`XNSE:PI10VERIFY`, `XNSE:PI10LONG`) are likewise unmapped. Their presence does not affect the 97 real excluded companies. No fake mapping was added.

## MD-05 — Yahoo is unofficial and delayed; no licensed redistribution

**Severity:** Medium operational/provider risk
**Area:** Provider suitability
**Software defect:** **No**
**Status:** **Accepted acceptance limitation**

Yahoo Finance chart is enabled and returns valid fresh NSE/BSE daily data, but it is a **third-party, unofficial, delayed** source, not an official exchange or licensed real-time feed. It has no API credential, declares 60 requests/minute, and can change without notice. It is suitable for this delayed research/ranking path; it is **not** evidence of licensed real-time delivery or redistribution rights. The official bhavcopy importers exist but are not the live API’s configured source and were not substituted. A licensed provider remains an operational decision, not a defect in this task.

## MD-06 — Runtime held-position refresh bypasses `ingestion.enabled`

**Severity:** Low operational / observability risk
**Area:** API runtime loop vs configured ingestion
**Software defect:** **No** — current runtime design; risk is semantic and operational
**Status:** **OPEN documentation/risk; no code or configuration change was made**

### Evidence

- The application runtime loop is active (`task_running=true`, interval 3600 s; latest tick 2026-12-08T14:02:05Z).
- `_runtime_tick` calls `ingest_market_data(instrument_ids=holdings, intervals=["1d"], trigger="runtime")` every due interval, **without checking `ingestion.enabled`**.
- Current holdings contain only `XNSE:ACCEPT`; it is skipped before provider routing, so the 14:02:21Z report has 0 provider attempts, 0 quotes, 0 bars and 1 skipped fixture. No real held symbol exists in this runtime.
- Consequently the “last completed cycle” is a **selective held-position refresh**, not a full configured-universe cycle. The UI copy fix (MD-03) stops calling it successful, but it still must not be read as evidence of a 151-instrument refresh.

### Impact and resolution

If a real position is added while `ingestion.enabled=false`, this path could request that held symbol even though full-universe ingestion is disabled. That is an operational behavior to review before relying on “ingestion off” as a blanket no-provider guarantee. It is not causing the 98-company shortfall (the held symbol is a fixture and writes nothing). No change was authorized; the runtime was left running. Review this path separately when the operator decides the ingestion policy.

## MD-07 — Configuration universe count (0) differs from effective universe (151)

**Severity:** Low observability / semantics
**Area:** Status model
**Software defect:** **No**
**Status:** **Open documentation observation**

`ingestion.universe_size` reports the **configured** list (0), while `ingestion_health.universe_size` reports the **effective tracked daily-bar** universe (151). Both are truthful, but the two numbers can look contradictory unless the source field is read. The live UI uses the health feed and displays the effective universe/coverage. This was **not** changed, because changing the status schema is outside the requested copy fix and no incorrect calculation was found.

## Non-defect observations retained

- The last `last_report` at 13:02:05Z requested only `XNSE:ACCEPT`; it is a selective runtime position refresh, not a full provider cycle. The old copy is fixed; the underlying selective behavior is intentional for the held fixture.
- The three eligible companies carry 2026-12-04 bars and pass the five-day gate, but they are not the latest 2026-12-08 session. The UI discloses the snapshot; it does not call those bars current-session bars.
- The active store has 4,949 instruments, 39,927 bars and 4,247 observations; 4,946 map correctly to `.NS`/`.BO`, while the three fixtures have no Yahoo mapping. No duplicate, malformed or future-dated bar was found.
- No ranking-calculation, ordering, dedupe, timezone, snapshot-consistency or stale-promotion defect was reproduced. The exact 101/127/26/75/3/4/98/123 reconciliation and 3/3 panels were verified.
- No financial state was changed. No order, approval, wallet, ledger, portfolio or capital route was called.

## Register conclusion

The active product truthfully shows a **3/20** coverage state and an **operator-stopped** feed. The software path tested here is correct; the full-coverage acceptance cannot be completed without an authorized data-only ingestion run. **Overall status: PARTIAL; full coverage BLOCKED.**

## Addendum — 2026-12-09 authorized live ingestion

**MD-01 and MD-02 are resolved for this run.** One authorized full-universe cycle inserted 719 bars and produced 101 eligible companies / 127 eligible listings / 20 Top / 20 Bottom. The configured worker remains disabled and stopped; the run was manual and bounded.

### MD-08 — Last-cycle banner is overwritten by a fixture-only runtime skip

**Severity:** Medium observability
**Status:** **FIXED — 2026-12-09 remediation; see addendum**

After the full cycle finished at 15:01:32Z, the existing runtime loop ran at 15:06:49Z for `XNSE:ACCEPT` only. It made 0 provider attempts and wrote 0 bars, but it replaced `last_report`. The Rankings banner now says “requested 1 · succeeded 0 · skipped 1 · bars inserted 0 … last completed cycle 5 minutes ago.” The full 151-instrument cycle is not visible in that banner, although the ranking metrics and panels are correct. Evidence: `status-cycle17.json`, `ui-rankings-1440.png`, `ui-capture.out`.

### MD-09 — Existing runtime and PM schedulers write during a bounded operation

**Severity:** Medium operational
**Status:** **MITIGATED / DOCUMENTED — operation types and PM boundaries recorded; scheduler behavior preserved**

The runtime loop advanced the ingestion cycle counter from 16 to 17 with a fixture-only skip. The separate portfolio-management scheduler wrote one advisory `retain_cash` cycle (`pm_cycles` 44→45, `pm_decisions` 52→53, `pm_events` 176→180, `pm_snapshots` 44→45). Its payload says `financial_mutation=false`, `cash_mutation=false`, `balance_modified=false`, `order_submission=false`, and `pm_positions`/`pm_rebalances` are unchanged. No financial balance, holding, order, fill, ledger or capital value changed. No rollback was attempted.

### Updated register conclusion

**Data acceptance: PASS at 20/20. Process compliance: PARTIAL.** The exact-one-cycle condition was not met because two non-collection events advanced the counter; the last-cycle banner is misleading. Full report: `AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md`.

## Addendum — 2026-12-09 MD-08 and cycle-accounting remediation

**Verdict: PASS WITH LIMITATIONS.** MD-08 is fixed and the cycle model now separates full-universe work from partial work.

- **MD-08 closed.** `operation_id`, `operation_type`, `operation_status` and `universe_size` are recorded for each operation. `last_full_cycle` and `last_full_success` are persisted separately from `last_report` and `last_success_report`. The Rankings banner reads the full-cycle record and shows the latest operation separately. The 2026-12-09 full cycle was recovered from the recorded evidence; the later fixture skip remains the latest operation.
- **Cycle accounting corrected.** `cycles` remains a process-local total. `full_cycles` and `operation_counts` are durable in the health sidecar. Full-universe scope is decided by comparing the requested IDs with the effective tracked universe, not by the trigger string. Fixture-only requests are classified before the runtime/session-UI fallback.
- **Failed and interrupted work is distinct.** A failed full attempt updates `last_full_cycle` but not `last_full_success`. A cancelled run records `operation_status=interrupted` before re-raising. A duplicate operation ID does not add a second record; same-clock operations with different IDs are not dropped.
- **MD-09 documented.** The PM cycle was an existing hourly runtime-hosted review. It was due at 15:06:49Z, was not called by ingestion, and its persisted payload has `financial_mutation=false`, `cash.balance_modified=false`, `order_submission=false`, `execution_outcome=not_submitted`, empty positions and a zero-change rebalance. PM tables stayed at 45 cycles / 53 decisions / 180 events / 45 snapshots / 2 positions / 11 rebalances during the remediation check.
- **Financial note.** A `long term` portfolio was created externally at 15:42–15:43Z, before the remediation restart. It was not created, changed or removed by this task. No financial write occurred during the restart or verification. All 18 main financial tables were byte-identical immediately after the authorized ingestion.
- **Tests.** 167 passed, 2 skipped, 7 subtests passed; Rankings Node 11/11; web build passed; `git diff --check` passed.

Full report: `MD08_CYCLE_ACCOUNTING_AND_PM_SCHEDULER_REMEDIATION_2026-12-09.md`.

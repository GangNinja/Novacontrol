# NovaMarket — Autonomous Cycle Defect Register

**Audit date:** 2026-12-10
**Parent report:** `AUTONOMOUS_CYCLE_LIVE_HEALTH_AUDIT_2026-12-10.md`
**Evidence:** `tmp/autonomous_cycle_live_health_audit_2026-12-10/`

---

## Summary

| Severity | Count | Meaning in this audit |
|---|---:|---|
| Critical | 0 | No proven unauthorized financial mutation, duplicate execution, corrupted ledger, false authorization or data corruption |
| High | 4 | Stops autonomous operation or separates official data from decision data |
| Medium | 8 | Recovery, safety, data-quality or observability defect with a clear workaround |
| Low | 6 | Clarity, static-check or provenance defect |
| **Total** | **18** | |

Severity was not raised for the missing exchange authorization. That is an intended fail-closed boundary, not a defect. It is a blocker in the parent report.

**Active** means the condition was present at the final live check (10:28 IST). **Residue** means the condition is a persisted side effect that is not currently changing.

---

## NM-AUD-01 — Autonomy lease expires during every monitoring cycle

| Field | Value |
|---|---|
| Severity | **High** |
| Type | Defect |
| Subsystem | Autonomy runtime / monitoring |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- Cycle `mon_30d99c8b2fd9464cb6f19d7aa74f0bed`: started 2026-12-10T04:21:01Z, failed 04:21:56Z (55 s).
- Cycle `mon_38699e3dd2394c989f3b60d966b14beb`: started 04:43:22Z, failed 04:44:26Z (63 s).
- Both errors: `the runtime lease is missing, expired or owned by another process`.
- Lease TTL 60 s. Monitoring timeout 120 s. Heartbeat interval is lease/3 (20 s).
- Runtime: `degraded`, `recovery_required=true`, lease expired 04:44:17Z, active cycle still the failed cycle.
- PM status: `lease_valid=false`; `safety.recovery_resumes_autonomy=false`.

**Root cause**

The monitoring cycle runs discovery and processing synchronously on the heartbeat path. The cycle lasts 55–63 s and blocks the lease renewal. The lease expires before the cycle checks it. The timeout (120 s) is longer than the lease (60 s), so a permitted cycle can always outlive the lease.

**Impact**

Every autonomy attempt can fail closed. PM and decision generation stop. The runtime needs an API restart or an explicit recovery. No financial mutation occurs, but no autonomous work completes.

**Frequency**

Both observed cycles today. The same pattern is recorded on each API start.

**Correction**

Renew the lease from an independent task or thread for the full cycle. Do not block the event loop. Make the lease TTL longer than the maximum cycle, or cap the cycle below the lease. Add a watchdog that records `degraded`, clears the failed active cycle and retries once with backoff.

**Regression test**

`test_monitoring_cycle_longer_than_lease_keeps_lease_valid`: a discovery hook sleeps for 90 s with a 60 s lease; the cycle must complete and the lease must remain valid. A second test must assert one recovery attempt and no duplicate cycle.

---

## NM-AUD-02 — PM depends on the API runtime and the autonomy lease

| Field | Value |
|---|---|
| Severity | **High** |
| Type | Defect / architecture |
| Subsystem | Portfolio management scheduler |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- `scheduler.hosted_by=novamarket_runtime`, `second_scheduler=false`.
- Latest PM cycle 2026-12-10T04:32:31Z; previous 2026-12-09T16:17:17Z. Gap: 12 h 15 min.
- PM now `running=false`, `lease_valid=false`, next due 05:32:31Z (11:02 IST), blocked.
- PM runtime state is `degraded` while `latest_cycle_status=completed`.

**Root cause**

PM is a job inside the API process. It requires the same autonomy lease as monitoring. When the API is down, PM does not run. When the lease expires, PM stops even if the API is up.

**Impact**

Portfolio reviews miss their hourly interval. A restart can produce a burst of catch-up cycles or one late cycle. The persisted cursor prevents duplicate portfolios, but the schedule is not independent.

**Frequency**

Every API outage and every failed autonomy cycle.

**Correction**

Move PM to the persistent host, or give PM its own scheduler and lease. Add a missed-review catch-up that runs once per portfolio and records the gap. Do not couple PM to the monitoring lease.

**Regression test**

`test_pm_catch_up_after_api_outage`: stop the API for two intervals, start it, run the scheduler; assert one catch-up cycle per portfolio and no duplicate `idempotency_key`.

---

## NM-AUD-03 — Decision and strategy pipeline is idle; UI says `Decision Completed`

| Field | Value |
|---|---|
| Severity | **High** |
| Type | Defect |
| Subsystem | Strategy / decision / UI |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- Latest decision run: 2026-12-08T09:45Z. Today: 0 runs.
- Signals: 1,584 total; latest 2026-11-26; 0 today.
- Proposals: 84 total; latest 2026-11-20; 0 today.
- Risk decisions: 84; latest 2026-12-01.
- Execution intents: 0. Paper orders: 1 (2026-11-20). Fills: 1.
- Service page shows `Decision Completed` for XNSE and XBOM without a date.

**Root cause**

AT-03 starts from a completed monitoring cycle. The monitoring runtime has no completed cycle for 2026-12-10, so no decision run starts. The Service card reports the last known stage, not the last run timestamp.

**Impact**

No decision uses 2026-12-10 data. The operator sees a completion label that is two days old. This is the clearest "appears autonomous but is idle" case.

**Frequency**

Continuous since the 2026-12-08 run.

**Correction**

After NM-AUD-01 is fixed, run one full cycle and one decision run. Add `last_decision_at` and `data_as_of` to the Service card, and show `Idle` or `Stale` when the date is not today.

**Regression test**

`test_completed_cycle_starts_decision_run_with_current_data`; `test_service_decision_card_shows_last_run_date`; `test_failed_cycle_does_not_show_decision_completed`.

---

## NM-AUD-04 — Split data architecture separates the host official stores from the API decision store

| Field | Value |
|---|---|
| Severity | **High** |
| Type | Defect / architecture |
| Subsystem | Market data / rankings / decisions |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- Host config: `data_dir=data/service`, with `xnse/` and `xbom/` stores, 1 instrument per exchange.
- API: `data_dir=.runtime/nvm-final/data`, 4,949 instruments.
- December 9 official catch-up: 1 bar per exchange in the host stores; checkpoint complete at 16:15:29Z.
- Rankings: latest run 2026-12-09T15:08:46Z, `market_data_at` 2026-12-09T03:45Z, 101 NSE / 0 BSE selections. It reads the API store, not the host bhavcopy.
- The API's 150 daily bars for 2026-12-09 are from Yahoo, timestamped at the session open.

**Root cause**

The host lifecycle and the API/decision runtime use different SQLite stores and different instrument catalogues. The official ingestion pipeline has no write path into the ranking and decision store.

**Impact**

The official closing data does not affect rankings, PM or decisions. Coverage differs by three orders of magnitude. The system can appear to have current official data while decisions use a separate feed. This is a data-integrity risk, not a present corruption.

**Frequency**

Every official ingestion and every ranking cycle.

**Correction**

Use one store for the instrument catalogue, official bars, rankings and decisions. If separation is required, add a verified sync step from the host bhavcopy to the API store and record the source and as-of time. Add a coverage assertion before ranking.

**Regression test**

`test_official_bhavcopy_changes_next_ranking_inputs`: ingest a known official close into the host store; assert the next ranking run reads that close and that the instrument coverage is identical in both stores.

---

## NM-AUD-05 — Premarket ran late with no late or missed marker

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Operational / observability |
| Subsystem | Scheduler / exchange lifecycle |
| Active | Event occurred; marker still missing |
| Software-fixable | Yes |

**Evidence**

- XNSE premarket at 09:42:49 IST; XBOM at 09:44:03 IST.
- Expected 09:00; market open 09:15.
- No session event between 2026-12-09T15:43:39Z and 2026-12-10T04:12:49Z.
- Action outcome `ready`; no `late`, `missed` or `started_at` field.
- The host heartbeat is fresh now. The cause of the gap is not recorded.

**Root cause**

The premarket action records only completion. It does not record the stage start or compare completion with the scheduled time. A sleep/resume, a long provider call or a slow first tick all look identical.

**Impact**

The operator cannot tell whether premarket ran on time. A late run still enables the day. No unsafe action occurred because authorization is missing.

**Frequency**

Once today; the detection gap is permanent.

**Correction**

Record `started_at` and `scheduled_at` on the action. Mark `late=true` when the completion is after the open. Emit `schedule.missed` or `schedule.late` for both exchanges. Show the late state in the Service UI.

**Regression test**

`test_premarket_completed_after_open_is_marked_late`; `test_no_event_window_is_reported_as_missed`.

---

## NM-AUD-06 — Persisted runtime says `running` while the API computes `degraded`; Discovery says `Ready`

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect |
| Subsystem | Autonomy state / UI |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- `autonomy_runtime` row: `runtime_state=running`, `last_error=''`, `last_reason='application start'`, updated 04:43:22Z.
- API `/market/autonomy/status`: `runtime_state=degraded`, `recovery_required=true`, `last_error='the runtime lease could not be renewed'`.
- Lease expired 04:44:17Z; no write to the runtime row.
- Discovery page: `ENGINE Ready`, "Last cycle 16 minutes ago".

**Root cause**

The runtime row is written on start. Lease expiry is computed in the API layer and is not persisted to the row. Discovery reads the row or a cached status, not the computed lease state.

**Impact**

An operator or a script that reads the database sees a healthy runtime. The UI shows Ready after a failed cycle. This delays recovery and hides the fault.

**Frequency**

After every lease expiry.

**Correction**

Persist `degraded`, `last_error` and `recovery_required` when the lease is found invalid. Make Discovery read the same computed status as the API. Clear the failed active cycle or mark it recoverable.

**Regression test**

`test_runtime_row_is_degraded_when_lease_expires`; `test_discovery_ready_requires_valid_lease_and_completed_cycle`.

---

## NM-AUD-07 — Host journal flood of lease renewal failures

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect / observability |
| Subsystem | Host service journal |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- 228 `svc_events` at 10:28 IST.
- 178 events today; all are `lease.renewal_failed`.
- First today 04:14:22Z; last 04:59:15Z. About 4 per minute.
- The journal has no successful renewal, no recovery and no scheduled-operation event today.
- The Service page journal is filled with these rows.

**Root cause**

The host attempts to renew both exchange leases every 15 s while authorizations are missing. Each failed renewal writes an event. There is no deduplication or rate limit.

**Impact**

The journal is unusable for diagnosis. It grows by about 5,700 rows per day. A real failure is hidden among identical rows.

**Frequency**

Continuous while authorization is missing.

**Correction**

Log one failure per state change, not per tick. Add a summary counter and a recovery event. Rate-limit repeated identical events.

**Regression test**

`test_repeated_lease_failure_is_logged_once_per_state_change`; `test_successful_renewal_clears_the_failure_state`.

---

## NM-AUD-08 — Orphan portfolio wallet from non-atomic creation

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect / financial hygiene |
| Subsystem | Wallet / portfolio creation |
| Active | Residue |
| Software-fixable | Yes |

**Evidence**

- `pfw_ea1d3e0018166d579b38`, label `long term (long_term)`, balance 0.00, created 2026-12-09T15:42:32Z.
- No portfolio row uses this wallet as `wallet_id` or `funding_wallet_id`.
- A second long-term portfolio `pf_ab036c73f37d851bebc3` was created at 15:43:11Z with wallet `pfw_ab036...`.
- The failed attempt has no rollback record.

**Root cause**

The creation flow inserts the funding wallet before the portfolio. A failure between the two inserts leaves the wallet. The two writes are not in one transaction.

**Impact**

Wallet and portfolio counts diverge. Reports that list wallets without portfolios show a phantom book. No funds are lost; the orphan has 0 balance.

**Frequency**

At least one occurrence. The failure path may repeat on any validation error.

**Correction**

Create the wallet and portfolio in one transaction, or delete the wallet when the portfolio insert fails. Add a reconciliation check that reports orphan `pfw_` wallets.

**Regression test**

`test_portfolio_creation_rolls_back_wallet_on_failure`; `test_no_orphan_pfw_wallet_after_failed_creation`.

---

## NM-AUD-09 — Financial mutations have no actor attribution; audit log is stale

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect / auditability |
| Subsystem | Wallet / audit |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- 999,000,000 withdrawal at 2026-12-09T15:38:47Z, idempotency `web-withdraw-fed59781-...`.
- 20,000 transfer at 15:43:13Z, idempotency `pf-fund-pf_ab036...`.
- Wallet transactions and ledger entries have no actor, request ID or session field.
- `data/audit/audit.jsonl` last modified 2026-12-05 and has no 2026-12-09 entries.
- The long-term portfolio was created at 15:43:11Z and the funding transfer followed.

**Root cause**

The financial write path stores the idempotency key and description, but not the authenticated principal. The automation audit log is not on this path.

**Impact**

The audit can show what happened but not who did it. A future unauthorized mutation would be indistinguishable from an operator action. This is a control gap, not proof of misuse.

**Frequency**

Every financial mutation.

**Correction**

Add `actor`, `request_id` and `source` to wallet transactions and ledger entries. Write the same fields to the audit log in the same transaction. Include the route and the authenticated principal.

**Regression test**

`test_financial_mutation_records_actor_and_request_id`; `test_audit_log_contains_every_wallet_transaction`.

---

## NM-AUD-10 — Markets page ingests data on view

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect / side effect |
| Subsystem | Frontend / market data |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- `web/src/pages/MarketOverview.tsx` posts `/market/data/ingest` for the selected instrument on mount and on the refresh interval.
- Trigger is `session-ui` when the market is closed and `live-ui` when it is open. Intervals are `["1d","1m"]` or `["1m"]`.
- The audit's page load created a `session_ui` operation and changed the "latest operation" in the rankings banner.
- The data status shows a 1-instrument partial refresh at 04:28:52Z with 1 quote duplicate.

**Root cause**

The page treats the provider refresh as part of rendering. There is no explicit operator action and no read-only mode.

**Impact**

Viewing a page writes bars and quotes, consumes provider quota and changes freshness and operation labels. It breaks the expectation that the audit is read-only. It can also mask a stale feed.

**Frequency**

Every page open and every refresh interval while an instrument is selected.

**Correction**

Make the view read stored data only. Provide an explicit "Refresh this instrument" button for ingestion. If auto-refresh is required, use a cached quote read, not a provider write.

**Regression test**

`test_market_overview_does_not_ingest_on_mount`; `test_explicit_refresh_button_calls_ingest_once`.

---

## NM-AUD-11 — Contradictory and stale UI status labels

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Defect / observability |
| Subsystem | Service, PM, Discovery, Wallet UI |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- Service header: `CONNECTING` / `SESSION UNKNOWN`; body: Running / OPEN.
- Service: `NEXT SESSION 11 Dec 09:15` and `No scheduled session recorded`.
- Service: `LEASES Consistent` and `0 valid of 2`.
- Service: `Decision Completed` with the last decision on 2026-12-08.
- Discovery: `ENGINE Ready` after the failed cycle.
- PM: header `CONNECTING` / `SESSION UNKNOWN`; command overview empty; status `Completed`.
- Wallet: header `CONNECTING`; primary ₹0.00.

**Root cause**

Different widgets read different sources: host service state, exchange state, computed API status, local connection state and cached stage labels. There is no single source of truth for "session", "lease" and "last decision".

**Impact**

The operator cannot trust a green or `Ready` label. The UI hides the failed autonomy cycle and the idle decision pipeline.

**Frequency**

Continuous.

**Correction**

Use one status contract for session, lease and last operation. Show timestamps and data-as-of dates. Replace `Ready` with `Ready (last cycle failed)` or `Degraded`. Do not show `Consistent` when zero leases are valid.

**Regression test**

`test_service_header_matches_exchange_session_state`; `test_ready_requires_valid_lease`; `test_zero_valid_leases_is_not_consistent`; `test_decision_card_shows_last_run_date`.

---

## NM-AUD-12 — Market coverage and index snapshot gap

| Field | Value |
|---|---|
| Severity | **Medium** |
| Type | Limitation / observability |
| Subsystem | Markets data |
| Active | Yes |
| Software-fixable | Partly (provider coverage) |

**Evidence**

- 105 of 2,476 stocks have a stored quote.
- 155 of 4,949 listings are shown.
- 2,371 listings have no stored quote.
- Index snapshot: 2026-11-05, over one month old.
- The page labels the source as "stored provider observations" and does not show a stale badge for the index.

**Root cause**

The daily feed is stopped and the stored quote coverage is limited. The index feed is separate and has not updated since 2026-11-05.

**Impact**

The Markets screen is not a complete market view. Rankings still use the latest daily bars and are not affected by the missing intraday quotes, but an operator can mistake the sparse board for a market-wide halt.

**Frequency**

Continuous while ingestion is off.

**Correction**

Show coverage explicitly ("105 of 2,476 quoted") and a stale badge for the index. Either restore the index feed or hide the index panel. Do not present a partial board as complete.

**Regression test**

`test_markets_board_reports_quoted_and_total_counts`; `test_stale_index_snapshot_is_labelled`.

---

## NM-AUD-13 — `full_cycles` resets after API restart

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Defect / observability |
| Subsystem | Market data status |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- API `/market/data/status`: `full_cycles=0`, `last_full_report=null`.
- Durable `novamarket.market_health.json`: `full_cycles=1`, `last_full_cycle_at=2026-12-09T15:01:32Z`, 151 requested / 149 succeeded / 719 bars.
- The Rankings banner uses the durable block and shows the last full cycle correctly.

**Root cause**

The engine's in-process counter is not loaded from the durable health record on start. The durable block is separate.

**Impact**

An operator who reads the top-level API status sees zero full cycles after a restart, while the banner shows one. The history is not lost, but the status is inconsistent.

**Correction**

Initialize the process counters from the durable health record. Or remove the process-local copies and expose only the durable block.

**Regression test**

`test_full_cycle_counter_survives_api_restart`; `test_top_level_status_matches_health_file`.

---

## NM-AUD-14 — Mypy fails in `universe/service.py`

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Defect / static check |
| Subsystem | Universe service |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- `mypy src/novacontrol/novamarket` fails with 2 errors:
  - `universe/service.py:201`: Incompatible types in assignment (expression has type `str`, variable has type `dict[str, str] | None`).
  - `universe/service.py:203`: `"dict[str, str]" has no attribute "replace"`.

**Root cause**

A variable is reused for two types: the persisted row dict and a string reason. The type narrowing is lost when the variable is reassigned.

**Impact**

The release gate is red. The runtime path still works, but the static contract is broken.

**Frequency**

Every mypy run.

**Correction**

Use separate names for the row and the reason string. Add a narrow helper that returns `str`.

**Regression test**

`mypy src/novacontrol/novamarket` must pass in CI.

---

## NM-AUD-15 — Lease failure is labelled `DISCOVERY_PROVIDER_FAILURE`

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Defect / diagnostics |
| Subsystem | Monitoring error mapping |
| Active | In persisted records |
| Software-fixable | Yes |

**Evidence**

- Both failed cycles have `error_code=DISCOVERY_PROVIDER_FAILURE`.
- The error text is `the runtime lease is missing, expired or owned by another process`.
- No provider call failed in those cycles.

**Root cause**

The error code is chosen from the stage (discovery) rather than the exception type. A lease error is mapped to the provider failure code.

**Impact**

The operator looks at the provider instead of the lease. This slows diagnosis and can hide the real cause.

**Frequency**

Every lease failure in monitoring.

**Correction**

Map lease errors to `LEASE_INVALID` or `LEASE_EXPIRED`. Keep `DISCOVERY_PROVIDER_FAILURE` for provider exceptions only.

**Regression test**

`test_lease_failure_uses_lease_error_code`; `test_provider_exception_uses_provider_error_code`.

---

## NM-AUD-16 — 2026-12-08 official bar is not in the checkpoint

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Data provenance |
| Subsystem | Official ingestion |
| Active | Static |
| Software-fixable | Yes |

**Evidence**

- XNSE official bars: 2026-11-27, 12-07, 12-08, 12-09.
- XBOM official bars through 2026-12-09, including 12-08.
- Checkpoint `completed_dates`: `["2026-12-07","2026-12-09"]`.
- The checkpoint was updated 2026-12-09T16:15:29Z.

**Root cause**

The checkpoint was written by the catch-up for 12-07 and 12-09. The 12-08 bar came from an earlier path and was not added to the list, or the list is not a complete history.

**Impact**

A repeat ingestion can re-read 12-08. The bar identity is idempotent and no duplicate exists, but the checkpoint cannot prove the bar's origin.

**Frequency**

One known date.

**Correction**

Record every official bar date in the checkpoint, with source and insert time. Backfill 12-08 with its provenance.

**Regression test**

`test_checkpoint_lists_every_official_bar_date_in_the_store`.

---

## NM-AUD-17 — Wallet headline and API balance use different scopes

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Defect / clarity |
| Subsystem | Wallet UI / API |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- Wallet page: primary wallet available ₹0.00.
- API `user_balance`: ₹182,001.68.
- The API total includes acceptance and test wallets. The primary operator wallet is 0.
- The UI shows long-term ₹20,000, swing ₹10,00,000, core short-term ₹0.

**Root cause**

The page shows the primary wallet and book allocations. The API summary aggregates all user-visible wallets. The labels do not state the scope.

**Impact**

The operator can believe ₹182,001.68 is available when the primary wallet is empty. No transfer is possible from a zero wallet, so the financial risk is low.

**Frequency**

Continuous.

**Correction**

Label the scopes: "Primary wallet available", "Total across test/acceptance wallets", "Book allocations". Use one number for the headline.

**Regression test**

`test_wallet_headline_uses_primary_wallet_scope`; `test_api_balance_breakdown_matches_ui_labels`.

---

## NM-AUD-18 — Lease and next-session wording is contradictory

| Field | Value |
|---|---|
| Severity | **Low** |
| Type | Defect / clarity |
| Subsystem | Service UI |
| Active | Yes |
| Software-fixable | Yes |

**Evidence**

- `LEASES Consistent` with `0 valid of 2`.
- `NEXT SESSION 11 Dec 09:15` with `No scheduled session recorded`.
- The host `next_operation` is empty; the next exchange session is 2026-12-11 09:15.

**Root cause**

The widget uses a fixed "Consistent" label and a separate empty next-operation field. It does not reconcile the two sources.

**Impact**

The operator cannot tell whether the schedule is known. The labels undermine trust in the healthy parts.

**Frequency**

Continuous while no next operation is persisted.

**Correction**

Show `0 of 2 leases valid`, not `Consistent`. If the next session is known from the calendar, show it as the next session and show the next *operation* separately. If no operation is persisted, say so.

**Regression test**

`test_zero_valid_leases_is_not_labelled_consistent`; `test_next_session_and_next_operation_are_separate`.

---

## Severity rationale

**Why no Critical**

- No unauthorized financial mutation is proven. The 999M withdrawal and 20k transfer are balanced paper entries with web/operator idempotency keys. The lack of an actor is NM-AUD-09, not proof of unauthorized access.
- No duplicate execution: action keys, bar identities and PM idempotency keys are unique.
- The ledger reconciles: 46 entries, sum 0, every wallet difference 0.
- Authorization is `MISSING` and fail-closed. There is no false authorization.
- Data quality is clean after the correct numeric check: 0 invalid, 0 future, 0 duplicate bars.

**Why the top defects are High, not Critical**

They stop autonomous operation and can feed stale or split data to decisions. They do not move money, duplicate a fill or corrupt the ledger. If a future authorization grant makes activation possible, NM-AUD-01 and NM-AUD-04 become the first controls to fix before any order path is enabled.

---

## Phase 1 final status (2026-12-15)

Verdicts and evidence: `NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md`.

| Item | Verdict |
|---|---|
| NM-AUD-01 lease | PASS (isolated) — `NM_AUD_01_LEASE_REPORT_2026-12-15.md` |
| NM-AUD-02 scheduler | PASS (isolated) — `NM_AUD_02_SCHEDULER_REPORT_2026-12-15.md` |
| NM-AUD-03 decisions | PASS (fresh path in controlled clock) — `NM_AUD_03_FRESH_DECISION_REPORT_2026-12-15.md` |
| NM-AUD-04 consumers | PASS (isolated) — `NM_AUD_04_CONSUMER_INTEGRATION_REPORT_2026-12-15.md` |
| Autonomy heartbeat shown as `—` | Fixed: `heartbeat_at` now returned by runtime status |
| Rankings duplicate keys | Fixed (`web/src/pages/Rankings.tsx`) |
| FC-TGT forecast target | Fixed (`forecasting/engine.py`) |

---

## Reconciliation of all 18 defects (2026-12-15)

Historical text above is unchanged. This section records the current status. Verdicts: PASS, PASS WITH LIMITATIONS, PARTIAL, BLOCKED or OPEN. "Isolated" means the isolated copy on port 8001. "Production" means the host store, which was not changed.

Evidence key: named regression tests listed in each entry do NOT exist in `tests/`. Batch regression (2,619 passed in 81 files) does not cover them by name.

| ID | Severity | Current verdict | Source change | Focused test | Integrated acceptance | Isolated vs production | Limitation |
|---|---|---|---|---|---|---|---|
| NM-AUD-01 | High | PASS | `autonomy/runtime.py` renewal on cycle and keeper thread | Named test missing; autonomy batches pass | Lease run: takeover, fence, restart (`nm01_lease.log`) | Isolated | Not proven on production store |
| NM-AUD-02 | High | PASS | Scheduler restart path | Named test missing; scheduler batches pass | Restart x2, one catch-up (`tmp/nm_acceptance/scheduler/`) | Isolated | Not proven on production |
| NM-AUD-03 | High | PASS (controlled clock) | Fresh cycle path; stale labels in UI | Named test missing | Fresh path in controlled clock (`drun_7a5137ccec2ca014`, blocked `technical_context_insufficient`). UI shows Cycle Stale and Decision Not Current | Isolated and controlled clock | Live clock outside trading hours; no live fresh decision |
| NM-AUD-04 | High | PASS | Bridge import into isolated store (209 bars) | Ruff-clean bridge test; batches pass | Consumer trace, baseline 8002 still `STALE_DATA` | Isolated | Production store still lacks the bars |
| NM-AUD-05 | Medium | OPEN | None found | Missing | Not run | Neither | No `schedule.late` marker in source |
| NM-AUD-06 | Medium | PARTIAL | `_mark_degraded` in `autonomy/runtime.py` | Missing | Not run | Neither | Discovery consistency not shown |
| NM-AUD-07 | Medium | PARTIAL | Independent renewal thread | Missing | Not run | Neither | Log flood not measured |
| NM-AUD-08 | Medium | OPEN | None found | Missing | Not run | Neither | Atomic wallet creation not checked |
| NM-AUD-09 | Medium | OPEN | None found | Missing | Not run | Neither | Actor attribution not checked |
| NM-AUD-10 | Medium | OPEN | Ingest-on-view path not found | Missing | Not run | Neither | Needs a code search and UI check |
| NM-AUD-11 | Medium | PARTIAL | Service card shows Cycle Stale and Stopped | Missing | Service desktop and mobile captured | Isolated | Header shows RUNNING while card shows Stopped; open |
| NM-AUD-12 | Medium | OPEN | None found | Missing | Not run | Neither | Coverage gap not closed |
| NM-AUD-13 | Low | OPEN | `full_cycles` still process-local (`marketdata/engine.py`) | Missing | Not run | Neither | Unfixed by source read |
| NM-AUD-14 | Low | PASS (likely) | `universe/service.py` mypy clean | Missing | mypy clean on 4 files | Neither | Full `mypy src` not run |
| NM-AUD-15 | Low | PARTIAL | `LEASE_INVALID` in `autonomy/monitoring.py` | Missing | Not run | Neither | Label not verified at runtime |
| NM-AUD-16 | Low | OPEN | None found | Missing | Not run | Neither | Production checkpoint not updated |
| NM-AUD-17 | Low | OPEN | None found | Missing | Not run | Neither | Scope not checked |
| NM-AUD-18 | Low | OPEN | Service still reads "Next session" | Missing | Service page captured | Isolated | Wording not changed |

Also fixed in this phase, not in the register list: FC-TGT (`forecasting/engine.py`), Rankings duplicate keys (`web/src/pages/Rankings.tsx`), Autonomy heartbeat (`heartbeat_at` in `autonomy/runtime.py` status).

Campaign verdict: NOT CLOSED. PASS: 01, 02, 03 (controlled clock), 04. Likely PASS, not confirmed: 14. PARTIAL or OPEN: 05–13, 15–18. Production main file and WAL: hashes recorded, integrity not checked, stale host lock `data/service/service.lock` (PID 21804, not running) not resolved.

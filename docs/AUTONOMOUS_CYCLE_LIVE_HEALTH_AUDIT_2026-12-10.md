# NovaMarket — Live Autonomous Cycle Health Audit

**Audit date:** 2026-12-10 (IST)
**Scope:** `novamarket/` only. Read-only audit. No code fixes, no host start or stop, no ingestion trigger, no financial mutation, no authorization creation.
**Evidence:** `tmp/autonomous_cycle_live_health_audit_2026-12-10/`
**Related documents:** `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`, `AUTONOMOUS_CYCLE_REMEDIATION_PLAN_2026-12-10.md`

---

## 1. Overall autonomous-cycle verdict

**FAIL — NOT AUTONOMOUS.**

The host, API and UI are running. The NSE and BSE lifecycle states fail closed because both exchange authorizations are `MISSING`. No financial corruption was found: every wallet reconciles, the ledger sums to zero and no invalid, future or duplicate market bars were found.

The autonomy engine is not operational:

- The monitoring runtime fails after almost every cycle. It cannot renew its 60-second lease while it runs a cycle that lasts 55–63 seconds.
- Portfolio management (PM) is hosted by the API runtime. It stops when the API stops. It also waits for a valid autonomy lease, so it is blocked after each failed cycle.
- The strategy and decision pipeline last ran on 2026-12-08. It produced zero signals and zero decisions on 2026-12-10.
- The host official data stores and the API ranking and decision store are separate. The 2026-12-09 official catch-up wrote one bar per exchange into the host stores. The rankings read a different database and did not use that catch-up.
- The operator UI shows `Running`, `OPEN`, `Decision Completed` and `ENGINE Ready` while the runtime is degraded and the decision pipeline is idle.

The correct parts are the fail-closed authorization gate, the durable December 9 ingestion checkpoint, the reconciled paper ledger and the MD-08 separation of the last full cycle from the latest operation in the Rankings banner.

**Confidence:** High for the live state and persisted evidence. The 15:30 close and the 18:00 official ingestion are in the future and are not verified. Live broker activation and order execution are not verified because no authorization exists.

---

## 2. Current host and runtime status

| Component | PID | Started (IST) | State | Evidence |
|---|---:|---|---|---|
| Host launcher | 1964 | 2026-12-09 21:13:35 | Running | Process table, `process_tree.json` |
| Autonomous host | 12808 | 2026-12-09 21:13:34 | Running, heartbeat fresh | `svc_12808_1796831019`; heartbeat 2026-12-10T04:49:24Z |
| API | 41632 | 2026-12-10 10:12:31 | Running on 8035 | `/health` instance `ddb9e766d6204f5d855f49a78d2548d0` |
| UI (Vite) | 32188 | 2026-12-09 19:34:21 | Running on 5175 | Process table; Chrome captures |
| Second host | — | — | None found | Only one `novamarket.host` process |
| Extra NovaControl server | — | — | Port 8001, unrelated | Out of scope |

- **Host service ID:** `svc_12808_1796831019`.
- **Heartbeat age:** 13.5 s at 2026-12-10T04:49:37Z. The host is alive.
- **Recovery count:** 5. `last_exit_reason` is empty.
- **Host lock:** `data/service/service.lock` is held. A read returns "Device or resource busy". The file is empty.
- **Next operation:** empty in `svc_state` (`next_operation`, `next_operation_at`). The UI shows "No scheduled session recorded".
- **Next session:** 2026-12-11 09:15 IST from the exchange calendar.
- **Host data directory:** `data/service` with separate `xnse/` and `xbom/` stores.
- **API data directory:** `.runtime/nvm-final/data`.
- **API instance churn during the audit:** 09:50, 10:01 and 10:12 IST. The 10:01 and 10:12 restarts were made by a separate concurrent remediation session. The audit did not restart any process.
- **Autostart task:** `NovaMarket`, state `Ready`, last run 2026-12-09 09:32:47, last result `-1073741510`. It did not start the host during this audit.
- **Host journal:** 228 events at final check. 178 events on 2026-12-10, all of type `lease.renewal_failed`. This is 100% of today's service journal. The journal continues to grow at about 4 events per minute.

The host is running the intended nested worktree source. The API serves the same worktree. The UI proxies to 8035.

---

## 3. Scheduler execution status

### Expected and actual operations for 2026-12-10

| Operation | Expected (IST) | Actual | Status |
|---|---:|---|---|
| Premarket | 09:00 | XNSE 09:42:49; XBOM 09:44:03 | **Late**, executed, no lateness marker |
| Market open | 09:15 | No `market_open` action | **Not run**. Authorization gate returned first |
| Activation target | 09:30 | No activation | **Blocked**, `MISSING` authorization |
| Market close | 15:30 | Future at audit time | **Not verified** |
| Official ingestion | 18:00 | Future at audit time | **Not verified** |

### Persisted exchange actions for 2026-12-10

XNSE and XBOM each have exactly three actions:

1. `premarket_refresh` — passed.
2. `premarket_proposals` — passed.
3. `premarket` — ready.

The three actions have the same timestamp per exchange. No `market_open`, activation, close, reconciliation or official ingestion action was persisted today.

### Timing findings

- The first session event today is XNSE at 04:12:49Z (09:42:49 IST). The last event before that is 2026-12-09T15:43:39Z. There is no event between the previous close and 09:42 today.
- XBOM first ran at 09:44:03 IST.
- The premarket ran 27–29 minutes after the 09:15 open and 42–44 minutes after the 09:00 target.
- The action is recorded as `ready` with no `late` flag and no missed-window event.
- The cause is not proven. A machine sleep/resume is consistent with the gap and with the API being down until 09:50. The host does not record the stage start time, so the delay cannot be attributed from the evidence.
- The exchange state is `OPEN` / `awaiting_authorization`. `next_action` is `await_authorization` and `next_action_at` is null. The host polls authorization every 15 seconds.
- The close is handled by state detection on the 15-second host tick. No explicit close schedule is persisted. It is not verified today.

### Scheduler properties

| Property | Result | Evidence |
|---|---|---|
| Executes automatically | Partly | Premarket ran; open and activation did not |
| Correct time | No today | Premarket 42–44 min late |
| Exactly once | Yes for premarket | One action key per exchange/date |
| Recovers after host restart | Host persisted | Host started 2026-12-09, still alive |
| Handles missed schedules | No late/missed marker | Late premarket recorded `ready` |
| Handles crash | Not tested live | API restarts are external |
| Delayed jobs | Executed late, not flagged | 09:42 actions |
| Prevents duplicates | Action keys | No duplicate action rows |
| Holidays / closure | Exchange store state | Not exercised today |
| Resume after interruption | Not proven | No recovery record for the late start |

A scheduler state of `READY` was not used as proof of execution. All results above come from persisted action and event rows.

---

## 4. NSE status

**Store:** `data/service/xnse/novamarket.sqlite3`

- **Session state:** `OPEN` / `open`, lifecycle `awaiting_authorization`, trading date 2026-12-10.
- **Premarket:** ready at 09:42:49 IST. Refresh and proposals passed at the same time.
- **Market open:** not recorded. The authorization gate blocked before the open checks.
- **Activation:** refused. Authorization `MISSING`: "no recurring paper-only authorization is stored; the runtime may not start".
- **Authorization:** `allowed=false`, `MISSING`. No lease. The state is fail-closed.
- **Data collection eligibility:** not evaluated. The gate stops at authorization.
- **Market data processing:** no new NSE bar today. Last official bar is 2026-12-09T10:00Z.
- **Close and reconciliation:** not due at audit time.
- **Official ingestion:** not due at audit time.
- **Checkpoint:** `completed_dates` lists 2026-12-07 and 2026-12-09, updated 2026-12-09T16:15:29Z. The 2026-12-09 catch-up inserted 1 bar from 2,969 bhavcopy rows. Duplicate, conflict and rejected are 0.
- **Instrument coverage in host store:** 1 instrument (`RELIANCE`). 4 official daily bars: 2026-11-27, 12-07, 12-08, 12-09.
- **Checkpoint anomaly:** the store has a 2026-12-08 official bar, but the checkpoint does not list 2026-12-08. Provenance of that bar is not recorded. No duplicate exists.
- **Session events today:** 162. 161 are `authorization` / `blocked`. One is `premarket_readiness` / `ready`.

NSE did not report a false success. It correctly records blocked authorization.

---

## 5. BSE status

**Store:** `data/service/xbom/novamarket.sqlite3`

- **Session state:** `OPEN` / `open`, lifecycle `awaiting_authorization`, trading date 2026-12-10.
- **Premarket:** ready at 09:44:03 IST. Refresh and proposals passed at the same time.
- **Market open:** not recorded. Authorization gate blocked.
- **Activation:** refused. Authorization `MISSING`, same reason as NSE.
- **Authorization:** `allowed=false`, `MISSING`. Fail-closed.
- **Data collection eligibility:** not evaluated.
- **Market data processing:** no new BSE bar today. Last official bar is 2026-12-09T10:00Z.
- **Close and reconciliation:** not due at audit time.
- **Official ingestion:** not due at audit time.
- **Checkpoint:** `completed_dates` lists 2026-12-07 and 2026-12-09, updated 2026-12-09T16:15:29Z. The 2026-12-09 catch-up inserted 1 bar from 5,093 bhavcopy rows. Duplicate, conflict and rejected are 0.
- **Instrument coverage in host store:** 1 instrument (`RELIANCE`). 203 official daily bars from 2026-02-02 to 2026-12-09.
- **Checkpoint anomaly:** a 2026-12-08 bar exists in the store but is not in the checkpoint list.
- **Session events today:** 162. 161 are `authorization` / `blocked`. One is `premarket_readiness` / `ready`.

The two exchanges are independent. NSE readiness is not used as BSE success, and BSE readiness is not used as NSE success. Both are honestly blocked.

---

## 6. Market-data freshness and closing-price correctness

### Coverage

| Metric | Value |
|---|---:|
| Instruments in API store | 4,949 (NSE 2,476, BSE 2,473) |
| Bars in API store | 40,959+ |
| Observations | 4,515 |
| Stock rows with a stored quote | 105 of 2,476 |
| Listings shown by Markets | 155 of 4,949 |
| Listings without a stored quote | 2,371 |
| Index snapshot | 2026-11-05 (over one month old) |

### Freshness

- Daily (`1d`) bars reach 2026-12-09T03:45:00Z. There are 150 bars for the 2026-12-09 session. The timestamp is the session open, not the close.
- One-minute (`1m`) bars reach 2026-12-10T04:46Z.
- Observations: 3,992 fresh, 11 stale, 31 delayed, 513 closed-market.
- No future timestamps.
- No duplicate bar identities on `(instrument, interval, observed_at, provider)`.
- All instrument currencies are INR.
- No malformed instrument IDs.
- **Invalid OHLCV count: 0.** The columns are stored as TEXT. An earlier string comparison suggested 609 invalid rows. Re-checking with `CAST(... AS REAL)` shows 0 rows where high < low, close is outside the range, open is outside the range, close is null, or close <= 0. The 609 figure is withdrawn.
- The daily bar timestamp is the session open (03:45Z / 09:15 IST). The official bhavcopy uses 10:00Z / 15:30 IST. This is a normalization difference between sources. It does not create duplicate identities, but it makes mixed-source freshness hard to compare.

### Closing prices

- The latest completed session is 2026-12-09. The API daily bars and the official bhavcopy both have 2026-12-09 closes.
- The rankings use `market_data_at` 2026-12-09T03:45Z. That is the 2026-12-09 daily bar for the 2026-12-09 session. It is the latest completed daily session at audit time, so the ranking snapshot is not stale by a full session.
- The Markets index snapshot 2026-11-05 is stale. It is a separate index feed and does not feed the rankings.
- No mixed-date snapshot was selected: `snapshot_mixed` is false.

### December 9 catch-up

**Completed.** Both exchanges persisted 2026-12-09 in the official checkpoint at 2026-12-09T16:15:29Z. Each inserted 1 bar for its single registered instrument. NSE processed 2,969 bhavcopy rows; BSE processed 5,093. Duplicate, conflict and rejected counts are zero. The audit did not repeat the ingestion.

The catch-up is complete for the host official stores. It is **not** reflected in the API ranking and decision store, which has 4,949 instruments and a separate bar history. This is the split-store defect.

---

## 7. Rankings status

- **Latest full ranking run:** `rank_COMBINED_2026-12-09T15:08:46.221819+00:00_9063be5b`, generated 2026-12-09T15:08:46Z.
- **Market data timestamp:** 2026-12-09T03:45Z (2026-12-09 session).
- **Combined:** 101 eligible of 102 companies. Top 20 and Bottom 20 are full.
- **NSE:** Top 20 full; Bottom 17 of 20. Three slots unavailable.
- **BSE:** Top 15 of 20; Bottom 4 of 20. BSE-source selections: 0.
- **Dual-listed companies:** 26. They are handled as one company, not as duplicate rows.
- **Excluded:** 1 company (`STALE_DATA`), last priced 2026-11-20.
- **Snapshot mixed:** false.
- **Latest operation:** `session_ui` (1-instrument refresh caused by the audit's Markets page load). The latest full cycle is separate.
- **Daily-bar feed:** stopped. `ingestion.enabled=false`, `running=false`. The banner says "Daily-bar feed stopped" and "Latest operation: session_ui".
- **Last full-universe cycle:** 2026-12-09T15:01:32Z; 151 instruments requested, 149 succeeded, 2 skipped, 0 failed, 719 bars inserted, 0 rejected.
- **Durable health file:** `full_cycles=1`; `operation_counts` = full_universe 1, partial 64, fixture_only 10, session_ui 2.
- **Top-level data status:** `full_cycles=0`, `last_full_report=null` after the API restart. The durable `ingestion_health` block still has the full cycle. The Rankings banner uses the durable block, so MD-08 remains correct for the operator. The top-level counter is process-local and resets. This is an observability inconsistency, not lost history.
- **MD-08:** the last completed full-universe cycle and the latest operation remain separately represented in the Rankings banner and the health file. Verified.

The rankings are honest about the feed stop and the snapshot. The per-exchange truncation is disclosed. A full BSE ranking is not available, so the combined list is NSE-dominated by construction.

---

## 8. PM autonomy status

- **Store:** `.runtime/nvm-final/data/novamarket_portfolio_management.sqlite3`.
- **Cycles:** 47 rows. **Decisions:** 55. **PM assessment rows:** 2. **Main portfolio positions:** 2 rows (1 open). **Rebalances:** 12.
- **Latest cycle:** `pmc_f5c8e592424b0b4f1d8c867a`, portfolio `pf_dfd5930e0cf2f0b3d67b`, status `completed`, trigger `scheduled`, at 2026-12-10T04:32:31Z.
- **Previous cycle:** `pmc_6cab432e76ab0722ef886871`, 2026-12-09T16:17:17Z. The gap is **12 h 15 min**.
- **Why the gap:** the API was down. PM is hosted by the API runtime, not the persistent host. `hosted_by: novamarket_runtime`, no second scheduler.
- **Current state:** PM scheduler `running=false`, lease `false`, next due 2026-12-10T05:32:31Z (11:02 IST) but blocked. The autonomy runtime is degraded.
- **Data consumed:** the 2026-12-09 close (the latest completed session). It is not today's data.
- **Evaluation:** it evaluates holdings and watchlists, calculates portfolio risk and evaluates strategy rules. It writes recommendations and persists decisions.
- **Recommendation vs execution:** every cycle has `financial_mutation=false`, `order_submitted=false`, `advisory_only=true`. The PM has 0 execution intents. One old paper fill exists (`XNSE:ACCEPT`, 2026-11-20), unrelated to today.
- **Duplicate prevention:** a per-portfolio idempotency key and a scheduled cursor. No duplicate cycle was found.
- **Failure recovery:** there is no independent PM retry. After a failed autonomy cycle, PM waits for the lease and does not recover itself. An API restart resets the runtime and starts a new PM attempt.
- **Stale data:** the PM can issue a recommendation from the 2026-12-09 close while the market is open on 2026-12-10. It does not reject the data as stale for a new session. The recommendation is advisory, so no financial mutation occurs.
- **Financial safety:** PM cannot transfer funds, change wallet balances, create funding entries, change capital, rebalance positions, submit orders or create execution intents. The code path and the persisted flags agree. No PM cycle changed a financial table.

PM is **not autonomous** today. It is a hosted job that needs a live API and a valid autonomy lease.

---

## 9. Strategy and decision pipeline status

| Item | Latest / count | Today |
|---|---|---|
| Decision runs | 13 total; latest 2026-12-08T09:45Z | 0 |
| Strategy signals | 1,584 total; latest 2026-11-26 | 0 |
| Decision proposals | 84 total; latest 2026-11-20 | 0 |
| Risk decisions | 84 total; latest 2026-12-01 | 0 |
| Execution intents | 0 | 0 |
| Paper orders | 1 (`XNSE:ACCEPT`, 2026-11-20) | 0 |
| Paper fills | 1 | 0 |

- The pipeline is **idle**, not merely quiet. The last decision run is two days old. The last signal is two weeks old.
- AT-03 consumes completed monitoring cycles. The monitoring runtime has failed both cycles today, so no new decision run starts.
- The UI Service page says "Decision Completed" for both exchanges. It does not show the date. The last actual decision run was 2026-12-08. This is a false success indicator.
- Strategy eligibility, indicators, ranking inputs, risk constraints and position sizing were not exercised today. They cannot be accepted from fixtures.
- Missing data and a negative signal are distinguished in the persisted risk decisions (rejection reasons exist), but no new decision was produced to test the current data path.
- Horizon mapping is configured (short-term, swing, long-term). It was not exercised today.
- Duplicate prevention is present through decision idempotency keys. No duplicate decision was found.

The system appears autonomous in the UI but is idle behind the failed monitoring cycle.

---

## 10. Wallet and financial safety status

### Balances and ledger

- **Wallets:** 20 (1 system issuance, 10 portfolio, 7 acceptance, 1 clearing, 1 operator). Total balance: 0.00 (system issuance is negative).
- **Ledger:** 46 entries. Sum of signed amounts: 0 paise. Every wallet reconciles with difference 0.
- **Primary operator wallet:** 0.00 available.
- **API `user_balance`:** 182,001.68. This includes acceptance/test wallets. It is not the primary operator wallet balance. The Wallet page shows the primary ₹0.00 and the book capital, so the two numbers are not the same measure. The mismatch is a reporting clarity issue.
- **Allocated capital shown by UI:** ₹20,000 long-term, ₹10,00,000 swing, ₹0 core short-term. The portfolio store has 9 portfolios. The UI shows only three book summaries.

### December 9 financial activity

| Time (UTC) | Event | Amount | Reference |
|---|---|---:|---|
| 15:38:47 | Withdrawal from `pfw_market_clearing` | 999,000,000.00 | `web-withdraw-fed59781-...` |
| 15:42:32 | Orphan wallet `pfw_ea1d3e0018166d579b38` created | 0.00 | No portfolio row |
| 15:43:11 | Long-term portfolio `pf_ab036c73f37d851bebc3` created | ₹20,000 | Web/operator action |
| 15:43:13 | Transfer from `pfw_769a...` to `pfw_ab036...` | 20,000.00 | `pf-fund-pf_ab036...` |

- The 999M withdrawal left `pfw_market_clearing` with 2,001.68. The issuance wallet is −1,320,000.00. These are balanced double-entry paper movements. No ledger corruption was found.
- The long-term portfolio is active and funded. It has no positions and has not been evaluated.
- The orphan wallet is a residue of a failed creation. It has 0 balance and no portfolio. It is a non-atomic creation defect, not a loss of funds.
- **Attribution:** no wallet transaction or ledger entry stores the actor. `data/audit/audit.jsonl` was last modified 2026-12-05 and has no 2026-12-09 entries. The idempotency keys are `web-withdraw-...` and `pf-fund-...`; they show a web/operator origin, not an autonomous one. The audit cannot prove which human or process made the request.
- **Autonomous capability:** no PM, scheduler, monitoring or strategy code path creates portfolios or wallets. The only portfolio creation route is the web/operator route. The observed creation is consistent with that route.
- **No autonomous financial mutation:** PM cycles declare `financial_mutation=false` and no financial table changed during them. The audit made no financial mutation.

### Safety verdict

Financial integrity: **pass** (reconciled ledger, no duplicate or corrupted entries).
Financial attribution: **fail** (no actor record).
Atomic portfolio creation: **fail** (orphan wallet).
Autonomous financial mutation: **none observed**.

---

## 11. Recovery and resilience status

| Scenario | Observed behavior | Assessment |
|---|---|---|
| Host crash | Not tested | Host has recovery_count 5 from past starts |
| Host restart | Autostart task exists | Last result `-1073741510`; did not restart today |
| Worker crash | N/A | No separate worker process |
| API interruption | Two restarts by another session | API restarts reset the autonomy lease and PM scheduler |
| Provider timeout | 0 provider failures in the last full cycle | Not exercised today |
| HTTP 429 | Not observed | No live fetch today |
| Invalid provider response | Not observed | No live fetch today |
| Partial ingestion | 1-instrument UI refreshes | Idempotent; no duplicates |
| Scheduler delay | Premarket 42–44 min late | Not flagged |
| Duplicate trigger | No duplicate action or bar | Action keys and bar identity work |
| Interrupted operation | `cycle_in_progress` false after failed cycle | Active cycle row remains failed and runtime degraded |
| Stale heartbeat | Host heartbeat fresh | API heartbeat is separate |
| Lock contention | Host lock held | No second host |
| Machine reboot / sleep | Probable sleep/resume before 09:42 | No missed-window record |
| User logout | Host survived overnight | No evidence of session logoff handling |

- The autonomy runtime has **no watchdog**. When the lease expires during a cycle, the runtime stays degraded and `recovery_required=true`. It does not clear the failed cycle or restart itself. An API restart is the observed recovery.
- The host is persistent and survives API restarts. PM and autonomy are not persistent.
- The failed cycle is recorded. The error code is wrong (`DISCOVERY_PROVIDER_FAILURE` for a lease failure), which delays diagnosis.
- Retries are idempotent for bars, actions and PM cycles. No duplicate financial or market-data record was found.
- The operator is not notified of the failed autonomy cycle except by the degraded status and the journal. The journal is flooded, so the signal is weak.

---

## 12. UI and observability status

Captured at 1440×900 and 390×844. No horizontal overflow on any screen. All screenshots and text are in the evidence folder.

| Screen | Finding | Severity |
|---|---|---|
| Service (desktop/mobile) | Header says `CONNECTING` / `SESSION UNKNOWN` while the body says Running / OPEN. "NEXT SESSION 11 Dec 09:15" with "No scheduled session recorded". "LEASES Consistent 0 valid of 2". Journal flooded with `lease.renewal_failed`. | Medium |
| Rankings | 101 eligible, Top/Bottom full, snapshot 09 Dec 09:15. Banner correctly separates last full cycle from latest operation. "Daily-bar feed stopped". "Cycle in progress since 6 seconds ago" for a 1-instrument UI refresh. | Low |
| Markets | Initial load during API restart showed an empty board and "Calendar unavailable"; it recovered after 12 s. Then 105/2,476 quoted, 155/4,949 listings, 2,371 without quote. Index snapshot 2026-11-05. | Medium |
| Portfolio Management | Header `CONNECTING` / `SESSION UNKNOWN`; command overview empty; status `Completed`; advisory-only, order submitted No, financial mutation No. | Medium |
| Wallet | Header `CONNECTING`; primary wallet ₹0.00; long-term ₹20,000; swing ₹10,00,000; core short-term ₹0. | Low |
| Discovery | "ENGINE Ready" and "Last cycle 16 minutes ago" after the cycle failed. 126 candidates; 0 above 70. | Medium |

- **False success indicators:** Discovery `Ready` after a failed cycle; Service `Decision Completed` without a date; Service `OPEN` with `SESSION UNKNOWN`; `Leases Consistent` with 0 valid leases.
- **Stale data:** index snapshot 2026-11-05; decision card from 2026-12-08; PM command overview empty.
- **Missing operator action:** the UI does not say "autonomy lease expired; restart or recover" or "authorization missing" as a required action. It shows the journal noise instead.
- **Refresh behavior:** the Markets page automatically posts `/market/data/ingest` for the selected instrument on mount and on its refresh interval, with trigger `session-ui` (closed) or `live-ui` (open). Opening the page caused one-instrument ingestion during this audit. This is a read view that writes data.
- **Audit side effect disclosure:** the UI captures triggered 1-instrument `session_ui` ingestion and quote writes. The audit did not call any ingestion endpoint directly. The bars and rankings "latest operation" changed because of the page load.

---

## 13. Total defects by severity

| Severity | Count |
|---|---:|
| Critical | 0 |
| High | 4 |
| Medium | 8 |
| Low | 6 |
| **Total** | **18** |

No critical defect is proven. There is no unauthorized financial mutation, duplicate execution, corrupted ledger, false authorization or data corruption. The high defects stop autonomous operation and separate the official data from the decision data. The full register with evidence and fixes is in `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`.

---

## 14. Every defect with evidence

| ID | Severity | Defect | Key evidence |
|---|---|---|---|
| NM-AUD-01 | High | Autonomy lease expires during each monitoring cycle; runtime needs manual recovery | `mon_30d99...` 55 s, `mon_38699...` 63 s; lease 60 s; lease expired 04:44:17; cycle failed 04:44:26; `recovery_required=true` |
| NM-AUD-02 | High | PM is hosted by the API runtime and gated by the autonomy lease; 12 h 15 min gap | PM latest 04:32:31Z; previous 16:17:17Z; `hosted_by=novamarket_runtime`; PM `running=false` after lease loss |
| NM-AUD-03 | High | Decision/strategy pipeline idle; UI says `Decision Completed` | Last decision run 2026-12-08; 0 signals today; 0 proposals today; Service card has no date |
| NM-AUD-04 | High | Split data architecture: host official stores vs API ranking/decision store | Host `data/service` 1 instrument/exchange; API `.runtime/nvm-final/data` 4,949 instruments; Dec 9 official 1 bar/exchange does not feed rankings |
| NM-AUD-05 | Medium | Premarket ran 42–44 min late with no late/missed marker | XNSE 09:42:49, XBOM 09:44:03; no event 15:43Z→04:12Z; action outcome `ready` |
| NM-AUD-06 | Medium | Persisted runtime row says `running` while API computes `degraded`; Discovery says Ready | `autonomy_runtime.runtime_state=running`, `last_error=''`; API status `degraded`, `recovery_required=true`; Discovery "ENGINE Ready" |
| NM-AUD-07 | Medium | Host journal flood of lease renewal failures | 178 of 178 events today are `lease.renewal_failed`; 228 total; ~4/min |
| NM-AUD-08 | Medium | Orphan portfolio wallet from non-atomic creation | `pfw_ea1d3e0018166d579b38` created 15:42:32Z, 0 balance, no portfolio |
| NM-AUD-09 | Medium | No actor attribution for financial mutations; audit log stale | Wallet/ledger rows have no actor; `data/audit/audit.jsonl` last modified 2026-12-05; 999M and 20k actions only have web idempotency keys |
| NM-AUD-10 | Medium | Markets page auto-ingests on view | `MarketOverview.tsx` posts `/market/data/ingest` on mount and interval; audit page load created `session_ui` operation |
| NM-AUD-11 | Medium | Contradictory and stale UI status labels | `CONNECTING` vs Running; `OPEN` vs `SESSION UNKNOWN`; `No scheduled session recorded`; `Leases Consistent 0 valid of 2`; `Decision Completed` stale |
| NM-AUD-12 | Medium | Market coverage/index observability gap | 2,371 listings without quote; index snapshot 2026-11-05; 105/2,476 stocks quoted |
| NM-AUD-13 | Low | `full_cycles` top-level counter resets after API restart | API status `full_cycles=0`; durable `ingestion_health.full_cycles=1`; banner still correct |
| NM-AUD-14 | Low | Mypy fails with 2 errors | `universe/service.py:201`, `:203`; type `str` vs `dict[str,str] | None` |
| NM-AUD-15 | Low | Lease failure is labelled `DISCOVERY_PROVIDER_FAILURE` | Both failed cycles have this code with a lease error message |
| NM-AUD-16 | Low | 2026-12-08 official bar is not in the checkpoint | XNSE/XBOM stores have the bar; checkpoint lists 12-07 and 12-09 only |
| NM-AUD-17 | Low | Wallet headline and API balance measure different scopes | UI primary ₹0.00; API `user_balance` ₹182,001.68 includes test wallets |
| NM-AUD-18 | Low | Lease and next-session wording is contradictory | "Consistent" with 0 valid; "Next session 11 Dec" with "No scheduled session recorded" |

---

## 15. Workflows that are genuinely autonomous

| Workflow | Evidence |
|---|---|
| Host heartbeat and lock ownership | Heartbeat 13.5 s old; one host; lock held |
| Exchange calendar classification | XNSE/XBOM state OPEN on 2026-12-10 |
| Premarket readiness | Ran for both exchanges; readiness persisted |
| Fail-closed authorization gate | 161 blocked events per exchange; no activation |
| Official bhavcopy catch-up | 2026-12-09 checkpoint complete for both exchanges |
| Bar identity idempotency | 0 duplicate identities; 0 rejected on catch-up |
| PM cycle execution while the API is up | 47 cycle rows; 55 decisions; advisory only (not independent of the API) |
| Ranking calculation while data is present | 101 eligible, full combined top/bottom, MD-08 banner |
| Paper ledger reconciliation | All wallets difference 0; ledger sum 0 |
| UI page serving | All screens load; no overflow; correct API proxy |

These workflows are narrow. None of them makes the full day autonomous.

---

## 16. Workflows that still require manual intervention

| Workflow | Why it is manual | Type |
|---|---|---|
| Authorization grant | Both exchanges `MISSING`; no activation can start | Authorization boundary (by design) |
| Autonomy recovery | Lease expires; runtime requires an API restart or explicit recovery | Technical |
| PM recovery | PM is API-hosted and lease-gated | Technical / architecture |
| Decision generation | No cycle, so no decision run | Technical (blocked by NM-AUD-01) |
| Full ranking refresh | Daily-bar feed stopped; only manual refresh or manual ingestion | Configuration |
| Market data collection | `ingestion.enabled=false`; no scheduled full cycle | Configuration |
| Official 18:00 ingestion | No verified automatic host schedule today | Technical / configuration |
| Missed premarket handling | Late run is not flagged; operator must notice | Technical / observability |
| Portfolio creation/funding | Web/operator route only | Product boundary (expected) |
| Financial actor attribution | No actor stored; manual log reconciliation only | Technical |
| Orphan wallet cleanup | No automatic cleanup | Technical |

The audit did not bypass authorization or safety boundaries to make any workflow appear autonomous.

---

## 17. Exact recommended remediation sequence

**Do not implement during this audit.** The order below is the shortest safe path to a verified autonomous day.

1. **Fix the autonomy lease (NM-AUD-01).** Renew the lease from a separate task or thread during discovery. Do not block the event loop for 55–63 s. Add a watchdog that marks the runtime degraded, clears the failed active cycle, and retries once with backoff. Regression test: a discovery hook that sleeps longer than the lease must still complete the cycle and keep the lease valid.
2. **Decouple PM from the API runtime (NM-AUD-02).** Host PM in the persistent host, or give it its own lease and scheduler. Add a missed-review catch-up after an API outage. Regression test: stop the API for one PM interval, restart, and verify one catch-up cycle, not a duplicate.
3. **Fix the decision pipeline (NM-AUD-03).** After steps 1–2, run one full monitoring cycle and one decision run. Show the last decision timestamp in the Service card. Regression test: a completed cycle produces a decision run with today's data; a failed cycle does not show `Decision Completed`.
4. **Unify the data path (NM-AUD-04).** Make the host official bhavcopy feed the API ranking and decision store, or point the API at the host stores. Keep one instrument catalogue. Regression test: the Dec 9 official catch-up changes the ranking inputs and the next ranking run uses those bars.
5. **Resolve authorization as an explicit operator decision.** Keep `MISSING` fail-closed until a real paper-only grant exists. Do not seed a grant to make the UI green.
6. **Remove journal noise (NM-AUD-07).** Emit one lease failure per state change, not every 15 s. Add a rate limit and a recovery event.
7. **Fix runtime state persistence (NM-AUD-06).** Write `degraded` and the error to `autonomy_runtime` when the lease expires. Make Discovery read the computed state.
8. **Add lateness handling (NM-AUD-05).** Record the premarket stage start, mark a late run, and emit a missed-window event when the open is already past.
9. **Make financial mutations attributable (NM-AUD-09).** Store the actor and request ID on wallet transactions and ledger entries. Write the 2026-12-09 actions to the audit log.
10. **Make portfolio creation atomic (NM-AUD-08).** Create the funding wallet and portfolio in one transaction, or remove the wallet on failure. Add a cleanup check.
11. **Remove automatic ingestion from the Markets view (NM-AUD-10).** Use a read-only refresh or require an explicit operator action. Keep the freshness display.
12. **Fix the UI labels (NM-AUD-11, NM-AUD-17, NM-AUD-18).** Show the actual session state, the last decision time, the lease state, and the correct wallet scope.
13. **Fix the static and data-hygiene issues (NM-AUD-13, -14, -15, -16).** Correct mypy, the error code, the durable counter, and the Dec 8 checkpoint provenance.
14. **Run one full acceptance day.** Verify 09:00 premarket, 09:15 open, 09:30 fail-closed activation, 15:30 close and reconciliation, 18:00 official ingestion. Check both exchanges separately. Verify one cycle, no duplicates, a fresh ranking, a PM recommendation and a reconciled ledger.
15. **Then, and only then, consider a paper-only authorization grant** for a controlled activation test.

---

## 18. Test and static-check results

| Check | Result | Evidence |
|---|---|---|
| Focused pytest (host, host_pipeline, autonomy_orchestrator, market_session_schedule, scheduler, marketdata, universe, pi21, wallet, wallet_migration, api) | **517 passed, 2 skipped, 382 subtests passed** in 431.54 s | `pytest_focused.log` |
| AT-02…AT-06 + live_ops pytest | **192 passed, 2 subtests passed** in 110.97 s | `pytest_at_liveops.log` |
| Mypy (`src/novacontrol/novamarket`) | **FAIL**, 2 errors | `universe/service.py:201`, `:203` |
| Frontend build (`npm run build`) | **Pass** | Build output |
| `git diff --check` | **Pass**, exit 0 | Terminal |
| Live host health | Pass for heartbeat and lock; fail for autonomy | API/DB evidence |
| Live activation | Not run (no authorization) | Fail-closed evidence |
| Live close / 18:00 ingest | Not verified (future) | Timestamp evidence |
| Full suite (2,254 tests) | Not run | Time scope; focused suite used |
| UI capture | 12 screenshots at 1440×900 and 390×844; no overflow | `*.png`, `ui_capture.json` |

Test classification:

- **Live runtime evidence:** host status, exchange states, autonomy status, rankings, PM, wallet, UI captures.
- **Persisted historical evidence:** December 9 checkpoint, PM cycles, decision runs, ledger.
- **Deterministic fixture evidence:** focused pytest. It does not prove live operation.
- **Untested behavior:** live activation, live order lifecycle, today's close, today's 18:00 ingestion, machine reboot, provider 429, database unavailability.

The 517-pass suite is a regression baseline, not an operational acceptance result.

---

## 19. Remaining environmental or authorization blockers

1. **Both exchange authorizations are `MISSING`.** This is the intended fail-closed state. No activation, order or live lifecycle can be verified. Do not create a grant for this audit.
2. **The 15:30 close and 18:00 ingestion are in the future.** They cannot be verified at 10:28 IST.
3. **A separate remediation session restarted the API at 10:01 and 10:12.** This changed the autonomy owner and reset PM. It is environmental interference, not a self-recovery of the product.
4. **The host may have been suspended overnight.** The first event today is 09:42. The cause is not proven. The absence of a late marker is the observable defect.
5. **The full 2,254-test suite was not run.** The focused suite covers the changed areas and the main invariants.
6. **No live broker, no live orders and no real money.** The system is paper-only by design.

Until the authorization decision and the lease/PM fixes are complete, NovaMarket is **not** an autonomous trading system. It is a running paper system with a working fail-closed gate, honest data limitations and a broken autonomy loop.

---

## Evidence index

All paths are under `tmp/autonomous_cycle_live_health_audit_2026-12-10/`.

| File | Content |
|---|---|
| `evidence_core.json` | Consolidated runtime, host, exchange, API, PM and UI facts |
| `collect_evidence.py` | Reproducible evidence collector |
| `process_tree.json` | Windows process inventory |
| `final_service_status.json` | Host/service state at 10:19 IST |
| `final_autonomy_status.json` | Autonomy status at 10:28 IST |
| `final_pm_status.json` | PM scheduler and safety status at 10:28 IST |
| `scheduler_timeline.json` | Expected vs actual 2026-12-10 timeline |
| `README.md` | Evidence manifest and disclosures |
| `final_health.json` | API instance and start time |
| `live_market_data_status.json` | Data coverage and ingestion health |
| `live_rankings_*.json` | Ranking runs and entries |
| `live_pm_*.json` | PM cycles, decisions and meta |
| `live_wallet_*.json` | Wallets and ledger |
| `service-desktop.png`, `service-mobile.png` | Service page |
| `rankings-desktop.png`, `rankings-mobile.png` | Rankings page |
| `market-desktop.png`, `market-mobile.png` | Markets page (initial) |
| `market-recheck-desktop.png` | Markets page after recovery |
| `portfoliomanagement-desktop.png`, `-mobile.png` | PM page |
| `wallet-desktop.png`, `wallet-mobile.png` | Wallet page |
| `discovery-desktop.png`, `discovery-mobile.png` | Discovery page |
| `pytest_focused.log` | 517 passed, 2 skipped |
| `pytest_at_liveops.log` | 192 passed, 2 subtests |
| `mypy.log` | 2 errors in `universe/service.py` |
| `frontend_build.log` | Vite build pass, exit 0 |
| `git_diff_check.log` | `git diff --check` exit 0 |

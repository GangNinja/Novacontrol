# Stage C final acceptance matrix — NSE + BSE

**Acceptance date:** 27 November 2026
**Scope:** NSE (XNSE) and BSE (XBOM); NYSE deferred
**Overall:** OPEN — Stage C is not closed

> **Historical record.** This matrix records the 27 November live run. The
> operator's Option A decision and the 2026-11-28 closure run are recorded in
> [STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md](STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md):
> **C1 PASS, C2 PASS, C3–C6 PASS, C7 NOT VERIFIED, Stage C OPEN.** The statuses
> below are preserved unchanged.

Statuses use the Stage C specification: PASS, PARTIAL, FAIL, BLOCKED, NOT VERIFIED or NOT APPLICABLE.

## C1 — Genuine NSE decision pipeline

| Requirement | Status | Evidence |
|---|---|---|
| Genuine provider observation and provenance | PASS | Yahoo RELIANCE.NS observation with source and retrieval timestamps. |
| Correct XNSE identity and mapping | PASS | XNSE:RELIANCE mapped to RELIANCE.NS. |
| Exchange/universe isolation | PASS | Monitoring processed the XNSE instrument. |
| Freshness and session validation | PASS | Fresh quote response; verified 27 November NSE session. |
| Monitoring cycle | PASS | One eligible instrument processed; no rejected/deferred instruments. |
| Forecast generation | NOT VERIFIED | No stored horizon forecast resulted in the accepted decision run. |
| Strategy evaluation | PARTIAL | One evaluation and one signal, zero actionable proposal. |
| NM-08 risk assessment | NOT APPLICABLE | No eligible proposal was submitted for assessment. |
| NM-10 paper execution | NOT APPLICABLE | No approved proposal existed; execution was not called. |
| Portfolio, wallet and ledger consistency | PASS | INR 100,000 initial capital, P&L 0, zero positions/orders; two posted setup transactions balanced. |
| Exit supervision for an entry | NOT APPLICABLE | No entry or position. |
| Trade reconciliation | NOT APPLICABLE | No paper trade existed; runtime recovery had zero unresolved records. |
| Forecast outcome and advisory RL evidence | NOT APPLICABLE | No forecast outcome matured. |
| Automatic policy promotion disabled | PASS | Safety contract reported it false. |
| C1 overall | PARTIAL | Downstream forecast/risk/execution/lifecycle path did not naturally occur. |

## C2 — Genuine BSE decision pipeline

| Requirement | Status | Evidence |
|---|---|---|
| Genuine BSE provider observation | PASS | Yahoo observation used RELIANCE.BO with BSE metadata. |
| Correct XBOM identity and mapping | PASS | XBOM:RELIANCE mapped to RELIANCE.BO. |
| Exchange isolation | PASS | XBOM monitoring detail contained one XBOM candidate and no XNSE candidate. |
| Timestamp and freshness | PARTIAL | Quote response said fresh at age 907.765 s; 1m/5m latest bars were stale and 20m delayed. |
| Monitoring | PASS | One XBOM instrument processed; zero deferred/rejected. |
| Forecast and strategy evaluation | PARTIAL | One evaluation/signal, no proposal; response said eight closes were available and fourteen were needed. |
| NM-08 and NM-10 | NOT APPLICABLE | No naturally eligible proposal. |
| Portfolio and wallet consistency | PASS | Portfolio capital INR 100,000, wallet balance INR 100,000 and realized P&L 0. |
| Seed ledger consistency | PASS | Both posted setup transactions balanced against their ledger entries. |
| Exit supervision | NOT APPLICABLE | No entry or position existed. |
| Trade reconciliation | NOT APPLICABLE | No paper order or fill existed to reconcile. |
| Forecast outcome measurement | NOT APPLICABLE | No forecast outcome matured. |
| Advisory RL evidence | NOT APPLICABLE | No eligible matured outcome existed. |
| Automatic policy promotion disabled | PASS | Safety contract reported it false. |
| C2 overall | PARTIAL | Forecast history and the trade-dependent lifecycle remain unverified. |

## C3 — Genuine 20-minute data and other configured intervals

| Requirement | Status | Evidence |
|---|---|---|
| Actual provider-backed 1m, 5m, 20m and 1d records | PASS | Each interval was retrieved and retained with provider provenance on both exchanges. |
| Four 5m components and exact OHLCV | PARTIAL | 60/250 aggregates per exchange were independently comparable and matched; 190 lacked stored 5m components. |
| Interval boundaries, timezone and storage/retrieval | PARTIAL | UTC timestamps and Asia/Kolkata source timezone were recorded; full group proof is limited by missing components. |
| Incomplete groups excluded and no fabricated gap filling | PARTIAL | No partial flag was observed and the verifier did not fill gaps; missing source bars prevent a complete assertion about every stored aggregate. |
| Freshness validation | PARTIAL | BSE 1m/5m were stale; NSE newest intervals were classified delayed. |
| Scheduler and gateway support | PARTIAL | Supported ingestion and bar retrieval routes completed; a scheduled 20m ingestion cadence was not observed. |
| Forecast and strategy consumption | NOT VERIFIED | No stored forecast horizon or eligible decision consumed the validated 20m groups. |
| Session-close behavior | NOT VERIFIED | Market close was not observed. |
| C3 overall | PARTIAL | See timeframe report. |

## C4 — Indian daily bars

| Requirement | Status | Evidence |
|---|---|---|
| NSE completed-session history and identity | PASS | 248 daily rows; latest completed bar was 26 November, XNSE identity, delayed provider provenance. |
| BSE completed-session history and identity | PARTIAL | Eight daily rows; latest was 25 November; 26 November completed session absent. |
| Forecast only with valid required history | PARTIAL | BSE correctly returned insufficient-history detail at 8/14 closes; no valid forecast was produced. |
| C4 overall | PARTIAL | BSE latest completed daily bar and final 27 November close remain unverified. |

## C5 — Pause and resume

| Requirement | Status | Evidence |
|---|---|---|
| Paper-only runtime health and lease | PASS | UI and API showed running mode and held lease during the checkpoint. |
| Pause persists desired mode | PASS | State changed to paused with autonomous intent retained. |
| Resume without explicit mode and acknowledgement | PASS | Resume restored intended mode with acknowledge_paper_only=true. |
| Risk gates and UI status | PASS | UI reflected status and NM-08/NM-10 boundaries. |
| Audit records | PARTIAL | No operator pause/resume/emergency-stop records found in isolated audit JSONL. |
| No duplicate runtime or execution | PASS | Single lease/cycle; zero orders/fills. |
| C5 overall | PARTIAL | Required control-specific audit evidence is missing. |

## C6 — Restart and lease recovery

| Requirement | Status | Evidence |
|---|---|---|
| Valid lease and owner/expiry | PASS | Captured in the isolated 60-second BSE process probe. |
| Restart while lease remains valid | PASS | New process did not steal the lease and used bounded retry. |
| Recovery after natural expiry | PASS | Retry restored autonomous mode after lease expiry. |
| No duplicate execution | PASS | Zero intents, orders or fills in the probe. |
| Emergency stop prevents auto-start and retry | PASS | Stop cleared retry and third process remained disabled. |
| C6 overall | PASS | All recorded lease probe steps passed. |

## C7 — Naturally eligible signal and full paper lifecycle

| Requirement | Status | Evidence |
|---|---|---|
| Natural eligible entry proposal | NOT VERIFIED | Both decision runs produced zero proposals; no signal was forced. |
| NM-08 approval and NM-10 paper entry | NOT VERIFIED | No eligible proposal existed. |
| Portfolio/ledger, exit, NM-08 exit, NM-10 exit and reconciliation | NOT VERIFIED | No entry or position existed. |
| Forecast outcome and advisory RL evidence | NOT VERIFIED | No matured forecast outcome existed. |
| No duplicate/replayed trade | NOT APPLICABLE | No trade was created. |
| Automatic policy promotion disabled | PASS | Safety contract kept promotion false. |
| C7 overall | NOT VERIFIED | The complete natural lifecycle was not observed. |

## Cross-cutting performance

**PARTIAL.** The UI and sampled API remained responsive; BSE event-loop lag p95 was 13.694 ms, maximum 485.799 ms. No multi-second outage was observed, but the sample was short and did not correlate lag to the radar route or measure concurrency/soak.

## Gate

Stage C does not meet its closure rule. C1–C5 remain PARTIAL, C7 remains NOT VERIFIED, and C2–C4 have unresolved provider/history limits. Preserve this state and do not advance to Stage D.

Evidence index: [execution journal](STAGE_C_EXECUTION_JOURNAL.md), [NSE report](STAGE_C_NSE_REAL_MARKET_REPORT.md), [BSE report](STAGE_C_BSE_REAL_MARKET_REPORT.md), [decision path](STAGE_C_DECISION_PATH_ACCEPTANCE.md), [timeframe validation](STAGE_C_TIMEFRAME_DATA_VALIDATION.md), [runtime/recovery](STAGE_C_RUNTIME_RECOVERY_REPORT.md), [performance](STAGE_C_PERFORMANCE_REPORT.md), [defect register](STAGE_C_DEFECT_REGISTER.md).

> **30 November reassessment (29 November 2026):** C7 is **BLOCKED — 30 November
> data unavailable**. The campaign ran before the 30 November session closed;
> NSE returned no bhavcopy and BSE returned a non-bhavcopy response. The last
> completed 27 November session was HOLD on both exchanges. Stage C remains
> **OPEN**. See [the C7 30 November report](STAGE_C_C7_2026_11_30_ACCEPTANCE_REPORT.md).

## Persistent service addendum — 30 November 2026

**Status: C7 NOT VERIFIED; Stage C OPEN.** No grant was created and no real
session was run. The host was verified on copies of both stores for supervision,
locking, recovery, closed-market refusal, official ingestion and UI controls.

| Service capability | Status | Evidence |
|---|---|---|
| Per-user logon supervision | PARTIAL | Task installed/ready and `schtasks /Run` started the real host; a real logon/reboot was not observed. |
| Boot-before-logon | BLOCKED | Refused without elevation with the exact command; not executed. |
| One instance / duplicate refusal | PASS | Second `host run` exit 3; status requires a live PID and fresh heartbeat. |
| Non-admin install/uninstall | PASS | Installed, enabled, run and uninstalled as the normal user; data preserved. |
| Recurring paper-only authorization | PARTIAL | Scope/expiry/revocation/fingerprint implemented and tested; no live grant, both exchanges `MISSING`. |
| Closed market fail-closed | PASS | Both exchanges `CLOSED`, zero leases, no runtime actions. |
| Full 09:00→15:30 lifecycle | NOT VERIFIED | `runtime_actions=false` and no grant; transitions only unit-tested. |
| Post-close reconcile + ingestion | PARTIAL | Close/reconcile and real NSE/BSE bhavcopy ingestion observed; no live session or orders existed. |
| Crash recovery | PASS | Forced kill → restart with `recovery_count=1`, no duplicate transition/cycle/lease/order. |
| Truthful UI and controls | PASS / PARTIAL | DOM showed Stopped with a valid config and Running only after heartbeat; Start/Stop clicked successfully. Restart/autostart/revoke not all clicked. |

See `tmp/novamarket_service_acceptance/README.md` for the full 15-row matrix,
commands, logs and limitations. **No autonomy or C7 PASS is claimed.**

## Persistent host activation update — 2026-12-09

Re-measured after starting the updated host at `2026-12-09T15:43:39Z` /
`21:13:39 IST`. The host is running. A new startup gate prevents a catch-up
activation from importing official data. See
`docs/COMBINED_HOST_ACTIVATION_AND_SESSION_ACCEPTANCE_2026-12-09.md`.

| Criterion | Result | Evidence |
|---|---|---|
| Updated code in the real persistent process | **PASS** | Service `svc_12808_1796831019`, PID 12808, started 15:43:39Z; the new gate produced `deferred_operator` in the live stores. |
| Exactly one host process tree | **PASS** | One tree: launcher 1964 → host 12808; `service.lock` held; no duplicate process or scheduler started. |
| Heartbeat | **PASS** | 0.695 s at start; 11.9 s at the final check; under 45 s. |
| API and UI health | **PASS** | API `/health` 200, `ui_version cd63315e8459`; UI 5175 HTTP 200; PIDs 29648/32188 unchanged. |
| Startup catch-up gate | **PASS** | Both 2026-12-09 ingests `deferred_operator`, attempts 0, no provider call; bars 2,108 / 2,054 unchanged; 0 rows for 2026-12-09. |
| Correct next NSE/BSE schedule | **PASS** | 2026-12-10: premarket 03:30Z, open 03:45Z, activation 04:00Z, close 10:00Z, ingest 12:30Z; calendars verified; 25 Dec holiday. |
| Missed-session deduplication | **PASS** | Journal 46 → 50; legacy seq 30–33 and 42–43 preserved; one new XBOM `retry_premarket` notice; no duplicate occurrence. |
| No unauthorized ingestion or financial execution | **PASS** | No provider request; no order, fill, intent, authorization or broker action. |
| Financial state unchanged | **PASS** | Before/after snapshots identical; host stores 0 orders / 0 fills / 0 intents. |
| Authorization still enforced | **PASS** | Both exchanges `MISSING`; no grant created; activation target fails closed. |
| Service UI reflects runtime | **PASS** | Running, next session 10 Dec 09:15, Reconciled · CLOSED, MISSING, No Lease, Official ingestion **Deferred Operator**; desktop 1440 and mobile 390. |
| Rankings rail layout | **PASS** | Stored 09:15 snapshot; KPI strip 6→2 columns; rail rows clean at 1440 and 390; no refresh run. |
| Real scheduled lifecycle | **PENDING** | The 2026-12-10 09:00→15:30 session has not run; controlled tests only. |

**Overall: PASS WITH LIMITATIONS — safe activation and heartbeat PASS; the
2026-12-09 catch-up awaits explicit approval and real-session acceptance is
PENDING. No full operational closure is claimed.**

## Wallet and market-data remediation — 2026-12-09/10

| Criterion | Result | Evidence |
|---|---|---|
| Official 2026-12-09 NSE catch-up | **PASS** | Source SHA-256 `7339d2d1…1a4a`, 2,969 rows, target bar ₹1,324.90, zero duplicate/conflict/rejected; action `passed`. |
| Official 2026-12-09 BSE catch-up | **PASS** | Source SHA-256 `c423f01a…b281`, 5,093 rows, target bar ₹1,321.20, zero duplicate/conflict/rejected; action `passed`. |
| Financial isolation | **PASS** | Financial-table counts/hashes identical before/after; 20 wallet rows, 46 ledger entries, signed sum ₹0.00. |
| One normal funding source | **PASS** | `purpose=funding` returns one primary wallet at ₹0.00; acceptance/portfolio/clearing accounts excluded. |
| Selected-wallet balance and no borrowing | **PASS in isolated tests** | Insufficient funding leaves no new wallet/book; acceptance and portfolio sources `422`; no cross-wallet debit. |
| Live funding refusal | **PASS** | ₹1 from ₹0 primary and a portfolio-book source both `422`; no state change. |
| Successful live funding | **PASS** | Authorized ₹1,000.00 through the active primary wallet into a new book; funded, reconciled, closed with full release, then withdrawn. Ledger 46→54 entries, signed sum 0.00; no net capital. |
| Duplicate primary operator | **PASS in isolated test** | Engine rejects a second primary. |
| Acceptance/test books in normal views | **PASS** | `is_test` is derived from the persisted funding-wallet role; six acceptance books are excluded from the normal summary and lists but remain in the raw diagnostic API. |
| Desktop wallet UI 1440×900 | **PASS** | Operator capital ₹20,000; allocated operator capital ₹20,000; unallocated ₹0; clearing-funded ₹10,00,000; total paper ₹10,20,000; three active books; primary `0.00`; reconciled. Exact 1440×900 capture; `scrollWidth=1440`. |
| Mobile wallet UI 390×844 | **PASS** | Exact 390×844 capture; `innerWidth=390`, page `scrollWidth=390`; three active books; chart `viewBox` 358×240; no page overflow. Internal tables scroll horizontally inside their cards. Operator sign-off pending. |
| Mobile portfolio routes 390×844 | **PASS** | Short, swing and long each show exactly one active book; the closed acceptance test book is absent. Exact 390×844 captures. |
| Closed-book exclusion | **PASS** | Closed books are absent from the active wallet overview and normal portfolio lists; raw API history is retained. Regression test passes. |
| Full merge/delete/transfer | **BLOCKED** | Requires explicit operator approval; no mutation performed. |
| 2026-12-10 real session | **BLOCKED** | Market CLOSED; XNSE/XBOM authorizations `MISSING`; 0 session-state rows; latest cycle `OUTSIDE_TRADING_SESSION`. No ingest/order/fill. |
| Orphan `pfw_ea1d3e0018166d579b38` | **PASS (investigated, retained)** | Zero-balance wallet with no ledger, transaction, portfolio or idempotency reference; old code created it before a failed portfolio record. Not changed. |

**No full-stage PASS is claimed.** See
[WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md](WALLET_PORTFOLIO_AND_MARKET_DATA_REMEDIATION_2026-12-09.md)
and the final report
[WALLET_PORTFOLIO_FINAL_ACCEPTANCE_2026-12-10.md](WALLET_PORTFOLIO_FINAL_ACCEPTANCE_2026-12-10.md).

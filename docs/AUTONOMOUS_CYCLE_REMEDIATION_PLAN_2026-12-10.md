# NovaMarket — Autonomous Cycle Remediation Plan

**Audit date:** 2026-12-10
**Basis:** `AUTONOMOUS_CYCLE_LIVE_HEALTH_AUDIT_2026-12-10.md` and `AUTONOMOUS_CYCLE_DEFECT_REGISTER_2026-12-10.md`
**Status:** Plan only. No fix was applied during the audit.

---

## 1. Objective

Make one full trading day run without manual intervention, inside the existing paper-only and fail-closed safety boundaries.

The target is not "a green UI". The target is:

- One host owns the day.
- Both exchanges classify, prepare and wait for authorization independently.
- The autonomy runtime completes its cycle and keeps its lease.
- PM runs on its own schedule and survives an API restart.
- The decision pipeline uses the latest completed session and says so.
- The official bhavcopy feeds the same data that rankings and decisions use.
- The ledger reconciles and every financial mutation has an actor.
- The UI shows the real state, including degraded and late states.
- The 15:30 close and 18:00 ingestion are verified, not assumed.

## 2. Non-goals and constraints

- No live broker, no real money, no live orders.
- No authorization grant during this plan unless a separate, explicit approval is given.
- No change to the fail-closed authorization rule.
- No financial mutation as part of a fix or test.
- No destructive migration. Back up every store before a data change.
- No host start/stop or API restart during the audit. The plan may restart services only in the remediation window.
- No unrelated NovaControl, Explore or Group 1/2/3 changes.
- Keep the audit evidence folder immutable.

## 3. Order and dependencies

| Order | Work | Defects | Gate |
|---:|---|---|---|
| 0 | Baseline and freeze | — | State captured, no financial writes |
| 1 | Lease and runtime recovery | NM-AUD-01, -06, -07, -15 | 3 cycles complete, no manual restart |
| 2 | PM independence and catch-up | NM-AUD-02 | PM survives one API restart |
| 3 | Decision run on fresh data | NM-AUD-03 | One decision run with today's data |
| 4 | One data path | NM-AUD-04, -16 | Official close reaches ranking input |
| 5 | Financial attribution and atomic creation | NM-AUD-08, -09, -17 | Every mutation has an actor; no orphan |
| 6 | Scheduler and UI truth | NM-AUD-05, -11, -12, -13, -18 | Late/degraded shown; Ready requires proof |
| 7 | Market page read-only and static checks | NM-AUD-10, -14 | No ingest on view; mypy/build pass |
| 8 | Acceptance day | All | 09:00/09:15/09:30/15:30/18:00 verified |

**Hard rule:** do not enable a paper authorization until steps 1, 2, 3, 4 and 5 pass. A green UI is not a gate.

---

## 4. Phase 0 — Baseline and freeze

**Goal:** Preserve the current state and prevent accidental mutation.

1. Keep the host, API and UI running. Do not restart to "clean" the state.
2. Save a fresh copy of the three SQLite stores and the checkpoint files. Keep them read-only.
3. Record the current service ID, API instance, lease owner, PM cursor and wallet totals.
4. Confirm the exchange authorizations remain `MISSING`.
5. Confirm no order, transfer, rebalance or authorization creation is scheduled.
6. Announce a freeze on financial actions for the remediation window.

**Exit criteria**

- Baseline files exist and are readable.
- Wallet total and ledger sum are unchanged from the audit snapshot.
- Both exchange authorizations are still `MISSING`.

**Rollback**

No change yet. Delete nothing. Keep the baseline.

---

## 5. Phase 1 — Lease, runtime recovery and journal

**Defects:** NM-AUD-01, NM-AUD-06, NM-AUD-07, NM-AUD-15.

### 5.1 Decouple lease renewal from the cycle

- Run the monitoring discovery and processing off the heartbeat path (for example `asyncio.to_thread` or a worker task).
- Renew the lease on a dedicated timer for the whole cycle.
- Make the lease TTL longer than the maximum allowed cycle, or cap the cycle below the lease. The current 60 s TTL with a 120 s timeout is invalid by construction.
- Check the lease at stage boundaries, not only at the start.
- On expiry, stop the cycle at the next safe boundary. Do not write partial results.
- Persist `degraded`, `recovery_required` and `last_error` to `autonomy_runtime`.
- Clear `active_cycle_id` or mark it recoverable.
- Add one automatic retry with backoff after a transient lease loss. Do not loop forever.

**Likely files**

- `src/novacontrol/novamarket/autonomy/runtime.py`
- `src/novacontrol/novamarket/autonomy/monitoring.py`
- `src/novacontrol/novamarket/autonomy/models.py`
- `src/novacontrol/novamarket/service.py` (`_start_autonomy_heartbeat`, runtime tick)

**Tests**

- A 90 s discovery hook with a 60 s lease must keep the lease valid and complete.
- A forced lease loss must produce one `degraded` row, one recovery attempt, and no duplicate cycle.
- A successful renewal must clear the failure state.

### 5.2 Stop the journal flood

- Log one `lease.renewal_failed` per state change, not every 15 s.
- Add a count or last-seen timestamp for repeats.
- Emit one recovery event when renewal succeeds.
- Keep the existing event for the first failure of each exchange.

**Exit criteria**

- Three consecutive monitoring cycles complete with no manual restart.
- The lease is valid at the end of each cycle.
- The runtime row says `running` only when the lease is valid.
- The journal grows by at most a few events per state change, not 4 per minute.

**Rollback**

Revert the code. The runtime row is small; reset it to the pre-fix state only after a backup.

---

## 6. Phase 2 — PM independence and catch-up

**Defect:** NM-AUD-02.

- Move PM to the persistent host, or give PM its own scheduler and lease.
- Do not gate PM on the monitoring lease. PM needs market data and a live store, not a discovery lease.
- Keep one cycle at a time per portfolio and the existing idempotency key.
- On startup after an outage, run one catch-up cycle per portfolio. Record the missed interval. Do not run a burst of one cycle per missed hour.
- Keep `financial_mutation=false`, `order_submitted=false` and advisory-only behavior.
- Show the scheduler host, last attempt, next due and lease state in the PM status.

**Tests**

- Stop the API for two PM intervals. Start it. Assert one catch-up cycle per portfolio, no duplicate `idempotency_key`.
- Kill the PM task mid-cycle. Assert the next start recovers the cursor and does not duplicate a completed cycle.
- Assert no wallet, ledger, order or position row changes during a PM cycle.

**Exit criteria**

- PM runs across one API restart without manual intervention.
- The gap is recorded and shown.
- The financial tables are unchanged.

**Rollback**

Return PM to the API-hosted scheduler. Keep the catch-up code behind a flag until it passes.

---

## 7. Phase 3 — Decision pipeline on fresh data

**Defect:** NM-AUD-03.

- After a completed monitoring cycle, start one decision run. Do not start it after a failed or deferred cycle.
- Record `data_as_of` and the source on the decision run.
- Reject data older than the latest completed session for a new decision. Mark it `STALE_DATA`, not `no signal`.
- Persist the rejection reason.
- Show the last decision timestamp and `data_as_of` in the Service card.
- If the last run is not today, show `Idle` or `Stale`, not `Decision Completed`.

**Tests**

- A completed cycle with today's data produces one decision run.
- A failed cycle produces no decision run and no `Decision Completed` label.
- A stale data set produces a rejection reason, not a negative signal.
- Two triggers for the same cycle produce one decision run.

**Exit criteria**

- One decision run on 2026-12-11 with `data_as_of` = the latest completed session.
- The Service card date matches the run.
- Zero execution intents and zero orders unless a separate authorization test is approved.

**Rollback**

Disable the decision trigger. Keep the persisted run and reason for diagnosis.

---

## 8. Phase 4 — One data path

**Defects:** NM-AUD-04, NM-AUD-16.

This is the highest-risk change because it touches data. Do it behind a backup and a feature flag.

1. Choose the canonical store. Recommended: the API/decision store is canonical for rankings and decisions; the host official bhavcopy is the source of official closes.
2. Add a verified sync from the host official bars to the canonical store. Record `source=nse_bhavcopy|bse_bhavcopy`, `as_of`, `ingested_at` and the checkpoint date.
3. If the stores must remain separate, add a read-through that prefers the official close for the latest completed session. Do not merge instruments silently.
4. Keep one instrument catalogue. The host currently has 1 instrument per exchange; the API has 4,949. Resolve the mapping before the sync.
5. Backfill the missing checkpoint provenance for 2026-12-08. Do not re-ingest blindly; verify the bar identity first.
6. Add a coverage assertion before ranking: every selected company must have a bar for the latest completed session, or an explicit exclusion reason.

**Tests**

- Insert a known official close into the host store. The next ranking run reads that close.
- The coverage counts for the two stores reconcile for the selected universe.
- A duplicate official bar does not create a new row.
- The checkpoint lists every official date in the store.

**Exit criteria**

- The 2026-12-09 official close is visible to the ranking and decision path.
- The ranking source and as-of time are shown.
- No duplicate bar identity.
- The checkpoint and the store agree for 2026-12-07, 12-08 and 12-09.

**Rollback**

Keep the old store read-only. Switch the feature flag back. Do not delete the new rows until the acceptance day passes.

---

## 9. Phase 5 — Financial attribution and atomic creation

**Defects:** NM-AUD-08, NM-AUD-09, NM-AUD-17.

- Add `actor`, `request_id`, `source` and `route` to wallet transactions and ledger entries.
- Write the audit record in the same transaction as the ledger entry.
- Add an idempotency and actor check on the portfolio creation route.
- Create the funding wallet and portfolio in one transaction, or delete the wallet on failure.
- Add a reconciliation report for orphan `pfw_` wallets. Clean up only after a backup and operator approval.
- Label the wallet scopes: primary wallet, total across test/acceptance wallets, book allocations.

**Tests**

- A financial mutation stores the actor and request ID.
- A failed portfolio creation leaves no wallet.
- The orphan report returns zero after cleanup.
- The UI headline and API breakdown use the same scope label.

**Exit criteria**

- The 2026-12-09 transactions can be attributed to a recorded principal or an explicit "unknown operator" record.
- No orphan portfolio wallet.
- Ledger sum 0 and every wallet difference 0.

**Rollback**

The schema change is additive. Keep the old columns. Revert the code path, not the data.

---

## 10. Phase 6 — Scheduler and UI truth

**Defects:** NM-AUD-05, NM-AUD-11, NM-AUD-12, NM-AUD-13, NM-AUD-18.

- Record `scheduled_at`, `started_at`, `completed_at` and `late` on premarket and open stages.
- Emit `schedule.late` or `schedule.missed` when the open has passed.
- Show `late` and the delay in the Service page.
- Use one status contract for session, lease, runtime and last decision.
- Show `0 of 2 leases valid`, not `Consistent`.
- Show `Ready` only with a valid lease and a completed cycle.
- Show the last decision date and `data_as_of`.
- Show coverage and a stale badge for the index.
- Keep the next session and the next operation separate. If no operation is persisted, say so.
- Load `full_cycles` from the durable health file on start, or remove the process-local copy.

**Tests**

- A premarket after 09:15 is marked late.
- A runtime with zero valid leases is not labelled consistent.
- Discovery is not Ready after a failed cycle.
- The full-cycle counter survives an API restart.
- The index stale badge appears for a snapshot older than one session.

**Exit criteria**

- A late premarket is visible as late.
- A degraded runtime is visible as degraded on every screen.
- The next session and the next operation are separate.
- No contradictory label remains.

**Rollback**

Keep the old widgets behind a flag for one acceptance day.

---

## 11. Phase 7 — Read-only Markets view and static checks

**Defects:** NM-AUD-10, NM-AUD-14.

- Remove the automatic `/market/data/ingest` call from `MarketOverview.tsx`.
- Add an explicit "Refresh this instrument" button. It calls ingest once and shows the result.
- Keep the stored-data refresh for bars, quotes and the board.
- Fix the mypy errors in `universe/service.py` with separate variable names.
- Run the frontend build and the focused tests.

**Tests**

- Mounting the Markets page makes no ingest call.
- The explicit button calls ingest once.
- `mypy src/novacontrol/novamarket` passes.
- `npm run build` passes.

**Exit criteria**

- Viewing the market page does not change the data or the "latest operation".
- Mypy and build pass.

**Rollback**

Restore the auto-refresh behind a setting. Keep the explicit button.

---

## 12. Phase 8 — Acceptance day

**Target:** 2026-12-11 (Friday). Confirm the NSE and BSE holiday calendar independently before the day. Do not assume a trading day.

**Preconditions**

- Phases 1–7 pass their gates.
- Authorizations remain `MISSING` unless a separate paper-only grant is approved.
- One host, one API, one UI. No duplicate.
- Wallet and ledger baseline recorded.
- The audit evidence folder is unchanged.

**Checklist (IST)**

| Time | Check | Pass condition |
|---:|---|---|
| 08:55 | Host heartbeat, lease, next session | Fresh heartbeat; one host; next session known |
| 09:00 | Premarket | Both exchanges run once; `started_at` and `late=false` |
| 09:15 | Market open | Both classify OPEN; open action or explicit blocked reason |
| 09:30 | Activation target | Fail-closed `MISSING`; no lease, no order |
| 10:00–15:00 | Autonomy cycles | At least 3 cycles; lease valid; no manual restart |
| 15:30 | Close | Both exchanges detect CLOSED; reconciliation runs once |
| 15:35 | Close evidence | Close action, reconciliation event, no duplicate |
| 18:00 | Official ingestion | Both checkpoints include 2026-12-11; one bar per registered instrument; 0 rejected |
| 18:10 | Rankings | Latest full cycle uses the 2026-12-11 close; source and as-of shown |
| 18:15 | PM | One scheduled or catch-up cycle on fresh data; advisory only |
| 18:20 | Wallet | No mutation; ledger sum 0; difference 0 |
| 18:30 | UI | No `Ready` without a valid lease; no contradiction; no overflow |
| 18:45 | Evidence | Save logs, JSON, screenshots and test results to a new folder |

**Do not** create an authorization to make the day pass. The fail-closed result is a valid acceptance result.

**Separate controlled activation test (after acceptance)**

Only with a written, time-bound, paper-only grant:

- Scope: one exchange, one instrument, one session.
- Expiry: same day.
- No real broker.
- One order, one fill, no duplicate.
- Revoke the grant after the test.
- Record the actor and the grant ID.

---

## 13. Verification commands

Run these after each phase. They are read-only unless marked.

```bash
# Host health and lease
curl -s http://127.0.0.1:8035/health
curl -s -H "Authorization: Bearer $(cat .runtime/admin-token)" \
  http://127.0.0.1:8035/market/autonomy/status
curl -s -H "Authorization: Bearer $(cat .runtime/admin-token)" \
  http://127.0.0.1:8035/market/service/status

# Exchange state
python - <<'PY'
import sqlite3
for db in ("data/service/xnse/novamarket.sqlite3", "data/service/xbom/novamarket.sqlite3"):
    c = sqlite3.connect(db)
    print(db, c.execute("select state,lifecycle,next_action,next_action_at from autonomy_session_state where trading_date='2026-12-11'").fetchall())
PY

# Financial invariants (read-only)
python - <<'PY'
import sqlite3
c = sqlite3.connect(".runtime/nvm-final/data/novamarket.sqlite3")
print("ledger", c.execute("select count(*), sum(signed_amount_paise) from ledger_entries").fetchone())
print("wallets", c.execute("select count(*), sum(balance_paise) from wallets").fetchone())
PY

# Static checks
mypy src/novacontrol/novamarket
cd web && npm run build
```

Do not run `curl -X POST` against ingest, orders, transfers or authorizations as part of a check.

---

## 14. Risks and controls

| Risk | Control |
|---|---|
| Lease fix hides a real provider failure | Keep provider errors distinct; test both codes |
| PM catch-up creates duplicate cycles | Existing idempotency key; one cycle per portfolio per interval |
| Data unification double-counts bars | Bar identity: instrument, interval, observed_at, provider |
| Official sync overwrites a newer Yahoo bar | Source priority: official close for the completed session; record source |
| Financial schema change breaks reporting | Additive columns; default null; backfill after backup |
| UI change hides a real failure | Keep raw status and error visible; no green without proof |
| Acceptance day is a holiday | Verify both exchange calendars independently |
| Authorization test leaks to live | Paper-only, time-bound grant, no broker credentials, revoke after |

---

## 15. Rollback

- **Code:** revert the phase commit. Keep the previous container or process command.
- **Runtime row:** restore from the Phase 0 backup before changing it manually.
- **Data:** switch the feature flag back to the old store. Keep the new store read-only. Do not delete rows until the acceptance day passes.
- **Schema:** additive columns can stay. Do not drop columns during the remediation window.
- **Financial:** never reverse a paper transaction to "clean" a test. Use the existing reversal path and an audit record.

---

## 16. Definition of done

The remediation is done when all of these are true on one trading day:

1. Both exchanges run premarket, open and close independently.
2. Activation is refused with `MISSING`, or a separate paper grant is used and revoked.
3. At least three autonomy cycles complete with a valid lease and no manual restart.
4. PM runs on its own schedule across an API restart.
5. One decision run uses the latest completed session and shows `data_as_of`.
6. The official bhavcopy close is visible to the ranking and decision path.
7. The 18:00 ingestion writes one bar per registered instrument with 0 rejected.
8. The ledger sums to 0, every wallet reconciles and every mutation has an actor.
9. No `Ready`, `Consistent` or `Decision Completed` label is shown without proof.
10. Mypy, the frontend build, `git diff --check` and the focused tests pass.
11. The audit evidence and the remediation evidence are stored separately and are reproducible.

Until then, the correct operating state is **fail-closed, paper-only and monitored**. Do not grant authorization to make the system look autonomous.

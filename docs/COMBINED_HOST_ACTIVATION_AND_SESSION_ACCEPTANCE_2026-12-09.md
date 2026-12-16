# NovaMarket — Combined Host Activation, Catch-up Boundary and Autonomous Session Acceptance — 2026-12-09

**Verdict: PASS WITH LIMITATIONS.** The persistent host is running on the updated
source, startup is fail-closed for official ingestion, and the activation did not
change market or financial data. The 2026-12-09 catch-up import was **not**
executed and still needs explicit operator approval. The first real automatic
NSE/BSE session is **PENDING** for 2026-12-10. Full operational closure is not
claimed.

**Scope:** NovaMarket only. Branch `feature/novamarket`, HEAD `f742379`.
No commit, push, deploy, migration, reset, clean, stash or revert was made.
The autonomy/host files used by this task are untracked files in this worktree
(as before); they were edited in place, not staged.

## 1. Initial state

Captured at `2026-12-09T15:42:33Z` / `21:12:33 IST`:

| Item | State |
|---|---|
| API | PID 29648 on `127.0.0.1:8035`, `/health` HTTP 200, `ui_version cd63315e8459` |
| UI | PID 32188 on `127.0.0.1:5175`, HTTP 200 |
| Persistent host | Stopped. Last PID 15780 dead; service `svc_15780_1796789000`; last heartbeat `2026-12-09T04:04:32Z`; recovery count 4; next operation `activate` at `2026-12-09T04:05:36Z` |
| Autostart task | `NovaMarket` Ready/Enabled; last result `-1073741510` |
| Authorization | XNSE `MISSING`, XBOM `MISSING`; no grant |
| Host journal | 46 events, 6 `schedule.missed` |
| XNSE bars / max observed | 2,108 / `2026-12-08T03:45:00Z`; 0 rows for 2026-12-09 |
| XBOM bars / max observed | 2,054 / `2026-12-07T10:00:00Z`; 0 rows for 2026-12-09 |
| 2026-12-09 ingest action | None for either exchange |

The host was stopped after the 2026-12-09 close. The machine time was after
18:00 IST, both exchanges were `CLOSED`, and neither store had a
`2026-12-09:ingest_official` action.

## 2. Startup ingestion root cause

`Campaign._hooks` gave `SessionOrchestrator` the `_ingest` method directly.
`SessionOrchestrator._close_and_reconcile` calls `ingest` when:

- the exchange is `CLOSED`;
- local time is at or after 18:00 IST; and
- the day's `ingest_official` action is not `passed`.

That rule is correct for a host that was running through the close and the 18:00
publication window. It is not correct for a host that starts at 21:13 IST, after
the window. Such a start is a **catch-up activation**, not an observed post-close
step. The old code could not tell the two cases apart, so a start now would have
downloaded and imported the 2026-12-09 NSE and BSE bhavcopy files.

A supported safe startup mode did not exist. The smallest general correction was
to give the campaign the host's start time and let it defer a window it did not
observe.

## 3. Code correction

| File | Change |
|---|---|
| `src/novacontrol/novamarket/autonomy/campaign.py` | New `autonomous_ingest_since` argument, stored as UTC. The ingest hook classifies the market, computes the 18:00 IST window for the trading date, and compares the host start with that window. If the host started after the window and the day's action is absent, it records `deferred_operator` with `attempts: 0`, `host_started_at`, `window_at` and a reason, then returns without calling `_ingest`. An existing action is never overwritten. Read-only campaigns still receive no ingest hook. |
| `src/novacontrol/novamarket/autonomy/orchestrator.py` | `deferred_operator` added to the non-event skip set. Repeated ticks do not append reconciliation events for the deferred decision. |
| `src/novacontrol/novamarket/host/supervisor.py` | `HostService` records `_started_at` at the start of `run()`, before recovery, and passes it to `Campaign(...)`. |
| `tests/test_novamarket_host.py` | Four regressions: deferred after the window with no provider call; normal ingest before the window; host start after the window with no ingest; repeated ticks with one deferred action. |

This is a general rule, not a one-day exception and not a hidden flag. A host
that starts before the 18:00 window keeps the normal scheduled ingest. A host
that starts after it records an honest deferred decision. The decision is visible
in the store and on the Service page; no completion marker is set.

## 4. Catch-up decision — STOP, awaiting explicit authorization

The 2026-12-09 official import is **not executed**. It remains the only way to
fill today's official bhavcopy rows. The new gate prevents an accidental start
from importing it; it does not grant permission to import it.

### Exact proposed operation

- **Exchanges:** NSE (XNSE) and BSE (XBOM), independently.
- **Trading date:** 2026-12-09.
- **Data type:** official exchange end-of-day equity bhavcopy only.
- **NSE source:** `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_09122026.csv`.
- **BSE source:** `https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_20261209_F_0000.CSV`.
- **Calls:** `import_nse_bhavcopy` and `import_bse_bhavcopy`, `start=end=2026-12-09`,
  `max_sessions=1`, checkpoint `data/service/{xnse,xbom}/official_ingest_checkpoint.json`.
- **Source scope:** the complete NSE and BSE cash-market equity files. On the
  2026-12-07 precedent they held 2,974 and 5,248 rows.
- **Stored scope:** only instruments already in the service catalogue are
  registered and written. Each service store has one tracked instrument
  (`RELIANCE`). The expected inserted bars are therefore **1 per exchange**, not
  the full source row count. Other valid rows are parsed and counted but are not
  added to a catalogue that does not contain them.
- **Tables affected:** `market_bars` (one row per exchange, provider
  `nse_bhavcopy` / `bse_bhavcopy`, interval `1d`, the exchange's own
  `observed_at`), `autonomy_session_actions` (one `ingest_official` outcome per
  exchange) and the two checkpoint files. `market_retrieval_log` is **not**
  written by the bhavcopy pipeline; it currently holds Yahoo retrieval rows only.
- **Validation and duplicates:** the files are parsed with the existing validated
  bhavcopy parsers. The date and required columns are checked, malformed values
  are rejected, and no bar is synthesised. The bar identity is unique; duplicate,
  conflict and rejected counts are recorded. The retrieval time never replaces
  the exchange timestamp. On the 2026-12-07 precedent the result was
  `inserted 1 / duplicate 0 / conflict 0 / rejected 0` per exchange.
- **Failure behavior:** a provider or parse failure records `failed` with the
  error and writes no bar. The existing `_ingest` bound is three attempts with a
  15-minute backoff; it never marks a failed import as passed.
- **Financial and trading state:** the operation touches no wallet, wallet
  transaction, ledger entry, execution order, fill, intent, authorization,
  position, portfolio, proposal or capital row. It creates no order, fill,
  approval, broker call or authorization. `paper_only=true`,
  `live_trading=false`, `broker_connected=false`.

**Authorization status: NOT GRANTED.** No provider was called. To approve, the
operator must explicitly authorize this exact NSE+BSE 2026-12-09 bhavcopy
operation. Until then the stored outcome stays `deferred_operator`, XBOM's
preparation stays `WAITING_FOR_DATA`, and no catch-up is claimed.

## 5. Activation evidence

Started with:

```text
PYTHONPATH=src .venv/Scripts/python.exe -m novacontrol.novamarket.host start --config data/service.json
```

| Item | Value |
|---|---|
| Host process tree | Launcher PID **1964** → host PID **12808**, both running `python -m novacontrol.novamarket.host run --config .../data/service.json` |
| Service ID | `svc_12808_1796831019` |
| Started at | `2026-12-09T15:43:39.387035Z` / `21:13:39 IST` |
| Heartbeat | `0.695 s` at start; `11.9 s` at the final check (`15:57Z`); under the 45 s limit |
| Recovery count | 5 (was 4) |
| Next operation | `next_session` at `2026-12-10T03:45:00Z` / `09:15 IST` |
| Last error | empty |
| Lock | Held by the host (`service.lock` returns “Device or resource busy”); the existing duplicate-refusal test covers a second host |
| API / UI | PID 29648 / 32188 unchanged; HTTP 200 both |
| Mode | `paper_only=true`, `live_trading=false`, `broker_connected=false` |

Exactly one host process tree exists. The extra rows that a command-line filter
can show are the query's own Bash/PowerShell parents, not host processes. No
second worker or scheduler was started.

### Journal

The host journal moved from 46 to 50 events. The new rows are:

| Seq | Event | Exchange | At |
|---|---|---|---|
| 47 | `service.recovered` | — | `2026-12-09T15:43:39.387035Z` |
| 48 | `schedule.missed` (`retry_premarket`, due `2026-12-09T04:09:08.257807Z`) | XBOM | `2026-12-09T15:43:39.387035Z` |
| 49 | `service.starting` | — | `2026-12-09T15:43:39.387035Z` |
| 50 | `service.ready` | — | `2026-12-09T15:43:39.447316Z` |

The new missed notice is the XBOM `retry_premarket` occurrence at 09:39:08 IST.
It was first observed after recovery, so it is recorded once with
`replayed=false`. The legacy rows seq 30–33 and 42–43 remain unchanged. There is
no new duplicate for an existing `(exchange, action, UTC due time)`.

### 2026-12-09 actions after activation

| Exchange | Action | Outcome |
|---|---|---|
| XNSE | `premarket` | `ready` (pre-existing, 09:33 IST) |
| XNSE | `premarket_refresh` | `passed` (pre-existing) |
| XNSE | `premarket_proposals` | `passed` (pre-existing) |
| XNSE | `reconcile` | `passed` (new, 21:13 IST) |
| XNSE | `ingest_official` | **`deferred_operator`** (new, attempts 0) |
| XBOM | `premarket` | `retry` (pre-existing, 09:34 IST) |
| XBOM | `premarket_refresh` | `passed` (pre-existing) |
| XBOM | `reconcile` | `passed` (new, 21:13 IST) |
| XBOM | `ingest_official` | **`deferred_operator`** (new, attempts 0) |

The deferred detail for both exchanges:

```json
{
  "status": "deferred_operator",
  "attempts": 0,
  "source": "XNSE",
  "trade_date": "2026-12-09",
  "reason": "the host started after the 18:00 IST ingest window; a catch-up official import needs explicit operator approval",
  "host_started_at": "2026-12-09T15:43:39.387035+00:00",
  "window_at": "2026-12-09T12:30:00+00:00",
  "outcome": "deferred_operator"
}
```

No provider request was made. Bar counts stayed **2,108** (XNSE) and **2,054**
(XBOM); the maximum observed bars stayed `2026-12-08` and `2026-12-07`
respectively; both stores still have **0** rows for 2026-12-09.

## 6. Scheduler and exchange calendars

Recomputed against the verified calendars at `2026-12-09T15:43:11Z` /
`21:13:11 IST`:

| Event | IST (2026-12-10) | UTC |
|---|---|---|
| Premarket wake | 09:00 | 03:30 |
| Session open | 09:15 | 03:45 |
| Activation target | 09:30 | 04:00 |
| Regular close | 15:30 | 10:00 |
| Official ingest window | 18:00 | 12:30 |

- XNSE and XBOM are separate stores and orchestrators. Both calendars are the
  verified 2026 NSE holiday list (NSE/CMTR/71775 and circular 03/2026); BSE uses
  the same equity holiday list. Next holiday: 2026-12-25.
- The persisted `next_operation` is `next_session` at
  `2026-12-10T03:45:00Z`, not a copied timestamp.
- The host checks each exchange independently. Premarket is at 09:00, the open
  transition at 09:15, activation at 09:30, close at 15:30 and ingest after
  18:00.
- The activation step checks `self.authorization(exchange, moment)` and fails
  closed with `AWAITING_AUTHORIZATION` when the grant is missing.
- Missed notices use the stable `(exchange, action, UTC due time)` identity.
  The new XBOM retry notice is one occurrence; the old rows are preserved.
- `deferred_operator` is in the non-event skip set, so the deferred decision does
  not create a reconciliation event every 15 seconds.

**Expected 2026-12-10 behavior with no authorization:** premarket runs at 09:00
(this is a live market-data read, but it is the host's normal scheduled
preparation); at 09:15/09:30 the missing grant causes `AWAITING_AUTHORIZATION`;
no lease, order, fill, proposal execution or broker action occurs; close and
reconciliation behave as on 2026-12-09; the 18:00 ingest is eligible only if the
host observed the window and the day's action is not passed.

## 7. Authorization and financial invariants

- XNSE and XBOM both remain `MISSING`; no grant, token, scope or policy change
  was made. The Service page says activation will fail closed.
- Before/after financial snapshots are **identical**:
  - XNSE and XBOM each: 3 wallets, 2 wallet transactions (20,000,000 paise),
    4 ledger entries, 0 execution orders, 0 fills, 0 intents, 0 active
    authorizations, 1 portfolio, 0 positions, capital ₹100,000, 2 portfolio
    decisions.
  - Main store: 18 wallets, 21 wallet transactions, 42 ledger entries,
    1 execution order, 1 fill, 0 intents, 0 active authorizations, 8 portfolios,
    1 position (14.9589), 15 portfolio decisions, capital ₹1,140,000.
  - No broker tables exist in either store. No order, fill, approval, intent,
    wallet, ledger, capital, position or portfolio row changed.
- The pre-existing portfolio decisions were preserved. The activation added no
  advisory portfolio cycle and no portfolio-management event.

## 8. UI evidence

Real Service and Rankings pages were captured at 1440×900 and 390×844.

- **Service, desktop and mobile:** “NOVAMARKET SERVICE RUNNING”, service
  **Running** (last start 2 minutes ago), next session **10 Dec 2026, 09:15 am**,
  leases **Consistent** (0 valid of 2), both exchanges **Reconciled · CLOSED**
  with **MISSING**, **No Lease**, **Cycle Completed**, **Decision Completed**,
  orders 0, next in 12 hours. “Close and data” shows reconciliation
  **09 Dec 2026, 09:13 pm**, official ingestion **Deferred Operator**, last error
  **none**. The authorization card says no grant is stored and activation will
  fail closed. The lifecycle journal shows the new
  `service.recovered`/`schedule.missed XBOM`/`service.starting`/`service.ready`
  rows.
- **Rankings, desktop and mobile:** the stored 09:15 snapshot remains
  **101 fresh-eligible companies**, Top 20 / Bottom 20 both full, selected source
  101 NSE / 0 BSE, snapshot 09 Dec 09:15. The “Daily-bar feed stopped” notice is
  the configured-off daily-bar worker (`ingestion.enabled=false`), not a new
  official-bhavcopy import. No ranking refresh was run.
- **Geometry:** desktop `scrollWidth=1440`; mobile `scrollWidth=390`; no
  horizontal overflow. The preparation rail is `200/104` and `150/154` at
  390 px, with no overlap. Desktop rail remains `946/104` and `715/335`.

The screenshots are in the evidence folder:
`service-desktop-cdp.png`, `service-mobile-cdp.png`,
`rankings-desktop-cdp.png`, `rankings-mobile-cdp.png`, plus the crops used for
inspection.

## 9. Tests and checks

| Check | Result |
|---|---|
| `tests/test_novamarket_host.py` | **26 passed** (includes 4 new gate regressions) |
| Host + pipeline + preparation + orchestrator | **119 passed** |
| Route contract (`NovaMarketRouteContractTests`) | **3 passed, 342 subtests passed** |
| Focused mypy on `campaign.py`, `orchestrator.py`, `supervisor.py` | **Success: no issues** |
| Frontend build (`npm run build`) | **Passed** |
| `git diff --check` | **Passed** (tracked changes) |

The new regressions prove:

1. A start after the 18:00 window records `deferred_operator` and does not call
   `_ingest`.
2. A host that started before the window still calls `_ingest`.
3. A real `HostService` start after the window does not ingest and still
   reconciles.
4. Two ticks produce one deferred action, not two.

`git diff --check` does not include the four changed files because they are
untracked in this worktree. They were checked by the focused tests and mypy; no
staging or commit was made.

## 10. Remaining limitations

1. **2026-12-09 official catch-up is not done.** It awaits explicit operator
   authorization for the exact NSE+BSE bhavcopy operation in §4. XBOM preparation
   remains `WAITING_FOR_DATA`.
2. **Real-session acceptance is PENDING.** The host has not yet run a real
   premarket → open → activation-check → close → ingest lifecycle. The first
   such session is 2026-12-10. Controlled tests are not live acceptance.
3. **Authorization is missing.** The 2026-12-10 activation is expected to fail
   closed. No grant was created or changed.
4. **Process survival is not proven across logout, reboot or sleep.** The host is
   running now; the `NovaMarket` autostart task is Ready/Enabled but its last
   result was `-1073741510`. A reboot/logout test was not performed.
5. **Rankings data is the stored 09:15 snapshot.** The configured-off daily-bar
   worker remains stopped; no refresh was run, by instruction.
6. **The 2026-12-09 import would be a provider call.** It was not made. The gate
   is safe, but it does not replace the operator's data decision.

**Closure criteria still open:** explicit approval and execution of the
2026-12-09 catch-up (or an explicit decision to drop it), plus a real 2026-12-10
session lifecycle with authorization evidence (or an observed fail-closed
result), followed by review of the live evidence.

## 11. Evidence

Directory: `tmp/combined_host_activation_and_session_acceptance_2026-12-09/`

- `timestamp.txt`, `git-status.txt`, `git-head.txt`
- `api-health-before.json`, `api-health-after.json`
- `host-status-before.json`, `host-status-after.json`, `host-status-final.json`
- `service-status-after.json`
- `process-tree-before.json`, `process-tree-after.json`
- `host-journal-before.json`, `host-journal-after.json`
- `finance-snapshot-before.json`, `finance-snapshot-after.json`
- `marketdata-before.json`, `marketdata-after.json`
- `schedule-evidence.json`, `host-start.json`
- `service-desktop-cdp.png`, `service-mobile-cdp.png`,
  `rankings-desktop-cdp.png`, `rankings-mobile-cdp.png`
- crops used for inspection and `evidence_finance.py`,
  `evidence_marketdata.py`, `evidence_schedule.py`, `cdp_shots.py`

The host remains running in the verified safe state for 2026-12-10. No live
session evidence is claimed for 2026-12-09.

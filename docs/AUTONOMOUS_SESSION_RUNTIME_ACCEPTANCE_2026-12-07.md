# NovaMarket — Autonomous Session Runtime Activation & Acceptance

**Date:** 2026-12-07 (Monday; NSE/BSE session already closed)
**Worktree:** `novamarket/` on `feature/novamarket`
**Scope:** NovaMarket only. NovaControl Explore / Group 1, unrelated services, and the existing frontend were not rebuilt.
**Result:** **PASS WITH LIMITATIONS** — the runtime is activated and verified, but the first complete automatic 09:00 → 09:30 → 15:30 → after-18:00 lifecycle can only be observed on the next calendar-verified trading day (Tuesday **2026-12-08**).

---

## 1. Executive summary

The existing API 8035 process and the persistent host were inspected, the API was restarted on the current source, the fixed host was started from `data/service.json`, and the actual browser Service page was inspected. Three genuine defects found during activation were fixed:

1. **Duplicate reconciliation audit events.** The host re-emitted `reconciliation` every 15 seconds after the post-close action had already been recorded. `SessionOrchestrator._close_and_reconcile` now emits only when the reconcile/ingest action is new, and a regression test pins one event across repeated ticks.
2. **Legacy preparation evidence rendered as zeros.** Persisted 2026-12-06 premarket evidence stored its readiness report under `detail.detail`; `service_status` did not expose top-level `readiness`, `reasons`, or `generated_at`, so the card showed “Preparation time not recorded”, zero counts, and no blockers. The host status fallback now normalises that legacy shape without inventing refresh/proposal data.
3. **Missing rail layout CSS.** The first real screenshot showed all rail labels and statistics running together because `.rail-row`, `.rail-main` and `.rail-meta` had no stylesheet rules. The missing styles were added; the second screenshot renders separate, legible rows.

The automatic lifecycle itself has **not** been claimed for 2026-12-07: the host was not running during today's 09:00/09:30 session. The post-close reconciliation and official ingestion did run today and are verified. The next scheduled operation is **2026-12-08 09:15 IST** (session open; premarket wake remains 09:00 IST), and the host is running with a current heartbeat.

---

## 2. Runtime protection and identities

### Initial state

- API 8035 was PID **3588**, launched from `.runtime/nvm-final/launcher.py`, started `2026-12-07T14:31:48Z` (20:01:48 IST). It was the only 8035 listener.
- The persistent host was not running (`effective_status: stopped`); no duplicate host or scheduler was found.
- `data/service.json` maps `XNSE` and `XBOM` to separate stores:
  - `data/service/xnse/novamarket.sqlite3`
  - `data/service/xbom/novamarket.sqlite3`
- The existing frontend on 5175 was left running and was used for visual verification.
- No unrelated service was restarted. No commit, push, deployment, reset, clean or stash was performed.

### API restart

Only the verified API process was restarted:

| Item | Before | After |
|---|---|---|
| PID | 3588 | **22732** |
| Started | 2026-12-07T14:31:48Z | **2026-12-07T14:45:31Z** |
| Listener | one on 127.0.0.1:8035 | one on 127.0.0.1:8035 |
| Health | 200 | **200** |
| UI version | `cd63315e8459` | `cd63315e8459` |
| Auth | local admin | local admin; local session re-established |

The old process was terminated with `taskkill /F /PID 3588`, the port was confirmed free (only `TIME_WAIT` entries remained), and the same launcher and data directory were used. The startup log is `.runtime/nvm-final/server-2026-12-07-restart.log`.

### Host process

- Fixed host: **PID 16556**, parent **25028**, `service_id svc_16556_1796654468`.
- Started `2026-12-07T14:41:08Z` (20:11:08 IST) from `data/service.json`.
- `effective_status: running`; heartbeat `2026-12-07T14:51:39Z`.
- The lock is held by this host; only one host process tree exists.
- Next operation: `next_session` at `2026-12-08T03:45:00Z` = **09:15 IST**.

The host was initially started once as PID 19688 to expose the duplicate-reconciliation defect. It was stopped cleanly before the orchestrator edit. The fixed host was then started once as PID 16556; no duplicate scheduler was started.

---

## 3. API and frontend verification

With the local admin session:

| Endpoint | Result |
|---|---|
| `/health` | **200**; `status: ok`; instance `2ecd04fb4c624b51bb826fe8b73ba301` |
| `/market/service/status` | **200** |
| `/market/status` | **200** |
| `/market/autonomy/session` | **200** |
| `/market/manual/instruments` | **200** |

The actual browser Service page at `http://127.0.0.1:5175/service#/service` was reloaded after the API restart and after the presentation fixes. It showed:

- Service **Running**; autostart enabled via `windows-task-scheduler` (task `NovaMarket`).
- Next session **08 Dec 2026, 09:15 am**; next operation **Next Session · 08 Dec 2026, 09:15 am**.
- Leases **Consistent**, 0 valid of 2 (no active session/lease after close).
- XNSE and XBOM both **Reconciled · CLOSED**, orders **0**, next action in 13 hours.
- Authorization: **No authorization is stored**; activation will fail closed until the operator grants the recurring paper-only scope once. The service did not create an approval.
- Close and data: reconciliation **07 Dec 2026, 06:01 pm**; official ingestion **Passed**; last error **none**.
- Lifecycle journal shows the fixed host's `service.starting` and `service.ready` at **08:11 pm**, with no later duplicate reconciliation.

### Autonomous preparation card

Before the data-binding fix the card showed both exchanges **Blocked** but “Preparation time not recorded”, `0 pass · 0 warn · 0 block`, no blockers, and no source/ingestion timestamps. After the fix it shows the persisted evidence:

| Exchange | Verdict | Prepared | Readiness | Blocker | Preparation orders |
|---|---|---|---|---|---|
| XNSE | **Blocked** | 07 Dec 2026, 12:00 am | **14 pass · 0 warn · 1 block** | `daily_bar_completeness.XNSE` | **0** |
| XBOM | **Blocked** | 07 Dec 2026, 12:00 am | **13 pass · 1 warn · 1 block** | `daily_bar_completeness.XBOM` | **0** |

The legacy preparation action did not persist `refresh` or `proposals` summaries, so the card correctly renders **0/0 usable, 0 skipped, 0 fixtures**, no source/ingestion timestamp, and no proposal counts rather than fabricating them. This is a legacy-evidence limitation, not a current readiness pass.

The first screenshot (`.runtime/nvm-final/acceptance-2026-12-07/service-page.png`) captured the run-on rail text; an earlier browser snapshot before the supervisor normalization showed the missing preparation values. The repaired screenshot is `.runtime/nvm-final/acceptance-2026-12-07/service-page-after-rail-css.png`.

Only the **Blocked** state was safely reproducible with existing persisted data. Loading, empty, warning and ready states were not forced: doing so would require deleting/mutating evidence or manually running premarket preparation, both outside the acceptance rules. The controls (Start/Restart/Stop) were not exercised; the page was inspected and reloaded only.

---

## 4. NSE and BSE configuration

Both exchanges are configured independently and both stores exist:

| Exchange | Store | Instrument | Provider mapping | Calendar |
|---|---|---|---|---|
| NSE / `XNSE` | `data/service/xnse/novamarket.sqlite3` | `XNSE:RELIANCE` (`NSE`, MIC `XNSE`, INR, Asia/Kolkata) | `{"yahoo": "RELIANCE.NS"}` | verified; **CLOSED** today; next session 2026-12-08 09:15 IST |
| BSE / `XBOM` | `data/service/xbom/novamarket.sqlite3` | `XBOM:RELIANCE` (`BSE`, MIC `XBOM`, INR, Asia/Kolkata) | `{"yahoo": "RELIANCE.BO"}` | verified; **CLOSED** today; next session 2026-12-08 09:15 IST |

`data/service.json` store mapping and the `market_instruments` rows agree. There is no missing BSE setting, and BSE is not silently marked ready: its persisted preparation is **Blocked** with its own blocker, exactly as recorded.

### Calendar and fixture exclusion

- Both `autonomy_session_state` rows for 2026-12-07 are `CLOSED`, lifecycle `reconciled`, with `next_action_at` `2026-12-08T03:45:00Z`.
- Weekend rows for 2026-12-05/06 are `NON_TRADING_DAY` (`the exchange is closed for the weekend`).
- The host stores contain only `RELIANCE`; no fixture instrument is present in either campaign store.
- No `market_bars` or `market_retrieval_log` row has a fixture provider. The fixture count for the visible bars is **0**, and no fixture request was routed.
- The prior fixture-exclusion tests remain green; the live campaign stores show no promotion of `XNSE:ACCEPT` or any fixture to provider data.

---

## 5. Premarket lifecycle evidence

### What was observed

The automatic 09:00 premarket, 09:30 activation, 15:30 close and post-18:00 ingestion for **today** were not observed: the persistent host was not running during the 2026-12-07 session. The host was started only in the evening; it therefore correctly classified the exchange as closed, reconciled, and ingested official data.

The persisted preparation action for 2026-12-07 is legacy evidence from 2026-12-06T18:30Z:

- XNSE: `blocked`, `daily_bar_completeness.XNSE`, 14 pass / 0 warn / 1 block.
- XBOM: `blocked`, `daily_bar_completeness.XBOM`, 13 pass / 1 warn / 1 block.

This evidence is shown rather than disguised as a successful preparation. It is not used as proof of a completed automatic 09:00 run.

### Today's post-close work

At/after the close the host recorded, per exchange:

| Action | Time (UTC) | Outcome |
|---|---|---|
| `reconcile` | 2026-12-07T12:31:30Z (XNSE) | passed |
| `ingest_official` | 2026-12-07T12:31:30Z (XNSE) | passed |
| `reconcile` | 2026-12-07T12:32:44Z (XBOM) | passed |
| `ingest_official` | 2026-12-07T12:32:44Z (XBOM) | passed |

No order, fill, authorization or financial action was created by these actions.

### What remains to observe

The first complete automatic lifecycle is scheduled for **Tuesday 2026-12-08**:

- **09:00 IST** — premarket wake, calendar classification, refresh/readiness, conditional proposals.
- **09:30 IST** — activation target; existing authorization, lease and market-open checks must pass. With no authorization stored, activation must wait/fail closed; no approval may be created automatically.
- **15:30 IST** — stop and reconcile; no duplicate reconciliation.
- **After 18:00 IST** — bounded official import; no stale/failed data promoted.

The host is running now and its next persisted operation is the 09:15 session open. This report does not claim that tomorrow's lifecycle has already passed.

---

## 6. Official ingestion and fixture evidence

Official 2026-12-07 bhavcopy ingestion completed for both exchanges:

| Exchange | Provider | Rows | Inserted sessions | Conflict | Duplicate | Rejected | Updated |
|---|---|---:|---:|---:|---:|---:|---|
| XNSE | `nse_bhavcopy` | **2,974** | 1 | 0 | 0 | 0 | 2026-12-07T12:31:30Z |
| XBOM | `bse_bhavcopy` | **5,248** | 1 | 0 | 0 | 0 | 2026-12-07T12:32:44Z |

For `RELIANCE` in both stores the stored daily bar is:

- `observed_at` **2026-12-07T10:00:00Z** (15:30 IST market close),
- `retrieved_at` **2026-12-07T12:31:30Z** (XNSE) / **12:32:44Z** (XBOM),
- quality `valid`, freshness `closed_market`, `partial=0`, reasons `[]`.

Source time and ingestion time are separate fields. The current-day bar set contains only the official bhavcopy providers; the query for fixture providers returned **no rows**, and the fixture retrieval query returned **no operations**. No failed or stale bar was promoted.

---

## 7. Duplicate reconciliation fix

### Defect

After the host was started on the current premarket orchestration, it appended a `reconciliation` event every 15 seconds (XNSE seq 2557–2568; XBOM seq 2551–2562) even though the reconcile action was already recorded.

### Change

`novamarket/src/novacontrol/novamarket/autonomy/orchestrator.py`:

- `_close_and_reconcile` now distinguishes a newly recorded reconcile/ingest action from an already-recorded one.
- A closed session with a recorded reconcile is a no-op until the 18:00 IST official-ingest window.
- Deferred/backoff ingestion does not emit a repeated event.
- Added `zoneinfo.ZoneInfo` for the IST window comparison.

`novamarket/tests/test_autonomy_orchestrator.py` now pins that repeated ticks after a recorded reconciliation append only one `reconciliation` event.

### Runtime result

- The defective host was stopped at `2026-12-07T14:36:52Z`.
- The fixed host started at `2026-12-07T14:41:08Z`.
- **Zero** session events have been appended after 14:41 in either store (`events after fixed start 14:41: 0` for XNSE and XBOM).
- The pre-existing duplicate rows are retained because the audit tables are append-only; they are documented below as a historical limitation and were not deleted or rewritten.

---

## 8. Safety invariants

Before/after snapshots are in `.runtime/nvm-final/acceptance-2026-12-07/db-before.json` and `db-final.json`.

| Invariant | Result |
|---|---|
| Host `execution_orders` | **0** in XNSE and XBOM; unchanged |
| Host `execution_fills` | **0** in XNSE and XBOM; unchanged |
| Host `autonomy_execution_intents` | **0**; unchanged |
| Host `decision_proposals` | **0**; unchanged |
| `autonomy_authorization` | **0**; no grant created |
| Wallet transactions / wallets / ledger / capital | counts and sums unchanged in all three stores |
| Holdings / valuations | unchanged |
| API-store pre-existing order/fill | **1 / 1**, unchanged; not created by this acceptance |
| Preparation `orders_submitted` | **0** |
| Automatic approval | **none** |
| Broker/live execution | **none** |
| Duplicate daily claims | One `premarket` action per date; no new claim for 2026-12-07 |
| Failed/stale data promoted | **none** |
| Fixture promotion | **none** |

The host store financial digest changed only because the digest includes `autonomy_session_events`; the event counts rose from 2562 → 2568 (XNSE) and 2556 → 2562 (XBOM) during the earlier defective-host run. Every financial table count and sum is unchanged. The API store digest is **identical** before and after (`fb8befcb1f6b66f825fe7ee69df8d2456385b51eb517ff878d918a6a1c0c36ff`).

No order was submitted, approved, forwarded or filled. No wallet, capital, ledger, authorization or broker state was mutated.

---

## 9. Verification commands

| Command | Result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_autonomy_orchestrator.py tests/test_novamarket_autonomous_preparation.py -q` | **73 passed** in 22.24s, exit 0 |
| `GET /health` after API restart | **200** |
| `GET /market/service/status`, `/market/status`, `/market/autonomy/session`, `/market/manual/instruments` | **200** |
| Actual browser Service page reload and inspection | Completed; blocked state and repaired layout verified |
| Database snapshots | Financial tables unchanged; event-only difference documented |
| Official checkpoint read | XNSE 2974 / XBOM 5248 rows, zero conflict/duplicate/rejected |
| `cd web && npm run build` | **passed** (`tsc -b && vite build`, 10.81s; existing chunk-size/dynamic-import warnings only) |
| `git diff --check` | **passed** (exit 0) |

The focused suite includes the new legacy-preparation normalization regression and the duplicate-reconciliation regression. The live Vite page rendered after hot reload, the production frontend build passed, and the repaired screenshot is the visual evidence.

---

## 10. Remaining limitations

1. **Tomorrow's automatic lifecycle is not yet observed.** Today's 09:00/09:30/15:30 lifecycle is historical, not a passing automatic run. The host is running for 2026-12-08.
2. **Historical duplicate audit rows.** The append-only stores retain duplicate reconciliation rows from the defective host and four `schedule.missed` notices for the two stale weekend session rows. The fixed host has not produced new duplicates, but the old rows cannot be removed without mutating audit data.
3. **Legacy preparation detail.** The displayed 2026-12-07 preparation action predates the current run and has no refresh/proposal summary. The card correctly reports the missing values as zero/timestamps absent; it does not invent a ready state.
4. **No authorization.** Activation will fail closed until the operator grants the recurring paper-only scope. This is intentional, not a runtime defect.
5. **No per-step checklist rendering.** The card shows verdict, readiness counts, blockers and reasons; individual readiness item statuses remain in the persisted evidence rather than every row being rendered. The blocked condition is visible and accurate.
6. **PNG evidence is outside version control** under `.runtime/nvm-final/acceptance-2026-12-07/`.

---

## 11. Verdict

**PASS WITH LIMITATIONS.**

The runtime is activated on the verified API 8035 process; the host is running from the existing configuration; NSE and BSE have separate, valid stores and provider mappings; today's post-close reconciliation and official ingestion passed; the preparation card now shows the real persisted blockers and counts; and all financial safety invariants remain intact. The complete automatic 09:00 → 09:30 → 15:30 → after-18:00 lifecycle cannot yet be verified because it has not occurred, and historical duplicate audit rows remain in the append-only stores. Both are documented limitations, not reasons to claim a full PASS.

---

## Evidence index

- `.runtime/nvm-final/acceptance-2026-12-07/api-health-before-restart.json`
- `.runtime/nvm-final/acceptance-2026-12-07/api-process-before-restart.json`
- `.runtime/nvm-final/acceptance-2026-12-07/api-health-after-restart.json`
- `.runtime/nvm-final/acceptance-2026-12-07/service-status-after-fixes.json`
- `.runtime/nvm-final/acceptance-2026-12-07/exchange-evidence.txt`
- `.runtime/nvm-final/acceptance-2026-12-07/db-before.json`
- `.runtime/nvm-final/acceptance-2026-12-07/db-final.json`
- `.runtime/nvm-final/acceptance-2026-12-07/service-page.png` (before rail fix)
- `.runtime/nvm-final/acceptance-2026-12-07/service-page-after-rail-css.png` (after fixes)
- `novamarket/data/service/service.log`
- `novamarket/data/service/xnse/official_ingest_checkpoint.json`
- `novamarket/data/service/xbom/official_ingest_checkpoint.json`

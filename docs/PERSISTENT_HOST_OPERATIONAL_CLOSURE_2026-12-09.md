# Persistent Host Operational Closure — 2026-12-09

**Verdict: PARTIAL — real-host activation BLOCKED by the no-live-ingestion
boundary; code review, regressions, schedule calculation, financial
reconciliation and the real Service/Rankings UI checks passed.**

Generated 2026-12-09 20:50 IST (15:20 UTC). Scope: NovaMarket only. No host,
API or frontend process was killed or restarted. No authorization, order, fill,
approval, wallet, capital, ledger, holding or broker action ran. No commit,
push or deploy was made.

## 1. Why activation is blocked, in one paragraph

The persistent host is **stopped**. The last process (PID 15780) started at
09:33 IST, wrote one heartbeat at 09:34 IST, then died. The current time is
after 18:00 IST on a trading day, and neither exchange store has a
`2026-12-09:ingest_official` action. `SessionOrchestrator._close_and_reconcile`
calls the official-ingest hook when the local time is at or after 18:00 and
that action is not `passed`. A start now would therefore download and import
the 2026-12-09 NSE and BSE bhavcopy files — a live ingestion cycle, which this
task explicitly forbids. The host was left stopped. The exact safe start
windows are in §5.

## 2. Current state (captured before any work)

| Item | Value |
|---|---|
| Repository | `novamarket/`, branch `feature/novamarket` |
| HEAD | `f7423795e7218d30f084dace8175f4fb233e62c4` (2026-11-29) |
| Uncommitted changes | Preserved; no commit, reset, clean or stash |
| API | PID 29648 (parent 29208), `127.0.0.1:8035`, `/health` 200 |
| API started | 2026-12-09T14:06:03Z (19:36 IST), `ui_version cd63315e8459` |
| UI | PID 32188 (Vite), `127.0.0.1:5175`, HTTP 200 |
| Host process | **None**. Persisted PID 15780 is not alive |
| Service ID | `svc_15780_1796789000` |
| Last heartbeat | 2026-12-09T04:04:32Z (09:34:32 IST) |
| Effective status | `stopped` (`pid_alive=false`, heartbeat age 40,647 s at 15:22Z) |
| Recovery count | 4 |
| Persisted next operation | XBOM `retry_premarket` at 2026-12-09T04:09:08Z (09:39 IST) |
| Last successful stop | 2026-12-07T14:36:52Z (20:06 IST) |
| Lock file | `pid=15780`; stale after process death, OS lock released |
| Autostart | Windows task `NovaMarket`, Ready/Enabled; last run 09:32:47 IST, result `-1073741510` (`0xC000013A`, control-C exit) |
| Host config | `data/service.json`; XNSE/XBOM stores; `interval_seconds=15`; `runtime_actions=true`; `startup=logon` |
| Authorization | None for either exchange (`code=MISSING`, `grants={}`) |
| Journal | 46 `svc_events`; 6 `schedule.missed` (seq 30–33 and 42–43) |

Process tree: the API has one launcher parent (29208) and one child (29648);
the UI has one Vite node process (32188) and its esbuild child. There is **no**
`novacontrol.novamarket.host` process and no second listener on 8035/5175.

## 3. Code review

### 3.1 Missed-notice identity

`host/supervisor.py::_journal_missed` keys one occurrence by exchange, action
and **UTC-normalised** due time: `missed:{MIC}:{action}:{due_at}`.
`authorization._parse_time` returns `astimezone(UTC)`, so the stored
`+05:30` or `+00:00` form cannot split one instant into two keys.
`host/store.py::has_missed_notice` reads the append-only `svc_events` table for
the same exchange/action/due time before any new row is appended. Existing
legacy rows (seq 30–33, due `2026-12-07T03:45:00+00:00`) are preserved, and the
stable mark is backfilled with `mark_once` when a legacy row is found.
`mark_once` is claimed before `record`, so a crash between the two can only
lose a notice, never duplicate it.

### 3.2 Legacy preparation fallback

`service_status` copies a complete embedded `detail["preparation"]` unchanged.
Only the legacy `detail.detail` shape is reconstructed. The reconstruction
keeps verdict (falling back to the action outcome), generation time (falling
back to the action time), reasons/blocking entries, readiness counts and
blocking, plus `automated=true` and `operator_approval=false`. It does not
invent `refresh`, `proposals` or `retryable`; the UI already defaults those.
The live payload uses the complete embedded shape for both exchanges and shows
all fields.

### 3.3 Rail CSS

One shared rail block serves two different layouts:

- Service rows use the direct `.rail-row > .rail-meta` column on the right.
- Rankings rows use the nested `.rail-main > .rail-meta` horizontal row.

The direct column override is retained. Redundant declarations were removed
earlier (duplicate display/column declarations, duplicate title font size, a
`justify-content` with no effect and an unneeded `.rail-main > .muted` display).

### 3.4 Defect found and fixed in this pass

At 390 px the Service preparation row had a 150 px main column with a content
width of **191 px**: the unbreakable `daily_bar_completeness.XBOM` token painted
under the right-hand meta column. Both `.rail-main > .muted` and
`.rail-meta .muted` now use `overflow-wrap: anywhere`. The re-measure is
150/150 and 150/150 on the two preparation rows; the 390 px page has no
horizontal overflow. Desktop geometry is unchanged.

## 4. Regression coverage added

`tests/test_novamarket_host.py`:

- `test_existing_missed_notices_are_preserved_without_duplicates` now also
  proves the stable `missed:{exchange}:next_session:{due}` mark is backfilled.
- `test_restart_with_a_stable_mark_does_not_record_a_second_notice` runs the
  host, simulates a second crash, and asserts the original occurrence still
  appears **exactly once**. It deliberately allows a new notice for a new
  occurrence created by the first tick, which is correct behavior.

## 5. Schedule from the current date (authoritative calendars)

Both exchanges are `CLOSED/after_close` on 2026-12-09. The calendars are
verified (`NSE circular NSE/CMTR/71775` and `03/2026`; BSE uses the same 2026
equity holiday list). The next session is Thursday 2026-12-10.

| Event | IST | UTC |
|---|---|---|
| Premarket wake (`PREMARKET_WAKE`) | 2026-12-10 09:00 | 2026-12-10 03:30 |
| NSE/BSE session open | 2026-12-10 09:15 | 2026-12-10 03:45 |
| Activation target | 2026-12-10 09:30 | 2026-12-10 04:00 |
| Regular close | 2026-12-10 15:30 | 2026-12-10 10:00 |
| Official ingest window | 2026-12-10 18:00 | 2026-12-10 12:30 |
| Next holiday | 2026-12-25 (Christmas) | — |

The previously reported “next operation 8 December” is stale. The persisted
next operation is also stale (09:39 IST today) because the host stopped; it is
persisted state, not a new schedule record. No timestamp was copied into a
runtime record by this task.

**Safe start windows** (no catch-up ingestion):

1. After the regular close and before 18:00 IST on a trading day (the ingest
   hook defers with `retry_after=18:00`); or
2. After 18:00 IST on a day whose `ingest_official` action is already `passed`;
   or
3. With explicit operator approval for the catch-up ingest.

Starting between 09:00 and 15:30 would run the normal premarket refresh, which
is a live market-data read; that is the host's scheduled preparation, not a
restart-only action, so it is not recommended for a first activation under the
current boundary.

## 6. Live journal and deduplication

`svc_events` before the task: 46 rows. Six are `schedule.missed`:

| Seq | Exchange | Due (UTC) | Trading date | Recorded |
|---|---|---|---|---|
| 30 | XNSE | 2026-12-07T03:45Z | 2026-12-06 | 2026-12-07T14:35Z |
| 31 | XNSE | 2026-12-07T03:45Z | 2026-12-05 | 2026-12-07T14:35Z |
| 32 | XBOM | 2026-12-07T03:45Z | 2026-12-06 | 2026-12-07T14:35Z |
| 33 | XBOM | 2026-12-07T03:45Z | 2026-12-05 | 2026-12-07T14:35Z |
| 42 | XNSE | 2026-12-08T03:45Z | 2026-12-07 | 2026-12-09T04:03Z |
| 43 | XBOM | 2026-12-08T03:45Z | 2026-12-07 | 2026-12-09T04:03Z |

Rows 30–33 are the historical duplicate pairs and remain untouched. Rows 42–43
are one notice per exchange for the same missed occurrence; no duplicate was
appended on the 09:33 start. `svc_marks` holds the four legacy per-date keys
plus four stable keys (one per exchange for 7 December and 8 December due
times).

Controlled verification (fixed clock, isolated stores):

- Two stale weekend rows pointing at the same Monday deadline → exactly **one**
  notice for XNSE and one for XBOM.
- Existing legacy rows → no new row; event IDs unchanged; stable mark
  backfilled.
- A second crash-restart → the original occurrence appears exactly once.
- Exchange, action and due time are all part of the identity, so NSE/BSE and
  different deadlines stay distinct.

## 7. Lifecycle evidence: controlled vs live

| Step | Evidence | Status |
|---|---|---|
| Host startup | `HostService.run` tests; `service.starting`/`ready` in journal | Controlled PASS |
| Heartbeat and schedule recovery | Real stale state read (`pid_alive=false`), `_recover` tests | Controlled PASS; live start not run |
| Premarket wake | `PREMARKET_WAKE 09:00`; preparation report tests | Controlled PASS |
| Exchange preparation | Live payload for 09 Dec (`READY_WITH_WARNINGS`, `WAITING_FOR_DATA`) | Observed from the last real run |
| Authorization check | Both exchanges `MISSING`; fail-closed test | Controlled PASS |
| Ingestion eligibility | `_ingest` gate; 18:00 IST and `CLOSED` required | Code + data verified |
| Session execution eligibility | Activation target, lease, prepared pipeline tests | Controlled PASS |
| Post-close reconciliation | `_close_and_reconcile` tests and 07 Dec real actions | Controlled PASS; 09 Dec not run |
| Idempotent event recording | Missed and reconciliation tests | Controlled PASS |
| Shutdown/restart recovery | `service.stopped`, stale-stop expiry, recovery tests | Controlled PASS |

**The real 09:00/09:30/15:30 lifecycle has not been observed live for
2026-12-09 or 2026-12-10. Live scheduled acceptance is PENDING.** Controlled
tests do not replace a real scheduled session.

## 8. Authorization and ingestion

- No authorization is stored for XNSE or XBOM. The Service page says activation
  will fail closed; no token was created and the policy was not changed.
- No host process was started, so no ingestion, no reconciliation and no
  premarket refresh ran in this task.
- The API and UI were not restarted. No cloud or paid provider is configured or
  was called. `paper_only=true`, `live_trading=false`, `broker_connected=false`.

## 9. UI verification (real pages, not build output)

Service page (`http://127.0.0.1:5175/#/service`), captured at 1440×900 and
390×844 with headless Chrome over CDP:

- Header: **NOVAMARKET SERVICE: RUNNING**, **NSE/BSE MARKET CLOSED**, `Synced
  now`, `API connected`.
- Banner: **The persistent host is not running**; state `stopped`.
- Metrics: Service `Stopped`, last start 11 hours ago; Autostart `Enabled`
  (`windows-task-scheduler`); Next session `10 Dec 2026, 09:15 am`; Leases
  `Consistent`, 0 valid of 2.
- Exchange rows: XNSE `Awaiting Authorization · OPEN`, XBOM `Blocked · OPEN`,
  both `MISSING`, no lease, `orders 0`.
- Preparation: XNSE `READY WITH WARNINGS` (14 pass / 1 warn / 0 block), XBOM
  `WAITING FOR DATA` (13 pass / 1 warn / 1 block) with
  `daily_bar_completeness.XBOM`; both show prepared timestamps, reasons,
  `data 1/1 usable`, `orders submitted by preparation: 0`, `source 11 hours
  ago · ingested 11 hours ago`.
- Authorization card: **No authorization is stored. Activation will fail closed
  until the operator grants the recurring paper-only scope once.**
- Close/data card: last cycle 01 Dec, last stop 07 Dec, recovery 09 Dec (4),
  reconciliation 07 Dec, official ingestion `Passed`, last error `none`.
- Mobile: `scrollWidth=390`, no horizontal overflow. The preparation card was
  repaired (191 px content in a 150 px box → 150/150) and is readable at
  390 px.

Rankings (`http://127.0.0.1:5175/#/rankings`), 1440×900 and 390×844:

- KPI strip: six cards in one row at 1440 and two columns at 390; no full-width
  stacked cards.
- `101` fresh ranking-eligible companies, `102 / 26` listing observations,
  `1` excluded, source `101 NSE / 0 BSE`, snapshot bar `09 Dec 2026 09:15`,
  `0` list overlap.
- Rail rows: symbol/name, badges, price/move, exchange meta and note all render
  inside the card; nested `.rail-main > .rail-meta` remains a horizontal row;
  no clipping or run-on text at either width; `scrollWidth=390`.

Screenshots (full page) and probes are in the evidence folder:
`service-desktop-cdp.png`, `service-mobile-cdp.png`,
`rankings-desktop-cdp.png`, `rankings-mobile-cdp.png`, plus the before/after
mobile preparation crops.

## 10. Financial state (read-only, before the task)

| Book | Wallets | Wallet txns (paise) | Ledger entries | Orders | Fills | Intents | Active auth | Positions | Capital (₹) |
|---|---|---|---|---|---|---|---|---|---|
| XNSE | 3 | 2 (20,000,000) | 4 | 0 | 0 | 0 | 0 | 0 | 100,000 |
| XBOM | 3 | 2 (20,000,000) | 4 | 0 | 0 | 0 | 0 | 0 | 100,000 |
| Main `data/novamarket.sqlite3` | 18 | 21 (100,152,205,168) | 42 | 1 | 1 | 0 | 0 | 1 (14.9589) | 1,140,000 |

The main-store order/fill/position is pre-existing historical state, not from
this task. No row changed; the after snapshot is identical (see
`finance-snapshot-before.json` / `finance-snapshot-after.json`).

## 11. Checks and changed files

- `pytest tests/test_novamarket_host.py tests/test_novamarket_autonomous_preparation.py tests/test_autonomy_orchestrator.py tests/test_novamarket_host_pipeline.py -q` → **115 passed**
- `pytest tests/test_novamarket_api.py -q -k "route or surface"` → **4 passed, 342 subtests**
- `cd web && npm run build` → **passed** (`tsc -b && vite build`, 9.28 s)
- `mypy src/novacontrol/novamarket/host/supervisor.py src/novacontrol/novamarket/host/store.py` → **clean**
- `git diff --check` → **exit 0**

Changed in this pass:

- `web/src/pages.css` — `overflow-wrap: anywhere` on rail text (mobile overlap
  fix).
- `tests/test_novamarket_host.py` — two missed-notice regressions.
- `docs/PERSISTENT_HOST_OPERATIONAL_CLOSURE_2026-12-09.md`,
  `docs/STATUS.md`, `docs/FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md`,
  `docs/STAGE_C_ACCEPTANCE_MATRIX.md`.

The earlier host supervisor/store/CSS changes remain uncommitted and preserved.

## 12. Remaining blockers and exact closure criteria

**Blocker:** the real persistent host is not running. Starting it now would run
the 2026-12-09 NSE/BSE official ingest, which the task forbids.

**Closure for host activation:**

1. Start the host in a safe window: after the regular close and before 18:00
   IST, or after 18:00 when the day's `ingest_official` is already `passed`, or
   with explicit approval for the catch-up ingest.
2. Confirm exactly one host process tree, one listener and one service ID with
   a heartbeat younger than 45 s.
3. Confirm the journal has no new duplicate `schedule.missed` row for an
   existing occurrence.
4. Observe a real scheduled session (premarket → authorization refusal or
   activation → close → reconcile/ingest) before claiming autonomous lifecycle
   acceptance.

**Closure for live acceptance:** the next real session on 2026-12-10 at 09:15
IST (03:45 UTC). Controlled tests do not satisfy this.

## Evidence index

`novamarket/tmp/persistent_host_operational_closure_2026-12-09/`:

- `service-status-before.json`, `host-status-cli.json`, `process-tree.json`,
  `api-health.json`
- `host-journal-before.json`, `host-journal-after.json`
- `finance-snapshot-before.json`, `finance-snapshot-after.json`
- `schedule-evidence.json`
- `frontend-build.log`
- `service-desktop-cdp.png`, `service-mobile-cdp.png`,
  `rankings-desktop-cdp.png`, `rankings-mobile-cdp.png`
- `service-mobile-before-overlap.png`, `service-mobile-after-overlap.png`
- `evidence_schedule.py`, `evidence_finance.py`, `cdp_shots.py`, `proc_inspect.ps1`

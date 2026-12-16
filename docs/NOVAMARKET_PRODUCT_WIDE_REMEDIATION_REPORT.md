# NovaMarket Product-Wide Remediation Report

Audit timestamp: **2026-12-02T08:41:17Z**  
Runtime verification: **2026-12-04** (health/UI) and **2026-12-05** (isolated milestones; see §13)  
Branch: `feature/novamarket`  
Overall status: **CONDITIONALLY ACCEPTED** — engineering milestones verified, two external/operator gates remain  
Targeted health/UI defects: **5/5 PASS** (see §11)  
SMTP end-to-end: **PASS** — provider-accepted and operator-confirmed inbox receipt on 2026-12-04 (see §12)

## 1. Scope and method

The audit inspected the frontend route map, FastAPI routes, service layer,
market-data/ranking stores, wallet/ledger tables, prediction and manual-trading
screens, notification transport, host CLI and runtime, tests and prior audit
documents.

No repository reset, clean, stash, revert, commit, push or deploy was performed.
No production/accepted paper data was overwritten. No real-money or broker path
was added. No authorization grant was created and no trading session was
started.

The full product scope cannot be honestly declared complete in one pass:
wallet migration needs operator approval, and real-user acceptance needs an
isolated runtime and an approved email recipient.

## 2. Fixes implemented

### 2.1 Host process now loads `.env` before configuration

**Problem:** The API factory called `load_dotenv()`, but the detached host CLI
did not. SMTP settings present only in `.env` could therefore be invisible to
host-side notifications.

**Change:** `src/novacontrol/novamarket/host/__main__.py`

- Import `novacontrol.envloader.load_dotenv`.
- Call `load_dotenv()` at the start of `main()`.
- After loading the host configuration, call `load_dotenv(start=config.root)`
  as well, because a Windows scheduled task can start in an unrelated working
  directory.
- Existing environment variables still win; the loader returns names only and
  never logs values.

**Regression test:** `tests/test_novamarket_host_pipeline.py`

- `test_host_cli_loads_dotenv_before_configuration` patches the loader and
  `_service_from`, invokes the CLI, and asserts the loader ran once before
  configuration failure handling.

### 2.2 Sanitized SMTP diagnostics

**Problem:** Notification status exposed only a coarse `smtp_configured` flag
and a host/sender summary. A partial username/password pair was not visible as
a configuration problem.

**Change:** `src/novacontrol/novamarket/notifications.py`

- Added `EmailTransportConfig.diagnostics()` returning:
  `configured`, `valid`, `host_configured`, `port`, `username_configured`,
  `password_configured`, `sender_configured`, `tls_mode` and `problems`.
- Added `SmtpEmailSender.diagnostics()`.
- `NotificationCenter.status()` now includes `smtp_diagnostics`.
- No password, sender address or host value is included in the diagnostic
  payload.

**Tests:** `tests/test_novamarket_live_ops.py`

- Complete transport: `valid`, `implicit_tls`, no sender value echoed.
- Incomplete username/password: invalid with explicit problem, no username
  echoed.

### 2.3 Navigation reduced from 44 flat buttons to 9 workspaces

**Problem:** `web/src/nav.ts` exposed 44 page entries under 7 groups, and
`App.tsx` rendered every entry as a flat sidebar button.

**Changes:**

- `web/src/nav.ts`: introduced `WORKSPACES` (nine task-oriented workspaces),
  `activePageId`, `workspaceForPage`, workspace-local page tabs, and kept
  `ALL_NAV_ITEMS` for the command palette. Added missing titles for
  `manualtrading` and `predictionworkspace`.
- `web/src/App.tsx`: sidebar now renders the nine workspaces; added
  `WorkspaceTabs` above page content; active workspace follows portfolio
  subroutes.
- `web/src/styles.css`: added scrollable `.workspace-tabs` styling with a
  compact mobile breakpoint.

All 44 previous screens remain reachable. The old-to-new mapping is in
`NOVAMARKET_NAVIGATION_RESTRUCTURE.md`.

**Verification:** `npm run build` passed (`tsc -b` + Vite). The interface was
not visually inspected in a browser during this pass.

### 2.4 Type-check repair in the host CLI

`_authorize` and `_revoke` returned `Any` from functions declared to return
`dict[str, Any]`. They now wrap the campaign result in `dict(...)`, preserving
runtime behavior and satisfying strict mypy.

**Verification:** `mypy --follow-imports=skip` on the two changed Python files
reports success.

### 2.5 Fresh daily universe ingestion and visible health

**Problem:** The persisted runtime configuration had `data_providers: []`,
`universe: []` and `ingestion.enabled: false`. Daily bars for almost every
tracked NSE/BSE instrument ended on 2026-11-06 (one BSE name on 2026-12-01), so
the five-day freshness gate correctly excluded the universe and both ranked
lists were empty.

**Changes:**

- `src/novacontrol/novamarket/service.py`
  - `_effective_ingestion_universe()` uses the configured universe when one is
    present; otherwise it derives the universe from instruments that already
    have at least one stored `1d` bar. It registers no new catalogue entries and
    synthesises no bars.
  - `_start_ingestion_if_configured()` applies that derived universe before
    starting the existing market-data worker. An empty result still fails with
    an explicit reason instead of starting a worker over nothing.
  - Manual `ingest_market_data()` with no instrument ids uses the same derived
    universe, so the API route no longer fails solely because the configured
    list is empty.
  - `market_data_status()` now returns `ingestion_health` with a single
    fail-closed state (`unavailable`, `disabled`, `failing`, `stopped`,
    `starting`, `degraded`, `healthy`), universe size/source, last attempt and
    success, requested/succeeded, inserted/rejected bars, provider failures and
    sanitized error text. A provider warning with a successful cycle is
    `degraded`, not falsely `failing`.
- `web/src/pages/Rankings.tsx`
  - Adds the `/market/data/status` query and a prominent banner whenever the
    feed is not healthy, with last attempt/success, universe size, inserted and
    rejected counts, and the first errors. The banner is not shown for a healthy
    feed.
- `data/novamarket.json` (runtime configuration, git-ignored)
  - `data_providers: ["yahoo"]`
  - `ingestion.enabled: true`, `poll_seconds: 3600`, `run_when_closed: true`.
  - Existing freshness and quality gates were not changed.

The bounded repair used the real Yahoo adapter and one daily-bar request per
tracked instrument. It inserted 2,756 new bars and left 28,646 duplicates
untouched. Final inventory: 149 of 150 instruments have a 2026-12-02 daily bar.
The one exception is `XNSE:ACCEPT` ("Acceptance Chain"), a fixture-only
instrument with provider symbol `fixture:ACCEPT` and no Yahoo symbol; it remains
stale and excluded rather than being invented.

Recalculation at 2026-12-02T14:19:03Z over 127 scanned instruments (100 eligible on NSE, 26 on BSE, one excluded) produced:

| Exchange | Top | Bottom | Excluded | Market data |
|---|---:|---:|---:|---|
| NSE | 20 | 18 | 1 | 2026-12-02T03:45:00Z |
| BSE | 16 | 2 | 0 | 2026-12-02T03:45:00Z |

The missing slots are reported by `slot_report`; no list was padded. BSE still
has a small tracked universe (49 tracked instruments, 26 eligible after the
exchange/freshness gates), so it cannot fill 20 slots without expanding the
universe or fabricating rows.

**Verification:**

- Controlled live startup with the persisted configuration: worker running,
  `universe_size=150`, `universe_source=tracked_daily_bars`,
  `ingestion_error=""`, health `starting` while the first cycle is in flight.
- Focused market-data suite: **52 passed, 2 skipped, 7 subtests passed**.
- Service integration class: **6 passed**.
- `mypy` on the changed service: **Success: no issues found**.
- Production web build: passed (1,456.98 kB JS, existing chunk warning).

**Runtime follow-up (2026-12-04):** no NovaMarket listener was running. Port
8022 belonged to the root `main` NovaControl worktree and a concurrent session,
so it was left untouched. The feature worktree was started on 8033 against a
copy of the market store, with the Rankings UI on 5173; see §10. The copy run
did not modify the source store or source configuration, and the source
SQLite size/mtime remained unchanged.

## 3. Findings fixed by evidence, not UI workarounds

| Finding | Resolution |
|---|---|
| Host CLI did not load `.env` | Fixed at startup; regression test added. |
| SMTP status could not name incomplete fields | Field-presence diagnostic added without values. |
| 44 flat sidebar buttons | Replaced by 9 workspaces + contextual tabs. |
| Manual Trading / Prediction Workspace breadcrumb fell back to “NovaMarket” | Added route titles. |
| Host CLI no-any-return type failures | Explicit `dict(...)` returns. |
| Empty ranked lists from stale bars | Worker enabled, Yahoo configured, derived universe started, bars refreshed, rankings recalculated. |
| Ingestion failure was invisible | `ingestion_health` on the API and a Rankings banner. |

## 4. Findings intentionally not “fixed” by changing behavior

### Rankings

The observed root cause was operational configuration, not ranking arithmetic:
ingestion was disabled, no provider was configured and the configured universe
was empty while stored daily bars were stale. Section 2.5 records the repair.
Fresh daily bars now load NSE Top 20/Bottom 18 and BSE Top 16/Bottom 2. The
remaining empty slots are reported, not padded, and the five-day gate is
unchanged. `XNSE:ACCEPT` remains excluded because it has no Yahoo symbol.

At that point the broader product remained **PARTIAL — NOT ACCEPTED** because
wallet consolidation and real-user acceptance were blocked; the final status is
§13.

### Wallet

The store has 18 wallets. Every wallet balances to its ledger, and the ledger
is balanced at zero. A reversible canonical-account mapping was applied to a
read-only SQLite copy and rolled back to the exact pre-migration digest:
**18 wallets / 21 transactions / 42 entries, ledger ₹0.00 before and after**,
canonical projection ₹1,137,998.32, quarantine ₹999,182,001.68, system
−₹1,000,320,000.00. The live store was not opened for writes. Cash
consolidation and the canonical-only UI remain **blocked** on operator
classification and per-portfolio cash allocation; see
`NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md` §10–§11.

### Predictions and manual trading

Both are gated by the same stale data and fragmented cash model. Unit suites
pass, but no model-backed forecast or paper order was executed against the real
store. They remain **OPEN / NOT VERIFIED**, not “fixed.”

## 5. Files changed in this pass

| File | Change |
|---|---|
| `src/novacontrol/novamarket/host/__main__.py` | Load `.env`; explicit dict returns for authorize/revoke. |
| `src/novacontrol/novamarket/notifications.py` | Sanitized SMTP diagnostics in status; bounded retry, Message-ID and provider-response evidence. |
| `tests/test_novamarket_host_pipeline.py` | Host dotenv regression test. |
| `tests/test_novamarket_live_ops.py` | SMTP diagnostic, fake-transport, retry and acceptance-evidence tests. |
| `web/src/pages/System.tsx` | Test-success copy distinguishes SMTP acceptance from inbox receipt. |
| `docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json` | Sanitized provider response, Message-ID, attempts and operator receipt confirmation. |
| `web/src/nav.ts` | Nine workspaces, route titles, page mapping helpers. |
| `web/src/App.tsx` | Workspace sidebar and contextual tabs. |
| `web/src/styles.css` | Workspace tab styles. |
| `web/src/pages/System.tsx` | Shows sanitized SMTP validation problems in Notifications. |
| `src/novacontrol/novamarket/service.py` | Derived daily-bar universe, worker start, manual-ingest fallback and `ingestion_health`. |
| `tests/test_novamarket_marketdata.py` | Derived-universe start and failing-health regression coverage. |
| `web/src/pages/Rankings.tsx` | Ingestion-health banner and status query. |
| `docs/NOVAMARKET_PRODUCT_WIDE_BUG_REGISTER.md` | New master register. |
| `src/novacontrol/novamarket/wallet/migration.py` | Reversible canonical-account mapping with backup, verification and rollback. |
| `scripts/canonical_wallet_migration.py` | Copy-only apply/verify/rollback CLI; refuses the live `data/` tree. |
| `tests/test_novamarket_wallet_migration.py` | Migration, rollback, policy and safety tests. |
| `docs/NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md` | Wallet inventory, reconciliation, migration plan and copy-run evidence. |
| `docs/NOVAMARKET_NAVIGATION_RESTRUCTURE.md` | Workspace design and old-to-new mapping. |
| `docs/NOVAMARKET_PRODUCT_WIDE_REMEDIATION_REPORT.md` | This report. |
| `docs/NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md` | Acceptance status and evidence. |

Pre-existing uncommitted work in other files was preserved. No unrelated file
was reverted.

## 6. Test and build results

| Command | Result |
|---|---|
| `python -m pytest tests/test_novamarket_host_pipeline.py tests/test_novamarket_live_ops.py -q` | **26 passed** in 77.17s (before the last host test was added; host suite alone later **20 passed** in 18.13s) |
| `python -m pytest tests/test_novamarket_prediction.py tests/test_novamarket_wallet.py tests/test_novamarket_forecasting.py -q` | **180 passed**, 57 subtests passed in 65.93s |
| `python -m pytest tests/test_env_and_admin_token.py -q` | **7 passed** in 0.20s |
| `python -m pytest tests/test_novamarket_api.py::NovaMarketStatusApiTests -q` | **3 passed** in 22.54s |
| `python -m pytest tests/test_novamarket_marketdata.py -q` | **52 passed, 2 skipped, 7 subtests passed** in 59.71s |
| `python -m pytest tests/test_novamarket_marketdata.py::ServiceIntegrationTests -q` | **6 passed** in 16.82s after the health changes |
| `python -m pytest tests/test_novamarket_api.py -vv --durations=0 -o faulthandler_timeout=60` | **66 passed, 351 subtests passed**, 385 warnings in **432.19s (0:07:12)**, exit code 0; no skips or deselections. |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py -q` | **81 passed, 2 skipped**, 7 subtests passed, 37 warnings in **44.29s**, exit 0. The 2 skips are the deliberate live-provider tests guarded by `NOVAMARKET_LIVE_TESTS=1`; nothing was deselected or weakened. |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **27 passed** in **18.36s**, exit 0. |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` (runtime-verification rerun) | **66 passed, 351 subtests passed**, 385 warnings in **343.34s (0:05:43)**, exit 0. |
| `python -m mypy src/novacontrol/novamarket/service.py` | **Success: no issues found** |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py src/novacontrol/novamarket/host/__main__.py` | **Success: no issues found** |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py -q` (SMTP closure) | **16 passed**, 1.46s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` (SMTP closure) | **66 passed, 351 subtests passed**, 246.04s, exit 0 |
| `cd web && npm run build` | **Passed** in 10.60s; 1,471.96 kB JS bundle, existing chunk-size warning. |

No test assertion was weakened, skipped or deselected. The full API suite was
previously reported as not completed because the 295s command wrapper killed
the run at that boundary; the suite itself was never hung. Each of its 66 tests
constructs and enters a real application in `_MarketApiCase.setUp`, so the
suite pays 66 route registrations (about 2.5s each) plus 66 application
lifespans. The first test additionally pays about 14s for the optional
gradient/LSTM backend import; warm tests average about 6.4s. No single test
exceeded the 60s faulthandler probe. Running the same unchanged suite past the
wrapper limit produced the result above.

## 7. Remaining high/critical items

| Item | Status | Why it remains |
|---|---|---|
| `NM-PW-MKT-001` stale universe | **RESOLVED (current store); RUNTIME-VERIFIED** | Yahoo daily bars refreshed for 149/150 tracked instruments; rankings recalculated and read from the isolated feature API. |
| `NM-PW-ING-001` universe ingestion disabled/failing | **RESOLVED; RUNTIME-VERIFIED** | Enabled Yahoo ingestion, derived universe, hourly worker; a real cycle ran on the isolated feature runtime. The health-state UI defects `NM-PW-ING-003`–`006` and `NM-PW-MKT-004` found in that run were subsequently fixed and runtime-verified in §11. |
| `NM-PW-WAL-001` 18 wallets | PARTIAL — copy-verified mapping | Live cash consolidation needs operator classification and per-portfolio cash allocation. |
| `NM-PW-WAL-003` wallet UI exposes all wallets | BLOCKED | Depends on canonical account. |
| `NM-PW-PRD-002` prediction end-to-end | OPEN / NOT VERIFIED | No active model-backed runtime tested. |
| `NM-PW-MAN-001` manual order end-to-end | OPEN | Isolated paper environment and canonical cash account not established. |
| `NM-PW-SMTP-003` live delivery | **PASS — VERIFIED 2026-12-04** | Persisted recipient was explicitly authorized; provider accepted the one test (`250`) and the operator confirmed inbox receipt. |
| `NM-PW-SYS-001` real-user acceptance | BLOCKED | No isolated running application accepted for UI walkthrough. |

## 8. Performance observations

- Frontend production bundle: 1,434.19 kB minified / 385.89 kB gzip. Vite warns
  that chunks exceed 500 kB. `api.ts` is both statically and dynamically
  imported, which prevents the intended chunk split. Not repaired in this pass.
- Ranking recalculation over the repaired 127 scanned instruments (100 NSE
  eligible, 26 BSE eligible, one excluded) completed in about 2.07s in the
  bounded verification run; the earlier failure was data freshness, not
  computation.
- No new background scheduler, timer or polling loop was added.
- The full API test suite time (>295s) is a test-runtime limitation; it was not
  profiled as a production endpoint issue.

## 9. Safety statement

- Paper-only boundary unchanged.
- No broker integration added.
- No authorization grant created or modified.
- No session started.
- No wallet/ledger rows changed.
- No migration executed.
- No freshness gate, quality threshold or ranking formula was changed.
- No bar or ranking row was fabricated or padded.
- No secrets printed or written to reports.
- No commit, push, deploy, reset or clean performed.

## 10. Runtime verification — 2026-12-04

### 10.1 Environment and restart boundary

The only pre-existing listener relevant to this check was **PID 5188 on port
8022**, owned by the root `main` NovaControl worktree. It was started at 08:04
by another Freebuff shell; a separate `tmp/roam-accept.mjs` Node process
(PID 5488) and a Chrome profile were also connected to it. **It was not a
NovaMarket listener and it was not restarted, stopped or modified.** There was
no NovaMarket API or UI already running.

To avoid mutating the feature worktree's live market store, the normal feature
runtime was started against a copied directory:

| Item | Value |
|---|---|
| Copy | `novamarket/.runtime/nvm-runtime-acceptance/data` |
| API | `http://127.0.0.1:8033` (OS PID 11444) |
| UI | `http://127.0.0.1:5173/#/rankings` (OS PID 26436) |
| Token | existing `.runtime/admin-token`; value never printed |
| Source store | `novamarket/data/novamarket.sqlite3`, read-only during verification |

This is a real application runtime and a real Yahoo ingestion path, but it is
**not** a restart of the 8022 process and not a production deployment. The
isolated API was enabled/disabled through the documented `/market/enable` and
`/market/disable` routes. No market session was started, no order was placed,
and no wallet/ledger row was touched. The isolated API and Vite server were
stopped after evidence capture; the 8022 service was left running.

The source SQLite stayed at **101,613,568 bytes with an unchanged mtime**; its
`data/novamarket.json` remained `enabled: false`. The copy database grew during
ingestion to **102,899,712 bytes**. No source financial store was opened for
writes.

### 10.2 Ingestion worker health

Before enable, the isolated API reported lifecycle `disabled`, data health
`stopped`, universe **150**, source `tracked_daily_bars`, and no last attempt or
success. `POST /market/enable` produced lifecycle `running` and `operational:
true`; ingestion entered `starting` for about **7m46s** while the first real
cycle ran.

First completed cycle (copy store):

| Field | Observed |
|---|---:|
| Requested instruments | 150 |
| Succeeded | 149 |
| Unavailable | 1 (`XNSE:ACCEPT`) |
| Daily bars inserted | 83 |
| Duplicate bars | 31,278 |
| Rejected bars | 0 |
| Quotes | 149 |
| Provider failures | 0 |
| Last attempt | `2026-12-04T02:53:13.976325+00:00` |
| Finished / last success | `2026-12-04T03:00:59.788910+00:00` |
| Health | `degraded` |
| Sanitized error | `no provider supported it` |

The copy's daily-bar inventory moved from **37,654** to **37,734** rows. This
confirms that the running worker actually wrote through the real provider and
store path; it was not just an API/status change. `XNSE:ACCEPT` is the known
fixture-only instrument with no provider symbol, so its single unavailable
result is expected and was not hidden or filled.

A disable/re-enable recovery run then completed a second cycle:

| Field | Observed |
|---|---:|
| Requested / succeeded / skipped | 150 / 95 / 54 |
| Skipped reason | `no quote was needed this cycle` |
| Unavailable | 1 (`XNSE:ACCEPT`) |
| Bars inserted / duplicate / rejected | 0 / 10,894 / 0 |
| Quotes inserted / duplicate | 0 / 50 |
| Provider attempts / failures | 116 / 0 |
| Last attempt | `2026-12-04T03:03:25.358018+00:00` |
| Finished / last success | `2026-12-04T03:06:05.924117+00:00` / `2026-12-04T03:06:05.508173+00:00` |
| Health | `degraded` |

Recovery reached `running` and completed a cycle with zero provider failures;
health did **not** become `healthy` because the one unsupported fixture keeps
the report's `ok` false. That is a health-semantics defect, not a fabricated
healthy claim (see §10.4).

### 10.3 Rankings verification from the running API and UI

The live Rankings endpoint was audited and saved as
`docs/evidence/novamarket-runtime-2026-12-04/rankings-audit.json`.

| Exchange | Eligible | Top | Bottom | Excluded | Generated | Market data |
|---|---:|---:|---:|---:|---|---|
| NSE | 100 | 20 | 18 | 1 | `2026-12-02T14:19:03.843232+00:00` | `2026-12-02T03:45:00+00:00` |
| BSE | 26 | 16 | 2 | 0 | `2026-12-02T14:19:03.843232+00:00` | `2026-12-02T03:45:00+00:00` |

The store contains **56** ranking entries. The short lists are exact, not
padded:

- NSE Bottom: **18 selected**, 2 unavailable; `2 of 20 slots had no eligible
  instrument at or beyond the 20-point bottom threshold`.
- BSE Top: **16 selected**, 4 unavailable; `4 of 20 slots had no eligible
  instrument at or beyond the 20-point top threshold`.
- BSE Bottom: **2 selected**, 18 unavailable; `18 of 20 slots had no eligible
  instrument at or beyond the 20-point bottom threshold`.
- NSE Top: **20 selected**, 0 unavailable.

NSE Top and Bottom contain only `XNSE:*` IDs; BSE contains only `XBOM:*` IDs.
All four lists are internally unique, have no top/bottom overlap, and no
instrument ID is repeated across the lists; NSE and BSE remain independently
identified. All top scores are positive, all bottom scores are negative, and
every returned row has an observation timestamp.

`XNSE:ACCEPT` is the only exclusion: code `STALE_DATA`, newest bar
`2026-11-20T09:00:00+00:00`, older than the unchanged five-day gate. It is
neither ranked nor replaced. The UI labels the ranked rows **“bar 2 days ago”**
and the snapshot **“ranked 2 days ago”**; stale data is not presented as live.

Screenshots captured from the real Vite UI:

- `rankings-starting.png` — `Daily-bar feed starting`, universe 150, counts
  20/18/16/2.
- `rankings-degraded.png` — completed first cycle, degraded banner with 83
  inserted, 0 rejected and `no provider supported it`.
- `rankings-nse-bottom-excluded.png` — NSE Bottom 18 plus the excluded
  `ACCEPT` / `STALE_DATA` row.
- `rankings-bse-top.png` — BSE selected, BSE Top 16.
- `rankings-bse-bottom-final.png` — BSE Bottom 2, both rows dated.
- `rankings-disabled-unavailable.png` — disabled subsystem as rendered (see
  defect below).
- `rankings-recovery-starting.png` and `rankings-recovery-degraded.png` —
  re-enable/recovery states.

The earlier `rankings-bse-bottom.png` capture was wrong (it showed BSE Top) and
was deleted; only `rankings-bse-bottom-final.png` is evidence.

> **Pre-fix record:** these findings were fixed and re-exercised in §11.

### 10.4 Health-state and UI findings

| State | What was exercised | Result |
|---|---|---|
| Starting | API enable; screenshot | **PASS** visually: banner state and universe 150 shown. |
| Running | Lifecycle and worker after completion | **PASS**: `running`, operational, cycles completed. |
| Degraded | First cycle and recovery cycle | **PASS visually**: banner and sanitized error shown. |
| Disabled | `/market/disable`, reload, screenshot | **FAIL UI**: lifecycle is `disabled`, but the data payload/UI shows `unavailable`, universe 0, source `empty`, “infrastructure is not initialised”. |
| Stopped | Pre-enable API state | **Observed via API only**: `stopped`, universe 150, tracked source. No separate stopped screenshot was captured. |
| Failed | Controlled provider failure | **NOT EXERCISED**; no provider failure was induced and none occurred naturally. |
| Healthy | All supported instruments fresh | **NOT REACHED**; the current tracked universe contains the unsupported `XNSE:ACCEPT`, so every report is degraded. No healthy state is claimed. |
| Successful recovery | Disable → enable → second cycle | **PARTIAL**: lifecycle returned to running and the cycle completed, but health remained degraded by the known fixture. |

Five distinct defects (grouped below) were observed in the live UI/API:

1. **Disabled is misreported as unavailable.** With the service disabled,
   `market_data_status()` has no engine and returns
   `enabled_providers: []`; `_ingestion_health()` therefore selects
   `unavailable` before it can consider the disabled lifecycle. It also drops
   the last known universe to 0 and reports “market-data infrastructure is not
   initialised”. The Rankings banner says “enabled but not running”, which is
   false for a disabled subsystem. (`NM-PW-ING-003`)
2. **Starting/restart timestamps are not ingestion timestamps.** When a cycle
   has no report yet, `last_success_at` falls back to the latest provider health
   timestamp. On first start the banner said “last success 3 seconds ago” before
   any ingestion cycle had completed; on re-enable it said “last attempt 3 days
   ago · last success 4 seconds ago”. Provider probes are not cycle successes.
   (`NM-PW-ING-004`)
3. **Healthy is unreachable with the current universe.** `healthy` requires
   `report.ok == True` and no provider warnings; one unsupported fixture makes
   the whole feed permanently `degraded`, even though the first cycle succeeded
   for all 149 supported instruments and the recovery cycle's remaining 54 were
   legitimate no-work skips. (`NM-PW-ING-005`)
4. **The banner omits coverage and slot reasons.** It shows bars inserted,
   rejected and provider failures, but not requested/succeeded/skipped. The
   second cycle's 95 succeeded and 54 skipped are invisible; with 0 bars
   inserted it looks like nothing happened. Separately, `slot_report` is only
   used when a list is empty, so the non-empty NSE Bottom 18 and BSE Top 16 /
   Bottom 2 do not display “2/4/18 of 20 slots”. (`NM-PW-ING-006`,
   `NM-PW-MKT-004`)

### 10.5 Regression results

| Command | Exact result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py -q` | **81 passed, 2 skipped, 7 subtests passed**, 37 warnings, **44.29s**, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed**, 385 warnings, **343.34s (0:05:43)**, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **27 passed**, **18.36s**, exit 0 |

The two skips in the focused suite are the pre-existing live-provider tests
guarded by `NOVAMARKET_LIVE_TESTS=1` (`test_yahoo_reports_a_real_delayed_quote`
and `test_coingecko_reports_a_real_crypto_quote`). They were not deselected by
this run and no assertion was weakened. The real runtime above did exercise
Yahoo ingestion through the production adapter.

> **Pre-fix verdict:** superseded by §11.

### 10.6 Verdict for this remediation

- **Ingestion data path:** **PASS** — real provider, real worker, 149/150
  successful, 83 bars inserted, zero provider failures, no source-store write.
- **Rankings data/API:** **PASS** — 20/18/16/2 from dated eligible bars, unique
  IDs, negative/positive sides correct, slot shortfalls explicit, five-day gate
  unchanged.
- **Rankings UI:** **PASS for list counts, labels, exclusions and start/degraded
  banners; PARTIAL for slot reasons and successful/skipped counts.**
- **Health-state reporting:** **PARTIAL/FAIL** — disabled is shown as
  unavailable; starting timestamps are misattributed; healthy/failed were not
  honestly reachable.
- **Remediation overall:** **PARTIAL — NOT ACCEPTED.** The ingestion and ranking
  data remediation is runtime-verified, but the health-reporting defects above
  must be fixed and rechecked before this item is marked fully PASS.
- **Whole product at that point:** **NOT ACCEPTED** (superseded by §13). Model-backed predictions, manual paper
  trading, wallet consolidation and full user acceptance remain separate
  open/blocked items. SMTP delivery was subsequently verified in §12.


## 11. Health/UI remediation closure — 2026-12-04

The first isolated run (§10) exposed five health/UI defects. This section records
their fix and the second isolated run that exercised every state. The source
store, its concurrent writer on 8011, and the processes on 8022/5173 were left
untouched.

### 11.1 Changes

- `src/novacontrol/novamarket/marketdata/models.py`
  - `InstrumentIngestResult.unsupported` marks a provider-less instrument.
  - `IngestionReport` exposes `known_unsupported`, `instruments_failed` and
    `instruments_accounted`; `to_dict()` carries them on the API report.
- `src/novacontrol/novamarket/marketdata/engine.py`
  - Tracks the current cycle start, exposes `cycle_started_at` /
    `cycle_in_progress`, and clears the attempt on completion, stop and
    cancellation.
  - Detects a provider-less instrument before provider calls and carries the
    unsupported flag through a quote failure.
- `src/novacontrol/novamarket/service.py`
  - Loads/persists a durable `novamarket.market_health` sidecar (last attempt,
  finished, success, last report and last successful report).
  - Builds one coverage snapshot with known-unsupported classification and
    separate `provider_probe_at` / `provider_last_success_at` timestamps.
  - Disabled is chosen before missing providers; a running service with its
    ingestion config off is **stopped**, not disabled. The configured universe
    and history survive both states.
  - Effective cycle success excludes known-unsupported instruments from the
    supported denominator, while provider failures still degrade/fail.
- `src/novacontrol/novamarket/universe/ranking.py`
  - `slot_report` is always emitted with requested/selected/unavailable slots,
    eligible/considered/excluded counts and an explicit reason.
- `web/src/pages/rankingsHealth.ts`
  - Pure formatters for every state, coverage, timestamps, known-unsupported
    items and non-empty slot shortfalls.
- `web/src/pages/Rankings.tsx` / `pages.css`
  - Renders coverage, known unsupported items, disabled/stopped/starting copy
    and a shortfall caption for non-empty lists; a healthy feed with a known
    unsupported item remains visible rather than hiding the exception.

### 11.2 Runtime matrix

| State | Observed | Verdict |
|---|---|---|
| Disabled | lifecycle `disabled`; health `disabled`; universe 150; last success retained | **PASS** |
| Starting | lifecycle running; worker running; cycle in progress; attempt `16:41:05Z`; success empty | **PASS** |
| Healthy | 150 requested / 149 succeeded / 1 known unsupported / 0 failed; 215 inserted / 31,237 duplicate / 0 rejected; provider failures 0; success `16:46:32Z` | **PASS** |
| Degraded | 2 / 1 / 1 / 0; provider failures 2; prior success retained; sanitized Yahoo symbol-not-found error | **PASS** |
| Failed | 1 / 0 / 1 / 0; provider failures 2; state `failing` | **PASS** |
| Stopped | lifecycle running, ingestion configured off; universe 150; history retained; verified across process restart | **PASS** |
| Recovery | disable preserved success; enable returned `starting`; restart loaded the sidecar | **PASS** |

Evidence is in `docs/evidence/novamarket-runtime-2026-12-04/`:
`health-disabled.png`, `health-starting.png`,
`health-healthy-known-unsupported.png`, `health-degraded.png`,
`health-failed.png`, `health-stopped.png`,
`rankings-nse-shortfall.png`, `rankings-bse-shortfalls.png`, and the matching
JSON files `health-first-cycle.json`, `health-degraded.json`,
`health-failed.json`, `health-disabled-after-failure.json`,
`health-reenabled-starting.json` and `health-stopped-after-restart.json`.

The healthy report reconciles exactly: 150 requested = 149 succeeded + 0 skipped
+ 1 unavailable + 0 failed; 1 known unsupported is inside the unavailable count
and is not a provider failure. The failed and degraded cycles are real provider
failures induced with an isolated invalid Yahoo symbol; no production data was
used.

### 11.3 Rankings

The API and UI still return NSE Top 20 / Bottom 18 and BSE Top 16 / Bottom 2.
`slot_report` reports NSE Bottom 2/20, BSE Top 4/20 and BSE Bottom 18/20 missing
slots. The UI renders those captions beside the populated lists. `XNSE:ACCEPT`
remains the sole NSE exclusion (`STALE_DATA`, newest bar 2026-11-20) and is
visible in the exclusion table. The five-day freshness threshold and scoring
formula are unchanged.

### 11.4 Checks

| Command | Result |
|---|---|
| `pytest tests/test_novamarket_marketdata.py tests/test_novamarket_universe.py tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **118 passed, 2 skipped, 7 subtests**, 61.89s, exit 0 |
| `pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests**, 240.87s, exit 0 |
| `node --test tests/*.test.ts` (web) | **132 passed, 0 failed**, exit 0 |
| `npm run build` (web) | TypeScript + Vite build passed, exit 0 |
| `mypy` on changed Python files | Success, no issues |

Two deliberate `NOVAMARKET_LIVE_TESTS=1` skips remain; nothing was deselected or
weakened. These cover the five targeted defects. At that stage the whole
product was still not accepted because wallet consolidation, model-backed
prediction, manual paper trading and full user acceptance remained open; the
final status is §13. SMTP delivery is now verified separately in §12.

## 12. SMTP end-to-end delivery verification — 2026-12-04

This closure tested one operator-authorized message, not a bulk-mail campaign.
No financial store, wallet, order, trading authorization or unrelated
NovaMarket subsystem was changed. Credentials were never printed, persisted in
the evidence, or included in an API/status result.

### 12.1 Configuration audit

- The transport reads `NOVAMARKET_SMTP_HOST`, `NOVAMARKET_SMTP_PORT`,
  `NOVAMARKET_SMTP_USER`, `NOVAMARKET_SMTP_PASSWORD`, `NOVAMARKET_SMTP_FROM`
  and `NOVAMARKET_SMTP_TLS`; existing process variables take precedence over
  `.env`.
- The values are loaded with `load_dotenv(start=Path.cwd())`. Passing the
  directory as the positional `path` argument is a silent no-op and was not
  used.
- `EmailTransportConfig.from_environment().diagnostics()` reported
  `configured=true`, `valid=true`, host/username/password/sender present, port
  `587`, `tls_mode=starttls`, and no problems. Values and credential lengths
  were not logged.
- The persisted notification email is configured, notifications are enabled and
  runtime is not paused. It was masked as `v***@gmail.com` in the evidence.
- `SmtpEmailSender` uses a 20-second socket timeout, implicit TLS on port 465,
  otherwise EHLO plus optional STARTTLS and login. The sender address is not
  echoed by the diagnostics.
- No credential was found in a report, screenshot, test output or message
  result. The recipient remains in its intended persisted configuration and is
  masked in the SMTP evidence.

### 12.2 DNS, TLS and authentication

A sanitized probe ran before any message command. It captured response codes
and capabilities only; it did not issue `MAIL FROM`, `RCPT TO`, or `DATA`.

| Check | Result |
|---|---|
| DNS resolution | **PASS** — one address resolved |
| TCP + EHLO | **PASS** — SMTP server reachable; `STARTTLS`, `SIZE`, `8BITMIME` advertised |
| TLS negotiation | **PASS** — `TLSv1.3` using a default certificate-validating context |
| Authentication | **PASS** — code `235` |
| Probe mail command | **none sent** |

Sanitized probe evidence is in
`docs/evidence/novamarket-smtp-2026-12-04/connectivity.json`.

### 12.3 Actual delivery

The operator explicitly authorized one test to the persisted notification
address. The production `SmtpEmailSender` was used with `max_attempts=1` so the
real recipient could not receive a retry.

| Evidence | Result |
|---|---|
| Recipient | `v***@gmail.com` (authorized; masked) |
| Subject | `NovaMarket test notification` |
| SMTP acceptance | **`250 2.0.0 OK  1796405093 d9443c01a7336-2f1b791c609sm15710745ad.34 - gsmtp`** |
| Message ID | `<179640508675.25856.9472488752311410778@gmail.com>` |
| Attempts | **1** |
| Inbox receipt | **Confirmed by the operator** — the message arrived in the persisted inbox |

SMTP acceptance means the provider took responsibility for the message; it is
not itself proof of inbox placement. The operator's receipt confirmation is the
delivery evidence here. Sanitized evidence is in
`docs/evidence/novamarket-smtp-2026-12-04/test-delivery.json`.

### 12.4 Failure, retry and duplicate controls

`SmtpEmailSender` now performs one explicit SMTP transaction (`MAIL FROM`,
`RCPT TO`, `DATA`), captures the final provider response and a unique
`Message-ID`, and distinguishes acceptance from inbox delivery. The alert path
uses at most three attempts with 0.5s/1.0s exponential backoff. Only transport
disconnects and temporary `4xx` responses are retried; authentication failures
and permanent `5xx` rejections are returned immediately. Notification keys are
recorded after the final outcome so the monitor does not repeatedly send the
same alert.

Fake-transport tests cover: unconfigured transport without a connection attempt;
connection timeout then success; a mid-transaction timeout then success; `451`
bounded retry; `550` no retry; `535` authentication failure with no retry and no
password leak; success with response/Message-ID capture; test-delivery evidence
in status; and suppression of duplicate alert keys. The real recipient was never
used for a failure or retry test.

### 12.5 Remaining limitations

- The live send exercised the production sender directly; the browser
  `POST /market/notifications/test` route was not used for a second live send.
  The route is covered by the API regression suite, but the live browser toast
  was not visually inspected.
- One inbox receipt does not establish bulk deliverability, SPF/DKIM/DMARC
  alignment, spam placement or provider reputation. No such claim is made.
- SMTP has no exactly-once guarantee if the provider accepts `DATA` and the
  connection is lost before the response is read. The bounded retry can then
  duplicate a message in principle; it did not happen in this test.
- At that time the whole NovaMarket product remained not accepted for the
  separate wallet, prediction, paper-trading and user-acceptance items; the
  final status is §13.

### 12.6 Checks

| Command | Result |
|---|---|
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py -q` | **16 passed**, 1.46s, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_live_ops.py tests/test_novamarket_host_pipeline.py -q` | **36 passed**, 93.04s (pytest output); host-only rerun 20 passed, exit 0 |
| `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_api.py -q` | **66 passed, 351 subtests passed**, 246.04s, exit 0 |
| `python -m py_compile src/novacontrol/novamarket/notifications.py` | **Passed** |
| `python -m mypy --follow-imports=skip src/novacontrol/novamarket/notifications.py` | **Success: no issues found in 1 source file** |
| `cd web && npm run build` | **Passed**, 10.60s; 1,471.96 kB JS, existing chunk-size warning |

**SMTP verdict: PASS for configuration, connectivity/TLS, authentication, one
authorized provider-accepted message, operator-confirmed inbox receipt, and
bounded failure/retry handling.** This does not change the product-wide
**SMTP PASS** verdict, which is preserved independently of the final product
decision in §13.

## 13. Final milestone closure — 2026-12-05

The 2026-12-05 isolated run (API 8035, Vite 5174, copied store) closes the
engineering work that §4 previously listed as open. The authoritative detail
and evidence are in `NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md` §18 and
`docs/evidence/novamarket_{predictions,paper_trading,wallet,product_acceptance}/`.

| Item | Final state |
|---|---|
| Model-backed predictions | **PASS** — real XGBoost/LightGBM artifacts, chronological OOS evaluation, persisted immutable forecasts with model/feature/timestamp traceability and honest research-only warning. Models fail their own promotion gate and are not advertised as accurate. |
| Manual paper trading | **Automated lifecycle PASS** — 108 execution/universe/portfolio tests; new tests drive real manual preview→confirm→fill→ledger; duplicate replay is idempotent. **Live browser fill BLOCKED** by closed NSE/BSE; closed-session refusal is verified with no mutation. |
| Wallet ledger | **PASS** — 18 wallets/42 entries reconcile; ledger sum 0; reversible canonical mapping verified under both policies and rolled back. **Live cash consolidation BLOCKED** on operator classification/allocation. |
| Product/browser | **PASS for exercised routes** — 19 routes, expected 422 only, mobile overflow none, restart persistence confirmed. |

New defects found and fixed in this pass:

- **NM-PW-PRD-004 (High):** gradient forecasts after the first per
  instrument/horizon were silently dropped by `UNIQUE(lifecycle_id, stage)`;
  API returned 200 with `persisted:false` while the UI said “generated and
  stored”. Lifecycle ids now include the immutable forecast id, LSTM/ensemble
  received the same correction, and a failed persist is a 500, never a success.
- **NM-PW-AUD-001 (High):** concurrent audit writes and retention rewrites could
  make `os.replace` fail with `WinError 5`, and the logger reported a durable
  record as “not written”. The logger now serialises append/prune/read and
  reports only the retention rewrite as degraded. Post-restart: 5,000 records,
  0 write failures.

Verdict: **CONDITIONALLY ACCEPTED** for the engineering scope; not FULLY
ACCEPTED while an open-session browser fill and the operator's wallet decision
are uncompleted. No known critical/high code defect remains open.

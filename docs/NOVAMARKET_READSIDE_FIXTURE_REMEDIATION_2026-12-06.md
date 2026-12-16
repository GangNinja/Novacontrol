# NovaMarket Read-Side Mutation and Fixture Ingestion Remediation

Date: **2026-12-06**
Scope: the two defects recorded in the 2026-12-06 operator acceptance report.
Status: **fixed, regression-tested, and activated on the final-data API on
2026-12-06.** API port 8035 now serves the fixed source; the restart and live
verification are recorded below.

## Confirmed defects

### 1. A holdings read persisted a new valuation mark

Confirmed defect. `PortfolioEngine.holdings()` called `_refresh_positions()`,
which wrote each changed `last_price` / `priced_at` through
`PortfolioStore.upsert_position()`. `detail()` used the same path, and
`GET /market/portfolios/{portfolio_id}/valuation` called the writing
`valuate()` method, which also stored a `ValuationSnapshot`.

The observed `XNSE:ACCEPT` move from **133.76 to 133.72** was a legitimate
newest fixture bar being applied by a read, not a scheduled valuation and not a
trade. It did not create wallet transactions or ledger entries, but it did
change persistent position and portfolio valuation state without an explicit
valuation request. The read/response value was accurate; the persistence was
the unintended side effect.

### 2. Startup sent the synthetic fixture to ordinary provider routing

Confirmed defect. `XNSE:ACCEPT` is stored with
`provider_symbols = {"fixture": "ACCEPT"}` and fixture bars. The tracked
ingestion universe includes instruments with stored bars, so `XNSE:ACCEPT`
entered both the startup worker and the periodic held-instrument path.
`_ingest_one()` reached `_compatible()`, found no enabled ordinary provider, and
returned `unavailable` (“no provider supported it”). That attempt repeated on
every startup and runtime cycle.

## Changes

| File | Change |
|---|---|
| `src/novacontrol/novamarket/portfolio/engine.py` | Added pure `_mark_positions()` returning marked copies. `holdings()`, `detail()` and `valuation()` now use it; only the explicit `valuate()` path calls the writing `_refresh_positions()`. |
| `src/novacontrol/novamarket/marketdata/models.py` | Added `FIXTURE_PROVIDERS` and `is_fixture_instrument()`; added `fixture` to ingest results and `known_fixtures` to reports. |
| `src/novacontrol/novamarket/marketdata/engine.py` | Fixture-only instruments are skipped before compatibility/provider routing with status `skipped` and an explicit synthetic-fixture reason. |
| `src/novacontrol/novamarket/service.py` | `portfolio_valuation()` is now the pure read; added `portfolio_valuation_update()` for the explicit write. Ingestion snapshots/health expose `known_fixtures` and their count. |
| `src/novacontrol/api/app.py` | `GET .../valuation` now returns the pure valuation. Added `POST .../valuation` for the explicit, snapshot-writing revaluation. |
| `src/novacontrol/api/models.py` | Updated the API surface and added the POST route. |
| `src/novacontrol/api/route_consumers.py` | Declared the new POST route as `no-render`. |
| `tests/test_novamarket_portfolio.py` | Added repeated-holdings purity, pure-valuation, explicit-audit, and API GET/POST tests. |
| `tests/test_novamarket_marketdata.py` | Added fixture predicate, pre-provider fixture skip, and startup-cycle tests. |
| `tests/test_novamarket_api.py` | Added the new route and updated the market route count to 342. |
| `docs/API.md` | Regenerated; API reference is in sync at 956 routes. |
| `docs/STATUS.md` | Added the dated remediation summary. |

## Before / after

| Surface | Before | After |
|---|---|---|
| Holdings GET | Re-priced and **wrote** changed `last_price` / `priced_at` / `updated_at`. | Returns the current mark in the response; stored position rows are untouched. |
| Portfolio detail | Used the writing refresh path. | Pure in-memory marking. |
| `GET /valuation` | Wrote position marks and a valuation snapshot. | Pure read; stores nothing and publishes nothing. |
| `POST /valuation` | Did not exist. | Explicit auditable valuation: writes changed marks and exactly one snapshot, then publishes the valuation event. |
| Startup with fixture | Recorded `XNSE:ACCEPT` as `unavailable` after provider routing. | Records it as `skipped` before routing, with `fixture=true`, `known_fixtures=["XNSE:ACCEPT"]`, and zero provider attempts. |
| Ordinary NSE/BSE ingestion | Normal provider routing. | Unchanged; RELIANCE still succeeds through Yahoo and real provider failures remain errors. |

Fixture-only means every declared provider mapping is a fixture/synthetic
mapping, or the instrument metadata explicitly marks it as fixture/synthetic. A
normal provider mapped alongside `fixture` is explicit support, so that
instrument remains ingestible.

## Financial-state integrity

A read-only SQLite probe was run at **2026-12-06T14:09:35Z** against
`.runtime/nvm-final/data/novamarket.sqlite3`. It opened the database with
`mode=ro` and made no writes. The values match the pre-change inspection:

| Item | Value |
|---|---|
| `XNSE:ACCEPT` position | `14.9589 @ 133.81` (average cost), `last_price=133.72`, `priced_at=2026-11-20T09:03:45+00:00` |
| Position `updated_at` | `2026-12-06T13:10:52.058751+00:00` |
| Portfolio valuation snapshots | 16 total; 6 for the acceptance portfolio |
| Wallets / transactions / ledger entries | 18 / 21 / 42 |
| Ledger signed sum | 0 paise |
| Execution orders / fills | 1 / 1 |

The historical 133.72 mark produced by the original defect remains; it was not
reversed because this remediation made no financial write and the task forbids
changing the existing position/ledger. No new wallet, ledger, order, fill,
position, classification, allocation or snapshot change was made.

## Verification

Commands run from `novamarket/` with `PYTHONPATH=src` and
`../.venv/Scripts/python.exe`:

| Command | Result |
|---|---|
| `pytest tests/test_novamarket_portfolio.py -q` | **54 passed** (49 warnings), including the repeated-read and explicit-valuation tests. |
| `pytest tests/test_novamarket_marketdata.py -q` | **66 passed, 2 skipped** (7 subtests), including fixture skip, startup skip, and the unchanged `known_unsupported` test. |
| `pytest tests/test_novamarket_wallet.py -q` | **76 passed, 22 subtests passed**. |
| `pytest tests/test_novamarket_api.py -q` | **66 passed, 352 subtests passed**. The wrapper reported a timeout after the suite had printed this summary; no failure was reported. |
| `pytest tests/test_novamarket_api.py -q -k every_market_route_is_on_the_api_surface` | **1 passed** after correcting the route count from 341 to 342. |
| `mypy` on the changed service/API/portfolio/market-data modules | **Success: no issues found** (3-file and 4-file runs). |
| `scripts/generate_api_reference.py` and `--check` | Regenerated and **in sync: 956 routes**. |
| `git diff --check` on the changed files | **clean** (exit 0). |

The full API run initially failed only on the expected route-count assertion;
after the constant update, the affected test and then the full suite passed.

`ruff` is **not a clean gate** on these long-existing files: it reports 336
findings dominated by pre-existing `E501`, import-order and test-style debt.
The one new import-order finding from this work was fixed; no clean `ruff`
result is claimed.

## Live activation and runtime verification (2026-12-06)

After a read-only baseline at **14:35:23Z**, only the verified old API launcher
PIDs **8424** and **16456** were stopped. The same launcher was restarted with
`PYTHONPATH=src` and the existing admin environment. The new listener is PID
**12696** (parent **25096**), command line
`.venv/Scripts/python.exe .runtime/nvm-final/launcher.py`, using
`.runtime/nvm-final/data/novamarket.sqlite3`. The old log was preserved; the new
log is `.runtime/nvm-final/api-2026-12-06-activation.log`.

| Check | Result |
|---|---|
| Health / identity | `/health` 200 from `service=novamarket`, `status=ok`; status `subsystem=novamarket`, `lifecycle=running`. |
| First runtime tick | `instruments_requested=1`, `succeeded=0`, `skipped=1`, `unavailable=0`, `failed=0`, `provider_attempts=0`, `errors=[]`; `known_fixtures=["XNSE:ACCEPT"]`; result `status=skipped`, `fixture=true`, `quote_inserted=false`, `bars_inserted=0`. |
| Repeated reads | Five consecutive holdings GETs, detail and `GET /valuation` all returned 200. Every holdings response kept the position at `14.9589 @ 133.81`, last `133.72`, `updated_at=2026-12-06T13:10:52.058751+00:00`; detail/GET valuation returned total `19,998.62`. |
| Explicit write surface | OpenAPI 200 exposed the pure GET description and a separate POST description. The live POST was **not called**. |
| Database | Before/startup/after/final snapshots were identical for wallets, balances, wallet transactions, ledger entries and signed sum, valuation snapshots, orders and statuses, fills, reservations, in-flight fills, positions and valuation rows. No new snapshot or mark was persisted. |
| Isolated POST test | `pytest tests/test_novamarket_portfolio.py -q -k "valuation_get_is_read_only or valuation_read_is_pure"` -> **2 passed**. |

UI 5175, API 8022, API 8003 and Group 1 soak PID 4740 remained alive; the extra
listeners on 15173 and 18011 were also unchanged. UI 5174 remained listening but
keeps its pre-existing `/health` 500 and was not restarted. The new activation
log contains only GET requests, no POST/PUT/PATCH/DELETE, no errors and no
`no provider supported` line.

Evidence: `.runtime/nvm-final/readside-activation-before.json`,
`readside-activation-startup.json`, `readside-activation-after.json` and
`readside-activation-final.json` (captured 14:35:23Z, 14:38:32Z, 14:38:48Z and
14:41:22Z). The temporary read-only probe was removed.

## Regression coverage added

- Repeated holdings GETs return the newest mark but leave stored positions,
  valuation-snapshot count, wallet transaction count, ledger entry count and
  funding balance unchanged.
- A pure valuation read returns accurate current valuation without writing a
  snapshot; the explicit `valuate()` path then writes the marks, adds exactly one
  snapshotted valuation, and publishes the valuation event.
- API `GET /valuation` adds no snapshot while `POST /valuation` adds one.
- A fixture-only instrument is skipped before provider routing, with no
  unavailable result and no provider attempt, while RELIANCE still ingests.
- A real startup cycle records the fixture as skipped, not unavailable, and
  exposes it in ingestion health.
- A fixture-only mapping is classified as synthetic; a mapping that includes a
  real provider remains ingestible.

## Limitations and retained state

- **Live process:** API 8035 is running the fixed source (listener PID 12696,
  parent 25096). Only the verified old 8035 launcher PIDs were stopped; UI 5175,
  API 8022, API 8003 and the Group 1 soak were not restarted.
- **Observation window:** one immediate startup/runtime tick was observed. The
  next scheduled runtime tick (3600s) had not occurred, so the fixture skip is
  verified for the observed cycle and by the regression tests, not a multi-hour
  soak.
- **Explicit valuation:** `POST /valuation` was verified in the isolated test
  only and was not called against the live API.
- **Historical mark:** `XNSE:ACCEPT` remains at 133.72 and the acceptance
  portfolio remains at its recorded total. No disposal, repricing or
  classification was performed.
- **Fixtures still tracked:** `XNSE:ACCEPT` remains in the tracked universe and
  is visible as a known fixture. It is skipped before providers rather than
  removed, preserving the acceptance fixture and its evidence.
- **API docs scope:** regenerating `docs/API.md` also documented pre-existing
  uncommitted routes already present in the working tree (local session,
  service, universe and manual routes). No source for those routes was changed
  here.
- **Ruff:** pre-existing style findings remain; this report does not claim a
  clean lint run.
- No live NSE/BSE session was tested. Provider behavior was verified with the
  existing test transport.

## Temporary files and evidence

- Activation evidence retained: `readside-activation-before.json`,
  `readside-activation-startup.json`, `readside-activation-after.json` and
  `readside-activation-final.json` under `.runtime/nvm-final/`.
- New activation log retained:
  `.runtime/nvm-final/api-2026-12-06-activation.log`; the prior
  `.runtime/nvm-final/api-2026-12-06.log` was not modified.
- Created and removed two temporary read-only probes:
  `scripts/_verify_readside_state.py` and `scripts/_activation_snapshot.py`.
  Neither exists now.
- Test temporary directories are created and removed by the tests themselves.
- `docs/API.md` was regenerated in place.
- No acceptance evidence, active logs, concurrent-session files or operator
  approval files were removed or modified.

## Operational compliance

No commit, push, deploy, reset, clean, stash or revert was performed. No order
was previewed, submitted, executed or cancelled; no reservation, operator
approval, wallet balance, classification, allocation, capital, fill, position or
ledger row was created or changed; no live market data was refreshed. The
activation issued only GET requests and the startup runtime tick made zero
provider attempts; the live POST valuation route was not called.

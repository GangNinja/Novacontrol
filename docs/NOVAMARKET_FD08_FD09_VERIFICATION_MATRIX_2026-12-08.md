# NovaMarket FD-08 / FD-09 verification matrix

**Date:** 8 December 2026
**Branch:** `feature/novamarket`
**Baseline HEAD:** `f742379`
**Scope:** FD-08 and FD-09 only. This is not full-product acceptance.

## Verdicts

| Defect | Verdict | Basis |
|---|---|---|
| **FD-08** — mobile companion covers metric cards | **PASS** | Zero protected intersections on all 19 previously affected routes at 390×844, 360×800 and 375×812; zero on all 44 routes at 390×844 and 1440×900; zero at representative 768×1024, 1280×800 and 1440×900; no invisible hitboxes; hide/recovery, scroll, resize, drag and tap checked. |
| **FD-09** — ambiguous eligibility semantics | **PASS** | Explicit stock/listing/company/listing-observation terms, additive API fields, UI labels bound to those fields, live API/UI counts reconciled, calculations and five-day gate unchanged, focused tests pass. |

NovaMarket overall remains **not fully accepted**. The 98 stale companies behind
the 3/20 ranking shortfall, disabled ingestion and untested financial write
workflows remain outside this closure.

## A. FD-08 full route sweep — 1440×900

| Measure | Result |
|---|---:|
| Routes rendered | 44 |
| Companion visible / hidden | 43 / 1 (`financialresearch`) |
| Routes with metric intersection | 0 |
| Routes with control intersection | 0 |
| Routes with text intersection | 0 |
| Routes with chart intersection | 0 |
| Routes with companion invisible hitbox | 0 |
| Page overflow routes | 0 |

Evidence: `desktop-1440-all44.json`, `desktop-all44-final.log`,
`after/desktop-1440-all44/`.

## B. FD-08 full route sweep — 390×844

| Measure | Result |
|---|---:|
| Routes rendered | 44 |
| Companion visible / hidden | 24 / 20 |
| Routes with metric intersection | 0 |
| Routes with control intersection | 0 |
| Routes with text intersection | 0 |
| Routes with chart intersection | 0 |
| Routes with companion invisible hitbox | 0 |
| Page overflow routes | 1 (`rlresearch`, two SVG elements only) |

Evidence: `mobile-390-all44.json`, `mobile-all44-final.log`,
`after/mobile-390-all44/`. The `rlresearch` SVG overflow is a pre-existing page
issue, not a companion overlap; it is reported as a limitation.

## C. FD-08 previously affected 19 routes — three mobile widths

| Viewport | Routes | Visible | Hidden | Metric | Control | Text | Chart | Invisible hitbox | Page overflow |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 390×844 | 19 | 7 | 12 | 0 | 0 | 0 | 0 | 0 | 1 (`rlresearch`, SVG) |
| 360×800 | 19 | 8 | 11 | 0 | 0 | 0 | 0 | 0 | 2 (`rlresearch`, `financialresearch`) |
| 375×812 | 19 | 1 | 18 | 0 | 0 | 0 | 0 | 0 | 2 (`rlresearch`, `financialresearch`) |

Evidence: `mobile-390.json`, `mobile-360.json`, `mobile-375.json`,
`mobile-3widths-final.log`, screenshots under `after/mobile-390/`,
`after/mobile-360/`, `after/mobile-375/`.

The 19 routes are Financial Research, Multi-Agent, Manual Trading, Paper,
Strategies, Risk, Analytics, Optimization, Ledger, Autonomy, Shadow, Learning,
Adaptive, RL Research, Rewards, RL Training, Event Intelligence, Service and
Health. All 19 had at least one pre-fix metric intersection, with 1–2 cards and
5,175–6,084 px² total area per route.

## D. FD-08 representative viewports

| Viewport | Routes | Visible | Hidden | Metric | Control | Text | Chart | Invisible hitbox |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 768×1024 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1280×800 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1440×900 | 7 | 6 | 1 | 0 | 0 | 0 | 0 | 0 |

Evidence: `tablet-768.json`, `desktop-1280.json`, `desktop-1440.json`,
`representative-final2.log`, matching screenshot directories under `after/`.

## E. FD-08 interaction and lifecycle

| Check | Result | Evidence |
|---|---|---|
| Scroll down/up recalculation | PASS — visible companion moved from one safe slot to another; no protected hit in focused scroll check. | `focused-interaction-final.json` |
| Route navigation | PASS — 44 route changes rendered with zero protected hits; hidden routes had no companion hitbox. | `mobile-390-all44.json`, `desktop-1440-all44.json` |
| Resize mobile → desktop → mobile | PASS — `adaptive` hidden at 390, visible at 1440, hidden again at 390. | `interaction-valid.json` |
| Dynamic content | PASS — `characterData` and layout observers trigger re-placement; strict mode used throughout. | source + live sweeps |
| Stable position | PASS — six samples at rest produced one distinct position on `health`. | `interaction-valid.json` |
| Hide/show and recovery | PASS — hide removed the element; show restored a visible companion with zero protected hits on `market`. At a dense position `health` correctly stayed hidden. | `focused-interaction-final.json`, `interaction-valid.json` |
| Tap and scroll | PASS — wheel over the visible avatar scrolled 240 px; tap opened the Nova workspace; no financial action. | `focused-interaction-final.json`, `interaction-valid.json` |
| Drag / auto placement | PASS (synthetic pointer drag moved avatar; clean auto placement had zero controls) | `focused-interaction-final.json`, clean market probe |
| Hidden state has no invisible hit target | PASS — every hidden route's center hit was underlying page content, never the companion. | all sweep JSON files |
| Desktop/tablet behavior | PASS — 43/44 desktop visible, 14/14 representative tablet/1280 visible, all with zero hits. | sweep JSON files |

## F. FD-09 API/UI reconciliation

Captured `2026-12-09T14:22:09Z` with an authenticated local session.

| Population | API | UI | Reconciles |
|---|---|---|---|
| Stocks / listings catalogue | 2,476 / 4,949 | 2,476 / 4,949 | Yes |
| Quoted stocks / quoted listings | 105 / 155 | 105 / 2,476 and 155 / 4,949 | Yes |
| Gainers stocks / listings | 84 / 125 | 84 / 125 listings | Yes |
| Losers stocks / listings | 21 / 30 | 21 / 30 listings | Yes |
| Ranking companies considered / fresh eligible | 101 / 3 | 101 / 3 | Yes |
| Fresh eligible listings / listing observations | 4 / 127 | 4 / 127 | Yes |
| Excluded companies / listings | 98 / 123 | 98 / 123 | Yes |
| OrderBlock validated historical listings | 128 eligible, 128 analysed, 151 stored-bar instruments | 128 of 128 validated historical listings | Yes |
| TradingWatch validated historical listings | 128 eligible, 128 scanned, 151 stored-bar instruments | 128 of 128 validated historical listings | Yes |

Evidence: `fd09-ui-api-final.json`, `fd09-capture.mjs`.

### Semantic assertions

| Requirement | Result |
|---|---|
| Historical listing counts are not called fresh ranking-eligible | PASS — both desks say “validated historical listings”. |
| Fresh company counts are not called historical listings | PASS — Rankings says “fresh ranking-eligible companies”. |
| Dual-listed companies count once; listings stay separate | PASS — 101 companies / 127 listings / 26 dual-listed. |
| Market and Gainers keep distinct stock/listing totals | PASS — explicit stock and listing fields and labels. |
| Top/Bottom use one fresh company universe | PASS — both return 3 from 101 with one cross-list overlap, disclosed. |
| Labels bind to API fields, no hardcoded counts | PASS — `web/tests/eligibility-semantics.test.ts`; live capture matches API. |
| Stale warnings remain visible | PASS — `STALE_DATA · 98`, 123 excluded listings, five-day gate explanation. |
| Partial/empty states understandable | PASS — 3 of 20 selected, 17 unavailable slots, 98-company exclusion register, existing empty/error states kept. |

Slot reason in both lists:
“17 of 20 slots had no fresh ranking-eligible company; only 3 fresh
ranking-eligible companies were available.”

## G. Automated checks

| Check | Result |
|---|---|
| `pytest tests/test_market_screener.py tests/test_novamarket_universe.py -q` | **76 passed** |
| `node --test tests/presence-regression.test.ts tests/eligibility-semantics.test.ts tests/rankings-health.test.ts` | **27 passed** |
| `npm run build` (`tsc -b && vite build`) | **passed** |
| Logs | `node-tests-final2.log`, `build-final.log`; Python run output in the terminal record |

Build warnings retained: `api.ts` is both statically and dynamically imported;
the main JS chunk is over 500 kB. These are existing warnings, not failures.

## H. Browser/runtime state

| Item | Value |
|---|---|
| Repository | `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl\novamarket` |
| Branch / HEAD | `feature/novamarket` / `f742379` |
| UI | Vite `127.0.0.1:5175` with `NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035` |
| API | read-only local launcher `127.0.0.1:8035`, authenticated local session |
| CDP | `127.0.0.1:9333` |
| Test data | stored snapshot dated 2026-12-04; ingestion disabled |

The API was restarted with the existing local admin token file. The value was
never printed or stored in evidence.

## I. Limitations and non-claims

- 98 of 101 companies remain stale; Top/Bottom stay at 3 of 20. Ingestion is
  disabled and the five-day gate is unchanged.
- Financial write workflows were not exercised; no financial state changed.
- `financialresearch` hides at 768 and 1440 in this snapshot because no clear slot
  was found. This is the documented fallback.
- `rlresearch` has a pre-existing mobile SVG overflow; `financialresearch` has
  pre-existing `.card-action` overflow at 360/375. Neither is a companion
  overlap and neither was changed.
- Full repository test suite and mypy were not run for this scope; focused
  frontend/backend tests and the production build were run.
- This closure does not accept NovaMarket as a whole and does not start another
  audit or feature.

## J. Safety confirmations

- No financial state was changed.
- No ingestion was enabled.
- No orders, approvals or broker actions occurred.
- No NovaControl core, Explore, Group 1 or Group 2 files were changed.
- No commit, push, deployment or migration occurred.
- Existing worktree changes and untracked evidence were preserved.

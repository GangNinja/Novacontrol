# Combined NSE + BSE Top 20 / Bottom 20 — Complete Remediation and Acceptance

**Date:** 8 December 2026
**Scope:** NovaMarket ranked universe / Top 20 and Bottom 20 page
**Branch / HEAD:** `feature/novamarket` / `f742379` (working tree only; no commit, push or deploy)
**Final verdict:** **PARTIAL — page remediation and reconciliation PASS; 20/20 coverage is BLOCKED by the stored-market-data freshness gate.** Only **3 of 20** entries are legitimately available in each panel. No rows were padded, fabricated or relabelled.

## 1. Executive result

The page now presents **one deduplicated NSE + BSE company universe**, one metric, one period and one snapshot policy. Both Top and Bottom consume the same eligible company set and the same stored closed bar.

At the live 8 December 2026 verification:

| Fact | Value |
|---|---:|
| Unique companies considered | **101** |
| NSE listing observations | **101** |
| BSE listing observations | **26** |
| Total listing observations | **127** |
| Dual-listed companies | **26** |
| NSE-only companies | **75** |
| BSE-only companies | **0** |
| Eligible companies | **3** |
| Eligible listings | **4** |
| Excluded companies | **98** |
| Excluded listing observations | **123** |
| Selected scoring sources | **3 NSE / 0 BSE** |
| Snapshot bar | `2026-12-04T03:45:00+00:00` |
| Snapshot mixed? | **No** |
| Top list | **3 / 20** |
| Bottom list | **3 / 20** |
| Top/Bottom overlap | **3** (same three companies; disclosed) |

Reconciliation is exact in both directions:

- `101 companies = 3 eligible + 98 excluded`
- `127 listing observations = 4 eligible listings + 123 excluded listings`

The exclusion register is company-level (**98 companies**) while the audit remains listing-level (**123 listing observations**). That distinction is the core correction: a dual-listed company must not be counted twice in the company total, and a company with zero fresh listings must not appear twice just because it has two exchange listings.

## 2. What was wrong before this pass

The baseline API payload (`tmp/top_bottom_20_complete_acceptance_2026-12-08/baseline/market_universe_rankings.json`) already contained the correct three Top and three Bottom rows, but the exclusion contract was not reconciled:

- `rankings.combined.excluded` contained **123 listing observations**, not companies.
- `slot_report.top.excluded` and `slot_report.bottom.excluded` also said **123**, while `coverage.excluded_companies` said **98**.
- There was no `excluded_companies` array, no company-level exclusion total and no `exclusion_listing_counts`.
- `coverage` had no `listing_count`, `eligible_listings` or `excluded_listings`.
- The UI therefore rendered a 123-row listing table as if each row were an excluded company, producing duplicate company names, no reason codes, no search/filter/pagination and no way to reconcile 123 against 98.
- The summary strip stacked oversized cards on narrower desktops, the page carried duplicate large banners, and the roaming companion could sit over the Top/Bottom overlap banner or a Refresh button.
- At 390 px the coverage and exclusion tables kept desktop `min-width` values, so columns were clipped behind an unmarked horizontal scroll.
- The live API served an older stored ranking run. Because a market refresh is explicitly outside this task, the API needed a read-time projection rather than a prohibited recalculation.

The underlying ranking order and snapshot were already correct: RELIANCE `+0.5967`, AARTIIND `-23.3452`, ADANIENT `-36.9875`, with Bottom in ascending order. The defects were count semantics, exclusion inspectability, density, companion obstruction and responsive table access.

## 3. Remediation

### 3.1 Backend: one company-level exclusion contract

`src/novacontrol/novamarket/universe/ranking.py`

- Every ineligible listing is still recorded in `excluded` for the audit (`123` observations).
- Added `excluded_companies` as the company-level projection (`98` rows), each carrying its company key, symbol, NSE/BSE listing details, eligibility, and every exclusion code/reason.
- Added `excluded_company_count` / `excluded_listing_count`, `exclusion_codes`, `exclusion_reasons`.
- Coverage now carries `listing_count`, `eligible_listings` and `excluded_listings` alongside the existing company/list count fields.
- `slot_report` now reports **company** exclusions (`excluded=98`), plus `excluded_listings=123`, `exclusion_counts` (companies by code) and `exclusion_listing_counts` (listing observations by code).
- Top/Bottom slot reasons use the company count, so a shortfall reads "17 of 20 slots had no eligible company; only 3 eligible companies were available".

`src/novacontrol/novamarket/universe/service.py`

- Added `reconcile_combined(ranking, universe)`, a read-time projection for rankings stored under the older contract.
- `/market/universe/rankings` and `/market/universe/status` now return the reconciled company counts even when the stored run predates the new fields.
- Per-exchange status adds `combined_members`, `combined_listings`, `combined_eligible_listings` and `combined_selected_sources`.
- The stored ranking is **not rewritten** by this projection; the original `run_id` and `generated_at` remain visible.

This is why the live page shows 98/123 after an API restart without running a market refresh.

### 3.2 Frontend: compact, inspectable, reconciled

`web/src/pages/Rankings.tsx`

- Six-card summary strip: eligible companies, NSE/BSE listings, excluded companies, selected source, snapshot age, list overlap.
- Coverage reconciliation card with per-exchange companies covered, listing observations, eligible listings and selected source.
- Removed the duplicate global short-list banner; the page header now carries `Top 3/20 · Bottom 3/20` and `3 eligible · 101 unique companies`.
- Exclusion register is a native `<details>` **collapsed by default**:
  - company name, symbol(s), listing badges and reason codes;
  - reason detail visible on desktop and inline under the reason on narrow screens;
  - search across company/symbol/instrument;
  - exchange filter (all / NSE / BSE), coverage filter (all / dual / NSE-only / BSE-only), reason filter;
  - 10 rows per page with Previous/Next and an explicit `Showing 1–10 of 98`;
  - explicit empty-filter state ("No exclusion matches these filters").
- Loading card is present while the combined ranking is being read.
- Error path uses the shared `ErrorBlock` with Retry; empty-list and shortfall states are explicit.
- Additional monitored universe is a compact search/add surface; its zero-selection state is a single note rather than a large empty card.

`web/src/pages.css`

- `.metric-row` is a 6-column grid at desktop, 3 columns at ≤1360, 2 columns at ≤820/560, instead of six full-width stacked cards.
- Exclusion controls collapse to two columns and then one; footer stacks on narrow screens.
- At ≤560 px both the coverage table and exclusion table use `table-layout: fixed; min-width: 0`; the fourth exclusion column is replaced by inline detail, so all content remains readable without page overflow.
- No page-level horizontal overflow at any acceptance viewport.

### 3.3 Companion: no obstruction on this page

`web/src/companion/avatar/placement.ts`

- Added `.banner` / `[class*='banner']` to named obstacles.
- Tables and `.table-wrap` are never ignored for being large; a table that fills the viewport remains a real obstacle.
- Control obstacles receive 4 px clearance; a small-overlap fallback is nudged by 4/8 px before being accepted.
- Manual positions are preserved only while clear; they move when a table/banner reflow makes them obstructive.

`web/src/companion/avatar/NovaPresence.tsx`

- Added a passive scroll listener so placement re-runs after scroll-driven layout changes.
- Presence size is 120 px at desktop, 100 px below 1360 px, 78 px below 720 px, allowing a clean slot beside the page header at 1280/768 and a compact slot at 390.

Result: the avatar is visible with **zero obstacle intersections** at 1440×900, 1280×800 and 768×1024 (the 768 bubble is also clear). At 390×844 no fully clear slot exists beside the stacked header/banners, so placement returns the documented **blocked/hidden** fallback: nothing is covered. The companion remains accessible through its existing controls.

### 3.4 Data limitation: exactly why fewer than 20

The five-day freshness gate is working as designed:

- 3 companies have a selected bar at `2026-12-04T03:45:00+00:00` (4 days old at verification), so they are eligible.
- 98 companies have only `2026-12-02T03:45:00+00:00` bars (6 days old), so they are excluded as `STALE_DATA`.
- Ingestion is configured **off** (`ingestion.enabled=false`, `running=false`); stored bars remain, but the worker is stopped.
- No market refresh, morning readiness run or trading preparation was executed for this acceptance, by instruction.

Therefore the page correctly shows **3 of 20** in each panel, displays the shortfall reason, and lists all 98 excluded companies (123 listing observations). The page does **not** pad the list to 20 and does not weaken the freshness rule. A future fresh snapshot could fill the remaining slots; that is a data operation, not a UI fix.

## 4. Verification

### 4.1 Automated

| Check | Command | Result |
|---|---|---|
| Universe + UI contract tests | `PYTHONPATH=src ../.venv/Scripts/python.exe -m pytest tests/test_novamarket_universe.py tests/test_novamarket_workbench_ui.py -q` | **84 passed in 3.53s** |
| Type check | `PYTHONPATH=src ../.venv/Scripts/python.exe -m mypy src/novacontrol/novamarket/universe/ranking.py src/novacontrol/novamarket/universe/service.py` | **Success: no issues found in 2 source files** |
| Frontend placement/UI tests | `node --test tests/*.test.ts` (in `web/`) | **150 passed, 0 failed** |
| Production build | `npm run build` (in `web/`) | **passed** (`tsc -b && vite build`, 1818 modules; only pre-existing chunk-size/dynamic-import warnings) |

Logs: `tmp/top_bottom_20_complete_acceptance_2026-12-08/{pytest,mypy,node-tests,frontend-build}.log`.

### 4.2 Live API reconciliation

`acceptance-summary.json` asserts, and the live payload confirms:

- Top scores are descending: `+0.5967`, `-23.3452`, `-36.9875`.
- Bottom scores are ascending: `-36.9875`, `-23.3452`, `+0.5967`.
- Top and Bottom company-key sets are identical; each list is internally unique.
- All selected rows carry the same `market_data_at`; `snapshot_mixed=false`.
- `considered=101`, `eligible=3`, `excluded=98`, `listing_count=127`, `eligible_listings=4`, `excluded_listings=123`.
- `slot_report.top.exclusion_counts={"STALE_DATA":98}` and `exclusion_listing_counts={"STALE_DATA":123}`.
- `excluded_companies` has 98 unique company keys; their listing arrays sum to 123.

### 4.3 Browser interaction (headless CDP, 1440×900)

`interaction-evidence.json` records:

| Step | Result |
|---|---|
| Open exclusion register | **10 rows**, `98 matching`, `Showing 1–10 of 98`, page 1/10 |
| Search `360` | **1 row**, `Showing 1–1 of 1` (360 ONE WAM LIMITED) |
| Clear search | **10 rows**, 98 matching |
| Exchange = BSE | **25 matching**, page 1/3 |
| Coverage = DUAL | **25 matching**, page 1/3 |
| Reason = STALE_DATA | **98 matching**, page 1/10 |
| Next page | `Showing 11–20 of 98`, page 2/10 |
| Search `zzzz` | **0 rows**, explicit "No exclusion matches these filters" |

Error state: `Fetch.failRequest` on `/market/universe/rankings` produced `Could not load this surface` / `Cannot reach the NovaMarket backend…` with a Retry button (`error-state.json`). The page recovered after the request was unblocked.

### 4.4 Responsive evidence

All captures use the same live API and the same stored snapshot. `scrollWidth == document.clientWidth` at every size (desktop `innerWidth` includes the 9 px scrollbar, so it is not the comparison value); no page-level horizontal overflow.

| Viewport | Page height (register closed) | Metric columns | Coverage/exclusion table | Companion | Obstacle hits |
|---|---:|---|---|---|---:|
| 1440×900 | 2,212 px | 6 | coverage `1095 / 1095` | 120 px, visible | **0** |
| 1280×800 | 2,313 px | 3 | coverage `957 / 957` | 100 px, visible | **0** |
| 768×1024 | 2,821 px | 2 | coverage `703 / 703` | 100 px, visible | **0** |
| 390×844 | 3,703 px | 2 | coverage `358 / 358` | 78 px, **hidden/blocked** | **0 visible** |

At 390×844 with the register open: page height 5,095 px, `scrollWidth=390`, exclusion table `clientWidth=336 / scrollWidth=336` (coverage table `358 / 358`), 10 rows, pagination `1–10 of 98`; companion is hidden/blocked, so nothing is covered; no page overflow. See `after-mobile-390x844-exclusions.png`.

### 4.5 Evidence files

Directory: `tmp/top_bottom_20_complete_acceptance_2026-12-08/`

| File | Purpose |
|---|---|
| `baseline/*.json` | Pre-fix stored API payloads (rankings, status, universe, data status) |
| `after-universe-rankings.json` | Live reconciled payload |
| `after-universe-status.json`, `after-universe.json`, `after-data-status.json` | Live status/coverage/ingestion context |
| `acceptance-summary.json` | Machine-checked assertions and viewport summary |
| `capture-{1440,1280,768,390}.json` | Per-viewport DOM measurements |
| `capture-1440-expanded.json`, `capture-390-expanded*.json` | Open-register measurements |
| `interaction-evidence.json` | Search/filter/pagination/empty evidence |
| `error-state.json`, `error-state.log` | Induced load-error evidence |
| `after-desktop-1440x900-cdp.png` | Final 1440×900 viewport |
| `after-desktop-1440x900-full.png` | Final 1440×900 full page |
| `after-desktop-1440x900-exclusions.png` | Open exclusion register at 1440 (full page) |
| `after-desktop-1440x900-exclusions-viewport.png` | Open register at exact 1440 viewport (companion visible, no hits) |
| `after-desktop-1280x800.png` | Laptop |
| `after-tablet-768x1024.png`, `after-tablet-768x1024-full.png` | Tablet |
| `after-mobile-390x844.png`, `-full.png`, `-exclusions.png`, `-exclusions-full.png` | Phone |
| `capture.mjs`, `interact.mjs`, `error-state.mjs` | Reproducible CDP capture/interaction harnesses |
| `pytest.log`, `mypy.log`, `node-tests.log`, `frontend-build.log`, `api-restart.log` | Command logs |

The initial screenshot was supplied **in the conversation**, not as a workspace file. It is not reproduced here; the baseline API payloads and the pre-fix defect register document the before state. This is the one evidence gap in the package.

## 5. Acceptance statement

- **Page behavior, ranking order, count reconciliation, exclusion semantics, responsive layout and companion non-obstruction: PASS.**
- **20/20 entries in each panel: BLOCKED by the real data limitation above.** Exactly **3 of 20** are available. The remaining 17 slots per panel legitimately have no company with a fresh selected listing; 98 companies are stale and ingestion is off.
- This is a **PARTIAL** acceptance overall, not a claim that the market had 20 eligible companies. The short list is the correct, transparent result of the five-day freshness gate.
- No financial balances, orders, wallets, portfolios or ledgers were touched. No market refresh, morning readiness or trading preparation was run. No commit, push or deploy was made.

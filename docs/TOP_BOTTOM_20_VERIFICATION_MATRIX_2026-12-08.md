# Combined NSE + BSE Top 20 / Bottom 20 — Verification Matrix

**Date:** 8 December 2026
**Branch / HEAD:** `feature/novamarket` / `f742379`
**Live surface:** API `127.0.0.1:8035`, UI `127.0.0.1:5175/#/rankings`
**Overall result:** **PARTIAL — page/reconciliation PASS; 20/20 coverage BLOCKED by stale data. 3/20 verified in each panel.**

Legend: **PASS** = observed in the live API/UI and/or pinned by an automated check; **BLOCKED** = cannot pass without new market data; **LIMIT** = evidence gap, not a code failure.

## 1. Ranking and universe

| ID | Criterion | Method / evidence | Result |
|---|---|---|---|
| R1 | Both lists use one combined NSE+BSE company universe | `combined.considered=101`; NSE 101 + BSE 26 listing observations dedupe to 101 companies (26 dual, 75 NSE-only, 0 BSE-only) | **PASS** |
| R2 | Same metric, period, snapshot and exclusions in both lists | `uni-1-combined`; all selected bars `2026-12-04T03:45:00+00:00`; `snapshot_mixed=false`; same `slot_report` exclusions both sides | **PASS** |
| R3 | Deduplicate companies, preserve listings, keep share classes distinct | 101 company keys; 127 listing observations; ADANIENT carries BSE+NSE; identity source `symbol+name`; duplicate company keys = 0 | **PASS** |
| R4 | Top sorted descending | RELIANCE `+0.5967`, AARTIIND `-23.3452`, ADANIENT `-36.9875`; assertion in `acceptance-summary.json` | **PASS** |
| R5 | Bottom sorted ascending | ADANIENT `-36.9875`, AARTIIND `-23.3452`, RELIANCE `+0.5967`; assertion | **PASS** |
| R6 | Deterministic ties | Shared ranking engine + existing universe tests; no ties in the live three rows | **PASS (no live tie case)** |
| R7 | No duplicate within a panel | Unique company-key assertions for Top and Bottom | **PASS** |
| R8 | No cross-panel duplicate hidden | 3 companies overlap because fewer than 40 were eligible; page explicitly labels "Top and Bottom overlap: 3"; each panel remains internally unique | **PASS with disclosed overlap** |
| R9 | Exclude stale/missing/invalid data | 98 companies excluded as `STALE_DATA`; only bars inside the 5-day gate selected; no stale row in Top/Bottom | **PASS** |
| R10 | Show actual count, never pad | Both panels render 3 rows and "Showing 3 of 20 ranked entries. 17 of 20 slots had no eligible company" | **PASS** |
| R11 | 20 entries in each panel | Real availability is 3 eligible companies / 17 unavailable slots; ingestion off and 98 stale bars | **BLOCKED** |

## 2. Count reconciliation

| ID | Criterion | Method / evidence | Result |
|---|---|---|---|
| C1 | Company total reconciles | `101 = 3 eligible + 98 excluded` | **PASS** |
| C2 | Listing total reconciles | `127 = 4 eligible listings + 123 excluded listing observations` | **PASS** |
| C3 | Slot report uses company count | `slot_report.top.excluded=98`, `exclusion_counts={STALE_DATA:98}`; `excluded_listings=123` | **PASS** |
| C4 | Exclusion audit remains listing-level | `combined.excluded` length 123; company rows' listing arrays sum to 123 | **PASS** |
| C5 | Company register unique | 98 `excluded_companies`; 98 unique `company_key` values | **PASS** |
| C6 | Older stored run projected correctly | Live API still reports old `run_id`/`generated_at`, but returns reconciled 98/123 after restart | **PASS** |
| C7 | Both panels use same exclusion contract | Identical company/listing counts and reason counts in Top and Bottom slot reports | **PASS** |

## 3. Exclusion register UI

| ID | Criterion | Method / evidence | Result |
|---|---|---|---|
| E1 | Compact by default | Native `<details>` collapsed; page height 2,212 at 1440 vs 3,005 open; 3,703 at 390 vs 5,095 open | **PASS** |
| E2 | Search | Search `360` → 1 row, `Showing 1–1 of 1`, 360 ONE WAM LIMITED | **PASS** |
| E3 | Exchange filter | BSE → 25 matching, page 1/3 | **PASS** |
| E4 | Coverage filter | DUAL → 25 matching, page 1/3 | **PASS** |
| E5 | Reason filter | STALE_DATA → 98 matching, page 1/10 | **PASS** |
| E6 | Pagination | Next → `Showing 11–20 of 98`, page 2/10 | **PASS** |
| E7 | Empty result state | Search `zzzz` → 0 rows, "No exclusion matches these filters" | **PASS** |
| E8 | Reason detail accessible | Desktop reason list; mobile inline detail under reason; both have company/listing badges | **PASS** |
| E9 | All rows reachable | 98 rows across 10 pages; no truncation/padding | **PASS** |
| E10 | Filters reset page 0 | Search/filter handlers reset current page; interaction showed 1 row/page 1 | **PASS** |

## 4. States

| ID | Criterion | Method / evidence | Result |
|---|---|---|---|
| S1 | Loading | Shared `LoadingBlock` while ranking is read; initial render path includes it | **PASS (code path)** |
| S2 | Empty list | `RankingList` empty state with slot reason ("Run a combined ranking refresh") | **PASS (code path)** |
| S3 | Shortfall | "Showing 3 of 20 ... 17 of 20 slots had no eligible company" | **PASS** |
| S4 | Stale/partial data | "Partial universe coverage" and "Daily-bar feed stopped" banners; snapshot 4 days old | **PASS** |
| S5 | Error | Induced Fetch failure: `Could not load this surface`, backend message, Retry; `recovered=true` after unblocked reload | **PASS** |
| S6 | Error page does not claim a ranked result | `error-state.json` diagnostics: 0 eligible, snapshot "not ranked", no Top/Bottom rows; error block is explicit | **PASS** |

## 5. Responsive layout and companion

| ID | Viewport | Width overflow | Page height | Table widths | Companion | Result |
|---|---:|---:|---:|---|---|---|
| V1 | 1440×900 | `scrollWidth=clientWidth=1431` (inner 1440) | 2,212 | coverage 1095/1095 | 120 px visible; 0 hits | **PASS** |
| V2 | 1280×800 | `scrollWidth=clientWidth=1271` (inner 1280) | 2,313 | coverage 957/957 | 100 px visible; 0 hits | **PASS** |
| V3 | 768×1024 | `scrollWidth=clientWidth=759` (inner 768) | 2,821 | coverage 703/703 | 100 px visible; 0 hits | **PASS** |
| V4 | 390×844 | `scrollWidth=clientWidth=390` | 3,703 | coverage 358/358 | 78 px hidden/blocked; 0 visible hits | **PASS (auto-hidden)** |
| V5 | 390 open register | `scrollWidth=390` | 5,095 | exclusion 336/336 | 78 px hidden/blocked; 0 visible hits | **PASS (auto-hidden)** |
| V6 | Companion scroll/reflow | n/a | n/a | Manual position preserved when clear; moves off table; large table blocked | `presence-regression.test.ts` + 150 Node tests | **PASS** |
| V7 | No page-level horizontal scroll | All captures `scrollWidth == clientWidth` | n/a | n/a | Table widths above | **PASS** |
| V8 | All columns accessible on phone | `scrollWidth=390` | n/a | Coverage 358/358; exclusion 336/336 | 3 visible columns + inline detail | **PASS** |

## 6. Automated and live checks

| ID | Check | Result |
|---|---|---|
| T1 | `pytest tests/test_novamarket_universe.py tests/test_novamarket_workbench_ui.py -q` | **84 passed in 3.53s** |
| T2 | `mypy ranking.py service.py` | **Success: no issues found in 2 source files** |
| T3 | `node --test tests/*.test.ts` (web) | **150 passed, 0 failed** |
| T4 | `npm run build` | **passed** |
| T5 | Live API assertions (`acceptance-summary.json`) | All ranking/reconciliation/snapshot/UI/viewport assertions passed |
| T6 | CDP interaction (`interaction-evidence.json`) | Search/filter/pagination/empty all matched expected counts |
| T7 | CDP error injection (`error-state.json`) | Error block rendered and recovered |
| T8 | Full app suite | **Not run** for this pass; focused suites above were used (repository suite is large and unrelated finance/market areas were out of scope). |

## 7. Acceptance verdict

**PARTIAL.**

- **PASS:** shared universe, ranking order, internal uniqueness, snapshot identity, company/listing reconciliation, company-level exclusion register, search/filter/pagination, empty/error/loading/stale states, responsive layout at 1440/1280/768/390, companion non-obstruction, no page overflow.
- **BLOCKED:** 20 entries per panel. Exactly **3 of 20** are available because 98 companies have only `2026-12-02` bars (6 days old) outside the 5-day gate; only 3 companies have `2026-12-04` bars; ingestion is configured off. The remaining 17 slots per panel are legitimately unavailable. No fallback to stale rows, no padding, no fabricated entries.
- **LIMIT:** the initial user-supplied screenshot was a conversation attachment, not a workspace file; baseline API payloads are the retained before-state evidence.

Evidence directory: `tmp/top_bottom_20_complete_acceptance_2026-12-08/`. Primary narrative: `TOP_BOTTOM_20_COMPLETE_REMEDIATION_AND_ACCEPTANCE_2026-12-08.md`. Defects: `TOP_BOTTOM_20_DEFECT_REGISTER_2026-12-08.md`.

## 8. Addendum — 2026-12-09 authorized live ingestion

**Combined ranking result: PASS. Overall process: PARTIAL.**

| ID | Criterion | Result | Evidence |
|---|---|---|---|
| R11 | 20 entries in each combined panel | **PASS** | 20 Top / 20 Bottom; 101 eligible companies; 0 overlap; no placeholders. |
| R12 | Same snapshot and metric | **PASS** | All selected rows `2026-12-09T03:45:00+00:00`; `snapshot_mixed=false`; `uni-1-combined`. |
| R13 | Company/listing reconciliation | **PASS** | 102 considered = 101 eligible + 1 excluded fixture; 128 listing observations = 127 eligible + 1 excluded; 26 dual-listed. |
| R14 | No duplicate within a panel | **PASS** | 20 unique company keys and instrument IDs per panel. |
| R15 | Cross-panel overlap disclosed | **PASS** | 0 overlap; API and UI report 0. |
| R16 | Stale gate preserved | **PASS** | Fixture `XNSE:ACCEPT` remains `STALE_DATA`; no stale promotion. |
| R17 | Per-exchange panels | **LIMIT** | NSE Bottom 17/20 and BSE Top/Bottom 15/4 due to the 20-point magnitude threshold; combined panels are 20/20. |
| R18 | UI/API last-cycle wording | **FIXED (MD-08)** | The banner now shows the full 151-instrument cycle and shows the later fixture skip as the latest operation. |

Evidence: `tmp/authorized_live_ingestion_2026-12-09/`; report: `AUTHORIZED_LIVE_MARKET_DATA_INGESTION_2026-12-09.md`.

## 9. Addendum — MD-08 remediation (2026-12-09)

| ID | Criterion | Result | Evidence |
|---|---|---|---|
| R19 | Full-cycle banner survives a later fixture-only skip | **PASS** | `last_full_cycle` shows 151 requested / 149 succeeded / 2 skipped / 282 provider attempts / 719 bars; `last_operation` shows the fixture skip separately. |
| R20 | Full-cycle banner survives a later session-UI refresh | **PASS** | Isolated test covers a full cycle followed by a one-instrument `session_ui` operation; full coverage remains. |
| R21 | Multiple, failed and interrupted full cycles are distinct | **PASS** | Focused tests cover latest-full selection, failure preserving `last_full_success`, and interrupted recording. |
| R22 | Live Rankings uses persisted full-cycle data | **PASS** | API/UI at 1440×900 and 390×844; no page overflow; no frontend constants. |

**Remediation verdict: PASS WITH LIMITATIONS.** The limitation is the pre-existing external portfolio creation recorded in the main database at 15:43Z, outside this remediation.

Report: `MD08_CYCLE_ACCOUNTING_AND_PM_SCHEDULER_REMEDIATION_2026-12-09.md`.

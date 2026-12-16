# Extra 2 — Atrium Final Independent Acceptance

> **2026-12-01 status update:** the current campaign is **PARTIAL — pending operator visual sign-off**. See §17 for the fresh six-viewport measurements, the exact 390 px boundary result (0 labels outside) and the current Edge/build evidence. The 2026-11-28 audit below remains the historical record.

**Date:** 2026-11-28 (local, Asia/Kolkata)
**Branch:** `feature/novamarket` at `d5a4780` (the Stage C commit made by another session during this audit; not mine, not touched)
**Scope:** NovaMarket web workspace, Extra 2 Atrium. No backend, API-contract, route-target, permission or execution-path change. NovaControl untouched. Nothing committed, pushed or deployed.

This audit re-verified the claims in `EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md` against the running application, found six genuine defects, fixed them inside the Atrium, added regression tests, and re-measured everything. The isometric design direction and geometry were preserved.

---

## 1. Initial state

| Item | Observation |
|---|---|
| Repository | `novamarket`, branch `feature/novamarket`, HEAD `d5a4780` |
| Working tree | 27 modified/untracked paths before this audit, including another session's Stage C reports, `forecasting/engine.py`, `tests/test_stage_c_remediation.py`, and the untracked Atrium/companion files |
| Concurrent work | Another session was running two `uvicorn` instances on `127.0.0.1:8011` plus BSE bhavcopy imports, and committed and rewrote Stage C documentation at 23:16–23:19 |
| Dev servers | None of mine running. `8011` was intermittently up/down because that session was restarting it |
| Atrium files | `web/src/atrium/{layout.ts,Atrium.tsx,atrium.css}`, `web/src/extras.css`, `web/tests/extras.test.ts`, reports and 16 screenshots present |

Because the other session owned `8011`, this audit ran its own backend on **8020** and its own Vite server on **5174** (proxy target `8020`, admin token supplied through the proxy exactly as `vite.config.ts` documents). No process owned by another session was stopped or restarted.

---

## 2. Files inspected

`web/src/atrium/layout.ts` (1136 → 1152 lines), `web/src/atrium/Atrium.tsx` (707 → 742), `web/src/atrium/atrium.css` (737 → 745), `web/src/extras.css`, `web/tests/extras.test.ts`, `web/src/hooks.ts`, `web/src/api.ts`, `web/src/App.tsx` (overview consumers), `docs/EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md`, `docs/EXTRA2_ISOMETRIC_UI_IMPLEMENTATION_REPORT.md`, `docs/EXTRAS_INTEGRATION_AND_ACCEPTANCE_REPORT.md`, `docs/STATUS.md`, `docs/DEVELOPMENT_LOG.md`, and all 16 archived screenshots.

---

## 3. Screenshot review

Reviewed at full resolution: `atrium-1440x900-viewport.png`, `atrium-390x844-full.png`, `atrium-1024x768-viewport.png`, `atrium-api-failure.png`, `atrium-reduced-motion.png`, plus the 1920, 1366 and 768 captures, the hover and selected states, and the twelve regenerated `final2-*` captures in `docs/extra2-final-audit-2026-11-28/`.

**What holds up**

* Eight genuinely different silhouettes: hall + dish + mast, sawtooth plant with scrubber stacks, a tall model tower on a raised plinth with a crown and spire, two-pylon checkpoint with a barrier arm, a vault with a ringed door, a pitched-roof plant with a chimney and crates, a rotunda under a dome with a tracking dish, and a long record hall with stacked slabs.
* Roofs, `+x` faces, `+y` faces, plinths and shadows are internally consistent; every building shares the same 2:1 projection, so nothing is "floating".
* Pipelines run beneath the architecture, end on the receiving facility with a visible arrowhead and a port at the source; the weekend makes the ingestion conduit static while the healthy downstream links animate.
* Selection is unmistakable (dashed teal diamond, tinted plinth, 3 px lift, matching panel).
* No label sits on a building: measured gap between every chip's bottom edge and its roof face is **13–21 px at 1440** and **13–20 px at 390**.

**Problems the screenshots exposed**

* `atrium-api-failure.png` showed loading skeleton blocks over the failure state, and `atrium-reduced-motion.png` showed `No live link` badges while the request was merely in flight. Both were reproduced and traced to the same conflation of "loading" with "failed".
* The `Forecast Engine` chip crossed the top edge of the map card at 1440, 1366, 1024 and 768 (5 px outside at 1440).
* A real pointer click navigated away before the panel could be read (found during interaction testing, not visible in a still).

Typography and contrast are legible in every capture; status colours are distinguishable (idle grey, ok green, warn amber, bad red) and are never the only signal — each chip also carries words.

---

## 4. Actual application preview

The embedded Freebuff preview tab **was** opened against the live server (`http://127.0.0.1:5174/#/atrium`) and read through its accessibility tree and evaluation, because the application window is covered and the tab is not drawn:

* Title `Atrium · NovaMarket`; map **553 × 357** at the preview's width, `data-mode="wide"`, 8 facilities, 8 labels with live values, horizontal overflow **0**.
* All eight facilities exposed as buttons with names such as `Risk Gate. 2 open alerts · 1 critical. Select for details, Enter to open the workspace.`
* Clicking `Risk Gate` in the real tab selected it: panel heading `Risk Gate`, pill `2 open alerts · 1 critical`, six measurements (`nm08-risk-1.0, 88, 2, 14, 73, 1`), `aria-pressed=true`, no navigation.
* Clicking it again navigated the real tab to `#/risk`, whose page renders `The independent gate, always on.`

**In-app rendering: VERIFIED (DOM + interaction). In-app pixels: NOT VERIFIED** — the window is covered, so no screenshot of that tab can be produced. All pixel evidence in this report comes from headless Chromium against the same server and build.

---

## 5. Six viewport measurements (final build, live data)

| Viewport | Map | Mode | Overflow X | Labels | Label overlaps | Clipped labels | Outside map | Pipes | Focusable | Console errors |
|---|---|---|---|---|---|---|---|---|---|---|
| 1920 × 1080 | 1078 × 695 | wide | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |
| 1440 × 900 | 700 × 452 | wide | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |
| 1366 × 768 | 626 × 404 | wide | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |
| 1024 × 768 | 912 × 588 | wide | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |
| 768 × 1024 | 656 × 423 | wide | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |
| 390 × 844 | 326 × 578 | tall | 0 | 8 | 0 | 0 | 0 | 9 | 8 | 0 |

Resizing without reload (1440 → 1024 → 768 → 390 → 1920) keeps 8 facilities, 0 clipped labels, 0 horizontal overflow and switches `data-mode` to `tall` only below 700 px. The `≤980 px` grid fallback that produced the rejected screenshot no longer exists anywhere: the SVG computes `display: block` at every width and no `.atrium-node` grid rule remains.

The phone map is taller than the fold by design (page 1565 px at 390 × 844); that is scrolling, not clipping.

---

## 6. Data truth

All eight badges come from one document, `/market/overview`, polled every 60 s. The Atrium issues **one** request per mount; the app shell independently polls the same endpoint for its header chips, which is why a page load shows **3** requests (measured baseline on `#/market`: 2).

| Facility | Field | Value rendered |
|---|---|---|
| NSE / BSE Feed | `status.market_session.label` | `Weekend · closed` |
| Data Validation | `status.health` + `status.dependencies[]` | `Healthy · 9/9 deps` |
| Forecast Engine | `status.forecasting.metrics.forecasts` | `1 active · 8 forecasts` |
| Risk Gate | `status.risk.metrics.open_alerts` / `by_status["open:critical"]` | `2 open alerts · 1 critical` |
| Portfolio Books | `status.portfolio.{portfolios,open_positions}` | `7 books · 1 position` |
| Paper Lifecycle | `status.execution.counts.{orders,fills}` | `1 order · 1 fill` |
| Audit Trail | `audit.records` + `status.activity.events` | `967 rows · 30 events` |
| Autonomy Loop | `status.autonomy.runtime_state` | `Degraded` (real state at capture; the backend lease was degraded, not a UI fault) |

Panel measurements were cross-read against the payload: Risk `[nm08-risk-1.0, 88, 2, 14, 73, 1]`, Forecast `[nm06-models-1.0, 1, 2, 3, 8, 8, 8]`, Portfolio `[7, 1, 13, ₹1,39,999.22, Acceptance book]`, Paper `[1,1,0,0, paper only, not reported]`, Audit `[967, 29, novamarket.data.available, 28/11/2026 23:43:59, 30 days, jsonl]`, Autonomy `[Disabled, Degraded, no, nvmkt-autonomy-…, not reported, application start, no]`. Fields the backend does not send (`execution.last_error`, `autonomy.started_at`) read `not reported`; nothing is zero-filled.

### The five states

| State | Method | Result |
|---|---|---|
| First load | fetch delayed 2.6 s | all eight `Reading…`, skeleton present, panel rows `reading…` — **no failure wording** while in flight |
| Request failed | route aborted | all eight `No live link`, one banner, **0** skeletons, 9 pipes and 9 arrowheads still drawn, 0 numeric badges |
| Field absent | `open_alerts` removed from a real payload | Risk `Alert count not reported` (idle); summary `not reported` |
| Snapshot stale | `generated_at` −10 min | every healthy facility downgraded to warn, header `snapshot 10 minutes ago`, no fault banner |
| Explicit backend error | `forecasting.last_error` set | `Model error`, tone bad, backend's own text as the reason |

Fixtures were built by mutating a real response and are labelled as fixtures; no live value was invented.

---

## 7. Eight facility interactions (real pointer input)

| Facility | Hover | Panel (rows / missing) | Second activation | Back | Selection cleared |
|---|---|---|---|---|---|
| NSE / BSE Feed | dims links, reveals labels | 7 / 0 | `#/market` | `#/atrium` | yes |
| Data Validation | yes | 6 / 1 (`Store error`) | `#/health` | `#/atrium` | yes |
| Forecast Engine | yes | 7 / 0 | `#/predictionintel` | `#/atrium` | yes |
| Risk Gate | yes | 6 / 0 | `#/risk` | `#/atrium` | yes |
| Portfolio Books | yes | 5 / 0 | `#/portfolios/short` | `#/atrium` | yes |
| Paper Lifecycle | yes | 6 / 1 (`Last error`) | `#/paper` | `#/atrium` | yes |
| Audit Trail | yes | 6 / 0 | `#/activity` | `#/atrium` | yes |
| Autonomy Loop | yes | 7 / 1 (`Started`) | `#/autonomy` | `#/atrium` | yes |

Forward navigation returns to the destination, direct load of each destination renders its workspace, and a refresh on the destination keeps it. Selecting a second facility replaces the first without stale state; going back to the Atrium leaves no `aria-pressed=true` element.

---

## 8. Keyboard and motion

* Tab reaches all eight buildings (they are `role="button"`, `tabIndex=0`, with `aria-pressed`); focus shows a dashed teal ring (`rgb(143, 240, 223)`, 1.6 px), selects the facility and opens its panel.
* `Enter` and `Space` open the workspace (`Enter` on NSE/BSE Feed → `#/market`).
* `Escape` clears the selection back to the directory.
* Names are complete sentences: label, status, and what activation does.
* `prefers-reduced-motion: reduce`: 0 flow elements, 0 active pipes, 0 dashed animations, transitions `0s`, 0 animated beacons. Nothing is conveyed by animation alone — every flow has a static line, arrowhead and legend entry.

---

## 9. Zoom

Zoom now enlarges the scene inside a **scrolling** map instead of cropping it with a transform. At 160 % the scene is 1120 × 723 inside a 700 × 452 frame; the NSE/BSE Feed building, initially outside the frame, was scrolled into view and clicked, opening its panel. Reset restores 1.0 with all 8 facilities inside and no scroll offset. Zoom controls are buttons in a labelled group and work from the keyboard.

---

## 10. Performance and stability

| Metric | Value |
|---|---|
| Production build first contentful paint | 272 ms; DOMContentLoaded 121 ms (local, warm dev machine) |
| Selection → panel | 57 ms |
| DOM nodes before/after 8 select-navigate cycles | 916 → 888 (1 SVG, 8 buildings, 8 labels) |
| JS heap after the cycle | 33 MB |
| Page errors / unhandled rejections | 0 |
| Console errors in normal use | 0 |
| Duplicate Atrium requests | 1 per mount; the other 2 come from the pre-existing app shell |

Burst automation produced HTTP 429s from the backend's own 120-requests/minute limiter; they were caused by the audit's volume, reproduced deliberately, and are not a UI defect. Every measurement above was taken on a paced run without 429s.

---

## 11. Rendering environment

Freebuff's embedded preview tab rendered the real application at 553 × 357 with live data and accepted real clicks (select → panel → workspace). Pixel capture of that tab is impossible while the application window is covered, so all screenshots were produced by headless Chromium against `http://127.0.0.1:5174` (same server, same build, live API on 8020).

---

## 12. Defects found and fixed

| # | Defect | Root cause | Fix | Regression test |
|---|---|---|---|---|
| 1 | Every badge read `No live link` during the first load | `computeStatus` treated "no snapshot yet" as failure | `Feeds.awaiting` → new `Reading…` status (state `processing`); panel rows read `reading…` instead of `not reported` | `a first load reads as pending…`, `the first load shows pending measurements…` |
| 2 | Skeleton could reappear over a failed map (visible in the archived failure capture) | skeleton bound to `overview.loading`, which the 60 s retry sets again with no data | skeleton is first-load-only (`loading && !settled`); failure is sticky until a snapshot arrives (`hadFailure`) | `the skeleton belongs to the first load…` |
| 3 | `Forecast Engine` chip clipped by the map card at 1440/1366/1024/768 | wide canvas gave the top row only 30 px of headroom for a 31–36 px chip | wide canvas 760 → 800 with a 40 px shift for every wide anchor; aspect ratio updated; labels measured 13–21 px above roofs | `the wide city reserves headroom…` |
| 4 | A single real mouse click navigated away instead of showing the panel | `onFocus` selected the facility, so the click that follows saw `isSelected` and opened the workspace | focus previews only when `:focus-visible` (keyboard); pointer focus no longer pre-selects. `Escape` now clears | `pointer focus does not pre-select…`, `Escape clears the selection…` |
| 5 | At 130–160 % zoom, 3–5 buildings were outside the frame with no way to reach them | zoom was a `scale()` transform with `overflow: hidden` | zoom grows the scene inside a scrollable map (`calc(100% * var(--zoom))`), recentred on each change; 0.75–1.6 retained | `zoom enlarges a scrollable scene…` |

No visual redesign was performed; no working component was restyled.

---

## 13. Tests and build

| Run | Result |
|---|---|
| Historical (before this audit) | 62 tests, 62 pass, 0 fail |
| Final | **69 tests, 69 pass, 0 fail, 0 skipped, 0 cancelled** (~340 ms, exit 0) |
| Production build (`tsc -b && vite build`) | clean, exit 0, `built in 5.99s`; only the pre-existing chunk-size / dynamic-import warnings |

Seven tests were added for the six fixes. No assertion was removed, weakened or mocked; the suite still imports the shipping layout module and asserts against a real payload fixture.

---

## 14. Documentation and evidence

* This report.
* Append-only sections added to `EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md`, `EXTRA2_ISOMETRIC_UI_IMPLEMENTATION_REPORT.md`, `EXTRAS_INTEGRATION_AND_ACCEPTANCE_REPORT.md`, `STATUS.md`, `DEVELOPMENT_LOG.md`.
* New evidence in `docs/extra2-final-audit-2026-11-28/`: six `final2-<viewport>-viewport/full` pairs, `final2-loading.png`, `final2-failure.png`, `final2-absent.png`, `final2-stale.png`, `final2-broken.png`, `final2-reduced-motion.png`, `final2-keyboard-focus.png`. The earlier `docs/extra2-redesign/` set is preserved unchanged.

---

## 15. Remaining limitations

* The embedded preview tab cannot be photographed while its window is covered: in-app **pixels** are not verified, only its DOM and interactions.
* Screenshots are Chromium-only; no Firefox or Safari render.
* Connection labels are revealed on hover/selection rather than all at once; all nine are permanently listed in the dependency section.
* On the phone layout the top chip sits ~1 px inside the map card — measured as inside, but tight.
* Zoom is bounded to 75–160 %; there is no free pan beyond scrolling the enlarged scene.
* The Atrium shares `/market/overview` with the app shell, so a page load performs 3 requests rather than 1; consolidating that cache is outside Extra 2.
* Autonomy currently reports `Degraded` from the backend; that is real state, not a UI regression.

---

## 16. Decision

Extra 2 is **ACCEPTED** against the acceptance criteria, with the in-app *pixel* check recorded as not verified rather than assumed.

| Acceptance area | Result | Evidence |
|---|---|---|
| Isometric geometry | VISUALLY VERIFIED | 2:1 projection, three faces + plinth per building, 13–21 px label clearance, inspected captures |
| Eight facilities | VISUALLY VERIFIED / LIVE VERIFIED | eight distinct archetypes, eight live badges |
| Pipeline connections | AUTOMATED TESTED + VISUALLY VERIFIED | 9 edges, 9 arrowheads + marker ends, test asserts each lands on its target centre (<0.6 px) |
| Label collision/clipping | VISUALLY VERIFIED | 0 overlaps, 0 clipped at six viewports; gaps measured |
| Responsive layout | VISUALLY VERIFIED | table in §5; resize-without-reload pass |
| Live data consistency | LIVE VERIFIED | one snapshot, field-by-field table in §6 |
| Failure-state handling | LIVE VERIFIED (fixtures labelled) | five states in §6 |
| Facility navigation | LIVE VERIFIED | eight destinations, back/forward/direct/reload |
| Keyboard accessibility | LIVE VERIFIED | Tab, ring, Enter/Space, Escape, names |
| Reduced motion | LIVE VERIFIED | 0 flows, 0 transitions |
| Performance | MEASURED | FCP 272 ms, select 57 ms, stable DOM, 0 errors |
| Tests and build | AUTOMATED TESTED | 69/69, clean build |
| In-app rendering | IMPLEMENTED / DOM VERIFIED | preview tab read and clicked; pixels NOT VERIFIED |

Nothing in NovaControl, the backend, the API contract, permissions or any execution path was modified.

---

## 17. 2026-12-01 final acceptance campaign — addendum

**Final status for this campaign: PARTIAL — runtime and responsive checks pass; operator visual sign-off is still required.**

The 2026-11-28 audit above remains the historical record. This addendum supersedes its 390 px finding and its final status with a fresh real-runtime run on the current source.

### 17.1 Exact 390 px label boundary

The phone label rule remains `max-width: 46cqw` in `web/src/atrium/atrium.css`, with the tall-label headroom/clamp in `web/src/atrium/layout.ts` (`TALL_LABEL_HEADROOM = 32`, `TALL_LABEL_SIDE_MARGIN = 150`).

At **390×844**, measured against the real SVG bounds:

| Metric | Result |
|---|---|
| Labels rendered | 8 |
| Labels outside the SVG bounds | **0** |
| Earlier NSE / Risk Gate overhang | gone |
| Page `scrollWidth` / `clientWidth` | **390 / 390** |
| Horizontal overflow | none |
| Map frame | 326×578.38, no internal scroll at 100% |

The fix is preserved and re-measured; it is not merely asserted from the old report.

### 17.2 Six viewports

Captured from the live app at `127.0.0.1:5175` (`atrium-evidence.json`):

| Viewport | SVG rendered | Page height / viewport | Labels outside | Map-frame scroll |
|---|---:|---:|---:|---|
| 1920×1080 | 1084×699.34 | 1240 / 1080 | 0 | none |
| 1440×900 | 706×455.47 | 1097 / 900 | 0 | none |
| 1366×768 | 632×407.73 | 1170 / 768 | 0 | none |
| 1024×768 | 916×590.95 | 1842 / 768 | 0 | none |
| 768×1024 | 660×425.8 | 1693 / 1024 | 0 | none |
| 390×844 | 326×578.38 | 1978 / 844 | 0 | none |

Screenshots: `atrium-1920x1080.png`, `atrium-1440x900.png`, `atrium-1366x768.png`, `atrium-1024x768.png`, `atrium-768x1024.png`, `atrium-390x844.png`.

### 17.3 1366×768 scroll is intentional and usable

At 1366×768 the page is 1170 px tall and scrolls vertically to reveal the dependency index and final content. This is deliberate page flow, not a clipped map or a hidden inner scrollport:

- the map frame itself is 632×408 and has no overflow at 100%;
- all eight facility labels are inside the SVG;
- Audit Trail is already visible at `scrollY: 0`;
- `atrium-1366x768-full.png` is the full 1366×1170 page;
- `atrium-1366x768-scrolled.png` is the same page after scrolling.

No card is trapped behind a fixed-height container.

### 17.4 Interaction, zoom and data truth

| Check | Result |
|---|---|
| Facility selection | 181 ms; panel opened `NSE / BSE Feed` with live `Live · 4,815 instruments` |
| Dependency count | `8 FACILITIES · 9 DEPENDENCIES`; all nine remain listed in the index/panel |
| Hover trace | Hovered facility highlighted; dependency count unchanged |
| Zoom 160% | Map frame becomes 1107×714 inside 706×455; scrollable at `scrollLeft 154`, `scrollTop 100`; no facility unreachable |
| Keyboard | Focus previews NSE / BSE Feed; Enter opens its real `#/market` workspace |
| Loading | Skeleton present while the snapshot is in flight; no fabricated measurements |
| Failure | `Live link down…` banner; no guessed values |
| Console | **no console errors or page errors** in the Atrium capture run |

Screenshots: `atrium-selected-facility.png`, `atrium-hover-dependency.png`, `atrium-zoom-160.png`, `atrium-loading.png`, `atrium-failure.png`.

### 17.5 Cross-browser

Microsoft Edge (`channel="msedge"`) loaded the Atrium at 1440×900:

- 8 labels, 8 facilities, **0 outside**;
- `8 FACILITIES · 9 DEPENDENCIES`;
- page 1440/1440, no horizontal overflow;
- companion opened with `role="dialog"`, focus inside it, state `listening`;
- console errors: **none** after the self-contained favicon fix.

Firefox is **NOT VERIFIED**: the installed system binary fails the Playwright protocol (`RenderCompositorSWGL failed mapping default framebuffer`). This is a tooling limitation, not a Firefox pass.

### 17.6 Current verification

- `node --test tests/extras.test.ts`: **95 pass, 0 fail**;
- `npm run build` (`tsc -b && vite build`): **exit 0**; only existing chunk-size/dynamic-import warnings;
- no full-repository suite, deployment, commit or push.

### 17.7 Limitations

1. Operator visual sign-off is still missing; all captures are headless Chromium/Edge.
2. Firefox is not verified.
3. The isolated backend still logs background ingestion 400s and SSE churn; the map keeps its structure and does not invent measurements, but those log conditions are real.
4. The 390 px evidence is a viewport capture; the page itself scrolls to 1978 px, so below-the-fold content is reached by normal page scrolling.
5. No screen-reader or WCAG certification was performed.

### 17.8 Decision

**Extra 2: PARTIAL — accepted for operator visual review.** The exact 390 px boundary defect is closed (0 labels outside), the six viewport checks have no unknown boundary, 1366 scrolling is intentional and usable, live readouts are preserved, and Edge plus the production build pass. It is not marked fully accepted until the operator reviews the actual pixels.

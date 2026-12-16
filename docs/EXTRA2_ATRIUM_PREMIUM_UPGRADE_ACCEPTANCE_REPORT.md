# Extra 2 — Atrium Premium Upgrade Acceptance Report

**Date:** 2026-11-29  
**Worktree:** `novamarket` (`feature/novamarket`, all changes uncommitted)  
**Baseline:** Extra 2 was assessed at **7/10** before this upgrade. The previous independent acceptance (2026-11-28) is preserved at `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md`.  
**Verdict:** **PARTIAL — functionally complete, pending operator visual sign-off.** Provisional score **8.8/10**. Not a 10/10 claim.

## 1. What this upgrade changed

The map is still the same isometric infrastructure model: eight facility archetypes, nine directed pipelines, live `/market/overview` data, and the same route targets. The upgrade changed how that model reads and how much of it a visitor can understand without opening a route.

### Scene

- Raised the isometric unit from `50 / 25` to **`53 / 26.5`**, so the city has more presence at the same canvas size.
- Raised every facility mass: Feed 50, Validation 46, Forecast 108, Risk 40, Portfolio 48, Paper 44, Audit 40, Autonomy 40 (scene units).
- Added a static **façade layer**: floor lines, mullions, window grids, roof edges and service detail. It is geometry, not a measurement source.
- Added a static **site layer**: aprons, pads, perimeter rings, trees, lamps and crates around the buildings.
- Added ground contour lines and a site spine so the plinths sit on a site rather than a flat plate.
- Kept the wide/tall canvases and the `1240 / 800` and `620 / 1100` aspect ratios. The wide headroom is now 44 scene units, with the top-row anchors moved so labels clear the roofs.
- Preserved the 2:1 projection, three visible faces, plinths and connection arrowheads.

### Information panel and header

- The header now shows four **tone cards** (Service, Session, Risk, Paper), each carrying the same measurement and the same live tone as the map.
- The empty panel is no longer a bare facility list. It is a **facility index** with:
  - all eight facilities and their full status text;
  - facility role, status dot and status tone;
  - an index summary of facilities, dependencies, data and control links;
  - a one-line explanation that statuses are read from `/market/overview`.
- The selected panel adds a role, the live status pill, the backend's reason, the full measurement grid, section labels (`Live measurements`, `Dependency flow`) and the real workspace action.
- A short laptop viewport now scrolls the page rather than hiding the last two index cards behind an unmarked internal panel scrollport.

### Dependency labels

The old floating connection chips could sit on top of facility labels when a facility was selected or hovered. They have been removed from the canvas. In their place:

- the **hover trace** is a strip under the map that names both ends of every link touching the hovered facility and the backend label for that link (`Forecast eval`, `Sized intent`, `Decisions`, `Proposals`, …);
- the selected panel keeps its complete `Dependency flow` section with every incoming and outgoing link;
- all nine pipes and all nine arrowheads remain visible on the map.

This keeps the dependency names available without allowing a chip to cover a facility name.

### State fixes made while checking the upgrade

- A first load now says **`reading…`** in the header cards, not “no live link”. That distinction is covered by the pending branch of `sceneSummary`.
- A snapshot older than five minutes now flags the header sync indicator (`data-warn="true"`) as well as downgrading healthy facility dots to `warn`; the age remains the primary wording (`snapshot 12 minutes ago`).
- The failure banner's transport detail wraps instead of being clipped at the card edge.

## 2. Deliberate non-changes

- No backend, API contract, schema, permission, trading, risk, execution or portfolio code changed.
- No second `/market/overview` poll was added. The Atrium consumes the shell's shared overview; Extra 1 removed the duplicate poll.
- No order, broker, approval or execution endpoint is called by the Atrium.
- No financial value is computed, defaulted or inferred in the browser. A missing field is written as `not reported` / `unknown`.
- No third-party artwork, icon set or font was added; the façades, site props, character and all map art are local SVG/CSS.
- The original 16 screenshots in `docs/extra2-redesign/` and the existing audit captures in `docs/extra2-final-audit-2026-11-28/` were not overwritten. New evidence is in `docs/extra2-upgrade-2026-11-29/`.

## 3. Six viewport checks

All measurements are from a live Vite page (`127.0.0.1:5174`) against the isolated API (`127.0.0.1:8020`). Each viewport was a fresh page load.

| Viewport | Map | Panel | Grid | Horizontal overflow | Labels | Arrowheads | Console errors |
|---|---:|---:|---|---:|---:|---:|---:|
| 1920 × 1080 | 1084 × 699 | 332 × 665 | two columns | 0 | 8 | 9 | 0 |
| 1440 × 900 | 706 × 455 | 332 × 665 | two columns | 0 | 8 | 9 | 0 |
| 1366 × 768 | 632 × 408 | 332 × 665 | two columns, page scrolls | 0 | 8 | 9 | 0 |
| 1024 × 768 | 916 × 591 | 938 × 632 | one column | 0 | 8 | 9 | 0 |
| 768 × 1024 | 660 × 426 | 682 × 632 | one column | 0 | 8 | 9 | 0 |
| 390 × 844 | 326 × 578 | 336 × 684 | one column | 0 | 8 | 9 | 0 |

At five viewports every label bounding box is inside the SVG canvas. At 390 × 844 two label boxes extend **at most about 2 px** beyond the SVG canvas boundary by DOM measurement; no text was clipped in the capture and the page has no horizontal overflow. That is recorded as a minor visual gap, not hidden as a pass.

The 1366 × 768 page is 1096 px tall: the panel is 665 px and the index is complete, but the page scrolls to the dependency section. It no longer has a hidden internal panel scroll area. At 1024 and below the page is intentionally a single column.

Screenshots: `viewport-*.png` and `full-*.png` for all six sizes.

## 4. Eight facilities and their declared routes

Every interaction below was performed against the live page: one pointer click selects the facility, the panel renders, and its **Open workspace** button navigates to the declared target.

| Facility | Panel exposure | Route actually reached |
|---|---|---:|
| NSE / BSE Feed | role, full status, six measurements, dependency flow | `#/market` |
| Data Validation | role, full status, measurements, dependency flow | `#/health` |
| Forecast Engine | role, full status, measurements, dependency flow | `#/predictionintel` |
| Risk Gate | role, full status, six measurements, dependency flow | `#/risk` |
| Portfolio Books | role, full status, measurements, dependency flow | `#/portfolios/short` |
| Paper Lifecycle | role, full status, measurements, dependency flow | `#/paper` |
| Audit Trail | role, full status, measurements, dependency flow | `#/activity` |
| Autonomy Loop | role, full status, measurements, dependency flow | `#/autonomy` |

All eight expected/actual hashes match. The map still exposes exactly **8 facilities**, **9 dependencies**, **8 labels**, **9 arrowheads**, and **8 focusable facility buttons**.

The hover trace was also read for every facility. It named both ends of all links for Feed, Validation, Forecast, Risk, Portfolio, Paper, Audit and Autonomy (for example, Risk showed four links: Forecast eval → Risk Gate, Risk Gate → Portfolio Books, Risk Gate → Audit Trail, Autonomy Loop → Risk Gate).

## 5. Keyboard, focus and reduced motion

- A real `Tab` walk reached all **8** facility buttons in source order. Their accessible names include the live status and the activation instruction.
- `Enter` on Risk Gate reached `#/risk`.
- `Space` on Risk Gate also reached `#/risk`.
- `Escape` after selecting Risk Gate returned the panel to the index (`Read the system, not a summary`, `aria-pressed` count 0, 8 cards).
- Under `prefers-reduced-motion: reduce`, the selected diamond and the beacon computed `animation-name: none` and `animation-duration: 0s`; the loaded page had no skeleton. Static lines, arrowheads and words continue to carry the meaning.
- In-app map zoom reaches 160%. The scene measured **1130 × 729** inside a **706 × 455** frame and the map scrolls (`scrollWidth 1130 > clientWidth 706`); the hint says to scroll or drag, and reset returns to 100%. This run measured the overflow and reset; it did not repeat a facility click at 160% (the earlier acceptance and the automated scrollability test cover that path).

## 6. Five data states

All fixture states were produced by intercepting the real `/market/overview` response; no backend value was invented. Live data came from the running API.

| State | Observed result | Evidence |
|---|---|---|
| Live | Eight real statuses; Risk `2 open alerts · 1 critical`; Portfolio `7 books · 1 position`; Paper `1 order · 1 fill`; Audit rows/events live | `01`, all viewport captures |
| First load / pending | Every header summary reads `reading…`; every facility reads `Reading…`; one skeleton; sync reads `reading snapshot…`; no failure wording | `05-atrium-loading-1440x900.png` |
| Request failure | One banner, all eight `No live link`, 0 numeric measurements, map and all nine arrowheads retained, skeleton absent, banner detail wraps | `06-atrium-failure-1440x900.png` |
| Stale snapshot | Header `snapshot 12 minutes ago` with `data-warn="true"`; healthy facilities downgraded to `warn` with the age in their reason; no outage banner (the snapshot is old, not absent) | `07-atrium-stale-1440x900.png` |
| Absent fields | `Session not reported`, `Health not reported`, `No model status`, `Alert count not reported`, `Book count not reported`, `No paper activity reported`, `Trail count not reported`, `Unknown`; summary values `not reported`; no fault banner | `08-atrium-absent-fields-1440x900.png` |

No state shows a zero, a healthy badge or a success claim when the field is absent. The stale state is intentionally a freshness warning, not a pretend outage.

## 7. Evidence actually collected

- **85 tests pass, 0 fail, 0 skipped, 0 cancelled** (`node --test tests/extras.test.ts`), including the 69 pre-existing Extra tests, the Extra 1 tests, and five new Atrium regression checks for:
  1. façade/site layers being decorative and measurement-free;
  2. the hover trace naming both ends of real dependencies;
  3. the facility index and selected panel sharing one live status source;
  4. every dependency retaining an explicit arrowhead;
  5. the short-laptop page-scroll behavior.
- **TypeScript:** `npx tsc -b` exit 0.
- **Production build:** `npm run build` exit 0; only the existing chunk-size and dynamic-import warnings.
- **Six viewports:** 0 horizontal overflow at every size; 8 labels, 9 arrowheads, 0 console errors; 24 screenshots plus machine-readable JSON in `docs/extra2-upgrade-2026-11-29/`.
- **Routes:** all eight actual hashes equal the declared targets.
- **Keyboard:** eight Tab-reachable facilities; Enter and Space both reach `#/risk`; Escape clears selection.
- **Reduced motion:** computed `none / 0s`.
- **Zoom:** 160% scrollable scene and reset measured.

Raw evidence:

- `docs/extra2-upgrade-2026-11-29/playwright-atrium.json`
- `docs/extra2-upgrade-2026-11-29/playwright-data-states.json`
- `docs/extra2-upgrade-2026-11-29/playwright-keyboard.json`

## 8. Scorecard and why this is not 10/10

| Area | Score | Basis |
|---|---:|---|
| Distinctive visual identity | 9.0 | Eight bespoke silhouettes, façades, sites, contours, coordinated diorama treatment; still an SVG/CSS product, not a rendered 3D scene |
| Information architecture | 9.0 | Index exposes all eight systems; selected panel separates measurements from dependency flow; hover trace removes label collisions |
| Data truth | 9.5 | One overview, explicit `not reported`/`unknown`, age warning, no invented metrics, live fixtures labelled |
| Interactions and routes | 9.2 | All eight pointer routes verified; Enter/Space/Escape verified; hover trace for all eight |
| Responsive behavior | 8.3 | Six viewports with no horizontal overflow; 1366 page scroll and two ~2 px label bounds at 390 keep it under perfect |
| Accessibility / motion | 8.8 | Named focusable buttons, keyboard activation, Escape, reduced motion; no independent screen-reader pass |
| Verification evidence | 8.0 | 85 tests, build, live route/state checks; no operator review, Chromium only, no in-app pixel review |

**Provisional score: 8.8/10.** A 10/10 would require operator visual review, a clean 390 px label bound, and acceptance at the operator's own display/zoom settings.

## 9. Remaining limitations

1. **No operator visual sign-off.** All new pixels are from headless Chromium against the live local stack; the operator has not reviewed them in their own window.
2. **390 px label edge.** Two label boxes extend up to about 2 px beyond the SVG canvas boundary by DOM measurement, although no text is visibly clipped and there is no page overflow.
3. **Short-laptop scroll.** At 1366 × 768 the complete index and dependency region need normal page scrolling; the upgrade deliberately removed the hidden inner panel scroll instead of shrinking the cards.
4. **Zoom is in-app scroll zoom.** At 160% the scene is intentionally larger than its frame; reaching off-screen buildings requires scrolling the map.
5. **Browser coverage.** Chromium only; Firefox and Safari were not rendered.
6. **No production deployment or commit.** This is a local acceptance run on the isolated 5174/8020 stack; nothing was pushed or deployed.
7. **At 1024 × 768 and below the Atrium is one column**, so the map and panel are stacked and the panel is below the fold. That is the designed responsive layout, not a truncated panel.

## 10. Acceptance statement

Extra 2 preserves the eight archetypes, nine pipelines, arrowhead destinations, live overview, eight routes, six viewport contract, keyboard/reduced-motion/zoom behavior, five data states, and all existing tests, while materially improving the scene and information panel. It is **functionally complete for operator review**, but it is **not a 10/10 or fully visually certified result**. Treat it as **PARTIAL / 8.8 of 10 provisional** until the operator has reviewed the live page at their own display settings.

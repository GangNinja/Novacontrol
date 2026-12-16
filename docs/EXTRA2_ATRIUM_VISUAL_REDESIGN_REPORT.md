# Extra 2 — Atrium Visual Redesign

**Status:** implemented, built, measured in a real browser at six viewports, 62/62 tests passing.
**Scope:** NovaMarket web workspace only (`novamarket/web`). No backend change, no new dependency, no NovaControl file touched.

---

## 1. Why the previous version was rejected

The rejected screenshot showed eight rectangular buttons in a grid, each stamped `status unavailable`. Both symptoms had a concrete cause in the code, not just a styling gap:

| Symptom | Cause |
|---|---|
| Eight rectangular buttons instead of a map | `extras.css` had a `@media (max-width: 980px)` rule that did `display: none` on the SVG and re-laid the eight nodes as `grid-template-columns: repeat(auto-fit, minmax(150px, 1fr))`. Any viewport under 980 px — including a narrow desktop window or the app's embedded preview — therefore rendered the *fallback*, never the map. |
| `status unavailable` on every facility | The badges were derived from four separate endpoints (`/market/overview`, `/forecasts/status`, `/autonomy/status`, `/risk/alerts`). Whenever the page was served without a working API link (no token, backend not started), every one of those failed and the generic string was printed eight times. There was no distinction between "request failed", "field absent", "exchange closed" and "idle". |
| Flat plates, no depth | The "isometric" layer was two flat diamonds per facility (`platePoints`) with an HTML button on top. There was no box geometry, no faces, no massing, so nothing could look like a building. |

The redesign removes the grid fallback entirely and rebuilds the layer as geometry.

---

## 2. New architecture

```
src/atrium/
  layout.ts      model + geometry + status mappings (import-free, node-testable)
  Atrium.tsx     page, map, building massing, detail panel
  atrium.css     the whole visual system for this page
```

### 2.1 Geometry (`layout.ts`)

* **True 2:1 isometric projection.** `project(x, y, z) → ((x − y)·46, (x + y)·23 − z)`. A grid point raised by 10 units moves 10 px up the screen and nowhere else.
* **Real boxes.** Each facility is placed by a *designed screen anchor*, inverted to grid space, then extruded into a box with three explicit quads: roof (lightest), `+x` face (mid), `+y` face (darkest) — plus a plinth with its own three quads.
* **Two designed layouts** (`buildScene("wide")`, `buildScene("tall")`): 1240×760 desktop serpents across two rows; 620×1100 portrait stacks two columns for phones. Both are asserted for: every bbox inside the canvas, no two bboxes overlapping, every label placement on-canvas.
* **Massing per archetype** (`screenBox` + the `<Mass>` component): the boxes are the building, not a decal on a slab —
  * **NSE/BSE Feed** — low hall, signals cabin, short mast, dish
  * **Data Validation** — sawtooth roof, two scrubber stacks, outfeed line
  * **Forecast Engine** — tall shaft on a raised plinth, crown volume, spire beacon, model bays
  * **Risk Gate** — checkpoint: two pylons, lintel, barrier arm (no solid slab at all)
  * **Portfolio Books** — heavy low vault, roof deck, ringed door with a handle
  * **Paper Lifecycle** — pitched-roof plant, chimney, outbound crates
  * **Autonomy Loop** — rotunda under a dome on a ring deck, tracking dish
  * **Audit Trail** — long record hall, stacked slabs, fins
* **Pipelines** are elbows with a rounded shoulder, drawn *under* the buildings, ending exactly on the receiving facility's base centre with an arrowhead, a port flange at the source and a flowing dash only while the source is really working (`edgeIsActive`).
* **Connection labels** are placed by `placeEdgeLabels`, which walks candidate points on each run and skips any box that would overlap a building or another label; labels that fit nowhere are omitted rather than drawn on architecture. At rest the labels are contextual (revealed for the facility in focus); all nine relationships are always named in the dependency section.

### 2.2 Interaction (`Atrium.tsx`)

* Buildings are SVG groups with `role="button"`, `tabIndex={0}`, `aria-pressed`, a spoken label and Enter/Space activation; `:focus-visible` draws a dashed focus ring on the hit area.
* Hover lifts the building, brightens it, dims unrelated pipelines and reveals the connections' labels.
* First activation selects the facility (panel + selection diamond + plinth emphasis); activating the selected facility — or pressing Enter — opens its real workspace through the app's own `navigate()`.
* Detail panel: role, name, status, description, why the badge says that, warnings, live measurements, incoming/outgoing dependencies, snapshot time and **Open workspace**. Mobile stacks it below the map.
* Zoom 75–160 % and reset; `prefers-reduced-motion` removes every flow, beacon, orbit and transition.

### 2.3 Status model

One request (`/market/overview`, 60 s poll) feeds all eight facilities, so every badge quotes the same snapshot. Five failure kinds stay distinct:

| Situation | Badge | Tone / state |
|---|---|---|
| Request failed | `No live link` (once, plus one page banner) | idle / unavailable |
| Field absent | names the missing measurement (`Alert count not reported`) | idle / unavailable |
| Snapshot older than 5 min | previous text, downgraded | warn / degraded |
| Exchange closed | `Weekend · closed` | idle / closed |
| Explicitly broken | `Model error`, `Gate error`, `Loop error` + the backend's text | bad / error |

### 2.4 Actual API mappings (verified against the live payload)

| Facility | Fields read from `/market/overview` | Live badge at verification |
|---|---|---|
| NSE/BSE Feed | `status.market_session.{state,label,refresh.live,next_open}`, `status.market_data.store.{instruments,observations,bars}` | `Weekend · closed` |
| Data Validation | `status.health.{state,reasons}`, `status.dependencies[].available`, `status.market_data.store.ok`, `status.statistics.persist_failures` | `Healthy · 9/9 deps` |
| Forecast Engine | `status.forecasting.{models.active,models.validated,metrics.forecasts,metrics.pending,model_catalog_version,last_error}` | `1 active · 8 forecasts` |
| Risk Gate | `status.risk.metrics.{open_alerts,decisions,by_outcome.*,alerts_by_status}`, `policy_version` | `2 open alerts · 1 critical` |
| Portfolio Books | `status.portfolio.{portfolios,open_positions,valuations}`, `summary.portfolio_value_inr`, `portfolios.rows[]` | `7 books · 1 position` |
| Paper Lifecycle | `status.execution.{counts.orders,counts.fills,counts.inflight_pending,paper_only,last_error}` | `1 order · 1 fill` |
| Autonomy Loop | `status.autonomy.{mode,runtime_state,active_cycle,lease.valid,owner_id,operator_authorized,last_reason}` | `Running · lease held` |
| Audit Trail | `audit.records`, `status.activity.{events,last_event}`, `status.runtime.last_tick` | `981 rows · 47 events` |

Missing example: a payload without `status.risk.metrics.open_alerts` yields `Alert count not reported` and an `Open alerts → not reported` row — never `0`.

---

## 3. Files

| File | Change |
|---|---|
| `web/src/atrium/layout.ts` | rewritten — projection, 8 facilities, 9 edges, scene builder, edge-label placement, box helper, status/metrics/dependency/warning model, flow activity, summary |
| `web/src/atrium/Atrium.tsx` | rewritten — page shell, `IsoMap`, `Mass`, per-kind `Detail`, panel, dependency section |
| `web/src/atrium/atrium.css` | new — the page's visual system (buildings, pipelines, labels, panel, states, responsive, reduced motion) |
| `web/src/extras.css` | removed the superseded `.atrium-*` block (547 → 380 lines); the grid fallback is gone |
| `web/tests/extras.test.ts` | Atrium section rewritten and extended: **40 → 62 tests** |
| `web/docs/extra2-redesign/*.png` | 16 screenshots used for the inspection below |

No dependency was added; no backend, API contract, navigation target, permission or execution path was changed.

---

## 4. Verification actually run

```
node --test tests/extras.test.ts   →  tests 62 | pass 62 | fail 0
npm run build (tsc -b && vite)     →  clean
```

Live stack: backend on `127.0.0.1:8011` (admin token via `.runtime/admin-token`), Vite on `127.0.0.1:5173`, page rendered in headless Chromium (Python Playwright, `chromium-1248`). The Freebuff preview pane could not be drawn because its window was covered, so screenshots were taken by headless Chromium against the same live server — that is still the real page, with the real API.

### 4.1 Viewports (measured, not inspected by CSS)

| Viewport | Map box | Horizontal overflow | Label overlaps | Clipped labels | Facilities | Console errors |
|---|---|---|---|---|---|---|
| 1920 × 1080 | 1078 × 661 | 0 | 0 | 0 | 8 | 0 |
| 1440 × 900 | 700 × 429 | 0 | 0 | 0 | 8 | 0 |
| 1366 × 768 | 626 × 384 | 0 | 0 | 0 | 8 | 0 |
| 1024 × 768 | 912 × 559 | 0 | 0 | 0 | 8 | 0 |
| 768 × 1024 | 656 × 402 | 0 | 0 | 0 | 8 | 0 |
| 390 × 844 | 326 × 578 | 0 | 0 | 0 | 8 | 0 |

Screenshots inspected: all six full-page and viewport captures, plus hover, selected, reduced-motion and API-failure renders (`docs/extra2-redesign/`).

### 4.2 Interaction and states

| Check | Measured result |
|---|---|
| Hover a facility | 1 building raised, 5 unrelated pipelines dimmed, 4 related highlighted |
| Select (Risk Gate) | panel = "Risk Gate", 6 real measurement rows, 0 missing, selection diamond drawn |
| Activate the selected facility | `#/risk` |
| Keyboard: focus 5th facility | panel = "Portfolio Books" |
| Keyboard: Enter | `#/portfolios/short` |
| `prefers-reduced-motion: reduce` | 0 animated flows, 0 transitioning facilities |
| API aborted | all 8 buildings still drawn, all badges `No live link`, one banner, 0 overlaps |
| Loading | skeleton shown only before the first snapshot (`skeletons: 0` once data arrives) |

---

## 5. Defects found during this redesign and fixed

1. The ≤980 px grid fallback (the actual reason the map was never seen as a map) — deleted.
2. Facilities piled into a vertical stack because the whole city shared one grid diagonal — replaced by designed screen anchors with inverse projection.
3. Audit Trail's label overflowed the canvas at 1440 — labels now clamp to the map box and grow away from the edge (`labelAlign`).
4. Connection labels printed on top of buildings and on each other — collision-checked placement, then contextual reveal.
5. Buildings were one identical slab with small decals — replaced by per-archetype massing (pylons, stacks, crown, dome, pitched roof, record slabs, cabins, crates).
6. Protruding details collided with labels — every protrusion capped below the 30 px label clearance.
7. The vault door read as a plus sign at small sizes — single handle instead of four spokes.
8. Selection was nearly invisible — dashed diamond at 0.85 alpha, plinth tint, 3 px lift.
9. The phone layout left ~150 px of dead canvas — portrait canvas retuned to 620×1100.
10. A 1024 px tablet got a 1736 px tall map (two screens of scrolling) — the portrait scene now only applies below 700 px; tablets keep the wide city at 559 px.

---

## 6. Acceptance

| Requirement | Result | Evidence |
|---|---|---|
| Genuine isometric design | **PASS** | Boxes with roof / `+x` / `+y` faces, plinths, shadows, two elevation levels; tested per building |
| Eight visually distinct facilities | **PASS** | 8 unique archetypes, roles and accents; distinct silhouettes inspected in screenshots |
| Correct spatial layout | **PASS** | No overlap, nothing outside the canvas, both layouts asserted |
| Labelled directional dependencies | **PASS** | 9 labelled edges, arrowheads at the receiving building, legend; labels collision-checked, contextual on the map, always listed below |
| Real backend status mappings | **PASS** | Field table above, asserted against a fixture copied from the live payload |
| No fabricated metrics | **PASS** | Missing field → `not reported`; failed request → `No live link`; tests forbid digits in a failed badge |
| Functional facility navigation | **PASS** | Second activation / Enter → `#/risk`, `#/portfolios/short` on the live app |
| Facility information panel | **PASS** | 6 real measurements, reason, warnings, incoming/outgoing, snapshot time, Open workspace |
| Responsive desktop/tablet/mobile | **PASS** | Measured at six viewports, 0 overflow, 0 overlaps, 0 clipping |
| Reduced-motion support | **PASS** | 0 flows and 0 transitions under `prefers-reduced-motion` |
| Loading/error/empty treatments | **PASS** | Skeleton, single banner, structure retained, neutral badges |
| Keyboard accessibility | **PASS** | Focusable groups, Enter/Space, focus-visible ring, `aria-pressed`, spoken labels |
| Existing functionality preserved | **PASS** | Same route targets, same `/market/overview` contract, same auth, no backend edit |
| Tests and build | **PASS** | 62/62 tests, clean `tsc -b && vite build` |
| Actual screenshot inspection | **PASS** | 16 renders inspected; defects 3–10 above were only visible in them |

---

## 7. Remaining limitations

* Visual quality is self-assessed (8–9/10). No independent reviewer has scored it.
* Screenshots are headless Chromium only; no Safari/Firefox render was taken, and the in-app preview pane could not draw because its window was covered.
* Connections are labelled on focus/selection on the map rather than all at once; the dependency section lists all nine permanently.
* Zoom and reset exist; there is no pan/drag.
* Architectural details are drawn from NovaMarket's own tokens — no third-party illustration is bundled, so there is no attribution obligation and no new supply chain.
* The phone map is taller than the fold (page height 1565 px at 390 × 844); that is intentional for legibility, not clipping.


## 2026-11-28 — Final independent acceptance (Extra 2)

Re-verified against a live stack (own backend 8020, Vite 5174) and the real embedded preview tab. Six defects were found and fixed: loading shown as failure, a skeleton that could return over a failed map, the Forecast chip clipped at four viewports, a real mouse click navigating before the panel could be read, zoom cropping buildings out of reach, and panel measurements reading "not reported" while the first snapshot was in flight. 62 historical tests became 69, all passing; the build is clean.

See `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md` and `docs/extra2-final-audit-2026-11-28/`. Extra 2 is accepted; in-app pixels remain unverified because the preview window is covered, while its DOM and interactions were verified directly.

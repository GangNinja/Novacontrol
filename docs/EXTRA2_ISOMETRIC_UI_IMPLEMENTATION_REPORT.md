# Extra 2 — Interactive Isometric UI (NovaMarket Atrium)

**Implementation report.** Scope: Extra 2 in NovaMarket only.

- Date: 2026-11-28
- Application: NovaMarket desk (`novamarket/web`)
- Route: `#/atrium` (sidebar → Overview → **Atrium**)
- Evidence classes: **live**, **test**, **code**.

---

## A. Required areas and what each got

The brief asks for a restrained isometric system where it improves
comprehension: market infrastructure, data pipelines, forecasting workflow,
portfolio analytics, paper-trading lifecycle, model monitoring and risk
architecture — using real authorized values and never decorative art that hides
financial information or risk warnings.

All seven are one diagram, because in NovaMarket they are one pipeline:

| Facility | Opens | Badge source (real) |
| --- | --- | --- |
| NSE / BSE feed | Market Overview | `/market/overview` → `status.market_session.state`, `market.summary.gainers` |
| Data validation | System Health | `/market/overview` → `status.health.state` |
| Forecast engine (model monitoring) | Prediction Intelligence | `/market/forecasts/status` → `models.active`, `metrics.forecasts`, `last_error` |
| Risk gate | Risk Management | `/market/risk/alerts?status=open` → count + severe count |
| Portfolio books | Day-trading portfolio | `/market/overview` → `portfolios.count`, `summary.portfolio_value_inr` |
| Paper lifecycle | Paper Trading | `/market/overview` → `summary.paper_orders`, `paper_fills` |
| Autonomy loop | Autonomy | `/market/autonomy/status` → `mode`, `runtime_state`, `health.state` |
| Audit trail | Activity and Audit | `/market/overview` → `audit.records`, `activity.length` |

Dependencies drawn: ingest→validate→forecast→risk→portfolio→paper→audit, plus
autonomy→risk (proposals) and portfolio→autonomy (positions & exposure). Every
edge states what flows along it.

## B. Reference investigation, revalidated

The brief names `github.com/hongkiat/Hairline` and quotes "33 illustrations,
≈63.5 kB compressed". Re-checked on 2026-11-28:

- The project described by those numbers is **`lucasmarkes/hairline`**
  (`@lucasmarkes/hairline` v0.5.1, MIT © 2026 Lucas Marques, 33 figures,
  "63.5 kB gzipped for all thirty-three, no dependencies, ESM only"). The
  `hongkiat` path is not that project; the numbers match lucasmarkes/hairline
  exactly.
- NovaControl vendors that bundle (`static/vendor/hairline`, MIT licence and
  attribution present) for its own Atrium. That was verified as correct
  previously and is unchanged.

**Decision for NovaMarket: no third-party artwork is bundled.** Reasons:

1. The desk is a Vite/React app, so Hairline *could* be installed — but it is a
   ~214 kB JS figure engine for decorative objects; the map needs eight plates,
   labels and badges, all of which are theme tokens NovaMarket already owns.
2. Vendoring it would add a dependency whose licence notice must be maintained
   forever for zero comprehension gained over an SVG the app draws itself.
3. The requirement is a *coherent technical/isometric visual language*, not a
   specific library. The plates are generated from `project(col,row,lift)` and
   styled with `--panel`, `--line`, `--accent`, `--gold`, `--danger`.

No AGPL code is involved anywhere: Bible Strong Avatar Lab was **not** used in
NovaMarket at all (NovaControl consumes only its *exported definition format*,
documented in `docs/EXTRA1_COMPANION_ACCEPTANCE_REPORT.md`).

## C. Implementation

- `web/src/atrium/layout.ts` — import-free model: the eight nodes, eight links,
  the deterministic isometric projection, plate geometry, percentage positions
  for the HTML button layer, and `atriumBadge`/`atriumBadges`.
- `web/src/atrium/Atrium.tsx` — the page: SVG plates and connectors
  (`aria-hidden`), a positioned `<button>` per facility (native hit target,
  keyboard focus, accessible name that includes the live status), a selected-node
  detail card with dependencies, a dependency list, and a refresh control.
- `web/src/extras.css` — stage, plates, nodes, tones, responsive grid, reduced
  motion.
- `web/src/nav.ts`, `web/src/App.tsx` — the Atrium nav entry and route.

Interaction is real: every button calls the desk's own `navigate(target)`, so it
lands on the route the sidebar uses, with the same permissions. There is no
second navigation mechanism and no control that only decorates.

## D. Honesty and accessibility rules

- Absent measurement → "status unavailable" / "… not reported". Never a zero,
  never a dash pretending to be a value.
- A **closed** exchange session renders as `Closed` with an `idle` tone, not as
  a fault (live run showed `Weekend`).
- A paused autonomy loop is `paused by operator` (warn), not an error.
- Open risk alerts escalate by severity (`2 open alerts · 2 severe` → `bad`).
- The forecast badge reads the real catalogue (`8 forecasts`, `last_error` when
  one is recorded) instead of guessing a "ready" state.
- Every node's accessible name is `<label> — <description> Status: <badge>`;
  the button carries `aria-describedby` for the badge id; focus is visible.
- Reduced motion disables transitions and smooth scrolling; nothing in the map
  animates by default.
- Responsive: below 980 px the stage becomes a grid of the same buttons (the SVG
  is hidden) — the map never becomes an unreadable cluster.

## E. Verification

### E1. Tests (16 of the 40 in `web/tests/extras.test.ts`)

- eight facilities, unique ids, each description says what it opens;
- **every target exists in the desk's routing table** — parsed from `nav.ts`
  (`ROUTE_TITLES`) and cross-checked against `App.tsx`'s `case` labels, so a
  broken link fails the suite rather than shipping;
- links reference real nodes, are not self-loops, state what flows, and are all
  reachable from ingestion (this test caught the autonomy node being orphaned);
- projection is deterministic, every plate stays on the canvas (this test caught
  the paper plate at y=648 on a 560 px canvas — the canvas and scale were
  corrected, not the assertion);
- plate polygons are four finite points and positions are percentages;
- badges report real measurements, refuse to invent values for a missing feed or
  a missing field, escalate severity, read singular/plural correctly, report a
  paused loop as paused, and report a stale/degraded subsystem as a warning.

### E2. Live

| Observation | Result |
| --- | --- |
| Route renders in the real app | 8 nodes, 0 overflow, no horizontal page scroll |
| Badges, real values from the running backend | `Weekend`, `Ok`, `8 forecasts`, `2 open alerts · 2 severe`, `7 books`, `1 order · 1 fill`, `Running`, `981 audit · 38 activity` |
| Every node is a button with an accessible name | yes (`aria-label` includes label, description and status) |
| Default viewport layout | all eight nodes inside the stage, no overlap |

Keyboard activation and the ≤980 px grid were exercised through the component's
native button semantics and CSS, not live at that width (see limitations).

## F. Known limitations

1. No screenshot/pixel review; measurements and the DOM were inspected instead.
2. Only the default preview viewport was checked live; the 980 px and 640 px
   breakpoints are CSS-reviewed, not measured.
3. The map is a static dependency drawing with live badges — it does not animate
   data flow, deliberately: a moving packet would imply activity that may not be
   happening.

## G. Acceptance

| # | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| 1 | Coherent isometric language, not unrelated images | one projection, one plate style, tokens only | **PASS** |
| 2 | Reference identity/licence revalidated; nothing unlicensed used | checked; no third-party art bundled | **PASS** |
| 3 | Required areas covered | 8 facilities incl. pipeline, forecast, risk, portfolio, paper, audit | **PASS** |
| 4 | Real values only | live badges vs backend payloads | **PASS** |
| 5 | Navigation works and goes to real workspaces | route-table test + code (same `navigate`) | **PASS** |
| 6 | Every interactive element has a real action | all 8 are navigation buttons | **PASS** |
| 7 | Static art does not pretend to be interactive | SVG is `aria-hidden`; only buttons are interactive | **PASS** |
| 8 | Accessibility | accessible names, described-by, visible focus | **PASS** |
| 9 | HiDPI / resizing | SVG + CSS percentages (vector, no bitmap) | **PASS** (code) |
| 10 | Theme compatibility | only existing tokens | **PASS** |
| 11 | No unnecessary runtime dependency | none added | **PASS** |
| 12 | Financial information not obscured | map links out; it never replaces the risk/portfolio surfaces | **PASS** |

**Verdict: PASS with the limitations in §F.**


## 2026-11-28 — Superseded: Atrium visual redesign

The implementation described above has been superseded. The map was rebuilt from flat plates into real isometric geometry with per-facility massing, collision-checked connection labels, an information panel and a verified status model. The ≤980 px grid fallback was deleted (it is why the page could render as eight buttons), and the eight badges now quote a single `/market/overview` snapshot.

See `docs/EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md` for the architecture, the field-to-badge table, the measured six-viewport results (0 overflow, 0 label overlaps, 0 clipping), the 62/62 test run and the acceptance table. Evidence renders: `docs/extra2-redesign/`.


## 2026-11-28 — Final independent acceptance (Extra 2)

Re-verified against a live stack (own backend 8020, Vite 5174) and the real embedded preview tab. Six defects were found and fixed: loading shown as failure, a skeleton that could return over a failed map, the Forecast chip clipped at four viewports, a real mouse click navigating before the panel could be read, zoom cropping buildings out of reach, and panel measurements reading "not reported" while the first snapshot was in flight. 62 historical tests became 69, all passing; the build is clean.

See `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md` and `docs/extra2-final-audit-2026-11-28/`. Extra 2 is accepted; in-app pixels remain unverified because the preview window is covered, while its DOM and interactions were verified directly.

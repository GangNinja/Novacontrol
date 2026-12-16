# Stationary NOVA — Abstract Energy Core

> **Superseded (2026-12-05):** the stationary character is now the obsidian sentinel documented in `docs/STATIONARY_NOVA_OBSIDIAN_SENTINEL_2026-12-05.md`. This report is retained as historical evidence of the energy-core pass.

Date: 2026-12-05

Scope: the original stationary NOVA card in the bottom-left sidebar and the same visual in its workspace panel. The roaming companion on the right, its avatar runtime, NovaMarket, the Explore workspace and sidebar navigation are out of scope and were not edited.

## Verdict

The stationary android face has been replaced by an abstract holographic energy core: a luminous cyan/blue/violet sphere, three tilted orbital planes with a front band, a visible energy shell, radial beams, fine particles, a scanline and a holographic projection platform on a dark-glass NOVA card. The implementation was inspected live in Chromium at 1440, 1180, 390 and 320 px. All five controls pass a real-browser interaction audit, the API-key field and Refresh remain functional, and reduced motion computes every ambient core animation to `none`.

No approved mockup image file was present in the workspace, so acceptance is against the written brief (sphere, multiple rings, purple/cyan balance, platform, particles, branding and controls), not a pixel comparison with an unavailable file.

## 1. Visual implementation

- **One SVG template, two safe copies.** The card uses `id="companionCore"` and the panel uses `class="companion-core-portrait"`. Gradient/clip IDs are namespaced `nc*` for the card and `np*` for the panel; both SVGs parse as XML and have no duplicate IDs.
- **Core:** a clipped radial-gradient sphere (`r=33`) with a bright centre, cyan upper-left light, blue mid-body and violet lower edge; a small heart/core dot, internal plasma ribbons, two electric filaments, faint latitude/meridian structure, a corona and a restrained specular highlight.
- **Orbits:** three tilted planes (`-18°`, `+24°`, `+76°`) at different radii, rendered as a solid outer plane, a segmented middle plane and a fine dotted third plane, each with orbital nodes. A two-line front band crosses the sphere to create layered depth; an outer dashed shell and radial beam paths extend the silhouette.
- **Platform and atmosphere:** a glowing elliptical holographic base with concentric rings, spokes, a centre node and a light beam; ten floating particles in cyan and violet; a slow scanline and state-driven pulse rings.
- **Card:** dark-glass gradients, a masked gradient rim, compact NOVA wordmark, status badge, `Autonomous operator · NovaControl` label, live detail line and the original five glass controls. The API-key field and Refresh remain in the existing sidebar footer directly below the card.
- **Geometry:** desktop/laptop core `160×176` inside a `235×323.25` card; mobile core `70×77` inside a `366×169.25` (390 px) or `296×169.25` (320 px) card. No canvas, WebGL, bitmap character or new dependency.

## 2. Runtime states and animation

The existing `NovaCompanion` state machine is unchanged. The redesign only paints the imported palette and changes CSS lighting; it does not add a timer, a simulated state or a second animation loop.

| State | Visual response | Measured/accent evidence |
|---|---|---|
| Idle | Slow 38 s orbital movement, 5.6 s breathing, ambient particles and platform pulse | `--core-primary #62f4ff`, `--core-secondary #7c5cff` |
| Listening | Brighter cyan illumination, faster 20 s outer plane, reactive pulse rings and halo | `#a5fbff` / `#37a8ff` |
| Thinking | Violet accent, controlled 2.2 s scanline, faster 16 s orbit and shorter particle cycle | `#c4b5fd` / `#6d5cff` |
| Speaking | Cyan accent, 0.9 s heart pulse, 1.1 s platform pulse and 1.4 s energy rings | `#a5fbff` / `#37a8ff` |
| Executing (active) | Amber/gold orbital lighting and increased halo illumination | `#ffd98a` / `#f59e0b`, halo `0.95` |
| Success | Teal illumination and full halo | `#8affdf` / `#14b8a6` |
| Error | Pink illumination, restrained halo | `#ffb7df` / `#f472b6` |

State screenshots were produced through the existing `window.NovaCompanion.setState(...)` harness so a state could be held for the camera; the live event wiring was not replaced. No state is claimed to be active in the application unless the application entered it.

**Motion OFF** sets `data-motion="paused"` on the card and panel, persists the choice, and pauses every ambient layer including the added shell and beam animations. **Reduced motion** is handled by the stylesheet: all tested ambient layers (halo, shell, beams, three orbit planes, sphere, plasma, scanline, heart, platform, particles, pulse, tag dot and `::before`) compute `animation-name: none`.

## 3. Files changed

Product surface:

- `src/novacontrol/web/static/index.html` — replaced the card face SVG with the energy core and the panel portrait with the same core; retained `companionStage`, all five controls, the panel, the API-key footer and Refresh; removed face paint hooks.
- `src/novacontrol/web/static/styles.css` — replaced the face/card rules with the core layers, dark-glass card, state lighting, paused-motion rules, mobile sizing and reduced-motion guards; added active-state illumination.
- `src/novacontrol/web/static/js/companion.js` — removed the face expression painter, blink/RAF loop and face-specific state hooks; `companionPaint()` now applies only the imported avatar palette via `--core-primary`/`--core-secondary`; kept the state machine, event wiring, panel, speech, avatar import and persistence.

Verification/documentation:

- `tests/test_extra1_companion.py` — updated the stationary companion assertions and harness for the core; 36 passed, 16 subtests.
- `tests/test_extra1_avatar_lab.py` — one stationary static assertion changed to expect the core markers. One unrelated roaming assertion remains failing (see §9); no roaming code was edited.
- `docs/STATIONARY_NOVA_ENERGY_CORE_2026-12-05.md` — this report.
- `docs/STATIONARY_NOVA_FACE_RESTORATION_2026-12-05.md` — marked superseded; retained as historical evidence of the previous face pass.
- `docs/DEVELOPMENT_LOG.md` — new entry.
- `docs/evidence/stationary-nova-energy-core-2026-12-05/` — before/after captures, state captures, controls/performance/refresh JSON, README.

Not edited: `src/novacontrol/web/static/js/companion-avatar.js`, the Bible Strong vendor runtime, `src/novacontrol/web/static/companion/nova.avatar.json`, NovaMarket files, Explore workspace and sidebar navigation.

## 4. Before and after

All images are under `docs/evidence/stationary-nova-energy-core-2026-12-05/`.

| View | Before (previous android-faced stationary card) | After (energy core) |
|---|---|---|
| Card, idle | `before/01-android-idle.png` | `after/01-card-idle.png` |
| Card, listening | — | `after/01-card-listening.png` |
| Card, thinking | — | `after/01-card-thinking.png` |
| Card, speaking | — | `after/01-card-speaking.png` |
| Card, executing/active | — | `after/01-card-executing.png` |
| Card, success | — | `after/01-card-success.png` |
| Card, error | — | `after/01-card-error.png` |
| Workspace panel | `before/03-android-panel.png` | `after/03-panel-idle.png` |
| Full desktop | `before/02-android-desktop.png` | `after/02-desktop-1440.png` |
| Laptop / mobile | — | `after/04-laptop-1180-idle.png`, `after/06-mobile-390.png`, `after/11-mobile-320-viewport.png` |

The full desktop capture also shows the roaming companion's current purple fallback orb at the top of the workspace and pre-existing telemetry/activity warnings (`Too Many Requests`, reconnecting/connected status). Those belong to the separate roaming instance and the host's network state; they are not produced by the stationary card and were not changed.

## 5. Five-control and API-key regression

Real Chromium audit: `after/controls.json`, `CONTROLS_PASS:true`.

| Control | Result |
|---|---|
| Talk to Nova | Opened `#companionPanel`, set `aria-expanded=true`, focused `companionChatInput`. |
| Workspace | Opened the panel and focused `companionPanelClose`; the second click closed it and set `aria-expanded=false`. |
| Motion | Click set `data-motion="paused"`, `aria-pressed=true`, runtime paused and CSS `animation-play-state:paused`; Enter on the focused button resumed (`aria-pressed=false`, `data-motion=on`, running). |
| Speak | Stubbed speech API; click issued `cancel()` then `speak("Nova energy core check")` and called `onstart`. No audio heard in the headless audit. |
| Avatar | Clicked the real Avatar button and observed the hidden file input open with `.json,application/json`, single-file. No file imported. |

`#tokenInput` is still a visible `type=password`, `autocomplete=off`, labelled `API key`, empty at the end. `#refreshButton` was clicked: it returned to `Refresh`, remained enabled, status stayed `Ready`, and the field remained empty (`after/refresh-check.json`, `REFRESH_PASS:true`). No key was entered, saved or changed by this pass.

## 6. State verification

`after/controls.json` records idle, listening, thinking, speaking, executing, success and error: each `data-state` and visible status matched the requested state, and the accent variables changed as expected. State screenshots are in `after/01-card-*.png`. The state harness is presentation verification only; the application's real event bus remains the source of live state.

## 7. Responsive verification

| Viewport | Card | Core | Result |
|---|---|---|---|
| 1440×900 | 235×323.25 | 160×176 | Inside sidebar; all controls visible; no horizontal overflow |
| 1180×800 | 235×323.25 | 160×176 | Inside 268 px sidebar; no overflow |
| 390×844 | 366×169.25 | 70×77 | Inside sidebar/top deck; all controls inside the card; no overflow |
| 320×700 | 296×169.25 | 70×77 | Inside sidebar/top deck; all controls inside the card; no overflow |

The audit checked the core's bounding box against the card, each control's bounding box against the card, `scrollWidth <= clientWidth + 1` for the card and the document, and all five controls visible. The existing responsive rule hides the secondary `Autonomous operator` line at ≤900 px; it remains present in the DOM and is shown on desktop/laptop. No ring is clipped by the SVG viewBox at the tested sizes.

## 8. Performance observations

`after/performance.json` / `performance-paused.json` (whole-page Chromium metrics, 5 s idle window at 1440):

- 26 animated nodes, 132 DOM nodes, no canvas, no WebGL, no JavaScript RAF loop in the stationary companion.
- Motion ON: TaskDuration 2,078 ms, ScriptDuration 1,153 ms, Layout 30 ms, style recalc 42 ms, JS heap ≈12.5 MB.
- Motion OFF: TaskDuration 433 ms, ScriptDuration 145 ms, Layout 6 ms, style recalc 24 ms (separate run; heap differs).
- The difference is consistent with the cost of the ambient CSS/SVG animation, but these are whole-page samples that also include the application's own polling/SSE and activity updates; they are not a core-only benchmark. No GPU profiling was performed.

## 9. Tests and build

- `PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_extra1_companion.py -q` → **36 passed, 16 subtests passed**.
- `PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_extra1_avatar_lab.py -q` → **23 passed, 1 failed, 62 subtests passed**. The one failure is the pre-existing roaming assertion `if (state.reducedMotion) state.prefs.autoExplore = false;` in `companion-avatar.js`; the roaming bridge was not edited. The fixed behavior there is the `exploreAllowed()` gate.
- `.venv/Scripts/python.exe -m compileall -q src/novacontrol` → pass.
- `node --check src/novacontrol/web/static/js/companion.js` → pass.
- Both stationary SVGs parse as XML; no duplicate IDs.
- Real-browser audit: `CONTROLS_PASS:true`; Refresh check: `REFRESH_PASS:true`.
- Served UI stamp at final verification: `UI v6b108e7d`; `/` serves the new core markup with no-cache headers.

## 10. Limitations

- No approved mockup image was available in the workspace, so the visual comparison is against the written concept and live inspection, not an image diff.
- The headless Speak test stubs the browser speech API; no audio was heard.
- The full desktop capture contains pre-existing roaming fallback and host/network warnings. They are outside this change.
- The mobile card keeps the existing compact horizontal layout and hides the secondary role line at ≤900 px.
- No commit, push, deploy, reset, clean, stash or revert was performed. The pre-existing working-tree changes were preserved.

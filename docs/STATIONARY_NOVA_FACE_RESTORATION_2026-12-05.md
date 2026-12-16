# Stationary NOVA Premium Holographic Redesign (historical)

Date: 2026-12-05

> **Superseded the same day.** The android face described here was replaced by the abstract energy core. Current implementation and evidence: [`STATIONARY_NOVA_ENERGY_CORE_2026-12-05.md`](STATIONARY_NOVA_ENERGY_CORE_2026-12-05.md) and `docs/evidence/stationary-nova-energy-core-2026-12-05/`.

Scope: the original stationary NOVA in the bottom-left sidebar, its surrounding card and the same character's portrait in the workspace panel. The roaming Nova on the right, its assets, lifecycle, positioning, animation and touch behavior are explicitly out of scope.

## Verdict

The simple outlined oval face has been replaced by a layered holographic android bust: a sculpted face with deep-cyan ring irises and glints, brows, nose, lips, ears, a circlet and crest, faceplate seams, subtle cheek circuits and a fine mesh, layered shoulder armour with a glowing chest core, and a dark-glass card. The face and card were inspected in Chromium at their real display size at 1440, 1180, 390 and 320 px.

All five original controls passed a real-browser interaction audit. The 35-test stationary companion suite passes. One unrelated Avatar-Lab assertion still fails; it is documented below and the roaming bridge was not edited.

## 1. Visual design

- **Portrait:** inline SVG, not a bitmap or emoji. The card and the workspace panel share the same character but use separate gradient/filter ID namespaces (`nc*` and `np*`) so they cannot collide.
- **Face:** softened jaw and chin, cheek/temple shading, edge rim lights, almond eyes with a dark pupil core, cyan iris ring, specular glint and upper/lower lashes, brows, nose bridge, nostrils, philtrum, lips and chin shading.
- **Head identity:** a circlet with side nodes and a forehead core, four crest filaments, temple/ear modules, a very subtle forehead seam and jaw seams. A fine 4-unit dot mesh and two low-opacity cheek circuit traces add digital texture without turning the face into noise.
- **Bust:** layered shoulder plates, collar rim, chest core with a soft animated glow, and thin holographic hair filaments that frame the head without becoming a solid helmet.
- **Atmosphere:** two halo rings, a large aura, a slow holographic scan, orbiters, restrained particles and a glass sheen. All are CSS/SVG; no canvas, WebGL or new dependency was added.
- **Card:** 22px dark-glass radius, layered radial/linear gradients, a masked gradient border, inset highlights, a slow sheen, refined NOVA typography, a status badge and glass-style controls. The five controls are unchanged in purpose and order.
- **Geometry:** `160x184` CSS px on desktop/laptop (`viewBox 0 0 160 184`), `70x80` at ≤900px. Eye base half-size is `8.2x4.2`; spacing is 34; mouth is at `y=108`.

## 2. Animation and state behavior

The implementation keeps the existing `NovaCompanion` state/event mechanism. No new artificial listening or speaking state was introduced.

- **Idle:** breathing wrapper, aura pulse, filament sway, slow scan, orbit rings, particles and sheen.
- **Listening:** cyan accent (`#7ff6ff`), brighter eye aura, halo reaction and real microphone ripples (the existing state path).
- **Thinking / analyzing / planning:** violet accent (`#a78bfa`), a 2.4s scan and the existing drawn thought arcs.
- **Speaking:** cyan accent and the existing voice-wave bars driven by the real utterance.
- **Success:** teal accent and pleased expression. **Error:** pink accent and concerned expression.
- **Reduced motion:** every ambient animation computes to `animation-name: none`; the face stays in one settled pose and all controls remain usable.
- **Motion OFF:** the existing pause control sets `data-motion="paused"`, pauses the CSS ambient animations and persists `paused`; the button and the keyboard path resume them.

State screenshots were driven through the existing `NovaCompanion.setState` harness so an expression could be held for the camera. The application's real event wiring was not replaced.

## 3. Files changed

Only the stationary companion and its verification assets were edited:

- `src/novacontrol/web/static/index.html` — replaced the card and workspace-panel SVG character; kept all five controls, the panel markup, the API-key footer and every `data-cp` paint hook.
- `src/novacontrol/web/static/styles.css` — removed the old flat fills/strokes that would override the new portrait; added the glass card, state palette, portrait layers, animations and reduced-motion guards.
- `src/novacontrol/web/static/js/companion.js` — updated eye/mouth geometry, the resting eyelid opening, iris radius, glint painting, default eye colour and the widened mouth paths. Existing state, blink, gaze, speech, avatar-import and event logic remains.
- `tests/test_extra1_companion.py` — updated the Avatar-Lab import expectations for the new eye base and resting openness.
- `docs/STATIONARY_NOVA_FACE_RESTORATION_2026-12-05.md`, `docs/DEVELOPMENT_LOG.md` — this report and the development record.
- `docs/evidence/stationary-nova-premium-2026-12-05/` — before/after captures, controls JSON and README.

## 4. Before and after

All images are under `docs/evidence/stationary-nova-premium-2026-12-05/`.

| View | Before | After |
|---|---|---|
| Card, idle | `before/01-simple-face-idle.png` | `after/01-card-idle.png` |
| Card, listening | `before/02-simple-face-listening.png` | `after/01-card-listening.png` |
| Card, thinking | `before/03-simple-face-thinking.png` | `after/01-card-thinking.png` |
| Card, speaking | `before/04-simple-face-speaking.png` | `after/01-card-speaking.png` |
| Card, success | `before/05-simple-face-success.png` | `after/01-card-success.png` |
| Card, error | `before/06-simple-face-error.png` | `after/01-card-error.png` |
| Workspace portrait | `before/07-simple-face-panel.png` | `after/03-panel-idle.png` |
| Full desktop | `before/08-simple-face-desktop.png` | `after/02-desktop-1440.png` |

The previous card was a 148x176 simple oval face. The new card is a 160x184 layered bust. The card is 235x346 at 1440/1180, 366x173 at 390 and 296x173 at 320; all five controls stay visible and the card stays inside the sidebar with no horizontal page overflow.

## 5. Five-control regression

Real Chromium audit: `after/controls.json` and `after/controls-audit.out`, `CONTROLS_PASS:true`.

| Control | Result |
|---|---|
| Talk to Nova | Opened the workspace, set `aria-expanded=true`, focused `companionChatInput`. |
| Workspace | Opened the panel and focused its close button; second click closed it and set `aria-expanded=false`. |
| Motion | Click paused `data-motion`, `aria-pressed=true`, runtime pause and CSS `animation-play-state:paused`; keyboard Enter on the focused native button resumed it (`aria-pressed=false`, `data-motion=on`, animations running). |
| Speak | Stubbed the browser speech API, supplied `Nova premium face check`, clicked the real control and observed `cancel()` then `speak()` with that text. No audio was heard in the headless audit. |
| Avatar | Opened the hidden file input; accept list `.json,application/json`, single file. No file was imported. |

The existing API-key footer remains (`#tokenInput` is `type=password`, autocomplete off, empty; `#refreshButton` still labelled Refresh). No key was entered, changed or stored by this pass. Clicking Refresh completed and set the status to `Ready | 21 modules`; the API status read `No key required on this server (local access).` The UI-version field remained populated.

## 6. Automated verification

Commands from the project root with the project virtual environment:

- `node --check src/novacontrol/web/static/js/companion.js` → passed.
- `python -m compileall -q src/novacontrol` → passed.
- `python -m pytest tests/test_extra1_companion.py -q` → **35 passed, 7 subtests passed**.
- `python -m pytest tests/test_web_api.py -q -k "static or index or asset"` → **3 passed, 25 warnings, 15 subtests passed**.
- `python -m pytest tests/test_web_platform.py -q -k "asset or index or ui_version"` → **3 passed**.
- Both SVGs parse as XML; no duplicate IDs; 10 `data-cp` hooks per instance.
- `node tmp/nova-premium-audit.mjs` → `CONTROLS_PASS:true`.

There is no separate front-end bundle command in this pure-Python-served project; the live page was reloaded and inspected instead.

### Unrelated remaining failure

`tests/test_extra1_avatar_lab.py::UserControlTests::test_reduced_motion_is_respected` still asserts the removed roaming line:

```python
"if (state.reducedMotion) state.prefs.autoExplore = false;"
```

The roaming bridge replaced that line with the existing `exploreAllowed()` gate in an earlier pass. The file's mtime remains `2026-12-04 23:43:39`, before this pass; it was not edited to make the test green. Full Avatar-Lab result: **23 passed, 1 failed, 62 subtests passed**.

## 7. Roaming companion and NovaMarket confirmation

- `src/novacontrol/web/static/js/companion-avatar.js` is the untracked roaming renderer; mtime `2026-12-04 23:43:39`, unchanged.
- `novamarket/web/src/companion/avatar/NovaPresence.tsx` and `presenceGesture.ts` mtimes `2026-12-04 23:43:40/41`, unchanged.
- No roaming preferences, storage keys, drag/touch handlers, collision logic or assets were edited. No NovaMarket store, wallet, order, portfolio, trading or market data was touched.
- The floating Bible Strong avatar visible in the full-page captures is the separate roaming instance; its appearance and placement were not changed.

## 8. Limitations

- Visual acceptance is based on headless Chromium captures and DOM/computed-style inspection, not a human review on a physical monitor or phone.
- The six visual states were held through the existing `setState` path; no live microphone, live answer or audible speech was used. The Speak control's browser API path was stubbed, not heard.
- No quantitative FPS/GPU benchmark was run. The implementation uses CSS transforms/opacity/filters and small SVG layers; no new dependency, canvas or WebGL was introduced.
- The focused suites above were run, not the full repository suite.
- The stale Avatar-Lab assertion remains; it is unrelated to the stationary face and was deliberately left untouched.

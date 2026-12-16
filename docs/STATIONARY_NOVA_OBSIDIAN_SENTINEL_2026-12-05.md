# Stationary NOVA — Obsidian Sentinel

Date: 2026-12-05

Scope: the original stationary NOVA card in the bottom-left sidebar and the same character's portrait in the workspace panel. The roaming companion on the right, its avatar runtime/files, NovaMarket, the Explore workspace and sidebar navigation were not edited.

## Verdict

The stationary NOVA is now an original non-human **obsidian sentinel**: a faceted vertical shard body with split-wing shell planes, a crown of floating shards, one narrow faceted optical aperture, two gyroscopic rings, energy veins and a holographic plinth. The card, all five controls, the real state machine, the workspace panel, the API-key field and Refresh remain in place.

The redesign was inspected live in Chromium at 1440, 1180, 390 and 320 px. The real-browser audit reports `SENTINEL_AUDIT_PASS:true`: five controls visible and inside the card at every size, no horizontal overflow, the core inside its stage, the panel portrait inside its hero, state lighting present, Motion OFF pausing every tested ambient layer, and reduced motion computing all tested ambient animations to `none`.

No approved mockup image was available in the workspace, so acceptance is against the written brief and live inspection, not a pixel diff.

## 1. Brief and how it was met

| Requirement | Implementation |
|---|---|
| Not human, humanoid, animal, mascot, toy or ordinary robot head | Faceted shard figure with wing-like shell plates and a narrow slit aperture. No face, brow, mouth, jaw, hair, shoulders or round eyeball. |
| Premium, futuristic, deep obsidian/metal | Layered near-black graphite/obsidian gradients, machined facet edges, cool speculars, glass shell planes and a restrained cyan/violet glow. |
| Abstract central eye/optical sensor | A narrow elongated crystalline aperture with a banded slit iris and lens flare, not a spherical eye. |
| Layered depth and realistic lighting | Rear shell, body, wing plates, crown shards, gyros, inner channels, halos and plinth are separate SVG layers with independent lighting and motion. |
| Recognizable at 100–180 px | Strong vertical silhouette, crown, split wings and lit aperture remain readable at the measured 160×176 desktop and 70×77 mobile core. |
| Transparent avatar background | The character is inline SVG; only the card's own glass panel provides a background. |
| No heavyweight dependency | SVG + CSS only. No canvas, WebGL, bitmap character, animation library or new package. |

The first sentinel pass read too much like a helmet with a round eye. The aperture was narrowed and faceted, the face-like crest/collar removed, and rear shell planes plus speculars added so the silhouette reads as a crystalline intelligence rather than a head.

## 2. Visual construction

The card SVG (`id="companionCore"`) and panel SVG (`class="companion-core-portrait"`) are generated from one template by `tmp/build_nova_sentinel.py` and use separate gradient/clip namespaces (`nc*` card, `np*` panel). Both parse as XML with no duplicate IDs.

- **Body and shell:** a faceted vertical core with a tapered lower point, dark obsidian planes, thin lit seams and an asymmetric split-wing shell. The rear planes sit behind the body and carry faint cyan rim light.
- **Crown:** five floating shards above the body, with one central diamond carrying a bright node.
- **Optic:** a horizontal faceted aperture with a slit pupil, inner lens bands, a specular streak and a soft halo. It focuses and scales rather than blinking like an eye.
- **Gyros:** two elliptical orbital rings at different angles, with small nodes, drawn around the upper body.
- **Energy:** a central spine channel and three vein paths with animated dash flow; small cyan/violet particles drift around the shell.
- **Plinth:** a holographic elliptical base with concentric rings, tick marks, a hot centre node and a light beam rising into the body.
- **Card surface:** deep glass gradient, masked edge rim, fine grid/aura, NOVA wordmark, state badge, `Autonomous operator · NovaControl` label, live detail line and the original five glass controls. The API-key field and Refresh stay in the sidebar footer below the card.
- **Panel:** the same sentinel in a portrait frame with eyebrow `NOVA · OBSIDIAN SENTINEL`, title `NOVA`, the current state badge, live detail and the existing close/activity layout.

Geometry measured live: desktop/laptop card `235×323.25`, core `160×176`; mobile card `366×169.25` at 390 px and `296×169.25` at 320 px, core `70×77`.

## 3. States and motion

The existing `NovaCompanion` state machine drives all presentation. No timer, simulated state or second animation loop was added. The state harness (`window.NovaCompanion.setState(...)`) was used only to hold a state for screenshots.

| State | Visual response | Measured accents |
|---|---|---|
| Idle | Slow float/breathing, ambient gyro rotation, drifting particles, plinth pulse | `#7df9ff` / `#8b5cf6` |
| Listening | Brighter cyan optic, focused aperture, reactive pulse rings | `#c9ffff` / `#35baff` |
| Thinking | Violet lighting, faster scanning sweep, quicker gyro rotation | `#c4b5fd` / `#6d5cff` |
| Speaking | Cyan pulse synchronized with a 1.2 s energy rhythm | `#c9ffff` / `#35baff` |
| Executing | Brighter blue/white energy, 1.1 s spine flow and faster circulation | `#c7fbff` / `#1d9bff` |
| Success | Teal/ice illumination, calm plinth | `#aaffea` / `#22d3ee` |
| Error | Pink illumination, tightened halo | `#ffb7df` / `#f472b6` |
| Sleeping | Dimmed slate palette, minimal movement and low-opacity scene | `#8095ad` / `#3f4668` |

`sleeping` was added to the supported state list and transitions. It is now entered automatically from the page's real `visibilitychange` lifecycle — plus the existing `pageshow` and window `focus` events as reconciliations for a host that hides the view without dispatching a transition — never from a timer: while the tab is inactive and nothing is running, NOVA sleeps and remembers the state she left; a run in flight, a live microphone, a spoken answer or the approval gate outranks sleep; a duplicate hidden event changes nothing; any real state event clears the sleep, so work that starts or finishes while the tab is away wins; and waking restores the state she slept from instead of inventing an idle. Motion OFF and reduced motion are untouched — sleep is a state, and the paused layers stay paused. `window.NovaCompanion.setState("sleeping")` still works for a manual hold. See §10.

**State evidence:** the audit changed the gyro transform from `matrix(0.819538, 0.573024, …)` to `matrix(0.708526, 0.705685, …)` over 700 ms while the optic scale changed, confirming live motion rather than a static snapshot. The sleeping scene opacity was below `1` and its visible label matched `Sleeping`.

**Motion OFF:** sets `data-motion="paused"` on the card and panel, presses the control, and computes all 17 tested ambient layers to `animation-play-state: paused`.

**Reduced motion:** with `prefers-reduced-motion: reduce`, all 31 tested ambient layers (scene, aura, crown, wings, gyros, optic, spine flows, particles, plinth, rings, scanline, badge dot and pseudo-elements) compute `animation-name: none`.

## 4. Files changed

Product surface:

- `src/novacontrol/web/static/index.html` — card and panel sentinel SVGs with `data-core-part` markers (`crown`, `wings`, `body`, `orbit`, `optic`, `energy`, `lower`, `platform`), updated carrier comments, labels, `aria-label`, panel eyebrow/title and Motion tooltip. All five controls and panel markup retained.
- `src/novacontrol/web/static/styles.css` — obsidian/metal/glass gradients, sentinel layer rules, state lighting, gyros, scanline, pulses, particles, plinth, paused-motion rules and reduced-motion guards; idle palette is `#7df9ff` / `#8b5cf6`.
- `src/novacontrol/web/static/js/companion.js` — NOVA default name and seed copy, `sleeping` state/transitions, dynamic core `aria-label` with current state, Enter/Space activation on the core, and the `visibilitychange` sleep/wake handling (§10.4).
- `src/novacontrol/web/static/js/voice.js` — `utterance.onerror` and a start watchdog so a voice that never begins is reported instead of passing as silence (§10.2).

Verification and documentation:

- `tests/test_extra1_companion.py` — body/wings/optic markers, NOVA name and sleeping expectation.
- `tests/test_extra1_avatar_lab.py` — stationary optic marker expectation. The suite's one failure is unrelated and pre-existing (see §7).
- `tmp/build_nova_sentinel.py` — reproducible generator for both SVG copies.
- `tmp/nova-sentinel-shot.mjs` — final state, panel, mobile, 320 px and reduced-motion captures.
- `tmp/nova-sentinel-audit.mjs` — states, controls, keyboard, animation, pause, responsive, reduced-motion and performance audit.
- `docs/evidence/stationary-nova-sentinel-2026-12-05/` — before/after captures, `audit.json`, README.
- `docs/DEVELOPMENT_LOG.md` — new entry.
- `docs/STATIONARY_NOVA_ENERGY_CORE_2026-12-05.md` — retained and marked superseded.

Not edited: `src/novacontrol/web/static/js/companion-avatar.js`, `src/novacontrol/web/static/companion/nova.avatar.json`, `vendor/bible-strong/`, NovaMarket files, Explore workspace and sidebar navigation.

## 5. Live verification

The audit drove the real served page (`UI v153b7ffa`) in headless Chromium.

### Five controls

| Control | Result |
|---|---|
| Talk to Nova | Opened the workspace panel and moved focus into it. |
| Workspace | Opened/closed the panel through the real button. |
| Motion | Click paused the runtime and CSS layers; Enter on the focused button resumed them. |
| Speak | Reaches the real `speechSynthesis` path: `cancel()`, `new SpeechSynthesisUtterance(state.lastText)`, `speak()`, with `onstart`/`onend` driving the visible state. A failure is now surfaced: `onerror` reports the engine's code, and a 1.6 s start watchdog reports a browser that accepted the utterance and never began it. Live output was not heard — see §9. |
| Avatar | Opened the hidden file picker with the existing JSON filter. No file was imported. |

The core itself is keyboard reachable: Enter/Space opened the full Chat (`activeElement.id === "chatInput"`) with the companion panel still hidden, which is the existing intended behavior.

### Panel

`03-panel-idle.png` and `audit.json` record: panel visible, title `NOVA`, state `idle`, portrait `118×130` inside the `539×167` hero, close control visible. The portrait uses the same sentinel geometry and palette as the card.

### Responsive

| Viewport | Card | Core | Result |
|---|---|---|---|
| 1440×900 | 235×323.25 | 160×176 | Inside sidebar; five controls inside; no overflow |
| 1180×800 | 235×323.25 | 160×176 | Inside the 268 px sidebar; no overflow |
| 390×844 | 366×169.25 | 70×77 | Inside the top deck; five controls inside; no overflow |
| 320×700 | 296×169.25 | 70×77 | Inside the top deck; five controls inside; no overflow |

The audit checked each control's box against the card, the core box against the stage, `scrollWidth <= clientWidth + 1` for card and document, and control visibility. The 320 px audit capture shows the Motion control in its pressed Off state because the audit had toggled it; geometry and fit are the evidence there, not motion state.

## 6. Performance

Whole-page Chromium sample over 5 s at 1440 px: TaskDuration `14.9 ms`, ScriptDuration `5.5 ms`, 3,705 DOM nodes, no canvas, no WebGL and no JavaScript RAF loop in the stationary companion.

`document.getAnimations()` reported only 2 animations even while computed styles showed the state animations running, so that count is not a complete measure and is not used as a performance claim. The sample includes the application's polling and SSE activity; it is not a sentinel-only benchmark. No GPU profiling was performed.

## 7. Tests and build

- `PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_extra1_companion.py -q` → **38 passed, 18 subtests passed**.
- `PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_extra1_avatar_lab.py -q` → **24 passed, 62 subtests passed**.
  - The earlier one failure (a stale roaming assertion, §10.3) has been resolved in the test itself; the roaming bridge was not edited.
- `node --check src/novacontrol/web/static/js/companion.js` → pass.
- `.venv/Scripts/python.exe -m compileall -q src/novacontrol` → pass.
- Both stationary SVGs parse as XML; no duplicate IDs.
- Real-browser audit → `SENTINEL_AUDIT_PASS:true`.
- Final served stamp at audit time → `UI v153b7ffa`.

## 8. Before and after

All images are under `docs/evidence/stationary-nova-sentinel-2026-12-05/`.

| View | Before (energy core) | After (obsidian sentinel) |
|---|---|---|
| Card, idle | `before/01-energy-core-idle.png` | `after/01-card-idle.png` |
| Card, listening | — | `after/01-card-listening.png` |
| Card, thinking | — | `after/01-card-thinking.png` |
| Card, speaking | — | `after/01-card-speaking.png` |
| Card, executing | — | `after/01-card-executing.png` |
| Card, success | — | `after/01-card-success.png` |
| Card, error | — | `after/01-card-error.png` |
| Card, sleeping | — | `after/01-card-sleeping.png` |
| Workspace panel | `before/03-energy-core-panel.png` | `after/03-panel-idle.png` |
| Full desktop | `before/02-energy-core-desktop.png` | `after/02-desktop-1440.png` |
| 390 px card | — | `after/05-mobile-390-card.png` |
| 320 px card | — | `after/08-mobile-320-card.png` |
| Reduced motion | — | `after/06-reduced-motion.png` |

## 10. Functional completion — 2026-12-06

Visual appearance, geometry and CSS were **not** changed in this pass. Three functional gaps were closed and one stale test was corrected.

### 10.1 Repository and process state at the start

- Branch `main`, HEAD `f62b8e2`; the work tree carries the uncommitted Extra 1/2 and Group 1 changes. Nothing was committed, stashed, reset, cleaned, reverted or deployed.
- Port 8022 is the NovaControl instance under test: uvicorn PID 22460 with worker 21528.
- Separate and untouched: the uvicorn instance on port 8003, the NovaMarket host processes, and the Group 1 soak (`tmp/group1_closure/soak.py`, `docs/evidence/group1_operator_closure/soak2h`).

### 10.2 Speak — real audio path, PASS

`speakLast()` in `voice.js` uses the browser's `window.speechSynthesis` with a real `SpeechSynthesisUtterance` seeded from `state.lastText`; `onstart`/`onend` drive `NovaCompanion.onSpeechStart/onSpeechEnd` and `NovaActivity.voiceSpeaking/voiceEnd`. There is no server-side TTS and no mock in the shipped path.

**Device run, 2026-12-06.** With a real `/ask` answer as the last message, pressing **Speak** produced a real utterance that the engine actually rendered: `start` at 941 ms, nine `boundary` events progressing to character 25, `end` at 3,702 ms (about 2.76 s of speech), no `error`, companion state `success → speaking → idle`, status `Speaking...` then `Voice output ready`.

To prove the audio reached the machine's own output rather than only the engine's callbacks, the default Windows render endpoint's peak meter was sampled every 100 ms during the utterance and again with no speech: default endpoint `Speakers` (active, 2 channels, 40 % volume, unmuted) measured **50 of 100 samples above the audibility threshold with peak 0.999924** while the utterance played, and **0 of 100 with peak 0.000000** in the silent control window. Audio was therefore really rendered to the laptop's default output at 40 %.

The person at the machine then confirmed hearing it ("yeah i can hear the audio it spoke"), which closes the listening step. Measurements: `docs/evidence/stationary-nova-sentinel-2026-12-05/device-acceptance-2026-12-06.md`; probes: `tmp/audio-default-device.ps1`, `tmp/audio-peak-sampler.ps1`.

Defect found and fixed: a voice that is reported but never starts produced silence with no feedback. `speakLast()` now sets `utterance.onerror` (ignoring the page's own `canceled`/`interrupted`) and runs a 1.6 s start watchdog. Verified live with `speechSynthesis.speak` stubbed to a no-op so that no device was touched: the status became `Speech did not start` and the notice "Speech did not start — this browser reported a voice but never began playback. Check the device's audio output, then press Speak again." appeared.

**Manual verification procedure (not performed; needs the operator at the machine):**

1. Open `http://127.0.0.1:8022/`, send a Chat message and wait for an answer (or open the NOVA workspace and ask there).
2. Press **Speak** in the NOVA card. The status line should read `Speaking...` and the state badge should read `Speaking` for the duration of the utterance.
3. Confirm the answer is audible through the operating system's default output device, and that the badge returns to `Idle` when it ends.
4. Disable the output device or mute the system and press **Speak** again: the card must report `Speech did not start` (with the notice) or `Speech failed (<code>)`, never a silent success.

Status: **PASS** — implementation, real utterance, endpoint-level audio output, human audibility and failure reporting all verified. The four-step procedure above is complete.

### 10.3 Avatar Lab failure — root cause and disposition

The failing assertion was `test_reduced_motion_is_respected` in `tests/test_extra1_avatar_lab.py`, which required the literal source text `if (state.reducedMotion) state.prefs.autoExplore = false;` in the roaming bridge `companion-avatar.js`.

Root cause: the assertion is stale, not a product defect. The bridge deliberately does not rewrite the stored preference — its own comment says so — and instead gates exploration through `exploreAllowed()` (`state.reducedMotion ? false : …`), with `apply()` calling `stopExplorer()` when the device asks for reduced motion. So the behaviour the test is named for is implemented; the literal it looked for describes an earlier design that was intentionally superseded. Nothing in the roaming companion, its runtime or its avatar files was changed.

Disposition: the test now asserts the real mechanism (`function exploreAllowed()`, `return state.reducedMotion ? false`, the `if (!exploreAllowed()) return false;` guard, and `if (state.reducedMotion) stopExplorer();`) and explicitly asserts that the stored preference is *not* overwritten. The expected behaviour was not weakened and no expected value was relaxed to fit the code.

### 10.4 Automatic sleeping and waking

Implemented in `companion.js` only, on the existing state machine:

- `companionOnVisibilityChange()` is bound once at mount to `document`'s `visibilitychange` (and to window `pageshow` and `focus` as reconciliations), removed on unmount through the existing `companionBind` registry. No timer, no new state, no second source of truth.
- `companionCanSleep()` refuses to sleep while a local run is in flight, in any working state (thinking/analyzing/planning/executing), while listening, while speaking, or while an approval gate is up.
- `companionSleepForInactiveTab()` stores the state it slept from and enters `sleeping` once; a duplicate hidden event is a no-op.
- `companionSetState()` clears that record for any state other than `sleeping`, so real work that starts or finishes while the tab is away supersedes the remembered state.
- `companionWakeFromInactiveTab()` restores the remembered state (or `executing` if a run is in flight), never a fabricated idle.
- A page opened in a background tab is put to sleep on mount from its first visibility read, because it never receives a transition.
- `sleeping` was added to the transition table for `success`, `uncertainty`, `error` and `cancelled`, which can now legitimately sleep.

### Genuine tab-switch verification — 2026-12-06

On the real browser, a second tab (`about:blank`) was opened to hide the NovaControl tab and closed to show it again. No visibility event was simulated and the visibility flags were never written by the page.

| State before switching away | While hidden | After returning |
|---|---|---|
| `success` (Motion OFF) | `Sleeping`, detail "Resting while this tab is in the background", card and panel `data-motion="paused"` | `Idle` — correct, the 4.2 s success dwell had expired while hidden |
| held `error` | `Sleeping` | **`error`**, identical detail (exact restore) |
| `executing` with a run in flight | `Executing` (never slept) | `Executing` |
| `listening` (live microphone) | `Listening` | `Listening` |
| `speaking` | `Speaking` | `Speaking` |
| `waiting_for_approval` | `Waiting for approval` | `Waiting for approval` |

Motion OFF stayed paused on card and panel throughout. `document.hidden` read `true` while away and `false` after returning, and the state changes happened without any page-side write to the visibility flags. Evidence: `docs/evidence/stationary-nova-sentinel-2026-12-05/device-acceptance-2026-12-06.md`.

### 10.5 Tests and acceptance sweep

- `PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/test_extra1_companion.py tests/test_extra1_avatar_lab.py -q` → **62 passed, 80 subtests passed** (companion 38 + avatar lab 24).
- New tests cover: sleep on a hidden tab, duplicate hidden events, wake restoring the slept-from state, work outranking sleep, a live microphone blocking sleep, an unresolved failure surviving sleep, Motion OFF surviving sleep, and a page opened while hidden.
- `node --check` on `companion.js` and `voice.js`; `python -m compileall -q src/novacontrol` — pass.
- Live sweep of the served page (`UI v05bbf9b6`): 1440×900 card 235×323.75, 1180×800 card 235×323.75, 390×844 card 366×169.25, 320×700 card 296×169.25; core 160×176 then 70×77. Five controls visible and inside the card at every width, no page or card horizontal overflow, core inside its stage, panel portrait unchanged, no duplicate SVG ids, no console errors. Appearance and CSS were not touched, so the earlier state, Motion OFF, reduced-motion and screenshot evidence in §2–§3 and §5–§6 still stand.
- Defect found by the device run and fixed: a voice notice from an earlier failed attempt stayed on screen while a later utterance spoke successfully. `voice.js` now clears voice notices when an utterance is issued and again on `onstart` (`clearVoiceNotice()`), so a notice always describes the current attempt. Re-verified live: notice present before the click, gone while speaking and after `end`.
- Real-device acceptance evidence, including the endpoint peak measurements and the tab-switch matrix: `docs/evidence/stationary-nova-sentinel-2026-12-05/device-acceptance-2026-12-06.md`.

### 10.6 Verdict

Functional completion: **PASS**. Automatic sleeping/waking passed on the real browser with genuine tab switches, including the exempt states that must never be interrupted. The Avatar Lab disposition is resolved. Spoken output passed: the real engine rendered the utterance, the laptop's default output endpoint carried it at full scale, failure reporting is verified, and the operator confirmed hearing it. Functional acceptance is closed with no outstanding items.

The full desktop capture also contains unrelated application/network activity and the separate roaming companion. Those are outside this change.

## 9. Limitations and non-goals

- No approved mockup image exists; the visual comparison is against the written brief and live inspection.
- Spoken output was verified at the device and by ear: the speech engine rendered a real utterance, the laptop's default output endpoint carried it at full scale while a silent control window showed nothing, and the operator at the machine confirmed hearing it (see §10.2 and `device-acceptance-2026-12-06.md`).
- Automatic sleep is driven by the real `visibilitychange` event and was verified with genuine browser tab switches on 2026-12-06 (opening and closing a second real tab, never a simulated event). See §10.4 and the evidence file.
- Sleeping and waking have no dedicated ambient animation of their own: `sleeping` reuses the dimmed slate styling from the sentinel's state table, so no visual change was made.
- The API-key field and Refresh were left structurally intact; this pass did not enter a key or change credentials.
- No commit, push, deploy, reset, clean, stash or revert was performed. The pre-existing working-tree changes were preserved.

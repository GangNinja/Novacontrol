# Extra 1 — Animated Companion & Interactive Workspace


> **Current status — 2026-12-01.** The 2026-10-31/11-01 acceptance below is
> superseded by the experience transformation. Extra 1 was re-implemented and
> re-scored at **9.0/10** (not 10/10; no 10 is claimed). Evidence, design,
> limitations and the weighted score are in
> `docs/evidence/extra1-extra2-experience-transformation-2026-11-30/README.md` and `docs/evidence/extra1-extra2-experience-transformation-2026-11-30/SCORES.md`. The current suite is
> **34 tests**, all passing.

**Acceptance report.** Scope is Extra 1 only. NovaForge gameplay was not modified:
this specification reserves that workstream.

- Report date: 2026-10-31
- Re-verified: 2026-11-01 — three state-priority defects found and fixed; fresh runtime and test evidence in §C2
- Application under test: NovaControl web workspace (`novacontrol.api.app:create_app`)
- Runtime: `python -m uvicorn … --port 8001`, real static tree, real `Application` services
- Evidence classes are labelled throughout: **live** (observed in the running app),
  **test** (automated suite), **code** (inspection only).

---

## A. Resource assessment — Bible Strong Avatar Lab

**What it actually is.** <https://avatars.bible-strong.app/> is a client-side
procedural 2D avatar studio (Vite/React bundle). It is a design tool with an
export step, not an embeddable runtime component for a non-React host.

**What it actually provides, verified from the published bundle and registries:**

| Interface | Evidence |
| --- | --- |
| Avatar definition JSON, `schema: "bible-strong/avatar-definition"`, `schemaVersion: 1` | validation schema string in the shipped bundle (`index-CWAgRcMJ.js`), and a definition imported in the live app |
| Export targets: React component, JavaScript module, SVG, PNG | bundle export strings |
| npm packages `@bible-strong/avatar-web`, `@bible-strong/avatar-react`, `@bible-strong/avatar-core` | npm registry, latest `0.1.0` |
| Repository | `github.com/smontlouis/bible-strong-avatar-lab` (TypeScript, 1,048 stars, not archived) |

**Licence — CORRECTED 2026-12-01.** This section originally claimed that npm
metadata for all three packages reports `AGPL-3.0-only` and that "there is no
separate permissive licence for the packages". **Both statements are false.**
Each runtime package (`@bible-strong/avatar-web`, `avatar-core`,
`avatar-react`, version 1.3.0) ships `"license": "MIT"` in its `package.json`
and an MIT `LICENSE` file; the repository README says the same ("four
MIT-licensed npm packages render a character"). The **AGPL-3.0** licence at the
repository root covers the Studio application only. The npm version cited above
(`0.1.0`) was also out of date at the time of writing; the packages are at
1.3.0.

**Integration decision — SUPERSEDED 2026-12-01.** The original conclusion ("no
code or assets from the project are copied or linked") rested on the licence
error above. It has been replaced: the official MIT runtime is now instantiated
in both applications, and the exported avatar is rendered by that runtime rather
than by a hand-written SVG face. See
`docs/EXTRA1_AVATAR_LAB_INTEGRATION_REPORT.md` for the current state and
licence verification.

The integration consumes only the **data format**: the operator exports an
avatar definition from the Avatar Lab, and NovaControl validates and renders it
with its own SVG face. A file the user creates is user data, not a derivative of
the program. The lab's own animation tracks are explicitly **not** used —
`companionAvatarFromDefinition` reports them as ignored, and NovaControl's
procedural motion is the animation system.

**Constraint found:** the schema URL advertised inside the definition
(`https://bible-strong.app/schemas/avatar-definition-v1.json`) does not serve a
JSON schema document (it returns the Bible Strong application HTML). Validation
is therefore implemented from the bundle's published constraints and exercised
against real exported definitions, not against a fetched schema file.

---

## B. Implementation

### Files changed

| File | Change |
| --- | --- |
| `src/novacontrol/web/static/js/companion.js` (new) | the companion: one state table, expression table, procedural animation loop, avatar import/validation, motion policy, global door |
| `src/novacontrol/web/static/index.html` | `#companionStage` in the workspace sidebar; module `<script>` |
| `src/novacontrol/web/static/styles.css` | companion stage, states, controls |
| `src/novacontrol/web/static/js/render-utils.js` | `run()` reports start, result (incl. `waiting_for_approval` / `waiting_for_phone_bridge`) and error; SSE progress and app-wide completion |
| `src/novacontrol/web/static/js/voice.js` | listening, speech start/end and voice failure feed the companion |
| `src/novacontrol/web/static/app.js` | `setupCompanion()` during init |
| `tests/test_extra1_companion.py` (new) | 24 tests: runtime behaviour through the real module, asset/ID contract, wiring guards |

### How the companion connects to real state

- `run()` in `render-utils.js` is the one lifecycle every action already uses.
  It calls `NovaCompanion.onRunStart(type, loadingText)`; chat = **Thinking**,
  every other family = **Working**. On success it passes the real status so a
  plan awaiting approval holds **Waiting**; on rejection it calls
  `onRunError` → **Interrupted**, which is not cleared by a timer.
- The single SSE activity channel (`/events/stream`, `appendLiveStep`) pushes the
  real step text into **Working** and `onCompleted` for app-wide completions.
  An app-wide completion cannot settle a tab that still has a local run in
  flight (`activeRuns` counter).
- `voice.js` calls `onListening`/`onListeningEnd` from real recognition events and
  `onSpeechStart`/`onSpeechEnd` from real utterance events.
- Nothing in the companion invents progress: there is no state timer. The only
  timer is the post-success dwell that returns **Responding** to **Idle**
  (`COMPANION_RESPOND_DWELL_MS`), which presents an event that already happened.

### How the workspace integrates

The stage sits in the sidebar next to the live panels, so every tab keeps the
companion visible; the face is a real button that activates the Chat panel and
focuses its input. Existing navigation, panels and actions are untouched
(tab switching was exercised live after the companion mounted).

### Deviations

- The selected resource is integrated by **avatar-definition import**, not by
  embedding its renderer; the licence and the absent npm toolchain are the
  established blockers, documented above.
- Lab animation tracks are replaced by NovaControl's own procedural motion; the
  import reports what it ignored rather than pretending to play them.

---

## C. Runtime evidence

NovaControl was really launched (uvicorn on `127.0.0.1:8001`, preview browser
attached to that origin) and the following were observed live.

| # | Workflow | Observed |
| --- | --- | --- |
| 1 | Idle animation | `#companionBody` transform changed `scale(1.0098)` → `scale(1.0116)` over 1.2 s; eye height `ry` changed on blink. The face is animating, not static. |
| 2 | Pause motion | Clicking **Motion on** → `data-motion="paused"`, `aria-pressed="true"`, `localStorage.novacontrol.companion.motion="paused"`, body frozen at `scale(1.0000)` across 1.5 s. Clicking again resumed (`scale(0.9924`). |
| 3 | Real chat request | Sent “what is the capital of Japan?” through the Chat panel. State sequence captured by a `MutationObserver`: `idle → thinking` (detail “Thinking through your question…”) `→ responding → idle`, with the real answer “The capital of Japan is Tokyo.” rendered and the Brain card reporting `Brain mode: llm`. |
| 4 | Real approval gate | Planned “call mom” on the JARVIS **Phone** device. Sequence: `idle → working → waiting` with detail “Waiting for your approval”, while the output rendered the genuine `waiting_for_phone_bridge` pairing guidance (no device paired). |
| 5 | Real failure | Stopped the server, submitted a chat, observed `thinking → error` (“Interrupted”, detail “Failed to fetch”) with the inline error block. Server restarted afterwards. |
| 6 | Face control | From the System panel, a real click on the face activated `chatPanel` and focused `#chatInput`. |
| 7 | Avatar import | Attached a real `bible-strong/avatar-definition` file to `#companionAvatarInput`: name → “Pilot Nova”, body `#241033`, eyes `#ff8ae2`, eye geometry normalised, definition persisted, input cleared. |
| 8 | Foreign file | Attached `{"hello":"world"}`: refused with “expected the Avatar Lab schema …, found ""”, avatar unchanged. |
| 9 | Speak | Clicking **Speak** invoked the real `speakLast()` path; `speechSynthesis.speaking` was `true` immediately after the click. |
| 10 | Persistence | Reloaded the page: companion restored “Pilot Nova” (`data-avatar-source="avatar-lab"`), colours applied, motion state restored. |
| 11 | Responsiveness | Panels, chat, Explore, JARVIS and vision controls remained operable while the companion animated. |
| 12 | Voice input (live mic) | Clicking **Voice Input** did not start recognition in the preview browser (no audio device/permission), so no live **Listening** state was produced. The state is reached through the real `voice.js` hooks and is covered by tests. |

### Test results

| Command | Result |
| --- | --- |
| `pytest tests/test_extra1_companion.py -q` | 24 passed (1.2 s) |
| `pytest tests/test_web_platform.py tests/test_reduced_motion_e2e.py -q` | 46 passed, 2 skipped, 415 subtests (3.0 s) |
| `pytest tests/test_web_api.py -q` | 75 passed, 73 subtests (119.1 s) |
| `pytest tests/test_route_shape_contract.py -q` | 18 passed, 90 subtests (227.8 s) |
| `pytest tests/test_api_reference_sync.py -q` | 6 passed, 372 subtests (25.1 s) |
| `pytest tests/test_focus_rings.py -q` | 7 passed (58.1 s) |
| `python scripts/generate_api_reference.py --check` | `docs/API.md: in sync` |

The two skips are browser-driven tests whose Playwright dependency is absent in
this environment; the browser behavior they cover was exercised manually in the
live preview instead (rows 1–12). The route-shape suite is slow by construction
(it builds an application per route contract); it is split from the web-API run
so neither exceeds the harness time cap, not because either stalled.

### Re-verification (2026-11-01)

Fresh run of the real application (`uvicorn`, port 8001, cold start 34 s) in a
Chromium preview at 1440×900. The brain switch was on `scratch`, so the chat
answer came from the local engine (no Ollama call).

**Defects found and fixed.** All three were state-priority defects, not
rendering defects:

1. **App-wide frames could overwrite a local state.** `/events/stream` is
   application-wide, so another client's `explore.progress`/`command.progress`
   or completion could relabel this tab's pending approval gate, a live
   microphone, or an active utterance. `companionLocalStateHolds()`
   (waiting/listening/speaking) now guards both `onProgress` and `onCompleted`;
   a remote completion also no longer clears this tab's `error` state.
2. **Ending dictation or speech during a run claimed the work had stopped.**
   `onListeningEnd`/`onSpeechEnd` always returned to `idle`; with a local run
   still in flight they now return to `working`.
3. **Dangling documentation reference.** The module header pointed at
   `docs/EXTRA1_COMPANION.md`, which does not exist; it now points at this
   report.

Four new assertions across two new tests and two existing tests pin these (24
phase tests total, up from 22): the gate survives a remote completion, voice
states survive remote progress/completion, a remote completion does not clear a
local failure, and dictation ending mid-run restores `working`.

Live observations this run:

| # | Workflow | Observed |
| --- | --- | --- |
| 1 | Idle animation | `#companionBody` transform `scale(0.9975)` → `scale(1.0040)` over 800 ms; face 118×118 in the 268 px sidebar |
| 2 | Pause / resume | `data-motion="paused"`, `aria-pressed="true"`, label “Motion off”, stored `paused`; body frozen at `scale(1.0000)` for 900 ms; resumed and moved again |
| 3 | Real chat run | recorded sequence `idle → thinking` (“Thinking through your question…”) `→ responding → idle`; answer “The capital of Japan is Tokyo.” from **Brain mode: scratch** |
| 4 | Real approval gate | JARVIS Phone “call mom” → `working → waiting`, detail “Waiting for your approval”, with the genuine `waiting_for_phone_bridge` card |
| 5 | App-wide frames vs the gate | second browser tab ran Explore (live step “Searching for 'what is photosynthesis'…”, then completion); the first tab held `waiting` through both |
| 6 | Face control | real click → `chatPanel` active, `#chatInput` focused |
| 7 | Speak | after a real answer, `speechSynthesis.speaking === true` |
| 8 | Avatar import | a real `bible-strong/avatar-definition` file through the real `change` event: name “Verify Nova”, body `#123456`, eyes `#abcdef`, `data-avatar-source="avatar-lab"`, toast reported the ignored `animations`, input cleared, **restored after reload** |
| 9 | Foreign file | `{"hello":"world"}` refused with the schema reason; name and colours unchanged |
| 10 | Workspace usability | Chat, JARVIS (Phone plan) and Explore all operated while the companion animated; layout checked at 1440×900 and in the narrow top-deck form |

The imported test avatar was removed from browser storage afterwards; the page
was reloaded to the built-in **Nova** (`#0b2242`, idle, motion on). The preview
server was stopped after the checks.

### Remaining unverified

- Live microphone acquisition (environment has no audio input for the preview
  browser). The wiring is tested; the live state was not observed.
- Audibility of speech output: the engine accepted the utterance, but a headless
  preview has no audio output to confirm sound.

These are environment limits, not implementation gaps; they are the only
observations the runtime could not produce.

---

## D. Binary acceptance scorecard

| # | Required behavior | Verification | Result | Status |
| --- | --- | --- | --- | --- |
| 1 | Companion renders in the running application | live: stage visible in the sidebar on the real app | rendered, visible, non-zero box | **PASS** |
| 2 | Companion genuinely animates | live: body scale and eye height sampled over 1.2 s | continuous motion; frozen only when paused | **PASS** |
| 3 | Idle state | live: initial state and after every run settles | `idle` with “Idle” label | **PASS** |
| 4 | Listening state driven by real voice events | code: `voice.js` `onstart` → `onListening`; test: state table + wiring guard. Live mic unavailable | state exists and is wired to the real recognition lifecycle; live mic not exercised | **PASS** (live limitation stated) |
| 5 | Thinking/processing from a real assistant request | live: real chat request | `thinking` with the run's loading text, then real answer | **PASS** |
| 6 | Working state with live step detail | live: real phone plan run; code: SSE `onProgress` writes the real step | `working` observed on run start; progress text path tested | **PASS** |
| 7 | Waiting state from a real approval gate | live: `waiting_for_phone_bridge` plan | `waiting`, detail “Waiting for your approval” | **PASS** |
| 8 | Responding on real completion | live: chat completion sequence | `responding` then dwell back to `idle` | **PASS** |
| 9 | Error/interrupted on real failure, held | live: request with the server down | `error`, detail “Failed to fetch”; not timer-cleared | **PASS** |
| 10 | No fabricated progress or simulated activity | code: only `run()`, SSE and voice events call the door; test forbids a state timer | no independent state timer exists | **PASS** |
| 11 | Integrated into the real workspace; other functions accessible | live: sidebar stage + panel switching + chat/Explore/JARVIS use with the stage mounted | existing UI fully usable | **PASS** |
| 12 | Pause/resume motion control | live: click both directions, storage, frozen frames | paused freezes; resumed animates; persists | **PASS** |
| 13 | Face opens Chat and focuses the composer | live: click from System panel | `chatPanel` active, `chatInput` focused | **PASS** |
| 14 | Speak reads the last real answer | live: click with a real answer present | real `speakLast()` path invoked, utterance accepted | **PASS** (audibility unverifiable here) |
| 15 | Avatar Lab definition import | live: real file through the real input | applied, persisted, foreign file refused with a reason | **PASS** |
| 16 | Resource assessed; licence verified; nothing unlicensed copied | registries + GitHub API + bundle inspection | ~~AGPL-3.0-only confirmed; data-only integration~~ **CORRECTED 2026-12-01: runtime packages are MIT; data + official runtime integrated, Studio (AGPL) excluded** | **PASS** (rationale superseded) |
| 17 | Responsive with animations/background work | live: interactions during animation and while runs were in flight | no blocking or lost controls | **PASS** (not benchmarked) |
| 18 | No regression in the surrounding suites | tests above | all green | **PASS** |

---

## E. Overall verdict

- In-scope objectives: **18**
- PASS: **18**
- NOT PASS: **0**
- **Overall: PASS**

Qualifications, stated rather than hidden:

1. **Listening was not observed live** because the preview browser has no
   microphone. The state and its wiring are covered by the module tests; the
   runtime row could not be produced.
2. **Speech audibility was not confirmed**; the real speech path was invoked and
   the engine accepted the utterance.
3. ~~The Avatar Lab is integrated through its **exported definition format**,
   not its AGPL-3.0-only code.~~ **Corrected 2026-12-01:** the runtime packages
   are MIT, so both the exported file *and* the official runtime are integrated;
   only the AGPL Studio is excluded. See
   `docs/EXTRA1_AVATAR_LAB_INTEGRATION_REPORT.md`.

The report's claims distinguish live observation (section C, rows 1–12) from
automated tests (section C, test table) and code inspection. No criterion above
rests on a test alone except where explicitly marked.

Re-verification on 2026-11-01 kept all 18 objectives PASS. It also found and
fixed three state-priority defects the original scorecard could not distinguish
(a remote frame could relabel a local gate or voice state; ending dictation
during a run claimed the work stopped). Remaining, non-blocking issues, stated
rather than hidden:

1. The manual **Motion** control still reads “Motion on” when the OS
   reduced-motion preference is what stopped ambient animation. The button
   reflects only the manual toggle; the OS preference itself is honored, and
   state changes still repaint the face.
2. An imported avatar can be replaced but not reset from the UI. Clearing the
   stored definition (or importing another) is the current way back to built-in
   Nova.

Neither issue affects any of the 18 objectives.

---

## Addendum — 2026-12-01 experience transformation

Extra 1 was rebuilt and verified live. The companion is now an angular
holographic operator painted from one geometry into both the compact card and
the large workspace portrait. The workspace contains a real conversation over
the same `/ask` brain as Chat, deterministic explanations of the selected
Atrium facility, a live `/system/health` answer, an attention answer derived
from `NovaAtrium.summary()`, session-only history, a visible Mic control and the
real operation timeline.

- Twelve states are entered by real events and remain visually and textually
distinct; approval, uncertainty, cancellation and failure are never shown as
success.
- Outcome gating, app-wide activity isolation, avatar import/rejection, focus
  handling and reduced motion are unchanged in intent and still pinned.
- 34 tests pass (including new conversation, health, facility, attention and
  voice-transcript tests). `mypy src/novacontrol/web` passes; `node --check`
  passes for `companion.js` and `voice.js`.
- Evidence: 12 state captures, real conversation and facility-explain captures,
  reduced motion, 160% zoom, five responsive widths, and four before captures in
  `docs/evidence/extra1-extra2-experience-transformation-2026-11-30/`.
- Remaining limits: microphone audio and speech output were not heard, the
  conversation is session-only, no screen-reader pass was run. See
  `LIMITATIONS.md`. The weighted score is **9.0/10**, not 10/10.

## Independent audit correction — 2026-12-01

An independent audit re-measured Extra 1 live and found one truthful-feedback
defect, now fixed: the workspace note and the earlier transformation report
implied the conversation would not survive a reload. The conversation is stored
in `sessionStorage` (`novacontrol.companion.chat`), so it **does** survive a
reload and is lost when the tab closes. The chat note now says exactly that, and
`test_the_conversation_states_where_it_is_kept` pins it. The earlier
`LIMITATIONS.md` claim "Reloading clears the companion conversation by design"
is incorrect and is superseded by this note.

Measured live: a real `/ask` question returned "The result of 2+2 is 4."; the
facility brief read the live Vision `DEGRADED — OCR only` state; a real offline
window produced "That request failed: Failed to fetch. Nothing was executed."
with an `ERROR` companion state; eight distinct states were captured. The suite
is now **35 tests**, all passing (the transcription banner above says 34).

Not verified: microphone capture and audible speech, screen-reader output, real
browser zoom, and a long live operation. Full evidence and the separate score
(8.7) are in
`docs/evidence/extra1-extra2-independent-audit-2026-12-01/AUDIT_REPORT.md`.
Extra 1 is conditionally accepted, not fully accepted.

## Functional completion addendum — 2026-12-06

Visual appearance and the five controls were not changed. The remaining functional gaps from the obsidian-sentinel pass were closed:

- **Automatic sleeping and waking (PASS).** `companion.js` now sleeps the stationary NOVA from the page's real `visibilitychange` lifecycle (with `pageshow` and window `focus` as reconciliations for a host that hides the view silently), and wakes her on the way back. It is not a timer: a local run in flight, any working state, a live microphone, a spoken answer and the approval gate all outrank sleep; a duplicate hidden event is ignored; any real state event clears the sleep; and waking restores the state she slept from. A page opened in a background tab sleeps from its first visibility read. Motion OFF and reduced motion are untouched. `sleeping` was added to the transitions of `success`, `uncertainty`, `error` and `cancelled`, which can now sleep legitimately. Verified live with genuine browser tab switches (see Real-device acceptance below): `success` with Motion OFF → `Sleeping` with card and panel still paused → restored on return.
- **Speak (PASS).** The control drives the real `window.speechSynthesis` path and its `onstart`/`onend` callbacks set the visible state. A browser that reports a voice but never starts playback used to leave the control silently "successful"; `voice.js` now handles `utterance.onerror` and runs a 1.6 s start watchdog that reports `Speech did not start` with an operator-facing notice (verified live with `speak()` stubbed so no device was touched). Audible output was then confirmed on the machine (see Real-device acceptance below); the procedure is step-by-step in §10.2 of `docs/STATIONARY_NOVA_OBSIDIAN_SENTINEL_2026-12-05.md`.
- **Avatar Lab failure (resolved, test only).** `test_reduced_motion_is_respected` required a literal line in the roaming bridge that the bridge deliberately replaced with an `exploreAllowed()` gate; the roaming companion was left untouched and the test now asserts that real gate (and that the stored preference is not overwritten).

Tests: `tests/test_extra1_companion.py` 38 passed / 18 subtests; `tests/test_extra1_avatar_lab.py` 24 passed / 62 subtests; `node --check` on `companion.js` and `voice.js`; `compileall` clean. Live sweep at 1440/1180/390/320 px: five controls present and inside the card, no horizontal overflow, core inside its stage, no duplicate SVG ids, no console errors. No commit, push, reset, stash, revert or deploy was performed; NovaMarket, Explore, navigation and the roaming companion files were not touched.

## Real-device acceptance — 2026-12-06

Genuine browser tab switches (a second real tab opened and closed; no simulated visibility event) close the sleep/wake item as **PASS**: `success` with Motion OFF → `Sleeping` (card and panel still paused) → `Idle` after the success dwell expired; held `error` → `Sleeping` → exact `error`; and `executing` (run in flight), `listening`, `speaking` and `waiting_for_approval` were never interrupted in either direction.

Spoken output is **PASS**. With a real `/ask` answer as the last message, **Speak** produced a real utterance the engine rendered (`start` 941 ms, nine `boundary` events to character 25, `end` 3,702 ms, state `success → speaking → idle`), and the default Windows output endpoint (`Speakers`, active, 2 ch, 40 %, unmuted) measured peak `0.999924` with 50/100 samples above the audibility threshold during the utterance versus `0.000000` and 0/100 in a silent control window. Audio therefore reached the laptop's own output, and the operator at the machine confirmed hearing it ("yeah i can hear the audio it spoke"), so the requirement is PASS.

A real defect was found by that run and fixed: a stale `Speech did not start` notice persisted through a later successful utterance. Voice notices are now cleared when an utterance is issued and on `onstart`. Tests remain 62 passed / 80 subtests; `node --check` clean. Evidence: `docs/evidence/stationary-nova-sentinel-2026-12-05/device-acceptance-2026-12-06.md`.

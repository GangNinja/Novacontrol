# Extra 1 & Extra 2 — remediation and acceptance report (2026-11-30)

Scope: the animated companion / workspace (Extra 1) and the Atrium isometric
infrastructure map (Extra 2) of NovaControl, only. NovaMarket and unrelated
NovaControl phases were not modified. Nothing was committed, pushed, deployed,
reset, stashed or reverted; the pre-existing modified tree is preserved.


> **Current status — 2026-12-01.** This remediation (2026-11-30) is historical.
> The experience transformation that followed is recorded in
> `docs/evidence/extra1-extra2-experience-transformation-2026-11-30/` with new
> before/after captures, 34 Extra 1 tests, 23 Extra 2 tests, and separate scores
> of **9.0/10** (Extra 1) and **8.9/10** (Extra 2). No 10/10 is claimed.

Evidence for every claim here is in
`docs/evidence/extra1-extra2-remediation-2026-11-30/` (command logs plus
`live-checks.md`). Earlier acceptance reports and evidence were left untouched.

## What changed

| File | Change |
| --- | --- |
| `static/js/companion.js` | 12-state table and transition contract; state mapping from `NovaActivity`; success gated by run outcome; `waiting_for_approval`, uncertainty, cancellation; companion workspace drawer (timeline, context, elapsed, transport) persisted under `novacontrol.companion.timeline` |
| `static/js/activity-state.js` | read-only `snapshot()` exposed on `window.NovaActivity` (one activity source, no second store) |
| `static/js/render-utils.js` | `runOutcome(data)` classifies only explicit backend fields; the companion receives the outcome instead of a bare `waiting` flag |
| `static/index.html` | companion DETAILS button + drawer markup; Atrium selection detail panel (`#isoDetail*`) for Extra 2 |
| `static/styles.css` | companion drawer/state styles; Atrium layout, detail and pipeline styles, reduced-motion rule |
| `static/js/isometric.js` | rewritten: 11 real facilities with component/endpoints/dependencies, 7-state facility model, 9 documented pipelines, selection + detail panel, activity-driven flows, Escape/aria-pressed, `NovaAtrium.selection()` for the companion |
| `tests/test_extra1_companion.py` | harness rewritten for the 12 states, outcome gating, activity mapping and the drawer |
| `tests/test_extra2_isometric.py` | harness rewritten for selection/detail/open, facility states and pipeline animation; asset tests for both tables |

## Requirement status

### Extra 1 — animated companion

| Requirement | Status | Evidence |
| --- | --- | --- |
| Twelve states: IDLE, LISTENING, THINKING, ANALYZING, PLANNING, WAITING_FOR_APPROVAL, EXECUTING, SPEAKING, SUCCESS, UNCERTAINTY, ERROR, CANCELLED | PASS | `test_the_twelve_states_and_their_transitions_are_declared`; DOM labels driven by `companionSetState` |
| Every state entered from a real event, no decorative timer | PASS | run start/result/error, SSE progress, `NovaActivity` views, mic/speech events; exactly one dwell timer and it follows real success (`test_the_companion_is_driven_by_real_events_not_a_state_timer`) |
| SUCCESS never shown when nothing ran / partly ran / unverified | PASS | `runOutcome` + `test_outcomes_are_gated_by_what_the_run_really_produced` (executed:false, partial, verified:false, failed, cancelled) |
| WAITING_FOR_APPROVAL holds against other clients' events | PASS | `test_a_plan_awaiting_approval_holds_the_waiting_state` |
| UNCERTAINTY from unknown activity, ERROR and CANCELLED distinct | PASS | `test_every_activity_state_maps_onto_a_companion_state`; abort → CANCELLED |
| Conversation context | PASS | drawer context card from `novacontrol.chatHistory`; live check showed Atrium + conversation context |
| Operation timeline | PASS | real `NovaActivity.snapshot()` entries, persisted in `sessionStorage`; live check rendered a real completed operation |
| Current operation + elapsed time | PARTIAL | elapsed is computed from the real `main.startedAt`; it was not observed live because no run was in flight during the check, and no test asserts the formatted string |
| Cancellation | PARTIAL | the CANCELLED state path is real (aborted run, server `task.cancelled`); there is no cancel button because the backend exposes no cancel endpoint for a chat request, and none was invented |
| Voice | PARTIAL | listening/speaking states are driven by the real `voice.js` and `speechSynthesis` callbacks (tests); microphone capture and audible speech cannot be verified in this environment |
| Streaming chat responses | NOT APPLICABLE | `/ask` returns one JSON envelope; no streaming endpoint exists and none was simulated |

### Extra 2 — Atrium infrastructure map

| Requirement | Status | Evidence |
| --- | --- | --- |
| Facilities | PASS (documented deviation) | 11 real workspaces, not the brief's 8; the brief permits correction when the architecture differs (see below) |
| Seven-state facility model (ONLINE, IDLE, BUSY, DEGRADED, OFFLINE, ERROR, UNKNOWN) | PASS | `isoFacilityState`; pure badge tests plus live chips (Vision DEGRADED, Build IDLE, Explore UNKNOWN) |
| Nine pipelines | PASS | `ISO_PIPELINES` — 9 flows, each with real endpoints, tested for real facility endpoints and unique direction |
| Pipelines animate only from real activity | PARTIAL | 5 (ask, research, command, verify, learning) animate from `NovaActivity` source+state pairs; 4 (forge, vision, phone, models) publish no activity event, stay static and say so in their detail text |
| Selection + detail panel (component, activity, endpoints, dependencies, pipelines) | PASS | automated and live (Chat panel values captured in `live-checks.md`) |
| Navigation | PASS | "Open workspace" performs the sidebar's own nav click; live check opened `#chatPanel`; unknown target refused with a toast |
| Keyboard access | PARTIAL | real `<button>`s with `aria-pressed`, Enter/Space and Escape wired and pinned by the harness; Tab traversal was not performed manually |
| Status truthfulness | PASS | failed `/status` → ERROR for metered, UNKNOWN for unmetered; live chips show UNKNOWN for unmetered workspaces |
| Lazy Hairline figures with honest failure path | PASS | 11 figures mounted live; failed/partial imports reported and navigation retained (tests) |
| Poll lifecycle (hidden tab pause, stop on leave) | PASS | tests for hidden/visible and deactivation |

### Verification commands

| Check | Result |
| --- | --- |
| `pytest tests/test_extra1_companion.py tests/test_extra2_isometric.py` | **PASS** — 54 passed, 46 subtests |
| Regression: `tests/test_web_platform.py`, `test_web_api.py`, `test_extra4_orbs.py`, `test_progress_pacing.py`, `test_event_correlation.py` | **PASS** — 160 passed, 787 subtests |
| `mypy src/novacontrol/web` | **PASS** — no issues |
| `mypy src` | **FAIL** — one pre-existing error at `src/novacontrol/explore/synthesizer.py:288` in another session's uncommitted file; not touched here |
| `node --check` on the three changed/consumed scripts | **PASS** |
| `ruff check` on the two rewritten tests | **PARTIAL** — 28 E501 (long fixture/assertion lines); no other rule findings. The repository's tests already carry 1178 ruff findings and CI runs mypy, not ruff |
| TypeScript / bundler build | **NOT APPLICABLE** — the web surface is plain static ES modules; no TS or build step exists |
| Live browser check | **PASS** for Atrium, selection, navigation, drawer; see limitations |

## Quality scores (self-assessed, evidence above)

### Extra 1 — animated companion and workspace

| Dimension | Score | Basis |
| --- | --- | --- |
| Functional coverage | 9.0 / 10 | all 12 states, outcome gating, drawer, timeline, context, voice hooks |
| Backend integration | 8.5 / 10 | one activity adapter, real run hooks; no invented streaming or cancel endpoint |
| State truthfulness | 9.5 / 10 | success/uncertainty/error decided only from explicit fields; error and approval gates hold |
| UI / UX | 8.0 / 10 | legible state chip, drawer, timeline; only DOM-verified, not visually reviewed |
| Tests and evidence | 8.5 / 10 | 29 companion tests (7 subtests) incl. multi-event contract; elapsed/cancel UI not asserted |
| Production readiness | 7.5 / 10 | live mic/speech unverified; full mypy blocked by an unrelated file |
| **Overall** | **8.5 / 10** | |

### Extra 2 — Atrium map

| Dimension | Score | Basis |
| --- | --- | --- |
| Functional coverage | 8.0 / 10 | 11 facilities, detail panel, 9 pipelines; 4 pipelines are static by design |
| Backend integration | 8.5 / 10 | real `/status`, `/novaforge/status`, real endpoints per facility and pipeline; no fake metrics |
| State truthfulness | 9.5 / 10 | UNKNOWN for unmetered, ERROR on failed reads, no invented BUSY/idle |
| UI / UX | 8.0 / 10 | map + side panel, flow labels on activity; only DOM-verified |
| Tests and evidence | 8.5 / 10 | 25 tests (39 subtests) incl. pipeline source/state gating and asset tables |
| Production readiness | 7.5 / 10 | live flows not observed during a real run; Tab traversal not manual |
| **Overall** | **8.3 / 10** | |

## Documented deviation from the brief

The Extra 2 brief named 8 facilities and 9 pipelines. The real NovaControl
shell exposes 11 workspaces (Command Center, Chat, Explore, J.A.R.V.I.S,
Vision, NovaForge, Build, Learn, System, Settings, CLI). Inventing or hiding
workspaces would misrepresent the product, so the map keeps all 11 real ones
and documents 9 real data flows between them. Settings is a facility but joins
no pipeline, because nothing streams through it.

## Known limitations

1. Live microphone capture and speech audibility were not verified.
2. Pipeline animation was verified by driving the real `NovaActivity` adapter in
   the DOM harness; no long chat/research/command run was started in the browser
   during this check, so no flow was watched animating on screen.
3. Elapsed-time text and Tab traversal of the map were not exercised manually.
4. `mypy src` fails on `src/novacontrol/explore/synthesizer.py` (pre-existing,
   uncommitted, outside this scope). `mypy src/novacontrol/web` passes.
5. `ruff` reports line-length findings in the two rewritten test files; CI does
   not run ruff.
6. NovaMarket was only checked for reachability (5176 web, 8021 API; its
   `/market/overview` correctly requires auth, 401 without a token). No
   NovaMarket behaviour was changed or verified beyond that.

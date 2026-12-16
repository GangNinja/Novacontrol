# Extra 1 — NOVA companion remediation report

Date: 2026-11-30
Scope: **Extra 1 only** (animated companion & interactive workspace). The approved visual design, the compact sidebar card, the expanded workspace layout, the dashboard/navigation and Extra 2 Atrium were not redesigned.
Verification class: real backend + real browser run, plus automated tests. No commit, push, deploy, reset, clean, stash or revert was performed.

---

## 1. What was inspected

Read before changing anything:

- `web/src/companion/model.ts` — the 9-state model, transitions, motion table, `signalForApi`, `signalForDomainEvent`, `signalForSnapshot`.
- `web/src/companion/store.ts` — the companion's event/state owner.
- `web/src/companion/conversation.ts` — intent recognition and grounded replies.
- `web/src/companion/Companion.tsx` — dock, workspace, composer, timeline, autonomy controls.
- `web/src/api.ts` — the observed request lifecycle (`observe`).
- `web/src/extras.css` — all companion styling, motion and reduced-motion rules.
- NovaMarket's real architecture: `POST /market/discovery/cycle`, `GET /market/discovery/status`, `GET /market/overview`, `GET /market/risk/gate`, `GET /market/autonomy/status`, `POST /market/autonomy/{pause|resume|stop}`, `POST /events/session`, `GET /events/stream`.

No parallel execution engine was added. The companion reads the same API client, the same SSE channel, the same discovery route and the same autonomy gate the rest of the workspace uses.

---

## 2. Before / after functional comparison

| Capability | Before this remediation | After |
| --- | --- | --- |
| Companion states | Fixed set of labels; several states only restyled text | 9 real states (`idle, listening, thinking, analyzing, executing, speaking, success, uncertainty, error`) driven by request lifecycle, SSE events, snapshots, voice events and operator focus; success is only reachable from real work, never from speaking/idle |
| Animation | Pulses tied to a CSS class | Per-state motion table (`voice` motion for speaking, scan for analyzing, etc.) with reduced-motion fallback |
| Conversation | Suggested prompts + a canned reply | Intent-aware replies built from the live snapshot, latest operations, discovery status/history and navigation actions; Enter sends, Shift+Enter newline; persisted history; confirm-gated clear |
| Context | Static workspace name | Live lifecycle/session/health, overview freshness, alerts, risk gate, discovery cycles, current page scope, keyboard/reduced-motion hints |
| Execution | "Run discovery" changed a label | Real `POST /market/discovery/cycle` through the observed API client, real cycle id/status, real candidates count when reported, honest "not reported" when absent |
| Timeline | Decorative rows | Real operations grouped by operation id with timestamps and `RUNNING/WAITING/COMPLETED/FAILED/CANCELLED` chips, persisted per tab, deduped, reconciled with `/market/discovery/status` history |
| Cancellation | None | `AbortController` per companion request; the UI records a **client-side cancellation** and says so |
| Persistence | None | Conversation (localStorage), timeline (sessionStorage), spoken-replies preference |
| Voice | Buttons that only toggled state text | Web Speech recognition/synthesis wired to real events, honest unsupported/error reporting, speech cleanup on unmount |
| Reliability | Could show success without a running task | Fixed two live defects (see §4): background SSE stealing a running operation's state, and the idle settle during a running companion request |

---

## 3. Capability acceptance

Legend: **PASS** = exercised on the real running app or fully covered by executable tests where live exercise is impossible; **PARTIAL** = implemented and partly observed, with a named gap; **FAIL** = broken; **NOT VERIFIED** = no honest evidence.

| # | Capability | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Approved visual design preserved (dock, workspace, dashboard, nav, Atrium) | **PASS** | Only the companion modules, `web/src/extras.css` and `web/src/api.ts` were changed for Extra 1; no dashboard, navigation or Atrium file was edited by this work. Screenshots `11`, `02`, `09`, `12`, `13`, `14` |
| 2 | Nine expressive states, meaningful reactions | **PARTIAL** | 9 states implemented and tested. Observed live: IDLE, LISTENING, ANALYZING, SPEAKING, SUCCESS, ERROR, UNCERTAINTY (screenshots `02`, `09`, `11`, `12`, `14`; SUCCESS via DOM at 12:19:53). THINKING and EXECUTING are covered by tests but were not held long enough live to capture (reads finish in <1 s; no test mutation was performed) |
| 3 | Genuine event-driven transitions | **PASS** | Live SSE (`/events/stream` open) + observed request lifecycle + `/market/discovery/status` reconciliation; discovery `ANALYZING → SUCCESS`, backend loss `→ ERROR`, recovery `→ IDLE` |
| 4 | Text conversation (send, newline, loading, history, clear, errors) | **PASS** | Real typed questions answered from live endpoints (screenshots `03`, `12`); history survived reload with 13 messages; Clear shows a confirm with a working "Keep"; Enter submits (`preview_type … pressEnter`) |
| 5 | Real NovaControl/NovaMarket context awareness | **PASS** | Replies cite `/market/overview`, `/market/risk/gate`, discovery cycles and real operation timestamps; "Open risk management" action navigated to `#/risk` |
| 6 | Execution architecture integration (no competing engine) | **PASS** | Same `apiPost`/`apiGet` client (with `observe`), same SSE session/channel, same discovery and autonomy routes; no new task store, scheduler or planner |
| 7 | Live activity timeline | **PASS** | 6 persisted groups after reload with `RUNNING/COMPLETED/CANCELLED/FAILED`, real durations (`200 · 2359 ms`), cycle ids, grouped per operation, no duplicates after reload/reconnect |
| 8 | Interactive workspace | **PASS** | Run discovery (real 41 s cycle), Refresh live state (real 839 ms GET), Cancel request, Clear with confirm, Dismiss held failure, Autonomy controls, navigation action — every visible control performs its advertised function |
| 9 | Correct approval / execution feedback | **PARTIAL** | Zero-action and partial results never claim completion (discovery "CANDIDATES not reported"); 403-on-write → `waiting` + approval card is implemented and tested. **No live approval-pending case was reachable**: on loopback the admin bearer satisfies `_local_admin_authorized` for operator checks and NovaMarket exposes no order-approval endpoint to the companion. Authorization was not weakened to force one |
| 10 | Voice interaction | **PARTIAL** | Speech **output** observed live (`SPEAKING`, real utterance start, screenshot `12`). Speech **input** pipeline is wired, but this Chromium's recognizer returned `network`: the companion showed "The speech service could not be reached." and did not fabricate a transcript or a listening success. Audibility of playback was not captured |
| 11 | Reliability and lifecycle | **PASS** | Teardown stops recognition/speech and clears timers; SSE unsubscribes; timeline marks interrupted `RUNNING` operations `CANCELLED` on reload; conversation/timeline restored after reload; both false-success defects found live were fixed and re-verified |
| 12 | Existing application + Extra 2 regression | **PASS** | `tsc -b` exit 0, `vite build` exit 0, 123/123 web tests (Extra 1 + Extra 2 Atrium coverage); no dashboard/nav/Atrium files edited |

Overall: **9 PASS, 3 PARTIAL, 0 FAIL, 0 NOT VERIFIED**. This is **not** a 10/10 claim; capabilities 2, 9 and 10 carry the gaps described above.

---

## 4. Defects found during live verification (and fixed)

These were found by running the app, not by reading code:

1. **Background SSE declared a running task successful.** With a discovery `POST` in flight, an unrelated `novamarket.data.available` event moved the face to SUCCESS ("Market data is available again") while the request was still pending (captured in `04-discovery-analyzing.png`).
   Fix: a companion-owned operation now records its stage (`activeCompanionStage`), and a domain event from another desk stage is recorded as a live fact but cannot change the face or complete the operation.
   Re-verified: the next run stayed `ANALYZING` for 12+ seconds and reached `SUCCESS` only when the POST resolved (`cyc_3997d28618978019` at 12:15:39).

2. **The success hold could expire into IDLE while work was still running.** The timeline showed `NM-05 discovery cycle RUNNING` while the current-operation panel said "Desk idle".
   Fix: the idle settle is refused while any cancellable companion request exists, and the panel heading shows "Working" for an in-flight request.
   Re-verified: `09-analyzing-live.png` shows `ANALYZING` + "Working" + a `RUNNING` timeline chip.

3. **Model label mismatch.** The signal model was labelled "8 states" while nine states exist. It now renders `COMPANION_STATE_ORDER.length` (9).

4. **Cancellation copy was vague.** The sidebar note now states exactly what cancellation does: it stops this client's request, is recorded as cancelled, and never claims the backend stopped.

---

## 5. Live evidence (chronological)

All times 30 Nov 2026, real backend on `127.0.0.1:8021`, Chromium preview on `127.0.0.1:5176`.

| Time | Observed |
| --- | --- |
| 12:11:11 | SSE "Market-data freshness changed" recorded in the timeline |
| 12:11:15 | SSE `data.available` → SUCCESS, then IDLE after the hold |
| 12:11:30 | "Run discovery." → `analyzing`, `POST /market/discovery/cycle` pending |
| 12:12:16 | Cancel → timeline `CANCELLED`, reply explains the server may still finish |
| 12:14:58–12:15:39 | Second run: `ANALYZING` (guarded) → `SUCCESS`, `cyc_3997d28618978019`, candidates not reported |
| 12:17:03 | Third run completed, `cyc_7e5c8ba6dda879a2` |
| 12:19:53 | Fourth run, `cyc_f0ba749126c47a1a`; DOM: dialog "NOVA SUCCESS", heading "NOVA SUCCESS" |
| ~12:21 | Spoken replies on; "Check the risk gate" answered from `/market/risk/gate`; face `SPEAKING` |
| 12:22:13 | Reload: 13 conversation messages and 6 timeline groups restored, no duplicates |
| 12:23:44 / 12:26:50 | Backend stopped → ERROR, held failure "Live desk link unavailable", event stream unavailable, no fake success |
| 12:30:20 | Backend restarted → `GET market overview 200 · 839 ms`, error cleared, face IDLE |

Machine-readable copy: `docs/extra1-companion-remediation-2026-11-30/live-observations.json`.

### Screenshots in `docs/extra1-companion-remediation-2026-11-30/`

- `01-compact-nova-dock.png` — dashboard at 1440×900 with the approved compact card (early capture).
- `02-expanded-workspace-idle.png` — expanded workspace, context card, prompts, voice buttons, timeline.
- `03-conversation-what-are-you-doing.png` — grounded answer with the base it used.
- `04-discovery-analyzing.png` — pending real POST (`waiting for the backend`); also the capture of defect #1.
- `05-discovery-result.png` — discovery completed, facts card, timeline group.
- `06-discovery-cancelled.png` — real cancellation, CANCELLED chip, honest reply.
- `07-discovery-completed-success.png` — completed cycle facts (`STATUS ok`, `CANDIDATES not reported`, real cycle id); state had already returned to idle when the frame was captured.
- `09-analyzing-live.png` — `ANALYZING` + "Working" + RUNNING timeline while the POST was in flight (after the guard fix).
- `10-success-live.png` — post-success workspace (idle by capture time; the SUCCESS state itself was read from the DOM at 12:19:53).
- `11-voice-input-unavailable.png` — honest voice-input failure surface; compact dock visible.
- `12-speaking-live.png` — `SPEAKING` state with the real risk-gate answer and `VOICE speaking`.
- `13-restored-after-reload.png` — conversation and timeline restored after reload.
- `14-error-backend-down.png` — `ERROR` with held failure and unavailable event stream.

Note on frames `07`, `10`: the SUCCESS hold is 6.5 s and the screenshot round-trip exceeded it, so those PNGs show the post-hold idle state. The SUCCESS state is evidenced by the accessibility snapshot recorded in `live-observations.json` (dialog name "NOVA SUCCESS", detail `Confirmed: Discovery ok · cyc_f0ba749126c47a1a`, 12:19:53).

---

## 6. Tests actually run

```
cd novamarket/web
node --test --test-reporter=tap tests/extras.test.ts tests/companion-remediation.test.ts
# tests 123 / pass 123 / fail 0 / cancelled 0 / skipped 0   (exit 0)

npx tsc -b        # exit 0
npx vite build    # exit 0 (chunk-size warning only), built in 16.20s
```

Coverage added or updated for Extra 1:

- Every state and transition (9 states, success only from work states, speaking/idle cannot succeed).
- Domain-event mapping and the guard that prevents an unrelated event from completing a running operation.
- Activity grouping, status labels, dedupe, `interruptTimeline`, discovery-cycle merge, summary counts.
- 403 on a write → `waiting` + approval detail, never success; zero-action and partial results.
- Conversation intents (what are you doing, latest operation, workspace brief, needs attention, risk gate, discovery, voice help) and grounded/cautious answers.
- Persistence keys, cancellation recording, voice capability detection and honest unavailable text.
- Store/UI invariants: one discovery caller in the store, `observe:false` on the discovery POST, single EventSource, cleanup on unmount, confirm-gated clear.
- Reduced-motion coverage includes the new composer tool buttons; Enter/Shift+Enter contract.

Test type disclosure: these tests exercise the real model/activity/conversation modules and inspect the real store/UI source for the wiring invariants; they do not boot a browser SSE connection. Production integration (real SSE, real discovery POST, real cancellation, real load failure and recovery) was established by the live run above.

---

## 7. Remaining limitations

1. **Voice input is not proven end-to-end here.** The preview Chromium's recognition service returned `network`; the UI reported that honestly. On a machine/browser with a working recognizer the same path is used (final transcript → composer → send). Text interaction is unaffected.
2. **Voice output start is proven, audibility is not.** `SPEAKING` came from the real utterance `onstart`; no audio capture was made.
3. **Approval-pending is test-only in this environment.** The autonomy operator gate accepts the admin bearer on loopback by design, so a 403 cannot be produced from the shipped UI without weakening auth; NovaMarket has no order-approval endpoint for the companion to surface. No weakening was done.
4. **EXECUTING was not exercised live.** It requires an observed write. Deliberately no autonomy pause/stop or order/watchlist mutation was performed during evidence capture; the transition is covered by tests.
5. **Discovery cancellation is client-side.** The backend cycle may finish after the client aborts; the UI states this instead of claiming a server stop. The real cycle takes ~40 s and reports no progress percentage, so none is shown.
6. **THINKING is short-lived** on this desk (reads answer in under a second), so it was not captured as a still frame; it is the state used by every observed read in the timeline.
7. The voice-input error note persists until another voice action; it is not cleared by a successful speech-synthesis reply.

---

## 8. Files changed for Extra 1

- `web/src/companion/model.ts` — 9th state, transitions, signal fields, 403 waiting, domain-event rules.
- `web/src/companion/activity.ts` (new) — operation grouping, statuses, dedupe, interruption, discovery merge.
- `web/src/companion/voice.ts` (new) — Web Speech adapter, capability detection, honest error text, cancelable speech.
- `web/src/companion/conversation.ts` — activity-aware replies, discovery/voice intents, navigation actions.
- `web/src/companion/store.ts` — persistent conversation/timeline, operations, discovery run/cancel, 403 approval, stage guard, reconciliation, teardown.
- `web/src/companion/Companion.tsx` — microphone and spoken-replies controls, cancel, approval card, grouped timeline, confirm-gated clear, "Working" state.
- `web/src/extras.css` — speaking/voice/timeline/chip/approval/tool styles; reduced motion extended.
- `web/src/api.ts` — `apiPost` `observe` option so the companion's own discovery call creates one operation.
- `web/tests/companion-remediation.test.ts` (new), `web/tests/extras.test.ts` (updated assertions).
- `docs/extra1-companion-remediation-2026-11-30/` — this remediation's evidence (earlier Extra 1/Extra 2 evidence untouched).
- `novamarket/.runtime/start-extra1-backend.sh` — local evidence-run helper (runtime dir, not shipped).

---

## 9. Reproduction

```
# backend (dedicated operator credential, distinct from the admin key)
cd novamarket
bash .runtime/start-extra1-backend.sh

# frontend
cd web
NOVAMARKET_API_ORIGIN=http://127.0.0.1:8021 NOVACONTROL_ADMIN_TOKEN=$(cat ../.runtime/admin-token) npx vite --host 127.0.0.1 --port 5176 --strictPort

# checks
node --test --test-reporter=tap tests/extras.test.ts tests/companion-remediation.test.ts
npx tsc -b && npx vite build
```

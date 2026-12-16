# Extra 1 — NOVA Companion Redesign Acceptance Report

**Date:** 2026-11-29  
**Worktree:** `novamarket` (`feature/novamarket`, uncommitted)  
**Baseline:** Extra 1 was assessed at **2/10**; Extra 2 was at 7/10 and was not touched before this report.  
**Verdict:** **PARTIAL — ready for operator review, not 10/10.** Provisional score **8.7/10**. The character, grounded console and workspace are implemented and exercised live; four of the eight states were observed end-to-end, the other four are covered by the reducer/contract tests and could not be produced without a real mutation or event.

## What changed

- Replaced the small generic companion with an original NOVA character: crest, signal antennae, visor, gaze/brow/mouth expressions, shoulder mantle, core and orbital scan layers. No third-party character art was used.
- Rebuilt the workspace into a portal dialog with a context band, live briefing, attention check, grounded console, quick prompts, current-operation telemetry, real stage rail, session timeline, coordinator/agent state, autonomy controls and failure acknowledgement.
- Added `web/src/companion/conversation.ts`: deterministic, grounded answers over the same `/market/overview` snapshot. It names the fields it read, states "not reported" for absent fields, refuses to answer from no snapshot, and never invents a trade recommendation.
- Reworked the store so activity only comes from observed HTTP requests, SSE domain events, the snapshot and focus on NOVA's own composer. Background polling cannot animate NOVA (`observe: false` in the API/hook).
- Added `web/src/marketOverview.tsx`: one shared overview state for the shell, dock and Atrium. Atrium no longer polls `/market/overview` a second time.
- A stale snapshot (older than two minutes) is now a real `UNCERTAINTY` signal even while health still reads `ok`; a status signal that arrives during in-flight reads is deferred and applied when the read settles instead of being dropped.
- Composer focus is `LISTENING`; submitting a grounded question does not create a fake "task" or success. Only observed writes can reach `EXECUTING`/`SUCCESS`.
- Real link failure becomes `ERROR` and is held until a successful snapshot; recovery is explicit. The workspace has Escape, Alt+N, a focus trap and return focus to the dock.

## Evidence actually run

| Check | Result |
|---|---|
| Extra unit/contract tests (`node --test tests/extras.test.ts`) | **80 passed, 0 failed** (69 baseline + 11 new) |
| TypeScript (`npx tsc -b`) | **exit 0** |
| Production build (`npm run build`) | **exit 0**; only the pre-existing chunk-size and dynamic-import warnings |
| Desktop 1440×900 | dock and workspace rendered; no horizontal overflow; composer visible |
| Desktop 1024×768 | dialog 980×706; composer visible; no overflow |
| Mobile 390×844 | dialog 390×844; composer visible; no horizontal overflow |
| Focus trap | 14 consecutive Tab presses stayed inside the dialog |
| Escape | dialog closed, focus returned to `.nova-dock-identity` |
| Alt+N | reopened the dialog |
| Keyboard/ARIA | `role="dialog"`, `aria-modal="true"`, labelled log, live announcements, labelled composer |
| Reduced motion | `.nova-figure` and `.nova-orbit` computed `animation-name: none`; dock transition `0s` |
| Live refresh | state `THINKING` → `IDLE`; timeline recorded the read |
| Intercepted link failure | state `ERROR` with "market overview failed — unreachable" |
| Recovery after failure | state returned to `IDLE` after the real snapshot returned |
| Stale snapshot | dock showed `UNCERTAINTY`, "The latest overview snapshot is 14 minutes old" |
| Grounded answer | risk reply quoted live `2 open alerts / 1 critical / 1 high / 88 decisions` and named `/market/overview` |
| Context awareness | changing `#/risk` while open changed the context card to "Risk control" with open/critical/high facts |
| Console errors | only the deliberately interrupted request; no render/JS errors |

Screenshots and machine-readable results: `docs/extra1-redesign-2026-11-29/01`–`11`, `playwright-e2e.json`, `playwright-uncertainty.json`.

## Eight-state audit

| State | Real source | Verification |
|---|---|---|
| IDLE | no observed request in flight and no unresolved alert | **live** after load and after refresh settled |
| LISTENING | focus on NOVA's own composer | **live** after opening the workspace |
| THINKING | observed read/planning request start | **live** on manual refresh |
| UNCERTAINTY | stale snapshot, degraded health, abstention or pause | **live** with a 14-minute-old snapshot; reducer tests cover the other causes |
| ERROR | request, link or backend failure | **live** with an intercepted overview failure |
| ANALYZING | real forecast/validation/regime event | model/contract tests only — no synthetic event was fired |
| EXECUTING | observed accepted write | model/contract tests only — no destructive write was performed |
| SUCCESS | confirmed 2xx write, never fabricated from a remote event | model/contract tests only |

The four unobserved live states are deliberately not faked. `SUCCESS` is unreachable from `IDLE` in the transition table; a remote "completed" event is ignored when no local write was in flight.

## Fidelity and truthfulness

- The console shows `/market/overview` age, not the browser clock, as the source age.
- Missing values render as "not reported" (and `data-missing`), never as zero or healthy.
- No reasoning chain, hidden scratchpad or generated task history is shown. The timeline is the real browser request/event log.
- The console cannot place orders, change limits or approve trades. Navigation actions are the only actions returned by conversation answers.
- The Atrium and NOVA share the shell overview; there is no second overview poll in either surface.

## Remaining gaps / why this is not 10/10

1. **Operator review is missing.** The score is provisional.
2. **Four states lack live end-to-end evidence** (ANALYZING, EXECUTING, SUCCESS, and the less common UNCERTAINTY causes). They are implemented and tested; no safe acceptance action was available to produce them.
3. **No task-creation surface.** The backend exposes task reads/deletes but no task-creation route. The composer is a conversation/context input, not a task injector; the report does not claim otherwise.
4. **Telemetry density.** At 1440×900 the right column scrolls; the model and full coordinator detail are below the fold. At 1024×768 the conversation body is intentionally scrollable and only the live briefing is initially visible.
5. **Dock width truncates the detail line.** The state and source remain visible; the full sentence is available in the workspace.
6. **Responsive coverage stops at 390px.** 320px and browser zoom were not separately measured.
7. **No production deployment was performed.** This is a local Vite/API acceptance run, and the isolated backend is on `127.0.0.1:8020`, not the user's `8000` server.

## Acceptance statement

The Extra 1 redesign is complete enough for an operator to review the live workspace and character. It should be treated as **PARTIAL / 8.7 of 10 provisional**, not as a perfect or fully state-proven release. Extra 2 was not started before this report.

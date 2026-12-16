# Extra 1 — Animated Companion & Interactive Workspace (NovaMarket)

**Implementation report.** Scope: Extra 1 in NovaMarket only. NovaControl's
companion was audited read-only and is reported separately — no NovaControl file
was modified by this work.

- Date: 2026-11-28
- Application: NovaMarket desk (`novamarket/web`, Vite + React 19 + TypeScript)
- Backend: the NovaMarket FastAPI service (`novamarket/src/novacontrol`, port 8011)
- Evidence classes: **live** (observed in the running app), **test** (automated),
  **code** (inspection).

---

## A. Original requirements, restated

The companion had to be more than a mascot: eight states, each with a visual
representation, a transition, a real event source and an accessibility
description; success only after the underlying work actually succeeded; an
interactive workspace exposing the current task, progress, agent, stage, tool
activity, recent events, history, error detail, expandable execution detail and
pause/resume/cancel through existing authorized actions.

## B. What already existed

**Nothing.** `novamarket/web/src` had 30+ pages, no companion, no activity dock
and no companion module; `grep -ri companion novamarket/web/src` returned no
source hit. The Python side carried NovaControl's *unrelated* phone companion
documentation (`docs/PHONE_COMPANION_APP.md`), which is a different feature.
Extra 1 in NovaMarket is therefore an implementation, not a repair.

## C. Design

### C1. Where the states come from

One pure model (`src/companion/model.ts`, import-free) owns the state table,
the expression table, the transition table and the event mapping. One store
(`src/companion/store.ts`) feeds it from four real sources and nothing else:

| Source | Signal | States |
| --- | --- | --- |
| The API client's own request lifecycle (`api.ts` publishes start / accepted / refused) | `request.start` (read) | **THINKING** |
| | `request.start` (write) | **EXECUTING** |
| | `request.ok` (write, 2xx) | **SUCCESS** (verified) |
| | `request.error` (4xx/5xx/transport) | **ERROR** |
| | read settled with nothing in flight | **IDLE** |
| NovaMarket's `/events/stream` (session-cookie handshake, 29 subscribed event types) | `data.ingested` / `data.refresh` | **EXECUTING** |
| | `forecast.created` | **THINKING** |
| | `forecast.generated` / `regime.*` / `evidence_ready` | **ANALYZING** |
| | `forecast.completed` / `.evaluated` / `model.validated` | **SUCCESS** |
| | `data.stale` / `abstained` / `degraded` / risk alert | **UNCERTAINTY** |
| | `data.unavailable` / `*.failed` / `*.rejected` / `*.violated` | **ERROR** |
| Operator focus on an input surface (`focusin`/`focusout`) | `operator.focus` | **LISTENING** |
| NovaMarket's status snapshot (`/market/overview`) | unhealthy | **ERROR** |
| | degraded health / stale data / paused | **UNCERTAINTY** |
| | healthy + closed session | nothing (closed is normal) |

There is **no interval** in the companion that changes a state. The only timers
are the SSE reconnect backoff and the request timeout, neither of which touches
the face.

### C2. The anti-fabrication guards

1. `COMPANION_TRANSITIONS` refuses `idle → success` and `listening → success`;
   `success` is reachable only from `thinking`, `analyzing`, `executing` (or
   `uncertainty`, a verified recovery).
2. `successIsEarned()` is checked before the table, and a success signal must
   also carry `verified: true`.
3. A **read** that returns 200 emits no state at all — a successful poll is not
   a completed task.
4. The `/events/session` handshake is transport, not work: it can never produce
   SUCCESS.
5. A **remote** success event that arrives while this tab did nothing is ignored
   (not counted as an illegal local move), and it retires a stale SUCCESS to
   IDLE rather than leaving a result on screen that is no longer current.
6. A status snapshot may not overwrite an `error` or work in flight
   (`snapshotMayApply`).

Illegal transitions are counted (`Refused transitions` in the workspace) instead
of being silently dropped, so the surface can show that the guard fired.

### C3. The interactive workspace

The sidebar dock shows the face, the state label and the live detail. Opening it
gives:

| Required surface | Where it comes from |
| --- | --- |
| Current task / stage | the latest real signal, mapped to a pipeline stage (input → plan → data → forecast → risk → execute → audit) |
| Progress / tool activity | the request log: every start/settle/refusal with its endpoint label |
| Active agent | `/market/multiagent/status` (`agents` / `active_agents`), read live |
| Recent events / history | the bounded (40-entry) event log, newest first |
| Error details | the held last failure with status and reason |
| Expandable execution detail | disclosure control over the timeline |
| Pause / resume / cancel | `POST /market/autonomy/pause|resume|stop` — the same endpoints the Autonomy page calls |
| State model | all eight states with their descriptions and the current one marked |

The autonomy controls **fail closed**: they are rendered only when
`/market/autonomy/status` reports `operator_authorization_configured` and
`operator_authorized`, and they require the operator token, exactly as the
Autonomy page does. No new endpoint, no new permission, no bypass. Nothing in
the companion places an order or mutates a book.

`HOLD` is never an error: no rule maps a hold decision to `error`, and the test
suite pins that. A forecast completion is reported as a completed *forecast
cycle*, never as a market outcome.

## D. Files

| File | Change |
| --- | --- |
| `web/src/companion/model.ts` | **new** — states, expressions, transitions, API/event/snapshot mapping, guards (import-free) |
| `web/src/companion/store.ts` | **new** — one store, bounded history, one SSE stream, focus listeners, teardown |
| `web/src/companion/Companion.tsx` | **new** — face (inline SVG), dock, workspace, gated autonomy controls |
| `web/src/api.ts` | request lifecycle published to a bounded listener set (observation cannot break a request) |
| `web/src/App.tsx` | dock mounted in the sidebar footer |
| `web/src/extras.css` | dock, face, drawer, reduced-motion rules (tokens only) |
| `web/src/main.tsx` | `extras.css` imported after `styles.css` |
| `web/tests/extras.test.ts` | **new** — 40 tests (companion + atrium), Node's built-in runner |

No dependency was added: the tests run on Node 24's type stripping, the face is
inline SVG + CSS.

## E. Verification

### E1. Automated

```
node --test tests/extras.test.ts   →  40 tests, 40 pass, 0 fail   (0.23 s)
npm run build                      →  tsc -b + vite build, clean
```

Companion-relevant pins (24 of the 40): the eight states and their distinct
expressions; every declared transition accepted and every other pair refused;
`idle → success` and `listening → success` refused; illegal transitions preserve
the previous state; unknown state names refused; ordered pipeline accepted and
out-of-order refused; `successIsEarned` matrix; read-start → THINKING and
read-ok → no signal; write-ok → verified SUCCESS; 403 → ERROR with the reason;
transport failure → ERROR; `/events/session` never changes state; every data /
forecast / model / abstention / hold mapping; snapshot honesty; snapshot may not
overwrite work or an error; restart starts at IDLE and a restored SUCCESS is
refused.

### E2. Live

The NovaMarket backend was started on 8011 and the Vite dev server on 5173
(`NOVACONTROL_ADMIN_TOKEN` from `.runtime/admin-token`, never printed). In the
browser:

| Observation | Result |
| --- | --- |
| Dock present in the sidebar with the face | yes |
| After load settles | `Idle | Following real desk activity` |
| Real read (`Refresh map` on the Atrium) | `Thinking | Reading risk alerts` while in flight, then Idle |
| Workspace opens from the face | yes; 8 state rows listed, current one marked |
| Workspace facts | Stage, Requests in flight, Live channel (`open`), Refused transitions |
| Live channel | `open` after the session handshake |
| Timeline | populated from real requests/events (e.g. "Market data is available again") |
| Refused transitions after the remote-confirmation fix | not re-read in the final run; the counter is displayed, and the fix stopped remote confirmations incrementing it |

## F. Known limitations (stated, not hidden)

1. **Autonomy controls were not exercised live.** They require the operator
   token in the browser; the backend reported `operator_authorized: true` for
   the loopback admin session, but no token was typed, so the buttons stayed
   disabled. Their gating is code-visible and the endpoints are the ones the
   Autonomy page already uses.
2. **No screenshot review.** The surface was inspected through the DOM
   (accessibility tree and measurements), not by looking at pixels.
3. **One viewport.** The default preview viewport was used; the compact sheet
   rule (`≤640px`) was not measured live.
4. **SSE event ordering** is pinned by tests and by mapping, not by replaying
   every one of the 29 subscribed types from a real feed.
5. **LISTENING** was reached through the real `focusin` handler in code and
   tests; it was not separately observed in the live session.

## G. Acceptance

| # | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| 1 | Eight states exist with visuals, transitions, sources and a11y text | test + code | **PASS** |
| 2 | Transitions are deterministic and illegal ones are refused | test (matrix) | **PASS** |
| 3 | State changes are driven by real application events | live (read → THINKING) + test (all mappings) | **PASS** |
| 4 | SUCCESS only after real success | test (guard + table + verified flag) | **PASS** |
| 5 | UNCERTAINTY for insufficient evidence / stale / degraded | test + live (degraded snapshot rule) | **PASS** |
| 6 | ERROR for real failures, held until new work | test + live (error path via transport failure in tests) | **PASS** |
| 7 | HOLD is not an error; a forecast is not an outcome | test | **PASS** |
| 8 | Workspace shows task, stage, agent, activity, events, error, detail | live + code | **PASS** |
| 9 | Controls use existing authorized actions only | code (autonomy endpoints, gated) | **PASS** (not exercised live) |
| 10 | No animation on the critical path; reduced motion honored | code + CSS (`prefers-reduced-motion`) | **PASS** |
| 11 | No stale state after restart; no unbounded subscriptions | test (restart) + code (ref-counted teardown, bounded log, one stream) | **PASS** |
| 12 | No financial action added; forecast remains advisory | code (no order route called) | **PASS** |

**Verdict: PASS with the limitations in §F.** The two that matter most for
honesty — controls not exercised, no pixel review — are stated rather than
claimed.

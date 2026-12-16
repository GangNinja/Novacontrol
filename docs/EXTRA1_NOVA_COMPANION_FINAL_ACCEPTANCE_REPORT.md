# Extra 1 — NOVA Companion Final Acceptance

**Date:** 2026-12-01 (Asia/Kolkata); runtime captures span 2026-11-30 11:53 → 2026-12-01 10:47
**Project:** NovaMarket web workspace (`novamarket`)
**Verdict:** **PARTIAL — runtime evidence complete for the eight primary states; operator visual sign-off still required.**

This report replaces the earlier acceptance gaps for Extra 1. It is not a 10/10 claim and it does not claim a full-repository test run.

---

## 1. Scope and constraints observed

- No commit, push, deploy, reset, stash, revert or branch change.
- No NovaMarket trading, risk, execution, portfolio or market-data logic was changed.
- No unrelated NovaControl phase was modified.
- The existing NovaMarket worktree, including another session's uncommitted changes, was preserved.
- No financial trade, broker operation or destructive desktop action was used for evidence.
- The real browser app was run at `127.0.0.1:5175` against an isolated backend at `127.0.0.1:8020`. The user's own servers on 5173/8000 were not used or stopped.
- Evidence use is limited to the documented safe operations: the NM-05 discovery cycle and a watchlist rename, with the watchlist name restored.

---

## 2. Files changed for this acceptance

| File | Change |
|---|---|
| `web/src/companion/store.ts` | A live event can no longer erase a confirmed task during its notification hold. Every event is recorded in the timeline, but none may replace `SUCCESS` until the hold ends. This closed a real race observed on 2026-12-01: a background data-source error changed `SUCCESS` to `ERROR` before the hold completed. |
| `web/src/companion/Companion.tsx` | The transcript now auto-scrolls when a pending answer receives its result and facts, not only when the message count changes. The success answer had been clipped below the fold. |
| `web/index.html` | Added a self-contained SVG favicon so Chromium and Edge no longer log a `/favicon.ico` 404. |
| `web/tests/extras.test.ts` | Added a regression test for the event-hold rule; the suite now has **95 tests**. |

The eight primary states and their transitions were not reimplemented, and the companion's visual design was not changed.

---

## 3. Runtime method

- Browser: Playwright Chromium, headless, 1440×900 unless stated.
- Additional browser: Microsoft Edge via Playwright `channel="msedge"`.
- Dev server: Vite 6.4.5 on `127.0.0.1:5175`, proxy target `http://127.0.0.1:8020`.
- Isolated backend: uvicorn on `127.0.0.1:8020`, data directory `%LOCALAPPDATA%\Temp\nm_extra_acceptance_data`.
- Evidence directory: `docs/evidence/extras-final-2026-11-30/`.
- The discovery and execution JSON files were regenerated after the final source changes; earlier exploratory captures are retained but are not used for the final verdict.

---

## 4. The eight primary states

The companion's complete state contract is `idle, listening, thinking, analyzing, executing, speaking, success, uncertainty, error`. The eight primary interaction states are covered below; `speaking` remains the separate voice state (see limitations).

| State | Evidence | What was observed |
|---|---|---|
| IDLE | `12-extra1-idle-current.png` | Dock and workspace at rest; no invented activity. |
| LISTENING | `02-extra1-listening.png` | Workspace focused on the composer, `nova-command`; dialog/modal and live regions present. |
| THINKING | `07-extra1-thinking.png` | A real overview read in flight; timeline row shows `GET /market/overview` running. |
| ANALYZING | `13-extra1-analyzing-current.png` | NM-05 discovery POST in flight. State `analyzing`, detail `Running the NM-05 discovery cycle`, observed in **299 ms** from the click. |
| EXECUTING | `05-extra1-executing.png` | Real watchlist rename in flight, detail `Running wl 9a4e1a7b66337011 rename`, observed **282 ms** after submit. |
| SUCCESS | `14-extra1-success-current.png`; `06-extra1-executing-success.png` | Discovery cycle `cyc_879e3132e2b24831` and rename record `wl_9a4e1a7b66337011` each produced a verified success with the real record ID. |
| UNCERTAINTY | `09-extra1-uncertainty.png` | A snapshot past the 120 s freshness threshold: `The latest overview snapshot is 11 minutes old`. No error was fabricated. |
| ERROR | `08-extra1-error.png` | A failed live link/request produced `Live desk link unavailable`; the workspace stayed readable and did not claim a result. |

`02-extra1-listening.png` predates the final success-hold and transcript-scroll edits, which do not touch the listening path. The current-source listening state is independently captured in `combined-1440-atrium-and-companion.png` and the current Edge run, with the composer focused inside the dialog.

### Discovery sequence (current source)

`extra1-discovery-current.json`:

- click → `analyzing` in **299 ms**;
- discovery completed with `Confirmed: Discovery ok · cyc_879e3132e2b24831` after **47.833 s**;
- the success detail was still identical at **1.004 s, 3.025 s and 5.051 s**;
- `workspace_open: 1`, dialog role `dialog`;
- console errors: none; page errors: none;
- API response: `POST /market/discovery/cycle` → 200.

The 6.5 s `SUCCESS_HOLD_MS` contract is unchanged. The capture at 5.05 s is inside that hold; the earlier execution run measured the hold at 1 s, 3 s and 6 s with the same success detail. A background error that arrived during the hold is now recorded as a timeline fact instead of replacing the confirmation.

### Execution sequence (current source)

`extra1-execution.json`:

- `executing` at **282 ms**: `Running wl 9a4e1a7b66337011 rename`;
- `success` at **3.461 s**: `Confirmed: wl 9a4e1a7b66337011 rename · wl_9a4e1a7b66337011`;
- hold checks at +1 s, +3 s and +6 s: all `success` with the same detail;
- final state after the hold: `idle`, `Following real desk activity`;
- watchlist restored to `Discovery candidates` (`restored: true`);
- no console errors or page errors.

The route delay used to photograph the in-flight request was transport-level only; the state and success were produced by the real backend response.

---

## 5. Workspace, narrow viewport and accessibility

`extra1-remaining.json` (recaptured on the current source at 10:52):

| Check | Result |
|---|---|
| Dialog semantics | `role="dialog"`, `aria-modal="true"`, labelled title, one log, two live regions, composer label. |
| Focus trap | 12–14 consecutive Tab presses remained inside the workspace. |
| Escape | Closed the workspace and returned focus to the dock (`nova-dock-identity`). |
| 390×844 workspace | Full 390×844 panel; page `scrollWidth`/`clientWidth` = 390/390; no horizontal overflow; composer focused. |
| Reduced motion | `animation: none`, `transition: 0s` on both the character and dock. |
| Unrelated/background activity | The background ingestion path cannot replace the confirmed success; a same-stage background event cannot steal the operator's write; the new general hold rule covers neutral and failure events. |

The 390 dock is inside the off-canvas sidebar. `Alt+N` and the mobile navigation menu both open the full workspace; no CSS redesign was applied to the dock.

---

## 6. Request and source integrity

- One `/events/session`, one `/events/stream` and one `/market/overview` request per page load; the combined run below proves they stay at one across five workspace opens.
- Discovery and rename responses are real 200s, not fixtures.
- The workspace timeline records the observed request, its completion, and the real backend record ID.
- No success is emitted for a read, a background poll, a restored snapshot or a fabricated task.
- The watchlist was restored after every rename acceptance attempt.

---

## 7. Tests and build

| Check | Result |
|---|---|
| Focused companion/Atrium suite: `node --test tests/extras.test.ts` | **95 passed, 0 failed, 0 skipped** |
| TypeScript + production build: `npm run build` (`tsc -b && vite build`) | **exit 0**, 1628 modules, built in ~7–11 s |
| Build warnings | Existing large-chunk and dynamic-import warnings only; no build error |

The full repository Python suite, the full API suite and a production deployment were **not** run for this acceptance. The focused suite and production build are the verification claimed here.

---

## 8. Visual review

Reviewed at full resolution: idle, analyzing, executing, discovery success, rename success, thinking, error, uncertainty, 390 workspace and reduced-motion workspace.

The final discovery success capture shows the complete NOVA answer, including the candidate/count/cycle facts; the previous clipped-facts defect is fixed. The executing and rename-success captures show a readable operation panel, timeline and verified record ID.

One visual limitation remains: at 1440×900, when the conversation is empty and the secondary **Attention check** briefing is present, the lower part of that secondary card sits below the conversation scrollport and requires scrolling. It does not hide the primary answer or the operation panel, and no text overlaps a control.

---

## 9. Limitations and unverified items

1. **Operator visual sign-off is missing.** All captures are headless Chromium/Edge; the operator has not reviewed the live page at their own display, zoom and assistive settings.
2. **Firefox is NOT VERIFIED.** The installed system Firefox binary failed to launch under Playwright (`RenderCompositorSWGL failed mapping default framebuffer`, no Juggler protocol). This is a tooling failure, not a pass.
3. **Speaking/voice state was not recaptured in this final run.** The state and voice controls remain contract-tested; the previous separate voice evidence is preserved, but it is not counted as current-pixel evidence here.
4. **Live network-drop reconnection was not separately photographed.** The one-stream/reference-counted source and retry path are covered by tests; a live drop/reconnect capture remains an evidence gap.
5. **Error and uncertainty were produced with controlled conditions** (aborted/aged live data), not by a real production outage. They prove the UI contract, not a backend incident.
6. **The isolated backend log shows background `/market/data/ingest` 400 responses and SSE churn.** These are test-environment data conditions; the companion correctly refused to turn them into success. They are recorded rather than hidden.
7. **No full repository suite, no deployment, no commit and no push.**

---

## 10. Decision

**Extra 1: PARTIAL — accepted for operator visual review.**

The previous blocker — no genuine ANALYZING / EXECUTING / SUCCESS evidence — is closed with current-source runtime captures and real record IDs. All eight primary states have runtime evidence, the success hold survives background events, the workspace is keyboard-usable at 390 px, reduced motion is honored, and the focused suite/build pass.

It is **not** marked fully accepted until the operator reviews the actual visuals and the Firefox/reconnection gaps are either accepted as environment limitations or closed.

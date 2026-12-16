# Extras — Combined Integration and Acceptance Report

**Date:** 2026-11-29  
**Project:** NovaMarket web workspace, `novamarket` worktree (`feature/novamarket`)  
**Scope:** Extra 1 (NOVA companion and workspace) followed by Extra 2 (Atrium premium upgrade)  
**Baseline:** Extra 1 **2/10**, Extra 2 **7/10**  
**Combined verdict:** **PARTIAL — implemented and tested, pending operator visual sign-off.** Provisional combined score **8.7/10**.

This report is an integration and acceptance summary, not a perfection claim. The detailed evidence is in:

- `docs/EXTRA1_NOVA_COMPANION_REDESIGN_ACCEPTANCE_REPORT.md`
- `docs/EXTRA2_ATRIUM_PREMIUM_UPGRADE_ACCEPTANCE_REPORT.md`
- `docs/EXTRA_RECONNAISSANCE_2026-11-29.md`

## 1. Sequence and scope

Extra 1 was completed and checked before Extra 2 was touched, as required.

| Extra | What it owns | Current result |
|---|---|---|
| Extra 1 | Original NOVA character, eight-state companion, grounded conversation/workspace, real activity/timeline, keyboard/focus/reduced-motion behavior | Provisional **8.7/10**; four states contract-tested only |
| Extra 2 | Atrium scene, eight facilities, nine pipelines, arrowheads, live overview, panel/index, six viewports, routes, keyboard/zoom/reduced motion, five data states | Provisional **8.8/10**; functionally complete, visual sign-off pending |
| Integration | One overview state, no duplicate poll, grounded answers, no trading path | Verified in the code and live runs |

No commit, push, deploy, reset, stash or branch change was made. NovaControl core and the NovaMarket trading, risk, execution, portfolio and market-data implementation were not modified.

## 2. What the extras share

### One overview, not two

`web/src/marketOverview.tsx` provides one shared `/market/overview` context used by:

- the shell header;
- the Extra 1 NOVA dock/workspace;
- the Extra 2 Atrium.

Extra 1's API/hook change (`observe: false` for background polling) prevents background polling from looking like user activity. The Atrium's earlier duplicate poll was removed. This is the integration point that matters: the map, the header cards and NOVA's grounded briefing quote the same snapshot and the same age.

### Grounded conversation, not a second intelligence path

`web/src/companion/conversation.ts` answers from the shared overview. It names the field it read, says `not reported` when the backend did not supply a value, refuses to answer when no snapshot exists, and never returns a trade recommendation or an invented task. There is no second LLM or chat endpoint.

### Real activity only

NOVA's timeline is the browser's observed request/event log. It does not show hidden reasoning, invented history or a success that the backend did not confirm. The companion cannot place an order, change a limit or approve a trade.

### Route context

NOVA's workspace reads the current route and changes its context band when the user moves between desk surfaces. The Atrium remains a visualisation: selecting a facility opens its real workspace; the map itself never executes a financial action.

## 3. Verification actually run

| Check | Result |
|---|---|
| Combined Extra test suite (`cd web && node --test tests/extras.test.ts`) | **85 tests, 85 pass, 0 fail, 0 skipped, 0 cancelled** |
| TypeScript (`npx tsc -b`) | **exit 0** |
| Production build (`npm run build`, which runs `tsc -b && vite build`) | **exit 0**; only the existing chunk-size / dynamic-import warnings |
| Extra 1 live states | IDLE, LISTENING, THINKING, ERROR, UNCERTAINTY observed live in the Extra 1 run; ANALYZING, EXECUTING and SUCCESS and some uncertainty causes are contract-tested only |
| Extra 1 failure/recovery | Intercepted overview failure produced ERROR; a real snapshot restored IDLE |
| Extra 1 grounded answer | Quoted live `2 open alerts / 1 critical / 1 high / 88 decisions`, named `/market/overview` |
| Extra 1 keyboard/focus | Focus trap, Escape, Alt+N, reduced motion and responsive dialog verified live |
| Extra 2 six viewports | 1920×1080, 1440×900, 1366×768, 1024×768, 768×1024, 390×844; 0 horizontal overflow, 8 labels, 9 arrowheads, 0 console errors at each |
| Extra 2 routes | All eight facilities opened their declared hashes: `#/market`, `#/health`, `#/predictionintel`, `#/risk`, `#/portfolios/short`, `#/paper`, `#/activity`, `#/autonomy` |
| Extra 2 keyboard | Tab reached all 8 facility buttons; Enter and Space both opened `#/risk`; Escape returned to the index |
| Extra 2 reduced motion | Selected diamond and beacon computed `animation-name: none`, `animation-duration: 0s` |
| Extra 2 zoom | 160% scene measured 1130×729 inside 706×455; map scrollable; reset restored 100% |
| Extra 2 five data states | Live, pending, failure, stale and absent-field states captured with labelled fixtures |
| Extra 2 evidence preservation | Original `docs/extra2-redesign/` 16 PNGs and `docs/extra2-final-audit-2026-11-28/` 40 PNGs untouched; new evidence in `docs/extra2-upgrade-2026-11-29/` |

The final 85-test suite includes the 69 pre-existing Extra tests, the Extra 1 tests, and the Extra 2 upgrade regressions. Earlier Extra 1 evidence was collected at the 80-test checkpoint; Extra 2 work did not change the companion or the shared overview contract.

## 4. Acceptance against the Extra 1 requirements

| Requirement | Status | Evidence / limitation |
|---|---|---|
| Distinctive NOVA identity, original art | **PASS (visual)** | Original SVG/CSS character; no third-party character assets |
| Eight real states | **PARTIAL** | All eight implemented; IDLE/LISTENING/THINKING/ERROR/UNCERTAINTY observed live; ANALYZING/EXECUTING/SUCCESS contract-tested only |
| Genuine event sources only | **PASS** | Observed request/SSE/overview/focus sources; background polling suppressed with `observe: false` |
| Conversation/task input and current status | **PASS** | Grounded console and live current-operation telemetry |
| Timeline and tool information | **PASS** | Browser-observed request/event log; no hidden reasoning |
| Pause/resume/cancel | **PASS with boundary** | Real autonomy controls are operator-token gated; no order path |
| Completion/failure truth | **PASS** | Success requires a confirmed write; remote events cannot fabricate it; failure holds ERROR until recovery |
| Keyboard and focus | **PASS (live)** | Focus trap, Escape, Alt+N, labelled dialog |
| Responsive/reduced motion | **PASS (live)** | 1440/1024/390 layouts; `none / 0s` motion |
| Context awareness | **PASS (live)** | Route change updated NOVA's context band |
| Never fabricate activity/history/success | **PASS (contract + spot checks)** | Tests pin no synthetic success; grounded answers abstain |

Extra 1 remains **PARTIAL** because four state paths were not produced end to end. That is an evidence gap, not a claim that the paths do not exist.

## 5. Acceptance against the Extra 2 requirements

| Requirement | Status | Evidence / limitation |
|---|---|---|
| Eight facility archetypes preserved | **PASS** | Eight distinct facility IDs, silhouettes, roles and route targets |
| Nine dependency pipelines preserved | **PASS** | 9 links and 9 arrowheads at every viewport; hover trace names both ends |
| Arrowhead destinations preserved | **PASS** | `.a-head` arrowheads and marker ends; route table unchanged |
| Live `/market/overview` | **PASS** | Real API data; no browser-side computed financial values |
| Eight interactions / routes | **PASS (live)** | All hashes verified in this run |
| Six viewport checks | **PASS with two visual notes** | 0 overflow at all six; two labels extend ≈2 px beyond the SVG bound at 390; 1366 page scrolls |
| Keyboard / reduced motion / zoom | **PASS (live)** | Tab/Enter/Space/Escape; `none / 0s`; 160% scroll and reset |
| Five data states | **PASS (live fixtures)** | Live, pending, failure, stale, absent-field captures |
| Existing tests preserved | **PASS** | 69 pre-existing tests still in the 85-test suite |
| Original evidence preserved | **PASS** | Old directories untouched; new evidence separated by date |
| Do not change trading/risk/execution/portfolio/market-data | **PASS** | No backend or trading-path edit |

## 6. Combined scorecard

| Area | Score | Why |
|---|---:|---|
| Extra 1 design and character | 8.7 | Original, coherent, responsive; four state paths lack live evidence |
| Extra 2 scene and panel | 8.8 | Material visual upgrade, clearer information architecture; short-laptop scroll and 390 px edge |
| Data truth | 9.3 | One overview, explicit missing values, live age, no invented success or metrics |
| Integration | 9.0 | Shared overview and route context; no duplicate poll or second intelligence path |
| Verification | 8.0 | 85 tests and live route/state checks; no operator review, Chromium only, no production |
| Safety boundaries | 9.5 | No order/approval path; autonomy controls remain operator-gated |

**Combined provisional score: 8.7/10.** The score is a review aid, not a certification.

## 7. Remaining gaps

1. **Operator visual sign-off is missing.** Both extras were inspected in headless Chromium; the operator has not reviewed the live page at their own display settings.
2. **Extra 1 has four unobserved state paths.** ANALYZING, EXECUTING and SUCCESS, plus some UNCERTAINTY causes, are implemented and contract-tested but were not safely triggerable in the acceptance run.
3. **No task-creation API.** Extra 1's composer is a conversation/context input; it does not inject tasks.
4. **Extra 2's 390 px edge.** Two label boxes extend up to about 2 px beyond the SVG canvas by DOM measurement; no text was visibly clipped and there is no page overflow.
5. **Short laptop scroll.** At 1366×768 the page scrolls to show the full index and dependency region; this is deliberate instead of hiding cards in an inner scrollport.
6. **Atrium zoom is scroll zoom.** At 160% the scene is larger than its frame; off-screen buildings require scrolling the map.
7. **Browser coverage is Chromium-only.**
8. **No production deployment, commit or push.** The acceptance stack is local (`127.0.0.1:5174` + isolated API `127.0.0.1:8020`).
9. **No independent screen-reader or full accessibility audit.** Names, focus and keyboard paths were exercised, but that is not a WCAG certification.

## 8. Acceptance statement

The two extras are **integrated and functionally complete for operator review**. Extra 1 has a distinctive, honest companion surface and a grounded conversation path; Extra 2 materially upgrades the Atrium while preserving its archetypes, pipelines, live data, routes, responsive contract and tests.

They are **not 10/10, not perfect, and not visually certified by the operator**. Treat the combined result as **PARTIAL / 8.7 of 10 provisional** until the live page has been reviewed at the operator's own window, zoom and accessibility settings.

---

## 9. 2026-12-01 final combined campaign — addendum

**Final combined status: PARTIAL — both extras run together without duplicate sources or focus conflicts; operator visual sign-off and Firefox remain open.**

This addendum supersedes the earlier statement that Extra 1 had four unobserved state paths and the earlier 390 px label caveat. The old report is preserved as history.

### 9.1 Both extras running together

The real app was opened at `#/atrium`, allowed to reach live data, then the companion workspace was opened and closed five times. The same page was then checked at 1024×768 and 390×844.

| Check | Result |
|---|---|
| Initial `/events/session` / `/events/stream` / `/market/overview` | **1 / 1 / 1** |
| After five open/close cycles | **1 / 1 / 1** |
| While the workspace stayed open for 1 s | **1 / 1 / 1** |
| After closing | **1 / 1 / 1** |
| Final counts | **1 / 1 / 1** |
| Facilities / dependencies | 8 facilities · 9 dependencies |
| Workspace dialog | `role="dialog"`; focus inside the dialog |
| Page scroll lock | `hidden` while open, restored to `visible` after close |
| Atrium behind the dialog | still present (8 facilities) |
| Console errors / page errors | **none** |

**Conclusion:** no duplicate EventSource, no duplicate session POST, no duplicate overview poll, and no duplicate companion listener was left behind by repeated opens. The workspace and the Atrium share the existing one-overview/one-stream plumbing.

Screenshots: `combined-1440-atrium-and-companion.png`, `combined-1024-atrium-and-companion.png`, `combined-390-atrium-and-companion.png`; JSON: `combined-evidence.json`.

### 9.2 Responsive coexistence

| Viewport | Workspace rect | Page scroll width / client | Horizontal overflow |
|---|---:|---:|---|
| 1024×768 | 980×706.55 at (22, 30.7) | 1024 / 1024 | none |
| 390×844 | 390×844 at (0, 0) | 390 / 390 | none |

The 1024 workspace fits inside the viewport height; the 390 workspace fills the viewport and scrolls internally. The Atrium's 390 page remains 390 px wide with zero labels outside its SVG.

### 9.3 Edge cross-browser

Microsoft Edge loaded the same combined surface at 1440×900:

- Atrium 8 labels / 8 facilities / 0 outside / 1440-wide page;
- companion dialog opened, focus inside, `listening` state;
- after close, body overflow restored and 8 facilities remained;
- console errors: **none** after replacing the missing `/favicon.ico` with a self-contained SVG favicon.

Edge screenshots: `edge-atrium-1440.png`, `edge-companion-1440.png`; JSON: `edge-evidence.json`.

Firefox is **NOT VERIFIED** (Playwright could not attach to the installed system Firefox).

### 9.4 Final verification

| Check | Result |
|---|---|
| `node --test web/tests/extras.test.ts` | **95 passed, 0 failed** |
| `npm run build` (`tsc -b && vite build`) | **exit 0**, 1628 modules; pre-existing chunk/dynamic-import warnings only |
| Combined Chromium run | clean console and page errors; exact one source set |
| Combined Edge run | clean console and page errors |
| Full repository suite | **not run for this acceptance** |
| Deployment / commit / push | **none** |

### 9.5 Separate acceptance decisions

| Area | Decision | Why |
|---|---|---|
| Extra 1 — NOVA companion | **PARTIAL** | All eight primary states now have current-source runtime evidence, success hold survives background events, keyboard/390/reduced motion pass; operator pixel review, Firefox and a live reconnection capture remain open. |
| Extra 2 — Atrium | **PARTIAL** | Exact 390 px boundary is 0 labels outside, all six viewports measured, 1366 page scroll is intentional, live readouts preserved; operator pixel review and Firefox remain open. |
| Combined integration | **PARTIAL** | One session/stream/overview across five opens, no duplicate listeners, no focus/scroll conflict, 1024/390 clean, Chromium and Edge console clean; operator review and Firefox remain open. |

No score is raised to 10/10. The combined result is **8.7/10 provisional**, now with the previous Extra 1 state-evidence gap closed and the 390 px label caveat closed.

### 9.6 Remaining limitations

1. **Operator visual sign-off is still missing.** Headless Chromium/Edge captures are evidence, not human acceptance.
2. **Firefox is NOT VERIFIED.**
3. **The isolated backend log still shows background `/market/data/ingest` 400 responses and SSE churn.** The UI correctly keeps the map structure and does not invent measurements, but the test-environment condition is real and recorded.
4. **The error/uncertainty states were produced with controlled transport/aged data**, not a production outage.
5. **No full-repository test suite, no deployment, no commit and no push.**
6. **No screen-reader/WCAG certification.**

### 9.7 Final acceptance statement

The two extras are **integrated, runtime-verified and ready for operator visual review**, not certified perfect. Extra 1's previous evidence gap is closed; Extra 2's 390 px boundary and 1366 scroll behavior are measured and preserved; the combined surface keeps exactly one session, stream and overview across repeated workspace opens.

**Combined: PARTIAL — pending operator visual sign-off.**

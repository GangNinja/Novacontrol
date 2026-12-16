# Extras — Integration and Acceptance Report (NovaMarket)

- Date: 2026-11-28
- Scope: Extra 1 (Animated Companion & Interactive Workspace) and Extra 2
  (Interactive Isometric UI) inside NovaMarket.
- Companions: `EXTRA1_COMPANION_IMPLEMENTATION_REPORT.md`,
  `EXTRA2_ISOMETRIC_UI_IMPLEMENTATION_REPORT.md`.

---

## A. What changed, and what deliberately did not

| Area | Change |
| --- | --- |
| Companion model/store/surface | new (3 files + 1 stylesheet) |
| Atrium model/page | new (2 files) |
| API client | publishes its own request lifecycle to a bounded listener set |
| App shell | sidebar dock; `#/atrium` route; nav entry |
| Backend | **nothing** — no route, model, store, permission or trading path was changed |
| Python tests | unchanged |
| Dependencies | **none added** (tests run on Node 24 type stripping) |

Explicit non-changes, because they are safety boundaries:

- No order, trade, broker or execution endpoint is called by either extra.
- No financial figure is computed, defaulted or inferred in the browser: every
  number on the map comes from a response.
- Autonomy controls are the existing `pause`/`resume`/`stop` endpoints, gated on
  `operator_authorization_configured` + `operator_authorized` and requiring the
  operator token. They cannot place an order.
- A forecast is presented as a completed *forecast cycle*, never as a market
  outcome; `HOLD` and abstention are UNCERTAINTY, never ERROR.
- Exchange isolation and the financial stores are untouched: the extras only
  read `/market/*` responses the desk already reads.
- No AGPL code was copied. No third-party artwork was bundled in NovaMarket.

## B. Verification run

```
cd novamarket/web
node --test tests/extras.test.ts     → 40 tests, 40 pass, 0 fail  (~0.23 s)
npm run build                        → tsc -b && vite build     → clean (6.1 s)
```

Live session (backend `127.0.0.1:8011`, Vite `127.0.0.1:5173`, loopback admin
token from `.runtime/admin-token`, never printed):

| # | Check | Observed |
| --- | --- | --- |
| 1 | Atrium renders on its route | 8 facility buttons, 0 overflow, no horizontal scroll |
| 2 | Badges are the backend's own values | `Weekend`, `Ok`, `8 forecasts`, `2 open alerts · 2 severe`, `7 books`, `1 order · 1 fill`, `Running`, `981 audit · 38 activity` |
| 3 | Companion dock present | yes; face + label + live detail |
| 4 | Idle after load | `Idle — Following real desk activity` |
| 5 | A real read drives THINKING | clicking *Refresh map* produced `Thinking — Reading risk alerts` |
| 6 | Read settles to IDLE | yes |
| 7 | Live channel | `open` (session handshake + `/events/stream`) |
| 8 | Workspace opens from the face | yes; all eight states listed, current one marked |
| 9 | Workspace facts | Stage, Requests in flight, Live channel, Refused transitions |
| 10 | Remote confirmation no longer pins SUCCESS | fixed and re-observed (dock returned to Idle) |

Defects found **by the tests and the live run**, and fixed:

1. `autonomy` was unreachable from ingestion — the map now carries the real
   `portfolio → autonomy` (positions & exposure) dependency, and a reachability
   test pins the graph.
2. The paper plate fell off the canvas (y=648 on a 560 px stage) — projection
   and canvas were recomputed from the deepest row, not the assertion relaxed.
3. The `/events/session` handshake rendered as SUCCESS — transport is now
   excluded from the state table.
4. A settled read left the face on THINKING forever — settling is now derived
   from the in-flight count (no timer).
5. Repeated remote "data available" events incremented the refused-transition
   counter and held SUCCESS — remote confirmations are now ignored rather than
   counted, and they retire a stale SUCCESS to IDLE.
6. The forecast and autonomy badges read fields the endpoints do not return
   (`state`, `lifecycle`) — they now read `models.active` / `metrics.forecasts`
   / `last_error`, and `mode` / `runtime_state`.
7. Singular counts read "1 orders · 1 fills" — pluralisation fixed and pinned.

## C. Safety acceptance (NovaMarket-specific)

| # | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| 1 | No trading control bypasses NM-08 / NM-10 | no order/execute route is called; only navigation, status reads and the gated autonomy controls | **PASS** |
| 2 | Companion cannot authorize a financial action | it has no order path at all; the only mutations it can invoke are the autonomy mode controls, which are operator-token gated | **PASS** |
| 3 | Forecast remains advisory | success text is "forecast cycle completed"; no price target is claimed | **PASS** |
| 4 | HOLD is not an error | pinned by test | **PASS** |
| 5 | Exchange isolation preserved | extras read only aggregated `/market/overview` and per-domain status endpoints | **PASS** |
| 6 | Financial store untouched | no backend change | **PASS** |
| 7 | No invented values in illustrations | badge tests + live values compared | **PASS** |
| 8 | No real-money or broker execution | none added; `live_trading: false`, `broker_connected: false` still reported by the backend | **PASS** |

## D. Performance

| Measurement | Result |
| --- | --- |
| Companion model + layout test suite | 40 tests in ~0.23 s |
| Production bundle | `dist/assets/index-*.js` 1,028 kB (262 kB gzip), CSS 103 kB (19 kB gzip) — the extras add ~18 kB JS / ~7 kB CSS (measured from the module sizes in the build report; the app was already over Vite's 500 kB warning before this work) |
| UI thread | no animation loop, no `requestAnimationFrame`, no `setInterval` in either extra; motion is CSS-only and disabled under reduced motion |
| Polling | the map reuses the desk's 60 s reads; the companion opens **one** `EventSource` for the page and closes it on unmount |
| Unbounded work | history capped at 40 entries; listener sets are `Set`s with unsubscribe; SSE reconnect has backoff |

## E. What the user should check themselves

- The visual result at their own window size (the extras were inspected through
  the DOM, not by pixel review).
- The autonomy pause/resume/stop controls with a real operator token, if they
  want those exercised end to end. They fail closed without one, by design.

## F. Acceptance verdict

**NovaMarket Extra 1: PASS with stated limitations.**
**NovaMarket Extra 2: PASS with stated limitations.**
**Integration/safety: PASS.**

Not claimed: pixel-level visual approval, live exercise of the autonomy
controls, or behaviour at breakpoints that were not measured. Those are listed
as limitations in the two feature reports rather than asserted as done.


## 2026-11-28 — Superseded: Atrium visual redesign

The implementation described above has been superseded. The map was rebuilt from flat plates into real isometric geometry with per-facility massing, collision-checked connection labels, an information panel and a verified status model. The ≤980 px grid fallback was deleted (it is why the page could render as eight buttons), and the eight badges now quote a single `/market/overview` snapshot.

See `docs/EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md` for the architecture, the field-to-badge table, the measured six-viewport results (0 overflow, 0 label overlaps, 0 clipping), the 62/62 test run and the acceptance table. Evidence renders: `docs/extra2-redesign/`.


## 2026-11-28 — Final independent acceptance (Extra 2)

Re-verified against a live stack (own backend 8020, Vite 5174) and the real embedded preview tab. Six defects were found and fixed: loading shown as failure, a skeleton that could return over a failed map, the Forecast chip clipped at four viewports, a real mouse click navigating before the panel could be read, zoom cropping buildings out of reach, and panel measurements reading "not reported" while the first snapshot was in flight. 62 historical tests became 69, all passing; the build is clean.

See `docs/EXTRA2_ATRIUM_FINAL_ACCEPTANCE_REPORT.md` and `docs/extra2-final-audit-2026-11-28/`. Extra 2 is accepted; in-app pixels remain unverified because the preview window is covered, while its DOM and interactions were verified directly.

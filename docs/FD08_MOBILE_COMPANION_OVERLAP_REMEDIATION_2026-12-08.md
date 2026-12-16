# FD-08 — Mobile companion overlap remediation

**Date:** 8 December 2026
**Branch:** `feature/novamarket`
**Baseline HEAD:** `f742379`
**Status:** **PASS** for the tested route and viewport set

## Scope

The floating Nova companion must never cover metric cards, controls, data text or
charts on a mobile route. It must hide when no safe slot exists and must recover
when space returns. Desktop and tablet placement must remain usable.

Not in scope: changing page layout, shrinking metric cards, changing the five-day
freshness gate, enabling ingestion, or accepting NovaMarket as a whole.

## Initial state

The 8 December full-product audit captured 23 mobile companion placements at
390×844. Nineteen of them intersected `.metric` surfaces:

| Route | Metric hits | Total intersection area (px²) |
|---|---:|---:|
| financialresearch | 2 | 5,382 |
| multiagent | 2 | 5,382 |
| manualtrading | 1 | 5,589 |
| paper | 2 | 5,382 |
| strategies | 2 | 5,382 |
| risk | 1 | 5,933 |
| analytics | 1 | 5,888 |
| optimization | 1 | 6,084 |
| ledger | 2 | 5,382 |
| autonomy | 2 | 5,382 |
| shadow | 2 | 5,382 |
| learning | 2 | 5,382 |
| adaptive | 1 | 6,084 |
| rlresearch | 2 | 5,382 |
| rewards | 2 | 5,382 |
| rltraining | 2 | 5,175 |
| eventintelligence | 2 | 5,175 |
| service | 2 | 5,382 |
| health | 2 | 5,382 |

Source: `tmp/full_product_real_user_acceptance_2026-12-08/companion-mobile.json`.
The route-specific overlap was the same mechanism in every case: the companion
used free space inside a metric card because the generic card surface was not a
named obstacle. The number of cards and their positions differ by route, but the
cause does not.

## Additional defects found during remediation

1. **`.mini-stat` cards were also unprotected.** The 44-route 390 pass found
   `discovery` with two metric intersections. The cards use `.mini-stat`, not
   `.metric`. Both classes are now named obstacles.
2. **A hidden companion could leave interactive SVG descendants.** Hidden
   visibility on the wrapper did not force every descendant out of hit testing.
   The hidden subtree now has `visibility:hidden !important` and
   `pointer-events:none !important`; no hidden route reported a companion hit.
3. **A speech bubble that did not fit hid the whole companion.** This produced
   unnecessary hide/show cycles as bubbles appeared. Placement now tries the
   full unit first, then the avatar alone. If only the bubble has no legal slot,
   the bubble is hidden and the avatar stays. The flag is exposed as
   `data-bubble-hidden`.
4. **Dynamic text was not observed.** React updates existing text nodes through
   character data, not only child-list changes. The observer now watches
   `characterData`, so a card that grows after data arrives triggers a fresh
   placement.
5. **The obstacle budget could run out before lower-page text.** The old 400-rect
   cap filled with off-screen surfaces. Off-screen elements are now culled before
   the cap, and the cap is 1,200.
6. **Single-character data text was ignored.** A `0` badge was skipped because
   the text scan required more than one character. Any non-empty text node is now
   an obstacle.
7. **Small controls and badges were dropped by a size filter.** Obstacles below
   16×10 px were discarded, so a 12 px market-move indicator could sit under the
   avatar edge. The minimum is now 2×2 px; small controls and one-character
   badges are real content.

## Implementation

| Area | File | Change |
|---|---|---|
| Placement | `web/src/companion/avatar/placement.ts` | Add `.metric`, `.mini-stat`, `.stat-card`, `[class*='metric-card']`, `[data-metric]`; viewport cull; 1,200-rect budget; single-character text; 2×2 minimum obstacle size; avatar-only fallback when the bubble cannot fit. |
| Companion lifecycle | `web/src/companion/avatar/NovaPresence.tsx` | Carry `bubbleHidden`; render the bubble only when legal; observe `characterData`; existing scroll/resize/`ResizeObserver` recalculation retained. |
| Hidden hit testing | `web/src/extras.css` | Hidden companion and all descendants are removed from visibility and pointer hit testing; blocked dialog descendants are also non-interactive. |
| Regression coverage | `web/tests/presence-regression.test.ts` | Empty metric/mini-stat surface; hidden hit target; bubble-only fallback; existing tap, drag-gate, chart/table and blocked-region tests. |

The placement search still evaluates the avatar plus bubble as one box, respects
the safe viewport and sidebar/topbar region, rejects any overlap with named or
text surfaces, and hides when no clear candidate remains. A manual position is
kept when clear and moved when auto-positioning is on and the position is not
clear.

## Verification

### Full route set

| Viewport | Routes | Visible | Hidden | Metric | Control | Text | Chart | Invisible hitbox |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1440×900 | 44 | 43 | 1 | 0 | 0 | 0 | 0 | 0 |
| 390×844 | 44 | 24 | 20 | 0 | 0 | 0 | 0 | 0 |

Source: `desktop-1440-all44.json`, `mobile-390-all44.json`.

### The 19 previously affected routes

| Viewport | Routes | Visible | Hidden | All protected intersections | Invisible hitbox |
|---|---:|---:|---:|---:|---:|
| 390×844 | 19 | 7 | 12 | 0 | 0 |
| 360×800 | 19 | 8 | 11 | 0 | 0 |
| 375×812 | 19 | 1 | 18 | 0 | 0 |

Source: `mobile-390.json`, `mobile-360.json`, `mobile-375.json`.

### Representative sizes

| Viewport | Routes | Visible | Hidden | All protected intersections | Invisible hitbox |
|---|---:|---:|---:|---:|---:|
| 768×1024 | 7 | 7 | 0 | 0 | 0 |
| 1280×800 | 7 | 7 | 0 | 0 | 0 |
| 1440×900 | 7 | 6 | 1 | 0 | 0 |

Source: `tablet-768.json`, `desktop-1280.json`, `desktop-1440.json`.

Each record measures the real companion rectangle against metric cards, buttons,
links, inputs, tables, SVG/canvas charts, and each visible text node's glyph
rectangle. The summary counts only visible companions. A hidden fallback
rectangle is not counted as an overlap; its center is separately checked with
`elementFromPoint` to prove it is not a companion hit target.

### Interaction checks

Live CDP checks on the working API and UI:

- `adaptive` at 390: hidden at the top and bottom when no slot exists; resized to
  1440 becomes visible; resized back to 390 hides again. No invisible hitbox.
- `health` at 390: visible at scroll 0, remains visible after scrolling to 600
  and moves to a new slot. Six samples at rest produced **one** distinct position
  (no flicker). A wheel over the visible avatar scrolled the page 240 px.
- `market` at 390: hide removes the element; show restores a visible companion
  with zero metric/control/text/chart hits. A synthetic pointer drag moved the
  avatar from `(292,532)` to `(292,588)`; the new slot had zero control hits and
  auto-position kept it clear.
  A tap opened the Nova workspace and no financial action was invoked.
- The avatar-only fallback was observed on mobile routes where a bubble had no
  legal slot; the avatar remained visible with zero protected intersections.
- Evidence: `interaction-valid.json`, `focused-interaction-final.json`,
  `focused-interaction-valid.out`.

## Visual evidence

- `after/mobile-390-all44/*.png` — all 44 routes.
- `after/desktop-1440-all44/*.png` — all 44 routes.
- `after/mobile-390/*.png`, `after/mobile-360/*.png`, `after/mobile-375/*.png` —
  the 19 affected routes at each required mobile size.
- `after/tablet-768/*.png`, `after/desktop-1280/*.png`, `after/desktop-1440/*.png`
  — representative sizes.
- Before geometry: `tmp/full_product_real_user_acceptance_2026-12-08/companion-mobile.json`.

## Limitations

- The companion hides on dense mobile routes by design. That is the documented
  fallback, not missing evidence of placement.
- `financialresearch` is hidden at 1440×900 and 768×1024 on the tested snapshot;
  no safe full unit or avatar-only slot was found. It is visible on other sizes
  where a slot exists.
- The following pre-existing page overflow is unrelated to the companion and
  was not changed: `rlresearch` has two SVG elements extending past the mobile
  viewport; `financialresearch` has three `.card-action` elements at 360 and 375.
- Drag was exercised with a synthetic pointer sequence because headless CDP
  mouse events did not produce pointer-move handling. The real pointer handlers
  and click gate are also covered by unit tests.
- This is not full NovaMarket acceptance. See the parent audit for unrelated
  stale-data and untested financial write workflows.

## Safety

No financial state changed. No order, approval, wallet, portfolio, broker or
ledger operation ran. No ingestion or scheduler setting was enabled or changed.
No five-day freshness rule was weakened. No NovaControl, Explore, Group 1 or
Group 2 file was modified. No commit, push, deploy or migration was made.

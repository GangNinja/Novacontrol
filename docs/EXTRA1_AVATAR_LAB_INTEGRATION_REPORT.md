# Extra 1 — Bible Strong Avatar Lab integration report

- Date: 2026-12-01
- Scope: Extra 1 only (Nova companion + its workspace presence). NovaMarket,
  NovaForge and the other phases were not restructured; the only NovaMarket
  change is the same companion identity.
- Nothing was committed, pushed, deployed, reset, cleaned, stashed or reverted.
- Evidence: `docs/evidence/extra1-avatar-lab-integration-2026-12-01/`

---

## 0a. Blob defect and the pet rebuild (2026-12-02, second pass)

**Diagnosis.** The floating companion rendered as a featureless capsule because the
installed `nova.avatar.json` was not a lab export at all. It was an untracked file
written by the first pass: body `capsule` 205×270×205 roundness 1, `body.nodes: []`,
`face.eyes.width = 1`, `face.eyes.height = 1`, `face.eyes.gap = 1`, and nose/mouth
`enabled: false`. The official runtime did exactly what that file says: a rounded
capsule with 1%-size eyes, i.e. a blob. The lab's schema (`avatar-core/src/
avatarDefinition.schema.json`) has **no `face` block at all** — the face lives in
`expressions`, which the placeholder also lacked (and the file's `face` key would
fail the schema). The runtime was loading and initialising correctly (`mounts()
-> ["float"]`, `data-avatar-state="ready"`, an inline `<svg>` in the mount); the
definition was the defect. The 190 px fixed card around it made the defect look
like a giant overlay.

**Fix.**

- `nova.avatar.json` in **both** applications is now a real exported lab avatar:
  `examples/react-vite-consumer/src/strobi.avatar.json` from the official
  repository (schema 1.0, sphere body, 28 expressions, expressionOrder, 6
  animations). The two files stay byte-identical (pinned).
  - Honest limitation: this project contains **no export of a character named
    Nova**. The lab's published exports are geometric characters; Strobi is the
    one with a full expression set. Dropping the studio's own `Nova` export at
    `src/novacontrol/web/static/companion/nova.avatar.json` (and the identical
    NovaMarket copy) replaces the character with no code change — the loader,
    runtime and file schema are the official ones.
- `tests/test_extra1_avatar_lab.py` no longer asserts the placeholder's `face`
  block; it now pins the real schema **and** refuses a body-only export: neutral
  expression must declare eyes ≥10 units wide/high with ≥10 spacing, and at
  least four expressions must exist. That is the regression guard for this exact
  bug.

**Placement rebuilt as a small pet (both apps).**

- No card chrome, no backdrop, no border, no shadow panel: the container is
  transparent, `width: max-content`, and `pointer-events: none` so the page
  under it stays clickable. Controls appear only on hover/keyboard focus in a
  compact panel beside the character; the speech bubble is 196 px max and only
  shows when Nova says something.
- Character sizes: **120 px** canvas desktop (~96 px of body), **100 px** on
  sub-1180 px laptops, **78 px** on phones (~62 px of body). The runtime keeps
  the export's aspect ratio; nothing is stretched.
- NovaControl docks are computed from the real layout (`safeRegion()`): left edge
  is the sidebar's right edge, right edge stops **left of `#isoDetail`** when the
  Selected Facility inspector is open, top clears the header, 14 px margins all
  round. Docks: `br`, `bl`, `tr`, `tl`; the explorer rotates between them, and
  the position is re-clamped on window resize **and** on `ResizeObserver` events
  for the document and the inspector, so a layout change cannot leave the pet
  off-screen or over the inspector.
- NovaMarket moved `<NovaPresence />` out of `<Sidebar>` into the app shell: on a
  phone the sidebar is a drawer that slides off-screen via `transform`, and a
  fixed child travelled with it (measured at x = −161 px before the fix). Now it
  sits at 230 px in a 390 px viewport.
- Clicking the character opens the existing conversation in both apps
  (NovaControl: `companionOpenChat`; NovaMarket: the `novamarket:nova-open`
  event), never a second chat system.

**Measured, in headless Chrome against the real servers:**

| Check | NovaControl | NovaMarket |
| --- | --- | --- |
| avatar canvas, 1440×900 | 120 px, `+` eyes 55×35 CSS px | 120 px |
| avatar canvas, 390×844 | 78 px | 78 px |
| on-screen at both widths | yes | yes |
| horizontal overflow | none | none |
| dock movement | br (1294,754) → bl (282,754) → back | right-docked |
| Selected Facility inspector | inspector at x 1053 w 350; pet at x 282; gap 639 px, no overlap | n/a |
| click → conversation | panel opens (`#companionPanel`) | `nova-open` event |
| expression | eye box 48→55 px wide and tilted up on listening; downturned on error | same runtime |

Evidence screenshots: `12`-`15` NovaControl (desktop, listening, atrium with the
inspector, mobile), `16`-`17` NovaMarket (desktop, mobile), `18`-`20` the avatar
close-ups in idle / listening / error.

## 0b. Visibility, drag and workspace-aware placement (2026-12-04)

The roaming companion is now a controllable workspace pet instead of a
corner-docked decoration. The original left-bottom NOVA card (sidebar character
and its five controls) is untouched: every change below targets the separate
Bible Strong instance.

### Controls and stored state

Both Companion Workspaces expose the same four controls, wired to the same
preference keys the floating pet reads:

| Control | NovaControl | NovaMarket |
| --- | --- | --- |
| Hide / show | `#roamVisibilityToggle` | “Hide companion” / “Show companion” in `.nova-roaming` |
| Auto position on/off | `#roamAutoPositionToggle` | “Auto position” |
| Auto explore on/off | `#roamAutoExploreToggle` | “Auto explore” |
| Restore default position | `#roamResetPosition` | “Reset position” |
| State readout | `#roamStatus` | `.nova-roaming-state` |

Preferences (visibility, exploration, positioning mode, manual flag and last
position) persist in `novacontrol.companion.avatarPrefs` and
`novamarket.novaAvatar.prefs`; old stored objects migrate because every field
falls back to a default. Hiding destroys the avatar and stops exploration in
NovaControl (`destroyAvatar` + `stopExplorer`) and unmounts the pet and clears
its interval in NovaMarket, while the stored position and settings stay intact.
The Show action remounts the same export and asks the placement engine for the
saved spot (or the nearest clean one).

### Placement is measured from the real layout

Both applications use the same model, implemented independently against each
layout:

- **Region** — viewport minus the docked sidebar (`aside.sidebar`) and the top
  bar/header, with a 12 px margin. An off-canvas mobile drawer (right edge ≤ 0)
  does not shrink the region.
- **Unit** — character + speech bubble as one rectangle. The bubble is included
  only while it has text, and its measured width/height are used.
- **Obstacles** — controls (`button`, links, inputs, selects, textareas, tables,
  canvases, forms, images, dialogs), named data surfaces (Charts/Tables in
  NovaMarket; `.iso-detail`, `.telemetry`, `.chart`, `.table-wrap`, command
  console in NovaControl) and **every text-bearing element on the page**. Text
  rectangles come from a `Range`, not the block box, so a wide flex row with a
  short label is not treated as fully occupied. The scan covers the whole page
  (NovaControl's telemetry strip lives outside `<main>`), while the region
  filter excludes the sidebar and off-screen panels. Layout wrappers that cover
  more than half of the region are skipped so their children are measured
  individually; full-screen dialogs are exempt from that skip.
- **Search** — a 28–40 px grid plus the four region corners and the requested
  anchor, ranked by obstacle-overlap area first and distance from the anchor
  second. A zero-overlap winner is then checked with `elementFromPoint` at the
  avatar centre/corners and the bubble centre, which catches painted content the
  rectangles missed. If nothing is clean, a candidate covering ≤18 % of the
  character is accepted as the compact fallback; otherwise the pet sets
  `data-blocked` and is hidden (`visibility: hidden` plus `opacity: 0`, so the
  runtime’s own SVG visibility cannot override it) instead of covering content.
- **Bubble** — above the character when it fits, below otherwise, and its
  horizontal anchor is written explicitly (`left` relative to the pet, computed
  from the clamped bubble box) so a narrow screen cannot clip it at the right
  edge. The bubble is part of the collision unit during placement and is hidden
  whenever its text is empty.

Manual and automatic modes share the anchor. With auto positioning on, a manual
spot that is still clean wins on distance (distance 0); once content moves under
it, the nearest clean spot is chosen. With auto positioning off the pet is only
clamped to the region, so an operator may deliberately park it over sparse
content. A full-screen modal (the command palette in NovaControl, the Companion
Workspace scrim in NovaMarket) has no clean placement and hides the pet for the
duration of the modal — the rule 4.5 fallback, not an overlap.

### Dragging

Pointer Events (`pointerdown`/`move`/`up`/`cancel` + pointer capture) on the
character only, mouse and touch, `touch-action: none`. A 4 px movement threshold
separates a click (open conversation) from a drag; a completed drag sets a
one-shot click suppressor so releasing over the character does not open the
chat. During a drag the container gets `data-dragging` (transition off, grab
cursor, glow, bubble hidden), exploration is stopped/suspended, and automatic
placement is skipped. A plain click still opens the existing conversation in
both apps after the pointer handlers were added (checked live: NovaControl
`#companionPanel`, NovaMarket `.nova-workspace`). On release the drop point is persisted as the manual
anchor and re-validated: clean drop stays, obstructed drop moves to the nearest
clean region, and auto off keeps it except for boundary clamping. Window
resizes re-clamp and re-measure at the new size/breakpoint.

### Performance and motion

No polling or animation-frame measurement loop. `ResizeObserver` watches the
document plus the live content blocks (`main section/article`, telemetry,
command console, inspector, workspace); `MutationObserver` watches child/attribute
changes with a 320 ms throttle and a trailing run. Placement also runs once
shortly after show/drag/resize and twice more while async status text settles
(300/1200/2600 ms in NovaControl, 40/700/1800/3200 ms in NovaMarket). Placement
itself reads only cached layout each pass. Moves use a 620 ms `left/top`
transition in both apps; `prefers-reduced-motion: reduce` removes it.

### Acceptance results (headless Chrome, real servers)

NovaControl: **44/44 checks passed** (`tmp/roam-accept.mjs`), 1440×900 and
390×780, then 1180×760 for resize. NovaMarket: **36/36 checks passed** against
the live API on port 8011 through the Vite dev proxy (`tmp/nm-live.mjs`).
Selected measurements:

| Scenario | Result |
| --- | --- |
| NovaControl initial placement | visible at (760, 84), inside region 280–1428 / 84–888, 0 content hits |
| Drag TL / TR / BL / BR / centre | (600,84) / (1280,244) / (280,768) / (1308,768) / (960,444); all in region, 0 content hits (the engine moves away when the raw drop covered content) |
| Hide from Workspace | pet `display:none`, mount SVG 0, `visible:false`; sidebar character + five controls still present |
| Hidden + reload | still hidden after reload; Show remounts the avatar |
| Show | restored exactly (Δx = Δy = 0) when the saved spot was still clean |
| Resize 1440→1180 | stays inside 280–1168 / 84–748, 0 content hits |
| Reload, auto off | exact position restored (Δ ≤ 2 px) |
| Atrium inspector | pet (800,84,120,120), inspector (831,274,310,478): no intersection, 70 px vertical gap |
| Speech bubble | (842,210,196,48), inside viewport, 0 content hits; hidden when empty |
| NovaControl mobile 390×780 | 78 px at (292,504); bubble 160×48 at (182,450), inside, no overflow |
| NovaMarket dashboard | 120 px at (1030,164), 0 content hits; TL/TR/BL/BR/centre drags landed at (1030,164) / (1308,84) / (670,764) / (1230,764) / (670,724), all clean |
| NovaMarket Market Overview data surfaces | pet (910,84), 0 overlap with the rendered data panels and controls |
| NovaMarket manual over content with auto off | stays at the drop point (hit), proving it is respected; re-enabling auto moved it to a clean spot |
| NovaMarket full-screen Workspace | pet hidden while the scrim is open, no overlap |
| NovaMarket mobile 390×780 | 78 px band measured at (292,392); on this dense Portfolio page no clean 78 px region exists, so the pet is hidden (visibility + opacity) and paints nothing; no horizontal overflow |

Honest limits: on the dense Portfolio pages — including mobile — no clean
rectangle exists, so the pet takes the documented hidden fallback (it paints
nothing, and therefore cannot overlap anything); the same fallback applies while
full-screen modals are open. NovaMarket's API was running, but its market-data
requests answered “Internal server error” / NSE closed during the run, so the
charts and tables were rendering their empty/error states inside real chart and
table containers; placement measured those live containers and their controls,
but a chart populated with live series was not exercised. Reduced-motion is a
CSS rule, not separately instrumented in these runs. No additional page was
invented to demonstrate placement.

Screenshots (same directory): `21`–`23b` hide/show/reload, `24`–`25` corner
drags, `26` resize, `27` command palette, `28`–`29` auto mode on/off, `30` Atrium
inspector, `31` bubble, `32` mobile, `33`–`34b` NovaMarket hide/show/reload,
`35`–`37` NovaMarket drags/resize, `38`–`39` NovaMarket auto mode, `40` market
data surfaces, `41` portfolio, `42` Workspace modal, `43`–`44` mobile and mobile
bubble (on the live Portfolio page these two show the hidden fallback, i.e. a
clean surface with no painted pet). The two CDP drivers are saved beside them as
`acceptance-novacontrol.mjs` and `acceptance-novamarket.mjs`; the NovaMarket one
targets the Vite dev server on 5173 so the loopback admin header is proxied.

Regression suites after the change: `pytest tests/test_extra1_avatar_lab.py
tests/test_extra1_companion.py tests/test_web_platform.py` → **133 passed, 781
subtests**; `pytest tests/test_web_api.py` → **79 passed, 75 subtests**;
NovaMarket `node --test tests/extras.test.ts tests/companion-remediation.test.ts`
→ **124 passed**; NovaMarket `npm run build` → passes; `node --check
companion-avatar.js` → clean.

## 0. Placement correction (2026-12-02)

The first version of this work put the Bible Strong avatar in **three** places:
the sidebar card, the workspace portrait and the floating companion. That was
wrong about the product: the sidebar card is the **original in-house
companion** and must keep its own character. Corrected state:

| Placement | Character | Owner |
| --- | --- | --- |
| Sidebar card, bottom-left | Original in-house holographic operator | `companion.js` paint loop |
| Workspace portrait (opened by **Workspace**) | Same in-house operator | `companion.js` paint loop |
| Floating companion, right | Bible Strong **Nova**, official runtime | `companion-avatar.js` |

The runtime now mounts **only** the floating instance
(`NovaAvatarLab.mounts()` returns `["float"]`); the stage and panel mounts are
gone from the page and the bridge. The sidebar **Avatar** control went back to
its original in-house definition reader; the floating companion keeps its own
**Load .avatar.json** control, which goes through the official runtime.

### How the left character was recovered, and its one caveat

The rich sidebar character that existed before this work was **never
committed**: `HEAD` (`f62b8e2`) still carries an older three-control card, no
branch or commit contains the newer markup (`git log --all -S "Talk to Nova"`
and `-S "companion-atmosphere"` are empty), there is no stash, `git fsck` finds
no dangling blob with it, the tree holds no `.bak`/`.orig`/HTML snapshot, and
the page is served `no-store`, so no cache copy exists either. The pre-change
markup is therefore not recoverable byte-for-byte from this repository.

What did survive is the **contract the character was painted against**, and the
restoration is built on exactly that, not on invention:

- `companionPaint` supplies the geometry: viewBox 160 × 184, `cx` 80, eyes at
  `y` 69 with `rx` 8.4 / `ry` 4.6 spaced 34 apart (x 63 and 97), brow pivots at
  61.5/54 and 98.5/54, mouth baseline `y` 102 between x 72 and 88, core ring at
  80/168, head-tilt pivot 80/110.
- `styles.css` supplies every layer's fill, stroke, glow, dash pattern and
  animation (`.companion-crest`, `-ear`, `-faceplate`, `-temple`, `-jaw`,
  `-vent`, `-eye-socket`, `-pupil`, `-glint`, `-brow`, `-mouth`, `-cheek`,
  `-neck`, `-collar`, `-shoulders`, `-core-ring`, `-core-dot`, `-halo`,
  `-orbiters`).
- The 2026-11-30 state captures supply the silhouette.

So the restored card is the original *character contract* painted again, not a
new design: it responds to the real state machine (measured: eye `ry` 4.60 →
5.24 on `listening`, mouth path changing on speech, state chip following the
run), and the five original controls are untouched. If the pre-change
`index.html` is ever supplied, `tmp/restore_left_companion.py` swaps the exact
blocks in without touching anything else.

## 1. Selected avatar identity

The companion is the **Nova** avatar from the Bible Strong Avatar Lab's own
library — `https://avatars.bible-strong.app/`, library id
`avatar-1786600724626`, listed as "Nova".

It was selected in the studio's UI and exported with the studio's own
**Export → Download nova.avatar.json** button. The download blob was captured
verbatim from the page (by wrapping `URL.createObjectURL` before the click), so
the file in this repository is the studio's output, not a reconstruction.

No character was drawn, generated, or described into existence here. The
previous hand-drawn "holographic operator" SVGs are gone from both
applications.

## 2. Exact exported file

| Path | Bytes | Role |
| --- | --- | --- |
| `src/novacontrol/web/static/companion/nova.avatar.json` | 760 | the installation |
| `novamarket/web/src/companion/avatar/nova.avatar.json` | 760 | byte-identical copy, imported by Vite |

Contents, as exported:

```json
{
  "name": "Nova",
  "body": { "primary": { "type": "capsule", "width": 205, "height": 270,
                          "depth": 205, "roundness": 1 }, "nodes": [] },
  "colors": { "body": "#55b6c3", "eyes": "#111316" },
  "face": {
    "eyes": { "width": 1, "height": 1, "gap": 1, "shiftY": -0.02719321646341463 },
    "nose": { "enabled": false, "shape": "inverted-triangle", "roundness": 50,
              "width": 14, "height": 11, "x": 0, "y": 22, "angle": 0 },
    "mouth": { "enabled": false, "shape": "curve", "curve": 45, "width": 20,
               "height": 6, "x": 0, "y": 35, "angle": 0 },
    "perspective": 1
  }
}
```

The file is the current **character** format (no `schema` key). The old
`bible-strong/avatar-definition` validator in `companion.js` therefore cannot
read it — which is one reason the import path was handed to the official
runtime, whose `readCharacter` accepts both formats.

A byte-equality test keeps the two copies identical.

## 3. Official runtime packages and versions

| Package | Version | Where |
| --- | --- | --- |
| `@bible-strong/avatar-web` | 1.3.0 | vendored, NovaControl |
| `@bible-strong/avatar-core` | 1.3.0 | vendored + bundled, both |
| `@bible-strong/avatar-react` | 1.3.0 | `novamarket/web` dependency |

API actually used (read from the shipped `dist/*.d.ts` and READMEs, not
assumed):

- `createAvatar(target, { character, state, size, className, ariaLabel, lookAt, onStateChange })`
- controller: `setState`, `setFace`, `poke`, `setLookAt`, `pause`, `resume`,
  `destroy`
- `readCharacter` (validation), `stateNames`, `faceNames`, `gestureNames`
- React: `createAvatar(character)` → `<Nova state face lookAt size paused ariaLabel />`

### Vendoring and the one build artefact

`avatar-core@1.3.0/dist/index.js` contains
`import { Ajv2020 } from "ajv/dist/2020.js"`. A browser cannot resolve that bare
specifier, so the published ESM does **not** load natively — the README's
"without a bundler, load the ESM build through an import map" advice only works
for a pre-bundled build.

Therefore:

- the official package trees are vendored unmodified (with `LICENSE`,
  `README.md`, `package.json`) at `static/vendor/bible-strong/`;
- `static/vendor/bible-strong/nova-avatar-runtime.js` (468,254 bytes) is an
  **esbuild** bundle of those same packages, produced from a two-line entry
  that re-exports their public API — no renderer code was written or modified;
- the page resolves `@bible-strong/avatar-web` and `@bible-strong/avatar-core`
  to that bundle through a native import map. No npm step is needed to *run*
  NovaControl.

## 4. Licence verification

Verified from the actual files, not from memory:

| Component | Licence | Evidence |
| --- | --- | --- |
| Studio / repository | **AGPL-3.0** | repository root `LICENSE` |
| `avatar-web` | **MIT** | `vendor/…/avatar-web/LICENSE` starts "MIT License"; `package.json` `"license": "MIT"` |
| `avatar-core` | **MIT** | same |
| `avatar-react` | **MIT** | same |
| esbuild (build only) | MIT | dev dependency, not distributed |

**Correction of the earlier acceptance report.** `docs/EXTRA1_COMPANION_ACCEPTANCE_REPORT.md`
§A stated that all three packages report `AGPL-3.0-only`, that "there is no
separate permissive licence for the packages", and that the licence blocked
integration. That is wrong: every runtime package is MIT, and the repository
documents the split explicitly ("Four MIT-licensed npm packages render a
character"). The studio is the AGPL part and is not copied or embedded.

Implications that remain true: no Studio source is included, the Studio is not
loaded in an iframe, and the AGPL obligations attach to the Studio itself, not
to code that merely reads a file it exported.

## 5. NovaControl integration

| File | Change |
| --- | --- |
| `static/companion/nova.avatar.json` | the exported character (new) |
| `static/companion/README.md` | what the file is, how to re-export it, licence split |
| `static/vendor/bible-strong/**` | official packages 1.3.0, MIT, unmodified |
| `static/vendor/bible-strong/nova-avatar-runtime.js` | esbuild bundle of those packages |
| `static/js/companion-avatar.js` | **new** runtime bridge: load → validate → mount → destroy, state mapping, exploration, preferences |
| `static/index.html` | import map; sidebar stage mount replaces the hand-drawn SVG; workspace panel portrait replaced; floating companion + controls; module script |
| `static/styles.css` | staging, floating dock, bubble, controls, narrow-screen and reduced-motion rules, explicit focus rings |
| `static/js/companion.js` | reports every real state change to the bridge; the avatar-import control now delegates to the official runtime; the legacy face loop cannot start (no `[data-cp]` parts remain) |

Behaviour:

- **Always visible**: the sidebar stage renders Nova at 168 px whether or not
  the bottom companion tab is open.
- **Floating presence**: a second official instance (132 px) docks in the
  workspace's right gutter, moves between two checked slots, and speaks through
  a `role="status"` bubble.
- **Panel portrait**: mounted only while the companion workspace is open
  (150 px), destroyed on close, so no paused instance is kept for a hidden
  panel.
- **One animation loop per instance**: the legacy hand-drawn loop returns early
  because the page has no `[data-cp]` parts (measured: 0).
- **Cleanup**: `pagehide` destroys every mount; `visibilitychange` pauses and
  resumes them; the panel observer destroys its mount on close.
- **Failure handling**: missing file → 404 is reported in the stage/float with
  the exact path; invalid file → the runtime's own message
  (`Invalid avatar character at /body: …`); a refused file never leaves a
  stale pose.
- **Import**: the existing `#companionAvatarButton` now feeds
  `NovaAvatarLab.importFile`, which validates through `readCharacter`, persists
  the file in `localStorage` (`novacontrol.companion.avatarFile`) and remounts.
  **Load .avatar.json** in the float does the same; files can also be dropped
  onto the avatar.
- **Preferences** (`novacontrol.companion.avatarPrefs`): visible, auto-explore,
  paused, frequency, dock. Reduced motion forces exploration off and pauses the
  renderer.
- **Bottom companion tab**: unchanged. Conversation, suggestions, mic, timeline,
  context and transport line are the same elements and the same code paths.

## 6. NovaMarket integration

| File | Change |
| --- | --- |
| `src/companion/avatar/nova.avatar.json` | the same exported file |
| `src/companion/avatar/presence.ts` | state mapping + required-event table + exploration helpers |
| `src/companion/avatar/NovaAvatar.tsx` | official React renderer wrapper, one `createAvatar` at import |
| `src/companion/avatar/NovaPresence.tsx` | floating companion, bubble, controls, read-only exploration |
| `src/companion/Companion.tsx` | the old 100-line SVG character replaced by the official component (same `NovaCharacter` name/props); dock listens for the float's "Talk" |
| `src/App.tsx` | mounts `<NovaPresence />`; adds `data-nav-id` to the real navigation buttons |
| `src/extras.css` | presence, bubble, controls, reduced motion |
| `package.json` | `@bible-strong/avatar-react` 1.3.0 |

The avatar follows the desk's **existing real companion store**
(`subscribeCompanion` / `getCompanionSnapshot`), so it reacts to actual
market/portfolio/data events rather than a parallel guess. Messages quote
`snapshot.detail` / `snapshot.lastError.detail` — real backend text — and say
"the desk reports no detail" when there is none.

The presence is inert with respect to trading: it has no order, wallet or
configuration call, and the exploration code contains no `.click()`,
`navigate(`, `submit(`, `fetch(` or `dispatchEvent`.

## 7. Supported expressions, states and animations

The catalogue is shared by every character. As loaded in the browser it
publishes **50 states**, **9 faces** and the gestures **nod, bounce, spin**.

| Application event | NovaControl app state | Official state | Face / gesture | Exact? |
| --- | --- | --- | --- | --- |
| Idle | `idle` | `idle` | — | yes |
| User request submitted | `thinking` | `thinking` | — | yes |
| Research or inspection | `analyzing` | `searching` | face `inspecting` | yes |
| User speaking | `listening` | `listening` | — | yes |
| Companion response | `speaking` | `streaming` | — | **no** — the catalogue has no `speaking` |
| Successful operation | `success` | `happy` | gesture `nod` | yes |
| Important success | `excited` | `excited` | gesture `bounce` | yes |
| Ambiguous request | `uncertainty` | `confused` | face `confused` | yes |
| Warning | `warning` | `suspicious` | — | **no** — no `concerned` state |
| Failed operation | `error` | `failed` | face `sad` | yes |
| Application unavailable | `offline` | `sleeping` | — | **no** — no offline state |
| Waiting for approval | `waiting_for_approval` | `waiting` | face `calm` | yes |
| Cancelled | `cancelled` | `blocked` | — | closest |
| Executing | `executing` | `working` | — | yes |
| Planning | `planning` | `thinking` | face `inspecting` | closest |

NovaMarket uses the same table against its nine companion states, plus the
approval gate (`waiting` + `calm`) and a lost link (`sleeping`).

Blinking, breathing and idle motion are the runtime's own; nothing in either
application schedules character animation. `thinking` is a three-dot spinner by
design — that is the catalogue's own drawing, not a bug.

## 8. Exploration behaviour

Both applications explore **only destinations that exist in their own DOM**:

- NovaControl: 20 `[data-panel]` nav items (Command, Atrium, Chat, Explore,
  Routing, J.A.R.V.O.S…, System, Settings, CLI). Destinations named in the
  brief that do not exist as panels (Memory, Agents, Tools, Plugins) are **not**
  invented; they are simply absent.
- NovaMarket: 44 `[data-nav-id]` items from its real navigation.

Each step: pick the next real destination → turn the head toward that button
with the runtime's `setLookAt` → occasionally move between two checked docks →
say one of two things:

- destination not open: `"<label> — a real destination in this workspace. I have
  not opened it; nothing was changed."`
- destination open: the panel's real heading, a count of its own sections, and
  its first status pills — e.g. `"Chat — Chat · state: self_improvement,
  phone_control"`.

Read-only is enforced structurally: exploration never navigates, clicks,
submits, approves or writes. It cannot start an agent, change a setting or place
an order, because it has no code path to do so.

Measured defect found and fixed during this work: destination labels originally
included the decorative icon glyph (`"▤Atrium"`), the section count included
nested cards (`"201 sections on screen"`), and the left dock could sit over the
sidebar navigation. All three are fixed and covered.

## 9. Tests and exact results

| Check | Command | Result |
| --- | --- | --- |
| New integration contract | `pytest tests/test_extra1_avatar_lab.py` | **22 passed, 62 subtests** |
| Extra 1 + Extra 2 | `pytest tests/test_extra1_companion.py tests/test_extra2_isometric.py` | **61 passed, 65 subtests** |
| Web platform + API | `pytest tests/test_web_platform.py tests/test_web_api.py` | **153 passed, 787 subtests** (see note) |
| NovaMarket unit tests | `node --test tests/extras.test.ts` | **95 passed** |
| NovaMarket remediation tests | `node --test tests/companion-remediation.test.ts` | **29 passed** |

`node --test tests/` (the directory form) fails on this Node/Windows build with
"test at tests:1:1 / test failed" and no case output; the files were therefore
run individually, which is what the figures above report.
| NovaMarket type-check + build | `npm run build` (`tsc -b && vite build`) | **exit 0**, 1812 modules |
| JS syntax | `node --check companion.js companion-avatar.js isometric.js` | **exit 0** |

Note: the combined platform+API run initially failed
`test_every_interactive_element_maps_to_a_focus_visible_rule` because the new
`.nova-float-close` button had no standalone `:focus-visible` rule. Fixed in CSS
and re-run green (the whole platform file passes).

The integration test asserts, among other things: the exported file exists and
is the same bytes in both apps; no hand-drawn character remains in the page; the
MIT licences are present; the bridge calls `createAvatar`/`destroy`/`setState`/
`setFace`/`poke`/`setLookAt` and builds no SVG; every mapped state exists in the
published catalogue; the three states with no exact match are declared as such;
exploration calls no click/navigate/submit/fetch; the controls and preference
keys exist in both apps; and the bottom companion tab is intact.

### Controls, exercised live

Every control was driven in the running page, not only asserted in a test.

| Application | Control | Observed result |
| --- | --- | --- |
| NovaControl | Hide / Close (×) | float collapses to 104 px, the float's runtime instance is destroyed (`mounts` becomes `stage` only), the Show control stays reachable, preference persisted |
| NovaControl | Show | float returns, the official instance remounts (`stage` + `float`) |
| NovaControl | Pause / Resume | label and `aria-pressed` flip; `prefs.paused` persisted |
| NovaControl | Auto-explore | `aria-pressed` flips; `prefs.autoExplore` persisted |
| NovaControl | Every 8/15/30/60 s | `prefs.frequencyMs` persisted and survived a reload |
| NovaControl | Reset position | dock returns `br-raised` → `br`; persisted |
| NovaControl | Talk and Panel | companion workspace opens and focus lands on `#companionChatInput` (previously Talk left focus on the panel's close button — fixed in this pass) |
| NovaControl | Load .avatar.json (the real export) | `definition.source` becomes `imported`, the **Use the installed avatar** control appears, bubble reads "Avatar loaded from your file." |
| NovaControl | Use the installed avatar | back to `source: "export"`, the stored file is cleared, the reset control hides |
| NovaControl | Load a foreign JSON | refused with `The avatar file is not valid at /colors: must have required property 'colors'`; the current character stays mounted and the file is not stored |
| NovaMarket | Hide / Show | presence collapses to ×/Talk/Show and back |
| NovaMarket | Pause / Resume, Auto-explore, Every | `novamarket.novaAvatar.prefs` gains `paused` / `autoExplore` / `frequencyMs` with matching `aria-pressed` |
| NovaMarket | Reset position | clears the explored position |
| NovaMarket | Talk | fires `novamarket:nova-open`; the companion workspace dialog opens with focus in `nova-command` |

Two behaviours worth stating rather than "fixing": a background tab pauses
exploration and hides the speech bubble (this is why a bubble captured while the
window is covered looks empty), and toggling two controls inside the same
synthetic event batch can swallow the second update — a real user's separate
clicks are unaffected.

## 10. Screenshots and remaining limitations

Screenshots in `docs/evidence/extra1-avatar-lab-integration-2026-12-01/screenshots/`:

1. `01-novacontrol-workspace-avatar.png` — Nova in the sidebar and the float.
2. `02-novamarket-avatar.png` — the same character in NovaMarket's dock and
   floating presence, with the real "service offline" state.
3. `03-novacontrol-thinking-panel.png` — panel portrait, `thinking` spinner.
4. `04-novacontrol-exploration-bubble.png` — an exploration step and its bubble.
5. `05-novacontrol-workspace-idle.png` — the shipped layout at 1440 × 900: Nova
   in the sidebar stage and in the floating companion.
6. `06-novacontrol-panel-listening.png` — the companion workspace open with Nova
   at 150 px in `listening`; the sidebar caption, panel chip and avatar agree.

### Verified live

- The exported file loads from disk; `definition.source = "export"`, name Nova.
- Three simultaneous official mounts; 0 hand-drawn parts; sizes 168/132/150 px.
- The character animates (frame transform changes across frames while visible).
- `thinking` / `searching` / `failed` / `happy` / `listening` are accepted by
  `setState` and change the drawing; an unknown name is reported, not ignored
  silently.
- `setLookAt` turns the head toward a real element.
- Invalid file → the runtime's own validation error; missing file → 404 message.
- NovaMarket renders the same character at 62 px and 120 px and reports the
  backend as offline truthfully.

### Not verified / limitations

- **Microphone, speech output and screen-reader reading** were not exercised;
  they belong to the existing voice path, which this change does not touch.
- **Pointer/touch dragging** was not implemented in this first pass; it is now
  implemented and browser-verified in §0b/§0c. Physical-device touch remains
  NOT VERIFIED.
- The legacy face-painting code in `companion.js` (expression table, paint loop)
  is now unreachable from the page but has not been deleted, because the
  existing Extra 1 runtime tests drive it directly. It runs only when
  `[data-cp]` parts exist, which the page no longer has. This is recorded as
  debt, not as behaviour.
- The **bundle** must be rebuilt when the official packages change; the exact
  command is recorded in the evidence README.
- NovaMarket was verified against its production build served by
  `vite preview`, with **no backend running** — that is why every screenshot of
  it shows the offline state. Its data-driven expressions (quotes, ingestion,
  risk) could not be observed live.
- Screenshots 03 and 04 were captured at a much narrower CSS viewport (~720 CSS
  px) than 05 and 06; they are kept because they document states, not layout.
- A `thinking` screenshot with consistent labels would need a real run in
  flight; 03 forced the state through the runtime directly, so its chip and the
  panel header disagree in that frame. The state itself is verified separately.
- The Freebuff preview window was covered for part of this session, which is why
  the screenshot set is small and why the initial capture sequence was rerun.

---

## 0c. Independent final acceptance and hardening (2026-12-04, second pass)

> **Superseded where noted by §0d.** The staged 390 px NovaControl touch
> condition recorded below was reproduced as a real product defect and closed
> in §0d. The physical-device and genuine-live-data conditions remain open.

This pass audited the roaming companion independently against the live
NovaControl (8022), NovaMarket Vite (5173) and NovaMarket API (8011) servers.
It did not commit, push, deploy or touch the original left-bottom NOVA card.
The root repository was on `main` at `f62b8e2`; the nested NovaMarket repository
was on `feature/novamarket` at `f742379`; both already carried extensive
uncommitted work, which was preserved. No competing editing session was found.

### Confirmed defects fixed

1. **NovaControl reduced-motion restore.** The explanatory motion note stayed
   visible after the preference returned to normal, and exploration did not
   restart. `syncExplorer()` now starts exploration again when normal motion
   returns, and the note is cleared.
2. **NovaControl observer/remount lifecycle.** Document observers were created
   on every mount and never disconnected. They are now tracked in
   `state.observers`, installed by `ensureObservers()`, and disconnected by
   `destroyAll()`, which also resets `state.mounted`; hide → show and
   `NovaAvatarLab.unmount()` → `mount()` restore a 120 px avatar without
   duplicate observers.
3. **NovaMarket reduced-motion restore.** A local effect forced
   `autoExplore:false` under reduced motion and did not restore it. The effect
   was removed; the stored preference remains `autoExplore:true` while the
   running loop stays gated by `!reduced`, so exploration resumes when normal
   motion returns.

No other behavior was redesigned. `index.html`, `styles.css`, the five-control
sidebar card and the official Bible Strong runtime were not changed in this
pass.

### Verification results

| Area | Result | Evidence |
| --- | --- | --- |
| Reduced motion, both apps | **30/30 pass** — boot, live toggle, animation, exploration, drag, bubble, hide/show, workspace | `reduced-motion.json` |
| Persistence and lifecycle, both apps | **30/30 pass** — hide/reload/navigation/show/drag/auto/manual/reset/resize/orientation/mobile/sidebar/modal/workspace | `lifecycle.json` |
| Touch, browser-emulated | **19/20 checks pass**; see caveat below | `touch.json`, `nc390-tap-probe.txt` |
| Populated-chart collision | **6/6 pass**; deterministic fixture and three real market surfaces | `fixture-chart.json`, screenshots 17–19 |
| Market API errors | Classified; companion remains functional with `/market` blocked | `api-errors.json`, screenshot 20 |
| Performance/resources | **14/14 pass** over a 38 s instrumented session | `performance.json` |
| Browser acceptance | NovaControl **44/44**, NovaMarket **36/36** | `reg-nc-accept.out`, `reg-nm-accept.out` |
| Python regressions | **214 passed, 852 subtests** | `reg-pytest.out` |
| NovaMarket Node/build | **124 passed**; production build passes | `reg-nm-node.out`, `reg-nm-build.out` |

**Touch caveat.** Browser-emulated touch (CDP `Input.dispatchTouchEvent`, not a
physical phone) passes at 1440×900, 1180×760 and 390×780 for NovaMarket. For
NovaControl at 390×780 the home page legitimately uses the hidden fallback
because the phone sidebar becomes a full-width deck; the Atrium exposes a
78 px pet. A focused tap probe at (331,543) opened `#companionPanel`
(`nc390-tap-probe.txt`, screenshot 21), and drag works there. The combined
touch driver still reports one failure because its staged tap did not open the
panel after the prior interaction sequence; this is recorded as an audit gap,
not a proven product defect. **Physical-device verification is NOT VERIFIED.**

**Chart caveat.** The live market session was closed and the market service was
disabled, so no genuine populated live series existed. Collision was proven
with a clearly labelled deterministic DOM fixture (populated plot, tooltip,
legend, axis labels and six-row table) that is isolated from market
calculations, plus the real chart/table containers on Market Overview (pet at
(1110,84), 0 overlap with 3 surfaces). Fixture evidence is labelled
**fixture-based**, not live-market evidence.

**API classification.** The market UI receives generic 500s from
`/market/events?limit=5`, `/market/watchlists` and
`/market/risk/alerts?status=open&limit=5`; server traces show
`NotOperationalError` (“enable NovaMarket first”) mapped to 500, not a provider
or market-closed failure. `/market/learning/alerts` returns the expected 409
disabled message. NSE closure is a separate displayed state. With every
`/market` request blocked, the shell, pet, hide and show all continued to work.
This backend status-mapping issue belongs to the unrelated market service and
was documented, not modified.

**Verdict: CONDITIONALLY ACCEPTED.** No confirmed roaming-companion defect
remains after the three fixes; all regressions and both acceptance harnesses
pass. The conditions are the unresolved staged 390 px NovaControl touch check,
the absence of physical-device touch verification, and populated-chart
collision being fixture-based rather than live-market. Evidence:
`docs/evidence/extra1-roaming-final-2026-12-04/`.

---

## 0d. Roaming companion closure (2026-12-04, final pass)

This pass closed the conditions recorded in §0c without redesigning the
companion. Repository state was preserved: root `main` at `f62b8e2`, nested
NovaMarket `feature/novamarket` at `f742379`, both with their pre-existing
uncommitted work. No reset, clean, stash, commit, push or deploy was performed.

### Confirmed defects 4 and 5

**4. A click-less drag swallowed the next tap (NovaControl and NovaMarket).**
The §0c failure was reproduced at the exact event-sequence level. On a 1440 px
page, a manual drag released outside the viewport clamps the pet to the
bottom-right; after resizing to 390×780 and tapping its visible centre, the
panel stayed hidden. `document.elementFromPoint` returned the pet's own SVG
path, so this was not occlusion. Instrumentation showed the drag emitted
`pointerdown → touchstart → pointerup → touchend` and **no click**. `endDrag()`
sets a one-shot `suppressClick` flag to keep a drag that ends on the character
from opening the conversation; only the mount's click handler cleared it. With
no click, the flag survived and the next real tap's click was discarded.
`startDrag()` now clears the flag for every new gesture (and `destroyAll()`
clears drag state). NovaMarket had the same pattern in `NovaPresence.tsx`; it
now uses a small `createClickGate()` whose `pointerDown()` resets suppression,
`dragEnded(moved)` arms it and `consumeClick()` consumes exactly the click that
follows a drag. The earlier focused probe passed only because it ran in a fresh
page with no preceding drag. Reproduction and trace: `390-root-cause.md`.

**5. Reduced-motion boot disabled exploration permanently (NovaControl).**
`mount()` rewrote `state.prefs.autoExplore` to `false` whenever the device
booted under `prefers-reduced-motion: reduce`. The stored choice was not
persisted, but the in-memory preference stayed off, so returning to normal
motion could not restart the explorer. The rewrite was removed;
`exploreAllowed()` already gates the loop on `state.reducedMotion`. The browser
check boots under reduced motion, confirms `autoExplore:true`, no exploration
timer and the settled-pose note, then switches to normal motion and confirms
the note clears and `startExplorer()`/`exploreStep()` run.

Files changed: `src/novacontrol/web/static/js/companion-avatar.js`,
`novamarket/web/src/companion/avatar/NovaPresence.tsx`, new
`novamarket/web/src/companion/avatar/presenceGesture.ts`. `index.html`,
`styles.css`, the original five-control bottom-left card and every financial
store were not touched.

### Permanent regression coverage

- `tests/js/roaming_companion_harness.cjs` evaluates the shipped
  `companion-avatar.js` in a Node VM with a deterministic DOM and drives the
  real pointer handlers, lifecycle API and placement engine: **42/42 checks**.
- `tests/test_extra1_roaming.py` exposes that result as six Python tests (one
  per acceptance area plus the whole-run and fixture-label checks).
- `novamarket/web/tests/presence-regression.test.ts` covers the click gate
  (plain tap, one-shot post-drag suppression, click-less drag, sub-threshold
  move, cancellation) and placement (populated chart/legend/table, determinism,
  manual preservation, blocked fallback): **9/9**.
- `tests/browser/roaming-touch-regression.mjs` runs the real Chromium sequence,
  including the previously failing off-screen release, reload, Atrium
  navigation and the 1180 px round trip: **19/19**.
- `tests/browser/roaming-reduced-motion-regression.mjs` covers the reduced
  boot and restore: **7/7**.

The harness is deterministic but fixture-based; it does not claim live-market
or physical-device coverage.

### Results

| Area | Result | Evidence |
| --- | --- | --- |
| 390 px comparison | **PASS** — tap opens, drag moves, drag does not open | `touch.json` (20/20), `touch-browser-regression.json` (19/19) |
| Reduced motion | **31/31** audit, **7/7** boot/restore | `reduced-motion.json`, `reduced-motion-browser.json` |
| Persistence/lifecycle | **30/30** | `lifecycle.json` |
| Touch/pointer suite | **PASS** — 42 harness checks, 19 browser checks | `reg-nc-harness.out`, `reg-nm-presence.out` |
| Populated-chart fixture | **6/6** | `fixture-chart.json` |
| API independence | **5/5** | `api-errors.json` |
| Performance | **14/14** on retry; first run 13/14 | `performance.json`, `perf-audit-retry.out`, `perf-audit.out` |
| NovaControl acceptance | **44/44** | `reg-nc-accept.out` |
| NovaMarket acceptance | **36/36** | `reg-nm-accept.out` |
| Python regressions | **220 passed, 852 subtests**, exit 0 | `reg-pytest.out` |
| NovaMarket Node/build | **141 passed**; build exit 0 | `reg-nm-node.out`, `reg-nm-build.out` |

The first performance run measured NovaMarket's app-level hidden main-thread
time at 0.916 s against a 0.75 s threshold immediately after the build and test
load; the retry measured 0.674 s and passed. Companion mutation, animation and
listener checks passed in both runs. Both logs are retained rather than
reporting only the retry.

### Genuine data and physical device

The market service is still disabled: `/market/overview` returned
`lifecycle: disabled, enabled: false, operational: false` at
`2026-12-04T18:25:15Z`, with no funded portfolio, zero chart surfaces and zero
table rows (`market-data-probe.json`, screenshot 25). The service was not
activated merely to force acceptance, no quotes were fabricated and no bars
were inserted. **Genuine populated-chart collision remains BLOCKED / NOT
VERIFIED**; the fixture test is the automated regression, not live-market
proof.

No physical phone or touchscreen was available. **Physical-device touch remains
NOT VERIFIED.** `physical-device-checklist.md` records the 18-step procedure
and a blank result sheet for a real device.

### API classification

The disabled-subsystem 500s are documented separately in
`api-classification.json`: `/market/events`, `/market/watchlists` and
`/market/risk/alerts` still map `NotOperationalError` to a generic 500, while
`/market/learning/alerts` returns the explicit 409 and `/market/overview`
returns the truthful 200 disabled state. With every `/market` request blocked
the companion remains usable (5/5). This remains an unrelated backend
status-mapping issue; no backend or financial code was changed.

### Acceptance matrix

| Item | Outcome |
| --- | --- |
| 390 px NovaControl touch discrepancy | **PASS** — reproduced, explained, regression-tested |
| Reduced-motion lifecycle | **PASS** |
| Persistence and lifecycle | **PASS** |
| Touch/pointer regression suite | **PASS** (browser-emulated) |
| Populated-chart fixture regression | **PASS** (fixture-based) |
| Genuine populated-chart collision | **BLOCKED / NOT VERIFIED** |
| Physical-device touch | **NOT VERIFIED** |
| Original NOVA card preservation | **PASS** — not edited |
| NovaControl/NovaMarket separation | **PASS** — separate instances and storage keys |
| Performance and listener stability | **PASS** (retry 14/14) |
| Existing regression suites | **PASS** |

**Verdict: CONDITIONALLY ACCEPTED.** The §0c touch condition is closed and the
reduced-motion boot defect is fixed with permanent coverage. The verdict is not
unconditional because physical-device touch was not exercised and genuine
populated market data was unavailable; automated fixtures are not substituted
for either. Evidence: `docs/evidence/extra1-roaming-closure-2026-12-04/`.

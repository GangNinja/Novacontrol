# Extras Redesign — Reconnaissance Report

**Date:** 2026-11-29 (local, Asia/Kolkata)
**Scope:** Extra 1 (NOVA companion and workspace) and Extra 2 (Atrium premium upgrade) in NovaMarket.
**Status:** Reconnaissance complete; no implementation change has been made yet.

---

## 1. Repository and baseline

| Item | State |
| --- | --- |
| Primary worktree | `C:/Users/NARASIMHA/OneDrive/Desktop/NovaControl` |
| Branch / HEAD | `main` / `f62b8e2` (`fix(ci): make Linux tests and type checks host-independent`) |
| Companion worktree | `C:/Users/NARASIMHA/OneDrive/Desktop/NovaControl/novamarket` |
| Branch / HEAD | `feature/novamarket` / `f742379` (`f742379 docs: complete Stage C README and gitignore`) |
| Extras application | `novamarket/web` — Vite 6, React 19, TypeScript 5.8 |
| Existing tests | `node --test tests/extras.test.ts` → **69 tests, 69 pass, 0 fail** (baseline rerun) |
| Uncommitted state | 19 paths in the `novamarket` worktree: 4 modified integration files, 3 untracked Extra source directories/files, 5 untracked Extra reports, 2 audit image directories, 4 temporary audit JSON files |

No commit, push, reset, clean, stash, branch, rebase or deployment was performed for this reconnaissance.

## 2. Other sessions and process ownership

- A separate Codex session is editing **DF-6/UIA files in the primary `main` worktree** (docs, `agentcore`, `computer`, `desktop`, and `src/novacontrol/web/static/js/render-panels.js`). Those files are preserved untouched.
- No evidence of another session editing `novamarket/web/src/companion`, `novamarket/web/src/atrium`, `novamarket/web/src/App.tsx`, `novamarket/web/src/api.ts` or `novamarket/web/src/nav.ts`.
- An existing Vite dev server is **already running** on `127.0.0.1:5173` (PID 2256, parent 11356) and the API is listening on `127.0.0.1:8011` (PID 14392). They are being reused, not restarted or killed.
- Chrome/Edge/Codex sandbox processes are the operator applications and the other session; they are not owned by this task.

## 3. Extra 1 — current implementation and gaps

Existing files:

- `web/src/companion/model.ts` — eight states, expressions, transition table, HTTP/domain/snapshot mappings and anti-fabrication guards.
- `web/src/companion/store.ts` — one bounded event store, one SSE stream, HTTP/focus/snapshot sources.
- `web/src/companion/Companion.tsx` — a 46 px circular face in a small dock; a drawer with facts, agents, timeline, error card, autonomy controls, and a state list.
- `web/src/extras.css` — dock, face, drawer and reduced-motion rules.
- `web/tests/extras.test.ts` — pure model tests plus Atrium tests; no workspace interaction test.

Observed baseline:

- The dock shows a small face icon, `Idle`, and a truncated activity line. This is the 2/10 surface the brief rejects.
- There is no conversation, task composer, context card, stage rail or task-focus interaction.
- The only explicit state input is global `focusin` on any input, which makes NOVA appear to listen while the operator types into unrelated filters.
- Every 60-second read poll passes through the same request observer as a real operator action, so background polling can briefly show THINKING and falsely imply work.
- The drawer is a generic panel; it does not expose page context, quick grounded answers, or a clear distinction between an idle desk and an unavailable link.
- The eight-state model, transition guards and real-source mappings are sound and should be retained, not replaced with a parallel event system.

## 4. Extra 2 — current implementation and gaps

Existing files:

- `web/src/atrium/layout.ts` — eight facilities, nine dependencies, two designed layouts, true 2:1 projection, badge/metric/dependency models.
- `web/src/atrium/Atrium.tsx` — SVG map, per-archetype massing, keyboard/pointer interaction, panel, dependencies.
- `web/src/atrium/atrium.css` — map card, buildings, pipes, labels, panel, responsive rules and reduced motion.
- Existing evidence: 16 baseline screenshots in `docs/extra2-redesign/` and 22 final-audit captures in `docs/extra2-final-audit-2026-11-28/`. These are **read-only and must not be overwritten**.

Observed baseline at 1440 × 900:

- The map is structurally correct but occupies only about 700 px of the available width because the empty detail panel permanently reserves a 336 px column.
- Buildings read as clean but flat geometric blocks: façades have no glazing, panel seams or lit edge details.
- The ground plane is a thin grid; there is no site composition, depth cue or landscape.
- The default panel is an empty instruction card, which weakens the premium first impression.
- Typography and status labels are legible and data-truthful; the accepted 69-test coverage and all eight routes/nine edges must remain intact.

## 5. Coupling and shared data

`/market/overview` is currently polled independently by:

- `App.tsx` (global shell),
- `companion/Companion.tsx` (dock),
- `atrium/Atrium.tsx` (map),
- plus individual pages.

For the combined experience, the app shell data should be shared with the dock and Atrium so opening either extra adds **zero** overview polls. This is an integration change and will be verified after both extras independently pass.

## 6. Licence and asset review

- The current companion is original inline SVG + CSS. No image or animation library is bundled.
- No Bible Strong Avatar Lab code or assets are present in NovaMarket; the previous report records that it was not used.
- No third-party artwork is proposed. The redesign will remain original vector/CSS, so there is no new AGPL, attribution or supply-chain obligation.
- Existing screenshots and reports are evidence, not assets to reuse or overwrite.

## 7. Safety constraints for implementation

1. Work only in the `novamarket` worktree; never edit the primary worktree's DF-6 files or NovaMarket's trading, risk, execution, portfolio or market-data implementation.
2. Do not add dependencies, backend routes, permissions or financial mutations.
3. Do not overwrite `docs/extra2-redesign/` or `docs/extra2-final-audit-2026-11-28/`; new evidence goes in date-stamped directories.
4. Preserve all 69 existing tests and add tests for new behavior.
5. Sequence: Extra 1 implementation → full Extra 1 verification and report → Extra 2 implementation → full Extra 2 verification and report → combined integration report.
6. A 10/10 score will not be claimed. Acceptance will be evidence-based, with operator review and remaining limitations stated explicitly.

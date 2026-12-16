# Group 3 Remediation Plan

**Date:** 2026-12-09
**Scope:** Phases 35–38
**Baseline verdict:** PASS WITH LIMITATIONS
**Constraint:** Do not change Group 2, NovaMarket, Explore, worktrees or Group 4.
Do not reset, clean, stash, revert, overwrite, commit, push or deploy.

## 0. Closure status (2026-12-10)

The campaign is completed. Final matrix: **103 PASS / 7 PARTIAL / 1 BLOCKED / 0
NOT TESTED / 0 FAIL / 1 NOT APPLICABLE**. Visual acceptance, roadmap governance
and the post-fix full suite are closed. Five UI defects were fixed with
regressions (D-G3-3 to D-G3-7). The remaining PARTIAL rows are the deliberate
autonomy limits, missing external model/provider, dependency installation,
non-pytest gate execution, scheduler autonomy, live communication delivery and
the full finance mutation click-through. See
[`GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md`](GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md).

## 1. Current state

The mandatory software path is present and integrated. No open critical, high or
medium defect remains. The main cross-phase flow was exercised with real service
classes and temporary state:

`VALIDATED` → `APPROVED_FOR_LAUNCH` → authorized customer workspace → linked
finance revenue.

The remaining work is bounded acceptance coverage and environmental/provider
enablement. It is not a reason to rewrite the phases.

## 2. Priority order

### P0 — Completed in this audit

1. **D-G3-1** — Phase 38 opportunity reader dead.
   - Added read-only `links.opportunities[]`.
   - Added a regression test.
   - Verified with the cross-phase run, Phase 38 suite, full mypy and API check.
2. **D-G3-2** — stale Phase 37 route count.
   - Corrected 41 to 45 in the report, matrix and status text.
3. **Baseline documents** — audit, matrix, defect register and this plan.

### P1 — Visual acceptance (next UI batch)

Run a bounded browser acceptance pass over the four workspaces:

- Business: discovery, evidence, assessment, report, experiment, lifecycle.
- Product: intake, PRD, plan, architecture, QA, defects, release, readiness.
- Customer: workspace, segment/ICP, lead, deal, communication approval, ticket,
  onboarding, success, erasure.
- Finance: venture, revenue, expense approval, journal, statements, budget,
  forecast, health, report.

Checks: controls render, validation errors are visible, no raw JSON, no secret
display, no external action button is enabled without approval, and a screen
reader/accessibility tree exposes the same values as the API.

Exit criteria: each workspace has a short evidence note and no new functional
defect above Low. Do not change backend behavior for visual-only issues unless a
real defect is found.

### P2 — Provider-backed integration (requires explicit authorization)

These items are blocked by missing providers, not by missing local code:

1. **Explore research adapter.**
   - Use the existing supported Explore interface.
   - Keep failure safe and source provenance.
   - Do not use paid or cloud execution without approval.
2. **Communication sender adapter.**
   - Keep `not_configured` as the default.
   - Preserve consent re-check, approval, policy and audit.
   - Do not send unsolicited bulk messages.
3. **Payment/bank provider.**
   - Out of scope for Group 3. Do not add a money-moving path to close a
     limitation that the phase explicitly prohibits.

Exit criteria: one authorized live call per enabled provider, recorded with
provider identity and timestamp; no credential in logs or docs.

### P3 — Governance and documentation

1. Add canonical Phase 35–38 (and Phase 39) roadmap entries in a separate
   documentation change. The audit scope stays Phases 35–38; adding a Phase 39
   entry is not permission to audit Group 4.
2. Keep the Phase 37 45-route count and the Phase 38 `links.opportunities`
   contract synchronized with the generated API reference.
3. Add a short note to the phase reports when a limitation is superseded, rather
   than silently rewriting historical evidence.

### P4 — Regression

1. Run the full repository suite after the next consolidated batch.
2. Keep Group 2 frozen; do not rerun or reclassify its 53 rows as part of Group 3.
3. Confirm `mypy src`, API reference, `py_compile` and `git diff --check`.
4. Confirm no listener, model load or temporary directory is left behind.

## 3. What not to do

- Do not add synthetic customer interviews, market facts or opportunity ideas to
  make Phase 35 look autonomous.
- Do not add a deployment, paid campaign, commit or push path to Phase 36.
- Do not add a real payment, purchase, bank or external commitment path to Phase
  38.
- Do not force a 4B/8B load at about 2.0 GB free RAM.
- Do not treat deterministic fixtures, mocked providers or TestClient responses
  as live external integration proof.
- Do not modify Group 2, NovaMarket, Explore, worktrees or Phase 39.

## 4. Acceptance gates

Group 3 remains **PASS WITH LIMITATIONS** until all of these are true:

1. No open critical/high/medium defect.
2. Focused Phase 35–38 tests pass after any change.
3. Full mypy and API reference checks pass.
4. The cross-phase flow still passes 8/8.
5. External-action boundaries remain false.
6. Visual acceptance is complete or explicitly deferred.
7. Any provider call is explicitly authorized and evidenced.

`PASS` (without limitations) requires closing the visual gap and either
authorizing the live providers or accepting them as permanent scope limits. It
does not require adding capabilities the phases explicitly prohibit.

## 5. Estimated sequencing

| Order | Work | Depends on | Risk |
|---:|---|---|---|
| 1 | Visual acceptance notes | running app | Low |
| 2 | Roadmap/documentation correction | review | Low |
| 3 | Explore adapter | provider authorization | Medium |
| 4 | Communication sender | provider authorization and policy review | Medium |
| 5 | Full regression | next consolidated batch | Low |

No step requires a rewrite of the Phase 35–38 services. No step is started by
this audit beyond the two closed defects.

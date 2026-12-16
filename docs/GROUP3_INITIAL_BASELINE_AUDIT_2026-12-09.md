# Group 3 Initial Baseline Audit

**Date:** 2026-12-09
**Scope:** Phases 35–38 (Group 3)
**Baseline revision:** `main` at `f62b8e2b0ec0ab060801857b143dea7655ff0a57`
**Verdict:** **PASS WITH LIMITATIONS**

## 1. Purpose

This audit establishes an evidence-backed baseline for Group 3 before any
large-scale remediation. It does not audit Group 4 (Phase 39), does not change
Group 2, NovaMarket, Explore or worktrees, and does not commit, push or deploy.

Group 2 remains frozen at **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED /
0 FAIL**, with **33.C** BLOCKED. No Group 2 result is reopened here.

## 2. Authoritative scope

The authoritative mapping is **Group 3 = Phases 35–38**. It is recorded in
`docs/GROUP1_SOFTWARE_REMEDIATION_CLOSURE_2026-12-07.md` and
`docs/GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md` ("Group 3 (35–38)").
Phase 39 is Group 4 and is excluded.

The phase definitions are:

- Phase 35 — Business Opportunity Validation Engine.
- Phase 36 — Product Development and Launch Pipeline.
- Phase 37 — Customer Acquisition, Sales and Support.
- Phase 38 — Business Operations and Financial Intelligence.

`ROADMAP.md` and `docs/PHASES.md` do not contain canonical entries for Phases
35–38 or 39. This is a documentation/governance gap, not a reason to invent a
different scope. The phase guides and reports, plus the Group 1 closure mapping,
were used as the authoritative implementation basis.

## 3. Baseline environment

| Item | Observed |
|---|---|
| Branch / revision | `main` / `f62b8e2b0ec0ab060801857b143dea7655ff0a57` |
| Worktree before audit | 172 entries; existing Group 2, NovaMarket, Explore and other changes preserved |
| Free RAM at baseline | about 2.0 GB |
| Listeners on 8000/8001/8027/8028/8151 | none |
| Live 4B/8B model load | not attempted; free RAM is below a safe load budget |
| External providers | no authorized Explore, email, payment or bank provider |

## 4. What was checked

1. Read the Phase 35–38 specification, guide and implementation/verification
   report for each phase.
2. Checked the real application composition for all four services, their status
   snapshots and their read-only boundaries.
3. Ran all seven focused phase test files, then reran them after the audit fix.
4. Built a disposable cross-phase scenario with the real service classes and a
   temporary `JsonStateStore`: Phase 35 validation → Phase 36 product launch →
   Phase 37 customer workspace → Phase 38 venture, revenue and read-only links.
5. Counted the authenticated route surface from `ROUTE_CONSUMERS`:
   `/business*` 17, `/product*` 35, `/customer*` 45, `/finance*` 49. Group 3 is
   therefore **146** method/path pairs. An independent check confirmed that the
   same 146 routes are declared in `ApiSurface`, that every one is marked
   authenticated, and that each status endpoint returns 401 without a token and
   200 with one. The generated API reference has 666 routes including Group 4.
6. Checked static contracts: both mypy views, the API reference, `py_compile`
   and `git diff --check`.
7. Reviewed the known limitations in the phase reports and separated software
   gaps from environmental or scope limits.

The cross-phase scenario uses real services and real persistence, but it uses
deterministic evidence and runner fixtures. It is integration evidence, not
proof of a live Explore, email, payment or bank integration, and not proof of
real LLM code generation.

## 5. Requirement result

The full 112-row matrix is in
[GROUP3_REQUIREMENT_MATRIX_2026-12-09.md](GROUP3_REQUIREMENT_MATRIX_2026-12-09.md).

| Result | Count |
|---|---:|
| PASS | 97 |
| PARTIAL | 13 |
| BLOCKED | 1 |
| NOT TESTED | 0 |
| FAIL | 0 |
| NOT APPLICABLE | 1 |
| **Total** | **112** |

The single BLOCKED row is live external Explore research. The NOT APPLICABLE row
is live external payment/banking verification, which the phase explicitly
prohibits and for which no provider or execution path exists.

## 6. Defects

### D-G3-1 — Phase 38 opportunity reader was dead (Medium, CLOSED)

`FinOpsService` accepted an `opportunities` reader, exposed
`status()["dependencies"]["opportunity_reader"] = true`, and reported the
Phase 35/36/37 readers as wired. `_linked_context()` read products and customer
references but never called the opportunity reader. A finance venture could
therefore show its product and customer but not the originating Phase 35
opportunity.

Fix: `_linked_context()` now collects the distinct `opportunity_id` values from
linked product details and resolves each through the Phase 35 reader. The
response includes:

```json
"links": {
  "products": [...],
  "opportunities": [
    {"opportunity_id": "...", "available": true, "title": "...", "stage": "validated", "verdict": "VALIDATED"}
  ],
  "customer_references": [...]
}
```

The link is read-only. No Phase 35 record is copied into the ledger. Missing or
asynchronous readers are reported as unavailable, not invented.

Regression:
`tests/test_phase38_finops_service.py::test_phase35_opportunity_reader_is_read_only_and_linked_through_the_product`.

### D-G3-2 — Phase 37 route count was stale (Low, CLOSED)

The Phase 37 report and status text said 41 authenticated `/customer*` routes.
The current `ROUTE_CONSUMERS` table has **45**. The phase-time API total of 568
also equals 523 + 45, which confirms that 41 was a documentation error. The 45
routes are authenticated and are covered by the route contract and API tests.
The report, status text and this audit now use 45. No route was added or removed
by this audit.

## 7. Cross-phase runtime evidence

Evidence file: `tmp/group3_initial_audit_2026-12-09/cross_phase_live_after_fix.json`.

| Check | Result |
|---|---|
| Phase 35 opportunity assessed and `VALIDATED` | true |
| Phase 35 report has 15 sections | true |
| Phase 36 product `APPROVED_FOR_LAUNCH` | true |
| Phase 36 external launch not executed | true |
| Phase 36 artifact external deployment false | true |
| Phase 37 workspace created from the launched product | true |
| Phase 37 launch authorized | true |
| Phase 38 product link available | true |
| Phase 38 opportunity link available | true |
| Phase 38 customer reference link available | true |
| Revenue recognized, invoiced and booked at 1,100.00 | true |
| Tax recorded at 110.00; no cash collected | true |
| No payment, purchase, bank change or external commitment | true |

The scenario writes only to a temporary directory. No model is loaded and no
network provider is called. The result proves the real composition, state and
read-only link behavior across the four services, not the quality of external
providers or real generated code. The separate auth surface check runs the real
FastAPI app in-process and confirms the 146-route declaration and token gate.

## 8. Tests and static checks

| Check | Result |
|---|---|
| Group 3 focused suite before fix | 143 passed, 0 failed |
| Group 3 focused suite after fix | **144 passed, 0 failed**, 103 warnings, 49.10 s |
| Phase 38 focused suite after fix | 30 passed |
| `mypy` on Group 3 packages | clean, 42 files |
| `mypy src` | clean, **563 files** |
| `generate_api_reference.py --check` | exit 0 |
| `py_compile` changed files | exit 0 |
| `git diff --check` | exit 0 |
| Auth surface | 146/146 declared, 146/146 authenticated, no mismatches; 401 without token and 200 with token on all four status routes |
| Full repository suite after one-file fix | not rerun |
| Prior full repository suite | 7,123 passed, 4 skipped, 0 failed |

The full suite was not rerun after the audit fix. This is a bounded limitation;
the changed package and its tests were rerun, and the full source type check is
clean.

## 9. Environmental and scope blockers

1. **Live Explore research.** No authorized/configured Explore provider was
   available. Phase 35 research success and failure paths are tested with
   injected providers; no live external query was made.
2. **Live customer communication.** No communication sender exists, so send
   operations report `not_configured`. Consent, approval, policy and audit paths
   are implemented and tested.
3. **Payment, bank and purchase execution.** Phase 38 intentionally has no
   provider or execution path. "Paid" is a recorded observation. This is
   enforced, not a defect.
4. **Real code generation and external deployment.** Phase 36 default agents are
   advisory and the built-in test runner is pytest-only. The release and launch
   seams are tested with deterministic executors. No deployment, paid campaign,
   commit or push exists.
5. **Visual acceptance.** The UI markup, renderer dispatch, HTTP behavior and
   static contracts were tested. A full browser click-through of every control
   was not performed, so visual-only rows are PARTIAL.
6. **Model capacity.** No 4B/8B model was loaded because free RAM was about
   2.0 GB. Group 3 does not require a model for its deterministic paths.

## 10. Preservation

- Group 2 result is unchanged and no Group 2 file was edited.
- NovaMarket was not imported, changed or merged.
- Existing Explore files, docs and worktrees were not changed.
- Phase 39 and Group 4 were not audited or modified.
- No reset, clean, stash, revert, overwrite, commit, push, deploy or paid call was
  made.
- No server was left running.

## 11. Remediation order

1. **D-G3-1** — fixed and closed with a regression.
2. **D-G3-2** — documentation count corrected.
3. **Visual acceptance** — perform a bounded browser click-through of the four
   workspaces when requested.
4. **Provider work** — add Explore/email adapters only after explicit
   authorization and credentials; keep sends and external calls disabled by
   default.
5. **Governance** — add canonical roadmap entries for Phases 35–38 (and 39) in a
   separate documentation change, without changing the audit scope.
6. **Full regression** — run the complete suite after the next consolidated
   batch, not for this one-file fix.

## 12. Final verdict

**PASS WITH LIMITATIONS.**

All four phases are composed and functioning on their real services. The main
cross-phase flow reaches `VALIDATED` → `APPROVED_FOR_LAUNCH` → an authorized
customer workspace → linked finance revenue, with all external-action boundaries
false. No critical, high or open medium software defect remains. The limitations
are the absence of live external providers, deterministic rather than real code
generation/execution, incomplete visual click-through, the missing canonical
roadmap entries, and the decision not to rerun the full repository suite after a
single-file fix.

# Group 3 Defect Register

**Date:** 2026-12-09
**Scope:** Phases 35–38
**Baseline:** `f62b8e2b0ec0ab060801857b143dea7655ff0a57`

## Severity and status

| Severity | Meaning |
|---|---|
| Critical | Data loss, unsafe external action, or complete phase blocker. |
| High | A required workflow is unavailable or materially wrong. |
| Medium | A required integration is missing or misleading, with a workaround or bounded impact. |
| Low | Documentation, count, wording or cosmetic issue. |

No critical or high defect was found. One medium integration defect and one
low documentation defect were found and closed during this audit.

## Defects

### D-G3-1 — Phase 38 accepted a Phase 35 reader but never used it

| Field | Value |
|---|---|
| Phase | 38 |
| Severity | Medium |
| Type | Integration / dead dependency |
| Status | **CLOSED** |
| Found by | Code inspection during the initial baseline audit |

**Description.** `FinOpsService.__init__` accepted an `opportunities` reader and
`status()` reported `dependencies.opportunity_reader` as `true`. However,
`_linked_context()` only resolved linked products and customer references. It
never called the opportunity reader, so a venture could not show the Phase 35
opportunity that produced its product.

**Impact.** The Phase 38 read-only Phase 35 link was reported as configured but
was not present in the finance detail response. This contradicts the phase's
read-only integration claim and makes the status flag misleading. No ledger data
was corrupted and no external action occurred.

**Fix.** `_linked_context()` now:

1. collects distinct `opportunity_id` values from linked product details;
2. resolves each id through the Phase 35 reader;
3. returns a read-only `links.opportunities[]` list with id, title, stage and
   verdict;
4. reports missing, asynchronous or unconfigured readers as unavailable instead
   of inventing a record.

The fix is additive. Products remain the link source; no Phase 35 record is
copied into the venture.

**Regression.**
`tests/test_phase38_finops_service.py::test_phase35_opportunity_reader_is_read_only_and_linked_through_the_product`.

**Verification.**

- Phase 38 focused suite: 30 passed.
- All seven Group 3 test files: 144 passed.
- Cross-phase run: `phase38_linked_opportunity: true`; all 8 checks true.
- `mypy src`: clean on 563 files.
- API reference check: exit 0.

**Residual risk.** A linked product with no `opportunity_id` cannot produce an
opportunity link. That is correct: the system reports a missing link instead of
guessing. A product reader that returns an asynchronous object is reported as
unavailable.

### D-G3-2 — Phase 37 route count was understated

| Field | Value |
|---|---|
| Phase | 37 |
| Severity | Low |
| Type | Documentation / route contract count |
| Status | **CLOSED** |
| Found by | Independent route count during the audit |

**Description.** The Phase 37 report and status text said 41 authenticated
`/customer*` routes. `ROUTE_CONSUMERS` has 45. The phase-time total of 568 also
equals 523 + 45, which confirms that 41 was a counting error.

**Impact.** Readers could undercount the authenticated customer surface or
mistrust the route contract. The four extra routes already existed and all use
`require_auth`; no route was missing or unprotected.

**Fix.** The Phase 37 report, its acceptance matrix, the status text and this
audit now use 45. The generated API reference remains in sync; this correction
does not change the route table.

**Verification.** `S` route count: `/customer*` = 45. API route contract test and
`generate_api_reference.py --check` pass.

**Residual risk.** None for runtime. Historical phase narrative may still use
older totals where it describes a different point in time.

### D-G3-3 — Business detail click recursed until the page froze

| Field | Value |
|---|---|
| Phase | 35 |
| Severity | High |
| Type | Frontend binding / infinite recursion |
| Status | **CLOSED** |

**Description.** `window.loadBusinessOpportunity` replaced the global
`loadBusinessOpportunity` binding, then its task closure called
`loadBusinessOpportunity(id)`. The call resolved back to the wrapper, so every
click started another `run()` and the page froze before the request settled.

**Fix.** The implementation is now `loadBusinessOpportunityDetail`; the wrapper
calls that distinct name.

**Regression.** `tests/test_phase35_business_opportunity.py::FrontendContractTests::test_business_detail_wrapper_cannot_call_itself`.

**Verification.** Real Chrome click opens the Business detail; the list, detail,
filter-empty and loading/error paths were captured at both viewports.

### D-G3-4 — Product detail click recursed until the page froze

| Field | Value |
|---|---|
| Phase | 36 |
| Severity | High |
| Type | Frontend binding / infinite recursion |
| Status | **CLOSED** |

**Description.** `render-product.js` had the same self-recursive wrapper for
`loadProductProject`.

**Fix.** The implementation is `loadProductProjectDetail`; the wrapper and both
internal refresh paths call it.

**Regression.** `tests/test_phase36_product_api.py::ProductApiTests::test_frontend_workspace_is_served_and_wired`.

**Verification.** Real Chrome opens the product workspace and completes a
launch-readiness refresh without a page error.

### D-G3-5 — Product launch readiness refresh started a second run

| Field | Value |
|---|---|
| Phase | 36 |
| Severity | Medium |
| Type | Frontend mutation refresh |
| Status | **CLOSED** |

**Description.** After a product mutation, `refreshProductAfterMutation()` still
called `loadProductProject`, which now resolved to the window wrapper. The UI
reported `Cannot read properties of undefined (reading 'id')` after the API had
already succeeded.

**Fix.** Both internal refresh paths call `loadProductProjectDetail`.

**Regression.** The same Phase 36 frontend contract test now rejects internal
wrapper calls.

**Verification.** The launch-readiness button returned to the rendered detail
with no page error.

### D-G3-6 — Phone top deck left the workspace only 147 px tall

| Field | Value |
|---|---|
| Phase | 35–38 shared shell |
| Severity | Medium |
| Type | Responsive layout |
| Status | **CLOSED** |

**Description.** At 390×844 the wrapped navigation and companion made the
sidebar 697 px tall. The workspace received 147 px and was effectively clipped.

**Fix.** On phones the deck is bounded to `40dvh`, scrolls itself, its navigation
is not flex-shrunk, and the workspace keeps `min-height: 0`. Long evidence text
wraps so it cannot widen the panel.

**Regression.** `tests/test_web_platform.py::...test_phone_deck_keeps_workspace_usable_and_wraps_long_evidence`.

**Verification.** Measured workspace height 506 px, sidebar scrollable to Finance,
Finance panel active after a real nav click; screenshots at 390×844.

## Observations (not defects)

| ID | Topic | Note | Disposition |
|---|---|---|---|
| O-G3-1 | Canonical roadmap entries | No Phase 35–38 entry existed in `ROADMAP.md` or `docs/PHASES.md`. | **RESOLVED:** entries added in the closure campaign. |
| O-G3-2 | Live Explore | No authorized/configured provider, so live research is BLOCKED. | Accept as environmental; do not simulate a success. |
| O-G3-3 | Live communication | No sender exists; sends report `not_configured`. | Accept; add adapter only with authorization. |
| O-G3-4 | External finance | Payment, bank and purchase execution is prohibited. | Correct boundary; not a defect. |
| O-G3-5 | Real code generation | Built-in agents are advisory; execution uses deterministic test runners. | Phase limitation; document, do not overclaim. |
| O-G3-6 | Visual pass | No full browser click-through of the four workspaces. | **RESOLVED:** clicked at 1440×900 and 390×844; evidence in `tmp/group3_complete_remediation_2026-12-09/`. |
| O-G3-7 | Full suite after fix | One-file fix was checked by focused tests and full mypy, not a full rerun. | **RESOLVED:** post-fix full suite ran in three non-overlapping batches with 0 failures; see the closure report §8 and `suite_batch_{1,2,3}_final*.log`. |

## Summary

| Status | Count |
|---|---:|
| Open critical | 0 |
| Open high | 0 |
| Open medium | 0 |
| Open low | 0 |
| Closed | 6 |

No defect requires a Group 3 code change before the next ordinary batch. The
remaining items are environmental, scope-defined or acceptance-coverage limits.

## Package A addendum (2026-12-15)

- Synthesis had no unsupported-claim gate: **fixed** (`business/synthesis.py`); requirement 35.22 PARTIAL, limits recorded.
- Scheduler required manual dispatch: **fixed** (product autonomy tick); requirement 36.22 PARTIAL.
- Concurrent autonomy ticks double-counted dispatched tasks: **fixed** with per-product claims; each task runs once.
- Open: `tests/test_remaining_modules.py` Ollama tests failed once in a combined run (2 failures), then passed 3/3 reruns and in the focused run. Cause not proven; recorded as an open risk.
- Open: Package D subtest discrepancy (4,767 vs 4,769) remains unresolved.
- Open: 36.11 code generation; 35.24 live Explore; Phase 36 rows 13 and 15.

## Package A closure pass updates (2026-12-15)

- Sensitive tasks could run without authorization in the tick path: fixed by gate in `run_task`. Tests 30–41; HTTP approval test. Status: fixed, verified on isolated store.
- Stale `review_reason` after a task passed the gate: fixed in `run_task`. Status: fixed.
- Ollama detect/build tests failed once (`focused.log`): not reproduced. Status: UNRESOLVED flake, not closed.
- Live discovery not tested (no credentials). Status: BLOCKED.

## Package A final closure pass (2026-12-15)

- Defect: the autonomy tick skipped every READY sensitive task, even with a valid approval, and left no refusal record. Status: **fixed** in `ProductService.autonomous_tick` (parks only when `_sensitive_task_refusal` returns a reason; writes `sensitive_task_refused`, actor `autonomy`, `authorized: false`, and persists). Evidence: `tests/test_group3_package_a_autonomy.py` tests 42, 44; `ProductAutonomyApplicationTests::test_sensitive_task_runs_through_the_tick_only_after_http_approval`; `integration_acceptance.py` approved-sensitive checks.
- Defect: blocked state was not visible in the product UI. Status: **fixed** in `render-product.js` (renders `task.review_reason`); covered by `test_task_review_reason_is_rendered_in_the_workspace` (static JS assertion only; the workspace was not viewed in a browser).
- Defect: `GET /product/status` did not expose the autonomy state that `/product/status` clients need. Status: **fixed** (`ProductService.status()` adds `autonomy`); covered by `ProductAutonomyApplicationTests`.
- Open: no revoke route for sensitive approvals. Invalidation is covered by expiry, malformed expiry, role/task/product mismatch and restart re-checks (tests 35, 36, 37, 43, 44). Status: open limitation.
- Open: Ollama detect/build test failure (`focused.log`): not reproduced in 10 loop runs (160 passed each) and 5 isolated runs (7 passed each). Root cause not proven. Status: **UNRESOLVED**, retained blocker.
- Open: live discovery / external providers not tested (no credentials). Status: BLOCKED.
- Open: Package D subtest gap (4,767 vs 4,769). Status: OPEN, separate reconciliation item (`docs/GROUP3_PACKAGE_D_ACCEPTANCE_2026-12-12.md` §7.2).

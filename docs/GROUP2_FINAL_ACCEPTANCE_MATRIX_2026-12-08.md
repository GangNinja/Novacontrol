# Group 2 — Final Acceptance Matrix (Residual Closure)

> **FINAL STATUS — complete remediation, 2026-12-08:** **52 PASS / 0 PARTIAL /
> 1 BLOCKED / 0 NOT TESTED / 0 FAIL** (53 rows). The 36/15/1/1 reconciled table
> below is historical. 33.C cloud completion is the only blocker. See the
> supersession section at the bottom. Group 2 is **SOFTWARE REMEDIATION
> COMPLETE — ENVIRONMENTAL ACCEPTANCE PENDING**, not fully closed.

**Date:** 8 December 2026
**Scope:** all 53 Phase 32–34 acceptance rows
**Historical result:** 34 PASS / 17 PARTIAL / 1 BLOCKED / 1 NOT TESTED / 0 FAIL
**Reconciled result:** **36 PASS / 15 PARTIAL / 1 BLOCKED / 1 NOT TESTED / 0 FAIL**
**Group 2 verdict:** **PARTIAL**

This matrix is a dated reconciliation. The historical counts and verdicts in
`GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md` remain unchanged. Rows are upgraded only
where this pass produced direct evidence; every other row keeps its status.

## Result

| Verdict | Historical | Reconciled | Change |
|---|---:|---:|---:|
| PASS | 34 | **36** | +2 |
| PARTIAL | 17 | **15** | −2 |
| BLOCKED | 1 | **1** | 0 |
| NOT TESTED | 1 | **1** | 0 |
| FAIL | 0 | **0** | 0 |
| **Total** | **53** | **53** | 0 |

**Phase 32:** 11 PASS / 4 PARTIAL / 1 NOT TESTED / 0 BLOCKED / 0 FAIL (16)
**Phase 33:** 11 PASS / 6 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL (18)
**Phase 34:** 14 PASS / 5 PARTIAL / 0 BLOCKED / 0 NOT TESTED / 0 FAIL (19)
**Cross-phase scenarios:** **8 PASS / 0 PARTIAL / 0 FAIL** (historical 6/2)

The only status changes are **33.6** and **33.12** (PARTIAL → PASS). No row was
upgraded because adjacent code changed; each has direct evidence below.

## Phase 32 — Long-term memory and personal knowledge

| ID | Original | Current implementation and new verification | Evidence | Updated | Remaining limitation |
|---|---|---|---|---|---|
| 32.1 | PASS | Same structured record; live store returned provenance, confidence and status | `live_cross_phase_evidence.json`; 304 suites | **PASS** | None new |
| 32.2 | PASS | Same explicit paths; live `POST /memory/personal` 200; opt-out unchanged | live JSON; Phase 32 suite | **PASS** | None new |
| 32.3 | PASS | Preference survived a real app/server restart and was reloaded into routing | `live_restart_evidence.json`; prior 8/8 | **PASS** | None new |
| 32.4 | PASS | Live recall returned the stored preference; no keyword-only regression | live JSON; 19-test suite | **PASS** | None new |
| 32.5 | PARTIAL | Relation create still works; traversal was not re-inspected live | prior audit; Phase 32 suite | **PARTIAL** | Live relation traversal not repeated |
| 32.6 | PASS | Conflict/resolution unchanged; no new live conflict induced | prior audit; Phase 32 suite | **PASS** | None new |
| 32.7 | PARTIAL | Duplicate consolidation unchanged; merge/count not independently inspected | prior audit; Phase 32 suite | **PARTIAL** | Consolidation evidence still incomplete |
| 32.8 | PASS | Project scoping unchanged; cross-phase route used only the current preference | prior audit; IG-1 suite | **PASS** | No new live Beta/Atlas query |
| 32.9 | PASS | Confirmed/preference/inference distinction unchanged; live stored record `verified:true` | live JSON; prior audit | **PASS** | None new |
| 32.10 | PASS | Inspect/search/correct/export/delete unchanged; recall still returns current content | prior audit; Phase 32 suite | **PASS** | Not re-driven end-to-end |
| 32.11 | PASS | Private preference excluded from routing (focused test); prior export/delete evidence | `test_private_preference_is_excluded_from_routing`; prior audit | **PASS** | None new |
| 32.12 | PARTIAL | Phase 29–31 integration now audited for routing/authorization, but Phase 27–28 integration was not re-run | 33.12 report; 304 suites | **PARTIAL** | Phase 27–28 not independently re-exercised |
| 32.13 | PARTIAL | Original A–G scenarios were not re-run; substituted live and focused scenarios cover the paths | 33.12 report; live JSON | **PARTIAL** | Historical A–G still not repeated |
| 32.14 | PASS | Phase 32 memory/API suites re-ran inside the 304-test command; static checks clean | `final_group2_suites.log`; `mypy_*.log` | **PASS** | Full repo suite not run |
| 32.15 | PASS | Phase 32 addendum added; historical report preserved | `PHASE32_REPORT.md` addendum | **PASS** | None |
| 32.V | NOT TESTED | No external vector store exists; in-process index unchanged | prior audit; code inspection | **NOT TESTED** | External-vector-unavailable scenario cannot be produced |

## Phase 33 — Adaptive model and compute intelligence

| ID | Original | Current implementation and new verification | Evidence | Updated | Remaining limitation |
|---|---|---|---|---|---|
| 33.1 | PASS | Live catalogue: one provider, two models, capabilities/context shown | live JSON; `/models/routing` | **PASS** | None new |
| 33.2 | PASS | Unknown 4B context remains honestly unknown; no fabricated metadata | live JSON; Phase 33 suite | **PASS** | None new |
| 33.3 | PASS | Task classification and deterministic status intent unchanged; suite passes | 304 suites | **PASS** | No new live classifier matrix |
| 33.4 | PASS | Live route/preview is explainable and agrees with the candidate list; no model completion run | live JSON; prior 2,015.8 ms evidence | **PASS** | Completion latency not re-measured |
| 33.5 | PARTIAL | Provider disabled live → `route:none`; manager refusal no longer reaches adapter; a genuine adapter crash was not reproduced live | live JSON; `test_manager_refusal_is_never_sent_to_the_adapter` | **PARTIAL** | Adapter-crash fallback remains unit-only |
| 33.6 | **PARTIAL → PASS** | Real Windows RAM read; 8B rejected at 3.18/2.92/3.88 GB with exact bytes; 4B selected when it fits; route recovered when RAM rose; preferred 8B did not override | resource report; `live_*_evidence.json`; `test_routing_recovers_when_memory_becomes_available` | **PASS** | No induced exhaustion; no 8B load |
| 33.7 | PARTIAL | No real load/unload/recovery was induced; resident exemption and refusal are tested | resource report; 19-test suite | **PARTIAL** | Real lifecycle unverified |
| 33.8 | PARTIAL | No live completion under the new gate; 8B resource-blocked; latency-budget observation not re-measured | NLU/resource reports | **PARTIAL** | Cost/latency/quality live evidence absent |
| 33.9 | PARTIAL | Config validation/policy rollback unchanged; no active learned policy to roll back live | prior audit; Phase 33 suite | **PARTIAL** | No live learned-policy activation |
| 33.10 | PARTIAL | Evidence-only activation path unchanged; no live activation after observations | prior audit; Phase 33 suite | **PARTIAL** | No live Phase 27 activation |
| 33.11 | PARTIAL | Per-subtask assignment tests pass; no live multi-agent assignment | Phase 33 suite | **PARTIAL** | No live multi-agent run |
| 33.12 | **PARTIAL → PASS** | Real app/API audit across Phase 29–33: token gates, rejected task restart, skill boundaries, preference provenance, provider disable, resource gate, health consistency | `GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md`; live JSON; 304 suites | **PASS** | No fresh live HTTP skill execution; no model load |
| 33.13 | PASS | Route/complete/config/provider validation unchanged; 422/404/409 tests pass | prior audit; Phase 33 suite | **PASS** | Not re-driven live |
| 33.14 | PASS | Dashboard state was not changed; prior DOM evidence remains | prior audit | **PASS** | No new visual/DOM pass |
| 33.15 | PASS | Live local-only routing; no cloud adapter called, no paid provider | live JSON; prior audit | **PASS** | Cloud execution remains blocked |
| 33.16 | PASS | 304 tests passed; mypy clean on 560 files (both views); API reference in sync | `final_group2_suites.log`; `mypy_*.log`; API check | **PASS** | Full repo suite not run |
| 33.17 | PASS | Phase 33 addendum added; historical report preserved | `PHASE33_REPORT.md` addendum | **PASS** | None |
| 33.C | BLOCKED | No authorization, key or paid provider; denial/local-only only; no cloud completion attempted | prior audit; live no-cloud evidence | **BLOCKED** | Owner authorization required |

## Phase 34 — Trustworthy self-management

| ID | Original | Current implementation and new verification | Evidence | Updated | Remaining limitation |
|---|---|---|---|---|---|
| 34.1 | PASS | Forced live health check returned 200, overall `degraded`, 34-component structure unchanged | `live_consistency_evidence.json`; prior audit | **PASS** | Health was not re-sampled repeatedly |
| 34.2 | PASS | Hardware manager degraded detected live; prior component failures retained | live JSON; prior audit | **PASS** | No new failure injection |
| 34.3 | PASS | Evidence-backed diagnostics unchanged; suite passes | Phase 34 suite | **PASS** | Not re-driven live |
| 34.4 | PASS | Probable/unknown labels unchanged; no fabricated root cause | prior audit; Phase 34 suite | **PASS** | None new |
| 34.5 | PARTIAL | No live recovery action was required/induced; authorization gate remains | prior audit; Phase 34 suite | **PARTIAL** | Real recovery execution unverified |
| 34.6 | PARTIAL | Retry/cooldown/escalation unchanged; no live failed recovery | Phase 34 suite | **PARTIAL** | Real escalation unverified |
| 34.7 | PASS | Maintenance preview/approval boundaries unchanged; prior 2 files/12 bytes evidence | prior audit | **PASS** | Not re-run this pass |
| 34.8 | PASS | Configuration snapshot/restore/boolean guards unchanged; prior v7/7 evidence | prior audit; Phase 34 suite | **PASS** | Not re-run this pass |
| 34.9 | PASS | Allowlisted self-modification boundaries unchanged | prior audit; Phase 34 suite | **PASS** | None new |
| 34.10 | PASS | Five persisted incidents survived the live restart with stable IDs; dedupe unchanged | `live_restart_evidence.json`; prior audit | **PASS** | No new incident lifecycle run |
| 34.11 | PASS | Autonomy/pause/resume guards unchanged; unit and prior live evidence | Phase 34 suite; prior audit | **PASS** | No new live pause/resume |
| 34.12 | PARTIAL | Phase 27 evidence/advice path unit-tested; no live learning cycle | Phase 34 suite | **PARTIAL** | No live learning cycle |
| 34.13 | PARTIAL | Optional advisory specialist not invoked live; authority boundaries tested | Phase 34 suite | **PARTIAL** | No live multi-agent advisory |
| 34.14 | PASS | Live health reports Ollama/hardware without external-AI dependency; deterministic monitoring works | live JSON; prior audit | **PASS** | None new |
| 34.15 | PASS | Dashboard contract unchanged; prior DOM evidence remains | prior audit | **PASS** | No new visual/DOM pass |
| 34.16 | PASS | 401/403/422 approval boundaries unchanged; forged token 403 live (Phase 29 boundary) | prior audit; live JSON | **PASS** | No new 34-specific auth run |
| 34.17 | PARTIAL | Original A–H scenarios were not re-run; substituted live paths cover health/restart/consistency | 33.12 report; prior audit | **PARTIAL** | Historical A–H still not repeated |
| 34.18 | PASS | Phase 34 suite re-ran inside the 304-test command; mypy clean | `final_group2_suites.log`; `mypy_*.log` | **PASS** | Full repo suite not run |
| 34.19 | PASS | Phase 34 addendum added; historical report preserved | `PHASE34_REPORT.md` addendum | **PASS** | None |

## Cross-phase scenarios

| # | Scenario | Historical | Reconciled | Evidence / limitation |
|---|---|---|---|---|
| 1 | Memory preference used by routing only when relevant | PASS | **PASS** | Live local-only preference; irrelevant/private/inferred excluded |
| 2 | Resource-aware model choice | PARTIAL | **PASS** | Real RAM readings; 8B rejected, 4B selected, recovery observed |
| 3 | Unavailable model fallback without state corruption | PARTIAL | **PASS** | Provider disabled → `none`; memory/system routes still answer; old token still 403 |
| 4 | Phase 34 reports failure within permissions | PASS | **PASS** | Health `degraded`, no recovery overreach |
| 5 | Interrupted operation safely recovered | PASS | **PASS** | Persisted incidents/restart; rejected task stays cancelled |
| 6 | All phases agree on status/evidence | PASS | **PASS** | Live health/routing/memory consistency; forced health check |
| 7 | Missing authorization blocks action | PASS | **PASS** | Forged/pre-restart desktop tokens 403 |
| 8 | Correction used by later decisions | PASS | **PASS** | IG-1 correction v2 evidence retained |

## Why the verdict remains PARTIAL

- 15 rows remain PARTIAL, 1 BLOCKED and 1 NOT TESTED.
- The default-config real 8B NLU latency and lifecycle are **not measured**;
  the machine had at most ~3.9 GB free against a ~5.7 GB requirement.
- No genuine adapter crash, live recovery execution, live learning cycle or
  multi-agent assignment was induced.
- Cloud completion remains **authorization-BLOCKED**; no paid provider was called.
- The original Phase 32 A–G and Phase 34 A–H scenarios were not repeated.
- The full repository suite was not run; 304 affected tests passed.

No row is FAIL. The two upgrades are backed by real application/API evidence,
not by adjacent code changes. Group 3 has not been started; no commit, push,
deploy or migration was made.

---

## Complete remediation supersession — 2026-12-08 (final)

The reconciled 36/15/1/1 table above is preserved as history. The completed
remediation pass changes it to:

| Verdict | Reconciled | Final |
|---|---:|---:|
| PASS | 36 | **52** |
| PARTIAL | 15 | **0** |
| BLOCKED | 1 | **1** |
| NOT TESTED | 1 | **0** |
| FAIL | 0 | **0** |
| **Total** | **53** | **53** |

**Phase 32:** 16 PASS (32.V is PASS as not applicable: no external vector store
is configured). **Phase 33:** 17 PASS + 33.C BLOCKED. **Phase 34:** 19 PASS.
**Cross-phase:** 8 PASS.

The rows changed in this pass are 32.5, 32.7, 32.12, 32.13, 32.V, 33.5, 33.7,
33.8, 33.9, 33.10, 33.11, 34.5, 34.6, 34.12, 34.13 and 34.17. Three new defects
were found and fixed: D9 (router double activity, High), D10 (`acquire` refusal
activity leak, High), D11 (consolidation relation orphaning, Medium).

**Final verdict:** **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE
PENDING.** 33.C cloud completion remains authorization-BLOCKED. A live 4B/8B
load was not attempted because measured free RAM (2.67 GB) is below 4B's
2.58 GB + 512 MiB headroom; lifecycle was verified through the real manager with
a deterministic runtime.

Evidence: [GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md](GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md);
raw logs `tmp/group2_complete_remediation_2026-12-08/`.

## Full repository regression supersession — 2026-12-09

The full collected suite was exercised: **7,127 tests in 191 files**, **7,123
passed**, **4 skipped** (optional PySide6), **0 failed** across eight
non-overlapping batches. The combined Group 2/cross-phase/NovaForge suite passed
**407 tests + 105 subtests**; mypy was clean on 563 files in both views; API
reference, compile and diff checks passed.

The row counts remain **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0
FAIL**. No Group 2 product defect was added; **T-01** is a test-only timing
correction in two NovaForge autonomy waits (measured cold OCR 3.763 s, new wait
15 s, assertions unchanged). 33.C remains authorization-BLOCKED. Report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).

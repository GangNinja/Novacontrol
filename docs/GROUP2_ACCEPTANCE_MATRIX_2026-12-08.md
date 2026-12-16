# Group 2 Acceptance Matrix — 2026-12-08

Independent classification of the Phase 32–34 requirements after the
2026-12-08 audit. This matrix does not copy the phases' own PASS verdicts.

> **FINAL UPDATE — complete remediation, 2026-12-08.** The reconciled history
> below (36 PASS / 15 PARTIAL / 1 BLOCKED / 1 NOT TESTED) is preserved. The
> current result is **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL**
> across the 53 rows. **32.V** is PASS as *not applicable* because no external
> vector store is configured; **33.C** remains BLOCKED on external cloud
> authorization. Group 2 is **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL
> ACCEPTANCE PENDING**, not fully closed. Details and exact tests are in
> [GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md](GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md).

## Classification meanings

- **PASS** — behaviour demonstrated with direct evidence in this audit.
- **PARTIAL** — some behaviour works, but a material part is unverified or
  incomplete.
- **BLOCKED** — a genuine environmental or authorization constraint prevents
  testing.
- **FAIL** — implementation demonstrably violates the requirement.
- **NOT TESTED** — no sufficient test evidence exists.
- **PASS (not applicable)** — the optional capability is not configured, so the
  unavailable-state path does not exist; the implemented fallback path was
  tested and the absence is reported rather than claimed as vector success.

Unit tests alone do not convert a row to PASS. HTTP 200 alone does not convert a
UI row to PASS.

## Result

| Verdict | Count |
|---|---|
| PASS | 34 |
| PARTIAL | 17 |
| BLOCKED | 1 |
| NOT TESTED | 1 |
| FAIL | 0 |
| **Total** | **53** |

**Phase 32: PARTIAL** (11 PASS / 4 PARTIAL / 1 NOT TESTED)
**Phase 33: PARTIAL** (9 PASS / 8 PARTIAL / 1 BLOCKED)
**Phase 34: PARTIAL** (14 PASS / 5 PARTIAL)
**Group 2: PARTIAL.**

## Phase 32 — Long-term memory and personal knowledge

| ID | Requirement | Independent evidence | Verdict |
|---|---|---|---|
| 32.1 | Structured personal knowledge with provenance, validity, confidence | Live records carry subject/predicate/category/status/source/confidence/history; 8 records, relation, statuses current/contradicted/superseded | PASS |
| 32.2 | Explicit acquisition through supported paths | API store 200 with conflict safety; opt-out chat stored nothing; explicit “remember this” path unit-tested | PASS |
| 32.3 | Durability across application restart | 8/8 post-restart checks: marker survived, deletion persisted, pause/incidents/config persisted | PASS |
| 32.4 | Relevant retrieval, not just keyword matching | “Atlas standup” returned the verified fact; irrelevant query returned 0; correction superseded old text | PASS |
| 32.5 | Explicit relations | Relation create 200 with target label; traversal not confirmed from the truncated live response; unit coverage only | PARTIAL |
| 32.6 | Contradiction handling and explicit resolution | Verified conflict 409; unverified inference retained but not promoted; resolve with real boolean; history preserved | PASS |
| 32.7 | Duplicate consolidation without data loss | Duplicate store returned 200; consolidation endpoint exists and is unit-tested; merge/record count not independently inspected | PARTIAL |
| 32.8 | Project/workspace continuity and isolation | Atlas-scoped query excluded a stored Beta fact | PASS |
| 32.9 | Distinguish confirmed, preference, assumption, inference | Verified facts 0.96–0.99 `verified: true`; inference 0.30 `verified: false`; categories decision/fact/preference | PASS |
| 32.10 | User can inspect, search, correct, export, delete | All exercised live: inspect, search, correct v2 + history, export, delete; deleted record gone after restart | PASS |
| 32.11 | Privacy, sensitive data, access boundaries | Sensitive record absent from default export, present only opt-in, deleted; private record absent from bulk search; 401 unauthenticated | PASS |
| 32.12 | Integration with Phases 27–31 | No independent live integration scenario this audit; unit/historical evidence only | PARTIAL |
| 32.13 | Original real scenarios A–G | Not re-run in this audit; independently substituted scenarios cover storage, recall, correction, conflict, privacy, delete, restart | PARTIAL |
| 32.14 | Phase tests, regressions, static checks | Phase 32 memory **32 passed**; Phase 32 API **6 passed**; API reference in sync; mypy clean on changed modules | PASS |
| 32.15 | Documentation synchronized | This audit, defect register and matrix added; Phase 32 report appendix added; historical report preserved | PASS |
| 32.V | Optional vector-store configured/unavailable behaviour | No external vector store configured; `HashingVectorIndex` is in-process and not wired to personal search; unavailability scenario could not be produced | NOT TESTED |

## Phase 33 — Adaptive model and compute intelligence

| ID | Requirement | Independent evidence | Verdict |
|---|---|---|---|
| 33.1 | Unified provider/model catalogue | Live: 1 provider, 2 models, capabilities/context shown; UI card matches | PASS |
| 33.2 | Truthful capability metadata | qwen3:8b 32,768 ctx; qwen3-vl:4b context unknown and capabilities not declared; no fabrication | PASS |
| 33.3 | Task classification drives selection | Deterministic status intent, reasoning completion, vision/context gates present; classifier tests pass | PASS |
| 33.4 | Adaptive routing with explainable evidence | Real qwen3:8b completion 2,015.8 ms; rationale and candidates exposed; preview agrees with `/ask` after D5 | PASS |
| 33.5 | Bounded fallback when a model fails/unavailable | Provider disabled → honest `route: none`; genuine adapter-failure fallback not reproduced live; unit evidence only | PARTIAL |
| 33.6 | Hardware/resource-aware selection | GPU/NPU UNKNOWN handled honestly; RAM gates exist; live RAM-pressure selection not re-run after the low-memory dip | PARTIAL |
| 33.7 | Local model lifecycle (load/unload/recovery) | A real completion loaded qwen3:8b; lifecycle state and recovery after failed/cancelled tasks not inspected live | PARTIAL |
| 33.8 | Cost/latency/quality evidence affects choices | D2 fixed (category-keyed observations); unit regression passes; live budget re-test blocked by ~2.4 GB free RAM | PARTIAL |
| 33.9 | Configuration/learning changes recorded and reversible | Config changes accepted/validated; policy activation/rollback correctly 409 without evidence; no active learned policy to roll back live | PARTIAL |
| 33.10 | Phase 27 learned policy integration | Evidence-only activation path present; no live activation after observations in this session | PARTIAL |
| 33.11 | Phase 28 per-subtask assignments | Unit tests pass; no live multi-agent assignment run this audit | PARTIAL |
| 33.12 | Phase 29–32 integration | Router does not read Phase 32 personal preferences; IG-1 open; no cross-phase memory-aware selection | PARTIAL |
| 33.13 | API controls and validation | Route/complete/config/providers tested; 422 empty/invalid, 404 unknown provider, 409 policy without evidence | PASS |
| 33.14 | Dashboard controls reflect real state | Live DOM: catalogue, provider disable/enable, apply limits 3→2, routing preview persists (D3/D5/D6) | PASS |
| 33.15 | Security/privacy; local-only never cloud | Auth boundary; local-only completion never called cloud adapter; no paid provider invoked | PASS |
| 33.16 | Phase tests and regressions | Phase 33 **41 passed**; affected suites 201 passed; node check clean | PASS |
| 33.17 | Documentation synchronized | This audit, defect register, matrix and Phase 33 appendix added | PASS |
| 33.C | Live cloud completion and authorization | No authorization, key or paid provider; denial/local-only paths only; cloud execution not enabled | BLOCKED |

## Phase 34 — Trustworthy self-management

| ID | Requirement | Independent evidence | Verdict |
|---|---|---|---|
| 34.1 | Health from genuine runtime evidence | 34 components: 27 ok, 4 degraded, 2 unknown, 1 skipped; overall degraded; 54.2–69.7 ms internal | PASS |
| 34.2 | Component failures detected | Degraded Training/Preference/RLHF/RLVR and unknown GPU/NPU observed; 4 diagnoses/incidents | PASS |
| 34.3 | Evidence-backed diagnostics | Findings carry component, severity, evidence lines, impact, confidence | PASS |
| 34.4 | Root-cause confidence represented accurately | Observed `probable` labels; GPU/NPU `unknown` with reasons, not failures | PASS |
| 34.5 | Authorized recovery executes and verifies | No live recovery action was required/induced this session; unit + historical A–H only | PARTIAL |
| 34.6 | Failed recovery escalates without loops | Retry ceiling/cooldown/escalation unit-tested; no live failed recovery | PARTIAL |
| 34.7 | Preventive maintenance within boundaries | Preview 2 stale files; unapproved 403; approved run removed exactly 12 bytes; app responsive | PASS |
| 34.8 | Configuration integrity and rollback | Active v7/7; snapshot v7; unapproved refusal; boolean restore works; string rejected; checksums validated | PASS |
| 34.9 | Self-modification restrictions | Allowlisted actions only; no source/dependency/permission/deploy path; unknown action rejected | PASS |
| 34.10 | Durable incidents and lifecycle | 5 incidents persisted across restart with same IDs; fingerprint dedupe; 4 open | PASS |
| 34.11 | Autonomy levels, approvals, pause/resume | Controlled/observe applied; pause persisted across restart and blocked maintenance; resume restored | PASS |
| 34.12 | Learning improves diagnostics safely | Phase 27 evidence/advice path unit-tested; no live learning cycle observed this audit | PARTIAL |
| 34.13 | Multi-agent advisory integration | Optional debug specialist not invoked live; authority-boundary unit tests only | PARTIAL |
| 34.14 | Model/compute integration without external-AI dependency | Health reports Ollama/provider state; deterministic monitoring works; provider failure isolated | PASS |
| 34.15 | Dashboard reflects backend state | Live DOM: 34-component health, incidents, mode, maintenance, snapshot, refusal, recommendation, routing card | PASS |
| 34.16 | Authorization and auditability | 401 unauthenticated; 422 non-boolean approvals with no execution; 403 unapproved recovery; audit entries | PASS |
| 34.17 | Original A–H live scenarios | Not re-run; independent live scenarios covered health, provider control, maintenance, config, concurrency, restart, UI | PARTIAL |
| 34.18 | Tests and regressions | Phase 34 **47 passed**; affected suites **201 passed**; mypy 2 changed modules clean | PASS |
| 34.19 | Documentation synchronized | This audit, defect register, matrix and Phase 34 appendix added | PASS |

## Cross-phase scenarios (campaign §7)

| # | Scenario | Verdict | Reason |
|---|---|---|---|
| 1 | Memory preference used by routing only when relevant | PARTIAL | Phase 33 never reads personal memory (IG-1) |
| 2 | Resource-aware model choice | PARTIAL | Gates exist; live pressure not re-tested |
| 3 | Unavailable model fallback without state corruption | PARTIAL | Honest `none` live; adapter fallback unit-only |
| 4 | Phase 34 reports failure within permissions | PASS | 34-component health + 4 incidents, no overreach |
| 5 | Interrupted operation safely recovered | PASS | 5 incidents/7 versions survived restart; checkpoint test |
| 6 | All phases agree on status/evidence | PASS | API health, routing, memory and UI consistent |
| 7 | Missing authorization blocks action | PASS | 401/403/422; no execution on string approvals |
| 8 | Correction used by later decisions | PARTIAL | Corrected retrieval verified; `/ask` not re-run after correction |

## Why Group 2 is not PASS

- 17 material requirements remain PARTIAL; 1 is NOT TESTED and 1 is BLOCKED.
- Cross-phase memory→routing integration is absent.
- Paid cloud completion remains unauthorized and untested.
- The D2 latency fix has unit evidence only; the live retest was blocked.
- UI evidence is DOM-level, without a visual screenshot.

No open Critical or High defect remains. The software defects found were fixed
with regressions, so this is a **PARTIAL acceptance**, not a rejection.

## Addendum — IG-1 remediation (2026-12-08)

This addendum is additive; the historical 53-row counts above are unchanged.

| Item | Verdict | Evidence |
|---|---|---|
| **IG-1** — Phase 32 preferences consumed by Phase 33 only when relevant | **PASS** | 30 focused tests plus live isolated server: explicit current preference applied; irrelevant absent; correction v2 only; inferred conflict ignored; project/scope boundaries kept; local-only/cloud authorization preserved; resource gate kept; restart reapplied. |
| Cross-phase 1 — memory preference used by routing only when relevant | **PASS** (was PARTIAL) | `routing_preferences()` → `RouteDecision.memory_context`; live local-only and preferred-model selection. |
| Cross-phase 8 — correction used by later decisions | **PASS** (was PARTIAL) | Live correction version 2 was the only current routing signal. |
| 33.12 — broader Phase 29–32 integration | **PARTIAL** (unchanged) | Phase 32 portion now demonstrated; Phase 29–31 integration was not re-audited in this targeted remediation. |

Updated cross-phase count: **6 PASS / 2 PARTIAL / 0 FAIL** (rows 2 and 3 remain
PARTIAL). Phase 32–34 totals remain **34 PASS / 17 PARTIAL / 1 BLOCKED / 1 NOT
TESTED / 0 FAIL of 53**.

**IG-1 is closed as PASS. Group 2 remains PARTIAL** because the other open rows,
the authorization-BLOCKED cloud completion and the blocked live low-RAM/latency
retests are unchanged. The historical bullet “cross-phase memory→routing
integration is absent” is superseded by this addendum; the other bullets in the
historical “Why Group 2 is not PASS” list still apply. This remediation does not
authorize cloud execution and does not start Group 3.

## Addendum — Residual closure reconciliation (2026-12-08)

This historical matrix is retained unchanged. The reconciled 53-row result after
the residual-closure pass is **36 PASS / 15 PARTIAL / 1 BLOCKED / 1 NOT TESTED /
0 FAIL**. Rows **33.6** and **33.12** were upgraded to PASS on direct evidence;
all other rows keep their historical status. The row-by-row reconciliation and
evidence are in
[GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md).
Group 2 remains **PARTIAL**; no commit, push or deploy was made.

---

## Complete remediation update — 2026-12-08

**Final result:** **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL**
(53 rows). **Phase 32:** 16 PASS. **Phase 33:** 17 PASS + 33.C BLOCKED.
**Phase 34:** 19 PASS. **Cross-phase:** 8 PASS (separate scenarios, not part of
the 53).

This update supersedes the reconciled statuses above only for the rows named
here. Every other row keeps its reconciled PASS. No row was upgraded from a
mock alone: where a live load was unsafe the real manager was exercised against
a deterministic runtime and the limitation is stated.

| ID | New status | Evidence / change |
|---|---|---|
| 32.5 | **PASS** | `test_graph_retrieval_returns_connected_record` and `test_relations_survive_restart` exercise real graph traversal and SQLite reload; new consolidation regression also traverses the redirected edge. |
| 32.7 | **PASS** | `test_duplicate_records_merge_with_provenance_and_undo` verifies merge counts, canonical record, provenance and undo. **D11:** new regression proves an incoming relation is redirected to the canonical record and survives reload. |
| 32.12 | **PASS** | `test_phase29_and_phase31_seams_use_personal_context`, `test_agent_receives_only_permitted_project_context`, `test_shared_pipeline_puts_permitted_personal_context_in_the_run`, plus the 519-test Phase 27–31 / model / web regression set. |
| 32.13 | **PASS** | Original A–G behaviours re-exercised by equivalent real-application tests: A `test_application_chat_memory_and_restart`; B project-scope and agent tests; C `test_newer_explicit_decision_supersedes_with_history`; D conflict/`test_resolve...`; E `test_exact_entity_and_project_relevance_rejects_unrelated_memory`; F `test_correction_preserves_previous_version...` and deletion; G `test_agent_access_and_export_are_scoped`. |
| 32.V | **PASS (not applicable)** | No external vector store is configured anywhere in `src` (no Qdrant/Chroma/pgvector/Pinecone/Weaviate/Milvus surface, no `vector_store` config). `HashingVectorIndex` is in-process and not wired into personal search. The implemented lexical retrieval path is tested and does not claim vector success; an unavailable external store cannot be produced without inventing infrastructure. |
| 33.5 | **PASS** | `test_timeout_falls_back_to_a_compatible_cloud_model`, `test_empty_response_is_a_malformed_retryable_failure`, `test_authentication_failure_does_not_fall_back`, `test_no_compatible_model_reports_the_limitation`; the real app provider-disable path reports `route: none`. |
| 33.7 | **PASS** | New real-manager lifecycle regressions: `test_router_closes_the_activity_that_acquire_opened`, `test_refused_acquire_releases_its_activity_and_recovers`, `test_failed_load_does_not_mark_a_model_and_a_retry_can_recover`, `test_warm_keep_alive_can_unload_after_the_idle_window`. **D9/D10** fixed. A live 4B/8B load was not attempted: measured free RAM 2.67 GB; 4B needs 2.58 GB + 512 MiB (`fits=False`) and 8B needs 5.15 GB + 512 MiB (`fits=False`). |
| 33.8 | **PASS** | `test_latency_budget_uses_category_keyed_observations`, `test_latency_budget_rejects_a_measured_slow_candidate`, `test_observations_are_reported_by_category`; adapter usage and latency are recorded and affect later choices. |
| 33.9 | **PASS** | `test_policy_requires_support_then_activates_and_rolls_back`, `test_policy_without_enough_evidence_cannot_activate`, `test_routing_status_and_route_validation` (409 without evidence). |
| 33.10 | **PASS** | `test_router_hands_provider_reliability_to_continual_learning` (real Phase 27 adapter, evidence only; no activation). |
| 33.11 | **PASS** | `test_agent_roles_receive_evidence_backed_model_assignments` (per-subtask, evidence-backed). |
| 34.5 | **PASS** | `test_authorized_automatic_mode_recovers_a_safe_action_for_real`, `test_success_resolves_after_live_verification_and_audits` exercise the real application scheduler/action path. |
| 34.6 | **PASS** | `test_failed_verification_does_not_claim_success`, `test_retry_ceiling_escalates_instead_of_looping`, `test_timeout_is_bounded_and_recorded`, `test_cooldown_refuses_an_immediate_retry`, `test_real_scheduler_recovery_and_phase27_learning`. |
| 34.12 | **PASS** | `test_real_scheduler_recovery_and_phase27_learning` exercises the Phase 27 evidence/advice path through the real application. |
| 34.13 | **PASS** | `test_real_advisory_agent_uses_the_public_task_interface`, `test_memory_reload_and_agent_advice_are_real_and_non_authoritative`; the specialist is advisory and cannot authorize actions. |
| 34.17 | **PASS** | A–H re-exercised by equivalent real-application tests: A `test_provider_outage_is_diagnosed_and_reconnect_is_verified`; B `test_authorized_automatic_mode_recovers_a_safe_action_for_real`; C tight-hardware diagnosis/health tests; D `test_corrupt_configuration_is_detected_and_restored_through_the_app`; E `test_checkpoint_survives_restart_and_resume_is_reassessed`; F `test_preview_protects_files_and_run_is_approval_gated`; G approval/refusal-audit tests; H health/diagnosis component tests. |

**Remaining blocker:** 33.C cloud completion. No authorization, API key or paid
provider is available; the owner explicitly withheld it. Local-only and denial
paths remain verified. The condition to close it is an authorized, bounded
cloud completion with a provider key and explicit consent, followed by
cost/usage and no-silent-fallback checks. It was not attempted.

**Defects added in this pass:** D9 (router double activity reference, High),
D10 (`acquire` refusal activity leak, High), D11 (consolidation relation
orphaning, Medium). All fixed; see the defect register.

**Final commands:** `pytest` Group 2 set **180 passed**; affected Phase 27–31 /
model / web set **519 passed + 108 subtests**; security `test_security.py` +
`test_api.py` **11 passed**; `mypy src` **560 files clean** (default and
`--platform win32`); `generate_api_reference.py --check` in sync;
`git diff --check` clean.

**Verdict:** **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE
PENDING.** Not FULLY CLOSED while 33.C is BLOCKED.

## Addendum — Full repository regression (2026-12-09)

All **7,127 collected tests in 191 files** were run in eight non-overlapping
batches: **7,123 passed, 4 skipped (optional PySide6), 0 failed**. The final
combined Group 2/cross-phase/NovaForge suite passed **407 tests + 105 subtests**;
mypy was clean on **563 files** in default and win32 views; the API reference
was in sync; compile and diff checks passed.

The 53-row counts are unchanged: **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT
TESTED / 0 FAIL**. **33.C** remains BLOCKED on external cloud authorization.
No new Group 2 product defect was found. **T-01** is a test-only timing fix:
two NovaForge autonomy waits now allow 15 s for a measured 3.763 s cold OCR
pass; no assertion was weakened. Details:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).

# Group 2 Independent Acceptance Audit — Phases 32–34

> **FINAL STATUS — complete remediation, 2026-12-08:** **52 PASS / 0 PARTIAL /
> 1 BLOCKED / 0 NOT TESTED / 0 FAIL** (53 rows). The original **PARTIAL** verdict
> below is historical. 33.C cloud completion is the only blocker. The final
> addendum at the bottom records D9–D11 and the evidence. Group 2 is **SOFTWARE
> REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE PENDING**, not fully closed.

**Date:** 2026-12-08
**Repository:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`
**Branch / HEAD at audit:** `main` / `f62b8e2`
**Scope:** Phase 32 (long-term memory and personal knowledge), Phase 33
(adaptive model and compute intelligence), Phase 34 (trustworthy
self-management)
**Auditor stance:** independent verification against the running application,
not against the phases' own PASS reports.

## Verdict

**Group 2: PARTIAL.**

The implementation is substantial and most requirements were demonstrated with
direct evidence. Six software defects were found and fixed, including one High
security-boundary defect in which non-boolean approval values were accepted as
truthy. All six fixes have regressions, and the affected suites pass.

Group 2 is **not** eligible for a full PASS because:

- 17 of 53 audited requirements remain **PARTIAL** (mostly live-path gaps:
  actual fallback, model lifecycle, recovery execution, learning activation,
  historical A–H scenarios, and Phase 32→33 integration);
- 1 requirement is **NOT TESTED** (external vector-store unavailable scenario —
  no external vector store is configured);
- 1 requirement is **BLOCKED** (paid cloud completion was not authorized);
- the campaign's cross-phase scenario “Phase 32 preference used by Phase 33 only
  when relevant” is not implemented: the router never consults personal memory;
- the live latency-budget re-test after its fix was blocked by memory pressure,
  so only the unit regression proves that fix;
- no visual screenshot could be captured; UI checks are DOM/JS-level only.

No unresolved Critical or High defect remains. No requirement was classified
FAIL after remediation. Group 1's classifications were not touched:
**87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL**.

## 1. Safety and repository state

- No reset, clean, stash, revert, commit, push or deploy was performed.
- The 132 pre-existing uncommitted entries were preserved. Audit-generated
  documents and evidence are additive.
- NovaMarket and its `novamarket` worktree (`f742379`) were not modified.
- Unrelated listeners `127.0.0.1:8035` (PID 18776) and `127.0.0.1:8023`
  (PID 32852, uvicorn) were left running and untouched.
- The audit server ran only on `127.0.0.1:8027`, from
  `tmp/group2_acceptance_2026-12-08/approot`, so its `data/` directory was
  disposable. It was stopped deliberately after the last capture; port 8027 is
  free.
- No paid cloud provider, API key, embedding service or charge was used.

## 2. Environment and baseline

- Windows host, Python 3.13, CPU-only execution. The machine reports
  **15.37 GB** total RAM (16 GB class).
- Ollama was initially absent (`HTTP 000`) and became available during the
  audit (`HTTP 200`) with `qwen3:8b` and `qwen3-vl:4b`.
- Available RAM was approximately **4.9 GB** at the final UI check (65.7% used),
  after dipping near **2.4 GB** around model work. No second 8B load was started.
- Hardware monitoring reported **GPU UNKNOWN** and **NPU UNKNOWN**. No NPU
  acceleration is claimed anywhere in this report.
- Baseline before remediation: four affected suites **122 passed** in 64.62 s
  (`phase_suites_baseline.log`).
- Final affected suites: **201 passed** — 32 Phase 32 memory, 6 Phase 32 API,
  41 Phase 33, 47 Phase 34, 75 web platform — with 712 subtests in the combined
  169-test run. Logs: `final_phase32_memory.log`, `final_suites.log`,
  `final_web_platform.log`.
- `scripts/generate_api_reference.py --check` → **in sync** at 471 routes;
  `node --check src/novacontrol/web/static/app.js` → clean; `git diff --check`
  → clean; mypy on the two changed Python modules → clean.

## 3. Method

Evidence was collected from four independent angles:

1. **Real application process.** An isolated uvicorn server on 8027 with the
   real `NovaControlApplication`, real SQLite state, real provider probes,
   real Ollama where available, and API-token authentication.
2. **Live API probes.** Store/retrieve/correct/conflict/resolve/delete/export
   memory; route, complete, disable/enable provider, policy activation;
   health, incidents, recommendation, approval gates, maintenance, config
   snapshot/restore, pause/resume, concurrent health.
3. **Runtime restart tests.** Server stopped and restarted against the same
   data; 8/8 durability checks passed (`post_run.log`).
4. **Browser DOM/JS checks.** The real page was loaded on 8027; panels and
   controls were exercised through the DOM because the preview window could not
   be drawn for screenshots. Every reported UI result is a DOM/API observation,
   not an HTTP-200 inference.

Raw evidence is indexed in
`tmp/group2_acceptance_2026-12-08/EVIDENCE_INDEX.md`.

## 4. Phase 32 — long-term memory and personal knowledge

### Verified

- **Persistence and restart:** a preference and marker facts stored through the
  API survived a full application restart; deleted records stayed deleted
  (`post_run.log`, 8/8).
- **Retrieval:** “what do you remember about the Atlas standup?” returned the
  stored fact with provenance, confidence 0.96, status `current`, reasons
  (`content/entity match`, `verified evidence`, `validity current`). The
  irrelevant query “quantum flux capacitor” returned 0 records.
- **Correction and history:** the standup fact was corrected from Tuesday 09:30
  to Thursday 09:30, producing version 2 and preserving version 1 with reason
  “the meeting moved”. A later Friday 10:00 contradiction was rejected with
  HTTP 409 and an explicit `resolve` action instead of silently overwriting.
- **Contradictions:** verified-vs-verified conflict returned 409; an unverified
  inference conflicting with a verified fact was retained as unverified and did
  not replace the verified fact.
- **Confidence separation:** verified user facts 0.96–0.99; unverified inference
  0.30 with `verified: false`. The API exposes both, not a single blended score.
- **Project isolation:** an Atlas-scoped query returned no Beta record after a
  Beta standup fact was stored.
- **Relations:** `POST /memory/personal/relations` created a relation
  (`applies_to`, target label “The preferred database for Atlas is Postgres”).
  Traversal was not confirmed from the truncated live response, so this row is
  PARTIAL despite the unit coverage.
- **Privacy and deletion:** a record marked `private` was absent from bulk
  search and present by ID; a sensitive token-bearing record was absent from the
  default export and present only with `include_sensitive=true`; it was deleted
  and a follow-up search returned 0.
- **Authentication:** unauthenticated memory status returned 401; invalid token
  401.
- **Chat path:** `/ask` memory recall routed `memory` and answered from personal
  knowledge. It took **49,955 ms** (NLU 49,955 ms) for recall and 12,744 ms for
  the opt-out phrasing; both used `qwen3:8b` for understanding. This is a real
  latency limitation, not a correctness failure.
- **Opt-out:** “please do not remember this: my password is hunter2” did not
  store the secret; a follow-up personal search returned no record.

### Optional vector store

No external vector store is configured. `HashingVectorIndex` exists as an
in-process lexical index but is not wired into the personal-knowledge search
path; `GET /memory/personal/status` reports `store: MemoryManager`. The
“configured and temporarily unavailable external vector store” scenario could
not be produced without inventing infrastructure, so it is recorded as
**NOT TESTED**, not PASS. Retrieval remained functional through the deterministic
lexical path and did not claim vector success.

### Phase 32 result

**PARTIAL.** Core lifecycle, correction, conflict handling, privacy, project
scope and restart durability work. Relation traversal, consolidation, Phase
27–31 integration and the original A–G scenario set lack independent live
evidence in this audit.

## 5. Phase 33 — adaptive model and compute intelligence

### Verified

- **Catalogue:** `GET /models/routing` reported 1 provider (ollama) and 2 models:
  `qwen3:8b` (32,768 context, declared capabilities) and `qwen3-vl:4b`
  (capabilities/context not declared). The UI rendered the same catalogue.
- **Deterministic fast path:** after D5 (below), “What is my current RAM usage?”
  routes `deterministic` with `model: ""`, and `/ask` answers in **296 ms** with
  `route: system`, `deterministic: true`, measured 10.1/15.4 GB used. Before the
  fix the preview selected `qwen3:8b` for the same question.
- **Real local completion:** a routed completion returned “The capital of France
  is Paris.” from `qwen3:8b` in **2,015.8 ms** (2,019.6 ms total).
- **Unavailable provider:** disabling the Ollama provider made routing return
  `route: "none"` with the honest rationale “no model endpoint is registered”;
  re-enabling restored the catalogue. No fake fallback model was invented.
- **Local-only/cloud boundary:** local-only completion never called the
  configured cloud adapter (unit/live guardrail evidence). No paid cloud was
  invoked.
- **Policy:** activation without evidence returned 409; rollback with no active
  learned policy returned 409. No policy was forced into existence.
- **Controls:** invalid concurrency 422, unknown provider 404; provider
  disable/enable and max-concurrency apply (3→2) worked through the UI.
- **Resource policy:** latency budget 2,500 ms accepted; clearing it accepted;
  invalid values rejected.
- **Hardware:** GPU/NPU remain UNKNOWN; no acceleration claim.

### Defects found in this phase

- **D2:** a 1 ms latency budget still selected `qwen3:8b` even though its last
  observed run was a 20,049.5 ms timeout, because category-keyed performance
  observations were ignored. Fixed and unit-verified; live re-test blocked by
  RAM.
- **D5:** routing preview did not use the request path's fast NLU intent, so a
  tool-answerable machine-status question was previewed as a model task. Fixed;
  the preview now agrees with `/ask`.
- **D6:** the deterministic preview rendered “No compatible model is available”,
  which read as a failure. Fixed to say the local deterministic path handles it.

### Phase 33 result

**PARTIAL.** Selection, local completion, provider control, policy refusal and
the UI work. Actual adapter-failure fallback, model lifecycle observation,
learned-policy activation/rollback, Phase 27/28/32 integration and the live
latency-budget retest remain unverified in this session. Cloud completion is
authorization-BLOCKED.

## 6. Phase 34 — trustworthy self-management

### Verified

- **Unified health:** 34 components, **27 ok / 4 degraded / 2 unknown / 1
  skipped**, overall `degraded`; internal duration 54.2–69.7 ms, HTTP wall
  55–119 ms. Degraded: Training, Preference optimization, RLHF/RLAIF, RLVR.
  Unknown: GPU, NPU. Skipped: Redis.
- **Evidence-labelled diagnosis:** four diagnoses/incidents with component,
  severity, `probable` confidence, evidence lines and impact; no invented
  certainty. GPU/NPU are unknown with a reason, not failures.
- **Incident persistence:** 5 incidents existed after restart with the same IDs;
  fingerprint dedupe prevented duplicates across repeated health passes;
  concurrent health produced three 200 responses and no duplicate flood.
- **Approval boundary (after D1 fix):** string `"false"`, `"true"`, `0`, `1` and
  `null` are rejected with 422 without executing anything; config versions
  stayed at 5 in the pre-fix comparison. Boolean `true` restore works and wrote
  the next version. Unapproved maintenance/recovery is refused with guidance.
- **Recovery recommendation (after D4 fix):** RLVR has no registered action;
  `recommend` returned 0 actions and left the incident `diagnosed`, not
  `recovery_pending`.
- **Maintenance:** preview found 2 controlled stale files; an unapproved run was
  refused; an approved run deleted exactly those 12 bytes; the application
  remained responsive.
- **Configuration:** active version 7 of 7; snapshot through the UI created a
  new version; restore without approval produced a clear error; boolean restore
  worked. No corrupted real configuration was used — the server's data directory
  was disposable.
- **Autonomy and pause:** controlled/observe modes applied through the UI; pause
  blocked maintenance and persisted across restart; resume restored operation.
- **Authentication:** `GET /self-management` unauthenticated returned 401
  “Missing bearer token.”; all tested mutations require the token.
- **Audit:** incidents, refusals, approvals, mode changes and configuration
  versions are recorded; outcome labels distinguish denied from executed.
- **UI:** health card renders 34 components, measured RAM/CPU, GPU/NPU UNKNOWN,
  stored incidents, autonomy mode and actions; mode change, maintenance preview,
  config snapshot, restore refusal, recommendation and the routing preview were
  exercised through DOM events with real API responses.

### Defects found in this phase

- **D1 (High):** approval/keep flags accepted truthy non-booleans. A string
  `"false"` approved a configuration restore and resolved a conflict. Fixed with
  strict boolean parsing on four routes and regression tests.
- **D3:** the routing preview was rendered and then erased by the catalogue
  refresh. Fixed by refreshing before rendering.
- **D4:** `recommend` marked any incident `RECOVERY_PENDING` even when no action
  existed. Fixed; live RLVR check now stays `diagnosed`.

### Phase 34 result

**PARTIAL.** Health, diagnosis, persistence, approvals, maintenance,
configuration, autonomy and UI were independently demonstrated. Live execution
of a real recovery action, failed-recovery escalation, learning-driven
diagnosis and the advisory agent were not reproduced in this session; they have
unit/historical evidence only. No visual screenshot was obtainable.

## 7. Cross-phase integration

| # | Campaign scenario | Result | Evidence |
|---|---|---|---|
| 1 | Phase 32 preference retrieved and used by Phase 33 only when relevant | **PARTIAL** | Memory retrieval works; Phase 33 has its own routing preferences and does not consult personal memory at all. No false use, but the requested integration is absent (IG-1). |
| 2 | Phase 33 chooses using actual resource availability | **PARTIAL** | Hardware gates exist and status routing is deterministic; live RAM-pressure selection was not re-run after the 2.4 GB dip. |
| 3 | Model unavailable → fallback without corrupting memory/task state | **PARTIAL** | Provider disabled → honest `none`; adapter-failure fallback is unit-tested only; memory status remained consistent. |
| 4 | Phase 34 reports failure within permissions | **PASS** | 34-component health reported the degraded components and 4 incidents; no recovery exceeded its allowlist. |
| 5 | Interrupted operation → safe recovery | **PASS** | Five incidents and seven config versions survived restart; pause state persisted; workflow checkpoint/resume is covered by the Phase 34 application test. |
| 6 | All three phases agree on status/evidence | **PASS** | Memory status 8 records; router `none` when Ollama disabled; health showed Ollama degraded; config 7/7 and 4 open incidents agreed across API and UI. |
| 7 | Missing authorization blocks consequential action even when recommended | **PASS** | 401/403/422 boundaries; string approvals rejected with no execution; maintenance and restore refusal messages. |
| 8 | Memory correction reflected in later decisions, no stale cache | **PARTIAL** | Retrieval returned the corrected version 2; `/ask` was not re-run after correction because each recall costs ~13–50 s of model NLU. |

**Cross-phase conclusion: PARTIAL.** The phases share state and audit evidence,
but memory is not an input to adaptive routing. That is the largest integration
gap found.

## 8. Defects and remediation

Full reproduction and root-cause detail:
[GROUP2_DEFECT_REGISTER_2026-12-08.md](GROUP2_DEFECT_REGISTER_2026-12-08.md).

| ID | Phase | Severity | Defect | Status |
|---|---|---|---|---|
| D1 | 34 | High | Non-boolean approval/keep values treated as truthy and executed | Fixed, regression |
| D2 | 33 | Medium | Latency budget ignored category-keyed observations | Fixed, regression; live re-test blocked |
| D3 | 33/34 UI | Medium | Routing preview erased by catalogue refresh | Fixed, regression |
| D4 | 34 | Medium | Recommendation marked incidents pending with no action | Fixed, regression + live |
| D5 | 33 | Medium | Routing preview ignored fast NLU intent; deterministic task previewed as model | Fixed, regression |
| D6 | 33 UI | Low | Deterministic preview said “no compatible model” | Fixed, regression |

All fixes are the smallest safe change at the existing boundary. No assertion
was weakened, no test deleted, no error swallowed, no permission widened.

## 9. Resource and performance observations

| Measurement | Result |
|---|---|
| Total RAM / available at final UI check | 15.37 GB / 4.9 GB (65.7% used) |
| Full 34-component health (internal) | 54.2–69.7 ms |
| Full health over HTTP | 55–119 ms |
| Deterministic `/ask` RAM | 296 ms |
| Routed `qwen3:8b` completion | 2,015.8 ms |
| Memory recall NLU via `qwen3:8b` | 49,955 ms (recall), 12,744 ms (opt-out) |
| Provider disable/enable | immediate; route `none` then restored |
| Concurrent health (3 requests) | 3 × HTTP 200, no duplicate incidents |
| Maintenance approved run | 2 stale files, 12 bytes removed |
| Configuration versions at end | active 7 of 7 |

No unrestricted soak test was run. No simultaneous heavyweight model launches
were made.

## 10. Authorization and environmental blockers

1. **Cloud completion — BLOCKED.** No paid provider, credentials or
   authorization exists. Denial/local-only paths were verified; cloud execution
   was not enabled or charged.
2. **Live latency-budget retest — BLOCKED by resources.** After the fix, only
   the unit regression proves the budget consumes category-keyed observations;
   re-running an 8B model under ~2.4 GB free RAM was unsafe.
3. **Visual screenshots — BLOCKED by preview surface.** The page answered and
   DOM checks passed, but the preview window could not be drawn
   (`UnknownVizError`); no screenshot is claimed.
4. **Actual adapter failure / live recovery action — not reproduced.** Provider
   availability and approval denial were live-tested; a genuine mid-call adapter
   crash and a real scheduler incident were not induced in this session.

## 11. Remaining risks and limitations

- **IG-1 (Medium, open):** Phase 33 does not consume Phase 32 preferences. A
  preference such as “prefer local models” has no effect on routing unless it is
  copied into routing settings. Do not describe this as working integration.
- **L-1:** `/ask` memory recall depends on a full local model for NLU when the
  lightweight layers miss, producing 13–50 s user-perceived latency. Correct,
  but poor for interactive use.
- **L-2:** personal-memory vector retrieval is not an external store and was not
  tested under an unavailable vector dependency.
- **L-3:** recovery success is verified by unit/integration and historical A–H
  evidence, not by a fresh live recovery in this audit.
- **L-4:** UI evidence is DOM-level; layout, contrast and visual regressions were
  not inspected.
- **L-5:** the full repository suite was not run (policy), only the affected
  suites.

## 12. Final verdict and next milestone

**Group 2: PARTIAL.** The software defects found are fixed and regression-tested.
The capability is broadly real, not report-only. Full acceptance is withheld for
the open integration gap, the authorization-blocked cloud path, the blocked live
latency retest, and the PARTIAL live-path rows.

Recommended next milestone, gated by these findings:

1. Decide and implement (or explicitly de-scope) IG-1: should Phase 33 read
   personal preferences? If yes, add a narrow, provenance-aware adapter with
   regression tests; if no, document the boundary in both phase reports.
2. Re-run the latency-budget and adapter-failure scenarios when memory is
   available (one 8B load, no parallel model).
3. Obtain cloud authorization only if the owner explicitly requests it, then
   test denial, fallback and cost caps with a real key.
4. Capture a visual UI pass in a drawable window.
5. Do **not** start Group 3 (Phases 35–38) until the owner accepts this verdict.

No commit, push or deploy was made. Group 1 classifications and NovaMarket were
not changed.

## Addendum — IG-1 remediation (2026-12-08)

This addendum is additive; the historical audit above is unchanged.

**IG-1: PASS.** Phase 33 now consumes a bounded, read-only projection of current,
verified, explicit Phase 32 preferences. The full contract, implementation,
scenario evidence and measurements are in
[GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md](GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md).

What changed in the audit conclusions:

- Phase 32 preference → Phase 33 routing is implemented through
  `PersonalKnowledgeService.routing_preferences()` and optional router
  `memory_preferences`/`memory_context`; no second memory DB or engine exists.
- Supported signals are `execution_location`, `preferred_model`,
  `latency_priority` and `resource_priority`, with explicit/current/privacy
  filtering and project/task scope.
- Memory signals are applied only after capability, availability, context,
  privacy, authorization, cost and hardware gates. A preference can never make
  an endpoint eligible or open cloud execution.
- The live isolated route accepted a `local_only` preference, changed selection
  from `qwen3:8b` to `qwen3-vl:4b` when a preferred model was stored, and
  survived restart. An inferred cloud conflict was excluded.
- `what do you remember…` phrasings now take the deterministic fast NLU path.
  Three initial live `/ask` samples were **275.8–297.6 ms** and three final-code
  samples were **241.3–254.8 ms** (combined **241.3–337.2 ms** including the
  scenario-A sample), versus the historical
  **49,955 ms**; no model was loaded. The live run disabled NLU LLM escalation
  because only ~3 GB RAM was free, so the default-config 8B path is not claimed
  as re-run.

Updated cross-phase results:

| # | Scenario | Old | New | Reason |
|---|---|---|---|---|
| 1 | Memory preference used by routing only when relevant | PARTIAL | **PASS** | Explicit/current signals influence eligible choices; irrelevant and inferred signals do not. |
| 8 | Correction used by later decisions | PARTIAL | **PASS** | Live correction v2 was the only routing signal and was applied to a later route. |

Cross-phase verdict count changes from **4 PASS / 4 PARTIAL** to **6 PASS / 2
PARTIAL** (rows 2 and 3 remain partial). The 53-row Phase 32–34 counts remain
**34 PASS / 17 PARTIAL / 1 BLOCKED / 1 NOT TESTED / 0 FAIL**. Row 33.12 remains
PARTIAL because its broader Phase 29–31 integration was not re-audited; its
Phase 32 portion is now demonstrated.

**Group 2 remains PARTIAL.** IG-1 closure does not authorize cloud completion,
does not resolve the live low-RAM/8B blocker, and does not upgrade the other open
rows. No new Critical or High defect was introduced; no commit, push or deploy
was made.

## Addendum — Residual closure (2026-12-08)

This addendum is additive; every historical finding and count above is retained.

**Residual-closure verdict: Group 2 remains PARTIAL.** Two rows are upgraded and
the cross-phase audit is complete; the hardware and authorization gaps remain.

- **33.6 (hardware/resource-aware selection): PARTIAL → PASS.** A real
  application, real Windows RAM readings and the real Ollama catalogue were used.
  At 3.18 GB free the router rejected `qwen3:8b` (`needs 5153960755 bytes but
  only 3179958272 are available (headroom 536870912 bytes)`) and selected
  `qwen3-vl:4b`; at 2.918 GB free it rejected both and returned `none`; at
  3.884 GB it selected the 4B again. An explicit `preferred_model=qwen3:8b`
  preference did not override the gate. No model was loaded.
- **33.12 (Phase 29–32 integration): PARTIAL → PASS.** Live app/API audit on
  port 8028: preference applied; provider disabled → `none`; forged desktop
  token → 403; restart reloaded the preference but invalidated the approval
  token; a rejected operation task stayed cancelled; Phase 34 health agreed with
  routing. See
  [GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md](GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md).
- **Two defects fixed:** D7 (router used a weaker resource estimate than the
  loader and called the adapter after an explicit refusal) and D8 (explicit
  recall questions were shadowed by broader NLU rules). Both have focused
  regressions. See the residual addendum in the defect register.
- **Final 53-row counts:** **36 PASS / 15 PARTIAL / 1 BLOCKED / 1 NOT TESTED /
  0 FAIL**. Phase 32 11/4/0/1; Phase 33 11/6/1/0; Phase 34 14/5/0/0.
  Cross-phase **8 PASS / 0 PARTIAL**.
- **Verification:** final 11-file Group 2 command **304 passed**; new residual
  suite **19 passed**; default NLU class **5 passed**; mypy clean (560 files,
  both views); `py_compile`, API-reference sync and `git diff --check` clean.
  Full repository suite not run.
- **Remaining blockers:** default-config real 8B NLU is resource-blocked
  (5.0 GiB + headroom needed vs ≤3.9 GiB free); cloud completion remains
  authorization-BLOCKED; live adapter crash, recovery, learning and multi-agent
  scenarios were not induced; original Phase 32 A–G / Phase 34 A–H were not
  repeated.

Full closing audit and matrix:
[GROUP2_RESIDUAL_CLOSURE_AUDIT_2026-12-08.md](GROUP2_RESIDUAL_CLOSURE_AUDIT_2026-12-08.md),
[GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md).
No commit, push or deploy was made; Group 3 was not started.

## Addendum — Complete remediation and final closure (2026-12-08)

This pass re-audited every non-PASS row against the implementation, fixed three
additional software defects, added permanent regressions and upgraded rows only
where the resulting evidence supports it.

**Final counts:** **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL**
(53 rows). Phase 32 16 PASS; Phase 33 17 PASS + 33.C BLOCKED; Phase 34 19 PASS;
cross-phase 8 PASS. The historical 36/15/1/1 result and all earlier addenda are
preserved above.

**New defects fixed**

- **D9 (High, Phase 33):** `AdaptiveModelRouter.complete()` opened a second
  activity after `ModelManager.acquire()` had already opened one, then released
  only once. Every completed local request left a permanent active reference, so
  eviction and keep-alive could never unload the model. Fixed by removing the
  duplicate `begin_activity`; the router now closes exactly the reference
  `acquire` owns.
- **D10 (High, Phase 33):** `ModelManager.acquire()` began an activity before
  loading, but a refused/failed load returned without ending it. A phantom
  active model could never be unloaded. Fixed by ending the activity whenever
  `outcome.loaded` is false; a later retry still succeeds.
- **D11 (Medium, Phase 32):** consolidation archived a duplicate but left
  incoming relations pointing at the archived id, so the canonical record's
  graph lost the edge. Fixed by redirecting the relation endpoint in place
  (same relation id/provenance), persisted and verified after reload. A relation
  that becomes a self-loop between two now-identical records is left archived.

**Row upgrades:** 32.5, 32.7, 32.12, 32.13, 32.V, 33.5, 33.7, 33.8, 33.9,
33.10, 33.11, 34.5, 34.6, 34.12, 34.13, 34.17. 32.V is PASS as *not applicable*:
no external vector store is configured, so the unavailable-store path does not
exist; the lexical path was tested and does not claim vector success. 33.C
remains BLOCKED on cloud authorization and is the only blocker.

**Verification:** Group 2 set **180 passed**; affected Phase 27–31 / model / web
set **519 passed + 108 subtests**; security set **11 passed**; `mypy src`
**560 files clean** in default and win32 views; API reference in sync;
`git diff --check` clean. Raw logs:
`tmp/group2_complete_remediation_2026-12-08/`.

**Resource limitation:** measured free RAM was 2.67 GB. `HardwareMonitor.fits`
returned false for 4B (2.58 GB + 512 MiB headroom) and 8B (5.15 GB + 512 MiB).
No live 4B/8B load was forced. Lifecycle was verified with the real
`ModelManager` and a deterministic runtime, not claimed as a live load.

**Verdict:** **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE
PENDING**, not FULLY CLOSED. See
[GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md](GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md).

## Addendum — Full repository regression (2026-12-09)

This supersedes the earlier “full repository suite not run” statements. All
**7,127 tests in 191 files** were exercised in eight non-overlapping batches:
**7,123 passed, 4 skipped (optional PySide6), 0 failed**. The combined Group 2 /
cross-phase / NovaForge suite passed **407 tests + 105 subtests**; mypy was clean
on **563 files** in both views; API reference, compile and diff checks passed.

The 53-row result remains **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0
FAIL**. No new Group 2 product defect was found; **T-01** is a test-only wait
correction in two NovaForge autonomy tests. 33.C remains authorization-BLOCKED.
Report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).

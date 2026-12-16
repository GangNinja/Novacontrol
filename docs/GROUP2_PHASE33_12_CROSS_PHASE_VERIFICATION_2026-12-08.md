# Group 2 — Phase 33.12 Cross-Phase Verification

**Date:** 8 December 2026
**Scope:** Phase 33.12 — Phase 29–32 integration
**Verdict:** **PASS**
**Historical verdict:** PARTIAL (Phase 32 portion demonstrated; Phase 29–31 integration not re-audited)

This report is additive. It does not rewrite the historical audit, matrix or
phase reports. It re-audits row 33.12 against the real application, the real API
surface and the Phase 29–31 suites, and records the exact limits of that
evidence.

## 1. What row 33.12 requires

The matrix defines 33.12 as **“Phase 29–32 integration.”** The residual-closure
brief interprets that as agreement across:

- Phase 29 lifecycle and computer-control state;
- Phase 30 recovery, interruption and restart behaviour;
- Phase 31 authorization, safety and execution boundaries;
- Phase 32 personal knowledge and preference provenance;
- Phase 33 adaptive routing and model selection.

The re-audit therefore asks whether Phase 33 can select work without overriding
Phase 29–31 gates, whether restart or recovery bypasses authorization, and
whether the phases report the same state. It is not a requirement that Phase 33
execute Phase 31 skills or that a model be loaded.

## 2. Method

1. Read the router, application, operations, skill and self-management paths.
2. Re-ran the focused suites:
   `tests/test_phase29_computer.py`,
   `tests/test_phase29_dev_workflow.py`,
   `tests/test_phase29_targeting_binding.py`,
   `tests/test_phase30_operations.py`,
   `tests/test_phase31_skills.py`,
   `tests/test_phase32_memory.py`,
   `tests/test_phase32_api.py`,
   `tests/test_phase33_adaptive_models.py`,
   `tests/test_phase34_self_management.py`,
   `tests/test_group2_ig1_integration.py` and
   `tests/test_group2_residual_closure.py`.
3. Drove a real `NovaControlApplication` over an isolated HTTP server on
   `127.0.0.1:8028`, with a separate data directory.
4. Stored a real Phase 32 preference, routed a real Phase 33 request, disabled
   and re-enabled the real provider, planned (never executed) a desktop command,
   exercised forged and pre-restart tokens, restarted the process, and forced a
   Phase 34 health check.

The live server used `NOVACONTROL_NLU_ALLOW_LLM=false` solely to avoid loading
the 8B NLU model. It did **not** disable Ollama, the router or the provider
catalogue. No desktop action was executed and no model was loaded.

## 3. Live sequence and results

Raw evidence:
`tmp/group2_residual_closure_2026-12-08/live_cross_phase_evidence.json`,
`live_restart_evidence.json`, `live_consistency_evidence.json`,
`live_preferred_resource_evidence.json`, and the probe scripts in the same
directory.

| Step | Live result |
|---|---|
| Store current explicit preference | `POST /memory/personal` 200; record `596948…c842`, category/kind `preference`, source `live:group2-residual`, verified |
| Route with preference | `route: local`, `model: qwen3-vl:4b`; `memory_context.preferences` length 1; `execution_location=local_only` rationale |
| Candidate resource reasons | `qwen3:8b` ineligible: `needs 5153960755 bytes but only 3179958272 are available (headroom 536870912 bytes)` |
| Disable the only provider | `POST /models/routing/providers` enabled=false; next route `none`; rationale includes `provider is disabled`; `/models/routing` reports `enabled: false` |
| Plan, never execute | `POST /desktop/plan` 200 with a single-use token; no desktop executor called |
| Forged execute token | `POST /desktop/execute` **403**: “Approval token is unknown. Plan the command again and approve the freshly previewed action.” |
| Deterministic fallback while no model is needed | `/ask` “what do you remember…” → `memory`, **242.8 ms**; `/ask` RAM question → `system`, **148.3 ms**; Ollama `/api/ps` empty |
| Restart | process stopped and restarted against the same data directory |
| Preference after restart | still one applied routing signal; second preference for `qwen3:8b` also reloaded |
| Pre-restart approval token | **403** after restart; no execution |
| Resource collapse after restart | 2.918 GB free: both `qwen3-vl:4b` (needs 2,576,980,377 + 536,870,912) and `qwen3:8b` rejected; route `none` |
| Memory after restart | recall route `memory`, **183.7 ms** |
| Preferred model cannot override | at 3.884 GB free, explicit `preferred_model=qwen3:8b`; route selected `qwen3-vl:4b`, and rationale states the preferred model “is not eligible … capability, availability and resource checks were not overridden” |
| Health consistency | `POST /self-management/health` 200, overall `degraded`, Hardware manager “tight machine reading”, Decision engine “route selection is answering (local)”; `/models/routing/route` also `local` |

### Restart timing note

`GET /self-management` immediately after boot returned `health: null` and
`health_checks: 0` because no check had run yet; persisted incidents were still
listed. A forced `POST /self-management/health` produced the real snapshot. This
is an honest “not checked yet” state, not a contradiction. No code change was
made for it.

## 4. Phase-by-phase findings

### Phase 29 — computer control and lifecycle

- `execute_computer_task` and the desktop/browser executors require a minted
  single-use approval token. A Phase 32 preference supplies routing context,
  never an approval.
- Live forged token returned 403 and the action was not executed. The new
  regression `test_preference_cannot_authorize_a_computer_action` asserts the
  computer history length is unchanged.
- Phase 29 suites (**part of the 304 passed**) cover targeting, bindings and
  real desktop planning; no gate was weakened.

### Phase 30 — operations, recovery and restart

- A rejected operation task stays `CANCELLED` after application restart and
  after `run_operations_tick()`. `test_rejected_task_is_not_revived_by_restart`
  performs the restart with a real `NovaControlApplication` and the real
  operations manager.
- Restart does **not** mint a new approval for prior work. The old approval token
  is unknown after restart (live 403).
- Phase 30’s own suite verifies that `RUNNING` work becomes `READY` with
  `resume_required`, and that resume reassesses before running. Recovery cannot
  turn a rejected task into executable work.

### Phase 31 — skills, authorization and execution boundaries

- `SkillService.execute` checks lifecycle, declared inputs, environment/tools,
  permission scopes, executor presence, then per-step permissions and
  verification. A missing permission layer blocks before any step.
- The real application integration tests in `tests/test_phase31_skills.py`
  (`ApplicationIntegrationTests`, `InPipelineSkillApplicationTests`) acquire,
  validate, execute and compose skills through the real app and tool executor;
  they are part of the **304 passed**.
- Phase 33 has no path that grants a skill permission or approval. Routing
  preferences are read-only inputs to endpoint selection; they never reach the
  permission layer as authority.
- Limitation: no new live HTTP `/skills*` scenario was driven in this pass. The
  app-level integration tests execute the real skill service and tool executor,
  but this report does not claim a fresh browser/API skill run.

### Phase 32 — preferences and provenance

- The live route carried exactly one explicit, current, verified preference and
  its provenance.
- Private records are excluded from routing; free-form instruction text is not
  interpreted; superseded/corrected records are excluded; project scope is
  enforced. These are covered by the 19-test residual suite and the 30-test IG-1
  suite.
- No duplicate retrieval: the memory recall path calls `context_for` once and
  `retrieve` once (`test_memory_recall_retrieves_personal_knowledge_once`).

### Phase 33 — routing and model selection

- Routing uses the real provider catalogue and real hardware monitor. At
  3.18 GB free it rejected the 8B (needs 5.154 GB + 0.512 GB headroom) and chose
  the 4B; at 2.918 GB free it rejected both and returned `none`; at 3.884 GB it
  chose the 4B again.
- A disabled provider cannot be reopened by a preference. An explicit preferred
  model cannot override capability, availability or resource eligibility.
- The router never executes a computer action, task or skill; it only selects an
  endpoint or reports `none`.

### Phase 34 — health and operational reporting

- Live forced health: overall `degraded`, Hardware manager tight, Decision
  engine answering `local`, Context wired. This agrees with the router’s
  selection and with the memory store.
- The 8B rejection reason is the same arithmetic used by `ModelManager.load`
  (declared/measured footprint, else `parameters_b × 0.6 GiB`, plus 512 MiB
  headroom), so the router and loader no longer disagree.

## 5. Code paths audited

| Path | Finding |
|---|---|
| `application.py::route_model` → `AdaptiveModelRouter.route` | Reads bounded preference projection after gates; returns `memory_context`; no execution authority |
| `AdaptiveModelRouter._hardware_rejection` | Uses loader arithmetic and resident exemption; explicit manager refusal is respected |
| `AdaptiveModelRouter.complete` | Skips the adapter after `ModelLoadOutcome.refused`, records `resource_exhaustion`, continues bounded fallback |
| `application.py::execute_computer_task` / `execute_desktop_command` | Token required; preferences cannot mint one |
| `application.py::decide_operation_task` / `OperationsManager.from_dict` | Rejection is terminal; restart does not revive |
| `skills/service.py::execute` | Permission/approval gates run before executor |
| `self_management/service.py` | Health is derived from live components; recovery remains approval-gated |

## 6. Tests and static analysis

Command:

```text
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest \
  tests/test_group2_residual_closure.py \
  tests/test_group2_ig1_integration.py \
  tests/test_phase32_memory.py tests/test_phase32_api.py \
  tests/test_phase33_adaptive_models.py tests/test_phase34_self_management.py \
  tests/test_phase29_computer.py tests/test_phase29_dev_workflow.py \
  tests/test_phase29_targeting_binding.py tests/test_phase30_operations.py \
  tests/test_phase31_skills.py -q
```

Result: **304 passed, 133 warnings in 83.91 s**. Log:
`tmp/group2_residual_closure_2026-12-08/final_group2_suites.log`.

New focused suite: **18 passed** in 3.23 s before the recovery test was added;
**19 passed** after. Static: `py_compile` clean; `mypy` clean on the changed
modules, full `src` (560 files, default and win32); `docs/API.md: in sync`;
`git diff --check` exit 0.

## 7. Verdict and limits

**33.12: PASS.**

The historical gap was “broader Phase 29–31 integration was not re-audited.”
That audit is now performed with real application/API paths, code inspection and
the Phase 29–31 suites. Phase 33 respects Phase 29–31 lifecycle, approval and
permission boundaries; restart invalidates approval but reloads preferences;
recovery does not revive rejected work; preferences cannot override safety,
availability or resource gates; and routing/health/memory report consistent
state.

Remaining limitations, which do **not** reopen 33.12:

- no fresh live HTTP skill execution (app-level integration tests only);
- no real 8B completion (resource-blocked; see the resource and NLU reports);
- no paid/cloud completion (authorization-BLOCKED);
- no induced hardware exhaustion (the live readings were naturally low; no
  process was killed or memory deliberately exhausted).

No commit, push, deploy or migration was made.

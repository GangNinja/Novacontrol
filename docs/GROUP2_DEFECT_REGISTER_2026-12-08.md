# Group 2 Defect Register — 2026-12-08

**Audit:** independent Group 2 acceptance audit, Phases 32–34
**Repository:** NovaControl, `main` @ `f62b8e2`
**Result:** 11 confirmed software defects found and fixed (D1–D11; D9–D11
added by the complete remediation pass); 0 open Critical/High; 1 open external
blocker (33.C cloud authorization); 1 scoping determination (32.V not
applicable); 1 live-resource limitation (4B/8B load prevented by measured RAM).

Severity meanings:

- **Critical:** data loss, privilege escalation or system compromise.
- **High:** a security/authorization boundary can be bypassed, or a core
  requirement produces a dangerous action.
- **Medium:** material incorrect behaviour or misleading state without direct
  privilege escalation.
- **Low:** incorrect wording or minor usability defect.

## Summary

| ID | Phase | Area | Severity | Status | Regression |
|---|---|---|---|---|---|
| D1 | 34 | Approval/keep flags accept truthy non-booleans | **High** | Fixed | Yes |
| D2 | 33 | Latency budget ignores category-keyed observations | Medium | Fixed | Yes |
| D3 | 33/34 UI | Routing preview erased by catalogue refresh | Medium | Fixed | Yes |
| D4 | 34 | Recommendation marks no-action incident `RECOVERY_PENDING` | Medium | Fixed | Yes |
| D5 | 33 | Routing preview ignores fast NLU; deterministic task shown as model | Medium | Fixed | Yes |
| D6 | 33 UI | Deterministic preview says “no compatible model” | Low | Fixed | Yes |
| D7 | 33 | Router considered a model eligible that the loader refused | **High** | Fixed | Yes |
| D8 | 33/NLU | Explicit recall questions shadowed by broader NLU rules | Medium | Fixed | Yes |
| D9 | 33 | Router took a second activity reference, leaking every completed local request | **High** | Fixed | Yes |
| D10 | 33 | `acquire` left its activity open on a refused/failed load | **High** | Fixed | Yes |
| D11 | 32 | Consolidation orphaned relations that pointed at a merged duplicate | Medium | Fixed | Yes |

No test was deleted, no assertion weakened, no error suppressed and no
acceptance criterion changed.

---

## D1 — Non-boolean approval values executed consequential actions

**Phase / requirement:** Phase 34 §C authorization; recovery, maintenance,
configuration restore; Phase 32 conflict resolution.
**Severity:** High.
**Type:** software defect.
**Status:** fixed.

### Reproduction (pre-fix)

```http
POST /self-management/configuration/restore
Authorization: Bearer <token>
Content-Type: application/json

{"version": 3, "approved": "false"}
```

A string `"false"` was accepted as approval and the restore executed, creating a
new configuration version. The pre-fix evidence is
`tmp/group2_acceptance_2026-12-08/probe_authz.log`: string `"false"` → HTTP 200,
config version advanced; `keep: "false"` resolved a contradicted memory record.

### Expected

Only a JSON boolean `true` approves; every non-boolean is rejected with 422 and
no side effect.

### Actual

Python truthiness made `"false"`, `"true"`, `1`, `0` and other truthy values
approve the operation. This is an authorization-boundary bypass: a caller that
sends a string cannot be said to have approved anything.

### Root cause

Routes read `payload.get("approved", False)` / `payload.get("keep", False)` and
passed the raw value into services typed as `bool`. FastAPI does not coerce a
plain `dict[str, Any]` body, so the string reached the truthiness check.

### Fix

Added `_boolean_field(payload, name)` in `src/novacontrol/api/app.py`:
missing → default `False`; non-`bool` → HTTP 422 naming the field; `bool`
passes unchanged. Applied to:

- `POST /self-management/incidents/{id}/recover` (`approved`)
- `POST /self-management/maintenance/run` (`approved`)
- `POST /self-management/configuration/restore` (`approved`)
- `POST /memory/personal/{id}/resolve` (`keep`)

No route signature or response schema changed.

### Regression tests

- `tests/test_phase32_api.py::test_conflict_resolution_requires_a_real_boolean`
- `tests/test_phase34_self_management.py::ApiTests::test_non_boolean_approval_is_rejected_without_execution`

### Retest

`probe_final.log`: `"false"`, `"true"`, `0`, `1`, `null` all returned 422;
configuration version count did not change. Boolean `true` restore returned 200
and produced the next version. Live UI restore-without-approval shows the
refusal message.

---

## D2 — Latency budget ignored category-keyed performance observations

**Phase / requirement:** Phase 33 adaptive behaviour / latency budget.
**Severity:** Medium.
**Type:** software defect.
**Status:** fixed; live re-test blocked by memory pressure.

### Reproduction (pre-fix)

1. A real `qwen3:8b` call timed out at 20,049.5 ms and was recorded.
2. Set `latency_budget_ms = 1`.
3. `POST /models/routing/route` with a normal text task.

The route still selected `qwen3:8b` (local) instead of rejecting it against the
1 ms budget. Evidence: `probe_final.log`, “set 1 ms latency budget” and “route
under 1 ms budget”; the recorded performance observation was a 20,049.5 ms
timeout.

### Expected

Every measured latency observation for an endpoint — endpoint-level and
category-keyed — is considered; an endpoint whose evidence exceeds the budget is
ineligible or clearly deprioritised.

### Actual

`_latency_for` used endpoint `last_latency_ms` and provider health only. The
`_performance` mapping (keyed by task category) held the 20 s observation but was
not read.

### Root cause

One source of evidence was wired; the category-keyed store was omitted. With no
endpoint-level latency, the selector behaved as if no measurement existed.

### Fix

`src/novacontrol/models/adaptive.py::_latency_for` now returns the maximum of:
endpoint last latency, provider health latency, and every finite category-keyed
mean in `_performance`. Missing/zero evidence stays missing; no value is
invented.

### Regression test

`tests/test_phase33_adaptive_models.py::test_latency_budget_uses_category_keyed_observations`

### Verification limitation

The Phase 33 suite passes (41). A live re-test after restart was **not** run:
process-local observations reset, ~2.4 GB RAM was free, and a second 8B load was
unsafe. The unit regression is the evidence for this fix; the live budget row
remains PARTIAL.

---

## D3 — Routing preview was erased by the catalogue refresh

**Phase / requirement:** Phase 33/34 dashboard controls; real UI behaviour.
**Severity:** Medium.
**Type:** software defect.
**Status:** fixed.

### Reproduction

Open **System → Adaptive model routing**, enter a task, click **Preview
routing**. The preview result appeared briefly and then disappeared; the card
was empty.

### Expected

The requested preview remains visible after the catalogue refreshes.

### Actual

`setupModelRouting` called `showRoutingPreview(data)` and then
`await refreshModelRouting()`. The refresh rebuilds `#modelRoutingStatus`,
destroying the preview node.

### Root cause

Render order: result rendered into a container that the subsequent catalogue
refresh replaced.

### Fix

`src/novacontrol/web/static/app.js`: await the refresh first, then render
`showRoutingPreview(data)` into the rebuilt container.

### Regression test

`tests/test_web_platform.py::test_routing_preview_survives_the_catalogue_refresh`
asserts refresh precedes preview in the handler block.

### Retest

Live DOM click after reload: preview text present
(`ROUTING PREVIEW: DETERMINISTIC …`). See `ui_final_checks.log`.

---

## D4 — Recommendation marked an incident pending with no action

**Phase / requirement:** Phase 34 recovery lifecycle and accurate status.
**Severity:** Medium.
**Type:** software defect.
**Status:** fixed.

### Reproduction

Open/obtain an incident for a component with no registered recovery action
(e.g. Training or RLVR), then call:

```http
POST /self-management/incidents/{id}/recommend
```

Pre-fix, the incident state became `recovery_pending` even though `actions` was
empty. The Training incident remained in that state in the audit UI.

### Expected

An incident is `recovery_pending` only when at least one action exists to run.

### Actual

`SelfManagementService.recommend` called `incidents.mark_recovery_pending(id)`
before asking the recovery registry; an empty recommendation still moved the
state.

### Root cause

State transition was unconditional; the action list was computed but not used as
a guard.

### Fix

`src/novacontrol/self_management/service.py`: compute
`actions = self.recovery.recommend(incident)` and call
`mark_recovery_pending` only when `actions` is non-empty.

### Regression tests

- New `tests/test_phase34_self_management.py` application test: an unregistered
  component returns 0 actions and remains not `recovery_pending`.
- Existing scheduler recommendation test now also asserts the incident is
  `recovery_pending` when an action exists.

### Retest (live)

`final_live_capture.log`: RLVR recommendation → `actions: 0`, `state:
"diagnosed"`. The older Training incident still shows the historical pre-fix
state in the disposable audit database; no new incident is marked pending
without an action.

---

## D5 — Routing preview ignored the fast NLU intent

**Phase / requirement:** Phase 33 explainable, reproducible selection; UI
preview must agree with actual request handling.
**Severity:** Medium.
**Type:** software defect.
**Status:** fixed.

### Reproduction

1. `POST /ask {"request": "What is my current RAM usage?"}` → HTTP 200 in
   **306 ms**, `route: system`, `deterministic: true`.
2. `POST /models/routing/route {"text": "What is my current RAM usage?"}` →
   `route: local`, `model: qwen3:8b`, task category `research`.

The preview claimed a model was needed for a question the system answers from a
tool in 306 ms.

### Expected

The router consumes the same fast understanding the request path uses; a
tool-answerable status question is previewed as deterministic, not as a model
call.

### Actual

`route_model` and `route_model_complete` passed only text to the router. The
cost estimator classified the sentence as research, and the classifier's
`deterministic` flag depended solely on that estimator hint.

### Root cause

Two understanding layers: the request path had a fast NLU intent, but adaptive
routing never received it; the estimator alone cannot know a status tool exists.

### Fix

- `src/novacontrol/application.py`: `_routing_intent(text)` resolves the existing
  fast NLU intent (enum only, so normal capability profiling is unchanged) and
  passes it to `route_model` and `route_model_complete`.
- `src/novacontrol/models/adaptive.py::AdaptiveTaskClassifier.classify`:
  recognises `system_status`, `memory_status`, `cpu_status`, `gpu_status`,
  `battery_status`, `network_status`, `check_status` as `status`, and marks the
  task deterministic unless vision is required.

This reuses the existing understanding layer; it does not add a second NLU or
model call.

### Regression test

`tests/test_phase33_adaptive_models.py::RoutingApiTests::test_routing_status_and_route_validation`
now asserts the RAM preview is 200, `deterministic: true`, no model.

### Retest (live)

`final_live_summary.json`: route `deterministic`, model empty; `/ask` 296 ms,
`route: system`. UI preview shows `ROUTING PREVIEW: DETERMINISTIC`.

---

## D6 — Deterministic preview reported “No compatible model”

**Phase / requirement:** Phase 33 dashboard clarity.
**Severity:** Low.
**Type:** software defect (misleading wording).
**Status:** fixed.

### Reproduction

Preview a deterministic task after D5. The heading said `DETERMINISTIC`, but the
body said “No compatible model is available for this task,” which reads as a
failure rather than a successful local path.

### Fix

`src/novacontrol/web/static/app.js::showRoutingPreview`: when
`data.deterministic`, render “Handled by the local deterministic path; no model
call is needed.” Otherwise preserve the existing model/no-model messages.

### Regression

`tests/test_web_platform.py` asserts the deterministic-path message exists.

### Retest

Live DOM after reload:
`Handled by the local deterministic path; no model call is needed.`

---

## Open integration gap

### IG-1 — Phase 32 preferences are not an input to Phase 33 routing

**Severity:** Medium.
**Status:** **remediated 2026-12-08**; see the remediation addendum at the end
of this register. The historical finding below is retained unchanged.
**Type:** integration/design gap, not a defect in either phase's own declared
behaviour.

Campaign §7 scenario 1 requires a Phase 32 preference to be used by Phase 33
only when relevant. The router has its own `RoutingPreferences`
(`prefer_local`, `preferred_model`, cost/context caps) and never reads personal
memory. No false use was observed, but the requested cross-phase behaviour does
not exist.

**Evidence:** `src/novacontrol/models/adaptive.py` has no memory dependency;
`route_model` passes only text plus NLU intent; no routing test or live call
used a personal preference to change selection.

**Recommendation:** either add a narrow, provenance-aware adapter (and tests) or
document that routing preferences are configuration, not learned memory. Do not
claim this integration until one of those is done.

## Performance limitation

### L-1 — Memory recall via local-model NLU is slow

**Severity:** Low–Medium (usability).
**Status:** **mitigated for the added recall phrasings 2026-12-08**; see the
remediation addendum. The historical measurement below is retained.

`/ask` “what do you remember about the Atlas standup?” took **49,955 ms**;
the opt-out phrasing took **12,744 ms**, both because the lightweight NLU layers
missed and `qwen3:8b` was invoked. The answers were correct. No correctness
defect is claimed; the interactive latency is poor on this 16 GB CPU-only
machine.

## Verification blockers (not defects)

1. **Cloud completion** — no authorization, key or paid provider. Denial and
   local-only paths pass; cloud execution is BLOCKED, not failed.
2. **Live latency-budget retest** — blocked by ~2.4 GB free RAM; unit regression
   covers the fixed logic.
3. **Visual screenshot** — preview bridge could not draw the page
   (`UnknownVizError`); DOM evidence only.
4. **Genuine adapter crash / live recovery action** — not induced in this
   session; unit and historical A–H evidence only.

## Remediation addendum — IG-1 (2026-12-08)

**IG-1 status: CLOSED/PASS.** The existing Phase 32 service now exposes a
bounded, current, verified, explicit preference projection through
`routing_preferences()`. Phase 33 accepts it only after all capability,
availability, privacy, authorization, cost and hardware gates. `RouteDecision`
returns the bounded `memory_context` and rationale; a preferred model can only
re-score an already-eligible endpoint, and `local_only` can only reject a cloud
endpoint.

Evidence:

- 30 focused tests in `tests/test_group2_ig1_integration.py`; focused affected
  suites **152 passed**; Phase 34 **47 passed**; web platform **75 passed / 712
  subtests**; web API **79 passed / 75 subtests**; mypy clean.
- Live isolated 8027: explicit local-only preference applied; preferred model
  changed selection `qwen3:8b` → `qwen3-vl:4b`; correction v2 applied; inferred
  cloud conflict ignored; restart reapplied the preference; no Ollama model
  loaded.
- Live `/ask` memory recall: **241.3–337.2 ms** across seven samples (final-code
  three: **241.3–254.8 ms**). Historical
  baseline was **49,955 ms**. The live run used
  `NOVACONTROL_NLU_ALLOW_LLM=false` with ~3 GB free RAM, so the default-config
  8B escalation path is **not claimed as live re-run**; the deterministic
  fast-path strategy and `used_model:false` are measured.

Residual blockers: cloud completion remains authorization-BLOCKED; live
low-RAM model pressure was not induced (the resource gate was tested in an
actual application instance with an injected monitor); no visual screenshot.

Full remediation evidence:
[GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md](GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md);
raw files under `tmp/group2_ig1_remediation_2026-12-08/`. No new Critical or High
defect was introduced.

## Residual-closure addendum — D7 and D8 (2026-12-08)

The historical D1–D6 findings and IG-1 remainder are retained. This pass found
and fixed two additional defects.

### D7 — Router resource gate was weaker than the loader

**Severity:** High (resource-gate bypass).
**Status:** Fixed and regression-tested.

With 3 GiB free and 512 MiB headroom, a real `ModelManager` refused
`qwen3:8b` (“the model needs more memory than is free”), but
`AdaptiveModelRouter` considered it eligible because it only checked a declared
`memory_bytes`, and `complete()` called the adapter after the refusal:
**1 adapter call, `answered: true`**.

The router now uses the loader’s arithmetic (`memory_bytes` or
`parameters_b × 0.6 GiB`, plus the configured 512 MiB headroom), exempts models
the live manager reports as resident, and skips the adapter when
`ModelLoadOutcome.refused` is set, recording `resource_exhaustion`. After the
fix the same scenario returns `route:none`, reason
`needs 5153960755 bytes but only 3221225472 are available (headroom 536870912 bytes)`,
with **0** adapter calls.

Regressions:
`test_router_rejects_a_model_the_loader_cannot_fit`,
`test_estimated_requirement_and_headroom_match_the_loader`,
`test_preferred_model_cannot_bypass_the_resource_gate`,
`test_manager_refusal_is_never_sent_to_the_adapter`,
`test_routing_recovers_when_memory_becomes_available`,
`test_a_resident_model_is_not_rejected_for_free_memory` in
`tests/test_group2_residual_closure.py`.

### D8 — Explicit recall questions were shadowed by broader NLU rules

**Severity:** Medium (wrong intent, unnecessary 8B escalation).
**Status:** Fixed and regression-tested.

`tell me what you remember …` matched `ANSWER_QUESTION`’s `tell me what`, and
`remind me what …` matched `SCHEDULE_TASK`’s `remind me`, so explicit memory
questions did not take the deterministic recall path. The `RECALL` rule now
precedes both, and its prefixes include the explicit memory phrasings. Six
phrasings route `recall`/`fast_path` with **0** provider calls under default
thresholds; the unknown control phrase still escalates once. Verified by
`DefaultNluEscalationTests` (**5 passed**) and the 19-test residual suite.

### L-1 update

Memory recall is now **183.7–242.8 ms** live with no model loaded. The 8B NLU
latency itself remains unmeasured because the machine cannot safely load it;
this is not claimed as an 8B performance fix. See
[GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md](GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md)
and
[GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md](GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md).

---

## D7 — Router considered a model eligible that the loader refused

**Phase / requirement:** Phase 33.6 resource-aware selection; 33.7 lifecycle.
**Severity:** **High** (resource-gate bypass).
**Status:** Fixed; six regressions.

**Reproduction (pre-fix):** with 3 GiB free and 512 MiB headroom, a real
`ModelManager` refused `qwen3:8b` (needs 5 GiB), while
`AdaptiveModelRouter.route` returned `local`/`qwen3:8b` and `complete()` called
the adapter: 1 call, answered true.

**Root cause:** `_hardware_rejection` checked only a declared `memory_bytes` and
did not add the loader's headroom or parameter-based estimate. `complete()` did
not distinguish an explicit `ModelLoadOutcome.refused` from a probe failure.

**Fix:** the router computes the loader-equivalent requirement (measured →
declared → `parameters_b × 0.6 GiB`), adds the configured headroom, exempts
models the live manager reports as resident, and skips the adapter after an
explicit refusal, recording `resource_exhaustion`.

**Files:** `src/novacontrol/models/adaptive.py`.

**Regression tests:** `tests/test_group2_residual_closure.py` — preferred-model
non-bypass, loader arithmetic match, refusal-never-calls-adapter, resident
exemption, recovery when memory rises.

**After:** `route:none`, reason `needs 5153960755 bytes but only 3221225472 are
available (headroom 536870912 bytes)`, adapter calls 0, answered false.

**Final status:** **Fixed. Closed.**

## D8 — Explicit recall questions were shadowed by broader NLU rules

**Phase / requirement:** Phase 33 default local NLU; Phase 32 memory recall.
**Severity:** Medium (wrong intent, unnecessary 8B escalation/latency).
**Status:** Fixed; regressions.

**Reproduction (pre-fix):** `tell me what you remember about Atlas` matched
`ANSWER_QUESTION`'s `tell me what` prefix; `remind me what I said...` matched
`SCHEDULE_TASK`'s `remind me`. The memory questions therefore did not take the
deterministic recall path and could escalate to the 8B model (historical
49,955 ms case).

**Root cause:** rule order plus broad generic prefixes.

**Fix:** the `RECALL` rule is declared before `ANSWER_QUESTION` and
`SCHEDULE_TASK`; its prefixes include explicit memory phrasings ("what do you
remember", "what have I told you", "what did I tell you", "do you remember",
"tell me what you remember", "remind me what").

**Files:** `src/novacontrol/intelligence/rules.py`.

**Regression tests:** `tests/test_group2_residual_closure.py::test_recall_phrasings_never_escalate_to_the_model`
(all six phrasings route `recall`/`fast_path`, zero provider calls; unknown
control escalates exactly once).

**Final status:** **Fixed. Closed.**

---

## D9 — Router took a second activity reference and leaked it

**Phase / requirement:** Phase 33.7 local model lifecycle; 33.8 completion path.
**Severity:** **High**.
**Status:** Fixed; regression added.

### Reproduction (pre-fix)

Use a real `ModelManager` over a deterministic runtime and one local profile.
Call `AdaptiveModelRouter.complete()` twice. Before the fix, after each completed
request `manager.active_models()` still contained the model. `manager.unload()`
then refused to release it, because the activity count never reached zero.

### Expected

A completed request closes the activity `acquire` opened; the model becomes
evictable/keep-alive eligible.

### Actual

`acquire` opened one activity, the router called `begin_activity` again, and the
`finally` released only one. The count stayed at one per completed request.

### Root cause

`AdaptiveModelRouter.complete()` retained a legacy `begin_activity` call from
before `acquire` became the single load+activity entry point.

### Files changed

- `src/novacontrol/models/adaptive.py`

### Fix

Removed the second `begin_activity`; the router now relies on `acquire` and
releases it once in `finally`.

### Regression test

`tests/test_group2_complete_remediation.py::LifecycleRegressionTests::test_router_closes_the_activity_that_acquire_opened`
(two completions, active empty, unload succeeds).

### Before / after

Before: `active ('tiny:2b',)` after both requests; unload returned `()`.
After: `active ()`; unload returned `('tiny:2b',)`.

### Final status

**Fixed. Closed.**

## D10 — A refused load left a phantom active model

**Phase / requirement:** Phase 33.7 local model lifecycle; resource refusal.
**Severity:** **High**.
**Status:** Fixed; regression added.

### Reproduction (pre-fix)

Set the monitor below the model's estimated requirement and call
`ModelManager.acquire("qwen3:8b")`. The load is correctly refused, but before the
fix `active_models()` still contained `qwen3:8b`; `unload` then refused to
release it. The same happened for a runtime load failure.

### Expected

A refused or failed load is not a use. It releases its activity and can be
retried when resources recover.

### Actual

The activity remained open because only the exception path ended it.

### Root cause

`acquire` began the activity before `load`, but treated only exceptions as
failure; a normal `ModelLoadOutcome(loaded=False)` returned without
`end_activity`.

### Files changed

- `src/novacontrol/models/manager.py`

### Fix

After `load`, end the activity whenever `outcome.loaded` is false. A successful
load keeps the single reference for the caller to release.

### Regression test

`tests/test_group2_complete_remediation.py::LifecycleRegressionTests::test_refused_acquire_releases_its_activity_and_recovers`
and `::test_failed_load_does_not_mark_a_model_and_a_retry_can_recover`.

### Before / after

Before: refused load → `active ('qwen3:8b',)`, unload `()`.
After: refused load → `active ()`, no provider load; after memory recovery the
same manager loads the model successfully.

### Final status

**Fixed. Closed.**

## D11 — Consolidation orphaned relations pointing at a merged duplicate

**Phase / requirement:** Phase 32.5 graph relations; 32.7 consolidation without
data loss.
**Severity:** Medium (data integrity / retrieval completeness).
**Status:** Fixed; regression added.

### Reproduction (pre-fix)

Seed two current records with identical identity/content but different
confidence (`dup-a` 0.8, `dup-b` 0.9), plus `other`. Relate `other` to `dup-a`.
Consolidate. `dup-b` is canonical and `dup-a` becomes `merged`; before the fix,
`dup-b`'s graph had no edge, while the incoming relation still pointed at
`dup-a`.

### Expected

The relation survives consolidation and is visible from the canonical record,
including after reload.

### Actual

The edge was orphaned on the archived duplicate.

### Root cause

Consolidation archived the duplicate and wrote the canonical record, but did not
redirect relation endpoints.

### Files changed

- `src/novacontrol/memory/personal.py`

### Fix

`_redirect_relations(from_id, to_id)` replaces the endpoint in place, preserving
the relation id and provenance, and persists it through `_store_relation`.
Relations that become self-loops between two now-identical records are left
archived with them.

### Regression test

`tests/test_group2_complete_remediation.py::ConsolidationRelationRegressionTests::test_consolidation_redirects_incoming_relations_to_canonical`
(merge, graph edge, fresh-service reload).

### Before / after

Before: canonical graph edges `[]`; merged duplicate held the edge.
After: canonical graph edges `[("other", "dup-high")]`; same edge after reload.

### Final status

**Fixed. Closed.**

## Full repository regression addendum — 2026-12-09

No new Group 2 product defect was found. The canonical product register remains
**D1–D11, all fixed**, with no open Critical or High defect.

**T-01 — test timing assumption (test-only).** Two NovaForge autonomy API tests
waited 3.0 s for a run's terminal flag; the measured first OCR pass took
3.763 s. Both tests now wait 15 s. The terminal, outcome, reason and action-count
assertions are unchanged. Another failure, the NovaForge cancellation test, was
load-sensitive (5/5 alone, whole file green, batch rerun green); no change was
needed. Full suite: **7,123 passed, 4 skipped, 0 failed** of 7,127. Report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).

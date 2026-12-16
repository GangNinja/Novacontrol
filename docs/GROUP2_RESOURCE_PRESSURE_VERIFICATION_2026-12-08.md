# Group 2 — Resource-Pressure Verification

**Date:** 8 December 2026
**Scope:** Phase 33 hardware/resource-aware selection, IG-1 residual gap
**Verdict:** Resource gate **verified with real hardware telemetry**; induced
hardware exhaustion **not performed**; application-level recovery **simulated
and regression-tested**.

## 1. Why this report exists

IG-1’s resource scenario passed at application level using an injected monitor,
but no live low-memory model-load had been observed. The residual-closure brief
requires the real gate to be exercised safely, with a truthful rejection reason
and a deterministic fallback, without exhausting RAM or destabilising Windows.

This report separates three different claims:

1. **Real resource telemetry** — the application read the real Windows memory
   state and real Ollama catalogue.
2. **Application-level controlled pressure** — a test double changed the
   reported available bytes to exercise the same code path deterministically.
3. **Actual constrained hardware behaviour** — no model was deliberately loaded
   under pressure, because doing so would risk the machine.

## 2. Environment and configured thresholds

| Item | Value |
|---|---|
| Machine | Windows laptop, 15.37 GB total RAM |
| Free RAM at preflight | ~3.04 GB |
| Free RAM during live probes | 3.18 GB → 2.92 GB → 3.88 GB → 3.08 GB (natural fluctuations) |
| Ollama | Running; `/api/ps` empty before and after the probes |
| Model estimate | `BYTES_PER_PARAMETER = 0.6 GiB` per billion parameters |
| Headroom | `DEFAULT_HEADROOM_BYTES = 512 MiB`; config `headroom_mb=512` |
| Loader formula | `memory_bytes` if declared/measured, else `parameters_b × 0.6 GiB`, plus headroom |
| 8B requirement | 8 × 0.6 GiB = 4.8 GiB + 0.5 GiB = **5.0 GiB** (5,153,960,755 bytes) |
| 4B requirement | 4 × 0.6 GiB = 2.4 GiB + 0.5 GiB = **2.9 GiB** (2,576,980,377 bytes) |

The live router and `ModelManager.load` now use the same estimate and the same
headroom. Before the fix, the router only gated on a declared `memory_bytes`
and therefore considered `qwen3:8b` eligible when the manager refused it.

## 3. Defect found and fixed

**D7 — Router resource gate weaker than the loader.**

Reproduction before the fix (3 GiB injected free, 512 MiB headroom,
`qwen3:8b` with no declared `memory_bytes`):

- real `ModelManager` refused the load (“needs 5 GiB”);
- `AdaptiveModelRouter` still returned `route: local`, `model: qwen3:8b`;
- `complete()` called the adapter anyway: **1 adapter call**, `answered: true`.

After the fix:

- router returned `route: none`;
- candidate reason:
  `needs 5153960755 bytes but only 3221225472 are available (headroom 536870912 bytes)`;
- adapter calls **0**, `answered: false`.

Evidence:
`tmp/group2_residual_closure_2026-12-08/repro_resource_gate.py`,
`repro_resource_gate_before.json`, `repro_resource_gate_after.json`.

Implementation: `AdaptiveModelRouter.route` computes the resident model names
once; `_hardware_rejection` uses `_model_memory_requirement` (provider-reported
measured bytes → declared profile bytes → parameter arithmetic) plus headroom,
and exempts a model the live manager reports as resident. `complete()` captures
the `ModelLoadOutcome`; on `refused` it records a `resource_exhaustion` attempt
and does **not** call the adapter. A refusal is not treated as a transport
hiccup.

Regression tests (in `tests/test_group2_residual_closure.py`):

- `test_router_rejects_a_model_the_loader_cannot_fit`
- `test_estimated_requirement_and_headroom_match_the_loader`
- `test_preferred_model_cannot_bypass_the_resource_gate`
- `test_manager_refusal_is_never_sent_to_the_adapter`
- `test_routing_recovers_when_memory_becomes_available`
- `test_a_resident_model_is_not_rejected_for_free_memory`

## 4. Live real-telemetry evidence

The live server was a real application on `127.0.0.1:8028` with a separate data
directory and real Ollama detection. It was started with
`NOVACONTROL_NLU_ALLOW_LLM=false` only to prevent an 8B NLU load; Ollama and the
routing catalogue remained live. No model was loaded.

| Free RAM | Route | Model | 8B reason | 4B reason |
|---|---|---|---|---|
| 3,179,958,272 | local | qwen3-vl:4b | 5,153,960,755 needed; headroom 536,870,912 | eligible |
| 2,918,117,376 | none | — | 5,153,960,755 needed | 2,576,980,377 needed; both exceed free |
| 3,883,802,624 | local | qwen3-vl:4b | 5,153,960,755 needed | eligible |
| 3,077,603,328 | none | — | 5,153,960,755 needed | 2,576,980,377 needed |

The 3.884 GB case stored an explicit `preferred_model=qwen3:8b` preference. The
router selected `qwen3-vl:4b` and reported:

> personal preferred model qwen3:8b is not eligible for this task; capability,
> availability and resource checks were not overridden

This is the required proof that a preference cannot bypass eligibility.

### Deterministic fallback while no model is eligible

At 2.918 GB free, route was `none`, but the application remained fully usable:

- `/ask` “what do you remember about local-only execution” → `route: memory`,
  **183.7 ms**, no model;
- earlier memory recall at 3.18 GB free → **242.8 ms**;
- `/ask` RAM question → `route: system`, **148.3 ms**;
- Ollama `/api/ps` was empty after the probes.

### Consistency with Phase 34

A forced `POST /self-management/health` at a tight reading returned
`overall: degraded`, Hardware manager “the resource governor reports a tight
machine reading”, and Decision engine “route selection is answering (local)”,
matching the routing decision. `GET /self-management` immediately after restart
returned `health: null` because no check had run yet; a forced check produced the
snapshot. Persisted incidents were still listed across the restart.

## 5. Recovery when availability improves

Two forms of evidence:

1. **Live:** at 2.918 GB free both models were rejected; without restarting the
   process, RAM later rose to 3.884 GB and the same router selected
   `qwen3-vl:4b`. The decision is recomputed per request from the live monitor.
2. **Controlled:** `test_routing_recovers_when_memory_becomes_available` starts
   a real `ModelManager` and `AdaptiveModelRouter` with a mutable monitor at
   2 GiB. Both models are rejected. The monitor is raised to 4 GiB; the same
   router returns `local`/`qwen3-vl:4b`. This pins the recovery branch without
   touching the host.

## 6. What is real and what is simulated

| Claim | Status | Evidence |
|---|---|---|
| Real Windows memory telemetry read by the app | **Verified** | 3.18/2.92/3.88 GB live readings; `/ask` system route agrees |
| Real Ollama catalogue (2 endpoints) | **Verified** | `/models/routing`, candidate list |
| Router uses loader arithmetic + headroom | **Verified** | live rejection bytes; regression test |
| Preferred model cannot bypass | **Verified live** | `preferred_model=qwen3:8b` rejected; 4B chosen |
| Disabled provider cannot be reopened by preference | **Verified live** | provider disable → `none` |
| Deterministic fallback during model ineligibility | **Verified live** | memory/system routes, no model loaded |
| Recovery when memory improves | **Verified live and simulated** | 2.918 → 3.884 GB; mutable-monitor test |
| Deliberately induced low-memory load refusal | **Not performed** | would risk Windows/apps; no process killed |
| Real 8B model load under pressure | **Not performed** | 5.0 GiB needed, max ~3.9 GiB free |
| Hardware-level PASS for 8B | **Not claimed** | only telemetry-level and application-level gates |

## 7. Acceptance impact

- **33.6 Hardware/resource-aware selection: PARTIAL → PASS.** Real telemetry,
  real rejection reasons, real recovery and a preferred-model non-bypass are
  demonstrated.
- **33.7 Local model lifecycle: remains PARTIAL.** No load/unload/recovery of a
  real model was induced.
- **33.5 Bounded fallback: remains PARTIAL.** Provider-unavailable and
  manager-refusal paths are covered; a genuine adapter crash was not reproduced
  live.
- **33.8 Cost/latency/quality: remains PARTIAL.** No live completion under the
  new gate; the 8B is not safely loadable.
- **Cross-phase 2 (resource-aware model choice): PARTIAL → PASS.**

## 8. Operator notes

- To exercise the real 8B path safely, free at least ~6 GB (preferably ~8 GB) and
  run one model at a time. Do not run the NLU default path and a manual 8B
  completion concurrently on this 16 GB machine.
- The router will now refuse a model the manager would refuse, so an
  over-budget preferred model degrades to `none` or a smaller eligible model
  rather than forcing a load.
- No memory was deliberately exhausted, no unrelated process was terminated and
  no model was loaded for this report.

Raw evidence:
`tmp/group2_residual_closure_2026-12-08/live_cross_phase_evidence.json`,
`live_restart_evidence.json`,
`live_consistency_evidence.json`,
`live_preferred_resource_evidence.json`,
`repro_resource_gate_before.json`, `repro_resource_gate_after.json`,
`repro_resource_gate.py`, `new_tests_with_recovery.log`.

# Group 2 — Residual Closure Audit

**Date:** 8 December 2026
**Scope:** Group 2, Phases 32–34, after IG-1 PASS
**Branch / HEAD:** `main` / `f62b8e2`
**Final verdict:** **PARTIAL**
**53-row result:** **36 PASS / 15 PARTIAL / 1 BLOCKED / 1 NOT TESTED / 0 FAIL**

This is the closing audit for the residual-closure pass. It is additive to the
historical audit, defect register, matrix and phase reports. It does not start
Group 3, does not commit/push/deploy and does not modify NovaMarket, Explore or
Group 1 evidence.

## 1. What was open at the start

- 53 rows: 34 PASS / 17 PARTIAL / 1 BLOCKED / 1 NOT TESTED / 0 FAIL.
- IG-1 PASS; Phase 32 preference consumption genuinely closed.
- 33.12 PARTIAL because broader Phase 29–31 integration had not been re-audited.
- Live low-RAM resource pressure not induced.
- Default-config 8B NLU latency not re-run.
- Cloud completion authorization-BLOCKED.
- Full repository suite not run.

## 2. Repository and safety preflight

| Check | Result |
|---|---|
| Path | `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl` |
| Branch / HEAD | `main` / `f62b8e2` |
| Worktrees | main + `novamarket` at `f742379 [feature/novamarket]` |
| Uncommitted entries at start | 152 (preserved) |
| Free RAM at preflight | ~3.04 GB of 15.37 GB |
| Ollama | running, idle, `/api/ps` empty |
| Ports | 8000/8001 free; isolated server used 8028 |
| Destructive commands | none; no reset/clean/stash/revert |

No paid provider, cloud job, deployment, migration or consequential operation
was performed. The only live mutations were in a separate data directory:
one test preference (later a second preferred-model preference), a provider
enable/disable toggle, a desktop plan that was never executed, and health checks.
The isolated server was stopped after the probes.

## 3. Software defects found and fixed

### D7 — Router considered a model eligible that the loader refused

**Severity:** High (resource-gate bypass).

**Reproduction before:** with 3 GiB free and 512 MiB headroom, a real
`ModelManager` refused `qwen3:8b` (“needs 5 GiB”), while
`AdaptiveModelRouter.route` returned `local`/`qwen3:8b` and `complete()` called
the adapter: **1 call, answered true**.

**Root cause:** `_hardware_rejection` only checked a declared `memory_bytes` and
did not add the loader’s headroom or parameter-based estimate. `complete()` did
not distinguish an explicit `ModelLoadOutcome.refused` from a probe failure.

**Fix:** the router now computes the loader-equivalent requirement (measured →
declared → `parameters_b × 0.6 GiB`), adds the configured headroom, exempts
models the live manager reports as resident, and skips the adapter after an
explicit refusal, recording `resource_exhaustion`.

**After:** `route:none`, reason
`needs 5153960755 bytes but only 3221225472 are available (headroom 536870912 bytes)`,
adapter calls **0**, answered false.

**Regressions:** six tests in `tests/test_group2_residual_closure.py`, including
the preferred-model non-bypass, loader arithmetic match, refusal-never-calls-
adapter, resident exemption and recovery-when-memory-rises cases.

### D8 — Explicit recall questions were shadowed by broader NLU rules

**Severity:** Medium (wrong intent; 8B escalation and latency).

**Reproduction:** `tell me what you remember about Atlas` matched
`ANSWER_QUESTION`’s `tell me what` prefix; `remind me what I said…` matched
`SCHEDULE_TASK`’s `remind me`. The memory questions therefore did not take the
deterministic recall path and could escalate to the 8B model (historical
49,955 ms case).

**Fix:** the `RECALL` rule is declared before `ANSWER_QUESTION` and
`SCHEDULE_TASK`; its prefixes now include the explicit memory phrasings
(“what do you remember”, “what have I told you”, “what did I tell you”,
“do you remember”, “tell me what you remember”, “remind me what”).

**Verification:** all six phrasings now route `recall`/`fast_path` with **0**
provider calls under default thresholds; the unknown control phrase still
escalates exactly once. The 19-test residual suite and 328 brain/NLU tests pass.

### L-1 — Memory recall latency

Mitigated for the added phrasings (live 183.7–242.8 ms, no model). The
underlying 8B-on-CPU latency is unchanged and remains unmeasured because the
machine cannot safely hold the 8B model. This is a limitation, not a claimed
performance fix.

## 4. Live cross-phase evidence (33.12)

A real `NovaControlApplication` ran on `127.0.0.1:8028` with a separate data
directory and real Ollama detection. `NOVACONTROL_NLU_ALLOW_LLM=false` was used
only to avoid an 8B NLU load; routing, provider control, memory and health were
live.

| Check | Result |
|---|---|
| Store explicit preference | 200; current, verified, user-sourced |
| Route with preference | `local`/`qwen3-vl:4b`; one applied memory signal; 8B rejected on bytes |
| Disable provider | next route `none`; catalogue says disabled; preference did not reopen it |
| Plan/execute boundary | plan 200, no execution; forged token 403 |
| Deterministic fallback | memory 242.8 ms; system 148.3 ms; no Ollama model loaded |
| Restart | preference reloaded; old approval token 403; no action |
| Low memory after restart | both models rejected; route `none`; memory recall still 183.7 ms |
| Preferred model | `preferred_model=qwen3:8b` could not override; 4B selected; rationale states checks were not overridden |
| Health | forced check 200, overall `degraded`; hardware tight; decision engine `local`; consistent with routing |

Full detail:
[GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md](GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md).

**33.12: PARTIAL → PASS.** The historical gap was the missing Phase 29–31
re-audit; that audit is now done with real app/API paths and the phase suites.
Limitations: no fresh live HTTP skill execution (real app skill integration
tests were run), no model completion, no induced recovery.

## 5. Resource pressure and 8B NLU

- The real router rejected the 8B at 3.18/2.92/3.88 GB free with exact byte
  reasons; the 4B was selected only when it fit.
- When RAM rose from 2.918 to 3.884 GB without a restart, the same router
  recovered to `qwen3-vl:4b`.
- No memory was deliberately exhausted; no process was killed; no model was
  loaded.
- The default-config 8B Stage 3 test is **NOT RUN — resource-blocked**: 5.0 GiB
  needed plus headroom vs at most ~3.9 GiB free. No 8B latency, load-time,
  memory-delta or timeout-recovery claim is made.
- The NLU escalation uses the brain provider, not the adaptive router, so the
  new router gate does not gate NLU inference. This is recorded as a limitation.

Reports:
[GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md](GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md),
[GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md](GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md).

## 6. Security and boundary regression

All focused checks pass:

- inferred/free-form memory never overrides an explicit current preference or
  becomes a routing instruction;
- private/sensitive records are excluded from routing;
- project/task scope filters preferences;
- `local_only` rejects cloud candidates; cloud preferences cannot authorize
  execution;
- a preferred model cannot bypass capability, availability or resource checks;
- missing memory degrades safely (the router continues without signals);
- restart reloads current preferences but invalidates approval tokens;
- memory recall retrieves once (`context_for` 1, `retrieve` 1);
- routing a preference creates no task, computer action or financial action;
- rejected operation tasks stay cancelled after restart and tick;
- forged/pre-restart desktop tokens return 403 with no execution.

No security, resource or authorization gate was weakened to obtain a PASS.

## 7. Tests and static analysis

| Check | Result |
|---|---|
| Baseline IG-1 + Phase 32 memory/API + 33 + 34 | **156 passed** (65.85 s) |
| Baseline Phase 29–31 | **110 passed** (30.14 s) |
| Final 11-file Group 2 command | **304 passed, 133 warnings** (83.91 s) |
| New residual suite | **19 passed** |
| Default NLU class | **5 passed** |
| Brain/NLU regression set | **328 passed, 767 subtests** |
| `py_compile` changed files | exit 0 |
| `mypy` changed modules | clean (2 files) |
| `mypy src` | clean (560 files) |
| `mypy src --platform win32` | clean (560 files) |
| `scripts/generate_api_reference.py --check` | `docs/API.md: in sync` |
| `git diff --check` | exit 0 |
| Full repository suite | **not run** |

The full suite was not run: only two shared source modules changed, the affected
suites are green, and the full ~2,254-test suite can exceed the tool timeout.
This is reported as a limitation, not a pass.

## 8. 53-row reconciliation

The reconciled matrix is
[GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md).
Only two rows changed:

| Row | Old | New | Evidence |
|---|---|---|---|
| 33.6 Hardware/resource-aware selection | PARTIAL | **PASS** | real RAM telemetry, exact 8B/4B byte reasons, recovery, preferred non-bypass |
| 33.12 Phase 29–32 integration | PARTIAL | **PASS** | live app/API audit + Phase 29–31 suites + 33.12 report |

Final counts:

| Verdict | Count |
|---|---:|
| PASS | **36** |
| PARTIAL | **15** |
| BLOCKED | **1** |
| NOT TESTED | **1** |
| FAIL | **0** |
| **Total** | **53** |

Phase 32 remains **PARTIAL** (11/4/0/1). Phase 33 is **PARTIAL** (11/6/1/0).
Phase 34 remains **PARTIAL** (14/5/0/0). Cross-phase scenarios are **8 PASS /
0 PARTIAL / 0 FAIL**, upgraded from 6/2 by rows 2 and 3.

## 9. Remaining blockers and operator decisions

1. **Real 8B NLU (Stage 3):** needs ≥ ~6 GB free (preferably ~8 GB) and one model
   at a time. Do not run the default NLU path and a manual 8B completion
   concurrently on this 16 GB machine.
2. **Cloud completion:** authorization-BLOCKED. No key, no paid call, no cloud
   execution. Owner must explicitly authorize before any test.
3. **Live recovery/adapter crash/learning/multi-agent A–H:** not induced; unit
   and historical evidence only. Rows 33.5/33.7/33.8/33.9/33.10/33.11,
   34.5/34.6/34.12/34.13/34.17 remain PARTIAL.
4. **32.5/32.7/32.12/32.13/32.V:** relation traversal, consolidation, Phase 27–28,
   original A–G and external-vector-unavailable remain partial/not tested.
5. **Visual UI:** no new screenshot; prior DOM evidence only. No UI code changed
   in this pass.

## 10. Verdict

**Group 2: PARTIAL.**

The implementation and every safely testable requirement pass: the two real
defects are fixed with regressions, the cross-phase integration audit now covers
Phase 29–33 with live application/API evidence, the resource gate is truthful
under real telemetry, and no security boundary regressed. Full PASS is withheld
for legitimate residual gaps: real default-config 8B NLU is resource-blocked,
cloud completion is authorization-BLOCKED, several live recovery/adapter/life-
cycle scenarios were not induced, two Phase 32/34 original scenario sets were not
repeated, and the full repository suite was not run.

This is **not** an overall BLOCKED verdict: the required work could proceed
safely except for the specific hardware/authorization checks above. It is not
PASS.

## 11. Changed files and evidence

Production:

- `src/novacontrol/models/adaptive.py` — loader-equivalent resource gate,
  resident exemption, refusal-aware completion (this file also carries
  pre-existing uncommitted IG-1 work; only the resource-gate changes are from
  this pass).
- `src/novacontrol/intelligence/rules.py` — `RECALL` rule order and explicit
  memory prefixes.

Tests:

- `tests/test_group2_residual_closure.py` — new 19-test residual suite.

Reports:

- `docs/GROUP2_RESIDUAL_CLOSURE_AUDIT_2026-12-08.md` (this file)
- `docs/GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md`
- `docs/GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md`
- `docs/GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md`
- `docs/GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md`
- dated addenda in `GROUP2_ACCEPTANCE_AUDIT_2026-12-08.md`,
  `GROUP2_DEFECT_REGISTER_2026-12-08.md`, `PHASE32_REPORT.md`,
  `PHASE33_REPORT.md`, `PHASE34_REPORT.md` and `STATUS.md`.

Raw evidence:
`tmp/group2_residual_closure_2026-12-08/` — baseline logs, `final_group2_suites.log`,
`new_tests_with_recovery.log`, `default_nlu_stage1.json`, `default_nlu_stage1.out`,
`default_nlu_tests_verbose.log`, `live_cross_phase_evidence.json`,
`live_restart_evidence.json`, `live_consistency_evidence.json`,
`live_preferred_resource_evidence.json`, `repro_resource_gate_before.json`, `repro_resource_gate_after.json`,
`repro_resource_gate.py`, probe scripts, mypy/API/diff logs.

No commit, push, deployment or migration was made. Group 3 has not been
started. NovaMarket (`novamarket`, `f742379`), Explore and Group 1 evidence were
not modified by this pass.

## Addendum — Full repository regression (2026-12-09)

The “Full repository suite: not run” entries in this historical report are
superseded. The complete suite ran in eight non-overlapping batches: **7,123
passed, 4 skipped (optional PySide6), 0 failed** of **7,127 tests in 191 files**.
The combined Group 2 / cross-phase / NovaForge suite passed **407 tests + 105
subtests**; mypy was clean on **563 files** in default and win32 views; the API
reference, compile and diff checks passed.

The 53-row result remains **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0
FAIL**. No new Group 2 product defect was found; T-01 is a test-only timing fix.
33.C remains BLOCKED on external cloud authorization. Report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).

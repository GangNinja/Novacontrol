# Group 2 — Complete Remediation and Closure Report

**Date:** 8 December 2026
**Scope:** NovaControl Phases 32–34 and required Phase 27–31 integrations
**Repository:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`
**Baseline:** `main` @ `f62b8e2`, clean audit baseline with existing local changes preserved
**Final HEAD:** `f62b8e2` (no commit, push or deploy)
**Verdict:** **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE PENDING**

## 1. Final result

| Status | Final |
|---|---:|
| PASS | **52** |
| PARTIAL | **0** |
| BLOCKED | **1** |
| NOT TESTED | **0** |
| FAIL | **0** |
| **Total** | **53** |

**Phase 32:** 16 PASS / 0 PARTIAL / 0 BLOCKED / 0 NOT TESTED / 0 FAIL.
**Phase 33:** 17 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL.
**Phase 34:** 19 PASS / 0 PARTIAL / 0 BLOCKED / 0 NOT TESTED / 0 FAIL.
**Cross-phase scenarios:** 8 PASS (separate from the 53 rows).

The only blocked row is **33.C — cloud completion**, because no cloud
authorization, API key or paid provider was available and the mission forbade
paid calls. **32.V** is PASS as *not applicable*: no external vector store is
configured, so the unavailable-store path does not exist; the implemented
lexical retrieval path was tested and does not claim vector success.

Group 2 is therefore **not FULLY CLOSED**: all software remediation and
automated verification are complete, but 33.C needs an authorized external
cloud test. This is reported as **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL
ACCEPTANCE PENDING**, not as a false PASS.

## 2. Baseline and final repository state

| Item | Baseline | Final |
|---|---|---|
| Branch | `main` | `main` |
| HEAD | `f62b8e2` | `f62b8e2` |
| Worktree entries | 158 | 161 (all pre-existing changes preserved; this pass added one test file and one report, plus the listed edits) |
| Ports 8000/8001/8027/8028 | no listeners | no listeners |
| Ollama `/api/ps` | empty | empty |
| Free RAM | 2.11 GB | 2.67 GB at the load decision; 3.06 GB at the final check, still below 4B + 512 MiB headroom |

No destructive Git operation was used. Existing modified and untracked files,
worktrees, processes and runtime state were preserved. The `novamarket` nested
worktree was not accessed, modified, tested or committed.

## 3. Defects fixed in this pass

The canonical register now records **11 fixed defects, D1–D11**. This pass added
D9–D11; D7/D8 were the prior residual fixes and are now included in the canonical
register as well.

### D9 — Router took a second activity reference (High)

`AdaptiveModelRouter.complete()` called `begin_activity()` after
`ModelManager.acquire()` had already opened the activity, then released only
once. Every completed local request left a permanent active reference. Eviction
and keep-alive could therefore never unload that model, even though no request
was using it.

**Fix:** removed the duplicate `begin_activity`; the router closes exactly the
reference `acquire` owns.

**Regression:** `test_router_closes_the_activity_that_acquire_opened` — two real
router completions, `active_models() == ()`, unload succeeds.

### D10 — Refused/failed load left a phantom active model (High)

`ModelManager.acquire()` began an activity before loading. A normal
`ModelLoadOutcome(loaded=False)` (resource refusal or runtime failure) returned
without ending it, so the model appeared active forever and `unload()` refused
it.

**Fix:** after `load`, end the activity whenever `outcome.loaded` is false; a
successful load retains the one reference for the caller.

**Regression:** `test_refused_acquire_releases_its_activity_and_recovers` and
`test_failed_load_does_not_mark_a_model_and_a_retry_can_recover`.

### D11 — Consolidation orphaned relations (Medium)

When a duplicate was merged, incoming relations still pointed at the archived
duplicate. The canonical record's graph lost the edge, although the relation
remained stored on the archived record.

**Fix:** `_redirect_relations(from_id, to_id)` rewrites the endpoint in place,
preserving relation id and provenance, and persists it. Relations that become
self-loops between two now-identical records are left archived with them.

**Regression:** `test_consolidation_redirects_incoming_relations_to_canonical`
— merge, canonical graph edge, fresh-service reload.

### Prior defects (D1–D8)

D1–D6 were fixed in the acceptance audit (non-boolean approvals, category-keyed
latency observations, preview refresh, false recovery-pending state, NLU-aware
preview, deterministic preview wording). D7 fixed the router resource gate and
refusal-to-adapter bypass; D8 fixed explicit recall questions being shadowed by
broader NLU rules. Their details and regressions are in
[GROUP2_DEFECT_REGISTER_2026-12-08.md](GROUP2_DEFECT_REGISTER_2026-12-08.md).

## 4. Requirement closure

Every row was reconciled against the implementation; the detailed evidence is
in [GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md) and the phase
reports. Rows upgraded in this pass:

| Phase | Rows | Basis |
|---|---|---|
| 32 | 32.5, 32.7, 32.12, 32.13, 32.V | Real graph/restart tests; consolidation and new relation redirect; Phase 29/31 seams and agent context; equivalent real-application A–G tests; 32.V not applicable (no external vector store) |
| 33 | 33.5, 33.7, 33.8, 33.9, 33.10, 33.11 | Timeout/empty/auth fallback; real-manager lifecycle and D9/D10 regressions; category-keyed latency/cost observations; policy support/activation/rollback; Phase 27 adapter; per-agent assignments |
| 34 | 34.5, 34.6, 34.12, 34.13, 34.17 | Real app scheduler recovery and failure/escalation; Phase 27 learning; real advisory agent; equivalent real-application A–H tests |

**32.13 A–G mapping:** A chat memory + restart; B project scoping/agent context;
C decision supersession; D contradiction/resolution; E relevance isolation;
F correction/deletion; G scoped agent/skill context.

**34.17 A–H mapping:** A provider outage/reconnect; B scheduler recovery;
C tight-resource diagnosis; D corrupt-config restore; E interrupted-workflow
restart/resume; F maintenance preview/approval; G approval/refusal audit;
H component diagnosis.

## 5. Remaining blocker — 33.C

**Status: BLOCKED (external authorization).**

- No cloud provider authorization, API key or paid provider was available.
- No cloud completion, paid call or external account mutation was attempted.
- Local-only, privacy, provider-disable and denial paths remain verified.
- **Closure condition:** an explicitly authorized, bounded cloud completion with
  a provider key and consent, followed by verification of usage/cost accounting,
  no silent fallback, and the same authorization/privacy gates. Until then, 33.C
  cannot honestly be PASS.

A second environmental limitation is recorded but does not block a row: no live
4B/8B model load was forced because measured free RAM was 2.67 GB. This is 4B's
2.58 GB requirement plus 512 MiB headroom (`fits=False`) and well below 8B's
5.15 GB + 512 MiB (`fits=False`). Lifecycle correctness was verified with the
real `ModelManager` and a deterministic runtime; real-hardware 4B/8B lifecycle
remains unmeasured by choice, not claimed as live.

## 6. Exact tests and final results

All commands were run from the repository root with:

```bash
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest ...
```

| Check | Command scope | Result |
|---|---|---|
| Group 2 regression | Phase 32 memory/API, Phase 33, Phase 34, IG-1, residual closure, new remediation suite | **180 passed**, 121 warnings, final run 102.78 s |
| Cross-phase regression | Phase 29 computer/dev/targeting, Phase 30 operations, Phase 31 skills, continual learning, multi-agent, model lifecycle/Phase 7/pipeline/probe, optimization, web API | **519 passed + 108 subtests**, 631 warnings, 216.04 s |
| Security/API | `tests/test_security.py`, `tests/test_api.py` | **11 passed**, 3.06 s |
| Focused new regressions | `tests/test_group2_complete_remediation.py` | **5 passed** |
| Typing | `python -m mypy src` | **560 files, no issues** |
| Typing (Windows view) | `python -m mypy src --platform win32` | **560 files, no issues** |
| Compilation | `python -m py_compile` on all changed source/test files | passed |
| API reference | `python scripts/generate_api_reference.py --check` | `docs/API.md: in sync` |
| Diff hygiene | `git diff --check` | clean (only expected CRLF warnings) |

At the time of this 2026-12-08 pass, the full repository test suite was not run;
the 180 Group 2 tests plus the 519 affected cross-phase tests cover the changed
paths and their neighbours. The 2026-12-09 pass later ran the complete suite
(§12). No test was deleted, skipped, weakened or altered to obtain a pass.

Raw logs: `tmp/group2_complete_remediation_2026-12-08/`
(`full_group2_regression.log`, `cross_phase_regression.log`,
`security_regression.log`, `new_regressions.log`, `mypy_default.log`,
`mypy_win32.log`, `api_reference_check.log`, `git_diff_check.log`,
`resource_headroom_final.log`).

## 7. Runtime and resource verification

**Real measurements (not simulated):**

- `HardwareMonitor.headroom_report()` at the load decision: available
  **2,671,337,472 bytes** (2.67 GB), total **16,503,619,584 bytes**, headroom
  **536,870,912 bytes**, no GPU, no NPU, no resident models. A final check read
  **3,058,479,104 bytes** (3.06 GB); 4B still needs 3,113,851,289 bytes with
  headroom, so no live 4B load was safe either.
- `fits(5,153,960,755)` (8B) → **False**.
- `fits(2,576,980,377)` (4B) → **False**.
- No listeners on 8000/8001/8027/8028; Ollama process list empty.
- No live 4B/8B load was performed.

**Controlled integration tests (clearly simulated runtime, real manager):**

- Load, unload, refusal, failed-load retry, activity release and
  keep-alive eligibility are exercised through the real `ModelManager` with a
  deterministic backend and fixed memory readings.
- A dynamic memory refusal/retry test proves the manager releases the activity
  and can load after memory recovery.
- The real router uses the real manager and a fake adapter; the activity leak is
  reproduced before the fix and absent after it.

These tests are not reported as live model runs. The live 8B NLU/lifecycle
measurement remains an environmental limitation due to RAM.

## 8. Security, privacy and authorization

- `tests/test_security.py` and `tests/test_api.py`: **11 passed**.
- `tests/test_web_api.py` (inside the 519-test set): approval token missing,
  forged, expired, replayed and command-mismatched cases rejected; the token is
  single-use and restart-invalidated. `test_token_is_bound_to_the_exact_command_and_not_consumed_by_mismatch`
  proves a valid token for one command cannot authorize another and is not
  consumed by the failed attempt.
- Phase 34: approval is required even for a safe action in controlled mode;
  missing permission layer and pause fail closed; refusals are audited; automatic
  mode refuses approval-required actions.
- Phase 33: local-only completion never calls a cloud adapter; cloud remains
  independently gated; privacy rejects cloud even when it scores higher.
- Phase 32: private/sensitive records are excluded from bulk retrieval/routing;
  agent/skill context is project-scoped; deletion and correction persist.
- IG-1: memory is read-only, bounded and never becomes an instruction source or
  an authorization. All 30 focused IG-1 tests remain green inside the 180-test
  set.
- No authorization, approval, privacy, consent, resource or safety gate was
  weakened.

## 9. Files changed

**Source**

- `src/novacontrol/models/adaptive.py` — removed the duplicate activity
  reference in the local completion path (D9).
- `src/novacontrol/models/manager.py` — release the activity on a refused or
  failed load (D10).
- `src/novacontrol/memory/personal.py` — redirect relations to the canonical
  record during consolidation (D11).

**Tests**

- `tests/test_group2_complete_remediation.py` — five permanent regressions for
  D9, D10 and D11 (real manager/router, real SQLite knowledge service, plus the
  warm keep-alive idle-window check).
- `tests/test_web_api.py` — token-to-command binding regression (a token for one
  command is rejected for another and is not consumed by the mismatch).

**Documentation**

- `docs/GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md` (this report)
- `docs/GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md` — final counts and row evidence
- `docs/GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md` — supersession section
- `docs/GROUP2_ACCEPTANCE_AUDIT_2026-12-08.md` — final addendum
- `docs/GROUP2_DEFECT_REGISTER_2026-12-08.md` — D7–D11 entries and final count
- `docs/PHASE32_REPORT.md`, `docs/PHASE33_REPORT.md`, `docs/PHASE34_REPORT.md`
- `docs/STATUS.md` — Group 2 final status section

**Evidence**

- `tmp/group2_complete_remediation_2026-12-08/` — targeted, full, cross-phase,
  security, typing, API, diff and resource logs.

No other files were changed by this pass. Existing local modifications and
untracked files were preserved.

## 10. Known limitations

- 33.C cloud completion is **BLOCKED** (no authorization/key/provider).
- No live 4B/8B model load or live 8B NLU run: measured RAM is insufficient and
  forcing it was prohibited. Lifecycle is verified at the manager boundary with
  a deterministic runtime, not against Ollama.
- 32.V is **not applicable**: no external vector store exists; no
  unavailable-store behavior is claimed.
- At the time of this 2026-12-08 pass, the full repository suite was not run;
  180 Group 2 tests and 519 affected cross-phase tests passed, plus 11
  security/API tests. The 2026-12-09 pass ran the complete suite (§12).
- Phase 34 A–H and Phase 32 A–G were re-exercised by equivalent real-application
  tests, not by re-running the historical one-off scripts. Exact test mappings
  are recorded in the matrix.
- Cost/latency behavior for a live cloud/8B completion was not measured; local
  category-keyed observation tests and the 2,015.8 ms historical 8B evidence
  remain the available evidence.

## 11. Confirmations

- **No NovaMarket worktree was accessed, modified, tested or committed.**
- **No financial action, purchase, paid API call, cloud execution or external
  account mutation was performed.**
- **No commit, push, deploy or publish was made.**
- **No destructive Git operation was used.**
- **No Group 3 work was started.**

**Final verdict: SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE
PENDING.** All in-scope software defects found in this pass are fixed and
regressed; the only remaining row is 33.C, blocked on explicit external cloud
authorization. Group 2 is not claimed as FULLY CLOSED.

## 12. Full repository regression — 2026-12-09

This closes the limitation “full repository suite was not run”. The complete
collection (**7,127 tests in 191 files**) was exercised in eight non-overlapping
batches: **7,123 passed, 4 skipped (optional PySide6), 0 failed, 0 errors**.
The final combined Group 2/cross-phase/NovaForge run passed **407 tests + 105
subtests**; mypy was clean on **563 files** in default and win32 views; the API
reference was in sync; `py_compile` and `git diff --check` passed.

Two timing-sensitive failures were investigated and not hidden:

- NovaForge cancellation test: passed 5/5 alone, the whole file **33 passed + 9
  subtests**, and batch 2 rerun **891 passed + 1,262 subtests**. Classified as a
  load-sensitive pre-existing test race; no code change.
- Two NovaForge autonomy API tests: reproduced, measured cold OCR at **3.763 s**
  against a 3.0 s wait. The waits are now 15 s; assertions and production
  timeouts are unchanged. Batch 8 rerun **890 passed + 217 subtests**.

The 53-row result is unchanged: **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT
TESTED / 0 FAIL**. No new Group 2 product defect exists; **T-01** is test-only.
33.C remains BLOCKED on external authorization. Full report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md).
Evidence: `tmp/group2_final_regression_2026-12-09/`.

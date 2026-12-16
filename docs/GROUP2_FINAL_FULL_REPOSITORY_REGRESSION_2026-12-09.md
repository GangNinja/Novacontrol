# Group 2 — Final Full-Repository Regression Report

**Date:** 9 December 2026
**Scope:** NovaControl Phases 32–34, required Phase 27–31 integrations, and the complete safe repository test suite
**Repository:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`
**Baseline:** `main` @ `f62b8e2` (`f62b8e2b0ec0ab060801857b143dea7655ff0a57`)
**Final HEAD:** `f62b8e2` (no commit, push or deploy)
**Verdict:** **SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE PENDING**

## 1. Final result

The complete collected repository suite was exercised in eight non-overlapping
batches. The final batch runs have **no failures**:

| Result | Final |
|---|---:|
| Tests collected | **7,127** in 191 files |
| Passed | **7,123** |
| Skipped | **4** (optional PySide6 GUI tests) |
| Failed | **0** |
| Errors | **0** |
| Xfailed | **0** |

The four skips are
`tests/test_gui.py::{135,149,164,172}` with the declared reason
`PySide6 is an optional GUI extra`. They are not Group 2 tests and were not
forced.

The 53-row Group 2 result is unchanged:

| Status | Count |
|---|---:|
| PASS | **52** |
| PARTIAL | **0** |
| BLOCKED | **1** |
| NOT TESTED | **0** |
| FAIL | **0** |
| **Total** | **53** |

**Phase 32:** 16 PASS. **Phase 33:** 17 PASS + 33.C BLOCKED. **Phase 34:** 19
PASS. **Cross-phase scenarios:** 8 PASS. **33.C cloud completion** remains the
only blocked row because no cloud authorization, API key or paid provider is
available. **32.V** remains PASS as not applicable because no external vector
store is configured.

## 2. Baseline and method

The baseline was recorded before testing:

- branch `main`, HEAD `f62b8e2`, 162 worktree entries;
- Python 3.13.0, pytest 9.1.1;
- no listeners on ports 8000, 8001, 8027 or 8028;
- `ollama ps` empty, so no 4B/8B model was resident;
- all existing tracked and untracked changes preserved.

Collection used:

```bash
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest --collect-only -q
```

It found **7,127 tests in 191 files**, with no collection errors. The tests were
split into eight balanced batch files (`batch_1.txt` … `batch_8.txt`) and run
with:

```bash
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest $(tr -d '\r' < batch_N.txt) -q
```

Each batch contains whole test files. No test was deselected, deleted or
skipped to obtain a pass. After a failure, the test was reproduced alone before
the batch was rerun.

## 3. Batch results

| Batch | Final result | Time |
|---|---|---:|
| 1 | **891 passed + 46 subtests** | 408.41 s |
| 2 (rerun) | **891 passed + 1,262 subtests** | 214.49 s |
| 3 | **891 passed + 156 subtests** | 294.75 s |
| 4 | **891 passed + 497 subtests** | 467.53 s |
| 5 | **887 passed, 4 skipped + 1,729 subtests** | 259.43 s |
| 6 | **891 passed + 411 subtests** | 445.18 s |
| 7 | **891 passed + 449 subtests** | 175.70 s |
| 8 (rerun) | **890 passed + 217 subtests** | 440.54 s |
| **Total** | **7,123 passed, 4 skipped + 4,767 subtests** | |

Warnings are recorded in the raw logs. No warning was promoted to a failure.

## 4. Failures found and disposition

### 4.1 Batch 2 — NovaForge cancellation test

Initial run:
`tests/test_novaforge_policy.py::StageLoopTests::test_a_cancel_during_a_hung_decision_is_reported_as_cancelled`
failed with `'stopped' != 'canceled'`. The test allows the policy 0.05 s to
decide before it cancels.

Disposition:

- The test passed **5/5 times alone**.
- The complete `tests/test_novaforge_policy.py` file passed: **33 passed + 9
  subtests**.
- Batch 2 rerun passed: **891 passed + 1,262 subtests**, exit 0.

This is a pre-existing load-sensitive test race, not a Group 2 product defect.
No source or test change was needed.

### 4.2 Batch 8 — Two NovaForge autonomy API waits

Initial run:

- `test_an_approved_run_over_a_target_with_no_objective_ends_honestly`
- `test_the_trace_route_carries_every_phase_move`

Both failed with `condition was not reached in time` after the shared 3.0 s
wait. They reproduced alone.

A diagnostic run measured the reason: the first real OCR perception pass took
**3.763 s** on the fake frame (`read_state`), while the test waited only 3.0 s.
The production analysis ceiling is 25 s. The run was not stuck; it reached
`FAILED / dependency_failure` with the expected honest reason after the OCR
pass.

Fix:

- `tests/test_novaforge_autonomy.py`: the two waits on the run's `terminal`
  flag now use `timeout=15.0` with a comment naming the cold OCR cost.
- The assertions, the production timeout, the authorization gate and the
  expected failure outcome are unchanged.
- The two tests passed after the change: **2 passed** in 12.96 s.
- Batch 8 rerun passed: **890 passed + 217 subtests**, exit 0.

This is a test-timing correction, not a product defect and not a Group 2 row
change. It is recorded as **T-01** below.

## 5. Combined and static checks

| Check | Command scope | Result |
|---|---|---|
| Combined Group 2/cross-phase/NovaForge suite | Phase 32 API and memory, Phase 33 models, Phase 34 self-management, Group 2 remediation/IG-1/residual suites, NovaForge policy and autonomy, web API | **407 passed + 105 subtests**, exit 0 |
| Typing | `python -m mypy src` | **563 files, no issues**, exit 0 |
| Typing (Windows view) | `python -m mypy src --platform win32` | **563 files, no issues**, exit 0 |
| Compilation | `python -m py_compile` on changed source and test files | exit 0 |
| API reference | `python scripts/generate_api_reference.py --check` | in sync, exit 0 |
| Diff hygiene | `git diff --check` | clean, exit 0 (CRLF warnings only) |

The combined command took 261.11 s. It was run after all batch reruns.

## 6. Defects and changes

**No new Group 2 product defect was found.** The canonical product defect
register remains **D1–D11, all fixed**, with no open Critical or High defect.

**T-01 — test timing assumption (test-only, fixed).** The autonomy API tests
assumed a cold OCR pass would finish within 3.0 s; the measured pass was
3.763 s. The two terminal waits now allow 15 s. This does not weaken an
assertion: every terminal, outcome, reason and action-count check still runs.

One existing test file changed:

- `tests/test_novaforge_autonomy.py` — two wait limits only.

No production source file changed in this regression pass.

## 7. Requirement status and environmental limits

The full suite does not change the 52/0/1/0/0 result. In particular:

- **33.C — cloud completion remains BLOCKED.** No cloud authorization, API key
  or paid provider exists. No cloud call was attempted, and no gateway was
  bypassed.
- **No live 4B/8B load was forced.** Previous measurements remain the limit:
  4B needs 2.58 GB plus 512 MiB headroom and did not fit; 8B needs 5.15 GB plus
  512 MiB headroom and did not fit. This run disabled Ollama and loaded no
  model.
- **32.V remains PASS as not applicable.** No external vector store is
  configured, and none was invented.

## 8. Safety and repository confirmations

- No NovaMarket or nested worktree was accessed, modified or tested.
- No financial action, purchase, paid API call, cloud execution or external
  account mutation was performed.
- No authorization, approval, privacy, consent, resource, safety or security
  gate was weakened.
- No reset, clean, stash, revert, force-checkout, commit, push, deploy or
  publish was made.
- No Group 3 work was started.
- Existing changes, processes and runtime state were preserved. The unrelated
  Explore holdout process on port 8151 was left running and untouched.

## 9. Evidence

All evidence is under `tmp/group2_final_regression_2026-12-09/`:

- `baseline.txt`, `collection.log`, `test_files.txt`, `test_counts.txt`
- `batch_1.txt` … `batch_8.txt` and `batch_1.log` … `batch_8.log`
- `batch_2_rerun.log`, `batch_8_rerun.log`
- `novaforge_policy_rerun.log`
- `novaforge_autonomy_two_rerun.log`,
  `novaforge_autonomy_two_rerun_after_fix.log`
- `diagnose_autonomy.py`, `diagnose_autonomy_timed.log`
- `final_checks.log`, `static_checks.log`
- `skip_declarations.txt`, `external_surface_candidates.txt`

## 10. Limitations

- The suite was run in eight batches, not one process. Every collected test
  appears in exactly one batch, and each batch was rerun after its failures.
- Testing used the existing local environment with Ollama disabled. No live
  model, cloud provider, payment service or external account was exercised.
- 33.C cannot be closed without explicit external authorization and a permitted
  provider.
- The four PySide6 GUI tests remain skipped because the optional extra is not
  installed; this is an environment limitation, not a pass.

**Final verdict: SOFTWARE REMEDIATION COMPLETE — ENVIRONMENTAL ACCEPTANCE
PENDING.** Group 2 is not claimed as FULLY CLOSED while 33.C remains BLOCKED.

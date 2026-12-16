# Explore Coverage Calibration — 2026-12-08

## Problem

Coverage was a constant-like score. Q03 (EU AI Act timeline) returned **0.0** even when the answer named the entry into force. Q10 (next eclipse) returned **1.0** even when the answer omitted the path or the totality/partial distinction. A single number could not show which requested deliverable was missing.

## Change

`src/novacontrol/explore/coverage.py` now splits an imperative deliverable list into independent components.

- `_INSTRUCTION_LIST_RE` finds the requested list after verbs such as **identify**, **explain**, **list**, **distinguish**, and **include**.
- `_instruction_items` splits on commas, semicolons, and `and`, then trims leading verbs and articles.
- `_LIST_ITEM_SPLIT` and `_LIST_FINAL_AND` keep a final `and` item separate.
- Each component is matched on its own content terms. A date-only sentence cannot cover a path component.
- `apply_schedule_coverage` lets verified schedule rows cover schedule components (mission, vehicle, date, status) without pretending a prose sentence did.

Q03 now has **5 components**: entry into force, phased application dates, obligations, legal effective date, and practical compliance deadlines.

Q10 now has **5 components**: next eclipse, expected date, geographic path, observed regions, and totality/partial distinction.

## Results

| Question | Before | After | Why |
|---|---:|---:|---|
| Q03 EU AI Act | 0.0 | 0.2 isolated / 0.6 with page reads | Only entry into force was covered in the isolated run; page reads added phased dates and obligations. Missing components are named. |
| Q10 eclipse | 1.0 (false) | 1.0 (true) | Date, path, regions, and distinction are each present in the NASA source. |
| Q05 Kourou | 0.0 | 1.0 | Three schedule rows cover mission, vehicle, date, and status. |

The Q03 score is low because the evidence is incomplete, not because the scorer is broken. The answer says which parts are missing.

## Regression matrix

| Area | Test |
|---|---|
| Component splitting | `tests/test_explore_holdout_defect_closure.py` |
| Schedule coverage | `tests/test_explore_holdout_defect_closure.py` |
| Next-event filtering | `tests/test_explore_holdout_defect_closure.py`, `tests/test_explore_holdout_regressions.py` |
| Existing Explore behavior | `tests/test_explore.py`, `tests/test_explore_quality_phase2.py` |

Focused run: **169 passed, 35 subtests passed**. `mypy src/novacontrol/explore` clean on **20 source files**. `git diff --check` clean.

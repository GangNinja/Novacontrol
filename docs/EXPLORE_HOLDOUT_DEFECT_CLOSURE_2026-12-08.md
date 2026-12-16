# Explore Holdout Defect Closure — 2026-12-08

## Verdict

**PARTIAL.**

The four named defects are fixed and verified:

1. **Q05 Kourou launches** — three in-window events (Metop-SG B1 confirmed; IRIDE 1 and Galileo L15 tentative), coverage 1.0. Direct runs before the month-window fix: 2.752 s and 2.729 s; saved-response replay after the fix keeps three events and drops out-of-window PLATO.
2. **Q10 2027 eclipse** — 2 August 2027, path countries, regions, totality/partial distinction, coverage 1.0. Isolated 4.555 s; shared 4.118 s.
3. **Coverage calibration** — Q03 now reports 0.2 isolated / 0.6 with page reads and names the missing components; Q10 reports a true 1.0.
4. **Shared-process latency** — 36/36 shared queries under 5.0 s across three trials; median 3.857–3.926 s; max 4.593 s.

The benchmark is **not a clean 12/12 answer-quality pass**. Free search surfaces were intermittent during the final runs. Eleven of twelve isolated questions returned zero sources and abstained. That is an external availability limit, not a fabricated answer.

## Changed files

- `src/novacontrol/explore/coverage.py`
- `src/novacontrol/explore/synthesizer.py`
- `src/novacontrol/explore/evidence.py`
- `src/novacontrol/explore/explainer.py`
- `src/novacontrol/explore/temporal.py`
- `src/novacontrol/explore/page_reader.py`
- `src/novacontrol/explore/launch_schedule.py`
- `src/novacontrol/explore/wikipedia_fallback.py`
- `src/novacontrol/explore/nasa_eclipse.py` (new)
- `src/novacontrol/explore/service.py`
- `tests/test_explore_holdout_defect_closure.py` (new)
- `docs/EXPLORE_Q05_KOUROU_VERIFICATION_2026-12-08.md` (new)
- `docs/EXPLORE_Q10_ECLIPSE_EVIDENCE_AND_COVERAGE_2026-12-08.md` (new)
- `docs/EXPLORE_COVERAGE_CALIBRATION_2026-12-08.md` (new)
- `docs/EXPLORE_SHARED_PROCESS_LATENCY_2026-12-08.md` (new)
- `docs/EXPLORE_HOLDOUT_DEFECT_CLOSURE_2026-12-08.md` (new)

## Evidence

- `tmp/explore_holdout_defect_closure_2026-12-08/holdout_campaign_summary.json`
- `tmp/explore_holdout_defect_closure_2026-12-08/traces/`
- `tmp/explore_holdout_defect_closure_2026-12-08/final_shared/shared_summary.json`
- `tmp/explore_holdout_defect_closure_2026-12-08/final_shared2/shared_summary.json`
- `tmp/explore_holdout_defect_closure_2026-12-08/final_shared3/shared_summary.json`
- `tmp/explore_holdout_defect_closure_2026-12-08/q05_launch_library_response.json` (raw API response with the three in-window rows)
- `tmp/explore_independent_holdout_2026-12-08/` (baseline, unchanged)

## Checks

- `pytest tests/test_explore_holdout_defect_closure.py tests/test_explore_holdout_regressions.py tests/test_explore_quality_phase2.py tests/test_explore.py -q` → **169 passed, 35 subtests passed**.
- `mypy src/novacontrol/explore` → **clean, 20 source files**.
- `git diff --check` → **clean**.

## Boundaries

- No commit, push, deploy, or migration.
- No reset, clean, stash, or broad revert.
- No change to the 12 holdout questions, order, scoring, or expected evaluation.
- No change to NovaMarket, nested worktrees, Group 1/2, or unrelated subsystems.
- No claim that the 11 provider-outage questions were answered.
- No claim of two-source confirmation for Q05; it is one public catalogue.

## Remaining work

- Re-run the full isolated holdout when the free search surfaces are stable, to replace the provider-outage abstentions with real answers.
- Add a second independent launch-schedule source for Q05 if two-source confirmation is required.
- Keep the NASA fallback as the reliable eclipse path; the Wikipedia API is rate-limited.

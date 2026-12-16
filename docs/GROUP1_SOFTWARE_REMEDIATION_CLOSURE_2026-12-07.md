# Group 1 — software remediation closure

Date: 2026-12-07 (IST). Tree: `main` @ `f62b8e2`, uncommitted working tree
preserved (131 entries at audit time, including the concurrent Explore work).
Nothing was committed, pushed, deployed, reset, cleaned or stashed.

## Verdict

**Software remediation is complete. Full environmental acceptance is pending.**
Group 1 is **not fully closed**: `29 #16` is BLOCKED on physical hardware,
`29 #20` is an accepted limitation, and `29 #29` — derived from the rows above —
stays PARTIAL.

## Final matrix — 87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL of 90

| Phase | Total | PASS | PARTIAL | BLOCKED | FAIL | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 29 — Computer & device operator | 29 | 26 | 2 | 1 | 0 | PARTIAL (hardware/operator gated) |
| 30 — Persistent autonomy | 17 | 17 | 0 | 0 | 0 | PASS |
| 31 — Transfer learning & skills (Group 1 slice) | 44 | 44 | 0 | 0 | 0 | PASS |
| **Group 1** | **90** | **87** | **2** | **1** | **0** | **NOT FULLY CLOSED** |

Open rows, unchanged in kind:

| Row | Status | Why |
| --- | --- | --- |
| 29 #5 Focus, target verification, no wrong-app input | PASS | workflow-level identity binding, live success and safe refusals |
| 29 #12 Development/system workflows | PASS | real two-stage artifacts, duplicate refusal, recovery |
| 29 #16 Second physical display | BLOCKED | no second physical display is attached; a simulated or virtual display is not acceptance |
| 29 #20 Crash/unresponsive recovery under isolation | PARTIAL | limitation accepted by the operator (Windows Home: no Sandbox/vmconnect, TermService stopped, `fDenyTSConnections=1`) |
| 29 #29 Overall acceptance 1–15 | PARTIAL | derived from #16 and #20; not independently upgradeable |

## Defects resolved

**#5 — wrong-app input targeting.** Root cause: `/desktop/plan` planned
`open → type → press` without `expect_handle`/`expect_pid`; `_open_application`
returned no window identity and `_keyboard_shortcut` had no identity check, so
the only guard was "some foreground window has a title".

Implementation in `src/novacontrol/desktop/controller.py`:

- `_window_records()` — one coherent probe with name, pid, handle and title;
  pre-existing windows are excluded by handle, so a reused title is still new.
- `_open_application` returns `window_handle`/`window_pid`; `execute_workflow`
  binds that identity into every later `TYPE_TEXT`/`KEYBOARD_SHORTCUT`, and
  refuses with `targeting: "unverified"` when the launch produced none.
- `_type_text`/`_keyboard_shortcut` re-read the foreground immediately before
  dispatch; `_focus_identity` only ever targets the bound handle after
  `IsWindow` plus owning-pid verification (recycled handles refused), and never
  falls back to a title match.
- `TargetingError` carries expected/observed identity and zero input events.

Evidence: `docs/evidence/group1_operator_closure/targeting/` — one live success
(bound `[7734618, 29096]`, `identity_match true`, artifact `sum=15`) and four live
refusals (`foreground_not_target`, `input_events: 0`); tests
`tests/test_phase29_targeting_binding.py` (13).

**#12 — two-stage workflows.** The disposable `devws/` runner creates `sum=15`,
refuses a duplicate (exit 1, artifact and build-log md5 unchanged), and recovers
when stage 1 is rerun after a failed stage 2. Evidence:
`targeting/devws/` (`run1.out`, `run2.out`, `artifact.txt`) and
`tests/test_phase29_dev_workflow.py` (6). The live desktop chain produced the same
artifact in the #5 success run.

## Regression

Stable full suite (`docs/evidence/group1_operator_closure/regression/`):
**7,015 passed, 1 skipped, 0 failed, 4,761 subtests**, exit **0**, 3,246.96 s
(0:54:06), Python 3.13.0 / pytest 9.1.1, HEAD `f62b8e2`, served `ui_version`
`8e753ee0cb5c` before and after. That run supersedes the 2026-12-06 run.

The concurrent session edited `src/novacontrol/explore/*` and
`src/novacontrol/self_improvement/local_autocode.py` (and their tests) **after**
that run's collection window. Those are the only source areas that changed, so
only their focused suites were rerun rather than the full 54-minute suite:
`test_explore*.py`, `test_page_reading.py`, `test_synthesizer.py`,
`test_routing_explorer.py`, `test_local_autocode.py` — **238 passed, 146
subtests** on the current tree. The targeting/controller files were not modified
after the stable run (`controller.py` mtime 20:13 IST, before the 20:55 start).

## Environmental blockers and accepted limitations

- **#16** requires a physical second display for a two-monitor capture/input
  observation. No virtual or simulated display was used, and #16 is not claimed.
- **#20** stays PARTIAL with the operator's acceptance recorded in
  `system_recovery/AUTHORIZATION.md`; it is not reclassified as PASS.
- **#29** remains derived from the two rows above.

## Next milestone — Group 2 acceptance audit (Phases 32–34)

1. **Exact milestone:** Group 2 — independent acceptance audit of Phase 32
   (long-term memory/personal knowledge), Phase 33 (adaptive model & compute
   intelligence) and Phase 34 (trustworthy self-management/health recovery).
2. **Why next:** it is the next group in the repository's own sequence
   (`Group 1 (27–31) → Group 2 (32–34) → Group 3 (35–38) → Group 4 (39)`) and is
   explicitly not started. The canonical roadmaps are legacy (`ROADMAP.md` ends
   at Phase 20, `docs/PHASES.md` at 15), so the group sequence in
   `GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md` §G.3 is the dependency
   authority, not a new invented phase.
3. **Dependencies/prerequisites:** the strict group gate requires Group 1 to have
   no in-scope PARTIAL/BLOCKED/FAIL rows. #16 (BLOCKED), #20 (PARTIAL, accepted
   limitation) and the derived #29 (PARTIAL) therefore block the start until the
   operator either supplies the hardware and an isolation capability, or formally
   defers those rows in the gate. Until that decision exists, Group 2 must not
   start; nothing in this closure changes that rule.
4. **Existing implementation:** all three phases exist with their own reports —
   Phase 32 PASS, Phase 33 PASS after a twelve-defect audit, Phase 34 PASS after
   an acceptance audit — plus their tests, API routes, dashboards and evidence.
5. **Remaining work:** audit those claims against the code (as Group 1 did),
   re-run their focused and dependency suites, exercise the live paths they claim
   (knowledge acquisition/provenance, provider routing and local-only completion,
   health/incident/recovery allowlist), and record a requirement matrix with
   explicit limitations. No new feature work is implied.
6. **Acceptance criteria:** every Phase 32–34 requirement row resolved to
   PASS/PARTIAL/BLOCKED/FAIL with evidence; no unresolved software defect; focused
   suites and a stable full regression; live checks on this host; no invented
   roadmap history; all environmental limitations labelled.
7. **Risks/blockers:** the Group 1 hardware gate (#16) is the start blocker;
   Phase 33 cloud completion was never authorized for live testing; Phase 34's
   recovery surface is allowlisted and may not cover every failure mode; Phase 32
   has optional vector-store gaps. These are audit questions, not assumed defects.

## Evidence index

- `GROUP1_FINAL_DEFECT_REMEDIATION_REPORT.md`
- `GROUP1_FINAL_ACCEPTANCE_MATRIX.md` — Addendum 2026-12-07
- `evidence/group1_operator_closure/targeting/` (live JSON, summary, `devws/`)
- `evidence/group1_operator_closure/regression/pytest_stable_2026-12-07.*`
- `tests/test_phase29_targeting_binding.py`, `tests/test_phase29_dev_workflow.py`

**Group 1 software remediation complete; full environmental acceptance pending.**

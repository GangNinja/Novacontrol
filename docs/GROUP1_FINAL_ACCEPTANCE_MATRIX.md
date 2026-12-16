# Group 1 — Acceptance Matrix (interim snapshot, 2026-11-28 later pass)

Repository `main` @ `dc01bca`. Row definitions are the authoritative ones in
`GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md` §F.1–§F.5; this file reproduces
their statuses with the later deltas from §O.11–§O.14. **No row is marked PASS
without evidence named below it.**

## Counts

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | NOT TESTED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 22 | 3 | 0 | 4 | 0 | **PARTIAL** |
| 30 — Persistent autonomy | 17 | 13 | 4 | 0 | 0 | 0 | **PARTIAL** |
| 31 — Transfer learning & skills | 18 | 17 | 1 | 0 | 0 | 0 | **PARTIAL** |
| **Group 1** | **90** | **78** | **8** | **0** | **4** | **0** | **NOT CLOSED** |

Notes on the counts, so the arithmetic is auditable:

* Phase 29's row 29 is a summary row ("overall acceptance 1–15") and is counted as
  PARTIAL because rows 2, 12, 16, 20, 21 and 27 are open.
* Phase 31's rows 6 and 13 are recorded PASS **within their documented scope**:
  same-OS cross-application and live browser transfer verified, `ComputerOperator`
  as a step kind resolved as a product decision (interpretation A). Cross-OS transfer
  is **unsupported by design** — a scope statement, not a passing test.
* No row moved to PASS in this sprint; three real gaps inside open rows were closed
  (see the remediation report §C).

## Open rows, with the exact missing dependency

### Phase 29

| # | Requirement | Status | Missing |
| --- | --- | --- | --- |
| 2 | Multiple resolutions and scaling | BLOCKED | a live resolution/scaling change on the operator's display |
| 12 | Development/system workflows | PARTIAL | a live editor/toolchain workflow (would drive the user's editor) |
| 16 | Multiple monitors | BLOCKED | a second physical display |
| 20 | Recovery: unresponsive app / forced crash | PARTIAL | arbitrary-application half needs the isolated session |
| 21 | Recovery: resolution change, OS sleep, restart | BLOCKED | an OS sleep/resume cycle plus a resolution change |
| 27 | Long-running stability | BLOCKED | an hour-scale unattended soak |
| 29 | Overall acceptance 1–15 | PARTIAL | the rows above |

### Phase 30

| # | Requirement | Status | Missing |
| --- | --- | --- | --- |
| 3 | Survive app and system restarts | PARTIAL | an authorized **OS reboot** (application restart and unclean exit are verified) |
| 11 | Phase 27 learning integration | PARTIAL | learning adjusts schedules (today it is surfaced as evidence only) |
| 12 | Phase 28 collaboration integration | PARTIAL | an objective that invokes a live agent pipeline |
| 15 | Real workflows show persistent autonomy | PARTIAL | OS reboot + multi-hour soak |

### Phase 31

| # | Requirement | Status | Missing |
| --- | --- | --- | --- |
| 11 | Phase 27 continual-learning integration | PARTIAL | auto-deprecate / auto-adapt from learning (today it informs selection) |

## Evidence index for the PASS rows

| Group | Evidence |
| --- | --- |
| Phase 27 (11) | `tests/test_continual_learning.py` — 11 criteria, evaluator → HTTP surface; 111 tests with Phase 28 in this sprint |
| Phase 28 (15) | `tests/test_multi_agent_collaboration.py`; delegation, timeout, crash, duplicate, conflict, cancellation, unauthorized-request paths |
| Phase 29 (22 PASS rows) | `tests/test_phase29_computer.py`, `tests/test_desktop.py`, `tests/test_desktop_input.py`, `tests/test_df6_dispatch_ledger.py`; live UIA milestone 23/23 in `docs/evidence/df6_uia_live_20261128/` (digests `015db0bc…`, `e67e3e9f…`, `301152…`) |
| Phase 30 (13 PASS rows) | `tests/test_phase30_operations.py`; scenarios A–G in `tmp/phase30/`; app restart and unclean-exit recovery |
| Phase 31 (17 PASS rows) | `tests/test_phase31_skills.py`; live transfer A–D/F; cross-OS refusal verified |

## This sprint's added evidence

| Artifact | What it proves |
| --- | --- |
| `SessionBlocker(code="no_session_credentials")` + 4 tests | the credential dependency is reported distinctly, the profile stays BLOCKED, no secret is read |
| `DesktopActionType.UIA_*` + `_uia_action` + `UiaContainmentError` + 5 tests | the live-verified transport is requestable by any `DesktopAction` producer, refusals never fall back |
| `UIA_CALL_TIMEOUT_SECONDS` + `UiaRefusal.TIMED_OUT` + 1 test | a hung provider returns a refusal instead of hanging the caller |

## Addendum 2026-11-28 — element discovery (no row status changes)

Element discovery is implemented and live-verified
([DF6_UIA_ELEMENT_DISCOVERY_REPORT.md](DF6_UIA_ELEMENT_DISCOVERY_REPORT.md)).
It does **not** move any row in the counts above: the gap was internal to DF-6,
and Phase 29's open rows still need hardware, an operator decision or the
isolated session. The counts therefore remain **78 PASS / 8 PARTIAL / 4 BLOCKED of
90**, Group 1 **NOT CLOSED**.

Verified in this pass: 26 discovery tests / 4 subtests; 240 DF-6 + Phase 29 +
desktop tests / 57 subtests; 199 Phase 27/28/30/31 tests; `ruff` clean on the new
and changed discovery files (pre-existing findings in `actions.py` and
`controller.py` are unchanged: 57 = 57 and 61 = 61 against `git show HEAD:`
copies); both `mypy` views clean over 555 files; API reference in sync (no route
added).

## Addendum 2026-12-01 - closure pass: two software defects and the type gate

No row status changed (the open rows are environmental or decision-gated), but three
software items that were recorded as limitations are now closed:

* **Companion face after a refused discovery** (recorded in the DF-6 truthfulness
  evidence) - a plan's `waiting` activity now closes when the same command is executed:
  `runStart` supersedes a non-terminal LOCAL activity of its own family by scanning the
  activities rather than `localRuns` (the plan's entry left that map when its result was
  reported). Verified in the browser: face `success` -> `idle`, zero open activities.
* **`/command/execute` dropping an approved plan** - it dispatched by brain intent and
  could answer `not_an_action` (200) for a command `/desktop/plan` had planned and
  tokened (`find automation id btnApply`). `execute_command` now dispatches on the
  token's own plan family first (`_approval_family`, non-consuming, same 403 wording).
* **CI type gate** - `join_sentences_with` had an untyped parameter, so strict mypy
  failed; annotated. `mypy src` and `mypy src --platform win32` are clean (557 files).

Evidence: `evidence/group1_closure_20261201/`.

### Same pass - two more software findings (2026-12-01)

Running the full suite (rather than only the Group 1 files) surfaced two more defects,
both fixed:

* `tests/test_event_correlation.py` still called `releaseActivitySlot`, deleted when the
  DF-6 remediation replaced it with `finishActivitySlot` + the finished-run set, so the
  Node driver threw before asserting anything. The driver now uses the current API; the
  assertions are unchanged and additionally cover "a finished run's own late frames are
  dropped".
* Three focus-ring contract failures: `:focus-visible` sat inside the
  `.nova-float-close:hover` selector group without declaring an outline; a
  `.companion-face:focus-visible` rule existed for a class no markup carries (and the
  same dead class suppressed `outline`); and classless interactive elements (bare
  inputs, a `<summary>`) had no ring in a keyboard walk. Fixed by splitting the hover
  group, adding one element-level `input/select/textarea/summary:focus-visible` fallback
  (class rules stay more specific), and removing the dead companion rule and its
  `outline: none` with a comment to restore both with the markup.
# Addendum 2026-12-04 — operator-approved autonomy policies, implemented

The operator chose **AUTOMATIC** operation for all three Group 1 autonomy
decisions (Phase 30 rows 11 and 12, Phase 31 row 11). This section supersedes the
row statuses in the "Open rows" tables above for exactly those three rows; every
other row keeps the status recorded there.

## Status counts after this pass

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 22 | 3 | 0 | 4 | **PARTIAL** (hardware/operator gated) |
| 30 — Persistent autonomy | 17 | 15 | 2 | 0 | 0 | **PARTIAL** (reboot + soak) |
| 31 — Transfer learning & skills | 18 | 18 | 0 | 0 | 0 | **PASS** |
| **Group 1** | **90** | **81** | **5** | **0** | **4** | **NOT CLOSED** |

Open rows now: Phase 29 #2 (resolution/DPI), #12 (editor workflow), #16 (second
display), #20 (isolated session), #21 (sleep/resume), #27 (hour-scale soak), #29
(summary of 1–15); Phase 30 #3 (authorized OS reboot), #15 (reboot + multi-hour
soak). All nine are hardware, OS-authorization or operator-environment items —
see `GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md` §12.

## The three policies

| Policy | Decision | Implemented in | Tests |
| --- | --- | --- | --- |
| **A** — automatic schedule adaptation | learning may retune a recurring automation's interval from run evidence | `automation/engine.py` (`adapt_schedule`, `rollback_schedule`, `_back_off`), `automation/models.py` (`schedule_history`), `core/events.py` (`automation.schedule_adapted`) | `tests/test_group1_autonomy_policies.py::PolicyAScheduleAdaptationTests` |
| **B** — automatic live agent pipeline | an objective task whose `agent` is `pipeline:<goal>` launches the Phase 28 collaboration engine | `operations/service.py` (`PipelineExecutor`, `PIPELINE_AGENT_PREFIX`, executor selection), `application.py` (`_run_operation_pipeline`) | `PolicyBLivePipelineTests` |
| **C** — automatic skill adaptation/deprecation | learning may deprecate a failing version or adapt a validated skill that keeps failing to transfer | `skills/service.py` (`autonomy_review`, `restore_autonomy_action`, evidence thresholds) | `PolicyCSkillCurationTests` |

What the implementation guarantees, per the operator's requirements:

* **Recorded.** Policy A writes `schedule_history` (previous seconds, new seconds,
  reason, evidence, actor, timestamp) and publishes
  `automation.schedule_adapted`; Policy C writes `autonomy_actions` (action,
  skill, version, lifecycle, previous lifecycle, reason, evidence, actor, time).
  Policy B's lifecycle is the objective task's own state plus the stored
  collaboration task, and the collaboration engine's own event stream.
* **Reversible.** `rollback_schedule(automation_id[, change_id])` restores the
  replaced interval and records the rollback; `restore_autonomy_action(skill_id,
  version)` puts back the lifecycle the deprecation recorded (versions are never
  deleted) and the catalog's existing `rollback` still governs validated-version
  rollback.
* **Bounded.** Policy A clamps every interval to `[1s, 6h]`, refuses a calendar
  schedule, refuses a second change inside a 60-second cooldown, and keeps 20
  history entries; Policy C needs ≥4 decided trials / ≥3 failures / success rate
  < 0.5 to deprecate, ≥2 transfer failures into ONE environment to adapt, and
  performs at most 3 actions per review.
* **No safety bypass.** Policy B passes the task's own approval state into the
  engine (`authorize=task.approved`); a task that was never approved is refused
  there and the objective records a FAILED attempt, never a completion. The
  objective's permission layer, the sensitivity rule and the state machine are
  unchanged and still run first. Policy C cannot grant a permission scope, and
  adapts only into a new version that must be validated on its own evidence
  before it can execute.

## Evidence

`docs/evidence/group1_final_20261204/autonomy_policies.txt` —
`tests/test_group1_autonomy_policies.py` (17 tests) plus the three owning suites:
**155 passed, 10 subtests, 0 failed**.

# Addendum 2026-12-05 — operator-closure pass: Phase 29 #27 PASS

This pass ran the missing hour-scale soak and did the non-disruptive environment checks.
It changed no product code and no test. Only one row moves.

| Row | Was | Now | Evidence |
| --- | --- | --- | --- |
| Phase 29 #27 Long-running stability | BLOCKED | **PASS** | 65.1 min continuous soak (3,908.4 s, 389 samples): RSS 227.4 → 225.9 MB, threads 35 → 35 (max 38 during SSE), operations ticks 5,947 → 6,197, activity entries bounded at 7, four `/ask` turns 200 (0.93–1.20 s), 5 induced errors recovered, 3 explained transient non-200s. `evidence/group1_operator_closure/soak_run2/` |

Rows #12 (PARTIAL), #20 (PARTIAL) and the derived #29 (PARTIAL) keep their statuses: a
disposable development workflow was planned and executed but produced no file effect in
this machine's terminal host, and the isolated second logon session does not exist on
this Windows Home host. #2, #16, #21, Phase 30 #3 and #15 are untouched — no display was
attached, no resolution changed, no sleep or reboot induced, no second session created.

## Status counts after this pass

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 23 | 3 | 0 | 3 | **PARTIAL** (hardware/operator gated) |
| 30 — Persistent autonomy | 17 | 15 | 2 | 0 | 0 | **PARTIAL** (reboot gated) |
| 31 — Transfer learning & skills | 18 | 18 | 0 | 0 | 0 | **PASS** |
| **Group 1** | **90** | **82** | **5** | **0** | **3** | **NOT CLOSED** |

Open rows (8): Phase 29 #2 (BLOCKED), #12 (PARTIAL), #16 (BLOCKED), #20 (PARTIAL), #21
(BLOCKED), #29 (PARTIAL, derived); Phase 30 #3 (PARTIAL), #15 (PARTIAL). Per-row detail and
the exact operator action for each: `evidence/group1_operator_closure/nine_row_reconciliation.md`
and `operator_procedures.md`.

# Addendum 2026-12-05b — display test closes #2; live run finds a targeting defect in #5

Operator authorized (in chat, this session): both display modes, real keyboard input with
focus verification, and the extra 1920×1200 click pass. Nothing was committed.

| Row | Was | Now | Evidence / reason |
| --- | --- | --- | --- |
| Phase 29 #2 Multiple resolutions and scaling | BLOCKED | **PASS** | 2880×1800@120 (200 %) → 2560×1600@120 (200 %, logical 1280×800) → 1920×1200@120 (**150 %**, DPR 1.5) → restored. No page overflow in any state, companion stayed in region, window rect in bounds, one in-page click at 150 % switched panels correctly, UI state survived the round trip, restoration verified by read-back and screenshot. `evidence/group1_operator_closure/resolution/` |
| Phase 29 #5 Focus, target verification, no wrong-app input | PASS | **PARTIAL** | The `/desktop/plan` + `/desktop/execute` path opened PowerShell and then pasted 35 characters and Enter into the operator's Brave window, reporting `focused_window` truthy and `aborted: false` with `expected_identity: null`. The identity guard works only when `expect_handle`/`expect_pid` are supplied, and that path never supplies them. `evidence/group1_operator_closure/dev_workflow/FINDING.md`, `stage1_ps.json` |
| Phase 29 #12 Development/system workflows | PARTIAL | PARTIAL | Two terminal targets tried; no command reached a shell and no file effect occurred. Root cause and fix proposal in `dev_workflow/FINDING.md`. The disposable project (`build.py`, `stage1.cmd`, `stage2.cmd`) and expected results are ready for the owner's fix |

Rows #16 (no second display), #20 (isolation unavailable), #21 (sleep/resume), Phase 30
#3 and #15 (reboot) are unchanged: no display was attached, no account provisioned, no
sleep induced, no reboot performed.

## Status counts after this pass

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 23 | 4 | 0 | 2 | **PARTIAL** |
| 30 — Persistent autonomy | 17 | 15 | 2 | 0 | 0 | **PARTIAL** (reboot gated) |
| 31 — Transfer learning & skills | 18 | 18 | 0 | 0 | 0 | **PASS** |
| **Group 1** | **90** | **82** | **6** | **0** | **2** | **NOT CLOSED** |

Open rows (8): 29 #5 (PARTIAL, targeting defect), #12 (PARTIAL), #16 (BLOCKED), #20
(PARTIAL), #21 (BLOCKED), #29 (PARTIAL, derived); 30 #3 (PARTIAL), #15 (PARTIAL).
Totals check: 11+15+29+17+18 = 90; 82+6+2 = 90; per row 23+4+2 = 29.

# Addendum 2026-12-06 — sleep/resume closes #21; controlled restart closes #30 #3

Operator authorized in chat: one controlled sleep/resume cycle (retried with the correct API),
one real restart followed by a 2-hour soak, and "accept the limitation" for #20. Nothing was
committed; no account, RDP, firewall or security setting was changed.

| Row | Was | Now | Evidence / reason |
| --- | --- | --- | --- |
| Phase 29 #21 Sleep/resume | BLOCKED | **PASS** | `SetSuspendState(false,false,false)` by P/Invoke returned **True** at 18:39:19 IST after a real suspend (Kernel-Power **42** 18:38:52, **107** 18:38:54); service polling gap **27 s**, first response 317 ms then baseline; 1 252/1 255 data files byte-identical, 3 rewritten by ticks, none missing; ticks 1 732 → 1 738; objectives/tasks unchanged (no duplicate work). Wake was spontaneous (wake source count 0); the fallback wake timer was not needed. `system_recovery/SLEEP_RESUME_2026-12-06.md`, `pre_sleep2.json`, `monitor2.jsonl` |
| Phase 30 #3 System restart | PARTIAL | **PASS** | Controlled restart: Event **1074** (shutdown.exe) at 18:41:53, boot 18:44:21. Persistence probe objective `e7f49c08…` and its deferred task `6fb7eedc…` were both present and active after the restart; ticks 1 741 → 1 756; 1 251/1 255 data files byte-identical, 4 tick-driven rewrites, none missing or new. `system_recovery/pre_restart_clean.json`, `post_restart_clean.json` |
| Phase 29 #20 Crash/unresponsive recovery under isolation | PARTIAL | PARTIAL (limitation accepted) | The operator accepted the limitation: this host (Windows Home, build 26300) has no Sandbox, no `vmconnect`, TermService stopped and `fDenyTSConnections=1`; no account was provisioned. The verified portions (unresponsive-app detection, crash-after-planning abort) stay; the isolated mid-action crash is out of scope here and the row is **not** reclassified. `AUTHORIZATION.md` |

## Incident — 2026-12-05 hard reset (not evidence for any row)

At 19:06:58 IST the machine hard-reset (Kernel-Power **41**, **6008**; no kernel dump, no 1074).
It happened 36 s after a `rundll32 …SetSuspendState` call that returned instantly and suspended
nothing (rundll32 passes string arguments). One active objective was lost from
`data/operations.json` (store writes atomically, so the empty state was written after boot;
boot-time load failure under OneDrive is the leading, unproven hypothesis). The event is recorded
as an incident, not as a graceful-restart pass: `system_recovery/post_restart_state.json`.

## Status counts after this pass

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 24 | 4 | 0 | 1 | **PARTIAL** |
| 30 — Persistent autonomy | 17 | 16 | 1 | 0 | 0 | **PARTIAL** (soak running) |
| 31 — Transfer learning & skills | 18 | 18 | 0 | 0 | 0 | **PASS** |
| **Group 1** | **90** | **84** | **5** | **0** | **1** | **NOT CLOSED** |

Open rows (6): 29 #5 (PARTIAL, targeting defect), #12 (PARTIAL), #16 (BLOCKED, no second
display), #20 (PARTIAL, limitation accepted), #29 (PARTIAL, derived); 30 #15 (PARTIAL, 2 h soak
running — closes on completion with `soak2h/` evidence).
Totals check: 11+15+29+17+18 = 90; 84+5+1 = 90; per row 24+4+1 = 29.

# Addendum 2026-12-06b — 2-hour soak closes Phase 30 #15

| Row | Was | Now | Evidence / reason |
| --- | --- | --- | --- |
| Phase 30 #15 Multi-hour soak | PARTIAL | **PASS** | 7,260 s requested, **7,258.6 s observed** (7,268.6 s wall) from a cold boot, 726 samples at 10 s. **0 HTTP failures** across /status, /activity, /system/health, /system/telemetry. RSS 215.6 → 215.6 MB (max 218.1, min 208.1) — flat, no leak; threads 24 → 26 (max 30) — no runaway. Ticks advanced 1,760 → 2,235; task count steady at 40. p50/p95 latency 94.5/262 ms (/status). Nine induced transient probes (bad payload 403, unknown route 404) each recovered in 37–92 ms; eleven SSE session probes all 200 with threads returning to baseline. One 16.1 s sampling gap at t=2,430 s (host load; the service answered before and after). `soak2h/soak_samples.jsonl`, `soak2h/soak_summary.json` |

## Status counts after this pass

| Phase | Requirements | PASS | PARTIAL | FAIL | BLOCKED | Final status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 27 — Continual learning | 11 | 11 | 0 | 0 | 0 | **PASS** |
| 28 — Multi-agent collaboration | 15 | 15 | 0 | 0 | 0 | **PASS** |
| 29 — Computer & device operator | 29 | 24 | 4 | 0 | 1 | **PARTIAL** |
| 30 — Persistent autonomy | 17 | 17 | 0 | 0 | 0 | **PASS** |
| 31 — Transfer learning & skills | 18 | 18 | 0 | 0 | 0 | **PASS** |
| **Group 1** | **90** | **85** | **4** | **0** | **1** | **NOT CLOSED** |

Open rows (5): 29 #5 (PARTIAL, targeting defect), #12 (PARTIAL), #16 (BLOCKED, one display),
#20 (PARTIAL, limitation accepted), #29 (PARTIAL, derived).
Totals check: 11+15+29+17+18 = 90; 85+4+1 = 90; per row 24+4+1 = 29.

# Addendum 2026-12-06c — full-suite regression is current and green

Not a requirement row; this is the closure gate the matrix requires before a verdict.

`NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest -q` on commit `f62b8e2` (120 uncommitted
entries incl. the other session's work): **6,951 passed, 1 skipped, 0 failed, 4,761 subtests
passed**, exit **0**, 3,125.33 s. Full output and exit code:
`evidence/group1_operator_closure/regression/`.

Caveat recorded with it: the served `ui_version` changed mid-run (`153b7ffae2d3` →
`8e753ee0cb5c`) because the other session edited static UI files; re-run before final
sign-off once that work settles.

Counts are unchanged by this pass: **85 PASS / 4 PARTIAL / 1 BLOCKED / 0 FAIL of 90 — NOT
CLOSED** (open: 29 #5, #12, #16, #20, #29).

# Addendum 2026-12-07 — #5 and #12 close; software defects resolved

| Row | Was | Now | Evidence |
| --- | --- | --- | --- |
| 29 #5 Focus, target verification, no wrong-app input | PARTIAL | **PASS** | Plan/execute actions now bind `expect_handle`/`expect_pid` from the launched window (`_window_records` + `execute_workflow`); live run pasted into the Git CMD window it opened (`identity_match true`, `bound_identity [7734618, 29096]`) and created `sum=15`; four live mismatches refused with `input_events: 0` / `foreground_not_target`. `tests/test_phase29_targeting_binding.py` (13). `evidence/group1_operator_closure/targeting/` |
| 29 #12 Development/system workflows | PARTIAL | **PASS** | Two-stage runner (`stage1`/`stage2`/`run12.cmd`) created `sum=15`, refused a duplicate (exit 1, artifact md5 unchanged), failed then recovered when stage 1 re-ran; product `_execute_script` tests cover creation, modification, recovery and duplicate refusal. `tests/test_phase29_dev_workflow.py` (6). Live chain run above |
| 29 #16 Second display | BLOCKED | BLOCKED | no second physical display; not claimed |
| 29 #20 Crash/unresponsive recovery under isolation | PARTIAL | PARTIAL | operator accepted the limitation; unchanged |
| 29 #29 Overall acceptance 1–15 | PARTIAL | PARTIAL | derived: #16 blocked, #20 partial |

| Phase | Total | PASS | PARTIAL | BLOCKED | FAIL | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 29 — Computer & device operator | 29 | 26 | 2 | 1 | 0 | **PARTIAL** (hardware/operator gated) |
| 30 — Persistent autonomy | 17 | 17 | 0 | 0 | 0 | **PASS** |
| 31 — (Group 1 slice) | 44 | 44 | 0 | 0 | 0 | **PASS** |

Totals: **87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL of 90 — NOT CLOSED**
(remaining: 29 #16 hardware, #20 accepted limitation, #29 derived).

Full regression on the stable tree is recorded in
`GROUP1_FINAL_DEFECT_REMEDIATION_REPORT.md` §6.

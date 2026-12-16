# Group 1 — Remaining blockers and exact operator actions

Everything below needs something this process must not do for itself: hardware, an
operator credential, elevation, an unattended window, or a product decision. Each item
names the exact action, the evidence to return, and what it would change.

Status: Group 1 **NOT CLOSED**; 5 rows PARTIAL, 4 BLOCKED (see
[GROUP1_FINAL_ACCEPTANCE_MATRIX.md](GROUP1_FINAL_ACCEPTANCE_MATRIX.md)).

---

## 1. Isolated session transport (blocks Phase 29 row 20's arbitrary-application half)

**Why it cannot be done here:** the host is Windows 11 **Home** (`CoreSingleLanguage`),
build 26300.9974. Microsoft does not support Windows Sandbox or the Hyper-V role on Home,
and both are absent (`WindowsSandbox.exe` and `vmconnect.exe` missing, `vmcompute`
stopped). The only supported mechanism left is a **second interactive logon session**,
which needs an identity this process does not hold plus elevation to create a process in
that session.

**Exact operator action (choose one):**

* **(a) Provision a dedicated local account for automation.** Create a standard (non-admin)
  user, permitted "log on locally"; confirm the machine may hold a second interactive
  session. Then place the credential in your own secret store — *not* in the repo, a
  chat, or an `.env` file — and tell the session only that it exists and where the
  loader should read it from.
* **(b) Provide a pre-provisioned logon token** through your own service identity.
* **(c) Accept the platform limitation** as a documented scope decision for this host
  (this is the current outcome B, and it is what keeps row 20 PARTIAL).

**Then the implementation work is** (not started, deliberately): `SessionTransport`
using `LogonUser` + `CreateProcessAsUser`, verify `TokenSessionId` /
`ProcessIdToSessionId` ≠ 1, drive input over a channel inside that session (the RDP
input channel is the documented one), read the verification capture from the same
session, log the session off at teardown — against the nine requirements in
`DF6_SESSION_TRANSPORT_READINESS.md` §2 and the host-ledger run in §2.9.

**What it would change:** Phase 29 row 20 (PARTIAL → PASS), DF-6's remaining gap.

## 2. Second physical display — Phase 29 row 16

**Action:** connect a second monitor, then run the monitoring scenario twice (one display,
two displays) and confirm window placement, capture bounds, OCR coordinates and
coordinate-addressed clicks stay correct per display.

## 3. Live resolution / scaling change — Phase 29 rows 2 and 21

**Action:** authorize a change of resolution and DPI scaling (for example 1920×1080 @ 100%
→ 2560×1440 @ 150%) while a session is open, then confirm capture, OCR and click
coordinates remain consistent with the new scale, and that the change is detected rather
than silently mis-addressed.

## 4. OS sleep / resume — Phase 29 row 21

**Action:** authorize a sleep/resume cycle (or hibernate) with a live task in flight, and
confirm the task resumes or fails honestly (no duplicate side effects) after wake.

## 5. Multi-hour unattended soak — Phase 29 row 27, Phase 30 row 15

**Action:** authorize an unattended window (hours) on the machine. The plan is already
specified in `GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md` DF-4: only
non-destructive objectives, watchdog plus the emergency-stop path, no sensitive data on
screen, bounded task count, RSS/thread/handle/latency sampling, no-duplicate check at the
end.

Existing evidence is a **bounded** soak only: 30 live observations / 83.37 s, 0 failures,
flat RSS (`tmp/phase29/soak_evidence.json`). It is not hour-scale evidence and must not be
presented as such.

**Acceptance:** flat memory/handles within a stated band, zero failures, zero duplicate
executions, clean shutdown, no stray processes or held input — criteria fixed **before**
the run.

## 6. Authorized OS reboot — Phase 30 row 3 (and row 15)

**Action:** authorize a reboot with a persisted objective mid-flight. The procedure is in
`PHASE30_REPORT.md` and the readiness plan: record objective/task state, active
operations, audit sequence and DB integrity before; after reboot verify persistence,
correct resumption, **no duplicate execution**, no lost audit events, no unauthorized
resumed operation, and resource cleanup.

Application-restart and unclean-exit recovery are already verified — this is specifically
the OS-level cycle.

## 7. Development-environment workflow — Phase 29 row 12

**Action:** authorize driving an editor/toolchain (for example: open a project, edit a
line, save, run the tests) so the "development/system workflow" row has live evidence.
This touches your own editor, so it is your call.

## 8. Natural-language / UI selection of a UIA control — Phase 29, DF-6 software gap

> **Resolved (2026-11-29, later pass).** Both producers now exist:
> [DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md](DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md)
> (agentcore planner) and
> [DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md)
> (JARVIS parser, panel rendering, and stored plans that survive persistence and
> reload). No operator action is involved. Two software limitations remain, recorded
> rather than blocking: the discovery renderer was not driven in a real browser, and the
> JARVIS inspection is scoped to the window observed as focused at execution (a
> plan-supplied window name is not implemented). Skill steps still cannot emit a
> `DesktopAction`.

> **Resolved (2026-11-28, later pass — software half).** The discovery capability
> now exists: see [DF6_UIA_ELEMENT_DISCOVERY_REPORT.md](DF6_UIA_ELEMENT_DISCOVERY_REPORT.md).
> The remaining piece in this section is still the *translation* of a sentence
> into the typed request (`UiaDiscoveryRequest`), which belongs to the
> interpreter/planner, plus COM `control_type` name mapping. No operator action
> is needed for either.

Not an operator item, and not a blocker for the closed rows: any `DesktopAction`
producer can now request `UIA_*`, but nothing yet translates "toggle the checkbox in
the export dialog" into an automation element. The missing piece is read-only **element
discovery** (enumerate a window's controls with their names, ids, control types and
patterns), followed by a resolver from spoken names to a single element. Both are
pure software work; no credentials or hardware are needed.

## 9. Phase 31 row 11 and Phase 30 rows 11–12 — product decisions

* Phase 31 #11: should learning be allowed to **auto-deprecate or auto-adapt** skills
  (today it only informs selection)? Safety-relevant; needs an explicit decision.
* Phase 30 #11/#12: should an objective schedule adjust itself from learning, and should
  it invoke live multi-agent pipelines? Both add autonomy; each needs approval policy
  first.

These are scope decisions, not defects to be silently implemented.

---

## What is not blocked

Everything else in Phases 27–31 is implemented and verified as recorded in the matrix.
The three fixes in this sprint (credential blocker, UIA action-layer door, UIA call
timeout) are complete and pinned by tests; they need no operator action.

---

## 10. JARVIS discovery browser verification — gap closed (2026-11-29)

The "renderer not opened in a browser" item is resolved; no operator action was
needed for it.

Date: 2026-11-29 (later pass, same working tree; nothing committed or pushed).

Environment: the real app served on `127.0.0.1:8001` through
`tmp/campaign1/jarvis_browser_app.py` (system Python 3.13, comtypes 1.4.8, `data_dir`
redirected into `tmp/`, auth enabled so the page unlocked itself with the short-lived
loopback session cookie). The browser was the Freebuff Local Chromium panel. No
production module, route, approval rule or UIA transport was modified for this pass;
the only fixture change is an `-OmitInclude` switch on the disposable
`tmp/group1/uia_probe_app.ps1`.

| Scenario | Request sent from the panel | What the browser showed |
| --- | --- | --- |
| A unique match | `Find the Include subfolders checkbox in the Export dialog.` | "Control Discovery — inspection only" card (Name / Control type / Dialog context / No input) → Approve And Run → `Discovery Result` with **Unique Match**, "Resolved 'Include subfolders' (CheckBox). Nothing was activated.", `1 matching control(s); 9 inspected`, chosen `chkInclude` / 50002, `binding_source: observed_foreground`, `bound_identity [3212740, 20796]`, `keyboard_events 0` |
| B no match | the same sentence, against the probe variant with `chkInclude` absent | inspection card → **No Match**, "No control in the bound window matches the description.", `0 matching control(s); 8 inspected`, `candidates: []`, `chosen: null`, no first-match fallback |
| C ambiguous | `find automation id btnDuplicate` (two controls share the id) | **Ambiguous**, "2 controls match equally well ('Duplicate A', 'Duplicate B'); a caller must choose one. Nothing was selected.", both candidates listed, `chosen: null` |
| D approval/security | live HTTP against the same server, loopback session cookie | 11/11: replay 403, token bound to its command 403 (the other command never ran), still valid for its own command 200, missing token 403, unknown token 403, plan carries no window identity |

In every scenario the executed result card said "Read-only: no keyboard, mouse or pattern
action was performed", never "Action completed successfully", and both probes' own
counters stayed `0 keys / 0 mouse / 0 clicks` with zero `keydown`/`mousedown`/`apply`
rows — the transport ledger is empty.

Screenshots: `A1_unique_plan_card_comtypes.png`, `A2_unique_match_result.png`,
`B1_no_match_full.png`, `C1_ambiguous_result_top.png`, `E1_narrow_viewport.png`.
Structured evidence: `browser_evidence.json`, `scenario_d_approval_security.json`,
`probe_state_default.jsonl`, `probe_state_without_include.jsonl`, `MANIFEST.sha256`.

Console: a fresh page load produced **zero** console messages; the only console noise in
the session was `ERR_CONNECTION_REFUSED`/`ERR_CONNECTION_RESET` bursts while the server was
being restarted mid-run plus one 401 from a pre-restart session cookie. Layout: no
horizontal overflow at 1500x1150 or at 760x935 (narrow panel width 512, result width 420);
the command input keeps its `JARVIS command input` aria-label at both sizes.

**Findings (recorded, not changed — they are outside a verification pass):**

1. The approval banner reads "Approved & Executed / All planned actions completed." even
   when the only action failed (B and C), while the summary line above it correctly says
   "Executed 0/1 action(s) successfully." The typed discovery outcome is correct; the two
   sentences contradict each other.
2. After the out-of-band HTTP execution in scenario D, the companion still showed
   "WORKING / Running action 1/1: Locate btnDuplicate" because those SSE progress events
   belonged to a run the page did not start.
3. `.venv/Scripts/python.exe` has no `comtypes`, so a server started from the project venv
   reports `outcome: unavailable` (honestly, with zero reads) instead of discovering. The
   browser pass therefore ran on the system interpreter; no package was installed.

Tests for this pass: targeted DF-6 + desktop + JARVIS + web platform
**258 passed / 872 subtests** in the venv, with one environment-only failure
(`test_the_table_matches_the_installed_typelib`, which needs `comtypes`; it passes 18/18
under the system interpreter). Consolidated regression across nine suites (DF-6 dispatch
ledger, JARVIS discovery, UIA control types, UIA discovery, UIA producer, desktop, JARVIS
vision fixes, web API, web platform): **391 passed / 995 subtests, 0 failed** in 342.96 s.

No new operator action is created by this pass. The isolated-session transport and
the hardware/soak rows remain operator-gated, so Group 1 is still **NOT CLOSED**.

---

## 10. JARVIS discovery browser verification — gap closed (2026-11-29)

The "renderer not opened in a browser" item is resolved; no operator action was
needed for it.

Date: 2026-11-29 (later pass, same working tree; nothing committed or pushed).

Environment: the real app served on `127.0.0.1:8001` through
`tmp/campaign1/jarvis_browser_app.py` (system Python 3.13, comtypes 1.4.8, `data_dir`
redirected into `tmp/`, auth enabled so the page unlocked itself with the short-lived
loopback session cookie). The browser was the Freebuff Local Chromium panel. No
production module, route, approval rule or UIA transport was modified for this pass;
the only fixture change is an `-OmitInclude` switch on the disposable
`tmp/group1/uia_probe_app.ps1`.

| Scenario | Request sent from the panel | What the browser showed |
| --- | --- | --- |
| A unique match | `Find the Include subfolders checkbox in the Export dialog.` | "Control Discovery — inspection only" card (Name / Control type / Dialog context / No input) → Approve And Run → `Discovery Result` with **Unique Match**, "Resolved 'Include subfolders' (CheckBox). Nothing was activated.", `1 matching control(s); 9 inspected`, chosen `chkInclude` / 50002, `binding_source: observed_foreground`, `bound_identity [3212740, 20796]`, `keyboard_events 0` |
| B no match | the same sentence, against the probe variant with `chkInclude` absent | inspection card → **No Match**, "No control in the bound window matches the description.", `0 matching control(s); 8 inspected`, `candidates: []`, `chosen: null`, no first-match fallback |
| C ambiguous | `find automation id btnDuplicate` (two controls share the id) | **Ambiguous**, "2 controls match equally well ('Duplicate A', 'Duplicate B'); a caller must choose one. Nothing was selected.", both candidates listed, `chosen: null` |
| D approval/security | live HTTP against the same server, loopback session cookie | 11/11: replay 403, token bound to its command 403 (the other command never ran), still valid for its own command 200, missing token 403, unknown token 403, plan carries no window identity |

In every scenario the executed result card said "Read-only: no keyboard, mouse or pattern
action was performed", never "Action completed successfully", and both probes' own
counters stayed `0 keys / 0 mouse / 0 clicks` with zero `keydown`/`mousedown`/`apply`
rows — the transport ledger is empty.

Screenshots: `A1_unique_plan_card_comtypes.png`, `A2_unique_match_result.png`,
`B1_no_match_full.png`, `C1_ambiguous_result_top.png`, `E1_narrow_viewport.png`.
Structured evidence: `browser_evidence.json`, `scenario_d_approval_security.json`,
`probe_state_default.jsonl`, `probe_state_without_include.jsonl`, `MANIFEST.sha256`.

Console: a fresh page load produced **zero** console messages; the only console noise in
the session was `ERR_CONNECTION_REFUSED`/`ERR_CONNECTION_RESET` bursts while the server was
being restarted mid-run plus one 401 from a pre-restart session cookie. Layout: no
horizontal overflow at 1500x1150 or at 760x935 (narrow panel width 512, result width 420);
the command input keeps its `JARVIS command input` aria-label at both sizes.

**Findings (recorded, not changed — they are outside a verification pass):**

1. The approval banner reads "Approved & Executed / All planned actions completed." even
   when the only action failed (B and C), while the summary line above it correctly says
   "Executed 0/1 action(s) successfully." The typed discovery outcome is correct; the two
   sentences contradict each other.
2. After the out-of-band HTTP execution in scenario D, the companion still showed
   "WORKING / Running action 1/1: Locate btnDuplicate" because those SSE progress events
   belonged to a run the page did not start.
3. `.venv/Scripts/python.exe` has no `comtypes`, so a server started from the project venv
   reports `outcome: unavailable` (honestly, with zero reads) instead of discovering. The
   browser pass therefore ran on the system interpreter; no package was installed.

Tests for this pass: targeted DF-6 + desktop + JARVIS + web platform
**258 passed / 872 subtests** in the venv, with one environment-only failure
(`test_the_table_matches_the_installed_typelib`, which needs `comtypes`; it passes 18/18
under the system interpreter). Consolidated regression across nine suites (DF-6 dispatch
ledger, JARVIS discovery, UIA control types, UIA discovery, UIA producer, desktop, JARVIS
vision fixes, web API, web platform): **391 passed / 995 subtests, 0 failed** in 342.96 s.

No new operator action is created by this pass. The isolated-session transport and
the hardware/soak rows remain operator-gated, so Group 1 is still **NOT CLOSED**.

## 11. Software gaps closed in the 2026-12-01 closure pass (no operator action)

Three recorded software items are now fixed and verified; the operator-gated sections
above are unchanged.

1. **Companion face left on "Waiting for approval" after a refused discovery** - the
   plan's waiting activity is now superseded when the same command executes. Browser
   evidence: face `success` -> `idle`, zero open activities, banner and summary still
   truthful. Tests: `ActivitySupersedeDomTests` in `tests/test_web_platform.py`.
2. **`/command/execute` discarding an approved desktop plan** - the inline Approve And
   Run button posted `/command/execute`, which re-dispatched on brain intent and
   answered `not_an_action` for phrases `/desktop/plan` understood (found with
   `find automation id btnApply`). The token's stored plan family now wins, and an
   unusable token reports why instead of being re-routed. Tests in
   `tests/test_application.py`; live probe in the evidence directory.
3. **Strict mypy failure** in `explore/synthesizer.py` - one untyped parameter; annotated.

Still operator-gated (unchanged): the second display, resolution/DPI change, sleep or
resume, the hour-scale soak, the authorized OS reboot, the isolated second logon
session for arbitrary-application recovery, the editor-driven development workflow, and
the autonomy product decisions. **Group 1 is therefore still NOT CLOSED.**

Also closed in the same pass, no operator action involved: a stale `releaseActivitySlot`
call in `tests/test_event_correlation.py` (the function was replaced by
`finishActivitySlot` during the DF-6 remediation) and three focus-ring contract
failures (a `:focus-visible` in a hover group without an outline, a dead
`.companion-face` ring rule, and no ring for classless inputs/<summary>). See
`GROUP_1_FINAL_CLOSURE_REPORT.md` §4.


---

## 12. Autonomy decisions — RESOLVED (operator approved 2026-12-04)

The three product decisions in §9 are answered. The operator selected
**AUTOMATIC** operation for all three, and the policies are implemented inside the
existing subsystems (no new autonomy subsystem, no weakened control):

| Decision | Answer | Implemented | Verification |
| --- | --- | --- | --- |
| Phase 30 #11 — may learning adjust schedules? | **Yes, automatically** | `AutomationEngine.adapt_schedule` / `rollback_schedule` / `_back_off`; `AutomationTask.schedule_history` | 5 tests (`PolicyAScheduleAdaptationTests`) |
| Phase 30 #12 — may an objective run a live agent pipeline? | **Yes, automatically** | `OperationsService` pipeline seam + `NovaControlApplication._run_operation_pipeline` | 5 tests (`PolicyBLivePipelineTests`) |
| Phase 31 #11 — may learning auto-adapt/deprecate skills? | **Yes, automatically** | `SkillService.autonomy_review` / `restore_autonomy_action` | 7 tests (`PolicyCSkillCurationTests`) |

Boundaries that remain enforced (the approval does NOT change them): no real-money
transactions, no paper-trading outside existing authorization, no destructive OS
operations, no unauthorized application control, no bypass of an approval gate,
and no disabling of safety, security or recovery mechanisms. Policy B passes the
task's approval state into the engine, and Policy C cannot grant a permission
scope or activate an unvalidated adaptation.

## 13. What is still required from the operator (unchanged items)

These are the only rows keeping Group 1 open. Each needs something this process
must not do for itself:

1. **Second physical display** (Phase 29 #16) — connect a monitor; run the
   monitoring scenario on one and two displays.
2. **Live resolution / DPI change** (Phase 29 #2, also #21) — authorize
   1920x1080@100% → e.g. 2560x1440@150% with a session open.
3. **Sleep / resume** (Phase 29 #21) — authorize a sleep or hibernate cycle with a
   live task in flight.
4. **Hour-scale unattended soak** (Phase 29 #27, Phase 30 #15) — authorize an
   unattended window; criteria are fixed in the DF-4 plan.
5. **Authorized OS reboot** (Phase 30 #3, #15) — authorize a reboot with a
   persisted objective mid-flight.
6. **Isolated second logon session** (Phase 29 #20) — a dedicated local account or
   a provisioned logon token; Windows 11 Home has no Sandbox/Hyper-V option.
7. **Editor-driven development workflow** (Phase 29 #12) — authorize driving your
   own editor/toolchain end to end.

Phase 29 #29 is the summary row over 1–15 and follows the rows above.

Nothing in §12 is a software gap: all three decisions are implemented, tested and
recorded. The remaining nine open rows are hardware, OS authorization, or the
operator's own environment.

## 14. Final remediation pass (2026-12-04) — what changed here, what did not

**Closed in this pass (no operator action was needed):**

* The two test-environment failures. `AdbPhoneRunner` caches the ADB device list for
  2 s so a status poll cannot pay `adb devices` (plus its timeout) on every read, and
  `comtypes` is now a declared dev dependency of the project venv.
* A live defect the install exposed: comtypes 1.5.0 moved `GUID` to the package root,
  which made every discovery answer `unavailable`. `desktop/uia.py` accepts either
  location; the transport is available again on this host and returned a real refusal
  with evidence after the fix.
* The three autonomy decisions (§12) — implemented, tested, recorded.

**Unchanged:** the nine rows in §13. No reboot, logoff, display change, resolution
change or sleep cycle was performed; none was authorized for this pass. Group 1 stays
**NOT CLOSED** until those actions are taken and their evidence returned.

Acceptance after this pass: **81 PASS / 5 PARTIAL / 4 BLOCKED / 0 FAIL of 90**
(`GROUP1_FINAL_ACCEPTANCE_MATRIX.md`), full suite **6,922 passed / 0 failed** in one
controlled 14-group run, plus a CSS/companion-sensitive re-run on the final tree
(268 passed / 859 subtests).

## 15. Operator-closure pass (2026-12-05) — what was attempted and what is still yours

This pass took the nine open rows in §13–14 and did everything that does not require
your machine to change state. Full detail with per-row evidence requirements:
`docs/evidence/group1_operator_closure/nine_row_reconciliation.md`.

**Attempted here (no operator action was needed):**

* **#27 long-running stability** — an hour-scale soak against the live service with
  latency, RSS, CPU, thread/connection, event, tick, induced-error and SSE-lifecycle
  sampling: 65.1 min, RSS 227.4 → 225.9 MB, threads 35 → 35, ticks advancing, bounded
  activity, four agent turns 200, all induced errors recovered. **The row is now PASS**
  (closure report §17.4; `evidence/group1_operator_closure/soak_run2/`).
* **#12 development workflow** — a disposable edit→build→verify project was planned and
  executed through the API. Planner and dispatch are verified; the typed command left no
  file effect in this machine's terminal host, so the row stays PARTIAL and no PASS is
  claimed.
* **#20 isolated session** — the host's real capability was measured read-only. Windows
  Sandbox, Hyper-V and RDP hosting are not available on this edition and a second
  interactive logon needs credentials plus elevation this process does not hold. Three
  options are laid out in `second_session_scope_decision.md`; nothing was bypassed.

**Still yours (each with a ready procedure in `operator_procedures.md`):**

| Row | What you do | Disruptive | Authorization |
| --- | --- | --- | --- |
| 29 #2 | authorize one display-mode change; the probe measures geometry, targeting and restore | yes | **yes** |
| 29 #12 | authorize a run against your editor/toolchain on a disposable project | yes | **yes** |
| 29 #16 | attach a second display | yes (hardware) | **yes** |
| 29 #20 | choose option A (automation account), B (accept scope decision) or C (logon token) | no | **yes** (decision) |
| 29 #21 | authorize the display change and one sleep/resume cycle with a task in flight | yes | **yes** |
| 30 #3 | authorize a reboot in a maintenance window with an objective mid-flight | yes | **yes** |
| 30 #15 | the same reboot plus ≥2 hours of autonomy soak | yes | **yes** |

Phase 29 #29 is the summary row over 1–15 and closes only when those rows do.

## 16. New blocker from the 2026-12-05 live runs — wrong-app input on the plan/execute path

Phase 29 #5 regressed from PASS to PARTIAL on live evidence, and #12 is blocked behind it.

`/desktop/plan` + `/desktop/execute` opened PowerShell, then pasted the 35-character
command and pressed Enter with `focused_window` = the operator's Brave window,
`expected_identity: null`, `aborted: false`. The controller's per-event identity guard is
implemented and tested, but it engages only when `expect_handle`/`expect_pid` are supplied,
and the desktop-command path never supplies them (`controller.py:1433` reads them from
action parameters; `application.py` has no reference).

Owner action, in order:

1. Propagate the launched window's handle/pid from the `open_application` step into every
   later `type_text`/`keyboard_shortcut` step of the same workflow, and let the existing
   guard abort on mismatch.
2. Add a regression test that forces another window to the foreground between open and
   type and asserts **zero** dispatched input events.
3. Re-run `C:\Users\NARASIMHA\ncdev\stage1.cmd` then `stage2.cmd` through the product;
   expected `BUILD FAILED` / no artifact, then `BUILD OK sum=15` / `artifact.txt` = `sum=15`.
   That closes #12 and restores #5.

Until then #5 and #12 stay PARTIAL; nothing was edited to make either pass.

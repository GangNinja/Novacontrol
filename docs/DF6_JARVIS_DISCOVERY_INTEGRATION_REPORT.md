# DF-6 — JARVIS Discovery Integration and Stored-Plan Execution

Date: 2026-11-29. Repository `main`, uncommitted work (see §1). This report covers the
JARVIS half of DF-6: a natural-language JARVIS request becomes a typed `UIA_DISCOVER`
workflow step, the panel renders it as an inspection, and the existing production
discovery path executes it against the window the runner observes.

It does not close Group 1, and it does not turn the remaining DF-6 gaps into PASS.

---

## 1. Initial repository state

* Branch `main`. At the start of this task: `HEAD = dc01bca75dc545f75841da467ec5dd70c6e15b61`,
  identical to `origin/main` (0 ahead / 0 behind).
* **During the session the operator created one commit:** `f62b8e2 fix(ci): make Linux
  tests and type checks host-independent` (author `GangNinja`, 2026-11-29 21:19 +0530).
  It committed a subset of the pre-existing CI work (`computer/devices.py`,
  `novaforge/overlay.py`, `web/static/styles.css`, `tests/focus_walk.js`,
  `tests/test_desktop.py`, `tests/test_phase29_computer.py`,
  `tests/test_phase34_self_management.py`, `tests/test_tab_focus_walk_e2e.py`, plus the
  `webbrowser` compose branch and ctypes guards in `desktop/controller.py` /
  `desktop/uia.py`). It did **not** touch this task's files, and local `main` is now
  1 ahead of `origin/main` (nothing pushed).
* No reset, clean, stash, revert, checkout, rebase, branch switch, commit, push or deploy
  was performed by this task. Every pre-existing modification and evidence directory is
  still present; the six earlier-modified files that no longer appear in `git status` are
  in `f62b8e2`, not lost.
* The new work in this task is uncommitted.

## 2. Architecture findings (actual code paths)

The JARVIS surface is not a separate engine; it is the desktop controller's own
token-gated workflow path:

```
parse_desktop_command(command)                     desktop/controller.py
  -> list[DesktopStep]   (kind, target/text/app/subject; describe(); plan(controller))
  -> DesktopAutomationController.plan_command      one loop: step.plan(self)
  -> DesktopWorkflow(name, actions=(DesktopAction, ...))

Application.plan_desktop_command                   application.py
  -> _compose_with_nlp_entities (messaging only)
  -> refusal gate: no real action -> status "not_an_action", no token
  -> envelope {route, family, status, command, target, steps, summary, approval,
               workflow}; approval.token = _mint_approval(command, plan)
  -> _pending_approvals[token] = {command, deep-copied plan, expires_at}

POST /desktop/plan                                 api/app.py
  -> renderCommand(payload)                        web/static/js/render-panels.js

POST /command/execute
  -> Application.execute_desktop_command
  -> _consume_approval(token, command)             single-use, TTL, command-bound
  -> _workflow_from_plan(plan["workflow"])         typed actions rebuilt
  -> controller.execute_workflow(workflow)         approval_gateway := Approved...;
                                                   finally: DenyByDefaultApprovalGateway
  -> LocalDesktopRunner._uia_discover(parameters)
  -> UiaAdapter.discover(UiaDiscoveryRequest) -> ComtypesUiaBackend
```

Two facts matter and are preserved:

1. The plan is stored server-side (`_pending_approvals`, in memory, TTL
   `_APPROVAL_TTL_SECONDS`) and **rebuilt from its serialized `workflow`** before it runs.
   The API can never hand the runner a live object the client wrote.
2. The JARVIS runner has **no** `UiState`: its existing observation seam is
   `LocalDesktopRunner._foreground_identity()` (the input worker's
   `window_geometry(foreground=True)`). That is the window this path can honestly claim
   to have observed.

## 3. Implementation

### 3.1 Parser — a typed discovery step, and nothing more

`desktop/controller.py`:

* `DesktopStep` gained one typed field, `control: ControlRequest | None`. It is `None`
  for every existing kind, so no existing step changed shape.
* `_parse_discovery_step(fragment)` delegates to the existing
  `intelligence.control_target.parse_control_request` (the repo's one language layer) and
  adds only the JARVIS boundaries:
  * a `search`/`google`/`look up`/`browse` phrasal is never claimed (it keeps its search
    path), and
  * a discovery must carry a **selector** (accessible name or automation id). A vague
    "find a button" stays a search instead of inspecting the whole foreground window.
* The command splitter now carries the **original-case** fragments beside the lowered
  ones, so the accessible name keeps its case (`Save`, not `save`). Merge decisions are
  still made on the lowered text, so chain splitting is unchanged.
* `describe()` and `plan()` gained the `discover` branch, so the caller
  (`application.py`) still never dispatches on step kinds.

`intelligence/control_target.py` gained one recognition rule: a generic element word
(`control` / `element` / `widget`) beside a name makes it a control request
("find the control named Apply"). It selects no control TYPE; the selector is the name.

### 3.2 A plan that cannot name a window

`DesktopAutomationController.plan_uia_discover(request)` builds ONE
`DesktopActionType.UIA_DISCOVER` action:

```json
{"name": "Include subfolders", "control_type": "CheckBox",
 "resolve_window": "observed", "inspection_only": true, "action_requested": false}
```

No `window_handle`, no `window_pid`, no `expect_handle`/`expect_pid`. The description
reads "Locate … in the observed window (inspection only — no input is sent)."

The execution boundary enforces this even if a stored plan is tampered with:
`execute_workflow` passes every action through `_plan_scoped_action`, which **drops** any
`window_handle`/`window_pid`/`expect_*` from a `UIA_DISCOVER` action and sets
`resolve_window=observed`. The runner then overwrites the request's identity with the
binding it observes (`_discovery_scope`):

* `resolve_window=observed` → `_foreground_identity()`; a missing binding is a
  `UiaContainmentError` refusal (`discovery.outcome = "unavailable"`, zero events),
  never a search of "the desktop";
* any other caller (the agentcore engine, which already holds an observed `UiState`
  binding) keeps its own pair — unchanged behaviour.

`discovery.binding_source` (`observed_foreground` / `caller`) and
`observed_binding` are recorded, so the evidence says where the identity came from.

### 3.3 Read-only, and a refused discovery keeps its evidence

Discovery calls only `UiaAdapter.discover` (enumerate + selector-scoped reacquire). There
is no keyboard, mouse, focus, invoke, toggle, select or set-value call on this path.

`execute_action` now keeps a containment failure's `dispatch_record` as the result's
`output` (instead of `{}`). That is how the panel can show a typed `ambiguous` /
`no_match` / `unavailable` outcome; it changes no status decision, and an exception
without a record still yields `{}`.

### 3.4 Renderer

`web/static/js/render-panels.js` (`renderCommand`):

* a `uia_discover` action renders as **"Control Discovery — inspection only"** with its
  criteria (name, automation ID, control type, dialog context, required pattern) and a
  "No input" pill;
* its execution result renders through `renderDiscoveryResult`: the typed outcome
  (`unique match` / `ambiguous` / `no match` / …), the resolved control, the candidate
  and inspected counts, "Read-only: no keyboard, mouse or pattern action was performed",
  and the raw discovery payload. It never uses the executed-action wording
  ("Action completed successfully");
* the results card is titled "Discovery Result" when every result in it is a discovery;
* if the sentence also asked for an action, the card says so and states that the action
  is a separate step — it is not run.

## 4. Files created and modified

Created:

* `tests/test_df6_jarvis_discovery.py` — 27 tests.
* `docs/DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md` — this report.
* `docs/evidence/df6_jarvis_discovery_20261129T211705/` — `evidence_jarvis_discovery.json`,
  `probe_state.jsonl`, `stored_plan.json`.
* `tmp/campaign1/verify_jarvis_discovery_live.py`, `tmp/campaign1/apply_jarvis.py`
  (harness and the idempotent patch script; `tmp/` only).
* `docs/evidence/df6_jarvis_discovery_20261129T211635/` — an earlier run of the same
  harness; superseded by the run above (its J13 check was vacuous and was made
  meaningful before the final run). Kept rather than deleted.

Modified (working tree):

* `src/novacontrol/desktop/controller.py` — typed step, reader integration, original-case
  fragments, `plan_uia_discover`, `_plan_scoped_action`, `_discovery_scope`, failure
  evidence.
* `src/novacontrol/intelligence/control_target.py` — generic element noun.
* `src/novacontrol/web/static/js/render-panels.js` — discovery card and typed result.
* `tmp/group1/uia_probe_app.ps1` — optional `-BringToFront` switch (default off).
* Documentation addenda listed in §10.

## 5. Tests and exact results

New (`tests/test_df6_jarvis_discovery.py`): **27 passed, 12 subtests**.

Coverage: parser recognition; original-case name; control type; dialog context;
automation id; generic "control named"; inspection-only wording (three phrasings);
action-requested stays a flag and one discovery action; chains; `Click Save` and
`Set the filename` not routed through discovery; search phrasings unchanged; vague find
not claimed; unrelated commands unchanged (6 subtests); plan typed parameters and no
window identity; JSON round trip; plan file → reload → approval store → execution;
plan-supplied identity dropped; no observed window → refusal with zero reads; unique
match; ambiguity; no match; no pattern call; deny-by-default restored and a later action
DENIED; discovery and a separate action are two decisions; renderer source contract
(3 tests).

Targeted during development:

| Command | Result |
| --- | --- |
| `pytest tests/test_df6_jarvis_discovery.py` | 27 passed, 12 subtests |
| `pytest test_df6_uia_control_types test_df6_uia_discovery test_df6_uia_producer test_desktop test_jarvis_desktop_vision_fixes` | 185 passed, 192 subtests |

Consolidated regression (16 suites: DF-6 dispatch ledger, JARVIS discovery, DF-6 control
types, DF-6 discovery, DF-6 live defects, DF-6 producer, desktop, desktop input, JARVIS
vision fixes, agentcore, Phase 29, Phase 30, Phase 31, application, web API, route shape):
**598 passed, 417 subtests, exit 0** (448.32 s).

Not run: the full repository suite (~2,254 tests) — outside this task's execution window,
and recorded as not run.

## 6. Static analysis

| Check | Result |
| --- | --- |
| `ruff check src/novacontrol/desktop/controller.py` | 60 findings vs 61 at `HEAD:f62b8e2` — no new findings (E501 pre-existing, same count minus one import-order fix) |
| `ruff check src/novacontrol/intelligence/control_target.py tests/test_df6_jarvis_discovery.py` | clean |
| `mypy src` | Success: no issues found in 557 source files |
| `mypy src --platform win32` | Success: no issues found in 557 source files |
| `python scripts/generate_api_reference.py --check` | `docs/API.md: in sync` (no route added) |

## 7. Live Windows verification

Harness: `tmp/campaign1/verify_jarvis_discovery_live.py`. It launches the existing
disposable WinForms probe (`NovaUiaProbe`, 9 controls) with `-BringToFront`, then drives
the production path: sentence → parser → plan → JSON file → reload → `_mint_approval` →
`_consume_approval` → `_workflow_from_plan` → `execute_desktop_command` →
`execute_workflow` → `LocalDesktopRunner._uia_discover` → real `ComtypesUiaBackend`.

**16/16 PASS.** Evidence: `docs/evidence/df6_jarvis_discovery_20261129T211705/evidence_jarvis_discovery.json`
(sha256 `220d2fb7c6ad55effec88e8b0049221489ba0d2fae737c1c5f296f3a95170a5f`).

| # | Check | Observed |
| --- | --- | --- |
| — | UIA transport available | `ComtypesUiaBackend`, `verified_live: true` |
| — | the probe is the observed foreground binding | observed `[591200, 3912]` = probe `[591200, 3912]` |
| J1 | the sentence parses to a discovery step | `find the Include subfolders checkbox` → `discover`, name `Include subfolders`, type `CheckBox` |
| J2 | the plan carries typed criteria and no window identity | `{name, control_type, resolve_window: observed, inspection_only}` only |
| J3 | the plan survives a file round trip | reloaded parameters identical (1,025-byte plan file) |
| J4 | the reloaded plan rebuilds the `UIA_DISCOVER` action | one action, `uia_discover`, `CheckBox` preserved |
| J5 | the production dispatch resolves the real control | `completed`, `unique_match`, chosen `chkInclude` / 50002 / `TogglePattern`+`InvokePattern` |
| J6 | discovery is scoped to the observed binding | `binding_source: observed_foreground`, `bound_identity [591200, 3912]` |
| J7 | the outcome carries no keyboard/mouse events | `keyboard_events: 0` |
| J8 | ambiguity is refused, not selected | `failed`, `ambiguous`, 2 candidates, no `chosen`, "2 controls match equally well" |
| J9 | a nonexistent control is `no_match` | `failed`, `no_match`, "No control in the bound window matches" |
| J10 | deny-by-default restored after execution | `DenyByDefaultApprovalGateway` |
| J11 | a follow-up action is DENIED without its own approval | `denied` (no gateway exception tried) |
| J12 | discovery sent no input (probe's own counters) | keys `0→0`, mouse `0→0`, clicks `0→0` |
| J13 | the inspected tree was the observed window's | request handle/pid = probe; 0 `foreign_window` rejections |
| C1 | probe process exited | yes (PowerShell exit code 1 on terminate is normal) |

Nothing was clicked, toggled, typed or focused. The only window operation is bringing the
disposable probe to the front so the observation seam has a target.

## 8. Security verification

* **Read-only:** the only transport calls are `enumerate_window` and `resolve`; the live
  probe's counters stayed `0/0/0`, its text never changed, and the mock backend's
  `transport_events` list is empty in every test, including ambiguity and no-match.
* **No plan-supplied window:** the plan has no identity; `execute_workflow` strips identity
  keys from any discovery action; the runner overwrites with the observed binding and
  records `binding_source`.
* **No first-match selection:** equal scores remain `AMBIGUOUS` and raise before any
  dispatch; the live duplicate-id case returned 2 candidates and no chosen element.
* **No authorization inherited from discovery:** the token approves the plan; the gateway
  is restored to deny-by-default in `finally`, and a subsequent `UIA_TOGGLE` was DENIED.
  Acting after discovery requires its own plan/approval (a separate `UIA_*` action).
* **No keyboard/mouse fallback:** no such call exists on this path; the refusal is the
  outcome.
* Unchanged: the seven discovery outcomes, the `10 s` UIA timeout wording, controller-side
  revalidation immediately before any action, and the selector-scoped reacquisition.

## 9. Performance (single 9-control probe tree)

| Measurement | Value |
| --- | --- |
| Parser (`parse_desktop_command`) | 0.649 ms/call (500 iterations) |
| Plan + envelope + token | 7.849 ms median (10 samples, 6.565–8.830) |
| Serialize + reload + rebuild | 0.018 ms/call (500 iterations) |
| Live UIA discovery | 249.969 ms median (5 samples, 236.130–262.446) |
| Full dispatched execution | 288.395 ms |
| Dispatch overhead (execution − discovery median, approximate) | 38.425 ms |
| Renderer | not measured — no headless rendering harness for the panel |

The discovery cost dominates and is the existing COM transport's cost; the JARVIS layer
adds a sub-millisecond parse and a single-digit-millisecond plan. This is a small tree and
is not evidence of broad performance. The selector-scoped reacquisition (previous pass)
is unchanged.

## 10. Documentation updated

Additive only:

* `DF6_UIA_ELEMENT_DISCOVERY_ACCEPTANCE_MATRIX.md` — C6 → PASS with this evidence; new
  JARVIS section.
* `DF6_UIA_ELEMENT_DISCOVERY_REPORT.md` — addendum.
* `DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md` — §5 producer list updated (JARVIS and
  stored plans are now integrated); addendum.
* `GROUP1_FINAL_REMEDIATION_REPORT.md` — addendum.
* `GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md` — §O.17.
* `GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md` — §8 status and the residual
  renderer/foreground limitations.
* `STATUS.md`, `DEVELOPMENT_LOG.md`.

## 11. Acceptance status

| Item | Before | After | Basis |
| --- | --- | --- | --- |
| C6 — approved plans / skills can carry the action | PARTIAL | **PASS** | JARVIS parser emits `UIA_DISCOVER`; renderer handles it; the plan serializes, persists in the approval store, reloads and executes through the orchestrator using the observed binding; discovery read-only; ambiguity/refusal correct; the follow-up action DENIED |
| C8 — natural-language translation | PASS | PASS | unchanged (JARVIS now consumes it too) |
| DF-6 overall | PARTIAL | **PARTIAL** | the isolated-session transport and the hardware/operator rows are unchanged |
| Phase 29 / 30 / 31 | PARTIAL | PARTIAL | unchanged |
| Group 1 | NOT CLOSED (78 PASS / 8 PARTIAL / 4 BLOCKED of 90) | **NOT CLOSED, same counts** | C6 is a DF-6 internal row, not a Group 1 row |

C6's four required demonstrations: parser emits `UIA_DISCOVER` (J1, J2), renderer handles
the typed step (source contract tests §5; see the limitation below), stored plan
serializes/reloads (J3/J4, tests §5), production orchestrator executes with the observed
binding (J5/J6, live). The renderer is proven at source level only.

## 12. Remaining blockers and limitations

1. **Renderer not opened in a browser.** The discovery card/result were verified by source
   contract tests and by the payload shape the panel receives; no Playwright run drove the
   JARVIS panel for this step. What to check: open the panel on a plan from
   "find the Include subfolders checkbox", confirm the card reads "inspection only", then
   Approve And Run against a window where the control is absent to see the `no_match`
   branch.
2. **Foreground binding.** The inspected window is the one observed as focused at
   execution. If the user switches windows between approving and running, the plan is
   applied to the newly focused window (still read-only, still criteria-filtered, and a
   non-matching window yields `no_match`). A plan-supplied window name is not implemented;
   adding it would need the observed-window resolver, not a plan-supplied handle.
3. **Plan persistence is the approval store.** The production store is in memory with a
   TTL and single use; a restart drops pending plans (by design). The stored-plan
   demonstration therefore uses a JSON file plus that store on a live application, not a
   durable plan database. C6 does not require a durable plan store, but a future
   "saved workflow" feature would.
4. **Skills do not emit desktop actions.** `Skill.steps` are procedure instructions, not
   `DesktopAction`s. A skill can describe a discovery, but nothing executes it as one;
   that integration does not exist and was not fabricated.
5. **Full suite not run** (~2,254 tests); the 16-suite consolidated run above is the
   regression evidence for this change.
6. Everything previously blocked stays blocked: isolated-session transport, DF-1…DF-5,
   DF-7, Phase 30 reboot/soak rows, Phase 31 row 11 product decision.

## 13. Exact next recommended task

Drive the JARVIS panel in a real browser against a deterministic loopback server
(port 8001): plan "find the Include subfolders checkbox", assert the discovery card and
its "inspection only" wording, Approve And Run with the control present (unique match) and
absent (`no_match`), and assert no action-result wording appears for the discovery. That
closes limitation 1 without touching the transport. The operator-gated rows (isolated
session, hardware) remain the only path to closing Group 1.

---

## 14. Addendum — the renderer was driven in a real browser

Limitation 1 of §12 is closed: the JARVIS panel was opened in a real browser and
carried all three discovery outcomes through plan → approval → execution → typed result.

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

---

## 14. Addendum — the renderer was driven in a real browser

Limitation 1 of §12 is closed: the JARVIS panel was opened in a real browser and
carried all three discovery outcomes through plan → approval → execution → typed result.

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


## DF-6 Truthfulness Remediation (defects A and B)

Targeted UI and event-correlation correction; the UIA discovery transport, the
approval token flow and the window-binding are untouched.

- **A - truthful verdict.** `executionStatus(data)` in `render-panels.js` is the one
  authority for BOTH the summary line and the approval banner, derived from
  `execution_results` (never from `approval.approved`). Discovery reads as an
  inspection ("Inspection complete / refused - nothing was activated") with the
  typed result and an explicit read-only statement; success / partial / refused /
  failed are named; a zero-action workflow says nothing was dispatched. A failed
  execution gets `.approval-banner.failed` instead of the green skin. The server's
  composed summary is preserved where it IS the answer (a browser search's "Top N
  web results") and replaced only where it would label discovery as a completed
  desktop action.
- **B - task-scoped progress.** `onActivityEvent` resolves the run slot before it
  touches the companion, so a frame this page does not own can never set WORKING.
  A run's slot is closed the moment its response arrives and its id is remembered,
  so a frame published a moment earlier cannot revive it or be adopted by another
  open run. The JARVIS plan/execute flow now mints one correlation id and sends it
  (body + `run(...)`), and the activity adapter keys a local activity by that id
  instead of minting a private one - which is what used to leave a non-local
  "working" entry that no local result could close. An app-wide idle view now
  clears a working face.

Evidence: `docs/evidence/df6_truthfulness_20261129/` (screenshots, structured
scenario JSON, test log: 133 passed / 777 subtests, including the live browser
token-reuse e2e). Remaining: the companion face can still settle on "Waiting for
approval" after a refused discovery; the banner and summary are correct.

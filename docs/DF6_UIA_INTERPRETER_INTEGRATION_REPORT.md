# DF-6 — Typed Discovery Requests from a Production Producer

Date: 2026-11-28/29. Repository `main` @ `dc01bca`; work uncommitted.
Companion: [DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md](DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md),
predecessor [DF6_UIA_ELEMENT_DISCOVERY_REPORT.md](DF6_UIA_ELEMENT_DISCOVERY_REPORT.md).

> **Group 1 is not closed.** No requirement row moved; Phase 29 remains PARTIAL.

---

## 1. What was missing

Discovery existed and was live-verified, but it took a *typed* request and nothing in
the product built one. The interpreter produced goals and subtasks; the planner
produced `OBSERVE`/`BROWSER`/`DESKTOP`/`PHONE`/`RESEARCH`/`REASON` steps; the
orchestrator dispatched those to the existing controllers. A sentence like *"find the
Include subfolders checkbox in the Export dialog"* fell through the desktop branch and
ended at a coordinate/semantic click attempt — it never reached UI Automation.

## 2. The chain, end to end

```
sentence
  -> intelligence.control_target.parse_control_request()      (language layer)
  -> AdaptivePlanner StepKind.DISCOVER + typed step.parameters
  -> AgenticOrchestrator._dispatch (window taken from the OBSERVED binding)
  -> ActionEngine.discover_element()                          (agentic action layer)
  -> DesktopAction(type=UIA_DISCOVER) -> LocalDesktopRunner._uia_discover
  -> UiaAdapter.discover() -> ComtypesUiaBackend            (existing transport)
  -> UNIQUE_MATCH (typed target + action_parameters) or an explicit refusal
```

Nothing parallel was added: the step kind is planned by the existing planner, the
dispatch goes through the existing `ActionEngine` and the existing `DesktopAction`
type, and the transport is the one already live-verified.

### 2.1 `src/novacontrol/intelligence/control_target.py` (new, 300 lines)

The one deterministic reader, in the package whose stated job is "ONE language layer
for all of NovaControl". `parse_control_request(text) -> ControlRequest | None`:

* **trigger** — `find`/`locate`/`look for`/`where is`/`is there`/`identify`/`discover`
  (without a trigger, an explicit `named`/`called`/`automation id` is required);
* **name** — quoted, `named`/`called`/`labelled`, or the words between the article and
  the control noun (*"the **Include subfolders** checkbox"*);
* **control type** — a human noun (`checkbox`, `text field`, `button`, `combo box`,
  …38 entries) or `control type <Name>`, canonicalized by the mapping module;
* **context** — `in|inside|within the X dialog|window|panel|form`;
* **automation id** — `automation id txtMessage` (punctuation stripped — an identifier
  never ends in `.`);
* **operation** — `click/press` → Invoke, `check/toggle` → Toggle, `select` → Select,
  `type/enter/set` → SetValue, kept as a *pattern requirement*, not an action;
* **`action_requested`** — whether the sentence also asks to act; reported, never acted
  on.

It returns `None` for anything that is not a control description — *"find a
restaurant"*, *"search for cats"*, *"click the Save button"* — so the existing paths
keep them. `to_parameters()` deliberately carries **no window identity**.

### 2.2 `AdaptivePlanner` (34 lines added)

`StepKind.DISCOVER` joins the plan vocabulary, and `_steps_for_fragment` asks the
reader before its desktop/search branches. One inspection request becomes one
`DISCOVER` step carrying the typed parameters (`name`, `control_type`, `context`,
`automation_id`, `operation`); `AgentPlanStep` gained a `parameters: dict` field that
round-trips through `to_dict`/`from_dict`. The language import is lazy, so importing
the planner does not drag the whole language stack in.

### 2.3 `AgenticOrchestrator` (54 lines added)

`_dispatch` gains a `DISCOVER` branch, and it takes the window from the observation:

```python
bound = self._bound_target(before)
ref = bound.ref if bound is not None and bound.ok else None
if ref is None:  # refuse before any tree read
    return ActionOutcome(False, "uia_discover", description, detail=...)
return await self.actions.discover_element( ..., window_handle=ref.handle,
                                            window_pid=ref.pid, ... )
```

A plan-supplied `window_handle`/`window_pid` is **ignored** (pinned by
`test_a_plan_cannot_choose_the_window_it_inspects`): a step cannot pick a window the
objective never bound.

A read-only step has no UI change to verify, so its verification is its typed outcome:
`pass` for a unique match, `fail` with the refusal detail otherwise. Ambiguity ends
the task with a clarification instead of entering the recovery loop, because reading
the same window again cannot disambiguate two equal matches.

## 3. Intent separation (no action is inferred)

| User says | What happens |
| --- | --- |
| "Find the Include subfolders checkbox in the Export dialog." | one `DISCOVER` step; read-only; no `UIA_*` action |
| "Find the Save button, but do not click it yet." | same — `action_requested=False`, no operation |
| "Click the Save button" | **not** a discovery request (`parse_control_request` → `None`); unchanged desktop path |
| "Set the filename field to report.csv" | unchanged (`None`); not converted into discover-then-type |
| "Toggle the Include subfolders checkbox" | unchanged; a caller must issue the `UIA_*` action explicitly |

Acting on a discovered control is a separate `DesktopAction` (`UIA_TOGGLE` etc.) built
from `action_parameters()`, executed through the controller's `execute_action`, which
asks the approval gateway first (`_permissions_for(UIA_DISCOVER)` and `UIA_TOGGLE` both
declare `PermissionScope.DESKTOP_CONTROL`; the default gateway denies). The tests
demonstrate the separation: discovery leaves `transport_events == []`, and only the
separate action produces `["uia.Toggle"]`.

## 4. Production reachability — evidence

`tests/test_df6_uia_producer.py` (19 tests) drives the REAL interpreter → planner →
orchestrator → action engine → runner → adapter chain over a simulated tree:

`test_the_interpreter_produces_a_read_only_discovery` runs
`AgenticOrchestrator.run_task("Find the Include subfolders checkbox in the Export
dialog.")` and asserts:

* the tree was read as `["enumerate", "resolve"]` — discovery happened;
* `transport_events == []` — nothing was toggled/clicked/selected;
* one action record `uia_discover`, `success=True`, `outcome == "unique_match"`, with
  `request.control_type == "CheckBox"` and `request.context == ["Export"]`;
* the plan step's verification is `pass`.

Others: ambiguity → task `failed`, verification detail *"2 controls match equally
well"*, no `uia_*` action recorded; no match → not completed; no bound window →
`calls == []` and a refusal naming the missing binding; foreign/unknown/disabled cases
stay in the existing suites.

**Live:** the same reader produced the request that found the real checkbox —
`parse_control_request("Find the Include subfolders checkbox in the NovaUiaProbe
window.")` → `{name: "Include subfolders", control_type: "CheckBox", context:
["NovaUiaProbe"]}` → `UiaAdapter.discover` → `unique_match` on `chkInclude`
(checks M6a/M6b in `docs/evidence/df6_uia_mapping_20261129T000143/`). That is a
sentence-derived request reaching the real COM backend, not a hand-built one.

## 5. Producers that are **not** integrated, and why

* **JARVIS desktop parser** (`desktop/controller.py:parse_desktop_command`) —
  **integrated 2026-11-29.** It now emits a typed `discover` step, plans it as one
  `UIA_DISCOVER` action with criteria only (`resolve_window: observed`), and runs it
  through the same `_uia_discover` path on the window the runner observes. See
[DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md).
* **Approved plans** — **integrated 2026-11-29.** A JARVIS plan serializes, is stored in
  the approval store, reloads through `_workflow_from_plan` and executes; identity keys
  are stripped at the execution boundary. **Skill steps** still cannot emit a
  `DesktopAction`: a skill step is a procedure instruction, not a typed desktop action,
  and no such integration exists. That remains reported, not fabricated.
* **`TaskInterpreter`** — it produces goals/subtasks and does not know about UI
  controls. The extraction lives one layer below it (the language reader) and is
  consumed by the planner, which is where the repo already centralizes deterministic
  parsing (`intelligence.messaging.parse_message_request` follows the same split).

## 6. Limits of the reader

* Heuristic, single-sentence. Chains split by the planner's `and` rule; a sentence
  that names two controls produces two fragments only if they are separated by "and".
* Context matching uses ancestor names as UIA reports them; a dialog the provider
  names differently will not match, and the request then reports `NO_MATCH` rather
  than matching a lookalike.
* A control-type-only phrase ("find the checkbox") is a valid discovery request but
  has no selector, so the transport answers `UNSUPPORTED` ("addresses no element").
  That is the honest answer; a caller must supply a name or an automation id.
* "Find X" with neither a control noun nor an automation id is not treated as a
  control request, which is what keeps *"find a restaurant"* on its own path.

## 7. Performance

The planner change costs one regex pass per plan fragment; the language module is
imported lazily on first use. The transport-side improvement (selector-scoped
reacquisition, 373 ms → 262 ms on the live probe) is measured in
[DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md](DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md) §6.

## 8. Documentation and status

Updated additively: `DF6_UIA_ELEMENT_DISCOVERY_REPORT.md`,
`DF6_UIA_ELEMENT_DISCOVERY_ACCEPTANCE_MATRIX.md`, `GROUP1_FINAL_REMEDIATION_REPORT.md`,
`GROUP1_FINAL_ACCEPTANCE_MATRIX.md`, `GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md`
(§O.16), `GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md` (§8), `STATUS.md`,
`DEVELOPMENT_LOG.md`. Statuses unchanged: Phase 29/30/31 **PARTIAL**, DF-6
**PARTIAL**, Group 1 **NOT CLOSED** (78 PASS / 8 PARTIAL / 4 BLOCKED of 90).

## Addendum 2026-11-29 — JARVIS and stored plans are now producers

`parse_control_request` now has two production consumers: the agentcore planner
(`StepKind.DISCOVER`, described above) and the JARVIS desktop parser (a typed
`discover` step → `plan_uia_discover` → `UIA_DISCOVER`). A third surface — a stored JARVIS
plan — reloads the typed parameters from its serialized workflow and executes through the
same runner. The reader itself gained one recognition rule (a generic element word beside
a name), not a second grammar.

The JARVIS boundary differs from the agentcore one in exactly one place: the window. The
agentcore orchestrator supplies the binding it observed; the JARVIS runner observes the
focused window at execution and ignores/overwrites any identity in the plan. Details, the
27 tests and the 16 live checks: [DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md).
DF-6 C6 moves to PASS; DF-6 overall, the phases and Group 1 do not move.

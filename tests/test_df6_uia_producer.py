"""DF-6 discovery producers: sentence -> typed request -> UIA_DISCOVER -> adapter.

The transport takes a typed :class:`UiaDiscoveryRequest`; before this work no
production component built one. These tests drive the real chain —

    sentence -> ``intelligence.control_target.parse_control_request``
             -> ``AdaptivePlanner`` DISCOVER step (typed parameters)
             -> ``AgenticOrchestrator._dispatch`` (window taken from what was
                observed, never from the plan)
             -> ``ActionEngine.discover_element`` -> ``UIA_DISCOVER`` action
             -> ``LocalDesktopRunner._uia_discover`` -> ``UiaAdapter.discover``

— over a SIMULATED tree. That is logic evidence, not live Windows evidence; the
live half is recorded in ``docs/DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md``.
Every refusal test asserts the tree's ``transport_events`` is empty: a refused or
ambiguous discovery must never leave evidence that a pattern call happened.
"""

from __future__ import annotations

import unittest
from dataclasses import replace
from typing import Any

from novacontrol.agentcore import (
    ActionEngine,
    AgenticOrchestrator,
    ApplicationKnowledgeGraph,
    EvaluationLedger,
    UiElement,
    UiState,
)
from novacontrol.agentcore.planner import AdaptivePlanner, AgentPlanStep, StepKind
from novacontrol.agentcore.state import AgentTaskState
from novacontrol.core.security import (
    ApprovalRequest,
    DenyByDefaultApprovalGateway,
    PermissionScope,
    RiskLevel,
)
from novacontrol.desktop.controller import LocalDesktopRunner, _permissions_for
from novacontrol.desktop.models import DesktopAction, DesktopActionType
from novacontrol.desktop.uia import UiaElement, UiaOperation
from novacontrol.intelligence.control_target import parse_control_request

WINDOW = 917746
PID = 22888

CHECKBOX_SENTENCE = "Find the Include subfolders checkbox in the Export dialog."
BUTTON_SENTENCE = "Locate the Apply button in the Settings window."


def element(
    runtime: tuple[int, ...],
    name: str,
    *,
    automation_id: str = "",
    control_type: Any = "CheckBox",
    patterns: tuple[str, ...] = ("TogglePattern",),
) -> UiaElement:
    return UiaElement(
        runtime_id=runtime,
        name=name,
        automation_id=automation_id,
        control_type=control_type,
        pid=PID,
        window_handle=0,
        top_level_handle=WINDOW,
        patterns=frozenset(patterns),
        ancestors=("Export", "NovaProbe"),
    )


class TreeRecorder:
    """A UIA tree the test owns, recording reads and every pattern call."""

    def __init__(self, elements: tuple[UiaElement, ...] = ()) -> None:
        self.elements = elements
        self.calls: list[str] = []
        self.transport_events: list[str] = []
        self.values: dict[tuple[int, ...], str] = {}

    def availability(self) -> tuple[bool, str]:
        return True, "simulated tree"

    def enumerate_window(self, window_handle: int, window_pid: int) -> tuple[UiaElement, ...]:
        self.calls.append("enumerate")
        return tuple(self.elements)

    def resolve(self, target: Any) -> tuple[UiaElement, ...]:
        self.calls.append("resolve")
        return tuple(
            item
            for item in self.elements
            if (not target.name or item.name == target.name)
            and (not target.automation_id or item.automation_id == target.automation_id)
        )

    def read_value(self, item: UiaElement) -> str | None:
        return self.values.get(item.runtime_id, "")

    def set_value(self, item: UiaElement, text: str) -> None:
        self.transport_events.append("uia.SetValue")
        self.values[item.runtime_id] = text

    def invoke(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Invoke")

    def select(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Select")

    def toggle(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Toggle")


def _bound_state(texts: tuple[str, ...] = ("Include subfolders",), **metadata: Any) -> UiState:
    target = {
        "status": "bound",
        "requested": "NovaUiaProbe",
        "ref": {"title": "NovaUiaProbe", "handle": WINDOW, "pid": PID, "process": ""},
        "candidates": [],
        "reason": "",
    }
    target.update(metadata)
    return UiState(
        application="probe",
        window="NovaUiaProbe",
        url="",
        elements=tuple(
            UiElement(
                id=f"e{index}",
                type="checkbox",
                text=text,
                selector=f"text={text}",
                confidence=0.9,
            )
            for index, text in enumerate(texts)
        ),
        raw_text=" ".join(texts),
        source="window_probe",
        metadata={"target": target},
    )


def _discover_step_id(state: AgentTaskState) -> str:
    """The id of the DISCOVER step in the executed plan (stored as dicts)."""
    for step in state.plan:
        if str(step.get("kind")) == StepKind.DISCOVER.value:
            return str(step["id"])
    raise AssertionError(f"no DISCOVER step in plan: {state.plan}")


class _StaticPerception:
    def __init__(self, state: UiState) -> None:
        self._state = state

    async def observe(self, **kwargs: Any) -> UiState:
        return self._state


class ControlRequestParsingTests(unittest.TestCase):
    def test_a_checkbox_with_its_dialog_is_read_completely(self) -> None:
        request = parse_control_request(CHECKBOX_SENTENCE)
        self.assertIsNotNone(request)
        assert request is not None
        self.assertEqual(request.name, "Include subfolders")
        self.assertEqual(request.control_type, "CheckBox")
        self.assertEqual(request.context, ("Export",))
        self.assertIsNone(request.operation)
        self.assertTrue(request.inspection_only)

    def test_a_button_with_its_window_is_read_completely(self) -> None:
        request = parse_control_request(BUTTON_SENTENCE)
        assert request is not None
        self.assertEqual(request.name, "Apply")
        self.assertEqual(request.control_type, "Button")
        self.assertEqual(request.context, ("Settings",))
        self.assertIsNone(request.operation)

    def test_an_automation_id_is_preserved(self) -> None:
        request = parse_control_request("Find the text field with Automation ID txtMessage.")
        assert request is not None
        self.assertEqual(request.automation_id, "txtMessage")
        self.assertEqual(request.control_type, "Edit")
        self.assertEqual(request.name, "")

    def test_do_not_click_keeps_the_request_an_inspection(self) -> None:
        request = parse_control_request("Find the Save button, but do not click it yet.")
        assert request is not None
        self.assertEqual(request.name, "Save")
        self.assertEqual(request.control_type, "Button")
        self.assertFalse(request.action_requested)
        self.assertIsNone(request.operation)
        self.assertTrue(request.inspection_only)

    def test_an_action_sentence_is_not_a_discovery_request(self) -> None:
        for sentence in (
            "Click the Save button",
            "Set the filename field to report.csv",
            "Toggle the Include subfolders checkbox",
        ):
            with self.subTest(sentence=sentence):
                self.assertIsNone(parse_control_request(sentence))

    def test_a_non_control_find_is_not_a_discovery_request(self) -> None:
        for sentence in ("find a restaurant nearby", "find info about python", ""):
            with self.subTest(sentence=sentence):
                self.assertIsNone(parse_control_request(sentence))

    def test_the_request_carries_no_window_identity(self) -> None:
        request = parse_control_request(CHECKBOX_SENTENCE)
        assert request is not None
        parameters = request.to_parameters()
        self.assertNotIn("window_handle", parameters)
        self.assertNotIn("window_pid", parameters)
        self.assertEqual(parameters["name"], "Include subfolders")
        self.assertEqual(parameters["context"], ["Export"])


class PlannerDiscoveryStepTests(unittest.TestCase):
    def test_the_planner_builds_one_discover_step(self) -> None:
        plan = AdaptivePlanner().create_plan(CHECKBOX_SENTENCE)
        kinds = [step.kind for step in plan.steps]
        self.assertEqual(kinds, [StepKind.OBSERVE, StepKind.DISCOVER, StepKind.VERIFY])
        step = next(step for step in plan.steps if step.kind is StepKind.DISCOVER)
        self.assertEqual(step.parameters["name"], "Include subfolders")
        self.assertEqual(step.parameters["control_type"], "CheckBox")
        self.assertEqual(step.parameters["context"], ["Export"])
        self.assertNotIn("window_handle", step.parameters)
        self.assertEqual(step.target, "Include subfolders")

    def test_an_action_sentence_does_not_become_a_discover_step(self) -> None:
        plan = AdaptivePlanner().create_plan("Click the Save button")
        self.assertNotIn(StepKind.DISCOVER, [step.kind for step in plan.steps])
        self.assertIn(StepKind.DESKTOP, [step.kind for step in plan.steps])

    def test_an_unrelated_find_does_not_become_a_discover_step(self) -> None:
        plan = AdaptivePlanner().create_plan("find a restaurant nearby")
        self.assertNotIn(StepKind.DISCOVER, [step.kind for step in plan.steps])

    def test_a_step_round_trips_its_typed_parameters(self) -> None:
        step = AgentPlanStep(
            kind=StepKind.DISCOVER,
            description=CHECKBOX_SENTENCE,
            target="Include subfolders",
            expected="One control",
            parameters={"name": "Include subfolders", "context": ["Export"]},
        )
        restored = AgentPlanStep.from_dict(step.to_dict())
        self.assertEqual(restored.parameters, step.parameters)
        self.assertIs(restored.kind, StepKind.DISCOVER)


class DiscoveryThroughTheOrchestratorTests(unittest.IsolatedAsyncioTestCase):
    """The production chain: run_task -> plan -> DISCOVER -> adapter."""

    def _orchestrator(self, backend: TreeRecorder, state: UiState) -> AgenticOrchestrator:
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        return AgenticOrchestrator(
            perception=_StaticPerception(state),
            actions=ActionEngine(desktop_runner=runner),
            knowledge=ApplicationKnowledgeGraph(),
            evaluation=EvaluationLedger(),
        )

    async def test_the_interpreter_produces_a_read_only_discovery(self) -> None:
        backend = TreeRecorder((element((30, 1), "Include subfolders", automation_id="chk"),))
        state = await self._orchestrator(backend, _bound_state()).run_task(CHECKBOX_SENTENCE)
        self.assertEqual(backend.calls, ["enumerate", "resolve"])
        # Read-only: nothing was toggled, clicked, selected or typed.
        self.assertEqual(backend.transport_events, [])
        records = [record for record in state.actions if record.action == "uia_discover"]
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0].success, records[0].detail)
        self.assertEqual(records[0].output["discovery"]["outcome"], "unique_match")
        self.assertEqual(records[0].output["discovery"]["request"]["control_type"], "CheckBox")
        self.assertEqual(records[0].output["discovery"]["request"]["context"], ["Export"])
        step_id = _discover_step_id(state)
        self.assertEqual(state.verification[f"step:{step_id}"]["status"], "pass")

    async def test_ambiguity_ends_the_task_and_asks_instead_of_choosing(self) -> None:
        backend = TreeRecorder(
            (
                element((31, 1), "Include subfolders"),
                element((31, 2), "Include subfolders"),
            )
        )
        state = await self._orchestrator(backend, _bound_state()).run_task(CHECKBOX_SENTENCE)
        self.assertEqual(state.status.value, "failed")
        self.assertEqual(backend.transport_events, [])
        verification = state.verification[f"step:{_discover_step_id(state)}"]
        self.assertEqual(verification["status"], "fail")
        self.assertIn("2 controls match equally well", verification["reason"])
        acted = [
            record
            for record in state.actions
            if record.action.startswith("uia_") and record.action != "uia_discover"
        ]
        self.assertEqual(acted, [])

    async def test_no_match_is_not_reported_as_completed(self) -> None:
        backend = TreeRecorder((element((32, 1), "Something else"),))
        state = await self._orchestrator(backend, _bound_state()).run_task(CHECKBOX_SENTENCE)
        self.assertEqual(state.status.value, "failed")
        self.assertEqual(backend.transport_events, [])
        record = next(record for record in state.actions if record.action == "uia_discover")
        self.assertFalse(record.success)
        self.assertIn("no control", record.detail.lower())

    async def test_discovery_without_a_bound_window_reads_nothing(self) -> None:
        backend = TreeRecorder((element((33, 1), "Include subfolders"),))
        # Nothing was bound to the objective: no window identity at all.
        state = replace(_bound_state(), metadata={})
        result = await self._orchestrator(backend, state).run_task(CHECKBOX_SENTENCE)
        self.assertEqual(backend.calls, [])
        self.assertEqual(backend.transport_events, [])
        self.assertEqual(result.status.value, "failed")
        record = next(record for record in result.actions if record.action == "uia_discover")
        self.assertIn("no objective-bound window", record.detail)

    async def test_a_plan_cannot_choose_the_window_it_inspects(self) -> None:
        backend = TreeRecorder((element((34, 1), "Include subfolders", automation_id="chk"),))
        orchestrator = self._orchestrator(backend, _bound_state())
        step = AgentPlanStep(
            kind=StepKind.DISCOVER,
            description="discover the checkbox",
            target="Include subfolders",
            parameters={
                "name": "Include subfolders",
                "window_handle": 1,  # a plan may not pick another window
                "window_pid": 2,
            },
        )
        task = AgentTaskState(goal="discover the checkbox")
        outcome = await orchestrator._dispatch(task, step, _bound_state())
        self.assertTrue(outcome.success, outcome.detail)
        request = outcome.output["discovery"]["request"]
        self.assertEqual(request["window_handle"], WINDOW)
        self.assertEqual(request["window_pid"], PID)

    async def test_acting_is_a_separate_step_from_locating(self) -> None:
        backend = TreeRecorder((element((35, 1), "Include subfolders", automation_id="chk"),))
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        engine = ActionEngine(desktop_runner=runner)
        discovered = await engine.discover_element(
            "Include subfolders", window_handle=WINDOW, window_pid=PID, operation="toggle"
        )
        self.assertTrue(discovered.success, discovered.detail)
        self.assertEqual(backend.transport_events, [])  # locating touched nothing
        parameters = dict(discovered.output["action_parameters"])
        action = DesktopAction(
            type=DesktopActionType.UIA_TOGGLE,
            target="Include subfolders",
            description="Toggle the discovered checkbox",
            parameters=parameters,
        )
        output = await runner.run(action)
        self.assertTrue(output["verified"], output)
        self.assertTrue(output["uia"]["ok"], output["uia"])
        self.assertEqual(output["keyboard_events"], 0)
        self.assertEqual(backend.transport_events, ["uia.Toggle"])

    def test_the_approval_default_denies_and_discovery_declares_its_scope(self) -> None:
        import asyncio

        decision = asyncio.run(
            DenyByDefaultApprovalGateway().request_approval(
                ApprovalRequest(
                    action="Discover a control",
                    reason="Desktop automation requires explicit user approval.",
                    permissions=_permissions_for(DesktopActionType.UIA_DISCOVER),
                    risk=RiskLevel.HIGH,
                )
            )
        )
        self.assertFalse(decision.approved)
        self.assertEqual(
            _permissions_for(DesktopActionType.UIA_DISCOVER),
            (PermissionScope.DESKTOP_CONTROL,),
        )
        self.assertIn(
            PermissionScope.DESKTOP_CONTROL,
            _permissions_for(DesktopActionType.UIA_TOGGLE),
        )


class OperationMappingTests(unittest.TestCase):
    def test_the_operation_becomes_a_pattern_requirement(self) -> None:
        from novacontrol.desktop.uia import _PATTERN_FOR

        self.assertEqual(_PATTERN_FOR[UiaOperation.INVOKE], "InvokePattern")
        self.assertEqual(_PATTERN_FOR[UiaOperation.TOGGLE], "TogglePattern")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

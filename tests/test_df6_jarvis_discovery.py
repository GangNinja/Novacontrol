"""DF-6 JARVIS discovery integration: sentence -> typed step -> plan -> discovery.

The desktop parser is the JARVIS surface: ``parse_desktop_command`` -> typed
``DesktopStep`` -> ``DesktopWorkflow`` -> approval token -> the same
``LocalDesktopRunner._uia_discover`` path the agentcore producer uses.

Transport is SIMULATED here (``TreeBackend``), and every refusal test asserts
the backend's ``transport_events`` is empty: a discovery that refuses must not
leave evidence that any pattern call was attempted, and there is no keyboard or
coordinate fallback to reach instead.

The live half — the real COM transport, the probe window, and the probe's own
counter file — is recorded in ``docs/evidence/df6_jarvis_discovery_*`` and
``docs/DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md``.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from novacontrol.application import NovaControlApplication
from novacontrol.core.security import DenyByDefaultApprovalGateway
from novacontrol.desktop.containment import Identity
from novacontrol.desktop.controller import (
    DesktopAutomationController,
    LocalDesktopRunner,
    _plan_scoped_action,
    parse_desktop_command,
)
from novacontrol.desktop.models import DesktopAction, DesktopActionStatus, DesktopActionType
from novacontrol.desktop.uia import UiaElement, UiaTarget

ROOT = Path(__file__).resolve().parents[1]
WINDOW = 917746
PID = 22888


def element(
    runtime: tuple[int, ...],
    name: str,
    *,
    automation_id: str = "",
    control_type: str = "CheckBox",
    patterns: tuple[str, ...] = ("TogglePattern", "InvokePattern"),
    ancestors: tuple[str, ...] = ("Export", "NovaUiaProbe"),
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
        enabled=True,
        offscreen=False,
        ancestors=ancestors,
    )


TREE = (
    element((1, 1), "Include subfolders", automation_id="chkSubfolders"),
    element(
        (1, 2),
        "Apply",
        automation_id="btnApply",
        control_type="Button",
        patterns=("InvokePattern",),
    ),
    element((1, 3), "Save", control_type="Button", patterns=("InvokePattern",)),
)


class TreeBackend:
    """A UIA tree the test owns, recording every read and every pattern call."""

    def __init__(self, elements: tuple[UiaElement, ...] = TREE) -> None:
        self.elements = list(elements)
        self.calls: list[str] = []
        self.transport_events: list[str] = []
        self.enumerated: list[tuple[int, int]] = []

    def availability(self) -> tuple[bool, str]:
        return True, "simulated tree"

    def enumerate_window(self, window_handle: int, window_pid: int) -> tuple[UiaElement, ...]:
        self.calls.append("enumerate")
        self.enumerated.append((window_handle, window_pid))
        return tuple(self.elements)

    def resolve(self, target: UiaTarget) -> tuple[UiaElement, ...]:
        self.calls.append("resolve")
        return tuple(
            item
            for item in self.elements
            if (not target.name or item.name == target.name)
            and (not target.automation_id or item.automation_id == target.automation_id)
            and (not target.control_type or item.control_type == target.control_type)
        )

    def read_value(self, item: UiaElement) -> str | None:
        return ""

    def set_value(self, item: UiaElement, text: str) -> None:
        self.transport_events.append("uia.SetValue")

    def invoke(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Invoke")

    def select(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Select")

    def toggle(self, item: UiaElement) -> None:
        self.transport_events.append("uia.Toggle")


class DiscoveryRunner(LocalDesktopRunner):
    """LocalDesktopRunner whose window observer and transport are the test's.

    ``_foreground_identity`` is the runner's existing observation seam: the
    JARVIS path binds the inspected window to what it reports and never to a
    value carried by the plan.
    """

    def __init__(self, backend: TreeBackend, binding: tuple[int, int] | None) -> None:
        super().__init__(uia_backend=backend, windows_type_paste=False)
        self.backend = backend
        self.binding = Identity(*binding) if binding is not None else None
        self.input_events: list[Any] = []
        self.observed_calls = 0

    async def _foreground_identity(self) -> Identity | None:
        self.observed_calls += 1
        return self.binding

    def _input_worker(self) -> Any:  # discovery must never need the input worker
        raise AssertionError("discovery must not touch the input worker")

    async def _send_edge(self, *args: Any, **kwargs: Any) -> None:
        self.input_events.append((args, kwargs))
        raise AssertionError("discovery must not send input")


# ---------------------------------------------------------------------------
# Parser recognition
# ---------------------------------------------------------------------------


class JarvisDiscoveryParserTests(unittest.TestCase):
    def test_find_the_save_button_is_a_typed_discovery_step(self) -> None:
        steps = parse_desktop_command("find the Save button")
        self.assertEqual([step.kind for step in steps], ["discover"])
        request = steps[0].control
        assert request is not None
        self.assertEqual(request.name, "Save")
        self.assertEqual(request.control_type, "Button")
        self.assertTrue(request.inspection_only)
        self.assertFalse(request.action_requested)
        self.assertIsNone(request.operation)

    def test_do_not_click_stays_an_inspection(self) -> None:
        for sentence in (
            "Find the Save button, but do not click it.",
            "find the Save button and do not click it",
            "find the Save button without clicking it",
        ):
            with self.subTest(sentence=sentence):
                steps = parse_desktop_command(sentence)
                self.assertEqual([step.kind for step in steps], ["discover"])
                request = steps[0].control
                assert request is not None
                self.assertFalse(request.action_requested)
                self.assertIsNone(request.operation)
                self.assertIn("inspection only", steps[0].describe())

    def test_control_type_and_dialog_context_are_preserved(self) -> None:
        steps = parse_desktop_command(
            "find the Include subfolders checkbox in the Export dialog"
        )
        request = steps[0].control
        assert request is not None
        self.assertEqual(request.name, "Include subfolders")
        self.assertEqual(request.control_type, "CheckBox")
        self.assertEqual(request.context, ("Export",))
        self.assertIn("Export dialog", steps[0].describe())

    def test_automation_id_is_preserved(self) -> None:
        steps = parse_desktop_command("find automation id txtMessage")
        request = steps[0].control
        assert request is not None
        self.assertEqual(request.automation_id, "txtMessage")
        self.assertEqual(request.name, "")

    def test_generic_element_named_request_is_claimed(self) -> None:
        steps = parse_desktop_command("find the control named Apply")
        self.assertEqual([step.kind for step in steps], ["discover"])
        request = steps[0].control
        assert request is not None
        self.assertEqual(request.name, "Apply")

    def test_a_request_that_also_asks_for_an_action_keeps_only_the_inspection(self) -> None:
        steps = parse_desktop_command("Find the Save button so I can press it")
        self.assertEqual([step.kind for step in steps], ["discover"])
        request = steps[0].control
        assert request is not None
        self.assertTrue(request.action_requested)
        self.assertIn("separate", steps[0].describe())
        plan = DesktopAutomationController().plan_command(
            "Find the Save button so I can press it"
        )[0]
        self.assertEqual([action.type for action in plan.actions], [DesktopActionType.UIA_DISCOVER])

    def test_the_original_case_of_the_name_survives_lowering(self) -> None:
        steps = parse_desktop_command("Find the Save button")
        request = steps[0].control
        assert request is not None
        self.assertEqual(request.name, "Save")

    def test_chains_keep_order_and_the_typed_request(self) -> None:
        steps = parse_desktop_command("open notepad and find the Apply button")
        self.assertEqual([step.kind for step in steps], ["open", "discover"])
        request = steps[1].control
        assert request is not None
        self.assertEqual(request.name, "Apply")
        self.assertEqual(request.control_type, "Button")


class JarvisActionBoundaryTests(unittest.TestCase):
    def _types(self, command: str) -> list[DesktopActionType]:
        workflow = DesktopAutomationController().plan_command(command)[0]
        return [action.type for action in workflow.actions]

    def _kinds(self, command: str) -> list[str]:
        return [step.kind for step in parse_desktop_command(command)]

    def test_click_save_is_not_routed_through_discovery(self) -> None:
        self.assertNotIn("discover", self._kinds("click the Save button"))
        self.assertEqual(self._types("click the Save button"), [DesktopActionType.VISION_CLICK])

    def test_set_the_filename_is_not_routed_through_discovery(self) -> None:
        self.assertNotIn("discover", self._kinds("set the filename field"))

    def test_search_phrasings_keep_their_search_path(self) -> None:
        for sentence in (
            "search for a good button in flutter",
            "look up a button component",
            "search for the Save button docs",
        ):
            with self.subTest(sentence=sentence):
                self.assertNotIn("discover", self._kinds(sentence))

    def test_find_without_a_selector_is_not_claimed(self) -> None:
        self.assertNotIn("discover", [step.kind for step in parse_desktop_command("find a button")])

    def test_unrelated_commands_are_unchanged(self) -> None:
        expectations = {
            "open notepad": ["open"],
            "take a screenshot": ["screenshot"],
            "close chrome": ["stop"],
            "open chrome and search for cats": ["open", "search"],
            "text mom running late": ["open", "message"],
            "open folder C:\\Users": ["open_folder"],
        }
        for command, kinds in expectations.items():
            with self.subTest(command=command):
                self.assertEqual([step.kind for step in parse_desktop_command(command)], kinds)


# ---------------------------------------------------------------------------
# Plan shape, serialization, stored-plan reload and execution
# ---------------------------------------------------------------------------


class JarvisDiscoveryPlanTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.app = NovaControlApplication(data_dir=Path(self._temp.name))
        self.backend = TreeBackend()
        self.runner = DiscoveryRunner(self.backend, (WINDOW, PID))
        self.app.desktop.runner = self.runner

    def _plan(self, command: str = "find the Include subfolders checkbox") -> dict[str, Any]:
        return self.app.plan_desktop_command(command)

    def test_plan_carries_typed_parameters_and_no_window_identity(self) -> None:
        plan = self._plan()
        action = plan["workflow"]["actions"][0]
        self.assertEqual(action["type"], "uia_discover")
        parameters = action["parameters"]
        self.assertEqual(parameters["name"], "Include subfolders")
        self.assertEqual(parameters["control_type"], "CheckBox")
        self.assertEqual(parameters["resolve_window"], "observed")
        self.assertTrue(parameters["inspection_only"])
        for forbidden in ("window_handle", "window_pid", "expect_handle", "expect_pid"):
            self.assertNotIn(forbidden, parameters)
        self.assertTrue(plan["approval"]["required"])
        self.assertFalse(plan["approval"]["approved"])
        self.assertIn("inspection only", plan["steps"][0])
        self.assertTrue(plan["approval"]["token"])

    def test_serialization_round_trip_preserves_the_typed_step(self) -> None:
        from novacontrol.application import _workflow_from_plan
        from novacontrol.desktop.models import DesktopWorkflow

        plan = self._plan()
        wire = json.dumps(plan)
        reloaded = json.loads(wire)
        workflow = _workflow_from_plan(
            reloaded["workflow"],
            action_cls=DesktopAction,
            action_type_cls=DesktopActionType,
            workflow_cls=DesktopWorkflow,
        )
        self.assertEqual(len(workflow.actions), 1)
        action = workflow.actions[0]
        self.assertIs(action.type, DesktopActionType.UIA_DISCOVER)
        self.assertEqual(action.parameters["name"], "Include subfolders")
        self.assertEqual(action.parameters["control_type"], "CheckBox")
        self.assertEqual(action.parameters["resolve_window"], "observed")

    async def test_a_plan_reloaded_from_disk_executes_through_the_production_store(self) -> None:
        """A stored plan survives a file, the approval store, reload and dispatch."""
        plan = self._plan()
        path = Path(self._temp.name) / "stored_plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        reloaded = json.loads(path.read_text(encoding="utf-8"))
        command = reloaded["command"]
        token = self.app._mint_approval(command, reloaded)

        executed = await self.app.execute_desktop_command(command, approval_token=token)

        self.assertEqual(executed["status"], "executed")
        self.assertTrue(executed["approval"]["approved"])
        result = executed["execution_results"][0]
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["output"]["discovery"]["outcome"], "unique_match")
        self.assertEqual(result["output"]["binding_source"], "observed_foreground")
        self.assertEqual(self.backend.enumerated, [(WINDOW, PID)])
        self.assertEqual(self.backend.transport_events, [])
        self.assertEqual(result["output"]["keyboard_events"], 0)

    async def test_plan_supplied_identity_is_dropped_before_dispatch(self) -> None:
        scoped = _plan_scoped_action(
            DesktopAction(
                type=DesktopActionType.UIA_DISCOVER,
                target="Apply",
                description="Locate Apply",
                parameters={
                    "name": "Apply",
                    "window_handle": 424242,
                    "window_pid": 999,
                    "expect_handle": 424242,
                    "expect_pid": 999,
                },
            )
        )
        self.assertNotIn("window_handle", scoped.parameters)
        self.assertNotIn("window_pid", scoped.parameters)
        self.assertEqual(scoped.parameters["resolve_window"], "observed")

        controller = DesktopAutomationController(runner=self.runner)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(DesktopActionType.UIA_DISCOVER, {"name": "Apply", "window_handle": 424242})
        )
        output = results[0].output
        self.assertEqual(output["discovery"]["outcome"], "unique_match")
        self.assertEqual(output["bound_identity"], [WINDOW, PID])
        self.assertEqual(self.backend.enumerated, [(WINDOW, PID)])

    async def test_no_observed_window_is_a_refusal_and_inspects_nothing(self) -> None:
        blind = DiscoveryRunner(TreeBackend(), None)
        controller = DesktopAutomationController(runner=blind)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(DesktopActionType.UIA_DISCOVER, {"name": "Apply"})
        )
        result = results[0]
        self.assertIs(result.status, DesktopActionStatus.FAILED)
        self.assertIn("not attempted", result.error or "")
        self.assertEqual(result.output["discovery"]["outcome"], "unavailable")
        self.assertEqual(blind.backend.calls, [])
        self.assertEqual(blind.backend.transport_events, [])

    async def test_unique_match_reports_the_typed_outcome(self) -> None:
        controller = DesktopAutomationController(runner=self.runner)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(
                DesktopActionType.UIA_DISCOVER,
                {"name": "Include subfolders", "control_type": "CheckBox"},
            )
        )
        result = results[0]
        self.assertIs(result.status, DesktopActionStatus.COMPLETED)
        discovery = result.output["discovery"]
        self.assertEqual(discovery["outcome"], "unique_match")
        self.assertEqual(discovery["chosen"]["element"]["automation_id"], "chkSubfolders")
        self.assertEqual(result.output["keyboard_events"], 0)
        self.assertEqual(self.backend.calls, ["enumerate", "resolve"])
        self.assertEqual(self.backend.transport_events, [])

    async def test_ambiguous_match_is_refused_and_never_selected(self) -> None:
        backend = TreeBackend(
            (
                element((2, 1), "Duplicate", automation_id="btnDuplicate"),
                element((2, 2), "Duplicate", automation_id="btnDuplicate"),
            )
        )
        runner = DiscoveryRunner(backend, (WINDOW, PID))
        controller = DesktopAutomationController(runner=runner)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(DesktopActionType.UIA_DISCOVER, {"name": "Duplicate"})
        )
        result = results[0]
        self.assertIs(result.status, DesktopActionStatus.FAILED)
        self.assertEqual(result.output["discovery"]["outcome"], "ambiguous")
        self.assertIsNone(result.output["discovery"]["chosen"])
        self.assertIn("match equally well", result.error or "")
        self.assertEqual(backend.transport_events, [])

    async def test_no_match_is_refused_with_its_outcome(self) -> None:
        controller = DesktopAutomationController(runner=self.runner)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(DesktopActionType.UIA_DISCOVER, {"name": "Nonexistent control"})
        )
        result = results[0]
        self.assertIs(result.status, DesktopActionStatus.FAILED)
        self.assertEqual(result.output["discovery"]["outcome"], "no_match")
        self.assertIn("No control", result.error or "")

    async def test_discovery_performs_no_pattern_call(self) -> None:
        controller = DesktopAutomationController(runner=self.runner)
        controller.approval_gateway = _approved_gateway()
        results = await controller.execute_workflow(
            _workflow(DesktopActionType.UIA_DISCOVER, {"name": "Apply"})
        )
        self.assertIs(results[0].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(self.backend.transport_events, [])
        self.assertEqual(self.runner.input_events, [])

    async def test_deny_by_default_gateway_is_restored_and_a_later_action_is_denied(self) -> None:
        plan = self._plan()
        token = plan["approval"]["token"]
        await self.app.execute_desktop_command(plan["command"], approval_token=token)
        self.assertIsInstance(self.app.desktop.approval_gateway, DenyByDefaultApprovalGateway)

        later = DesktopAction(
            type=DesktopActionType.UIA_INVOKE,
            target="Apply",
            description="Invoke Apply",
            parameters={"window_handle": WINDOW, "window_pid": PID, "element_name": "Apply"},
        )
        result = await self.app.desktop.execute_action(later)
        self.assertIs(result.status, DesktopActionStatus.DENIED)
        self.assertEqual(self.backend.transport_events, [])

    async def test_discovery_and_a_separate_action_are_two_decisions(self) -> None:
        """The discovery plan never carries the action it mentioned."""
        plan = self.app.plan_desktop_command("Find the Save button so I can press it")
        types = [action["type"] for action in plan["workflow"]["actions"]]
        self.assertEqual(types, ["uia_discover"])
        self.assertTrue(plan["workflow"]["actions"][0]["parameters"]["action_requested"])


def _approved_gateway() -> Any:
    from novacontrol.application_helpers import ApprovedApprovalGateway

    return ApprovedApprovalGateway()


def _workflow(action_type: DesktopActionType, parameters: dict[str, Any]) -> Any:
    from novacontrol.desktop.models import DesktopWorkflow

    return DesktopWorkflow(
        name="test",
        actions=(
            DesktopAction(
                type=action_type,
                target=str(parameters.get("name") or ""),
                description="Locate a control",
                parameters=parameters,
            ),
        ),
    )


# ---------------------------------------------------------------------------
# Renderer contract (source-level: the page is not executed here)
# ---------------------------------------------------------------------------


class DiscoveryRendererContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = (ROOT / "src/novacontrol/web/static/js/render-panels.js").read_text(
            encoding="utf-8"
        )

    def test_renderer_has_a_discovery_card_and_result(self) -> None:
        self.assertIn('item.type === "uia_discover"', self.source)
        self.assertIn("Control Discovery — inspection only", self.source)
        self.assertIn("renderDiscoveryResult", self.source)

    def test_discovery_rendering_is_not_action_success_wording(self) -> None:
        start = self.source.index("function renderDiscoveryResult")
        end = self.source.index("function renderCommand")
        block = self.source[start:end]
        self.assertNotIn("Action completed successfully", block)
        self.assertIn("Read-only", block)
        self.assertIn("outcome", block)

    def test_discovery_outcomes_are_named_in_the_renderer(self) -> None:
        self.assertIn("unique_match", self.source)
        self.assertIn("matching control(s)", self.source)


if __name__ == "__main__":
    unittest.main()

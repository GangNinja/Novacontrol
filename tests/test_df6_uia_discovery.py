"""DF-6 UI Automation element discovery: request, ranking, refusals, dispatch.

Everything here is a SIMULATED transport. That is deliberate and it is stated
plainly: these tests prove the decision logic (which control is chosen, which is
refused, what reaches the transport) against a tree the test owns. They are not
live Windows evidence — the live half of DF-6 is recorded separately in
``docs/evidence/df6_uia_live_20261128/`` and, for discovery, in
``docs/DF6_UIA_ELEMENT_DISCOVERY_REPORT.md``.

The fake records every pattern call in ``transport_events``. Every refusal test
asserts that list is EMPTY: a refusal must never leave evidence that something
was attempted, and must never fall back to keyboard or coordinates.
"""

from __future__ import annotations

import asyncio
import time
import unittest
from dataclasses import replace
from typing import Any

from novacontrol.agentcore.actions import ActionEngine
from novacontrol.computer.session import IsolatedSessionAdapter
from novacontrol.desktop.controller import LocalDesktopRunner, UiaContainmentError
from novacontrol.desktop.models import DesktopAction, DesktopActionType
from novacontrol.desktop.uia import (
    UiaAdapter,
    UiaDiscoveryOutcome,
    UiaDiscoveryRequest,
    UiaElement,
    UiaOperation,
    UiaTarget,
    rank_candidates,
)

WINDOW = 917746
PID = 22888
OTHER_WINDOW = 500001
OTHER_PID = 7


def element(
    runtime: tuple[int, ...],
    name: str,
    *,
    automation_id: str = "",
    control_type: str = "CheckBox",
    patterns: tuple[str, ...] = ("TogglePattern",),
    ancestors: tuple[str, ...] = ("Export", "NovaProbe"),
    pid: int = PID,
    window_handle: int = 0,
    top_level: int = WINDOW,
    enabled: bool = True,
) -> UiaElement:
    return UiaElement(
        runtime_id=runtime,
        name=name,
        automation_id=automation_id,
        control_type=control_type,
        pid=pid,
        window_handle=window_handle,
        top_level_handle=top_level,
        patterns=frozenset(patterns),
        enabled=enabled,
        offscreen=False,
        ancestors=ancestors,
    )


class TreeBackend:
    """A UIA tree the test owns, with a per-call record of what was sent."""

    def __init__(
        self,
        elements: tuple[UiaElement, ...] = (),
        *,
        available: bool = True,
        before_second: Any | None = None,
        stale_after_first_resolve: bool = False,
        delay_seconds: float = 0.0,
    ) -> None:
        self.elements = list(elements)
        self.available = available
        self.before_second = before_second
        self.stale_after_first_resolve = stale_after_first_resolve
        self.delay_seconds = delay_seconds
        self.enumerations = 0
        self.resolves = 0
        self.calls: list[str] = []
        #: Every pattern call that actually reached the transport.
        self.transport_events: list[str] = []
        self.values: dict[tuple[int, ...], str] = {}

    # -- UiaBackend protocol ------------------------------------------------

    def availability(self) -> tuple[bool, str]:
        return (True, "simulated tree") if self.available else (False, "no typelib")

    def _read(self, *, second: bool) -> tuple[UiaElement, ...]:
        """The tree, mutated once after the FIRST read of any kind.

        ``before_second`` models "the window changed after it was inspected",
        whichever read follows it (a full enumeration or the selector-scoped
        reacquisition), so the freshness test does not depend on how the second
        read is implemented.
        """
        if second and self.before_second is not None:
            self.elements = list(self.before_second(tuple(self.elements)))
            self.before_second = None
        return tuple(self.elements)

    def enumerate_window(
        self, window_handle: int, window_pid: int
    ) -> tuple[UiaElement, ...]:
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        second = (self.enumerations + self.resolves) > 0
        self.enumerations += 1
        self.calls.append("enumerate")
        return self._read(second=second)

    def resolve(self, target: UiaTarget) -> tuple[UiaElement, ...]:
        second = (self.enumerations + self.resolves) > 0
        self.resolves += 1
        self.calls.append("resolve")
        if self.stale_after_first_resolve and self.resolves > 1:
            return ()
        return tuple(
            item
            for item in self._read(second=second)
            if (not target.name or item.name == target.name)
            and (not target.automation_id or item.automation_id == target.automation_id)
            and (not target.control_type or item.control_type == target.control_type)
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


def request(**overrides: Any) -> UiaDiscoveryRequest:
    base: dict[str, Any] = {
        "window_handle": WINDOW,
        "window_pid": PID,
        "name": "Include subfolders",
        "operation": UiaOperation.TOGGLE,
    }
    base.update(overrides)
    return UiaDiscoveryRequest(**base)


class DiscoveryRankingTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_name_resolves_one_control(self) -> None:
        backend = TreeBackend((element((1, 1), "Include subfolders"),))
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH)
        self.assertTrue(discovery.ok)
        self.assertEqual(discovery.chosen.element.runtime_id, (1, 1))
        self.assertIn("name_exact", discovery.chosen.reasons)
        self.assertIn("pattern:TogglePattern", discovery.chosen.reasons)

    async def test_automation_id_resolves_without_a_name(self) -> None:
        backend = TreeBackend(
            (element((1, 2), "Include subfolders", automation_id="chkSubfolders"),)
        )
        discovery = await UiaAdapter(backend).discover(
            request(name="", automation_id="chkSubfolders")
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH)
        self.assertIn("automation_id_exact", discovery.chosen.reasons)

    async def test_control_type_filters_out_the_lookalike(self) -> None:
        backend = TreeBackend(
            (
                element((1, 3), "Apply", control_type="Button", patterns=("InvokePattern",)),
                element((1, 4), "Apply", control_type="CheckBox"),
            )
        )
        discovery = await UiaAdapter(backend).discover(
            request(name="Apply", control_type="CheckBox")
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH)
        self.assertEqual(discovery.chosen.element.runtime_id, (1, 4))

    async def test_dialog_context_disambiguates_same_named_controls(self) -> None:
        backend = TreeBackend(
            (
                element((2, 1), "Remember me", ancestors=("Settings", "NovaProbe")),
                element((2, 2), "Remember me", ancestors=("Export", "NovaProbe")),
            )
        )
        discovery = await UiaAdapter(backend).discover(
            request(name="Remember me", context=("Export",))
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH)
        self.assertEqual(discovery.chosen.element.runtime_id, (2, 2))
        self.assertIn("context:Export", discovery.chosen.reasons)

    async def test_no_candidate_is_no_match_and_yields_no_target(self) -> None:
        backend = TreeBackend((element((3, 1), "Something else"),))
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.NO_MATCH)
        self.assertFalse(discovery.ok)
        self.assertIsNone(discovery.chosen)
        self.assertEqual(discovery.action_parameters(), {})
        self.assertEqual(backend.transport_events, [])

    async def test_two_equal_candidates_are_ambiguous_and_not_selected(self) -> None:
        backend = TreeBackend(
            (
                element((4, 1), "Include subfolders"),
                element((4, 2), "Include subfolders"),
            )
        )
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.AMBIGUOUS)
        self.assertFalse(discovery.ok)
        self.assertIsNone(discovery.chosen)
        self.assertEqual(len(discovery.candidates), 2)
        self.assertIn("must choose one", discovery.detail)
        self.assertEqual(discovery.action_parameters(), {})

    async def test_a_disabled_control_is_unsupported_not_clicked(self) -> None:
        backend = TreeBackend((element((5, 1), "Include subfolders", enabled=False),))
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNSUPPORTED)
        self.assertIn("disabled", discovery.detail)
        self.assertEqual(backend.transport_events, [])

    async def test_a_missing_pattern_is_unsupported_and_named(self) -> None:
        backend = TreeBackend((element((6, 1), "Include subfolders"),))
        discovery = await UiaAdapter(backend).discover(
            request(operation=UiaOperation.SET_VALUE)
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNSUPPORTED)
        self.assertIn("ValuePattern", discovery.detail)
        self.assertIn("TogglePattern", discovery.detail)

    async def test_a_request_with_no_selector_never_touches_the_tree(self) -> None:
        backend = TreeBackend((element((7, 1), "anything"),))
        discovery = await UiaAdapter(backend).discover(request(name=""))
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNSUPPORTED)
        self.assertEqual(backend.calls, [])
        self.assertEqual(backend.transport_events, [])

    async def test_missing_backend_is_unavailable(self) -> None:
        discovery = await UiaAdapter(None).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNAVAILABLE)
        self.assertFalse(discovery.ok)

    async def test_unavailable_backend_is_unavailable(self) -> None:
        backend = TreeBackend((element((8, 1), "Include subfolders"),), available=False)
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNAVAILABLE)
        self.assertEqual(backend.calls, [])

    async def test_foreign_only_tree_is_refused_not_empty(self) -> None:
        backend = TreeBackend(
            (
                element((9, 1), "Include subfolders", pid=OTHER_PID, top_level=OTHER_WINDOW),
            )
        )
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.REFUSED)
        self.assertIn("another process", discovery.detail)
        self.assertEqual(discovery.rejected[0]["reason"], "foreign_window")

    async def test_changed_element_before_return_is_stale(self) -> None:
        backend = TreeBackend(
            (element((10, 1), "Include subfolders"),),
            before_second=lambda snapshot: tuple(
                replace(item, runtime_id=(10, 99)) for item in snapshot
            ),
        )
        discovery = await UiaAdapter(backend).discover(request())
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.STALE)
        self.assertFalse(discovery.ok)
        self.assertEqual(discovery.action_parameters(), {})

    async def test_a_hung_tree_read_is_unavailable_within_the_bound(self) -> None:
        backend = TreeBackend((element((11, 1), "Include subfolders"),), delay_seconds=0.5)
        adapter = UiaAdapter(backend, timeout_seconds=0.05)
        started = time.monotonic()
        discovery = await asyncio.wait_for(adapter.discover(request()), timeout=5)
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNAVAILABLE)
        self.assertIn("abandoned, not killed", discovery.detail)

    def test_ranking_is_additive_and_explainable(self) -> None:
        candidates, rejected = rank_candidates(
            request(context=("Export",)),
            (
                element((12, 1), "Include subfolders", automation_id="chk"),
                element((12, 2), "Include subfolders", ancestors=("Other",)),
            ),
        )
        self.assertEqual(rejected, ())
        self.assertEqual(candidates[0].element.runtime_id, (12, 1))
        self.assertGreater(candidates[0].score, candidates[1].score)
        self.assertIn("context:Export", candidates[0].reasons)
        # The runner-up keeps its own evidence: the score is explained, and a
        # control is never preferred without a recorded reason.
        self.assertNotIn("context:Export", candidates[1].reasons)
        self.assertIn("name_exact", candidates[1].reasons)


class DiscoveryActionPathTests(unittest.IsolatedAsyncioTestCase):
    """The controller must re-validate independently of discovery."""

    def _discover_action(self, **parameters: Any) -> DesktopAction:
        base: dict[str, Any] = {
            "window_handle": WINDOW,
            "window_pid": PID,
            "name": "Include subfolders",
            "operation": "toggle",
        }
        base.update(parameters)
        return DesktopAction(
            type=DesktopActionType.UIA_DISCOVER,
            target="Include subfolders",
            description="Discover the checkbox",
            parameters=base,
        )

    async def test_discovery_returns_addressing_parameters_for_the_action(self) -> None:
        backend = TreeBackend((element((13, 1), "Include subfolders", automation_id="chk"),))
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        output = await runner.run(self._discover_action())
        self.assertEqual(output["containment"], "uia")
        self.assertEqual(output["keyboard_events"], 0)
        self.assertEqual(output["discovery"]["outcome"], "unique_match")
        self.assertEqual(output["action_parameters"]["window_handle"], WINDOW)
        self.assertEqual(output["action_parameters"]["automation_id"], "chk")
        # Discovery only inspects: one full read plus a selector-scoped
        # reacquisition, and no pattern call at all.
        self.assertEqual(backend.calls, ["enumerate", "resolve"])
        self.assertEqual(backend.transport_events, [])

    async def test_ambiguous_discovery_raises_before_any_dispatch(self) -> None:
        backend = TreeBackend(
            (
                element((14, 1), "Include subfolders"),
                element((14, 2), "Include subfolders"),
            )
        )
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        with self.assertRaises(UiaContainmentError) as raised:
            await runner.run(self._discover_action())
        record = raised.exception.dispatch_record
        self.assertEqual(record["discovery"]["outcome"], "ambiguous")
        self.assertEqual(record["keyboard_events"], 0)
        self.assertEqual(backend.transport_events, [])

    async def test_all_four_operations_use_the_discovery_result(self) -> None:
        cases = (
            (DesktopActionType.UIA_SET_VALUE, "set_value", "ValuePattern", "uia.SetValue"),
            (DesktopActionType.UIA_INVOKE, "invoke", "InvokePattern", "uia.Invoke"),
            (
                DesktopActionType.UIA_SELECT,
                "select",
                "SelectionItemPattern",
                "uia.Select",
            ),
            (DesktopActionType.UIA_TOGGLE, "toggle", "TogglePattern", "uia.Toggle"),
        )
        for action_type, operation, pattern, event in cases:
            with self.subTest(operation=operation):
                backend = TreeBackend(
                    (element((15, 1), "Include subfolders", patterns=(pattern,)),)
                )
                runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
                discovered = await runner.run(
                    self._discover_action(operation=operation)
                )
                action = DesktopAction(
                    type=action_type,
                    target="Include subfolders",
                    description=f"{operation} the checkbox",
                    parameters={**discovered["action_parameters"], "text": "typed"},
                )
                result = await runner.run(action)
                self.assertEqual(result["containment"], "uia")
                self.assertTrue(result["guaranteed"])
                self.assertEqual(result["keyboard_events"], 0)
                self.assertEqual(result["uia"]["operation"], operation)
                self.assertEqual(backend.transport_events, [event])

    async def test_a_tampered_window_is_refused_by_the_controller(self) -> None:
        backend = TreeBackend((element((16, 1), "Include subfolders", automation_id="chk"),))
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        # The discovery parameters are edited to point at another window: the
        # control belongs to WINDOW, so the ownership check must refuse it.
        action = DesktopAction(
            type=DesktopActionType.UIA_TOGGLE,
            target="Include subfolders",
            description="Toggle with tampered identity",
            parameters={
                "window_handle": OTHER_WINDOW,
                "window_pid": PID,
                "automation_id": "chk",
                "element_name": "Include subfolders",
            },
        )
        with self.assertRaises(UiaContainmentError) as raised:
            await runner.run(action)
        self.assertIn("ownership_mismatch", str(raised.exception))
        self.assertEqual(backend.transport_events, [])

    async def test_a_stale_target_cannot_execute(self) -> None:
        backend = TreeBackend(
            (element((17, 1), "Include subfolders", automation_id="chk"),),
            stale_after_first_resolve=True,
        )
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        discovered = await runner.run(self._discover_action())
        action = DesktopAction(
            type=DesktopActionType.UIA_TOGGLE,
            target="Include subfolders",
            description="Toggle the checkbox",
            parameters=dict(discovered["action_parameters"]),
        )
        with self.assertRaises(UiaContainmentError) as raised:
            await runner.run(action)
        self.assertIn("stale_element", str(raised.exception))
        self.assertEqual(backend.transport_events, [])


class DiscoveryUpstreamTests(unittest.IsolatedAsyncioTestCase):
    """The typed interface the agentic action layer exposes to producers."""

    async def test_the_action_engine_discovers_and_acts_through_the_same_path(self) -> None:
        backend = TreeBackend((element((18, 1), "Include subfolders", automation_id="chk"),))
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        engine = ActionEngine(desktop_runner=runner)
        outcome = await engine.uia_action(
            "Include subfolders",
            operation="toggle",
            window_handle=WINDOW,
            window_pid=PID,
        )
        self.assertTrue(outcome.success, outcome.detail)
        self.assertEqual(outcome.action, "uia_toggle")
        self.assertEqual(outcome.output["containment"], "uia")
        self.assertEqual(backend.transport_events, ["uia.Toggle"])

    async def test_the_action_engine_does_not_turn_ambiguity_into_success(self) -> None:
        backend = TreeBackend(
            (
                element((19, 1), "Include subfolders"),
                element((19, 2), "Include subfolders"),
            )
        )
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        engine = ActionEngine(desktop_runner=runner)
        outcome = await engine.uia_action(
            "Include subfolders",
            operation="toggle",
            window_handle=WINDOW,
            window_pid=PID,
        )
        self.assertFalse(outcome.success)
        self.assertIn("ambiguous", outcome.detail)
        self.assertEqual(backend.transport_events, [])

    async def test_a_missing_control_is_not_reported_as_completed(self) -> None:
        backend = TreeBackend((element((20, 1), "Something else"),))
        runner = LocalDesktopRunner(windows_type_paste=True, uia_backend=backend)
        outcome = await ActionEngine(desktop_runner=runner).discover_element(
            "Include subfolders", window_handle=WINDOW, window_pid=PID
        )
        self.assertFalse(outcome.success)
        self.assertIn("no control", outcome.detail.lower())
        self.assertEqual(backend.transport_events, [])

    async def test_discovery_without_a_bound_window_is_refused(self) -> None:
        engine = ActionEngine(desktop_runner=TreeBackend(()))
        outcome = await engine.discover_element(
            "Include subfolders", window_handle=0, window_pid=0
        )
        self.assertFalse(outcome.success)
        self.assertIn("authorized window", outcome.detail)

    async def test_an_unsupported_operation_is_refused(self) -> None:
        engine = ActionEngine(desktop_runner=TreeBackend(()))
        outcome = await engine.uia_action(
            "Include subfolders",
            operation="click",
            window_handle=WINDOW,
            window_pid=PID,
        )
        self.assertFalse(outcome.success)
        self.assertIn("Unsupported", outcome.detail)

    def test_the_session_profile_stays_blocked_alongside_discovery(self) -> None:
        # Discovery does not create a containment claim for arbitrary apps: the
        # isolated-session profile is unchanged by this work.
        report = IsolatedSessionAdapter(transport=None, platform_name="Windows").feasibility()
        self.assertFalse(report["supported"])


if __name__ == "__main__":
    unittest.main()

"""Phase 29 #5: the plan/execute path binds input to the window it opened.

The 2026-12-05 wrong-app paste happened because ``/desktop/plan`` never carried
the launched window's handle/pid into the following type/press steps, leaving
only the "some foreground window has a title" check. These tests pin the fix:
every input step after an open is bound, an open without a verified identity
refuses the input rather than falling back to focus, and the keyboard path
re-checks the bound identity immediately before the first key.

No test here sends real input; the runners are recorded stubs.
"""

from __future__ import annotations

import sys
import unittest
from dataclasses import dataclass
from typing import Any, Mapping

from novacontrol.core.security import ApprovalDecision, ApprovalRequest
from novacontrol.desktop.controller import (
    DesktopAutomationController,
    LocalDesktopRunner,
    TargetingError,
)
from novacontrol.desktop.containment import Identity
from novacontrol.desktop.models import DesktopActionStatus, DesktopWorkflow

OPEN_VERIFIED = {
    "adapter": "local-desktop",
    "pid": 0,
    "target": "cmd",
    "resolved": "cmd.exe",
    "verified": True,
    "window": "Command Prompt",
    "window_handle": 111,
    "window_pid": 222,
    "verification": "Window appeared: Command Prompt",
}


class AllowGateway:
    async def request_approval(self, request: ApprovalRequest) -> ApprovalDecision:
        return ApprovalDecision(request_id=request.action, approved=True, decided_by="test")


class RecordingRunner(LocalDesktopRunner):
    """A runner whose OS-facing steps record instead of acting."""

    def __init__(self, open_output: Mapping[str, Any] | None = None) -> None:
        self.open_output = dict(open_output if open_output is not None else OPEN_VERIFIED)
        self.typed: list[dict[str, Any]] = []
        self.pressed: list[dict[str, Any]] = []

    async def _open_application(self, target: str) -> Mapping[str, Any]:
        return dict(self.open_output)

    async def _type_text(self, text: str, **parameters: Any) -> Mapping[str, Any]:
        self.typed.append({"text": text, **parameters})
        return {"adapter": "local-desktop", "action": "type_text", "text": text, "verified": True}

    async def _keyboard_shortcut(self, shortcut: str, **parameters: Any) -> Mapping[str, Any]:
        self.pressed.append({"shortcut": shortcut, **parameters})
        return {"adapter": "local-desktop", "action": "keyboard_shortcut", "shortcut": shortcut}


def _controller(runner: LocalDesktopRunner) -> DesktopAutomationController:
    return DesktopAutomationController(approval_gateway=AllowGateway(), runner=runner)


def _chain(*workflows: DesktopWorkflow) -> DesktopWorkflow:
    actions = tuple(action for workflow in workflows for action in workflow.actions)
    return DesktopWorkflow(name="chain", actions=actions)


class WorkflowBindingTests(unittest.IsolatedAsyncioTestCase):
    async def test_typing_after_open_carries_the_launched_identity(self) -> None:
        runner = RecordingRunner()
        controller = _controller(runner)
        results = await controller.execute_workflow(
            _chain(controller.plan_open_application("cmd"), controller.plan_type_text("dir"))
        )

        self.assertEqual([r.status for r in results], [DesktopActionStatus.COMPLETED] * 2)
        self.assertEqual(runner.typed[0]["expect_handle"], 111)
        self.assertEqual(runner.typed[0]["expect_pid"], 222)

    async def test_pressing_a_key_after_open_carries_the_launched_identity(self) -> None:
        runner = RecordingRunner()
        controller = _controller(runner)
        results = await controller.execute_workflow(
            _chain(controller.plan_open_application("cmd"), controller.plan_keyboard_shortcut("enter"))
        )

        self.assertEqual(results[-1].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(runner.pressed[0]["expect_handle"], 111)
        self.assertEqual(runner.pressed[0]["expect_pid"], 222)

    async def test_open_without_identity_refuses_the_next_input_step(self) -> None:
        unverified = dict(OPEN_VERIFIED)
        unverified.pop("window_handle")
        unverified.pop("window_pid")
        unverified["verified"] = None
        runner = RecordingRunner(unverified)
        controller = _controller(runner)
        results = await controller.execute_workflow(
            _chain(controller.plan_open_application("cmd"), controller.plan_type_text("dir"))
        )

        self.assertEqual(results[0].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(results[1].status, DesktopActionStatus.FAILED)
        self.assertIn("never identified", results[1].error or "")
        self.assertEqual(results[1].output["targeting"], "unverified")
        self.assertEqual(results[1].output["input_events"], 0)
        self.assertEqual(runner.typed, [], "no input may be dispatched to an unidentified window")

    async def test_the_latest_open_rebinds_later_steps(self) -> None:
        runner = RecordingRunner()
        controller = _controller(runner)
        second = dict(OPEN_VERIFIED, window="Notepad", window_handle=333, window_pid=444)
        original = runner._open_application

        async def open_in_order(target: str) -> Mapping[str, Any]:
            if target == "notepad":
                return dict(second)
            return await original(target)

        runner._open_application = open_in_order  # type: ignore[method-assign]
        results = await controller.execute_workflow(
            _chain(
                controller.plan_open_application("cmd"),
                controller.plan_open_application("notepad"),
                controller.plan_type_text("hello"),
            )
        )

        self.assertEqual(results[-1].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(runner.typed[0]["expect_handle"], 333)
        self.assertEqual(runner.typed[0]["expect_pid"], 444)

    async def test_standalone_typing_keeps_its_focus_intent_unbound(self) -> None:
        # "type hello" with no app named is a dictation into the user's current
        # window; it carries no target, so no identity is invented for it.
        runner = RecordingRunner()
        controller = _controller(runner)
        results = await controller.execute_workflow(controller.plan_type_text("hello"))

        self.assertEqual(results[0].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(runner.typed[0]["expect_handle"], 0)
        self.assertEqual(runner.typed[0]["expect_pid"], 0)


@dataclass
class _Guard:
    presses: list[str]
    releases: list[str]

    async def __aenter__(self) -> "_Guard":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def press_key(self, key: str) -> None:
        self.presses.append(key)

    async def release_key(self, key: str) -> None:
        self.releases.append(key)


class KeyboardIdentityGateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        if not sys.platform.startswith("win"):
            self.skipTest("the foreground gate is Windows-only")

    def _runner(self, foreground: Identity | None) -> LocalDesktopRunner:
        runner = LocalDesktopRunner()
        guard = _Guard([], [])

        async def identity() -> Identity | None:
            return foreground

        runner._foreground_identity = identity  # type: ignore[method-assign]
        runner._guard = lambda: guard  # type: ignore[method-assign]
        runner._test_guard = guard  # type: ignore[attr-defined]
        return runner

    async def test_matching_identity_presses(self) -> None:
        runner = self._runner(Identity(555, 666))
        output = await runner._keyboard_shortcut("enter", expect_handle=555, expect_pid=666)

        self.assertEqual(output["keys"], ["enter"])
        self.assertEqual(runner._test_guard.presses, ["enter"])  # type: ignore[attr-defined]

    async def test_same_pid_but_a_different_window_is_refused(self) -> None:
        runner = self._runner(Identity(999, 666))
        with self.assertRaises(TargetingError) as raised:
            await runner._keyboard_shortcut("enter", expect_handle=555, expect_pid=666)

        self.assertEqual(raised.exception.dispatch_record["observed_identity"], [999, 666])
        self.assertEqual(raised.exception.dispatch_record["input_events"], 0)
        self.assertEqual(runner._test_guard.presses, [])  # type: ignore[attr-defined]

    async def test_a_closed_target_is_refused(self) -> None:
        runner = self._runner(None)
        with self.assertRaises(TargetingError) as raised:
            await runner._keyboard_shortcut("enter", expect_handle=555, expect_pid=666)

        self.assertIsNone(raised.exception.dispatch_record["observed_identity"])
        self.assertEqual(runner._test_guard.presses, [])  # type: ignore[attr-defined]

    async def test_an_unbound_shortcut_keeps_the_old_focus_behavior(self) -> None:
        runner = self._runner(Identity(999, 666))
        await runner._keyboard_shortcut("enter")
        self.assertEqual(runner._test_guard.presses, ["enter"])  # type: ignore[attr-defined]


class WindowIdentityProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_records_carry_the_handle_and_pid(self) -> None:
        runner = LocalDesktopRunner()

        async def fake(script: str, timeout: float = 10) -> str:
            self.assertIn("MainWindowHandle", script)
            return "cmd|55|4242|Command Prompt\n"

        runner._powershell = fake  # type: ignore[method-assign]
        records = await runner._window_records()

        self.assertEqual(
            records, [{"name": "cmd", "title": "Command Prompt", "handle": 4242, "pid": 55}]
        )

    async def test_unreadable_probe_is_none_not_a_guess(self) -> None:
        runner = LocalDesktopRunner()

        async def fake(script: str, timeout: float = 10) -> str:
            raise RuntimeError("probe failed")

        runner._powershell = fake  # type: ignore[method-assign]
        self.assertIsNone(await runner._window_records())

    async def test_wait_for_window_identify_attaches_identity(self) -> None:
        runner = LocalDesktopRunner()

        async def records() -> list[dict[str, Any]]:
            return [{"name": "cmd", "title": "Command Prompt", "handle": 4242, "pid": 55}]

        runner._window_records = records  # type: ignore[method-assign]
        match = await runner._wait_for_window("cmd", timeout_seconds=0.1, identify=True)

        self.assertEqual(match, {"window": "Command Prompt", "handle": 4242, "pid": 55})

    async def test_a_reused_title_is_not_the_new_window(self) -> None:
        # Two Git CMD windows are identical as 'name|title' strings; the handle
        # is what distinguishes the one this launch created from the old one.
        runner = LocalDesktopRunner()
        snapshots = [
            [
                {"name": "cmd", "title": "Git CMD", "handle": 111, "pid": 10},
                {"name": "cmd", "title": "Git CMD", "handle": 222, "pid": 20},
            ],
            [
                {"name": "cmd", "title": "Git CMD", "handle": 111, "pid": 10},
                {"name": "cmd", "title": "Git CMD", "handle": 222, "pid": 20},
                {"name": "cmd", "title": "Git CMD", "handle": 333, "pid": 30},
            ],
        ]
        calls = {"n": 0}

        async def records() -> list[dict[str, Any]]:
            index = min(calls["n"], len(snapshots) - 1)
            calls["n"] += 1
            return snapshots[index]

        runner._window_records = records  # type: ignore[method-assign]
        match = await runner._wait_for_window(
            "cmd", timeout_seconds=0.6, identify=True, exclude_handles={111, 222}
        )

        self.assertEqual(match, {"window": "Git CMD", "handle": 333, "pid": 30})

"""Tests for desktop automation: controller, runner, events, models."""

from __future__ import annotations

import ast
import asyncio
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from conftest import AllowGateway
from novacontrol.core.events import Event, EventBus
from novacontrol.desktop import (
    DesktopAction,
    DesktopActionStatus,
    DesktopActionType,
    DesktopAutomationController,
    DesktopAutomationModule,
    InMemoryAutomationAuditLog,
    LocalDesktopRunner,
    NoopDesktopRunner,
)
from novacontrol.desktop.capture import (
    CaptureResult,
    PersistentScreenCapture,
    looks_like_png,
)
from novacontrol.desktop.controller import parse_desktop_command


# A stand-in for the capture HOST that speaks the worker's line protocol. It is
# plain Python, so the protocol, the restart and the cleanup are all testable on
# any OS — nothing here touches a real screen or needs PowerShell.
_FAKE_CAPTURE_HOST = r'''
import os, sys

die_after = int(sys.argv[1]) if len(sys.argv) > 1 else 0
out = sys.stdout
out.write("ready 800x600\n")
out.flush()
count = 0
while True:
    line = sys.stdin.readline()
    if not line:
        break
    line = line.strip()
    if not line:
        continue
    if line == "exit":
        break
    if line == "stats":
        out.write("stats 4096 12\n")
        out.flush()
        continue
    count += 1
    if die_after and count > die_after:
        os._exit(3)
    with open(line, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + str(count).encode())
    out.write("ok 7 %d 800x600\n" % os.path.getsize(line))
    out.flush()
'''

# A host whose FIRST kind of request is slow enough to be cancelled mid-flight:
# the reply still lands on the pipe afterwards, which is exactly how a naive
# exchange reads someone else's answer.
#: A host that prints its banner LATE, so a cancellation reliably lands inside
#: the startup handshake (the case that used to leave an unread banner behind).
_LATE_BANNER_HOST = r'''
import os, sys, time
time.sleep(0.8)
sys.stdout.write("ready 800x600\n")
sys.stdout.flush()
while True:
    line = sys.stdin.readline()
    if not line:
        break
    line = line.strip()
    if not line:
        continue
    if line == "exit":
        break
    with open(line, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\nAFTER")
    sys.stdout.write("ok 7 %d 800x600\n" % os.path.getsize(line))
    sys.stdout.flush()
'''

#: A host that answers every command with its own banner: the reply-shape case.
_JUNK_REPLY_HOST = r'''
import sys
sys.stdout.write("ready 800x600\n")
sys.stdout.flush()
while True:
    line = sys.stdin.readline()
    if not line:
        break
    if line.strip() == "exit":
        break
    sys.stdout.write("ready 800x600\n")
    sys.stdout.flush()
'''

_SLOW_CAPTURE_HOST = r'''
import os, sys, time
out = sys.stdout
out.write("ready 800x600\n")
out.flush()
while True:
    line = sys.stdin.readline()
    if not line:
        break
    line = line.strip()
    if not line:
        continue
    if line == "exit":
        break
    payload = b"AFTER"
    if "slow" in line:
        payload = b"SLOW"
        time.sleep(0.5)
    with open(line, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + payload)
    out.write("ok 7 %d 800x600\n" % os.path.getsize(line))
    out.flush()
'''

# A host that becomes ready and then ignores stdin entirely (no `exit` handler).
_DEAF_CAPTURE_HOST = (
    "import sys, time; sys.stdout.write('ready 4x4\\n'); sys.stdout.flush(); time.sleep(60)"
)


def _python_command(code: str, *args: str) -> str:
    return " ".join(shlex.quote(item) for item in (sys.executable, "-c", code, *args))


class RecordingRunner:
    def __init__(self):
        self.actions = []

    async def run(self, action):
        self.actions.append(action)
        return {"ran": action.type.value, "target": action.target}


# ---------------------------------------------------------------------------
# Table-driven controller plan methods
# ---------------------------------------------------------------------------

PLAN_METHODS: list[tuple[str, dict, str, DesktopActionType]] = [
    ("screenshot", {"save_path": "/tmp/test.png"}, "Take screenshot", DesktopActionType.TAKE_SCREENSHOT),
    ("system_info", {}, "System information", DesktopActionType.SYSTEM_INFO),
    ("list_files", {"directory": "/tmp", "recursive": True}, "List files", DesktopActionType.LIST_FILES),
    ("keyboard_shortcut", {"shortcut": "ctrl+c"}, "Keyboard shortcut", DesktopActionType.KEYBOARD_SHORTCUT),
    ("open_application", {"application": "notepad"}, "Open notepad", DesktopActionType.OPEN_APPLICATION),
    ("execute_script", {"command": "echo hello"}, "Execute script", DesktopActionType.EXECUTE_SCRIPT),
]


class DesktopControllerPlanTests(unittest.IsolatedAsyncioTestCase):
    """Table-driven: each plan method is one subTest."""

    def test_plan_methods(self) -> None:
        controller = DesktopAutomationController()
        for name, kwargs, expected_name, expected_type in PLAN_METHODS:
            with self.subTest(method=name):
                method = getattr(controller, f"plan_{name}")
                workflow = method(**kwargs)
                self.assertEqual(workflow.name, expected_name)
                self.assertEqual(workflow.actions[0].type, expected_type)


# ---------------------------------------------------------------------------
# Approval and audit
# ---------------------------------------------------------------------------

class DesktopApprovalTests(unittest.IsolatedAsyncioTestCase):

    async def test_default_controller_denies_execution(self) -> None:
        controller = DesktopAutomationController()
        results = await controller.execute_workflow(controller.plan_open_application("Code"))
        self.assertEqual(results[0].status, DesktopActionStatus.DENIED)

    async def test_approved_controller_runs_and_audits(self) -> None:
        audit = InMemoryAutomationAuditLog()
        runner = RecordingRunner()
        controller = DesktopAutomationController(
            approval_gateway=AllowGateway(), runner=runner, audit_log=audit,
        )
        results = await controller.execute_workflow(controller.plan_execute_script("echo hello"))
        audit_entries = await audit.read()

        self.assertEqual(results[0].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(runner.actions[0].target, "echo hello")
        self.assertEqual(audit_entries[0].action_id, results[0].action_id)
        self.assertEqual(audit_entries[0].status, "completed")
        datetime.fromisoformat(audit_entries[0].recorded_at)  # timestamped trace

    async def test_denied_action_is_audited_with_timestamp(self) -> None:
        """Denials are traced too — the default gateway refuses before any run."""
        audit = InMemoryAutomationAuditLog()
        controller = DesktopAutomationController(runner=RecordingRunner(), audit_log=audit)
        results = await controller.execute_workflow(controller.plan_open_application("Code"))
        entries = await audit.read()

        self.assertEqual(results[0].status, DesktopActionStatus.DENIED)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].status, "denied")
        datetime.fromisoformat(entries[0].recorded_at)

    async def test_local_runner_executes_script(self) -> None:
        controller = DesktopAutomationController(
            approval_gateway=AllowGateway(),
            runner=LocalDesktopRunner(command_timeout_seconds=5),
        )
        command = _python_command("print('phase21')")
        results = await controller.execute_workflow(controller.plan_execute_script(command))
        self.assertEqual(results[0].status, DesktopActionStatus.COMPLETED)
        self.assertEqual(results[0].output["adapter"], "local-desktop")
        self.assertEqual(results[0].output["exit_code"], 0)
        self.assertIn("phase21", results[0].output["stdout"])


# ---------------------------------------------------------------------------
# Command safety: exec-without-a-shell is the injection boundary
# ---------------------------------------------------------------------------

class DesktopCommandSafetyTests(unittest.IsolatedAsyncioTestCase):
    """Shell metacharacters are inert because commands run via create_subprocess_exec
    (never through a shell) after shlex.split turns them into literal argv tokens."""

    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    async def _execute(self, command: str) -> dict:
        controller = DesktopAutomationController(
            approval_gateway=AllowGateway(),
            runner=LocalDesktopRunner(command_timeout_seconds=10),
        )
        workflow = controller.plan_execute_script(command, working_directory=str(self.tmpdir))
        results = await controller.execute_workflow(workflow)
        self.assertEqual(results[0].status, DesktopActionStatus.COMPLETED)
        return dict(results[0].output)

    async def test_redirection_never_creates_files(self) -> None:
        """> / >> / 2> are literal argv, so no file is ever created."""
        marker = self.tmpdir / "marker.txt"
        command = _python_command("print('safe')")
        for redirect in ("> marker.txt", ">> marker.txt", "2> marker.txt"):
            with self.subTest(redirect=redirect):
                output = await self._execute(f"{command} {redirect}")
                self.assertEqual(output["exit_code"], 0)
                self.assertFalse(marker.exists(), f"redirection created file: {redirect}")

    async def test_command_chaining_never_runs_second_program(self) -> None:
        """A second program after ; / && / | must not execute without a shell."""
        marker = self.tmpdir / "PWNED.txt"
        second = _python_command(
            "import pathlib; pathlib.Path('PWNED.txt').write_text('pwned')"
        )
        first = _python_command("print('safe')")
        for separator in (" ; ", " && ", " | "):
            with self.subTest(separator=separator.strip()):
                output = await self._execute(f"{first}{separator}{second}")
                self.assertEqual(output["exit_code"], 0)
                self.assertFalse(marker.exists(), f"second program ran via: {separator}")

    async def test_legitimate_commands_with_metacharacters_still_run(self) -> None:
        """Text that merely contains shell metacharacters is safe and must not be rejected."""
        cases = [
            (
                _python_command("import sys; print(sys.argv[1])", "price is $5 and {fine}"),
                "price is $5 and {fine}",
            ),
            (
                _python_command("import sys; print(sys.argv[1])", "a | b & c > d"),
                "a | b & c > d",
            ),
            (_python_command("print('semi;colon ok')"), "semi;colon ok"),
            (_python_command("print('brackets () [] {} ok')"), "brackets () [] {} ok"),
        ]
        for command, expected in cases:
            with self.subTest(command=command):
                output = await self._execute(command)
                self.assertEqual(output["exit_code"], 0, output.get("stderr"))
                self.assertIn(expected, output["stdout"])


# ---------------------------------------------------------------------------
# No-shell source contract: catches a refactor reintroducing shell=True
# ---------------------------------------------------------------------------

class DesktopNoShellInvariantTests(unittest.TestCase):
    """The behavioral tests above catch hostile payloads; this one catches the plumbing.

    If a future refactor reintroduces a shell — shell=True on any subprocess launch,
    create_subprocess_shell, or os.system/os.popen — the module no longer runs commands
    as literal argv tokens and this source-level contract fails at the offending line.
    """

    def setUp(self) -> None:
        from novacontrol.desktop import controller as desktop_controller

        self.source = Path(desktop_controller.__file__).read_text(encoding="utf-8")
        self.tree = ast.parse(self.source)

    def test_no_shell_launch_is_reintroduced(self) -> None:
        from conftest import shell_launch_offenders

        offenders = shell_launch_offenders(self.source)
        self.assertEqual(offenders, [], "Shell launch reintroduced in desktop/controller.py: " + "; ".join(offenders))

    def test_execute_script_keeps_shlex_and_exec_form(self) -> None:
        """The command boundary still splits into literal argv and launches exec-form.

        AST-based so comments (like the invariant note that mentions shlex.split)
        cannot mask removal of the actual call.
        """
        fn = next(
            (
                n
                for n in ast.walk(self.tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "_execute_script"
            ),
            None,
        )
        self.assertIsNotNone(fn, "_execute_script must exist")
        calls = [node for node in ast.walk(fn) if isinstance(node, ast.Call)]
        has_shlex_split = any(
            isinstance(call.func, ast.Attribute)
            and call.func.attr == "split"
            and isinstance(call.func.value, ast.Name)
            and call.func.value.id == "shlex"
            for call in calls
        )
        has_exec_form = any(
            (
                isinstance(call.func, ast.Attribute) and call.func.attr == "create_subprocess_exec"
            )
            or (isinstance(call.func, ast.Name) and call.func.id == "create_subprocess_exec")
            for call in calls
        )
        self.assertTrue(has_shlex_split, "_execute_script no longer calls shlex.split")
        self.assertTrue(has_exec_form, "_execute_script no longer launches via create_subprocess_exec")


# ---------------------------------------------------------------------------
# File operations
# ---------------------------------------------------------------------------

class DesktopFileOpsTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    async def test_organize_files(self) -> None:
        (self.tmpdir / "notes.txt").write_text("notes")
        (self.tmpdir / "image.png").write_text("image")
        action = DesktopAction(
            type=DesktopActionType.ORGANIZE_FILES,
            target=str(self.tmpdir),
            description="Move text files.",
            parameters={"extension": ".txt", "destination": "texts"},
        )
        output = await LocalDesktopRunner().run(action)
        self.assertEqual(output["moved_count"], 1)
        self.assertTrue((self.tmpdir / "texts" / "notes.txt").exists())
        self.assertTrue((self.tmpdir / "image.png").exists())

    async def test_plan_file_organization(self) -> None:
        controller = DesktopAutomationController()
        workflow = controller.plan_file_organization("downloads", {".pdf": "documents"})
        self.assertEqual(workflow.actions[0].parameters["destination"], "documents")

    async def test_list_files(self) -> None:
        (self.tmpdir / "a.txt").write_text("hello")
        (self.tmpdir / "b.txt").write_text("world")
        (self.tmpdir / "sub").mkdir()
        (self.tmpdir / "sub" / "c.txt").write_text("nested")

        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.LIST_FILES, target=str(self.tmpdir), description="List",
        ))
        self.assertEqual(result["action"], "list_files")
        self.assertEqual(result["count"], 3)

    async def test_list_files_not_recursive(self) -> None:
        (self.tmpdir / "a.txt").write_text("hello")
        (self.tmpdir / "sub").mkdir()
        (self.tmpdir / "sub" / "b.txt").write_text("nested")

        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.LIST_FILES, target=str(self.tmpdir), description="List",
            parameters={"recursive": False},
        ))
        self.assertEqual(result["count"], 2)

    async def test_list_files_with_pattern(self) -> None:
        (self.tmpdir / "a.txt").write_text("hello")
        (self.tmpdir / "b.py").write_text("world")

        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.LIST_FILES, target=str(self.tmpdir), description="List",
            parameters={"pattern": "*.txt"},
        ))
        self.assertEqual(result["count"], 1)

    async def test_read_file(self) -> None:
        test_file = self.tmpdir / "test.txt"
        test_file.write_text("Hello, world!")

        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.READ_FILE, target=str(test_file), description="Read",
        ))
        self.assertEqual(result["action"], "read_file")
        self.assertEqual(result["content"], "Hello, world!")
        self.assertFalse(result["truncated"])

    async def test_read_file_missing(self) -> None:
        with self.assertRaises(FileNotFoundError):
            await LocalDesktopRunner().run(DesktopAction(
                type=DesktopActionType.READ_FILE,
                target=str(self.tmpdir / "missing.txt"),
                description="Read",
            ))

    async def test_write_file(self) -> None:
        test_file = self.tmpdir / "output.txt"
        await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.WRITE_FILE, target=str(test_file),
            description="Write", parameters={"content": "Test content"},
        ))
        self.assertEqual(test_file.read_text(), "Test content")

    async def test_write_file_creates_dirs(self) -> None:
        test_file = self.tmpdir / "deep" / "nested" / "file.txt"
        await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.WRITE_FILE, target=str(test_file),
            description="Write", parameters={"content": "nested"},
        ))
        self.assertTrue(test_file.exists())
        self.assertEqual(test_file.read_text(), "nested")


# ---------------------------------------------------------------------------
# System operations
# ---------------------------------------------------------------------------

class DesktopSystemOpsTests(unittest.IsolatedAsyncioTestCase):

    async def test_system_info(self) -> None:
        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.SYSTEM_INFO, target="system", description="Info",
        ))
        self.assertEqual(result["action"], "system_info")
        self.assertIn("platform", result)
        self.assertIn("python", result)

    async def test_list_processes(self) -> None:
        result = await LocalDesktopRunner().run(DesktopAction(
            type=DesktopActionType.LIST_PROCESSES, target="processes", description="List",
        ))
        self.assertEqual(result["action"], "list_processes")
        self.assertGreater(result["count"], 0)

    async def test_noop_runner_does_not_execute(self) -> None:
        result = await NoopDesktopRunner().run(DesktopAction(
            type=DesktopActionType.OPEN_APPLICATION, target="notepad", description="Open",
        ))
        self.assertIn("would_run", result)
        self.assertEqual(result["would_run"]["type"], "open_application")


# ---------------------------------------------------------------------------
# Module events
# ---------------------------------------------------------------------------

class DesktopModuleTests(unittest.IsolatedAsyncioTestCase):

    async def test_module_emits_planned_and_denied_events(self) -> None:
        bus = EventBus()
        module = DesktopAutomationModule(DesktopAutomationController())
        planned, denied = [], []

        async def cap_planned(e: Event): planned.append(e)
        async def cap_denied(e: Event): denied.append(e)

        await bus.subscribe("desktop.workflow_planned", cap_planned)
        await bus.subscribe("desktop.workflow_denied", cap_denied)
        await module.start(bus)
        await bus.publish(Event(
            type="desktop.workflow_requested",
            payload={"workflow_type": "open_application", "application": "Code", "execute": True},
        ))
        self.assertEqual(planned[0].payload["name"], "Open Code")
        self.assertEqual(denied[0].payload["results"][0]["status"], "denied")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class DesktopModelTests(unittest.IsolatedAsyncioTestCase):

    def test_action_types(self) -> None:
        types = {
            "close_application", "take_screenshot", "list_processes",
            "list_files", "read_file", "write_file", "system_info", "keyboard_shortcut",
        }
        for t in types:
            self.assertIsNotNone(getattr(DesktopActionType, t.upper(), None))

    def test_action_to_dict(self) -> None:
        action = DesktopAction(
            type=DesktopActionType.SYSTEM_INFO, target="system",
            description="Info", parameters={"key": "value"},
        )
        d = action.to_dict()
        self.assertEqual(d["type"], "system_info")
        self.assertEqual(d["parameters"]["key"], "value")

    def test_workflow_to_dict(self) -> None:
        from novacontrol.desktop import DesktopWorkflow
        workflow = DesktopWorkflow(name="Test", actions=(
            DesktopAction(type=DesktopActionType.READ_FILE, target="/tmp/test", description="Read"),
        ))
        d = workflow.to_dict()
        self.assertEqual(d["name"], "Test")
        self.assertEqual(len(d["actions"]), 1)


class ProcessIdentityProbeTests(unittest.IsolatedAsyncioTestCase):
    """A host that cannot read a pid says so; it never claims the process exited."""

    async def test_a_host_without_the_probe_raises_instead_of_reporting_gone(self) -> None:
        runner = LocalDesktopRunner()
        with mock.patch("novacontrol.desktop.controller.sys.platform", "linux"):
            with self.assertRaises(RuntimeError):
                await runner.process_identity(4321)

    async def test_an_unusable_pid_is_still_none_not_an_error(self) -> None:
        runner = LocalDesktopRunner()
        self.assertIsNone(await runner.process_identity(0))
        self.assertIsNone(await runner.process_identity("not-a-pid"))


# ---------------------------------------------------------------------------
# Post-execution verification (JARVIS must not report success that never happened)
# ---------------------------------------------------------------------------

class ProbingRunner(LocalDesktopRunner):
    """LocalDesktopRunner with the OS probes stubbed so tests never touch the desktop."""

    def __init__(self, window_lines=None, type_verification=None, after_launch_lines=None):
        super().__init__(windows_type_paste=True)
        self._probe_lines = window_lines
        self._type_verification = type_verification
        self._after_launch_lines = after_launch_lines
        self.launched = False
        self.pasted = None

    def appear(self, lines):
        """Simulate a window becoming visible after a launch."""
        self._probe_lines = list(lines)

    async def _launch_open(self, target: str) -> int:
        self.launched = True
        if self._after_launch_lines is not None:
            self._probe_lines = list(self._after_launch_lines)
        return 1234

    async def _window_lines(self):
        return self._probe_lines

    async def _window_records(self):
        if self._probe_lines is None:
            return None
        records = []
        for index, line in enumerate(self._probe_lines):
            name, _, title = line.partition("|")
            records.append(
                {"name": name, "title": title, "handle": 7000 + index, "pid": 1234}
            )
        return records

    async def _stage_and_paste_windows(self, text: str, *, bound=None) -> None:
        self.pasted = text

    async def _verify_type_windows(self, text: str):
        return self._type_verification


class DesktopVerificationTests(unittest.IsolatedAsyncioTestCase):
    """Open and type actions are verified before success; unverifiable probes skip."""

    def test_window_stem_and_matching(self) -> None:
        from novacontrol.desktop.controller import _window_matches, _window_stem
        self.assertEqual(_window_stem("notepad"), "notepad")
        self.assertEqual(_window_stem(r"C:\Windows\notepad.exe"), "notepad")
        self.assertEqual(_window_stem("Visual Studio Code"), "visual studio code")
        self.assertTrue(_window_matches("Notepad", "Untitled - Notepad", "notepad"))
        self.assertTrue(_window_matches("explorer", "C:\\Users\\me\\Documents", "documents"))
        self.assertFalse(_window_matches("explorer", "This PC", "notepad"))

    def test_window_stems_include_default_browsers_for_http_launches(self) -> None:
        from novacontrol.desktop.controller import _window_matches, _window_stems

        # "Open the browser" launches a neutral http URL through the protocol
        # handler, so the window belongs to the user's default browser.
        stems = _window_stems("the browser", "http://localhost")
        self.assertIn("chrome", stems)
        self.assertIn("msedge", stems)
        self.assertTrue(any(_window_matches("chrome", "New Tab - Google Chrome", s) for s in stems))
        self.assertTrue(any(_window_matches("msedge", "Bing - Microsoft Edge", s) for s in stems))
        # https URLs passed directly get the same treatment.
        url_stems = _window_stems("example.com", "https://example.com")
        self.assertIn("firefox", url_stems)
        # A steam:// launch must NOT verify against a browser window.
        steam_stems = _window_stems("steam", "steam://open/main")
        self.assertNotIn("chrome", steam_stems)
        self.assertFalse(any(_window_matches("chrome", "New Tab - Google Chrome", s) for s in steam_stems))

    def test_resolve_strips_articles_and_knows_the_browser(self) -> None:
        from novacontrol.desktop.controller import LocalDesktopRunner

        resolve = LocalDesktopRunner._resolve_app_target
        # Articles are stripped before lookup: "the notepad" == "notepad".
        # (Only true articles — "my computer" is itself an alias key.)
        self.assertEqual(resolve("the notepad"), resolve("notepad"))
        self.assertEqual(resolve("my computer"), "explorer.exe")
        # The browser is the user's default: launch a neutral http URL through
        # the OS protocol handler instead of failing to find an app named that.
        self.assertTrue(resolve("the browser").startswith("http://"))
        self.assertTrue(resolve("web browser").startswith("http://"))

    async def test_open_reports_verified_when_window_appears(self) -> None:
        runner = ProbingRunner(
            window_lines=[], after_launch_lines=["Notepad|Untitled - Notepad"]
        )
        output = await runner._open_application("notepad")
        self.assertTrue(runner.launched)
        self.assertTrue(output["verified"])
        self.assertEqual(output["window"], "Untitled - Notepad")
        self.assertIn("Window appeared", output["verification"])

    async def test_open_does_not_reuse_a_preexisting_window(self) -> None:
        """A launch is not verified by an unrelated document already on screen.

        This is the live defect that typed into an existing Notepad document:
        the old verifier matched any window whose title contained the app name.
        """
        runner = ProbingRunner(window_lines=["Notepad|start.bat - Notepad"])
        with self.assertRaisesRegex(Exception, "no window appeared"):
            await runner._open_application("notepad")

    async def test_open_fails_when_no_window_appears(self) -> None:
        runner = ProbingRunner(window_lines=[])
        with self.assertRaisesRegex(Exception, "no window appeared"):
            await runner._open_application("notepad")

    async def test_open_skips_when_probe_unavailable(self) -> None:
        runner = ProbingRunner(window_lines=None)
        output = await runner._open_application("notepad")
        self.assertIsNone(output["verified"])

    async def test_type_reports_verified_when_paste_landed(self) -> None:
        runner = ProbingRunner(type_verification={
            "clipboard_match": True, "focused_window": True, "window_title": "Untitled - Notepad",
        })
        output = await runner._type_text("hello world")
        self.assertEqual(runner.pasted, "hello world")
        self.assertTrue(output["verified"])
        self.assertTrue(output["verification"]["clipboard_staged"])
        self.assertEqual(output["verification"]["focused_window"], "Untitled - Notepad")

    async def test_type_fails_when_clipboard_staging_mismatches(self) -> None:
        runner = ProbingRunner(type_verification={
            "clipboard_match": False, "focused_window": True, "window_title": "Untitled - Notepad",
        })
        with self.assertRaisesRegex(Exception, "clipboard"):
            await runner._type_text("hello")

    async def test_type_fails_when_no_window_is_focused(self) -> None:
        runner = ProbingRunner(type_verification={
            "clipboard_match": True, "focused_window": False, "window_title": "",
        })
        with self.assertRaisesRegex(Exception, "no window is focused"):
            await runner._type_text("hello")

    async def test_type_skips_when_probe_unavailable(self) -> None:
        runner = ProbingRunner(type_verification=None)
        output = await runner._type_text("hello")
        self.assertIsNone(output["verified"])

    async def test_controller_reports_failed_when_verification_fails(self) -> None:
        """A launch that never shows a window must not surface as success."""
        runner = ProbingRunner(window_lines=[])
        controller = DesktopAutomationController(approval_gateway=AllowGateway(), runner=runner)
        results = await controller.execute_workflow(controller.plan_open_application("notepad"))
        self.assertEqual(results[0].status, DesktopActionStatus.FAILED)
        self.assertIn("no window appeared", results[0].error)


class WhatsAppMessageTests(unittest.TestCase):
    """"open whatsapp and text 'mom' 'running late'" must be a real draft plan."""

    def test_quoted_chain_opens_whatsapp_then_drafts(self) -> None:
        steps = parse_desktop_command("open whatsapp and text 'mom' 'running late'")
        self.assertEqual(
            [(step.kind, step.target) for step in steps],
            [("open", "whatsapp"), ("message", "mom")],
        )
        self.assertEqual(steps[1].text, "running late")

    def test_saying_form_and_implicit_open(self) -> None:
        steps = parse_desktop_command("text mom saying running late")
        self.assertEqual([step.kind for step in steps], ["open", "message"])
        self.assertEqual(steps[0].target, "whatsapp")
        self.assertEqual((steps[1].target, steps[1].text), ("mom", "running late"))

    def test_send_a_message_to_phrasing(self) -> None:
        steps = parse_desktop_command("open whatsapp and send a message to ravi kumar saying on my way")
        self.assertEqual(steps[-1].kind, "message")
        self.assertEqual(steps[-1].target, "ravi kumar")
        self.assertEqual(steps[-1].text, "on my way")

    def test_phone_anchored_text_stays_on_the_phone_path(self) -> None:
        steps = parse_desktop_command("text mom on my phone saying hi")
        self.assertFalse(any(step.kind == "message" for step in steps))

    def test_another_app_drafts_in_that_app_not_whatsapp(self) -> None:
        steps = parse_desktop_command("open telegram and text mom hi")
        self.assertEqual([step.target for step in steps if step.kind == "open"], ["telegram"])
        self.assertEqual((steps[-1].kind, steps[-1].app), ("message", "telegram"))

    def test_plan_never_sends_and_shows_the_draft_step(self) -> None:
        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, descriptions, _ = controller.plan_command("open whatsapp and text 'mom' 'running late'")
        self.assertEqual(
            [action.type for action in workflow.actions],
            [DesktopActionType.OPEN_APPLICATION, DesktopActionType.COMPOSE_MESSAGE],
        )
        draft = workflow.actions[1]
        self.assertEqual(draft.target, "mom")
        self.assertEqual(draft.parameters["message"], "running late")
        self.assertEqual(draft.parameters["app"], "whatsapp")
        self.assertIn("sends immediately", descriptions[1])

    def test_a_number_addresses_the_exact_chat(self) -> None:
        self.assertEqual(LocalDesktopRunner._whatsapp_number("+91 70131 73263"), "917013173263")
        self.assertEqual(LocalDesktopRunner._whatsapp_number("mom"), "")
        uri = LocalDesktopRunner._whatsapp_send_uri("917013173263", "running late!")
        self.assertTrue(uri.startswith("whatsapp://send?phone=917013173263&text="))
        self.assertIn("running%20late%21", uri)


    def test_a_subject_is_carried_into_a_mail_draft(self) -> None:
        steps = parse_desktop_command("open gmail and mail hi using subject testing to bob@example.com")
        self.assertEqual(steps[0].target, "gmail")
        self.assertEqual(steps[-1].kind, "message")
        self.assertEqual(steps[-1].target, "bob@example.com")
        self.assertEqual(steps[-1].text, "hi")
        self.assertEqual(steps[-1].subject, "testing")
        self.assertEqual(steps[-1].app, "gmail")

    def test_a_subject_reaches_the_mailto_link(self) -> None:
        self.assertEqual(
            LocalDesktopRunner._compose_uri("mail", "bob@example.com", "hi", "testing"),
            "mailto:bob%40example.com?subject=testing&body=hi",
        )

    def test_gmail_composes_on_the_web_page_not_a_mailto_chooser(self) -> None:
        uri = LocalDesktopRunner._compose_uri("gmail", "bob@example.com", "hi", "testing")
        self.assertTrue(uri.startswith("https://mail.google.com/mail/?view=cm"))
        self.assertIn("to=bob%40example.com", uri)
        self.assertIn("su=testing", uri)
        self.assertIn("body=hi", uri)
        self.assertNotIn("mailto:", uri)


class ComposeAcrossAppsTests(unittest.TestCase):
    """Compose is app-generic and punctuation-tolerant, not WhatsApp-only."""

    def test_trailing_sentence_punctuation_is_not_part_of_a_target(self) -> None:
        steps = parse_desktop_command("open chrome.")
        self.assertEqual([(step.kind, step.target) for step in steps], [("open", "chrome")])
        steps = parse_desktop_command("open chrome. and take a screenshot.")
        self.assertEqual(steps[0].target, "chrome")
        self.assertEqual(steps[-1].kind, "screenshot")

    def test_voice_style_punctuation_still_opens_the_app(self) -> None:
        for phrase in ("open chrome.", "Open Chrome.", "open chrome!", "open chrome, please."):
            with self.subTest(phrase=phrase):
                steps = parse_desktop_command(phrase)
                self.assertEqual(steps[0].kind, "open")
                self.assertEqual(steps[0].target, "chrome")

    def test_compose_in_gmail_uses_that_app(self) -> None:
        steps = parse_desktop_command("open gmail and compose an email to bob saying hello")
        self.assertEqual(steps[0].kind, "open")
        self.assertEqual(steps[0].target, "gmail")
        self.assertEqual((steps[-1].kind, steps[-1].target, steps[-1].text), ("message", "bob", "hello"))
        self.assertEqual(steps[-1].app, "gmail")

    def test_a_named_app_overrides_the_default(self) -> None:
        steps = parse_desktop_command("text mom on telegram saying running late")
        self.assertEqual(steps[-1].app, "telegram")
        self.assertEqual((steps[-1].target, steps[-1].text), ("mom", "running late"))

    def test_plan_keeps_the_app_and_never_sends(self) -> None:
        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, descriptions, _ = controller.plan_command("open gmail and compose an email to bob saying hello")
        self.assertEqual(
            [action.type for action in workflow.actions],
            [DesktopActionType.OPEN_APPLICATION, DesktopActionType.COMPOSE_MESSAGE],
        )
        self.assertEqual(workflow.actions[1].parameters["app"], "gmail")
        self.assertEqual(workflow.actions[1].parameters["message"], "hello")
        self.assertIn("gmail", descriptions[1].lower())

    def test_a_compose_link_is_declared_data_not_a_code_branch(self) -> None:
        self.assertEqual(
            LocalDesktopRunner._compose_uri("mail", "bob@example.com", "hello there"),
            "mailto:bob%40example.com?body=hello%20there",
        )
        self.assertIn(
            "whatsapp://send?phone=917013173263",
            LocalDesktopRunner._compose_uri("whatsapp", "917013173263", "hi"),
        )
        self.assertEqual(LocalDesktopRunner._compose_uri("slack", "bob", "hi"), "")


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# J.A.R.V.I.S desktop fixes: in-tab web search + app alias registry
# ---------------------------------------------------------------------------

class JarvisDesktopCommandTests(unittest.TestCase):
    """\"open chrome and search for cats\" must search IN the browser tab, and
    spoken app names (steam, mail, settings, ...) must resolve to launchable
    targets instead of falling into `cmd /c start <name>`."""

    def test_open_then_search_plans_a_web_search_in_that_browser(self) -> None:
        from novacontrol.desktop.controller import (
            DesktopAutomationController,
            parse_desktop_command,
        )
        from novacontrol.desktop.models import DesktopActionType

        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, descriptions, _ = controller.plan_command("open chrome and search for cats")
        kinds = [action.type for action in workflow.actions]
        self.assertEqual(kinds, [DesktopActionType.OPEN_APPLICATION, DesktopActionType.WEB_SEARCH])
        search_action = workflow.actions[1]
        self.assertEqual(search_action.target, "cats")
        self.assertEqual(search_action.parameters.get("browser"), "chrome")

    def test_search_query_keeps_words_joined_by_and(self) -> None:
        from novacontrol.desktop.controller import parse_desktop_command

        steps = parse_desktop_command("open chrome and search for cats and dogs")
        self.assertEqual(steps[-1].kind, "search")
        self.assertEqual(steps[-1].text, "cats and dogs")

    def test_multi_step_chain_splits_type_and_press(self) -> None:
        from novacontrol.desktop.controller import parse_desktop_command

        steps = parse_desktop_command("open notepad and type hello world and press enter")
        self.assertEqual(
            [(step.kind, step.text) for step in steps],
            [("open", "hello world" and ""), ("type", "hello world"), ("press", "enter")],
        )
        # First step opens notepad, not types it.
        self.assertEqual(steps[0].kind, "open")
        self.assertEqual(steps[0].target, "notepad")

    def test_edge_browser_search_targets_that_browser(self) -> None:
        from novacontrol.desktop.controller import DesktopAutomationController
        from novacontrol.desktop.models import DesktopActionType

        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, _, _ = controller.plan_command("open edge and search for trains")
        self.assertEqual(workflow.actions[1].type, DesktopActionType.WEB_SEARCH)
        self.assertEqual(workflow.actions[1].parameters.get("browser"), "msedge")

    def test_standalone_search_is_a_web_search_not_execute_script(self) -> None:
        from novacontrol.desktop.controller import DesktopAutomationController
        from novacontrol.desktop.models import DesktopActionType

        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, _, _ = controller.plan_command("search for latest news on mars")
        self.assertEqual(workflow.actions[0].type, DesktopActionType.WEB_SEARCH)
        self.assertEqual(workflow.actions[0].target, "latest news on mars")

    def test_app_aliases_resolve_to_launchable_targets(self) -> None:
        from novacontrol.desktop.controller import LocalDesktopRunner

        resolve = LocalDesktopRunner._resolve_app_target
        self.assertEqual(resolve("steam"), "steam://open/main")
        self.assertEqual(resolve("mail"), "mailto:")
        self.assertEqual(resolve("settings"), "ms-settings:")
        self.assertEqual(resolve("notepad"), "notepad.exe")
        self.assertEqual(resolve("calculator"), "calc.exe")
        # Known apps resolve to a launchable target (alias, Start Menu .lnk,
        # App Paths exe, or UWP shell: target) — anything beats a raw name.
        resolved_vscode = resolve("visual studio code")
        self.assertTrue(
            resolved_vscode == "visual studio code"
            or "visual studio code" in resolved_vscode.lower(),
            f"VS Code should resolve or pass through, got {resolved_vscode!r}",
        )
        # Paths and explicit file names always pass through untouched.
        self.assertEqual(resolve("C:/Games/SomeGame.exe"), "C:/Games/SomeGame.exe")

    def test_index_lookup_matches_exact_whole_word_and_shortest(self) -> None:
        from novacontrol.desktop.controller import _index_lookup

        index = {
            "visual studio code": "VSCode.lnk",
            "google chrome": "Chrome.lnk",
            "chrome canary": "ChromeCanary.lnk",
        }
        # Whole-word: 'code' finds VS Code; a raw substring search would have
        # no way to prefer it over longer names deterministically.
        self.assertEqual(_index_lookup(index, "code"), "VSCode.lnk")
        # 'chrome' matches two entries; the shortest name wins.
        self.assertEqual(_index_lookup(index, "chrome"), "Chrome.lnk")
        self.assertIsNone(_index_lookup(index, "totally unknown app"))
        self.assertIsNone(_index_lookup(index, ""))

    def test_loose_spoken_folder_names_are_not_swallowed_as_apps(self) -> None:
        from novacontrol.desktop.controller import parse_desktop_command

        # 'open the games folder' must plan an OPEN_FOLDER (searched on disk at
        # execution), not an app launch of the literal string 'the games folder'.
        steps = parse_desktop_command("open the games folder")
        self.assertEqual(steps[0].kind, "open_folder")
        self.assertEqual(steps[0].target, "games")
        steps = parse_desktop_command("open my projects folder")
        self.assertEqual(steps[0].kind, "open_folder")
        self.assertEqual(steps[0].target, "projects")
        # In-app sections stay navigation, not folder searches.
        steps = parse_desktop_command("open steam and go to library")
        self.assertEqual(steps[0].kind, "open")

    def test_a_named_project_opens_as_a_folder_not_an_app(self) -> None:
        """"open my NovaControl project" is a folder, under another name.

        A project is named in prose, never by extension, so without its own
        pattern the app branch reads the whole phrase as a program called
        "my novacontrol project" and tries to launch it.
        """
        from novacontrol.desktop.controller import parse_desktop_command

        steps = parse_desktop_command("open my NovaControl project")
        self.assertEqual(steps[0].kind, "open_folder")
        # The parser folds case before matching, and the on-disk folder search
        # compares whole words, so the lowercased name still finds the folder.
        self.assertEqual(steps[0].target, "novacontrol")

    def test_a_named_app_closes_through_the_window_close_step(self) -> None:
        """"close chrome" must be a graceful window close, not a shell command.

        The fallback planned an EXECUTE_SCRIPT of the whole sentence, so
        approving "close chrome" would have run "close chrome" in a shell. A
        named close belongs to the same STOP_APP step "stop that" already uses.
        """
        from novacontrol.desktop.controller import (
            DesktopAutomationController,
            parse_desktop_command,
        )
        from novacontrol.desktop.models import DesktopActionType

        for phrase in ("close chrome", "quit notepad", "exit spotify", "stop steam"):
            with self.subTest(command=phrase):
                steps = parse_desktop_command(phrase)
                self.assertEqual([step.kind for step in steps], ["stop"])
                self.assertEqual(steps[0].target, phrase.split()[-1])
        # A bare 'close it' still means the last app, not an app called 'it'.
        self.assertEqual(parse_desktop_command("close it")[0].target, "")
        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, _, _ = controller.plan_command("close chrome")
        self.assertEqual(workflow.actions[0].type, DesktopActionType.STOP_APP)
        self.assertEqual(workflow.actions[0].target, "chrome")
        steps = parse_desktop_command("open the report project")
        self.assertEqual(steps[0].kind, "open_folder")
        self.assertEqual(steps[0].target, "report")
        # A bare "open my project" names nothing, so it must not become a
        # folder called "my" — there is no target to act on.
        bare = parse_desktop_command("open my project")
        self.assertFalse(
            any(step.kind == "open_folder" and step.target.strip().lower() == "my" for step in bare)
        )

    def test_resolve_folder_searches_temp_roots(self) -> None:
        """Spoken folder names resolve across the search roots by whole-word match."""
        import unittest.mock

        from novacontrol.desktop.controller import _resolve_folder

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "D-Games").mkdir()
            (base / "Projects").mkdir()
            with unittest.mock.patch(
                "novacontrol.desktop.controller._folder_search_roots", return_value=[base]
            ):
                self.assertEqual(Path(_resolve_folder("games")).name, "D-Games")
                self.assertEqual(Path(_resolve_folder("projects")).name, "Projects")
                # Unknown names resolve to the CWD-relative literal path (no
                # wrong folder opens; the file manager reports it as missing).
                self.assertEqual(
                    _resolve_folder("no such folder xyz"),
                    str(Path("no such folder xyz").resolve()),
                )

    def test_window_launch_command_routes_uwp_and_uri_targets(self) -> None:
        """Pure routing contract, platform-independent: shell:AppsFolder targets
        launch through explorer (cmd start opens them as folders); URI schemes
        and plain exes go through `cmd /c start` so the OS registries resolve
        protocol handlers and file associations."""
        from novacontrol.desktop.controller import _window_launch_command

        self.assertEqual(
            _window_launch_command("shell:AppsFolder\\App_abc!App"),
            ["explorer", "shell:AppsFolder\\App_abc!App"],
        )
        self.assertEqual(_window_launch_command("steam://open/main"), ["cmd", "/c", "start", "", "steam://open/main"])
        self.assertEqual(_window_launch_command("notepad.exe"), ["cmd", "/c", "start", "", "notepad.exe"])

    def test_launch_open_uses_explorer_for_uwp_shell_targets(self) -> None:
        """shell:AppsFolder targets go through explorer, not cmd start."""
        import subprocess as sp
        import unittest.mock

        runner = LocalDesktopRunner()
        captured = {}
        real_popen = sp.Popen  # captured BEFORE the module attribute is patched

        def fake_popen(args, **kwargs):
            captured["args"] = list(args)
            return real_popen([sys.executable, "-c", "pass"], stdout=sp.DEVNULL)

        async def run():
            with unittest.mock.patch.object(
                LocalDesktopRunner, "_resolve_app_target",
                staticmethod(lambda t: "shell:AppsFolder\\App_abc!App"),
            ), unittest.mock.patch(
                "sys.platform", "win32"
            ), unittest.mock.patch(
                "novacontrol.desktop.controller.subprocess.Popen", side_effect=fake_popen
            ):
                return await runner._launch_open("microsoft store")

        asyncio.run(run())
        self.assertEqual(captured["args"][0], "explorer")
        self.assertEqual(captured["args"][1], "shell:AppsFolder\\App_abc!App")

    def test_a_path_launch_starts_an_exe_from_its_own_directory(self) -> None:
        """NF-23 measured defect: a path launched with the inherited cwd.

        Freedom Fighters resolves `Scenes\\` and its `.wav` bank beside the
        executable; started from the application's directory it exited in under
        a second with no window, and from its own directory it opens normally.
        Explorer's own behaviour — the executable's folder as the working
        directory — is therefore the contract for an `.exe` target.
        """
        import subprocess as sp
        import tempfile
        import unittest.mock

        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "Freedom.Exe"
            exe.write_bytes(b"MZ")
            runner = LocalDesktopRunner()
            captured: dict[str, object] = {}
            real_popen = sp.Popen

            def fake_popen(args, **kwargs):
                captured["args"] = list(args)
                captured["cwd"] = kwargs.get("cwd")
                return real_popen([sys.executable, "-c", "pass"], stdout=sp.DEVNULL)

            async def run():
                with unittest.mock.patch.object(
                    LocalDesktopRunner, "_resolve_app_target",
                    staticmethod(lambda t: str(exe)),
                ), unittest.mock.patch(
                    "sys.platform", "win32"
                ), unittest.mock.patch(
                    "novacontrol.desktop.controller.subprocess.Popen",
                    side_effect=fake_popen,
                ):
                    return await runner._launch_open("freedom fighters")

            asyncio.run(run())

        self.assertEqual(captured["cwd"], str(exe.parent))
        self.assertEqual(captured["args"], ["cmd", "/c", "start", "", str(exe)])

    def test_a_uri_launch_keeps_the_inherited_directory(self) -> None:
        """A URI (and any non-exe) target resolves its own directory."""
        import subprocess as sp
        import unittest.mock

        runner = LocalDesktopRunner()
        captured: dict[str, object] = {}
        real_popen = sp.Popen

        def fake_popen(args, **kwargs):
            captured["args"] = list(args)
            captured["cwd"] = kwargs.get("cwd")
            return real_popen([sys.executable, "-c", "pass"], stdout=sp.DEVNULL)

        async def run():
            with unittest.mock.patch.object(
                LocalDesktopRunner, "_resolve_app_target",
                staticmethod(lambda t: "steam://open/main"),
            ), unittest.mock.patch(
                "sys.platform", "win32"
            ), unittest.mock.patch(
                "novacontrol.desktop.controller.subprocess.Popen",
                side_effect=fake_popen,
            ):
                return await runner._launch_open("steam")

        asyncio.run(run())
        self.assertIsNone(captured["cwd"])
        self.assertEqual(captured["args"], ["cmd", "/c", "start", "", "steam://open/main"])

    def test_web_search_plan_carries_query(self) -> None:
        from novacontrol.desktop.controller import DesktopAutomationController
        from novacontrol.desktop.models import DesktopAction, DesktopActionType

        # Planner-level contract: one WEB_SEARCH action carrying the query.
        # (The runner's URL construction shells out and is exercised live.)
        workflow = DesktopAutomationController(runner=RecordingRunner()).plan_web_search("cats")
        action: DesktopAction = workflow.actions[0]
        self.assertEqual(action.type, DesktopActionType.WEB_SEARCH)
        self.assertEqual(action.target, "cats")
        # With no browser named, the parameter is omitted (default browser).
        self.assertNotIn("browser", action.parameters)


# ----------- In-app chains, vision clicks, stop, folders (JARVIS batch) --------

class DesktopChainParsingTests(unittest.TestCase):
    def test_steam_library_launch_chain(self):
        steps = parse_desktop_command("open steam and go to library and launch gta v")
        # A known game launches via steam://rungameid deep link (reliable);
        # a vision click is only the FALLBACK for unknown titles.
        self.assertEqual(
            [(s.kind, s.target, s.text) for s in steps],
            [("open", "steam", ""), ("navigate", "steam", "library"), ("game_launch", "gta v", "")],
        )

    def test_unknown_game_falls_back_to_vision_click(self):
        steps = parse_desktop_command("open steam and go to library and launch totally unknown game")
        self.assertEqual(steps[-1].kind, "click")
        self.assertIn("play totally unknown game", steps[-1].text)

    def test_stop_that_is_stop_step(self):
        for phrase in ("stop that", "stop", "stop everything"):
            steps = parse_desktop_command(phrase)
            self.assertEqual(len(steps), 1, phrase)
            self.assertEqual(steps[0].kind, "stop", phrase)

    def test_chain_ending_in_stop_carries_last_app(self):
        steps = parse_desktop_command("open notepad and type meeting notes and stop")
        self.assertEqual(steps[-1].kind, "stop")
        self.assertEqual(steps[-1].target, "notepad")

    def test_spoken_user_folder(self):
        steps = parse_desktop_command("open downloads")
        self.assertEqual(steps[0].kind, "open_folder")
        self.assertIn("Downloads", steps[0].target)

    def test_standalone_click_is_vision_click(self):
        steps = parse_desktop_command("click file")
        self.assertEqual(steps[0].kind, "click")
        self.assertEqual(steps[0].text, "file")

    def test_search_payload_with_and_stays_one_step(self):
        steps = parse_desktop_command("search for cats and dogs")
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0].kind, "search")
        self.assertEqual(steps[0].text, "cats and dogs")


class DesktopInAppPlanningTests(unittest.TestCase):
    def setUp(self):
        self.controller = DesktopAutomationController(runner=NoopDesktopRunner())

    def test_plan_app_navigate_uses_deep_link_parameters(self):
        workflow = self.controller.plan_app_navigate("steam", "library")
        action = workflow.actions[0]
        self.assertEqual(action.type.value, "app_navigate")
        self.assertEqual(action.parameters["app"], "steam")
        self.assertEqual(action.target, "library")

    def test_plan_vision_click_carries_label(self):
        workflow = self.controller.plan_vision_click("Library button")
        action = workflow.actions[0]
        self.assertEqual(action.type.value, "vision_click")
        self.assertEqual(action.target, "Library button")

    def test_plan_desktop_command_emits_navigate_and_game_launch_actions(self):
        workflow, descriptions, _first = self.controller.plan_command(
            "open steam and go to library and launch gta v"
        )
        kinds = [action.type.value for action in workflow.actions]
        self.assertIn("app_navigate", kinds)
        self.assertIn("game_launch", kinds)
        self.assertTrue(any("Launch" in description for description in descriptions))

    def test_plan_stop_emits_stop_app(self):
        workflow, _descriptions, _first = self.controller.plan_command("stop that")
        self.assertEqual(workflow.actions[0].type.value, "stop_app")


# ---------------------------------------------------------------------------
# Screen capture as a resource (game-control audit, Phase B)
# ---------------------------------------------------------------------------


def _fake_worker(*, die_after: int = 0, startup_timeout: float = 5.0) -> PersistentScreenCapture:
    """The persistent worker pointed at the Python protocol host."""
    return PersistentScreenCapture(
        program=sys.executable,
        arguments=("-u", "-c", _FAKE_CAPTURE_HOST, str(die_after)),
        startup_timeout=startup_timeout,
        frame_timeout=5.0,
        shutdown_grace=0.5,
    )


def _deaf_worker(*, startup_timeout: float = 5.0) -> PersistentScreenCapture:
    return PersistentScreenCapture(
        program=sys.executable,
        arguments=("-c", _DEAF_CAPTURE_HOST),
        startup_timeout=startup_timeout,
        frame_timeout=2.0,
        shutdown_grace=0.2,
    )


class CaptureWorkerProtocolTests(unittest.IsolatedAsyncioTestCase):
    """One host, many frames: the resource the audit's measurement argues for."""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.directory = Path(self._tmp.name)

    async def test_one_host_serves_every_frame(self) -> None:
        worker = _fake_worker()
        self.addCleanup(worker.aclose)
        first = await worker.capture(str(self.directory / "frame-0.png"))
        second = await worker.capture(str(self.directory / "frame-1.png"))
        third = await worker.capture(str(self.directory / "frame-2.png"))
        for result in (first, second, third):
            self.assertTrue(result.ok, result.error)
            self.assertTrue(result.persistent)
            self.assertEqual((result.width, result.height), (800, 600))
            self.assertEqual(result.elapsed_ms, 7)
            self.assertGreater(result.size_bytes, 0)
            self.assertTrue(looks_like_png(result.path))
        self.assertEqual(worker.spawns, 1, "a reusable resource must not respawn per frame")
        self.assertEqual(worker.frames, 3)
        self.assertEqual(worker.size, (800, 600))
        # Each frame really was written by that request, not handed back stale.
        payloads = {(self.directory / f"frame-{i}.png").read_bytes() for i in range(3)}
        self.assertEqual(len(payloads), 3)

    async def test_a_dead_host_is_restarted_once_transparently(self) -> None:
        worker = _fake_worker(die_after=1)
        self.addCleanup(worker.aclose)
        first = await worker.capture(str(self.directory / "a.png"))
        self.assertTrue(first.ok, first.error)
        second = await worker.capture(str(self.directory / "b.png"))
        self.assertTrue(second.ok, second.error)
        self.assertEqual(worker.spawns, 2, "the second frame must come from a fresh host")
        self.assertEqual(worker.frames, 2)

    async def test_a_host_that_never_becomes_ready_is_reported_never_raised(self) -> None:
        worker = PersistentScreenCapture(
            program=sys.executable,
            arguments=("-c", "import time; time.sleep(30)"),
            startup_timeout=0.4,
            frame_timeout=2.0,
            shutdown_grace=0.2,
        )
        result = await worker.capture(str(self.directory / "never.png"))
        self.assertFalse(result.ok)
        self.assertIn("ready", result.error)
        self.assertFalse(worker.running, "a host that never became ready must not be left behind")
        self.assertFalse((self.directory / "never.png").exists())

    async def test_cleanup_terminates_a_host_that_ignores_exit(self) -> None:
        worker = _deaf_worker()
        self.assertTrue(await worker.ensure_started())
        process = worker._process
        self.assertIsNotNone(process)
        await worker.aclose()
        self.assertFalse(worker.running, "shutdown must not leave the capture host alive")
        # Second close is a no-op, not an error.
        await worker.aclose()
        self.assertFalse(worker.running)

    async def test_a_cancelled_exchange_cannot_answer_the_next_command(self) -> None:
        """The worker speaks request/reply, so a cancelled request leaves a stray
        reply behind. The next command must never read it as its own answer —
        that is how a cancelled capture makes the following ``find`` report the
        previous window (observed live as a session that could not re-validate).
        """
        worker = PersistentScreenCapture(
            program=sys.executable,
            arguments=("-u", "-c", _SLOW_CAPTURE_HOST),
            startup_timeout=5.0,
            frame_timeout=5.0,
            shutdown_grace=0.2,
        )
        self.addCleanup(worker.aclose)
        cancelled_path = self.directory / "slow-request.png"
        in_flight = asyncio.create_task(worker.capture(str(cancelled_path)))
        await asyncio.sleep(0.15)
        in_flight.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await in_flight
        # Let the abandoned reply arrive, so it really is waiting on the pipe.
        await asyncio.sleep(0.8)
        following = await worker.capture(str(self.directory / "following.png"))
        self.assertTrue(following.ok, following.error)
        written = (self.directory / "following.png").read_bytes()
        self.assertIn(b"AFTER", written, "the next command read the cancelled request's reply")
        self.assertEqual(worker.spawns, 2, "a desynchronised worker must be restarted")

    async def test_a_cancelled_startup_cannot_answer_the_next_command(self) -> None:
        """Cancelled mid-handshake, the host's banner is still unread on the pipe.

        Live shape of the failure: a capture cancelled during startup left the
        worker running with ``ready 800x600`` unread, and the next capture read
        that banner as its own reply -- ``ValueError: invalid literal for
        int() with base 10: '800x600'`` from the frame parser, which failed that
        capture and every observation after it.
        """
        worker = PersistentScreenCapture(
            program=sys.executable,
            arguments=("-u", "-c", _LATE_BANNER_HOST),
            startup_timeout=5.0,
            frame_timeout=5.0,
            shutdown_grace=0.2,
        )
        self.addCleanup(worker.aclose)
        in_flight = asyncio.create_task(worker.capture(str(self.directory / "startup.png")))
        # Wait for the host to EXIST before cancelling, so the cancellation is
        # always inside the startup handshake and never before the spawn.
        for _ in range(1000):
            if worker.spawns:
                break
            await asyncio.sleep(0.01)
        self.assertEqual(worker.spawns, 1, "the host never started")
        in_flight.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await in_flight
        following = await worker.capture(str(self.directory / "following.png"))
        self.assertTrue(following.ok, following.error)
        self.assertIn(b"AFTER", (self.directory / "following.png").read_bytes())
        self.assertEqual(
            worker.spawns, 2, "a half-started host must be replaced, never reused"
        )

    async def test_a_reply_that_is_not_a_frame_fails_closed(self) -> None:
        """A desynchronised pipe is a FAILED frame, never a zero-sized success."""
        worker = PersistentScreenCapture(
            program=sys.executable,
            arguments=("-u", "-c", _JUNK_REPLY_HOST),
            startup_timeout=5.0,
            frame_timeout=5.0,
            shutdown_grace=0.2,
        )
        self.addCleanup(worker.aclose)
        result = await worker.capture(str(self.directory / "junk.png"))
        self.assertFalse(result.ok, "a banner read as a frame must not be a frame")
        self.assertIn("unexpected reply", result.error)
        self.assertFalse((self.directory / "junk.png").exists())

    async def test_stats_report_the_hosts_own_resource_use(self) -> None:
        worker = _fake_worker()
        self.addCleanup(worker.aclose)
        stats = await worker.stats()
        self.assertEqual(stats.working_set_bytes, 4096)
        self.assertEqual(stats.cpu_ms, 12)


class SpawnedHelpersCreateNoConsoleWindowTests(unittest.IsolatedAsyncioTestCase):
    """A console flashed by a helper takes the foreground from the guarded target.

    Observed live: the capture worker started on a session's first frame, its
    new console window took focus, and the Guardian then DENIED the first
    approved key with "the target is not the foreground window" -- a refusal
    caused by the probe, not by the plan. Both helpers speak pipes, so neither
    needs a console at all.
    """

    async def test_the_capture_worker_is_spawned_without_a_console(self) -> None:
        stdout = asyncio.StreamReader()
        stdout.feed_data(b"ready 800x600\n")
        stdout.feed_eof()
        stderr = asyncio.StreamReader()
        stderr.feed_eof()

        class _Process:
            returncode = 0
            stdin = None

            def __init__(self) -> None:
                self.stdout = stdout
                self.stderr = stderr

        captured: dict[str, object] = {}

        async def fake_exec(*args: object, **kwargs: object) -> _Process:
            captured["args"] = args
            captured["kwargs"] = kwargs
            return _Process()

        worker = PersistentScreenCapture(arguments=("-NoProfile", "-Command", "noop"))
        self.addCleanup(worker.aclose)
        with mock.patch("asyncio.create_subprocess_exec", fake_exec):
            self.assertTrue(await worker.ensure_started())
        kwargs = captured["kwargs"]
        assert isinstance(kwargs, dict)
        self.assertEqual(
            kwargs.get("creationflags"), getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )

    async def test_window_probes_run_without_a_console(self) -> None:
        captured: dict[str, object] = {}

        class _Process:
            returncode = 0

            async def communicate(self) -> tuple[bytes, bytes]:
                return b"probe ok", b""

        async def fake_exec(*args: object, **kwargs: object) -> _Process:
            captured["kwargs"] = kwargs
            return _Process()

        runner = LocalDesktopRunner()
        with mock.patch("asyncio.create_subprocess_exec", fake_exec):
            output = await runner._powershell("Write-Output 'probe ok'")

        self.assertEqual(output, "probe ok")
        kwargs = captured["kwargs"]
        assert isinstance(kwargs, dict)
        self.assertEqual(
            kwargs.get("creationflags"), getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )


class FakeCapture:
    """A capture worker double the runner can be given instead of a real host."""

    def __init__(self, *, mode: str = "png", age_seconds: float = 0.0, ok: bool = True,
                 error: str = "", persistent: bool = True) -> None:
        self.mode = mode
        self.age_seconds = age_seconds
        self.ok = ok
        self.error = error
        self.persistent = persistent
        self.closed = 0
        self.requests: list[str] = []

    async def capture(self, path: str, **_: object) -> CaptureResult:
        self.requests.append(str(path))
        target = Path(path)
        if self.ok:
            if self.mode == "png":
                target.write_bytes(b"\x89PNG\r\n\x1a\n" + b"payload")
            elif self.mode == "garbage":
                target.write_bytes(b"definitely not an image")
            if self.age_seconds:
                stamp = time.time() - self.age_seconds
                os.utime(target, (stamp, stamp))
        return CaptureResult(
            ok=self.ok, path=str(target), error=self.error, persistent=self.persistent,
            size_bytes=target.stat().st_size if target.exists() else 0,
        )

    async def aclose(self) -> None:
        self.closed += 1


class ScreenshotEvidenceTests(unittest.IsolatedAsyncioTestCase):
    """Phase D: a screenshot task succeeds only on a FRESH, valid capture."""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.directory = Path(self._tmp.name)
        self.target = str(self.directory / "shot.png")

    async def _capture(self, capture: FakeCapture) -> dict:
        runner = LocalDesktopRunner(screen_capture=capture)
        result = await runner.run(DesktopAction(
            type=DesktopActionType.TAKE_SCREENSHOT,
            target="screenshot",
            description="Capture the screen.",
            parameters={"save_path": self.target},
        ))
        return dict(result)

    async def test_a_frame_written_now_is_fresh_and_verified(self) -> None:
        capture = FakeCapture()
        result = await self._capture(capture)
        self.assertTrue(result["fresh"], result)
        self.assertEqual(result["capture_mode"], "persistent")
        self.assertEqual(result["verification"], "fresh capture written during this call")
        self.assertEqual(result["size_bytes"], len(b"\x89PNG\r\n\x1a\n") + len(b"payload"))

    async def test_an_old_file_on_disk_is_not_a_capture(self) -> None:
        """The audit's weak check: 'the file exists' proves nothing."""
        result = await self._capture(FakeCapture(age_seconds=3600))
        self.assertTrue(result["exists"])
        self.assertFalse(result["fresh"], "an hour-old PNG is not this capture")

    async def test_a_file_that_is_not_a_png_is_not_a_capture(self) -> None:
        result = await self._capture(FakeCapture(mode="garbage"))
        self.assertTrue(result["exists"])
        self.assertFalse(result["fresh"])

    async def test_a_worker_that_writes_nothing_reports_the_reason(self) -> None:
        """A worker failure must not be silently rescued by the fallback arm."""
        capture = FakeCapture(ok=False, error="the screen capture produced no image")
        runner = LocalDesktopRunner(screen_capture=capture)

        async def no_fallback(path: str) -> None:
            return None

        runner._capture_screenshot_oneshot = no_fallback  # type: ignore[method-assign]
        result = dict(await runner.run(DesktopAction(
            type=DesktopActionType.TAKE_SCREENSHOT,
            target="screenshot",
            description="Capture the screen.",
            parameters={"save_path": self.target},
        )))
        self.assertFalse(result["fresh"])
        self.assertFalse(result["exists"])
        self.assertIn("no image", result["verification"])

    async def test_a_failed_worker_falls_back_to_the_one_shot_path(self) -> None:
        failed = FakeCapture(ok=False, error="worker unavailable")
        runner = LocalDesktopRunner(screen_capture=failed)
        calls: list[str] = []

        async def fake_oneshot(path: str) -> None:
            calls.append(path)
            Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + b"oneshot")

        runner._capture_screenshot_oneshot = fake_oneshot  # type: ignore[method-assign]
        result = await runner.run(DesktopAction(
            type=DesktopActionType.TAKE_SCREENSHOT,
            target="screenshot",
            description="Capture the screen.",
            parameters={"save_path": self.target},
        ))
        output = dict(result)
        self.assertEqual(calls, [self.target])
        self.assertEqual(output["capture_mode"], "oneshot")
        self.assertTrue(output["fresh"], output)

    async def test_an_untouched_file_at_the_path_is_not_a_capture(self) -> None:
        """The audit's exact case: the path already holds a frame from before."""
        Path(self.target).write_bytes(b"\x89PNG\r\n\x1a\n" + b"old frame")
        stamp = time.time() - 30
        os.utime(self.target, (stamp, stamp))
        runner = LocalDesktopRunner(
            screen_capture=FakeCapture(ok=False, error="worker unavailable")
        )

        async def no_fallback(path: str) -> None:
            return None

        runner._capture_screenshot_oneshot = no_fallback  # type: ignore[method-assign]
        result = dict(await runner.run(DesktopAction(
            type=DesktopActionType.TAKE_SCREENSHOT,
            target="screenshot",
            description="Capture the screen.",
            parameters={"save_path": self.target},
        )))
        self.assertTrue(result["exists"], "the stale file is still on disk...")
        self.assertFalse(result["fresh"], "...and must not be reported as a capture")
        self.assertFalse(result["freshness"]["file_written"])
        self.assertIn("not written by this capture", result["verification"])

    async def test_close_releases_the_capture_worker(self) -> None:
        capture = FakeCapture()
        runner = LocalDesktopRunner(screen_capture=capture)
        await runner.close()
        await runner.close()
        self.assertEqual(capture.closed, 2)
        self.assertEqual(capture.requests, [], "closing must not capture anything")



class FocusGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_compose_refuses_to_type_when_the_app_cannot_be_focused(self) -> None:
        from unittest.mock import AsyncMock, patch

        from novacontrol.desktop.controller import LocalDesktopRunner, VerificationError

        runner = LocalDesktopRunner()
        with patch.object(runner, "_focus_window", new=AsyncMock(return_value={"focused": False})):
            with self.assertRaises(VerificationError):
                await runner._compose_message("whatsapp", "saran", "mg")


class InAppSearchTests(unittest.TestCase):
    def test_search_after_an_open_stays_inside_that_app(self) -> None:
        steps = parse_desktop_command("open discord and search gta online server")
        self.assertEqual(
            [(step.kind, step.target) for step in steps],
            [("open", "discord"), ("app_search", "discord")],
        )
        self.assertEqual(steps[-1].text, "gta online server")

    def test_open_it_selects_the_first_result_instead_of_typing(self) -> None:
        steps = parse_desktop_command("open discord and search gta online server and open it")
        self.assertEqual([step.kind for step in steps], ["open", "app_search", "press"])
        self.assertEqual(steps[-1].text, "enter")

    def test_a_search_without_an_app_still_opens_the_browser(self) -> None:
        steps = parse_desktop_command("search gta online server")
        self.assertEqual([step.kind for step in steps], ["search"])

    def test_the_plan_carries_the_app_query_and_shortcut(self) -> None:
        from novacontrol.desktop.models import DesktopActionType

        controller = DesktopAutomationController(runner=RecordingRunner())
        workflow, descriptions, _ = controller.plan_command(
            "open discord and search gta online server"
        )
        self.assertEqual(
            [action.type for action in workflow.actions],
            [DesktopActionType.OPEN_APPLICATION, DesktopActionType.SEARCH_IN_APP],
        )
        search = workflow.actions[-1]
        self.assertEqual(search.parameters["app"], "discord")
        self.assertEqual(search.parameters["query"], "gta online server")
        self.assertEqual(search.parameters["shortcut"], "ctrl+f")
        self.assertIn("gta online server", descriptions[-1])


class SendAfterDraftTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_compose_presses_the_declared_send_key(self) -> None:
        from unittest.mock import AsyncMock, patch

        runner = LocalDesktopRunner()
        keys: list[str] = []

        async def fake_shortcut(shortcut: str):
            keys.append(shortcut)
            return {"shortcut": shortcut}

        async def fake_type(text: str, *, delay_ms: int = 30, expect: str = ""):
            return {"text": text, "verified": True}

        with patch.object(runner, "_focus_window", new=AsyncMock(return_value={"focused": True})), \
                patch.object(runner, "_keyboard_shortcut", new=fake_shortcut), \
                patch.object(runner, "_type_text", new=fake_type), \
                patch("novacontrol.desktop.controller._foreground_title", return_value="WhatsApp"):
            output = await runner._compose_message("whatsapp", "tejas classmate", "mg")

        self.assertTrue(output["sent"])
        self.assertEqual(keys[-1], "enter")

    async def test_gmail_sends_with_ctrl_enter(self) -> None:
        from unittest.mock import AsyncMock, patch

        runner = LocalDesktopRunner()
        keys: list[str] = []

        async def fake_shortcut(shortcut: str):
            keys.append(shortcut)
            return {"shortcut": shortcut}

        with patch("novacontrol.desktop.controller.os.startfile", create=True), \
                patch("novacontrol.desktop.controller.webbrowser.open", return_value=True), \
                patch.object(runner, "_focus_window", new=AsyncMock(return_value={"focused": True})), \
                patch.object(runner, "_keyboard_shortcut", new=fake_shortcut):
            output = await runner._compose_message("gmail", "bob@example.com", "hi", "testing")

        self.assertTrue(output["sent"])
        self.assertEqual(keys[-1], "ctrl+enter")

    async def test_no_send_without_a_confirmed_foreground_window(self) -> None:
        from unittest.mock import AsyncMock, patch

        runner = LocalDesktopRunner()
        with patch.object(runner, "_focus_window", new=AsyncMock(return_value={"focused": False})), \
                patch.object(runner, "_keyboard_shortcut", new=AsyncMock()) as shortcut:
            sent, note = await runner._send_draft("whatsapp")

        self.assertFalse(sent)
        self.assertIn("nothing was sent", note)
        shortcut.assert_not_awaited()

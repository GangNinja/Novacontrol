"""Phase 29 #12: the two-stage development workflow, run for real.

The workflow under test is the shape the operator used: stage 1 prepares
(and refuses to run twice), stage 2 only builds when stage 1's evidence
exists, and the artifacts on disk are the acceptance criterion — not a
process exit code alone. Each stage is executed through the product's own
no-shell runner (``_execute_script``), so this pins the transport as well as
the file effects.

The stages are real Python processes in a disposable directory, so the tests
carry no dependency on an editor, a terminal or the operator's desktop.
"""

from __future__ import annotations

import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from novacontrol.desktop.controller import DesktopAutomationController, LocalDesktopRunner
from novacontrol.desktop.models import DesktopActionType

STAGE1 = """\
import sys
from pathlib import Path

here = Path(__file__).parent
if (here / "artifact.txt").exists():
    print("BUILD FAILED: artifact already exists")
    sys.exit(1)
(here / "build.log").write_text("PREPARE", encoding="utf-8")
print("STAGE1 OK")
"""

STAGE2 = """\
import sys
from pathlib import Path

here = Path(__file__).parent
if not (here / "build.log").exists():
    print("BUILD FAILED: stage1 did not run")
    sys.exit(1)
total = 10 + 5
(here / "artifact.txt").write_text(f"sum={total}\\n", encoding="utf-8")
print(f"BUILD OK sum={total}")
"""

STAGE3 = """\
import sys
from pathlib import Path

here = Path(__file__).parent
artifact = here / "artifact.txt"
if not artifact.exists():
    print("BUILD FAILED: nothing to verify")
    sys.exit(1)
artifact.write_text(artifact.read_text(encoding="utf-8") + "checked=1\\n", encoding="utf-8")
print("VERIFY OK")
"""


def _python(script: str) -> str:
    return f'"{sys.executable}" "{script}"'


class TwoStageWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.directory = Path(tempfile.mkdtemp(prefix="nc12-"))
        for name, body in (("stage1.py", STAGE1), ("stage2.py", STAGE2), ("stage3.py", STAGE3)):
            (self.directory / name).write_text(body, encoding="utf-8")
        self.runner = LocalDesktopRunner()
        self.addAsyncCleanup(self.runner.close)
        self.addCleanup(shutil.rmtree, self.directory, True)

    async def _run(self, script: str) -> dict:
        return dict(await self.runner._execute_script(_python(script), working_directory=None))

    def _artifact(self) -> str:
        return (self.directory / "artifact.txt").read_text(encoding="utf-8")

    async def test_planning_produces_one_script_action_with_the_command(self) -> None:
        controller = DesktopAutomationController()
        workflow = controller.plan_execute_script(_python("stage1.py"))
        self.assertEqual(workflow.actions[0].type, DesktopActionType.EXECUTE_SCRIPT)
        self.assertEqual(workflow.actions[0].target, _python("stage1.py"))

    async def test_the_two_stages_create_the_artifact_and_report_it(self) -> None:
        first = await self._run(str(self.directory / "stage1.py"))
        second = await self._run(str(self.directory / "stage2.py"))

        self.assertEqual(first["exit_code"], 0, first["stderr"])
        self.assertEqual(second["exit_code"], 0, second["stderr"])
        self.assertIn("BUILD OK sum=15", second["stdout"])
        self.assertEqual(self._artifact(), "sum=15\n")
        self.assertTrue((self.directory / "build.log").exists())

    async def test_a_second_run_is_refused_and_changes_nothing(self) -> None:
        await self._run(str(self.directory / "stage1.py"))
        await self._run(str(self.directory / "stage2.py"))
        before = self._artifact()
        stage1_again = await self._run(str(self.directory / "stage1.py"))

        self.assertEqual(stage1_again["exit_code"], 1)
        self.assertIn("BUILD FAILED", stage1_again["stdout"])
        self.assertEqual(self._artifact(), before)

    async def test_stage2_alone_fails_then_recovers_when_stage1_runs(self) -> None:
        alone = await self._run(str(self.directory / "stage2.py"))
        self.assertEqual(alone["exit_code"], 1)
        self.assertIn("stage1 did not run", alone["stdout"])
        self.assertFalse((self.directory / "artifact.txt").exists())

        await self._run(str(self.directory / "stage1.py"))
        recovered = await self._run(str(self.directory / "stage2.py"))
        self.assertEqual(recovered["exit_code"], 0)
        self.assertEqual(self._artifact(), "sum=15\n")

    async def test_a_later_stage_modifies_the_artifact(self) -> None:
        await self._run(str(self.directory / "stage1.py"))
        await self._run(str(self.directory / "stage2.py"))
        await self._run(str(self.directory / "stage3.py"))

        self.assertEqual(self._artifact(), "sum=15\nchecked=1\n")

    async def test_a_failing_stage_reports_stderr_and_the_exit_code(self) -> None:
        broken = self.directory / "broken.py"
        broken.write_text("import sys\nprint('boom', file=sys.stderr)\nsys.exit(3)\n", encoding="utf-8")
        result = await self._run(str(broken))

        self.assertEqual(result["exit_code"], 3)
        self.assertIn("boom", result["stderr"])
        self.assertEqual(shlex.split(_python(str(broken)))[-1], str(broken))

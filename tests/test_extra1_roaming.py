"""Extra 1 roaming companion — permanent regression coverage.

``tests/js/roaming_companion_harness.cjs`` evaluates the shipped
``companion-avatar.js`` against a deterministic DOM shim and drives the real
pointer handlers, lifecycle API and placement engine. This module turns its
structured result into individually named regressions:

* **Reduced motion** — a boot or live transition stops exploration, returning
  to normal motion resumes exactly one timer, and the stored preference is
  never rewritten to a permanently disabled state.
* **Lifecycle and persistence** — hide/show, drag persistence, manual and auto
  placement, reset, repeated remounts and reload-equivalent storage reuse,
  without listener, observer or timer growth.
* **Touch and pointer** — tap opens, drag moves, a drag does not click, a
  click-less drag does not swallow the next tap, cancellation leaves no stuck
  drag, boundaries clamp, and 390 px behaves like the wider layouts.
* **Collision avoidance** — a labelled fixture of plot, legend, axis labels,
  table and control is avoided by the avatar and its speech bubble; manual
  placement is preserved; an impossible layout produces the documented blocked
  fallback and never oscillates.

The fixture is not live market data. Genuine-data collision acceptance is a
separate, explicitly labelled evidence item.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests" / "js" / "roaming_companion_harness.cjs"


class RoamingCompanionRegressionTests(unittest.TestCase):
    """Drive the real module and assert the acceptance regressions by name."""

    NODE = shutil.which("node")

    @classmethod
    def setUpClass(cls) -> None:
        if cls.NODE is None:
            raise unittest.SkipTest("node is not installed")
        proc = subprocess.run(  # type: ignore[list-item]
            [cls.NODE, str(HARNESS)],
            cwd=str(ROOT),
            capture_output=True,
            timeout=120,
        )
        stderr = proc.stderr.decode("utf-8", "replace")
        if proc.returncode != 0:
            raise AssertionError(f"roaming companion harness failed:\n{stderr}")
        cls.raw = proc.stdout.decode("utf-8", "replace")
        try:
            cls.out = json.loads(cls.raw)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"harness produced no JSON: {cls.raw!r}") from exc

    def _failed(self, scenario: str) -> list[str]:
        checks = self.out["scenarios"][scenario]["checks"]
        return [
            f"{check['name']}: {json.dumps(check.get('detail'))}"
            for check in checks
            if not check["pass"]
        ]

    def test_every_scenario_ran_and_passed(self) -> None:
        self.assertEqual(
            sorted(self.out["scenarios"]),
            ["collision", "gesture", "lifecycle", "reducedMotion"],
        )
        for scenario in self.out["scenarios"].values():
            self.assertGreaterEqual(len(scenario["checks"]), 5)
        self.assertTrue(self.out["pass"], json.dumps(self.out, indent=2))

    def test_reduced_motion_stops_and_resumes_without_a_disabled_preference(self) -> None:
        self.assertEqual(self._failed("reducedMotion"), [])

    def test_persistence_and_lifecycle_have_no_leaks(self) -> None:
        self.assertEqual(self._failed("lifecycle"), [])

    def test_touch_and_pointer_regressions(self) -> None:
        self.assertEqual(self._failed("gesture"), [])

    def test_collision_avoidance_fixture(self) -> None:
        self.assertEqual(self._failed("collision"), [])

    def test_the_fixture_is_labelled_as_deterministic(self) -> None:
        self.assertIn("deterministic DOM fixture", self.out["fixture"])
        self.assertIn("no live market data", self.out["fixture"])


if __name__ == "__main__":
    unittest.main()

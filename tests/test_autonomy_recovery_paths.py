"""NM-AUD-05 recovery paths for the premarket window.

These tests use an isolated store and recording hooks. They check that a
delayed or missed premarket window is recovered once, that scheduled and
actual times stay separate, and that no recovery reason is invented.
Sleep/resume attribution is not tested here: it needs OS evidence.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from novacontrol.novamarket.autonomy.orchestrator import SessionOrchestrator
from novacontrol.novamarket.autonomy.store import AutonomyStore
from test_autonomy_orchestrator import _Hooks, ist


class RecoveryPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "novamarket.sqlite3"
        self.store = AutonomyStore(self.path)
        self.hooks = _Hooks()

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def _orchestrator(self, store: AutonomyStore | None = None) -> SessionOrchestrator:
        return SessionOrchestrator(
            store or self.store, exchanges=["XNSE"], hooks=self.hooks.hooks()
        )

    def _events(self, kind: str) -> list[dict]:
        return [
            event
            for event in self.store.session_events(exchange="XNSE", limit=200)
            if event["kind"] == kind
        ]

    def test_delayed_window_completes_late_once_and_keeps_scheduled_time(self) -> None:
        # Scheduled 09:00 IST. The first tick is at 09:05; completion is read at 09:20.
        orchestrator = SessionOrchestrator(
            self.store,
            exchanges=["XNSE"],
            hooks=self.hooks.hooks(),
            clock=lambda: ist(2026, 11, 30, 9, 20),
        )
        orchestrator.tick(ist(2026, 11, 30, 9, 5))
        detail = self.store.session_action("XNSE:2026-11-30:premarket")["detail"]
        self.assertEqual(detail["window_status"], "late")
        self.assertIn("T03:30:00", detail["scheduled_at"])
        self.assertIn("T03:50:00", detail["completed_at"])
        self.assertEqual(detail["lateness_seconds"], 1200.0)
        self.assertEqual(detail["recovery_reason"], "")
        self.assertEqual(len(self._events("schedule.late")), 1)
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])

    def test_missed_window_is_reported_once_and_recovered_without_replay(self) -> None:
        # The first tick is after the open. The 09:00 window had no run.
        self._orchestrator().tick(ist(2026, 11, 30, 10, 0))
        self.assertEqual(len(self._events("schedule.missed")), 1)
        missed = self._events("schedule.missed")[0]["payload"]
        self.assertEqual(missed["window_status"], "missed")
        self.assertEqual(missed["recovery_reason"], "")
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        detail = self.store.session_action("XNSE:2026-11-30:premarket")["detail"]
        self.assertEqual(detail["window_status"], "missed")
        self.assertEqual(detail["recovery_reason"], "")

    def test_recovery_attempted_twice_does_not_repeat_preparation(self) -> None:
        self._orchestrator().tick(ist(2026, 11, 30, 10, 0))
        self._orchestrator().tick(ist(2026, 11, 30, 10, 1))
        self._orchestrator().tick(ist(2026, 11, 30, 10, 2))
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        self.assertEqual(len(self._events("schedule.missed")), 1)

    def test_restart_during_recovery_does_not_duplicate_preparation_or_events(self) -> None:
        self._orchestrator().tick(ist(2026, 11, 30, 10, 0))
        # A second store handle models a restarted process reading the same file.
        restarted_store = AutonomyStore(self.path)
        try:
            self._orchestrator(restarted_store).tick(ist(2026, 11, 30, 10, 1))
        finally:
            restarted_store.close()
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        self.assertEqual(len(self._events("schedule.missed")), 1)
        # The recovered stage started after the open, so its window is missed,
        # and the late event still records the delay, once.
        self.assertEqual(len(self._events("schedule.late")), 1)

    def test_restart_after_recovery_keeps_one_action_record(self) -> None:
        self._orchestrator().tick(ist(2026, 11, 30, 10, 0))
        before = self.store.session_action("XNSE:2026-11-30:premarket")
        restarted_store = AutonomyStore(self.path)
        try:
            self._orchestrator(restarted_store).tick(ist(2026, 11, 30, 10, 30))
            after = restarted_store.session_action("XNSE:2026-11-30:premarket")
        finally:
            restarted_store.close()
        self.assertEqual(before["detail"]["completed_at"], after["detail"]["completed_at"])
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])


if __name__ == "__main__":
    unittest.main()

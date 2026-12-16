"""NM-AUD-05 event propagation: late and missed premarket events reach the host journal.

The session journal is the only source of schedule.late and schedule.missed.
The host journal, which the Service page reads, must get one copy of each
row. These tests use isolated stores only.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.host.config import HostConfig
from novacontrol.novamarket.host.store import HostStore
from novacontrol.novamarket.host.supervisor import HostService

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 7, 4, 30, tzinfo=UTC)


def _close(service: HostService) -> None:
    """Close every store the service opened, as a restart would."""

    campaign = getattr(service, "_campaign", None)
    if campaign is not None:
        for store in getattr(campaign, "_stores", {}).values():
            store.close()
        service._campaign = None
    store = getattr(service, "_store", None)
    if store is not None:
        store.close()
        service._store = None


class ScheduleEventMirrorTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.stores: list[tuple[str, Path]] = []
        for mic in ("XNSE", "XBOM"):
            path = self.base / mic.lower() / "novamarket.sqlite3"
            path.parent.mkdir(parents=True, exist_ok=True)
            AutonomyStore(path).close()
            self.stores.append((mic, path))
        self.config = HostConfig(
            path=self.base / "service.json",
            root=ROOT,
            python=Path(sys.executable),
            stores=tuple(self.stores),
            data_dir=self.base / "service",
            interval_seconds=5,
            runtime_actions=False,
            task_name="NovaMarket Schedule Test",
        )

    def _service(self, clock: datetime = NOW) -> HostService:
        return HostService(self.config, clock=clock)

    def _session_store(self, mic: str = "XNSE") -> AutonomyStore:
        path = dict(self.stores)[mic]
        return AutonomyStore(path)

    def _append(self, kind: str, mic: str, day: str, payload: dict, at: datetime) -> None:
        store = self._session_store(mic)
        try:
            store.append_session_event(
                kind=kind,
                occurred_at=at,
                exchange=mic,
                trading_date=day,
                outcome=kind.split(".")[-1],
                reason="test",
                payload=payload,
            )
        finally:
            store.close()

    def _host_events(self) -> list[dict]:
        store = HostStore(self.config.db_path)
        try:
            return store.events(limit=200)
        finally:
            store.close()

    def test_late_event_is_mirrored_with_timestamps_and_recovery_metadata(self) -> None:
        payload = {
            "scheduled_at": "2026-12-07T03:30:00+00:00",
            "session_open": "2026-12-07T03:45:00+00:00",
            "window_status": "late",
            "recovery_reason": "",
        }
        self._append("schedule.late", "XNSE", "2026-12-07", payload, NOW)
        service = self._service()
        try:
            copied = service._mirror_schedule_events(NOW)
        finally:
            _close(service)
        self.assertEqual(copied, 1)
        late = [row for row in self._host_events() if row["kind"] == "schedule.late"]
        self.assertEqual(len(late), 1, late)
        detail = late[0]["detail"]
        self.assertEqual(detail["source"], "session_journal")
        self.assertEqual(detail["trading_date"], "2026-12-07")
        self.assertEqual(detail["payload"]["window_status"], "late")
        self.assertEqual(detail["payload"]["recovery_reason"], "")
        self.assertEqual(late[0]["exchange"], "XNSE")

    def test_repeated_ticks_and_restart_do_not_duplicate_the_logical_event(self) -> None:
        payload = {"window_status": "missed", "recovery_reason": ""}
        self._append("schedule.missed", "XNSE", "2026-12-07", payload, NOW)
        for _ in range(3):
            service = self._service()
            try:
                service._mirror_schedule_events(NOW)
            finally:
                _close(service)
        # A fresh service object models a restart: the mark store keeps the key.
        restarted = self._service(NOW + timedelta(minutes=5))
        try:
            restarted._mirror_schedule_events(NOW + timedelta(minutes=5))
        finally:
            _close(restarted)
        missed = [row for row in self._host_events() if row["kind"] == "schedule.missed"]
        self.assertEqual(len(missed), 1, missed)

    def test_on_time_session_writes_no_late_or_missed_host_event(self) -> None:
        self._append(
            "schedule.premarket",
            "XNSE",
            "2026-12-07",
            {"window_status": "on_time"},
            NOW,
        )
        service = self._service()
        try:
            copied = service._mirror_schedule_events(NOW)
        finally:
            _close(service)
        self.assertEqual(copied, 0)
        kinds = {row["kind"] for row in self._host_events()}
        self.assertNotIn("schedule.late", kinds)
        self.assertNotIn("schedule.missed", kinds)

    def test_only_new_rows_are_copied_on_later_ticks(self) -> None:
        self._append("schedule.late", "XNSE", "2026-12-07", {"window_status": "late"}, NOW)
        first = self._service()
        try:
            self.assertEqual(first._mirror_schedule_events(NOW), 1)
        finally:
            _close(first)
        self._append(
            "schedule.missed",
            "XBOM",
            "2026-12-07",
            {"window_status": "missed"},
            NOW + timedelta(minutes=1),
        )
        second = self._service(NOW + timedelta(minutes=1))
        try:
            self.assertEqual(second._mirror_schedule_events(NOW + timedelta(minutes=1)), 1)
        finally:
            _close(second)
        kinds = sorted(row["kind"] for row in self._host_events())
        self.assertEqual(kinds, ["schedule.late", "schedule.missed"])


if __name__ == "__main__":
    unittest.main()

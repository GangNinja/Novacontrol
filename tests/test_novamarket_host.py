"""Tests for the persistent host service, its lock, journal and recovery."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest import mock
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.host import os_service, supervisor
from novacontrol.novamarket.host.__main__ import main as host_main
from novacontrol.novamarket.host.api import status_payload
from novacontrol.novamarket.host.config import HostConfig, HostConfigError
from novacontrol.novamarket.host.lock import AlreadyRunning, SingleInstanceLock
from novacontrol.novamarket.host.store import HostStore
from novacontrol.novamarket.host.supervisor import HostService, ServiceStatus, service_status

ROOT = Path(__file__).resolve().parents[1]
WEEKEND = datetime(2026, 11, 28, 4, 0, tzinfo=UTC)  # Saturday, 09:30 IST
MONDAY_DUE = datetime(2026, 12, 7, 3, 45, tzinfo=UTC)  # Monday, 09:15 IST
MONDAY_NOW = MONDAY_DUE + timedelta(minutes=15)


class HostTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.stores: list[tuple[str, Path]] = []
        for mic in ("XNSE", "XBOM"):
            path = self.base / mic.lower() / "novamarket.sqlite3"
            path.parent.mkdir(parents=True, exist_ok=True)
            store = AutonomyStore(path)
            store.close()
            self.stores.append((mic, path))
        self.config = HostConfig(
            path=self.base / "service.json",
            root=ROOT,
            python=Path(sys.executable),
            stores=tuple(self.stores),
            data_dir=self.base / "service",
            interval_seconds=5,
            runtime_actions=False,
            task_name="NovaMarket Host Test",
        )

    def _run(self, *, max_ticks: int = 1, clock: datetime = WEEKEND) -> dict[str, Any]:
        return HostService(self.config, clock=clock).run(
            max_ticks=max_ticks, install_signals=False
        )


class ConfigTests(HostTestCase):
    def test_config_round_trip_and_validation(self) -> None:
        written = self.config.write()
        loaded = HostConfig.load(written)
        self.assertEqual(loaded.stores_by_mic(), self.config.stores_by_mic())
        self.assertEqual(loaded.interval_seconds, 5)
        self.assertEqual(loaded.data_dir, self.config.data_dir)

    def test_missing_store_is_refused(self) -> None:
        payload = json.loads(self.config.write().read_text(encoding="utf-8"))
        payload["stores"]["XNSE"] = str(self.base / "missing.sqlite3")
        broken = self.base / "broken.json"
        broken.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(HostConfigError):
            HostConfig.load(broken)

    def test_cli_init_writes_paths_without_secrets(self) -> None:
        target = self.base / "cli" / "service.json"
        code = host_main(
            [
                "init",
                "--config",
                str(target),
                "--store",
                f"XNSE={self.stores[0][1]}",
                "--store",
                f"XBOM={self.stores[1][1]}",
                "--root",
                str(ROOT),
                "--data-dir",
                str(self.base / "cli" / "service"),
                "--python",
                sys.executable,
            ]
        )
        self.assertEqual(code, 0)
        payload = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(set(payload["stores"]), {"XNSE", "XBOM"})
        self.assertNotIn("token", json.dumps(payload).lower())
        self.assertNotIn("password", json.dumps(payload).lower())


class LockTests(HostTestCase):
    def test_same_process_lock_is_reentrant_and_releasable(self) -> None:
        lock = SingleInstanceLock(self.base / "host.lock")
        lock.acquire()
        self.assertTrue(lock.held)
        lock.release()
        lock.acquire()
        lock.release()
        self.assertFalse(lock.held)

    def test_second_process_is_refused(self) -> None:
        path = self.base / "host.lock"
        script = (
            "import sys,time;"
            "from novacontrol.novamarket.host.lock import SingleInstanceLock;"
            f"lock=SingleInstanceLock(r'{path}');lock.acquire();"
            "print('locked', flush=True);time.sleep(30)"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src")
        process = subprocess.Popen(
            [sys.executable, "-c", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        self.addCleanup(process.kill)
        assert process.stdout is not None
        line = process.stdout.readline().strip()
        self.assertEqual(line, "locked")
        lock = SingleInstanceLock(path)
        with self.assertRaises(AlreadyRunning):
            lock.acquire()
        process.kill()
        process.wait(timeout=10)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                lock.acquire()
            except AlreadyRunning:
                time.sleep(0.1)
                continue
            lock.release()
            break
        else:
            self.fail("the OS lock was not released after the holder exited")


class ServiceLifecycleTests(HostTestCase):
    def _seed_stale_weekend_rows(self, due: datetime) -> None:
        """Two stale weekend states that both point at Monday's next session."""

        for mic, path in self.stores:
            autonomy = AutonomyStore(path)
            try:
                for day in ("2026-12-05", "2026-12-06"):
                    autonomy.save_session_state(
                        {
                            "exchange": mic,
                            "trading_date": day,
                            "state": "NON_TRADING_DAY",
                            "phase": "not_applicable",
                            "lifecycle": "non_trading",
                            "market_reason": "the exchange is closed for the weekend",
                            "next_action": "next_session",
                            "next_action_at": due.isoformat(),
                        }
                    )
            finally:
                autonomy.close()

    def _seed_recovered_host(self, now: datetime) -> None:
        old = now - timedelta(hours=3)
        store = HostStore(self.config.db_path)
        try:
            store.set_state(
                old,
                status="running",
                pid=999_999,
                started_at=old.isoformat(),
                heartbeat_at=old.isoformat(),
            )
        finally:
            store.close()

    def test_start_ticks_and_stops_with_a_journal(self) -> None:
        result = self._run(max_ticks=1)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["ticks"], 1)
        store = HostStore(self.config.db_path)
        try:
            state = store.state()
            kinds = [event["kind"] for event in store.events(limit=20)]
        finally:
            store.close()
        self.assertEqual(state["status"], "stopped")
        self.assertTrue(state["last_successful_start"])
        self.assertIn("service.starting", kinds)
        self.assertIn("service.ready", kinds)
        self.assertIn("service.stopping", kinds)
        self.assertIn("service.stopped", kinds)

    def test_crash_recovery_and_missed_schedule_are_detected(self) -> None:
        old = WEEKEND - timedelta(hours=2)
        autonomy = AutonomyStore(self.stores[0][1])
        try:
            autonomy.save_session_state(
                {
                    "exchange": "XNSE",
                    "trading_date": "2026-11-27",
                    "state": "CLOSED",
                    "phase": "closed",
                    "lifecycle": "closed",
                    "next_action": "next_session",
                    "next_action_at": (WEEKEND - timedelta(minutes=30)).isoformat(),
                }
            )
        finally:
            autonomy.close()
        seed = HostStore(self.config.db_path)
        try:
            seed.set_state(
                WEEKEND - timedelta(hours=3),
                status="running",
                pid=999_999,
                started_at=old.isoformat(),
                heartbeat_at=old.isoformat(),
            )
        finally:
            seed.close()
        result = self._run(max_ticks=1)
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            state = store.state()
            events = store.events(limit=20)
        finally:
            store.close()
        self.assertEqual(state["recovery_count"], 1)
        self.assertTrue(state["recovered_at"])
        self.assertIn("service.recovered", [row["kind"] for row in events])
        missed = [row for row in events if row["kind"] == "schedule.missed"]
        self.assertTrue(missed, [row["kind"] for row in events])
        self.assertFalse(missed[0]["detail"]["replayed"])

    def test_two_stale_weekend_rows_record_one_missed_notice_per_exchange(self) -> None:
        self._seed_stale_weekend_rows(MONDAY_DUE)
        self._seed_recovered_host(MONDAY_NOW)
        result = HostService(self.config, clock=MONDAY_NOW).run(
            max_ticks=1, install_signals=False
        )
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            missed = [
                row
                for row in store.events(limit=50)
                if row["kind"] == "schedule.missed"
            ]
        finally:
            store.close()
        self.assertEqual(len(missed), 2, missed)
        self.assertEqual({row["exchange"] for row in missed}, {"XNSE", "XBOM"})
        self.assertTrue(
            all(row["detail"]["due_at"] == MONDAY_DUE.isoformat() for row in missed)
        )

    def test_existing_missed_notices_are_preserved_without_duplicates(self) -> None:
        self._seed_stale_weekend_rows(MONDAY_DUE)
        seeded: list[str] = []
        store = HostStore(self.config.db_path)
        try:
            for exchange in ("XNSE", "XBOM"):
                for day in ("2026-12-05", "2026-12-06"):
                    event = store.record(
                        "schedule.missed",
                        {
                            "exchange": exchange,
                            "trading_date": day,
                            "action": "next_session",
                            "due_at": MONDAY_DUE.isoformat(),
                            "lateness_seconds": 900.0,
                            "replayed": False,
                        },
                        exchange=exchange,
                        now=MONDAY_NOW - timedelta(minutes=5),
                    )
                    seeded.append(event["event_id"])
        finally:
            store.close()
        self._seed_recovered_host(MONDAY_NOW)
        result = HostService(self.config, clock=MONDAY_NOW).run(
            max_ticks=1, install_signals=False
        )
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            missed = [
                row
                for row in store.events(limit=50)
                if row["kind"] == "schedule.missed"
            ]
            # The legacy rows are also backfilled into the stable (exchange,
            # action, due-time) mark, so a later scan never appends another row.
            for exchange in ("XNSE", "XBOM"):
                self.assertFalse(
                    store.mark_once(
                        f"missed:{exchange}:next_session:{MONDAY_DUE.isoformat()}",
                        MONDAY_NOW,
                    )
                )
        finally:
            store.close()
        self.assertEqual(len(missed), 4, missed)
        self.assertEqual({row["event_id"] for row in missed}, set(seeded))

    def test_restart_with_a_stable_mark_does_not_record_a_second_notice(self) -> None:
        self._seed_stale_weekend_rows(MONDAY_DUE)
        self._seed_recovered_host(MONDAY_NOW)
        first = HostService(self.config, clock=MONDAY_NOW).run(
            max_ticks=1, install_signals=False
        )
        self.assertTrue(first["ok"], first)
        store = HostStore(self.config.db_path)
        try:
            first_ids = {
                row["event_id"]
                for row in store.events(limit=50)
                if row["kind"] == "schedule.missed"
            }
        finally:
            store.close()
        self.assertEqual(len(first_ids), 2)
        later = MONDAY_NOW + timedelta(minutes=30)
        self._seed_recovered_host(later)
        second = HostService(self.config, clock=later).run(
            max_ticks=1, install_signals=False
        )
        self.assertTrue(second["ok"], second)
        store = HostStore(self.config.db_path)
        try:
            missed = [
                row
                for row in store.events(limit=50)
                if row["kind"] == "schedule.missed"
            ]
        finally:
            store.close()
        # A restart may journal a new occurrence that the first tick created,
        # but the original occurrence must still appear exactly once.
        ids = [row["event_id"] for row in missed]
        self.assertTrue(first_ids <= set(ids), (first_ids, ids))
        for event_id in first_ids:
            self.assertEqual(ids.count(event_id), 1, ids)

    def test_stop_request_stops_without_a_tick(self) -> None:
        store = HostStore(self.config.db_path)
        try:
            store.request("stop", actor="test", reason="operator stop", now=WEEKEND)
        finally:
            store.close()
        result = self._run(max_ticks=5)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["ticks"], 0)
        store = HostStore(self.config.db_path)
        try:
            requests = store.requests(limit=5)
            kinds = [event["kind"] for event in store.events(limit=20)]
        finally:
            store.close()
        self.assertTrue(requests[0]["consumed_at"])
        self.assertIn("control.applied", kinds)

    def test_a_stale_stop_request_cannot_kill_a_fresh_start(self) -> None:
        store = HostStore(self.config.db_path)
        try:
            store.request(
                "stop",
                actor="test",
                reason="stop a previous process",
                now=WEEKEND - timedelta(minutes=30),
            )
        finally:
            store.close()
        result = self._run(max_ticks=1)
        self.assertEqual(result["ticks"], 1, result)
        store = HostStore(self.config.db_path)
        try:
            kinds = [event["kind"] for event in store.events(limit=20)]
            requests = store.requests(limit=5)
        finally:
            store.close()
        self.assertIn("control.expired", kinds)
        self.assertTrue(requests[0]["consumed_at"])

    def test_max_ticks_stops_gracefully_and_successive_tick_is_idempotent(self) -> None:
        first = self._run(max_ticks=2)
        second = self._run(max_ticks=1)
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        store = HostStore(self.config.db_path)
        try:
            starts = [
                event
                for event in store.events(limit=50)
                if event["kind"] == "service.starting"
            ]
        finally:
            store.close()
        self.assertGreaterEqual(len(starts), 2)


class ControlTests(HostTestCase):
    def test_start_reuses_a_running_service_without_spawning(self) -> None:
        running = ServiceStatus({"service": {"effective_status": "running"}})
        with (
            mock.patch.object(supervisor, "service_status", return_value=running),
            mock.patch.object(supervisor, "spawn_service") as spawn,
        ):
            result = supervisor.start_service(self.config)
        self.assertTrue(result["ok"])
        self.assertTrue(result["already_running"])
        spawn.assert_not_called()

    def test_restart_waits_for_running_after_the_replacement_host(self) -> None:
        current = ServiceStatus({"service": {"effective_status": "running"}})
        replacement = {"service": {"effective_status": "running"}}
        with (
            mock.patch.object(supervisor, "service_status", return_value=current),
            mock.patch.object(supervisor, "wait_for_status", return_value=replacement) as wait,
        ):
            result = supervisor.restart_service(self.config, actor="test")
        self.assertTrue(result["ok"])
        self.assertEqual(result["request"]["action"], "restart")
        self.assertEqual(wait.call_args.kwargs["statuses"], ("running",))


class IngestionTests(HostTestCase):
    IST = ZoneInfo("Asia/Kolkata")

    def test_ingest_is_deferred_before_publication(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 11, 30, 17, 0, tzinfo=self.IST)
        campaign = Campaign(
            list(self.config.stores),
            enable_runtime_actions=False,
            enable_ingest_actions=True,
            clock=moment,
        )
        try:
            result = campaign._ingest("XNSE", moment)
        finally:
            campaign.close()
        self.assertEqual(result["status"], "deferred", result)

    def test_official_ingest_is_one_shot_and_idempotent(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 11, 30, 18, 30, tzinfo=self.IST)
        campaign = Campaign(
            list(self.config.stores),
            enable_runtime_actions=False,
            enable_ingest_actions=True,
            clock=moment,
        )
        fake = {
            "sessions": [
                {
                    "date": "2026-11-30",
                    "rows": 10,
                    "registered": 1,
                    "inserted": 1,
                    "duplicate": 0,
                    "conflict": 0,
                    "rejected": 0,
                }
            ],
            "inserted": 1,
            "duplicate": 0,
            "conflict": 0,
            "rejected": 0,
            "errors": [],
        }
        try:
            with mock.patch(
                "novacontrol.novamarket.marketdata.nse_bhavcopy.import_nse_bhavcopy",
                return_value=dict(fake),
            ) as importer:
                first = campaign._ingest("XNSE", moment)
                second = campaign._ingest("XNSE", moment)
        finally:
            campaign.close()
        self.assertEqual(first["status"], "passed", first)
        self.assertEqual(second["status"], "already_completed", second)
        self.assertEqual(importer.call_count, 1)

    def test_startup_after_the_ingest_window_defers_without_calling_the_provider(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 12, 9, 20, 50, tzinfo=self.IST)
        campaign = Campaign(
            list(self.config.stores),
            enable_runtime_actions=False,
            enable_ingest_actions=True,
            clock=moment,
            autonomous_ingest_since=moment,
        )
        try:
            hooks = campaign._hooks("XNSE")
            self.assertIsNotNone(hooks.ingest)
            with mock.patch.object(
                Campaign, "_ingest", side_effect=AssertionError("provider called")
            ) as importer:
                body = hooks.ingest("XNSE", moment)  # type: ignore[misc]
            self.assertEqual(body["status"], "deferred_operator")
            self.assertEqual(body["attempts"], 0)
            importer.assert_not_called()
        finally:
            campaign.close()
        store = AutonomyStore(self.stores[0][1])
        try:
            action = store.session_action("XNSE:2026-12-09:ingest_official")
        finally:
            store.close()
        assert action is not None
        self.assertEqual(action["outcome"], "deferred_operator")

    def test_ingest_started_before_the_window_is_not_deferred(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 12, 9, 20, 50, tzinfo=self.IST)
        started = datetime(2026, 12, 9, 9, 0, tzinfo=self.IST)
        campaign = Campaign(
            list(self.config.stores),
            enable_runtime_actions=False,
            enable_ingest_actions=True,
            clock=moment,
            autonomous_ingest_since=started,
        )
        try:
            hooks = campaign._hooks("XNSE")
            self.assertIsNotNone(hooks.ingest)
            with mock.patch.object(
                Campaign, "_ingest", return_value={"status": "passed"}
            ) as importer:
                body = hooks.ingest("XNSE", moment)  # type: ignore[misc]
            self.assertEqual(body["status"], "passed")
            importer.assert_called_once()
        finally:
            campaign.close()

    def test_host_start_after_the_ingest_window_does_not_ingest(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 12, 9, 20, 50, tzinfo=self.IST)
        config = replace(
            self.config, monitoring_actions=True, ingest_actions=True
        )
        with mock.patch.object(
            Campaign, "_ingest", side_effect=AssertionError("provider called")
        ) as importer:
            result = HostService(config, clock=moment).run(
                max_ticks=1, install_signals=False
            )
        self.assertTrue(result["ok"], result)
        importer.assert_not_called()
        store = AutonomyStore(self.stores[0][1])
        try:
            action = store.session_action("XNSE:2026-12-09:ingest_official")
            reconcile = store.session_action("XNSE:2026-12-09:reconcile")
        finally:
            store.close()
        assert action is not None
        assert reconcile is not None
        self.assertEqual(action["outcome"], "deferred_operator")
        self.assertEqual(action["detail"]["attempts"], 0)
        self.assertEqual(reconcile["outcome"], "passed")

    def test_repeated_ticks_do_not_duplicate_the_deferred_action(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        moment = datetime(2026, 12, 9, 20, 50, tzinfo=self.IST)
        config = replace(self.config, ingest_actions=True)
        with mock.patch.object(
            Campaign, "_ingest", side_effect=AssertionError("provider called")
        ):
            result = HostService(config, clock=moment).run(
                max_ticks=2, install_signals=False
            )
        self.assertTrue(result["ok"], result)
        store = AutonomyStore(self.stores[0][1])
        try:
            actions = [
                row
                for row in store.session_actions(exchange="XNSE", limit=50)
                if row["action"] == "ingest_official"
            ]
        finally:
            store.close()
        self.assertEqual(len(actions), 1, actions)
        self.assertEqual(actions[0]["outcome"], "deferred_operator")


class StatusTests(HostTestCase):
    def test_status_never_reports_running_from_a_dead_pid(self) -> None:
        store = HostStore(self.config.db_path)
        try:
            store.set_state(
                WEEKEND,
                status="running",
                pid=999_999,
                heartbeat_at=WEEKEND.isoformat(),
            )
        finally:
            store.close()
        status = service_status(
            self.config, now=WEEKEND, include_autostart=False
        ).to_dict()
        self.assertEqual(status["service"]["effective_status"], "stopped")
        self.assertEqual(status["service"]["raw_status"], "running")
        self.assertTrue(status["service"]["status_reconciled"])
        self.assertEqual(
            status["service"]["status_reason"],
            "the recorded process is not alive",
        )
        self.assertFalse(status["service"]["pid_alive"])

    def test_status_does_not_checkpoint_a_wal_store(self) -> None:
        import hashlib
        import sqlite3

        seed = HostStore(self.config.db_path)
        try:
            seed.set_state(WEEKEND, status="stopped", pid=0)
        finally:
            seed.close()
        db = self.config.db_path
        main_before = hashlib.sha256(db.read_bytes()).hexdigest()
        writer = sqlite3.connect(str(db), timeout=10.0)
        try:
            writer.execute("PRAGMA wal_autocheckpoint = 0")
            writer.execute(
                "UPDATE svc_state SET heartbeat_at = ?, updated_at = ? WHERE id = 1",
                (WEEKEND.isoformat(), WEEKEND.isoformat()),
            )
            writer.commit()
            wal = Path(f"{db}-wal")
            self.assertTrue(wal.exists())
            self.assertGreater(wal.stat().st_size, 0)
            main_with_wal = hashlib.sha256(db.read_bytes()).hexdigest()
            wal_before = hashlib.sha256(wal.read_bytes()).hexdigest()
            payload = service_status(
                self.config, now=WEEKEND, include_autostart=False
            ).to_dict()
            self.assertEqual(payload["service"]["heartbeat_at"], WEEKEND.isoformat())
            self.assertEqual(
                hashlib.sha256(db.read_bytes()).hexdigest(), main_with_wal
            )
            self.assertEqual(wal_before, hashlib.sha256(wal.read_bytes()).hexdigest())
            self.assertEqual(main_with_wal, main_before)
        finally:
            writer.close()

    def test_status_is_not_configured_without_a_config_file(self) -> None:
        missing = self.base / "absent.json"
        with mock.patch.dict(os.environ, {"NOVACONTROL_SERVICE_CONFIG": str(missing)}):
            payload = status_payload()
        self.assertFalse(payload["configured"])
        self.assertEqual(payload["service"]["effective_status"], "not_configured")
        self.assertFalse(payload["ok"])

    def test_autostart_probe_never_raises(self) -> None:
        payload = service_status(self.config, include_autostart=True).to_dict()
        self.assertIn("autostart", payload)
        self.assertIn("mechanism", payload["autostart"])

    @unittest.skipUnless(sys.platform == "win32", "Task Scheduler is Windows-only")
    def test_launcher_restarts_crashes_but_not_graceful_stops(self) -> None:
        launcher = os_service._write_launcher(self.config)
        text = launcher.read_text(encoding="utf-8")
        self.assertNotIn("pythonw.exe", text)
        self.assertIn("python.exe", text)
        self.assertIn(":novamarket_run", text)
        self.assertIn('if "%NOVAMARKET_EXIT%"=="0" exit /b 0', text)
        self.assertIn('if "%NOVAMARKET_EXIT%"=="3" exit /b 3', text)
        self.assertIn("goto novamarket_run", text)

    @unittest.skipUnless(sys.platform == "win32", "Task Scheduler is Windows-only")
    def test_a_disabled_task_that_is_running_is_not_reported_enabled(self) -> None:
        output = (
            "TaskName: \\NovaMarket Verify\n"
            "Status: Running\n"
            "Scheduled Task State: Disabled\n"
            "Task To Run: cmd.exe /c launcher.cmd\n"
        )
        completed = subprocess.CompletedProcess([], 0, stdout=output, stderr="")
        with mock.patch.object(os_service, "_run", return_value=completed):
            payload = os_service._windows_query(self.config)
        self.assertFalse(payload["enabled"])
        self.assertEqual(payload["state"], "Running")
        self.assertEqual(payload["task_state"], "Disabled")


if __name__ == "__main__":
    unittest.main()

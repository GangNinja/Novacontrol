"""Lease-keeper and watchdog tests for the AT-01 runtime.

These tests use the real SQLite store and a real background thread.  They do
not start a host, API, ingestion or any financial path.
"""

from __future__ import annotations

import sqlite3
import tempfile
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from novacontrol.novamarket.autonomy import AutonomyLeaseError, AutonomyRuntime


def _now() -> datetime:
    return datetime.now(UTC)


class LeaseKeeperTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "autonomy.sqlite3"
        self.runtime = AutonomyRuntime(
            self.path,
            lease_seconds=10,
            owner_id="lease-test-owner",
        )
        self.runtime.start("monitoring")
        self.runtime.start_lease_keeper(interval_seconds=0.05)

    def tearDown(self) -> None:
        try:
            self.runtime.close()
        finally:
            self.temp.cleanup()

    def test_keeper_renews_while_the_main_thread_is_blocked(self) -> None:
        before = self.runtime.store.snapshot(_now())["lease_expires_at"]
        self.assertIsNotNone(before)
        # Simulate a cycle that blocks the event loop/thread that owns it.
        time.sleep(0.35)
        after = self.runtime.store.snapshot(_now())["lease_expires_at"]
        self.assertIsNotNone(after)
        self.assertGreater(str(after), str(before))
        self.assertTrue(self.runtime.status()["lease"]["valid"])
        self.assertTrue(self.runtime.lease_keeper_running)

    def test_expired_own_lease_recovers_without_a_new_owner(self) -> None:
        # Force the same owner's lease into the past while keeping its token.
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ?, "
                "runtime_state = 'running' WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()
        self.assertFalse(self.runtime.status()["lease"]["valid"])
        self.assertTrue(self.runtime.renew_or_recover())
        snapshot = self.runtime.store.snapshot(_now())
        self.assertTrue(snapshot["lease"]["valid"])
        self.assertEqual(str(snapshot["owner_id"]), self.runtime.owner_id)
        self.assertEqual(str(snapshot["runtime_state"]), "running")

    def test_expired_lease_marks_the_persisted_row_degraded(self) -> None:
        self.runtime.stop_lease_keeper()
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ? WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()
        self.assertFalse(self.runtime.heartbeat())
        con = sqlite3.connect(self.path)
        try:
            row = con.execute(
                "SELECT runtime_state, last_error FROM autonomy_runtime WHERE id = 1"
            ).fetchone()
        finally:
            con.close()
        self.assertEqual(str(row[0]), "degraded")
        self.assertIn("renewed", str(row[1]))

    def test_a_failed_recovery_is_retried_after_the_backoff(self) -> None:
        self.runtime.stop_lease_keeper()
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ? WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()
        with patch.object(
            self.runtime.store,
            "renew_expired_own_lease",
            side_effect=[False, True],
        ) as recover:
            self.assertFalse(self.runtime.renew_or_recover())
            # Do not wait for the production backoff in a unit test.
            self.runtime._keeper_backoff_until = 0.0
            self.assertTrue(self.runtime.renew_or_recover())
            self.assertEqual(recover.call_count, 2)

    def test_running_cycle_survives_expired_lease_recovery(self) -> None:
        claimed = self.runtime.claim_cycle("cyc_survives", "key-survives")
        self.assertEqual(str(claimed["status"]), "running")
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ? WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()
        self.assertTrue(self.runtime.renew_or_recover())
        self.runtime.finish_cycle("cyc_survives", status="completed")
        con = sqlite3.connect(self.path)
        try:
            status = con.execute(
                "SELECT status FROM autonomy_cycles WHERE cycle_id = 'cyc_survives'"
            ).fetchone()[0]
        finally:
            con.close()
        self.assertEqual(str(status), "completed")


class CycleDurationTests(unittest.TestCase):
    def test_lease_stays_valid_for_cycles_shorter_equal_and_longer_than_it(self) -> None:
        # The lease is 10 seconds.  A cycle of 11 seconds is longer than the
        # lease; the independent keeper must renew it while the worker sleeps.
        for delay in (1.0, 10.2, 11.0):
            with self.subTest(delay=delay), tempfile.TemporaryDirectory() as temp:
                runtime = AutonomyRuntime(
                    Path(temp) / "autonomy.sqlite3",
                    lease_seconds=10,
                    owner_id=f"cycle-{delay}",
                )
                try:
                    runtime.start("monitoring")
                    runtime.start_lease_keeper(interval_seconds=0.25)
                    time.sleep(delay)
                    self.assertTrue(
                        runtime.status()["lease"]["valid"],
                        f"lease expired during a {delay}s cycle",
                    )
                    self.assertTrue(runtime.lease_keeper_running)
                finally:
                    runtime.close()


class StaleCycleWatchdogTests(unittest.TestCase):
    def test_old_running_cycle_is_interrupted_and_cleared(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "autonomy.sqlite3"
            runtime = AutonomyRuntime(path, lease_seconds=10, owner_id="watchdog")
            try:
                runtime.start("monitoring")
                runtime.claim_cycle("cyc_old", "key-old")
                con = sqlite3.connect(path)
                try:
                    old = (_now() - timedelta(hours=1)).isoformat()
                    con.execute(
                        "UPDATE autonomy_cycles SET started_at = ? WHERE cycle_id = 'cyc_old'",
                        (old,),
                    )
                    con.commit()
                finally:
                    con.close()
                interrupted = runtime.store.recover_stale_cycles(
                    now=_now(), max_cycle_seconds=60
                )
                self.assertIn("cyc_old", interrupted)
                runtime.store.reconcile_active_cycle(now=_now())
                self.assertIsNone(runtime.status()["active_cycle"])
                con = sqlite3.connect(path)
                try:
                    status = con.execute(
                        "SELECT status FROM autonomy_cycles WHERE cycle_id = 'cyc_old'"
                    ).fetchone()[0]
                finally:
                    con.close()
                self.assertEqual(str(status), "interrupted")
            finally:
                runtime.close()


class RenewalFailureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "autonomy.sqlite3"
        self.runtime = AutonomyRuntime(
            self.path, lease_seconds=30, owner_id="renewal-owner"
        )
        self.runtime.start("monitoring")

    def tearDown(self) -> None:
        try:
            self.runtime.close()
        finally:
            self.temp.cleanup()

    def _persisted_state(self) -> str:
        con = sqlite3.connect(self.path)
        try:
            row = con.execute(
                "SELECT runtime_state FROM autonomy_runtime WHERE id = 1"
            ).fetchone()
        finally:
            con.close()
        return str(row[0])

    def test_delayed_renewal_degrades_then_recovers_visibly(self) -> None:
        self.runtime.stop_lease_keeper()
        with patch.object(
            self.runtime._store, "heartbeat", side_effect=[False, True]
        ), patch.object(
            self.runtime._store, "renew_expired_own_lease", return_value=False
        ):
            self.assertFalse(self.runtime.renew_or_recover())
            # The durable row records the failure even though the lease is
            # still valid; status() derives its state from lease validity.
            self.assertEqual(self._persisted_state(), "degraded")
            self.runtime._keeper_backoff_until = 0.0
            self.assertTrue(self.runtime.renew_or_recover())
        self.assertEqual(self._persisted_state(), "running")

    def test_failed_renewal_is_visible_and_never_claims_healthy(self) -> None:
        self.runtime.stop_lease_keeper()
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ? WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()
        with patch.object(self.runtime._store, "heartbeat", return_value=False), patch.object(
            self.runtime._store, "renew_expired_own_lease", return_value=False
        ):
            self.assertFalse(self.runtime.renew_or_recover())
        self.assertEqual(self._persisted_state(), "degraded")
        status = self.runtime.status()
        self.assertFalse(status["lease"]["valid"])
        self.assertTrue(status["recovery_required"])
        self.assertNotEqual(status["operational_status"], "ready")

    def test_heartbeat_exception_is_contained_and_degrades(self) -> None:
        self.runtime.stop_lease_keeper()
        with patch.object(
            self.runtime._store, "heartbeat", side_effect=RuntimeError("disk busy")
        ), patch.object(
            self.runtime._store, "renew_expired_own_lease", return_value=False
        ):
            self.assertFalse(self.runtime.renew_or_recover())
        self.assertEqual(self._persisted_state(), "degraded")


class TakeoverAndFencingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "autonomy.sqlite3"
        self.old = AutonomyRuntime(self.path, lease_seconds=10, owner_id="old-worker")
        self.old.start("monitoring")
        self.old.stop_lease_keeper()

    def tearDown(self) -> None:
        for runtime in (self.old, getattr(self, "new", None)):
            if runtime is not None:
                runtime.close()
        self.temp.cleanup()

    def _expire_lease(self) -> None:
        con = sqlite3.connect(self.path)
        try:
            con.execute(
                "UPDATE autonomy_runtime SET lease_expires_at = ? WHERE id = 1",
                ((_now() - timedelta(seconds=5)).isoformat(),),
            )
            con.commit()
        finally:
            con.close()

    def test_replacement_worker_takes_over_only_after_expiry(self) -> None:
        self.new = AutonomyRuntime(self.path, lease_seconds=10, owner_id="new-worker")
        with self.assertRaises(AutonomyLeaseError):
            self.new.start("monitoring")
        self._expire_lease()
        self.new.start("monitoring")
        snapshot = self.new.store.snapshot(_now())
        self.assertEqual(str(snapshot["owner_id"]), "new-worker")
        self.assertTrue(snapshot["lease"]["valid"])

    def test_old_worker_is_fenced_after_takeover(self) -> None:
        self.new = AutonomyRuntime(self.path, lease_seconds=10, owner_id="new-worker")
        self._expire_lease()
        self.new.start("monitoring")
        # The old worker still holds its previous token in memory.
        self.assertFalse(self.old.heartbeat())
        with self.assertRaises(AutonomyLeaseError):
            self.old.claim_cycle("cyc_stale", "key-stale")
        snapshot = self.new.store.snapshot(_now())
        self.assertEqual(str(snapshot["owner_id"]), "new-worker")
        self.assertIsNone(snapshot["active_cycle"])

    def test_stale_token_cannot_finish_another_owners_cycle(self) -> None:
        self.new = AutonomyRuntime(self.path, lease_seconds=10, owner_id="new-worker")
        self.old.claim_cycle("cyc_owned", "key-owned")
        self._expire_lease()
        self.new.start("monitoring")
        with self.assertRaises(AutonomyLeaseError):
            self.old.finish_cycle("cyc_owned", status="completed")
        # The takeover interrupts the orphaned cycle; it is never completed by
        # the stale owner and never reported as active.
        self.assertIsNone(self.new.store.snapshot(_now())["active_cycle"])
        con = sqlite3.connect(self.path)
        try:
            status = con.execute(
                "SELECT status FROM autonomy_cycles WHERE cycle_id = 'cyc_owned'"
            ).fetchone()[0]
        finally:
            con.close()
        self.assertEqual(str(status), "interrupted")


class DuplicateCycleTests(unittest.TestCase):
    def test_second_cycle_is_refused_while_one_is_running(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            runtime = AutonomyRuntime(
                Path(temp) / "autonomy.sqlite3", lease_seconds=30, owner_id="dup"
            )
            try:
                runtime.start("monitoring")
                runtime.claim_cycle("cyc_one", "key-one")
                with self.assertRaises(AutonomyLeaseError):
                    runtime.claim_cycle("cyc_two", "key-two")
                runtime.finish_cycle("cyc_one", status="completed")
                claimed = runtime.claim_cycle("cyc_two", "key-two")
                self.assertEqual(str(claimed["cycle_id"]), "cyc_two")
            finally:
                runtime.close()


class DuplicateOwnerTests(unittest.TestCase):
    def test_a_second_live_owner_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "autonomy.sqlite3"
            first = AutonomyRuntime(path, lease_seconds=30, owner_id="first-owner")
            second = AutonomyRuntime(path, lease_seconds=30, owner_id="second-owner")
            try:
                first.start("monitoring")
                with self.assertRaises(AutonomyLeaseError):
                    second.start("monitoring")
                self.assertEqual(str(first.status()["owner_id"]), "first-owner")
            finally:
                first.close()
                second.close()


if __name__ == "__main__":
    unittest.main()

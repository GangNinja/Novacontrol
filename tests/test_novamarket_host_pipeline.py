"""Regression tests for the authoritative host's autonomous cycle integration.

These tests exercise the seam that was missing: an active AT-01 lease must
invoke the existing AT-02/AT-03/AT-04 pipeline, and a lease alone must never be
reported as an executed cycle.
"""

from __future__ import annotations

import contextlib
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.models import MonitoringConfig
from novacontrol.novamarket.autonomy.orchestrator import (
    AuthorizationOutcome,
    OrchestratorHooks,
    SessionOrchestrator,
)
from novacontrol.novamarket.autonomy.runtime import AutonomyRuntime
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.host.config import HostConfig
from novacontrol.novamarket.host.pipeline import HostPipeline, pipeline_snapshot
from novacontrol.novamarket.host.store import HostStore
from novacontrol.novamarket.host.supervisor import HostService, wait_for_status
from novacontrol.novamarket.marketdata.models import AssetClass, Instrument

IST = ZoneInfo("Asia/Kolkata")
OPEN = datetime(2026, 11, 30, 10, 0, tzinfo=IST)
CLOSED = datetime(2026, 11, 30, 16, 0, tzinfo=IST)
ROOT = Path(__file__).resolve().parents[1]


def _seed_active_day(store: AutonomyStore, mic: str, moment: datetime) -> None:
    store.save_session_state(
        {
            "exchange": mic,
            "trading_date": moment.date().isoformat(),
            "state": "OPEN",
            "phase": "open",
            "lifecycle": "active",
            "premarket_ready": True,
            "activation_ready": True,
            "activated_at": (moment - timedelta(minutes=5)).isoformat(),
            "started_at": (moment - timedelta(minutes=5)).isoformat(),
            "next_action": "supervise",
            "next_action_at": moment.isoformat(),
        }
    )


def _allowed(_exchange: str, _moment: datetime) -> AuthorizationOutcome:
    return AuthorizationOutcome(
        allowed=True,
        code="AUTHORIZED",
        reason="test grant",
        authorization_id="auth_test",
    )


class _FakeDiscovery:
    def __init__(self, *, mic: str = "XNSE", symbol: str = "ALPHA") -> None:
        self.mic = mic
        self.symbol = symbol
        self.universe = SimpleNamespace(
            asset_classes=("equity", "etf", "index"),
            exclude_unknown_trading_status=False,
        )
        self.calls = 0

    async def run_cycle(self, **_kwargs: object) -> dict[str, object]:
        self.calls += 1
        return {
            "candidates": [
                {
                    "instrument_id": f"{self.mic}:{self.symbol}",
                    "symbol": self.symbol,
                    "exchange": self.mic,
                    "data_quality": "good",
                }
            ]
        }

    async def close(self) -> None:
        return None


class _FakeRuntime:
    def __init__(self, *, mode: str = "autonomous", valid: bool = True) -> None:
        self.closed = False
        self._mode = mode
        self._valid = valid

    def status(self) -> dict[str, object]:
        return {"mode": self._mode, "lease": {"valid": self._valid}}


class OrchestratorCycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.path = Path(self._temp.name) / "XNSE" / "novamarket.sqlite3"
        self.path.parent.mkdir(parents=True)
        self.store = AutonomyStore(self.path)
        self.addCleanup(self.store.close)
        _seed_active_day(self.store, "XNSE", OPEN)
        self.calls: list[str] = []
        self.stopped: list[str] = []
        self.outcome: dict[str, object] = {
            "ok": True,
            "executed": True,
            "status": "completed",
            "monitoring_cycle_id": "mon_test",
            "decision_run_id": "drun_test",
            "decision_status": "completed",
        }

    def _orchestrator(
        self,
        *,
        authorized: bool = True,
        lease_valid: bool = True,
    ) -> SessionOrchestrator:
        def cycle(_exchange: str, _moment: datetime) -> dict[str, object]:
            self.calls.append("cycle")
            return dict(self.outcome)

        def runtime_status(_exchange: str) -> dict[str, object]:
            return {"mode": "autonomous", "lease": {"valid": lease_valid}}

        def authorization(_exchange: str, _moment: datetime) -> AuthorizationOutcome:
            if authorized:
                return _allowed(_exchange, _moment)
            return AuthorizationOutcome(
                allowed=False,
                code="AUTHORIZATION_EXPIRED",
                reason="the grant expired",
            )

        def stop(_exchange: str, _moment: datetime, reason: str) -> dict[str, object]:
            self.stopped.append(reason)
            return {"stopped": True, "status": "disabled"}

        return SessionOrchestrator(
            self.store,
            exchanges=["XNSE"],
            hooks=OrchestratorHooks(
                authorization=authorization,
                runtime_status=runtime_status,
                cycle=cycle,
                stop=stop,
            ),
            clock=lambda: OPEN,
        )

    def test_an_authorized_active_runtime_invokes_the_cycle(self) -> None:
        result = self._orchestrator().tick(OPEN).to_dict()
        self.assertEqual(self.calls, ["cycle"])
        cycle = next(row for row in result["actions"] if row["action"] == "cycle")
        self.assertTrue(cycle["executed"])
        self.assertEqual(cycle["outcome"], "completed")
        events = self.store.session_events(limit=20)
        self.assertIn("cycle", [event["kind"] for event in events])

    def test_an_active_lease_without_a_cycle_is_not_reported_as_one(self) -> None:
        self.outcome = {"ok": True, "executed": False, "status": "idle"}
        result = self._orchestrator().tick(OPEN).to_dict()
        cycle = next(row for row in result["actions"] if row["action"] == "cycle")
        self.assertFalse(cycle["executed"])
        self.assertEqual(cycle["outcome"], "idle")
        events = self.store.session_events(limit=20)
        self.assertNotIn("cycle", [event["kind"] for event in events])
        state = self.store.session_state("XNSE", OPEN.date().isoformat()) or {}
        self.assertEqual(state["last_action"], "supervise")

    def test_an_invalid_lease_prevents_the_cycle(self) -> None:
        result = self._orchestrator(lease_valid=False).tick(OPEN).to_dict()
        self.assertEqual(self.calls, [])
        self.assertEqual(result["exchanges"][0]["lifecycle"], "blocked")

    def test_a_revoked_authorization_stops_the_cycle_and_the_runtime(self) -> None:
        result = self._orchestrator(authorized=False).tick(OPEN).to_dict()
        self.assertEqual(self.calls, [])
        self.assertTrue(self.stopped)
        self.assertEqual(result["exchanges"][0]["lifecycle"], "blocked")
        events = self.store.session_events(limit=20)
        self.assertTrue(
            any(
                event["kind"] == "authorization"
                and event["outcome"] == "blocked"
                for event in events
            )
        )

    def test_a_closed_exchange_receives_no_cycle(self) -> None:
        orchestrator = self._orchestrator()
        result = orchestrator.tick(CLOSED).to_dict()
        self.assertEqual(self.calls, [])
        self.assertTrue(
            any(row["action"] == "close" for row in result["actions"]),
            result["actions"],
        )

    def test_a_cycle_exception_is_recorded_without_an_order(self) -> None:
        def cycle(_exchange: str, _moment: datetime) -> dict[str, object]:
            self.calls.append("cycle")
            raise RuntimeError("provider unavailable")

        orchestrator = SessionOrchestrator(
            self.store,
            exchanges=["XNSE"],
            hooks=OrchestratorHooks(
                authorization=_allowed,
                runtime_status=lambda _exchange: {
                    "mode": "autonomous",
                    "lease": {"valid": True},
                },
                cycle=cycle,
            ),
            clock=lambda: OPEN,
        )
        result = orchestrator.tick(OPEN).to_dict()
        cycle_row = next(row for row in result["actions"] if row["action"] == "cycle")
        self.assertEqual(cycle_row["outcome"], "failed")
        self.assertIn("provider unavailable", " ".join(cycle_row["errors"]))
        state = self.store.session_state("XNSE", OPEN.date().isoformat()) or {}
        self.assertIn("provider unavailable", state["last_error"])


class ExchangeIsolationTests(unittest.TestCase):
    """A failure in one exchange's cycle must not disable the other."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.stores: dict[str, AutonomyStore] = {}
        for mic in ("XNSE", "XBOM"):
            path = self.base / mic / "novamarket.sqlite3"
            path.parent.mkdir(parents=True)
            store = AutonomyStore(path)
            _seed_active_day(store, mic, OPEN)
            self.stores[mic] = store

    def tearDown(self) -> None:
        for store in self.stores.values():
            store.close()

    def test_one_failure_does_not_stop_the_other_exchange(self) -> None:
        calls: dict[str, int] = {"XNSE": 0, "XBOM": 0}

        def cycle(mic: str):
            def run(_exchange: str, _moment: datetime) -> dict[str, object]:
                calls[mic] += 1
                if mic == "XNSE":
                    raise RuntimeError("XNSE provider failed")
                return {
                    "ok": True,
                    "exchange": mic,
                    "executed": True,
                    "status": "completed",
                    "monitoring_cycle_id": f"mon_{mic}",
                }

            return run

        results: dict[str, dict[str, object]] = {}
        for mic in ("XNSE", "XBOM"):
            orchestrator = SessionOrchestrator(
                self.stores[mic],
                exchanges=[mic],
                hooks=OrchestratorHooks(
                    authorization=_allowed,
                    runtime_status=lambda _exchange: {
                        "mode": "autonomous",
                        "lease": {"valid": True},
                    },
                    cycle=cycle(mic),
                ),
                clock=lambda: OPEN,
            )
            results[mic] = orchestrator.tick(OPEN).to_dict()

        xnse = next(
            row for row in results["XNSE"]["actions"] if row["action"] == "cycle"
        )
        xbom = next(
            row for row in results["XBOM"]["actions"] if row["action"] == "cycle"
        )
        self.assertEqual(xnse["outcome"], "failed")
        self.assertEqual(xbom["outcome"], "completed")
        self.assertTrue(xbom["executed"])
        self.assertEqual(results["XBOM"]["exchanges"][0]["lifecycle"], "active")
        self.assertEqual(calls, {"XNSE": 1, "XBOM": 1})
        xbom_events = self.stores["XBOM"].session_events(limit=20)
        recorded = [
            event for event in xbom_events if event["kind"] == "cycle"
        ]
        self.assertTrue(recorded)
        self.assertEqual(
            recorded[0]["payload"]["cycle"]["monitoring_cycle_id"], "mon_XBOM"
        )
        xnse_events = [
            event
            for event in self.stores["XNSE"].session_events(limit=20)
            if event["kind"] == "cycle"
        ]
        self.assertEqual(xnse_events[0]["outcome"], "failed")
        self.assertFalse(
            xnse_events[0]["payload"]["cycle"]["monitoring_cycle_id"]
        )


class HostPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.path = Path(self._temp.name) / "XNSE" / "novamarket.sqlite3"
        self.path.parent.mkdir(parents=True)
        store = AutonomyStore(self.path)
        store.close()
        self.runtime = AutonomyRuntime(self.path, clock=lambda: OPEN)
        self.runtime.start("autonomous", acknowledge_paper_only=True)
        self.runtime.store.save_monitoring_config(
            MonitoringConfig(exchange="XNSE", interval_seconds=900), now=OPEN
        )
        self.pipeline = HostPipeline(
            "XNSE", self.path, self.runtime, clock=lambda: OPEN
        )

    async def asyncTearDown(self) -> None:
        await self.pipeline.close()
        with contextlib.suppress(Exception):
            self.runtime.stop(reason="test cleanup")
        self.runtime.close()
        self._temp.cleanup()

    async def test_idle_tick_is_not_reported_as_a_cycle_then_a_real_cycle_runs(self) -> None:
        await self.pipeline.prepare()
        service = self.pipeline.service
        assert service is not None
        with mock.patch.object(service, "_runtime_tick", mock.AsyncMock()):
            idle = await service.hosted_tick()
        self.assertFalse(idle["executed"])
        self.assertEqual(idle["status"], "idle")

        fake = _FakeDiscovery()
        previous = service._discovery_engine
        if previous is not None:
            await previous.close()
        service._discovery_engine = fake
        service._discovery_store = None
        engine = service._ensure_market_data()
        engine.register_instrument(
            Instrument.create(
                symbol="ALPHA",
                exchange="NSE",
                mic="XNSE",
                currency="INR",
                timezone="Asia/Kolkata",
                asset_class=AssetClass.EQUITY,
                provider_symbols={"yahoo": "ALPHA.NS"},
            )
        )

        first = await service.hosted_tick()
        self.assertTrue(first["executed"], first)
        self.assertEqual(first["status"], "completed", first)
        self.assertTrue(first["monitoring_cycle_id"])
        self.assertEqual(fake.calls, 1)

        second = await service.hosted_tick()
        self.assertFalse(second["executed"], second)
        self.assertEqual(fake.calls, 1)

        snapshot = pipeline_snapshot(self.path, mic="XNSE", now=OPEN)
        self.assertTrue(snapshot["available"])
        self.assertEqual(
            snapshot["monitoring"]["last_cycle"]["cycle_id"],
            first["monitoring_cycle_id"],
        )
        self.assertTrue(snapshot["runtime"]["lease_valid"])
        self.assertIn("counts", snapshot["execution"])
        self.assertIn("last_run", snapshot["decision"])

    async def test_a_stopped_or_unleased_runtime_refuses_without_a_cycle(self) -> None:
        refused = HostPipeline(
            "XNSE",
            self.path,
            _FakeRuntime(mode="disabled", valid=False),
            clock=lambda: OPEN,
        )
        body = await refused.cycle()
        self.assertEqual(body["status"], "refused")
        self.assertFalse(body["executed"])
        self.assertIn("mode", body["reason"])
        await refused.close()

    async def test_a_monitoring_runtime_is_admitted_for_analysis_but_cannot_execute(self) -> None:
        self.runtime.stop(reason="monitoring test")
        started = self.runtime.start("monitoring")
        self.assertEqual(started["mode"], "monitoring")
        await self.pipeline.prepare()
        self.assertEqual(self.pipeline._runtime_gate(), "")
        service = self.pipeline.service
        assert service is not None
        execution = service._ensure_autonomy_execution()
        body = await execution.maybe_run()
        self.assertEqual(body["status"], "skipped")
        self.assertEqual(body["reason"], "runtime_not_autonomous")
        snapshot = pipeline_snapshot(self.path, mic="XNSE", now=OPEN)
        self.assertEqual(
            snapshot["execution"]["counts"].get("execution_orders", 0), 0
        )

    async def test_a_closed_pipeline_refuses_further_cycles(self) -> None:
        pipeline = HostPipeline(
            "XNSE", self.path, _FakeRuntime(), clock=lambda: OPEN
        )

        class _Counting:
            def __init__(self) -> None:
                self.calls = 0

            async def hosted_tick(self) -> dict[str, object]:
                self.calls += 1
                return {"ok": True, "executed": True, "status": "completed"}

            async def close_hosted(self) -> dict[str, object]:
                return {"ok": True}

        counting = _Counting()
        pipeline._service = counting  # type: ignore[assignment]
        pipeline._prepared = True
        await pipeline.close()
        body = await pipeline.cycle()
        self.assertEqual(body["status"], "refused")
        self.assertEqual(counting.calls, 0)

    async def test_a_pipeline_exception_is_recorded_not_raised(self) -> None:
        pipeline = HostPipeline(
            "XNSE", self.path, _FakeRuntime(), clock=lambda: OPEN
        )

        class _Broken:
            async def hosted_tick(self) -> dict[str, object]:
                raise RuntimeError("engine crashed")

        pipeline._service = _Broken()  # type: ignore[assignment]
        pipeline._prepared = True
        body = await pipeline.cycle()
        self.assertEqual(body["status"], "failed")
        self.assertFalse(body["executed"])
        self.assertIn("engine crashed", " ".join(body["errors"]))
        await pipeline.close()


class TwoExchangePipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base = Path(self._temp.name)
        self.pipelines: dict[str, HostPipeline] = {}
        self.runtimes: dict[str, AutonomyRuntime] = {}
        self.meta = {
            "XNSE": ("ALPHA", "NSE"),
            "XBOM": ("BETA", "BSE"),
        }
        for mic in self.meta:
            path = base / mic / "novamarket.sqlite3"
            path.parent.mkdir(parents=True)
            AutonomyStore(path).close()
            runtime = AutonomyRuntime(path, clock=lambda: OPEN)
            runtime.start("autonomous", acknowledge_paper_only=True)
            runtime.store.save_monitoring_config(
                MonitoringConfig(exchange=mic), now=OPEN
            )
            self.runtimes[mic] = runtime
            self.pipelines[mic] = HostPipeline(
                mic, path, runtime, clock=lambda: OPEN
            )

    async def asyncTearDown(self) -> None:
        for pipeline in self.pipelines.values():
            await pipeline.close()
        for runtime in self.runtimes.values():
            with contextlib.suppress(Exception):
                runtime.stop(reason="test cleanup")
            runtime.close()
        self._temp.cleanup()

    async def test_both_exchanges_run_and_record_their_own_cycles(self) -> None:
        for mic, (symbol, exchange) in self.meta.items():
            pipeline = self.pipelines[mic]
            await pipeline.prepare()
            service = pipeline.service
            assert service is not None
            previous = service._discovery_engine
            if previous is not None:
                await previous.close()
            service._discovery_engine = _FakeDiscovery(mic=mic, symbol=symbol)
            service._discovery_store = None
            engine = service._ensure_market_data()
            engine.register_instrument(
                Instrument.create(
                    symbol=symbol,
                    exchange=exchange,
                    mic=mic,
                    currency="INR",
                    timezone="Asia/Kolkata",
                    asset_class=AssetClass.EQUITY,
                    provider_symbols={
                        "yahoo": f"{symbol}.NS" if exchange == "NSE" else f"{symbol}.BO"
                    },
                )
            )

        results = {
            mic: await self.pipelines[mic].cycle()
            for mic in self.meta
        }
        for result in results.values():
            self.assertTrue(result["executed"], result)
            self.assertEqual(result["status"], "completed", result)
            self.assertTrue(result["monitoring_cycle_id"], result)
        self.assertNotEqual(
            results["XNSE"]["monitoring_cycle_id"],
            results["XBOM"]["monitoring_cycle_id"],
        )
        for mic in self.meta:
            snapshot = pipeline_snapshot(
                self.pipelines[mic].path, mic=mic, now=OPEN
            )
            last = snapshot["monitoring"]["last_cycle"]
            self.assertEqual(last["cycle_id"], results[mic]["monitoring_cycle_id"])
            self.assertEqual(last["exchange"], mic)


class CampaignTickIsolationTests(unittest.TestCase):
    def test_an_unexpected_orchestrator_failure_does_not_skip_the_other(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stores: list[tuple[str, Path]] = []
            for mic in ("XNSE", "XBOM"):
                path = base / mic / "novamarket.sqlite3"
                path.parent.mkdir(parents=True)
                AutonomyStore(path).close()
                stores.append((mic, path))
            campaign = Campaign(stores, clock=OPEN)
            try:
                class _Tick:
                    def to_dict(self) -> dict[str, object]:
                        return {"ok": True, "exchanges": [], "actions": []}

                campaign._orchestrators["XNSE"].tick = mock.Mock(
                    side_effect=RuntimeError("store corrupt")
                )
                campaign._orchestrators["XBOM"].tick = mock.Mock(
                    return_value=_Tick()
                )
                result = campaign.tick()
            finally:
                campaign.close()
        rows = {row["exchange"]: row for row in result["results"]}
        self.assertFalse(rows["XNSE"]["ok"])
        self.assertEqual(rows["XNSE"]["cycle"]["outcome"], "failed")
        self.assertTrue(rows["XBOM"]["ok"])


class _HeartbeatRuntime:
    def __init__(self, *, mode: str, held: bool, renewed: bool = False) -> None:
        self.mode = mode
        self.held = held
        self.renewed = renewed
        self.calls = 0

    def status(self) -> dict[str, object]:
        return {"mode": self.mode, "lease": {"held": self.held, "valid": self.held}}

    def heartbeat(self) -> bool:
        self.calls += 1
        return self.renewed


class CampaignMonitoringStartTests(unittest.TestCase):
    def test_the_campaign_can_start_monitoring_without_a_grant(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        class _Runtime:
            closed = False

            def __init__(self) -> None:
                self.started: list[str] = []

            def start(self, mode: str, **_kwargs: object) -> dict[str, object]:
                self.started.append(mode)
                return {"mode": mode, "runtime_state": "running", "lease": {}}

        class _Pipeline:
            def __init__(self) -> None:
                self.authorization: object = None
                self.prepared = False

            def set_authorization(self, callback: object) -> None:
                self.authorization = callback

            async def prepare(self) -> dict[str, object]:
                self.prepared = True
                return {"ok": True}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "XNSE" / "novamarket.sqlite3"
            path.parent.mkdir(parents=True)
            AutonomyStore(path).close()
            campaign = Campaign(
                [("XNSE", path)],
                clock=OPEN,
                enable_runtime_actions=True,
                enable_monitoring_actions=True,
            )
            runtime = _Runtime()
            pipeline = _Pipeline()
            campaign._ensure_runtime = lambda _mic: runtime  # type: ignore[method-assign]
            campaign._pipeline = lambda _mic, _owner=None: pipeline  # type: ignore[method-assign]
            try:
                result = campaign._orchestrators["XNSE"].hooks.start_monitoring(
                    "XNSE", OPEN
                )
            finally:
                campaign.close()
        self.assertEqual(runtime.started, ["monitoring"])
        self.assertTrue(pipeline.prepared)
        self.assertTrue(callable(pipeline.authorization))
        self.assertEqual(result["mode"], "monitoring")


class PipelineAuthorizationWiringTests(unittest.TestCase):
    def test_set_authorization_forwards_to_the_open_service(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pipeline = HostPipeline(
                "XNSE", Path(directory) / "novamarket.sqlite3", object(), clock=lambda: OPEN
            )
            service = mock.Mock()
            pipeline._service = service
            callback = lambda: True  # noqa: E731 - a tiny test callable
            pipeline.set_authorization(callback)
        service.set_autonomy_authorization.assert_called_once_with(callback)


class CampaignHeartbeatTests(unittest.TestCase):
    def test_a_disabled_runtime_without_a_lease_is_not_renewed(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stores: list[tuple[str, Path]] = []
            for mic in ("XNSE", "XBOM"):
                path = base / mic / "novamarket.sqlite3"
                path.parent.mkdir(parents=True)
                AutonomyStore(path).close()
                stores.append((mic, path))
            campaign = Campaign(
                stores,
                clock=OPEN,
                enable_runtime_actions=True,
                enable_monitoring_actions=True,
            )
            disabled = _HeartbeatRuntime(mode="disabled", held=False)
            campaign._runtimes["XNSE"] = disabled
            try:
                self.assertEqual(campaign.heartbeat(), {})
                self.assertEqual(disabled.calls, 0)
            finally:
                campaign.close()

    def test_an_active_runtime_without_a_lease_still_reports_failure(self) -> None:
        from novacontrol.novamarket.autonomy.campaign import Campaign

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stores: list[tuple[str, Path]] = []
            for mic in ("XNSE", "XBOM"):
                path = base / mic / "novamarket.sqlite3"
                path.parent.mkdir(parents=True)
                AutonomyStore(path).close()
                stores.append((mic, path))
            campaign = Campaign(
                stores,
                clock=OPEN,
                enable_runtime_actions=True,
                enable_monitoring_actions=True,
            )
            active = _HeartbeatRuntime(
                mode="monitoring", held=True, renewed=False
            )
            campaign._runtimes["XNSE"] = active
            try:
                self.assertEqual(campaign.heartbeat(), {"XNSE": False})
                self.assertEqual(active.calls, 1)
            finally:
                campaign.close()


class _StubCampaign:
    def __init__(self, executed: bool) -> None:
        self.executed = executed

    def recover(self) -> dict[str, object]:
        return {"recovered": False}

    def session_states(self, *, limit: int = 20) -> list[dict[str, object]]:
        return []

    def heartbeat(self) -> dict[str, bool]:
        return {}

    def tick(self) -> dict[str, object]:
        return {
            "ok": True,
            "results": [
                {
                    "exchange": "XNSE",
                    "ok": True,
                    "blocking": [],
                    "cycle": {
                        "exchange": "XNSE",
                        "action": "cycle",
                        "outcome": "completed" if self.executed else "idle",
                        "executed": self.executed,
                    },
                }
            ],
        }

    def next_operation(self) -> dict[str, object]:
        return {"action": "supervise", "at": OPEN.isoformat()}

    def shutdown(self, *, reason: str = "") -> dict[str, object]:
        return {}

    def close(self) -> None:
        return None


class HostStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.stores: list[tuple[str, Path]] = []
        for mic in ("XNSE", "XBOM"):
            path = self.base / mic / "novamarket.sqlite3"
            path.parent.mkdir(parents=True)
            AutonomyStore(path).close()
            self.stores.append((mic, path))
        self.config = HostConfig(
            path=self.base / "service.json",
            root=ROOT,
            python=Path(__import__("sys").executable),
            stores=tuple(self.stores),
            data_dir=self.base / "service",
            interval_seconds=5,
            runtime_actions=False,
        )

    def test_a_lease_only_tick_does_not_advance_last_cycle_at(self) -> None:
        result = HostService(
            self.config, clock=OPEN, campaign=_StubCampaign(executed=False)
        ).run(max_ticks=1, install_signals=False)
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            state = store.state()
        finally:
            store.close()
        self.assertEqual(state["last_cycle_at"], "")

    def test_an_executed_cycle_advances_last_cycle_at(self) -> None:
        result = HostService(
            self.config, clock=OPEN, campaign=_StubCampaign(executed=True)
        ).run(max_ticks=1, install_signals=False)
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            state = store.state()
        finally:
            store.close()
        self.assertTrue(state["last_cycle_at"])

    def test_lease_failures_are_recorded_as_transitions_not_per_tick(self) -> None:
        class _SequencedCampaign(_StubCampaign):
            def __init__(self) -> None:
                super().__init__(executed=False)
                self.sequence = [
                    {},
                    {"XNSE": False},
                    {"XNSE": False},
                    {"XNSE": True},
                    {"XNSE": False},
                ]

            def heartbeat(self) -> dict[str, bool]:
                return self.sequence.pop(0) if self.sequence else {}

        result = HostService(
            self.config, clock=OPEN, campaign=_SequencedCampaign()
        ).run(max_ticks=5, install_signals=False)
        self.assertTrue(result["ok"], result)
        store = HostStore(self.config.db_path)
        try:
            kinds = [row["kind"] for row in store.events(limit=50)]
        finally:
            store.close()
        self.assertEqual(kinds.count("lease.renewal_failed"), 2, kinds)
        self.assertEqual(kinds.count("lease.renewal_recovered"), 1, kinds)

    def test_status_separates_lease_cycle_decision_and_execution(self) -> None:
        from novacontrol.novamarket.host.supervisor import service_status

        store = AutonomyStore(self.stores[0][1])
        try:
            store.create_monitoring_cycle(
                {
                    "cycle_id": "mon_status",
                    "cycle_key": "monitoring:XNSE:2026-11-30:mon_status",
                    "owner_id": "host-test",
                    "mode": "autonomous",
                    "exchange": "XNSE",
                    "trading_date": "2026-11-30",
                    "calendar_verified": True,
                    "calendar_source": "marketdata/calendar.py",
                    "session_state": "trading_session",
                    "session_eligible": True,
                    "phase": "completed",
                    "status": "completed",
                    "trigger": "scheduled",
                    "started_at": OPEN.isoformat(),
                    "rotation_start": 0,
                },
                now=OPEN,
            )
        finally:
            store.close()
        payload = service_status(
            self.config, now=OPEN, include_autostart=False
        ).to_dict()
        xnse = next(row for row in payload["exchanges"] if row["exchange"] == "XNSE")
        pipeline = xnse["pipeline"]
        self.assertTrue(pipeline["available"])
        self.assertEqual(
            pipeline["monitoring"]["last_cycle"]["cycle_id"], "mon_status"
        )
        self.assertIsNone(pipeline["decision"]["last_run"])
        self.assertEqual(pipeline["execution"]["counts"], {})
        self.assertFalse(pipeline["runtime"].get("lease_valid", False))

    def test_restart_passes_the_old_identity_to_the_wait(self) -> None:
        from novacontrol.novamarket.host import supervisor as host_supervisor
        from novacontrol.novamarket.host.supervisor import ServiceStatus

        current = ServiceStatus(
            {"service": {"effective_status": "running", "service_id": "svc_old"}}
        )
        with (
            mock.patch.object(
                host_supervisor, "service_status", return_value=current
            ),
            mock.patch.object(
                host_supervisor,
                "wait_for_status",
                return_value={"service": {"effective_status": "running"}},
            ) as wait,
        ):
            result = host_supervisor.restart_service(self.config, actor="test")
        self.assertTrue(result["ok"])
        self.assertEqual(wait.call_args.kwargs["newer_than"], "svc_old")

    def test_host_cli_loads_dotenv_before_configuration(self) -> None:
        from novacontrol.novamarket.host import __main__ as host_cli

        with (
            mock.patch.object(host_cli, "load_dotenv", return_value=()) as load,
            mock.patch.object(
                host_cli,
                "_service_from",
                side_effect=host_cli.HostConfigError("missing test config"),
            ),
        ):
            code = host_cli.main(["logs", "--config", "missing.json"])

        self.assertEqual(code, 3)
        load.assert_called_once_with()

    def test_host_cli_also_loads_dotenv_from_the_configured_root(self) -> None:
        from novacontrol.novamarket.host import __main__ as host_cli

        config = SimpleNamespace(root=ROOT, path=Path("service.json"))
        with (
            mock.patch.object(host_cli, "load_dotenv", return_value=()) as load,
            mock.patch.object(host_cli, "_service_from", return_value=config),
            mock.patch.object(
                host_cli,
                "service_status",
                return_value=SimpleNamespace(to_dict=lambda: {"ok": True}),
            ),
        ):
            code = host_cli.main(["status", "--config", "service.json"])

        self.assertEqual(code, 0)
        self.assertIn(mock.call(start=ROOT), load.call_args_list)

    def test_restart_wait_rejects_the_old_process_identity(self) -> None:
        from novacontrol.novamarket.host.supervisor import ServiceStatus

        old = ServiceStatus(
            {"service": {"effective_status": "running", "service_id": "svc_old"}}
        )
        new = ServiceStatus(
            {"service": {"effective_status": "running", "service_id": "svc_new"}}
        )
        with mock.patch.object(
            __import__(
                "novacontrol.novamarket.host.supervisor",
                fromlist=["service_status"],
            ),
            "service_status",
            side_effect=[old, old, new],
        ):
            status = wait_for_status(self.config, newer_than="svc_old", timeout_seconds=3)
        self.assertEqual(status["service"]["service_id"], "svc_new")


if __name__ == "__main__":
    unittest.main()

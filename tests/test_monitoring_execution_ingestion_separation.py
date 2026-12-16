"""Source-level separation of monitoring, execution and official ingestion."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from novacontrol.novamarket.autonomy.campaign import Campaign
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.autonomy_execution import (
    AutonomyExecutionError,
    AutonomyPaperExecution,
)
from novacontrol.novamarket.host.config import HostConfig, HostConfigError
from novacontrol.novamarket.host.supervisor import HostService, service_status
from novacontrol.novamarket.service import NovaMarketService

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def _store(base: Path, name: str = "novamarket.sqlite3") -> Path:
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    AutonomyStore(path).close()
    return path


def _config(base: Path, **kwargs: object) -> HostConfig:
    return HostConfig(
        path=base / "service.json",
        root=base,
        python=Path(sys.executable),
        stores=(("XNSE", _store(base / "XNSE")),),
        data_dir=base / "service",
        **kwargs,  # type: ignore[arg-type]
    )


class HostConfigCapabilityTests(unittest.TestCase):
    def test_defaults_disable_every_capability(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = _config(Path(directory))
        self.assertFalse(config.runtime_actions)
        self.assertFalse(config.monitoring_actions)
        self.assertFalse(config.ingest_actions)
        self.assertFalse(config.effective_capabilities()["autonomous_execution"])
        self.assertFalse(config.effective_capabilities()["monitoring_cycles"])
        self.assertFalse(config.effective_capabilities()["official_ingestion"])

    def test_missing_keys_stay_disabled_and_unknown_keys_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(base)
            config.write()
            payload = json.loads(config.path.read_text(encoding="utf-8"))
            for key in ("runtime_actions", "monitoring_actions", "ingest_actions"):
                payload.pop(key)
            config.path.write_text(json.dumps(payload), encoding="utf-8")
            loaded = HostConfig.load(config.path)
            self.assertFalse(loaded.runtime_actions)
            self.assertFalse(loaded.monitoring_actions)
            self.assertFalse(loaded.ingest_actions)

            payload["runtime_action"] = True
            config.path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(HostConfigError):
                HostConfig.load(config.path)

    def test_a_non_boolean_capability_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(base)
            config.write()
            payload = json.loads(config.path.read_text(encoding="utf-8"))
            payload["monitoring_actions"] = "true"
            config.path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(HostConfigError):
                HostConfig.load(config.path)

    def test_an_unsupported_version_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(base)
            config.write()
            payload = json.loads(config.path.read_text(encoding="utf-8"))
            payload["version"] = 2
            config.path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(HostConfigError):
                HostConfig.load(config.path)

    def test_capabilities_round_trip_independently(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(
                base,
                runtime_actions=False,
                monitoring_actions=True,
                ingest_actions=False,
            )
            loaded = HostConfig.load(config.write())
        self.assertFalse(loaded.runtime_actions)
        self.assertTrue(loaded.monitoring_actions)
        self.assertFalse(loaded.ingest_actions)
        self.assertTrue(loaded.effective_capabilities()["monitoring_lifecycle"])
        self.assertFalse(loaded.effective_capabilities()["autonomous_execution"])


class _Runtime:
    closed = False

    def __init__(self) -> None:
        self.started: list[str] = []
        self.heartbeats = 0

    def start(self, mode: str, **_kwargs: object) -> dict[str, object]:
        self.started.append(mode)
        return {
            "mode": mode,
            "runtime_state": "running",
            "lease": {"valid": True, "held": True},
        }

    def status(self) -> dict[str, object]:
        return {
            "mode": "monitoring",
            "lease": {"valid": True, "held": True},
        }

    def heartbeat(self) -> bool:
        self.heartbeats += 1
        return True

    def close(self) -> None:
        return None


class _Pipeline:
    closed = False

    def __init__(self) -> None:
        self.authorization: object = None
        self.prepared = False

    def set_authorization(self, callback: object) -> None:
        self.authorization = callback

    async def prepare(self) -> dict[str, object]:
        self.prepared = True
        return {"ok": True, "exchange": "XNSE"}

    async def cycle(self) -> dict[str, object]:
        return {"ok": True, "executed": True, "status": "completed"}

    async def close(self) -> dict[str, object]:
        return {"ok": True}


class CampaignSeparationTests(unittest.TestCase):
    def _campaign(self, base: Path, **kwargs: object) -> Campaign:
        return Campaign(
            [("XNSE", _store(base))],
            clock=NOW,
            **kwargs,  # type: ignore[arg-type]
        )

    def test_monitoring_only_exposes_monitoring_and_not_execution_or_ingest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            campaign = self._campaign(
                Path(directory),
                enable_runtime_actions=False,
                enable_monitoring_actions=True,
                enable_ingest_actions=False,
            )
            try:
                hooks = campaign._orchestrators["XNSE"].hooks
                self.assertIsNotNone(hooks.start_monitoring)
                self.assertIsNone(hooks.start)
                self.assertIsNone(hooks.ingest)
                self.assertIsNotNone(hooks.cycle)
                self.assertIsNotNone(hooks.premarket)
                self.assertIsNotNone(hooks.market_open)
            finally:
                campaign.close()

    def test_all_disabled_exposes_no_action_hook(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            campaign = self._campaign(Path(directory))
            try:
                hooks = campaign._orchestrators["XNSE"].hooks
                for name in (
                    "start",
                    "start_monitoring",
                    "stop",
                    "cycle",
                    "premarket",
                    "market_open",
                    "ingest",
                ):
                    self.assertIsNone(getattr(hooks, name), name)
            finally:
                campaign.close()

    def test_monitoring_starts_without_a_grant_and_runs_a_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            campaign = self._campaign(
                Path(directory), enable_monitoring_actions=True
            )
            runtime = _Runtime()
            pipeline = _Pipeline()
            campaign._ensure_runtime = lambda _mic: runtime  # type: ignore[method-assign]
            campaign._pipeline = (  # type: ignore[method-assign]
                lambda _mic, _owner=None: pipeline
            )
            try:
                hooks = campaign._orchestrators["XNSE"].hooks
                started = hooks.start_monitoring("XNSE", NOW)  # type: ignore[misc]
                campaign._pipelines["XNSE"] = pipeline
                campaign._runtimes["XNSE"] = runtime
                completed = hooks.cycle("XNSE", NOW)  # type: ignore[misc]
                renewed = campaign.heartbeat()
            finally:
                campaign.close()
        self.assertEqual(started["mode"], "monitoring")
        self.assertEqual(runtime.started, ["monitoring"])
        self.assertTrue(pipeline.prepared)
        self.assertTrue(callable(pipeline.authorization))
        self.assertEqual(completed["status"], "completed")
        self.assertTrue(completed["executed"])
        self.assertEqual(renewed["XNSE"], True)

    def test_autonomous_start_requires_a_grant_even_when_enabled(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            campaign = self._campaign(
                Path(directory),
                enable_runtime_actions=True,
                enable_monitoring_actions=True,
            )
            snapshot = SimpleNamespace(
                mic="XNSE",
                exchange="NSE",
                autonomy_config={"portfolio_ids": ["pf_test"]},
                instruments=({"instrument_id": "XNSE:TEST"},),
                portfolios=(),
                strategies=(),
                risk_policies={},
            )
            try:
                hooks = campaign._orchestrators["XNSE"].hooks
                with (
                    mock.patch(
                        "novacontrol.novamarket.autonomy.campaign.read_store_snapshot",
                        return_value=snapshot,
                    ),
                    self.assertRaises(RuntimeError) as caught,
                ):
                    hooks.start("XNSE", NOW)  # type: ignore[misc]
            finally:
                campaign.close()
        self.assertIn("authorization", str(caught.exception).lower())

    def test_official_ingestion_is_blocked_at_every_campaign_entry_point(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            campaign = self._campaign(base, enable_monitoring_actions=True)
            try:
                hooks = campaign._orchestrators["XNSE"].hooks
                self.assertIsNone(hooks.ingest)
                with mock.patch(
                    "novacontrol.novamarket.marketdata.nse_bhavcopy.import_nse_bhavcopy"
                ) as importer:
                    result = campaign._ingest(
                        "XNSE", datetime(2026, 12, 11, 18, 30, tzinfo=UTC)
                    )
                campaign._record_ingest(
                    "XNSE",
                    datetime(2026, 12, 11).date(),
                    NOW,
                    "passed",
                    {"attempts": 1},
                )
                action = campaign._stores["XNSE"].session_action(
                    "XNSE:2026-12-11:ingest_official"
                )
            finally:
                campaign.close()
        self.assertEqual(result["status"], "disabled", result)
        self.assertIn("ingest_actions=false", result["reason"])
        importer.assert_not_called()
        self.assertIsNone(action)

    def test_official_ingestion_requests_a_bounded_backfill_range(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            campaign = self._campaign(base, enable_ingest_actions=True)
            fake = {
                "sessions": [
                    {
                        "date": "2026-12-11",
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
            moment = datetime(2026, 12, 11, 13, 0, tzinfo=UTC)
            try:
                with mock.patch(
                    "novacontrol.novamarket.marketdata.nse_bhavcopy.import_nse_bhavcopy",
                    return_value=dict(fake),
                ) as importer:
                    result = campaign._ingest("XNSE", moment)
            finally:
                campaign.close()
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(importer.call_args.kwargs["start"].isoformat(), "2026-11-11")
        self.assertEqual(importer.call_args.kwargs["end"].isoformat(), "2026-12-11")
        self.assertEqual(importer.call_args.kwargs["max_sessions"], 30)


class CapabilityMatrixTests(unittest.TestCase):
    def test_all_eight_combinations_expose_only_explicit_actions(self) -> None:
        for bits in range(8):
            runtime = bool(bits & 1)
            monitoring = bool(bits & 2)
            ingest = bool(bits & 4)
            with self.subTest(
                runtime_actions=runtime,
                monitoring_actions=monitoring,
                ingest_actions=ingest,
            ), tempfile.TemporaryDirectory() as directory:
                campaign = Campaign(
                    [("XNSE", _store(Path(directory)))],
                    clock=NOW,
                    enable_runtime_actions=runtime,
                    enable_monitoring_actions=monitoring,
                    enable_ingest_actions=ingest,
                )
                try:
                    hooks = campaign._orchestrators["XNSE"].hooks
                    self.assertEqual(hooks.start is not None, runtime)
                    self.assertEqual(hooks.start_monitoring is not None, monitoring)
                    self.assertEqual(hooks.premarket is not None, monitoring)
                    self.assertEqual(hooks.market_open is not None, monitoring)
                    self.assertEqual(hooks.ingest is not None, ingest)
                    self.assertEqual(
                        hooks.cycle is not None, runtime or monitoring
                    )
                    self.assertEqual(
                        hooks.stop is not None, runtime or monitoring
                    )
                    capabilities = campaign.status()["capabilities"]
                    self.assertEqual(
                        capabilities["autonomous_execution"], runtime
                    )
                    self.assertEqual(
                        capabilities["monitoring_lifecycle"], monitoring
                    )
                    self.assertEqual(
                        capabilities["monitoring_cycles"], monitoring
                    )
                    self.assertEqual(
                        capabilities["official_ingestion"], ingest
                    )
                finally:
                    campaign.close()


class HostIngestionIsolationTests(unittest.TestCase):
    def test_a_default_host_tick_never_calls_the_official_importer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(base)
            moment = datetime(2026, 12, 9, 20, 50, tzinfo=UTC)
            with mock.patch.object(Campaign, "_ingest") as importer:
                result = HostService(config, clock=moment).run(
                    max_ticks=1, install_signals=False
                )
            store = AutonomyStore(config.stores[0][1])
            try:
                actions = [
                    row
                    for row in store.session_actions(exchange="XNSE", limit=50)
                    if row["action"] == "ingest_official"
                ]
            finally:
                store.close()
        self.assertTrue(result["ok"], result)
        importer.assert_not_called()
        self.assertEqual(actions, [])


class ExecutionBoundaryTests(unittest.TestCase):
    def test_monitoring_is_refused_before_the_grant_callback(self) -> None:
        checks: list[bool] = []
        pipeline = object.__new__(AutonomyPaperExecution)
        pipeline._closed = False
        pipeline._runtime = mock.Mock()
        pipeline._runtime.status.return_value = {
            "mode": "monitoring",
            "lease": {"valid": True},
        }
        pipeline._authorization = lambda: checks.append(True) or True
        with self.assertRaises(AutonomyExecutionError) as caught:
            pipeline._gate()
        self.assertEqual(caught.exception.code, "RUNTIME_NOT_AUTONOMOUS")
        self.assertEqual(checks, [])


class NvmFinalStatusSafetyTests(unittest.TestCase):
    def _service(self, callback: object) -> NovaMarketService:
        service = object.__new__(NovaMarketService)
        service._autonomy_authorization = callback  # type: ignore[attr-defined]
        return service

    def _autonomous_status(self) -> dict[str, object]:
        return {
            "mode": "autonomous",
            "configured_mode": "autonomous",
            "effective_mode": "autonomous",
            "runtime_state": "running",
            "desired_mode": "autonomous",
            "operator_authorized": True,
            "authorization_ready": True,
            "orders_possible": True,
            "lease": {"valid": True},
        }

    def test_autonomous_without_a_callback_is_never_ready_or_order_capable(self) -> None:
        status = self._service(None)._execution_safe_status(self._autonomous_status())
        self.assertFalse(status["authorization_callback_attached"])
        self.assertFalse(status["authorization_ready"])
        self.assertFalse(status["execution_ready"])
        self.assertFalse(status["orders_possible"])
        self.assertFalse(status["ok"])
        self.assertEqual(status["health"]["state"], "blocked")
        self.assertEqual(status["configured_mode"], "autonomous")
        self.assertEqual(status["effective_mode"], "autonomous")
        self.assertEqual(status["operational_status"], "blocked")
        self.assertIn("callback", status["blocking_reason"])

    def test_autonomous_with_a_callback_but_no_grant_is_not_ready(self) -> None:
        status = self._service(lambda: False)._execution_safe_status(
            {**self._autonomous_status(), "operator_authorized": False}
        )
        self.assertTrue(status["authorization_callback_attached"])
        self.assertFalse(status["authorization_ready"])
        self.assertFalse(status["execution_ready"])
        self.assertFalse(status["orders_possible"])
        self.assertEqual(status["operational_status"], "blocked")

    def test_autonomous_with_callback_and_grant_can_report_ready(self) -> None:
        status = self._service(lambda: True)._execution_safe_status(
            self._autonomous_status()
        )
        self.assertTrue(status["authorization_ready"])
        self.assertTrue(status["execution_ready"])
        self.assertTrue(status["orders_possible"])
        self.assertEqual(status["operational_status"], "ready")

    def test_monitoring_is_operational_but_never_order_capable(self) -> None:
        status = self._service(None)._execution_safe_status(
            {
                "mode": "monitoring",
                "configured_mode": "monitoring",
                "effective_mode": "monitoring",
                "runtime_state": "running",
                "operator_authorized": False,
                "orders_possible": True,
                "lease": {"valid": True},
            }
        )
        self.assertEqual(status["operational_status"], "monitoring")
        self.assertFalse(status["execution_ready"])
        self.assertFalse(status["orders_possible"])
        self.assertIn("monitoring", status["blocking_reason"])


class HostWiringTests(unittest.TestCase):
    def test_the_supervisor_passes_independent_flags_to_the_campaign(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            config = _config(
                base,
                runtime_actions=False,
                monitoring_actions=True,
                ingest_actions=False,
            )
            service = HostService(config, clock=NOW)
            campaign = service._service()
            try:
                self.assertFalse(campaign._enable_runtime_actions)
                self.assertTrue(campaign._enable_monitoring_actions)
                self.assertFalse(campaign._enable_ingest_actions)
                status = service_status(config, include_autostart=False).to_dict()
            finally:
                campaign.close()
        self.assertFalse(status["capabilities"]["autonomous_execution"])
        self.assertTrue(status["capabilities"]["monitoring_cycles"])
        self.assertFalse(status["capabilities"]["official_ingestion"])


if __name__ == "__main__":
    unittest.main()

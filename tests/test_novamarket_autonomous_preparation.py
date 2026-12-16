"""Focused coverage for autonomous pre-market preparation.

Every test uses a temporary SQLite store, a pinned session clock and either a
controlled preparer or a fake provider transport.  Nothing here touches the
active API, a live provider, a runtime lease or an order path.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.campaign import Campaign
from novacontrol.novamarket.autonomy.market_status import (
    MarketState,
    classify_market,
)
from novacontrol.novamarket.autonomy.orchestrator import (
    Lifecycle,
    OrchestratorHooks,
    SessionOrchestrator,
    StageOutcome,
)
from novacontrol.novamarket.autonomy.preparation import (
    PreparationVerdict,
    build_preparation_report,
)
from novacontrol.novamarket.autonomy.readiness import Requirement, evaluate_readiness
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.host.config import HostConfig
from novacontrol.novamarket.host.supervisor import service_status
from novacontrol.novamarket.marketdata.models import Instrument
from novacontrol.novamarket.marketdata.providers.base import HttpResponse, HttpTransport
from novacontrol.novamarket.service import NovaMarketService
from test_c7_readiness import _store

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 30, 9, 20, tzinfo=IST)
LATER = NOW + timedelta(minutes=6)


def _ready_report(*, warnings: int = 0):
    items = [Requirement("calendar_coverage.XNSE", "PASS")]
    if warnings:
        items.append(
            Requirement(
                "optional_diagnostic.XNSE",
                "WARN",
                mandatory=False,
                non_blocking_reason="documented diagnostic",
            )
        )
    return evaluate_readiness(items, now=NOW)


def _refresh() -> dict[str, object]:
    return {
        "status": "completed",
        "requested": 1,
        "available": 1,
        "unavailable": 0,
        "skipped": 0,
        "fixtures": 0,
        "errors": [],
        "source_timestamps": [
            {
                "instrument_id": "XNSE:RELIANCE",
                "observed_at": "2026-11-30T03:45:00+00:00",
                "retrieved_at": "2026-11-30T03:50:00+00:00",
                "freshness": "fresh",
            }
        ],
    }


def _proposals() -> dict[str, object]:
    return {
        "status": "completed",
        "active_strategies": 1,
        "evaluated": [
            {
                "signal_id": "sig_1",
                "instrument_id": "XNSE:RELIANCE",
                "strategy_id": "strat_a",
                "signal_type": "BUY",
                "data_quality": "measured",
            }
        ],
        "rejected": [],
        "proposals": [
            {
                "proposal_id": "prop_1",
                "status": "approved",
                "instrument_id": "XNSE:RELIANCE",
            }
        ],
        "errors": [],
        "awaiting_operator": 1,
        "orders_submitted": 0,
        "automated": True,
        "operator_approval": False,
    }


class PreparationVerdictTests(unittest.TestCase):
    def test_ready_and_warning_states_allow_activation(self) -> None:
        ready = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-30",
            market={"state": "PRE_OPEN", "calendar_verified": True},
            readiness=_ready_report(),
            refresh=_refresh(),
            generated_at=NOW,
        )
        self.assertIs(ready.verdict, PreparationVerdict.READY)
        self.assertTrue(ready.verdict.allows_activation)

        warning = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-30",
            market={"state": "PRE_OPEN", "calendar_verified": True},
            readiness=_ready_report(warnings=1),
            refresh=_refresh(),
            proposals=_proposals(),
            generated_at=NOW,
        )
        self.assertIs(warning.verdict, PreparationVerdict.READY_WITH_WARNINGS)
        self.assertTrue(warning.verdict.allows_activation)

    def test_unverified_calendar_fails_closed(self) -> None:
        for market in (
            {"state": "STATUS_UNKNOWN", "calendar_verified": False},
            {"state": "PRE_OPEN"},
            {},
        ):
            report = build_preparation_report(
                exchange="XNSE",
                trading_date="2026-11-30",
                market=market,
                readiness=_ready_report(),
                generated_at=NOW,
            )
            self.assertIs(report.verdict, PreparationVerdict.BLOCKED, market)
            self.assertFalse(report.verdict.allows_activation, market)

    def test_weekend_is_market_closed_not_ready(self) -> None:
        report = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-28",
            market={
                "state": "NON_TRADING_DAY",
                "calendar_verified": True,
                "reason_code": "WEEKEND",
            },
            readiness=_ready_report(),
            generated_at=NOW,
        )
        self.assertIs(report.verdict, PreparationVerdict.MARKET_CLOSED)

    def test_data_failure_is_waiting_and_structural_failure_is_blocked(self) -> None:
        waiting = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-30",
            market={"state": "PRE_OPEN", "calendar_verified": True},
            readiness=_ready_report(),
            refresh={"status": "failed", "errors": ["provider timeout"]},
            generated_at=NOW,
        )
        self.assertIs(waiting.verdict, PreparationVerdict.WAITING_FOR_DATA)
        self.assertTrue(waiting.retryable)

        blocked = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-30",
            market={"state": "PRE_OPEN", "calendar_verified": True},
            readiness=evaluate_readiness(
                [Requirement("portfolio_selection.XNSE", "FAIL", detail="no portfolio")],
                now=NOW,
            ),
            refresh=_refresh(),
            generated_at=NOW,
        )
        self.assertIs(blocked.verdict, PreparationVerdict.BLOCKED)

    def test_an_exception_is_failed_and_retryable(self) -> None:
        report = build_preparation_report(
            exchange="XNSE",
            trading_date="2026-11-30",
            market={"state": "PRE_OPEN", "calendar_verified": True},
            readiness=_ready_report(),
            refresh=_refresh(),
            error="RuntimeError: refresh blew up",
            generated_at=NOW,
        )
        self.assertIs(report.verdict, PreparationVerdict.FAILED)
        self.assertTrue(report.retryable)


    def test_real_calendar_marks_weekend_and_holiday_closed_and_uncovered_blocked(self) -> None:
        weekend = classify_market("XNSE", datetime(2026, 11, 28, 10, 0, tzinfo=IST))
        self.assertIs(weekend.state, MarketState.NON_TRADING_DAY)
        holiday = classify_market("XNSE", datetime(2026, 12, 25, 10, 0, tzinfo=IST))
        self.assertIs(holiday.state, MarketState.NON_TRADING_DAY)
        uncovered = classify_market("XNSE", datetime(2027, 1, 4, 10, 0, tzinfo=IST))
        self.assertIn(
            uncovered.state,
            {MarketState.CALENDAR_UNAVAILABLE, MarketState.STATUS_UNKNOWN},
        )
        report = build_preparation_report(
            exchange="XNSE",
            trading_date="2027-01-04",
            market=uncovered.to_dict(),
            readiness=_ready_report(),
            generated_at=NOW,
        )
        self.assertIs(report.verdict, PreparationVerdict.BLOCKED)
        self.assertFalse(report.verdict.allows_activation)


class CampaignPremarketTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.base = Path(self._temp.name)
        self.stores = [
            (mic, _store(self.base / mic, mic))
            for mic in ("XNSE", "XBOM")
        ]
        self.calls: list[tuple[str, str]] = []

    def tearDown(self) -> None:
        self._temp.cleanup()

    def preparer(self, mic: str, moment: datetime, phase: str) -> dict[str, object]:
        self.calls.append((mic, phase))
        return _refresh() if phase == "refresh" else _proposals()

    def test_premarket_is_persisted_and_not_replayed(self) -> None:
        campaign = Campaign(
            self.stores,
            clock=NOW,
            enable_monitoring_actions=True,
            premarket_preparer=self.preparer,
        )
        try:
            first = campaign.tick()
            second = campaign.tick()
            action = campaign._stores["XNSE"].session_action(
                "XNSE:2026-11-30:premarket"
            )
        finally:
            campaign.close()
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        self.assertEqual(self.calls.count(("XNSE", "refresh")), 1, self.calls)
        self.assertEqual(self.calls.count(("XNSE", "evaluate")), 1, self.calls)
        self.assertIsNotNone(action)
        self.assertIn(action["outcome"], {"ready", "retry", "blocked"}, action)
        detail = action["detail"]
        self.assertIn("preparation", detail)
        self.assertTrue(detail["preparation"]["automated"])
        self.assertFalse(detail["preparation"]["operator_approval"])
        self.assertEqual(detail["preparation"]["proposals"]["orders_submitted"], 0)

    def test_premarket_survives_restart_and_is_not_replayed(self) -> None:
        first_campaign = Campaign(
            self.stores,
            clock=NOW,
            enable_monitoring_actions=True,
            premarket_preparer=self.preparer,
        )
        try:
            self.assertTrue(first_campaign.tick()["ok"])
        finally:
            first_campaign.close()
        calls_after_first = list(self.calls)

        restarted = Campaign(
            self.stores,
            clock=NOW,
            enable_monitoring_actions=True,
            premarket_preparer=self.preparer,
        )
        try:
            second = restarted.tick()
            action = restarted._stores["XNSE"].session_action(
                "XNSE:2026-11-30:premarket"
            )
        finally:
            restarted.close()
        self.assertTrue(second["ok"], second)
        self.assertEqual(self.calls, calls_after_first, self.calls)
        self.assertIsNotNone(action)
        self.assertTrue(action["detail"]["preparation"]["automated"])

    def test_failed_refresh_is_actually_retried_after_the_durable_backoff(self) -> None:
        calls: list[str] = []

        def preparer(mic: str, moment: datetime, phase: str) -> dict[str, object]:
            calls.append(phase)
            if phase == "refresh":
                if calls.count("refresh") == 1:
                    return {
                        "status": "failed",
                        "requested": 1,
                        "available": 0,
                        "unavailable": 1,
                        "skipped": 0,
                        "fixtures": 0,
                        "errors": ["provider timeout"],
                        "source_timestamps": [],
                    }
                return _refresh()
            return _proposals()

        campaign = Campaign(
            [("XNSE", _store(self.base / "retry", "XNSE"))],
            clock=NOW,
            enable_monitoring_actions=True,
            premarket_preparer=preparer,
        )
        try:
            first = campaign.tick()
            campaign._pinned_now = NOW + timedelta(minutes=5)
            second = campaign.tick()
            action = campaign._stores["XNSE"].session_action(
                "XNSE:2026-11-30:premarket_refresh"
            )
        finally:
            campaign.close()
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        self.assertEqual(calls.count("refresh"), 2, calls)
        self.assertEqual(calls.count("evaluate"), 1, calls)
        self.assertIsNotNone(action)
        self.assertEqual(action["outcome"], "passed")
        self.assertEqual(action["detail"]["attempt"], 2)
        self.assertEqual(action["detail"]["status"], "completed")


class RetryablePremarketTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.path = Path(self._temp.name) / "novamarket.sqlite3"
        AutonomyStore(self.path).close()
        self.calls: list[datetime] = []

    def tearDown(self) -> None:
        self._temp.cleanup()

    def hooks(self) -> OrchestratorHooks:
        def premarket(exchange: str, moment: datetime) -> StageOutcome:
            self.calls.append(moment)
            if len(self.calls) == 1:
                return StageOutcome(
                    stage="premarket",
                    ready=False,
                    blocking=("daily_bar_completeness.XNSE",),
                    retryable=True,
                )
            return StageOutcome(stage="premarket", ready=True)

        return OrchestratorHooks(premarket=premarket)

    def test_retry_is_bounded_and_does_not_become_a_permanent_block(self) -> None:
        store = AutonomyStore(self.path)
        try:
            orchestrator = SessionOrchestrator(
                store,
                exchanges=["XNSE"],
                hooks=self.hooks(),
                clock=lambda: NOW,
            )
            first = orchestrator.tick(NOW)
            first_state = store.session_state("XNSE", "2026-11-30")
            early = orchestrator.tick(NOW + timedelta(minutes=2))
            second = orchestrator.tick(LATER)
            second_state = store.session_state("XNSE", "2026-11-30")
        finally:
            store.close()
        self.assertEqual(len(self.calls), 2, self.calls)
        self.assertEqual(first.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        self.assertEqual(first_state["next_action"], "retry_premarket")
        self.assertTrue(first_state["next_action_at"])
        self.assertEqual(early.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        self.assertIn(
            second.exchanges[0]["lifecycle"],
            {Lifecycle.PREPARED.value, Lifecycle.AWAITING_AUTHORIZATION.value},
        )
        self.assertNotEqual(second_state["next_action"], "retry_premarket")


class HostPreparationVisibilityTests(unittest.TestCase):
    def test_service_status_exposes_preparation_and_next_session(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            stores = [(mic, _store(base / mic, mic)) for mic in ("XNSE", "XBOM")]
            config = HostConfig(
                path=base / "service.json",
                root=Path.cwd(),
                python=Path(sys.executable),
                stores=tuple(stores),
                data_dir=base / "service",
                interval_seconds=5,
                runtime_actions=False,
                task_name="preparation status test",
            )
            for mic, path in stores:
                store = AutonomyStore(path)
                try:
                    store.record_session_action(
                        action_key=f"{mic}:2026-11-30:premarket",
                        exchange=mic,
                        trading_date="2026-11-30",
                        action="premarket",
                        outcome="ready",
                        occurred_at=NOW,
                        detail={
                            "stage": "premarket",
                            "ready": True,
                            "verdict": "READY",
                            "preparation": {
                                "exchange": mic,
                                "trading_date": "2026-11-30",
                                "verdict": "READY",
                                "allows_activation": True,
                                "reasons": [],
                                "automated": True,
                                "operator_approval": False,
                                "refresh": {"requested": 1, "available": 1},
                                "proposals": {"orders_submitted": 0},
                            },
                        },
                    )
                finally:
                    store.close()
            payload = service_status(config, now=NOW, include_autostart=False).to_dict()
        self.assertEqual(payload["preparation"]["XNSE"]["verdict"], "READY")
        self.assertTrue(payload["preparation"]["XNSE"]["automated"])
        self.assertEqual(payload["exchanges"][0]["preparation"]["verdict"], "READY")
        self.assertTrue(payload["next_session"])

    def test_service_status_normalizes_legacy_blocked_preparation(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            path = _store(base / "XNSE", "XNSE")
            config = HostConfig(
                path=base / "service.json",
                root=Path.cwd(),
                python=Path(sys.executable),
                stores=(("XNSE", path),),
                data_dir=base / "service",
                interval_seconds=5,
                runtime_actions=False,
                task_name="legacy preparation status test",
            )
            store = AutonomyStore(path)
            try:
                store.record_session_action(
                    action_key="XNSE:2026-11-30:premarket",
                    exchange="XNSE",
                    trading_date="2026-11-30",
                    action="premarket",
                    outcome="blocked",
                    occurred_at=NOW,
                    detail={
                        "stage": "premarket",
                        "ready": False,
                        "blocking": ["daily_bar_completeness.XNSE"],
                        "counts": {"pass": 14, "warn": 0, "blocking": 1},
                        "detail": {
                            "generated_at": "2026-11-30T04:00:00+00:00",
                            "blocking": ["daily_bar_completeness.XNSE"],
                            "counts": {"pass": 14, "warn": 0, "blocking": 1},
                        },
                    },
                )
            finally:
                store.close()
            payload = service_status(config, now=NOW, include_autostart=False).to_dict()
        preparation = payload["preparation"]["XNSE"]
        self.assertEqual(preparation["verdict"], "blocked")
        self.assertEqual(preparation["readiness"]["counts"]["blocking"], 1)
        self.assertIn("daily_bar_completeness.XNSE", preparation["reasons"])
        self.assertEqual(preparation["generated_at"], "2026-11-30T04:00:00+00:00")
        self.assertEqual(payload["exchanges"][0]["preparation"]["verdict"], "blocked")

    def test_service_status_exposes_late_premarket_window(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            path = _store(base / "XNSE", "XNSE")
            config = HostConfig(
                path=base / "service.json",
                root=Path.cwd(),
                python=Path(sys.executable),
                stores=(("XNSE", path),),
                data_dir=base / "service",
                interval_seconds=5,
                runtime_actions=False,
                task_name="late window status test",
            )
            store = AutonomyStore(path)
            try:
                store.record_session_action(
                    action_key="XNSE:2026-11-30:premarket",
                    exchange="XNSE",
                    trading_date="2026-11-30",
                    action="premarket",
                    outcome="ready",
                    occurred_at=NOW,
                    detail={
                        "stage": "premarket",
                        "ready": True,
                        "scheduled_at": "2026-11-30T03:30:00+00:00",
                        "started_at": "2026-11-30T03:35:00+00:00",
                        "completed_at": "2026-11-30T03:50:00+00:00",
                        "session_open": "2026-11-30T03:45:00+00:00",
                        "lateness_seconds": 1200.0,
                        "window_status": "late",
                        "recovery_reason": "",
                        "preparation": {"verdict": "READY", "reasons": []},
                    },
                )
            finally:
                store.close()
            payload = service_status(config, now=NOW, include_autostart=False).to_dict()
        preparation = payload["preparation"]["XNSE"]
        self.assertEqual(preparation["window_status"], "late")
        self.assertEqual(preparation["lateness_seconds"], 1200.0)
        self.assertEqual(preparation["scheduled_at"], "2026-11-30T03:30:00+00:00")
        self.assertEqual(preparation["recovery_reason"], "")


class ServicePremarketRefreshTests(unittest.TestCase):
    """The real engine path: fixtures never route; a supported symbol does."""

    def test_fixture_is_skipped_and_supported_instrument_is_routed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "novamarket.sqlite3"
            AutonomyStore(path).close()
            transport = _FakeYahooTransport()
            service = NovaMarketService(
                data_dir=Path(folder),
                market_data_path=path,
                wallet_path=path,
                transport=transport,
                clock=lambda: NOW.astimezone(UTC),
            )

            async def run() -> dict[str, object]:
                try:
                    await service.prepare_premarket()
                    engine = service._ensure_market_data()
                    for symbol, mapping in (
                        ("RELIANCE", {"yahoo": "RELIANCE.NS"}),
                        ("ACCEPT", {"fixture": "ACCEPT"}),
                    ):
                        engine.register_instrument(
                            Instrument.create(
                                symbol=symbol,
                                exchange="NSE",
                                mic="XNSE",
                                currency="INR",
                                timezone="Asia/Kolkata",
                                provider_symbols=mapping,
                            )
                        )
                    return await service.premarket_refresh(
                        mic="XNSE",
                        instrument_ids=["XNSE:RELIANCE", "XNSE:ACCEPT"],
                    )
                finally:
                    await service.shutdown(reason="premarket test")

            result = asyncio.run(run())
        rows = {
            str(row["instrument_id"]): row
            for row in result["instruments"]  # type: ignore[index]
        }
        self.assertEqual(result["status"], "completed", result)
        self.assertEqual(rows["XNSE:ACCEPT"]["status"], "skipped", rows)
        self.assertTrue(rows["XNSE:ACCEPT"]["fixture"], rows)
        self.assertFalse(rows["XNSE:ACCEPT"]["usable"], rows)
        self.assertEqual(rows["XNSE:RELIANCE"]["status"], "ok", rows)
        self.assertTrue(rows["XNSE:RELIANCE"]["usable"], rows)
        self.assertEqual(transport.calls, ["RELIANCE.NS", "RELIANCE.NS"], transport.calls)
        self.assertEqual(result["fixtures"], 1)


class ServicePremarketEvaluateTests(unittest.TestCase):
    def test_missing_strategy_blocks_without_orders_or_approval(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "novamarket.sqlite3"
            AutonomyStore(path).close()
            service = NovaMarketService(
                data_dir=Path(folder),
                market_data_path=path,
                wallet_path=path,
                clock=lambda: NOW.astimezone(UTC),
            )

            async def run() -> dict[str, object]:
                try:
                    return await service.premarket_evaluate()
                finally:
                    await service.shutdown(reason="premarket evaluate test")

            result = asyncio.run(run())
        self.assertEqual(result["status"], "blocked", result)
        self.assertIn("no active strategy", str(result["reason"]))
        self.assertEqual(result["orders_submitted"], 0, result)
        self.assertTrue(result["automated"], result)
        self.assertFalse(result["operator_approval"], result)


class SessionActionClaimTests(unittest.TestCase):
    def test_only_one_caller_can_reclaim_a_stale_failed_step(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = AutonomyStore(Path(folder) / "novamarket.sqlite3")
            try:
                key = "XNSE:2026-11-30:premarket_refresh"
                self.assertTrue(
                    store.record_session_action(
                        action_key=key,
                        exchange="XNSE",
                        trading_date="2026-11-30",
                        action="premarket_refresh",
                        outcome="failed",
                        occurred_at=NOW - timedelta(minutes=10),
                        detail={"attempt": 1, "status": "failed"},
                    )
                )
                self.assertTrue(
                    store.claim_session_action(
                        action_key=key,
                        exchange="XNSE",
                        trading_date="2026-11-30",
                        action="premarket_refresh",
                        outcome="running",
                        occurred_at=NOW,
                        detail={"attempt": 2, "status": "running"},
                        retry_before=NOW - timedelta(seconds=1),
                    )
                )
                self.assertFalse(
                    store.claim_session_action(
                        action_key=key,
                        exchange="XNSE",
                        trading_date="2026-11-30",
                        action="premarket_refresh",
                        outcome="running",
                        occurred_at=NOW,
                        detail={"attempt": 3, "status": "running"},
                        retry_before=NOW - timedelta(seconds=1),
                    )
                )
                row = store.session_action(key)
            finally:
                store.close()
        self.assertIsNotNone(row)
        self.assertEqual(row["outcome"], "running")
        self.assertEqual(row["detail"]["attempt"], 2)


class _FakeYahooTransport(HttpTransport):
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def get(self, url, *, params=None, headers=None) -> HttpResponse:
        self.calls.append(url.rsplit("/", 1)[-1])
        epoch = int(NOW.astimezone(UTC).timestamp()) - 120
        payload = {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "currency": "INR",
                            "symbol": "RELIANCE.NS",
                            "exchangeName": "NSI",
                            "fullExchangeName": "NSE",
                            "instrumentType": "EQUITY",
                            "exchangeTimezoneName": "Asia/Kolkata",
                            "regularMarketPrice": 2450.5,
                            "regularMarketTime": epoch,
                            "previousClose": 2400.0,
                            "marketState": "PRE",
                            "gmtoffset": 19_800,
                        },
                        "timestamp": [epoch],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [2420.0],
                                    "high": [2465.0],
                                    "low": [2411.0],
                                    "close": [2450.5],
                                    "volume": [1_250_000],
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }
        return HttpResponse(200, json.dumps(payload), {}, url)


if __name__ == "__main__":
    unittest.main()

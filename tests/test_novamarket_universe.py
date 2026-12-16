"""NM-24 ranked universes, operator selections and manual paper orders."""

from __future__ import annotations

import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from novacontrol.novamarket.execution import ExecutionEngine, ExecutionStore
from novacontrol.novamarket.execution.config import ExecutionConfig
from novacontrol.novamarket.manual import ManualOrderError, ManualTradingService
from novacontrol.novamarket.portfolio.models import (
    PortfolioHorizon,
    PortfolioRecord,
    PortfolioStatus,
)
from novacontrol.novamarket.portfolio.store import PortfolioStore
from novacontrol.novamarket.wallet.engine import WalletEngine
from novacontrol.novamarket.wallet.store import WalletStore
from novacontrol.novamarket.universe import (
    COMBINED_RANKING_PERIOD,
    COMBINED_SNAPSHOT_POLICY,
    UniverseService,
    rank_combined,
    rank_exchange,
    score_row,
)
from novacontrol.novamarket.universe.service import reconcile_combined

NOW = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
BAR = "2026-11-30T10:00:00+05:30"


def row(
    instrument_id: str,
    exchange: str,
    *,
    symbol: str | None = None,
    price: float = 100.0,
    change: float | None = 1.5,
    bullish: float | None = 65.0,
    bearish: float | None = 25.0,
    momentum: float | None = 30.0,
    trend: str = "up",
    rv: float | None = 1.2,
    rsi: float | None = 58.0,
    status: str = "confirmed",
    direction: str = "bullish",
    vwap: str = "above",
    rr: float | None = 2.0,
    **extra: object,
) -> dict:
    body = {
        "instrument_id": instrument_id,
        "exchange": exchange,
        "symbol": symbol or instrument_id.split(":")[-1],
        "name": symbol or instrument_id.split(":")[-1],
        "last_price": price,
        "change_pct": change,
        "as_of": BAR,
        "bullish_score": bullish,
        "bearish_score": bearish,
        "momentum_score": momentum,
        "trend": trend,
        "relative_volume": rv,
        "rsi14": rsi,
        "order_block_status": status,
        "order_block_direction": direction,
        "vwap_relation": vwap,
        "risk_reward": rr,
    }
    body.update(extra)
    return body


def strong(instrument_id: str, exchange: str, **kwargs: object) -> dict:
    return row(instrument_id, exchange, **kwargs)


def weak(instrument_id: str, exchange: str, **kwargs: object) -> dict:
    base: dict[str, object] = {
        "bullish": 10.0,
        "bearish": 80.0,
        "momentum": -45.0,
        "trend": "down",
        "rv": 0.7,
        "rsi": 38.0,
        "status": "confirmed",
        "direction": "bearish",
        "vwap": "below",
        "rr": None,
        "change": -2.5,
    }
    base.update(kwargs)
    return row(instrument_id, exchange, **base)


class RankingTests(unittest.TestCase):
    def test_top_and_bottom_are_independent_and_ordered(self):
        rows = [
            strong("NSE:AAA", "NSE"),
            weak("NSE:ZZZ", "NSE"),
            strong("BSE:AAA", "BSE"),
            weak("BSE:ZZZ", "BSE"),
        ]
        result = rank_exchange(rows, exchange="NSE", now=NOW, min_magnitude=10)
        self.assertEqual([item.symbol for item in result.top], ["AAA"])
        self.assertEqual([item.symbol for item in result.bottom], ["ZZZ"])
        self.assertTrue(all(item.exchange == "NSE" for item in result.top + result.bottom))
        self.assertEqual(result.considered, 2)

    def test_bottom_is_not_lowest_price(self):
        rows = [
            row("NSE:CONT", "NSE", price=50.0, change=4.0, momentum=55.0, bullish=80.0),
            row(
                "NSE:WEAK",
                "NSE",
                price=5000.0,
                change=-4.0,
                momentum=-60.0,
                bullish=10.0,
                bearish=85.0,
                trend="down",
                direction="bearish",
                vwap="below",
                rsi=30.0,
                rv=0.5,
            ),
        ]
        result = rank_exchange(rows, exchange="NSE", now=NOW, min_magnitude=10)
        self.assertEqual([item.symbol for item in result.bottom], ["WEAK"])

    def test_short_list_is_reported_not_padded(self):
        rows = [strong(f"NSE:S{i}", "NSE") for i in range(3)]
        result = rank_exchange(rows, exchange="NSE", now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(len(result.top), 3)
        self.assertEqual(result.slot_report["top"]["slots_unavailable"], 17)
        self.assertIn("17 of 20", result.slot_report["top"]["reason"])

    def test_a_partial_list_still_reports_its_missing_slots_and_reasons(self):
        rows = [strong(f"NSE:S{i}", "NSE") for i in range(18)]
        stale = strong("NSE:OLD", "NSE", as_of=(NOW - timedelta(days=9)).isoformat())
        result = rank_exchange(rows + [stale], exchange="NSE", now=NOW, min_magnitude=10)
        self.assertEqual(len(result.top), 18)
        slot = result.slot_report["top"]
        self.assertEqual(slot["selected"], 18)
        self.assertEqual(slot["requested"], 20)
        self.assertEqual(slot["slots_unavailable"], 2)
        self.assertIn("2 of 20", slot["reason"])
        self.assertIn("STALE_DATA x1", slot["reason"])
        self.assertEqual(slot["exclusion_counts"], {"STALE_DATA": 1})

    def test_stale_and_future_rows_are_excluded(self):
        stale = strong("NSE:OLD", "NSE", as_of=(NOW - timedelta(days=9)).isoformat())
        future = strong("NSE:FUT", "NSE", as_of=(NOW + timedelta(days=1)).isoformat())
        good = strong("NSE:OK", "NSE")
        result = rank_exchange([stale, future, good], exchange="NSE", now=NOW, min_magnitude=10)
        codes = {item.instrument_id: item.code for item in result.excluded}
        self.assertEqual(codes["NSE:OLD"], "STALE_DATA")
        self.assertEqual(codes["NSE:FUT"], "FUTURE_DATA_TIMESTAMP")
        self.assertEqual([item.instrument_id for item in result.top], ["NSE:OK"])

    def test_insufficient_history_and_missing_analytics_are_named(self):
        thin = strong("NSE:THIN", "NSE", coverage={"sufficient": False, "detail": "22 bars"})
        bare = strong("NSE:BARE", "NSE", bullish=None, bearish=None, momentum=None)
        result = rank_exchange([thin, bare], exchange="NSE", now=NOW, min_magnitude=10)
        reasons = {item.instrument_id: item.code for item in result.excluded}
        self.assertEqual(reasons["NSE:THIN"], "INSUFFICIENT_HISTORY")
        self.assertEqual(reasons["NSE:BARE"], "ANALYTICS_INCOMPLETE")

    def test_same_company_appears_once_per_exchange(self):
        rows = [strong("NSE:RELIANCE", "NSE"), strong("BSE:RELIANCE", "BSE")]
        result = rank_exchange(rows, exchange="NSE", now=NOW, min_magnitude=10)
        self.assertEqual([item.instrument_id for item in result.top], ["NSE:RELIANCE"])
        bse = rank_exchange(rows, exchange="BSE", now=NOW, min_magnitude=10)
        self.assertEqual([item.instrument_id for item in bse.top], ["BSE:RELIANCE"])

    def test_contributions_explain_the_score_and_missing_components_are_named(self):
        score, contributions, missing = score_row(row("NSE:X", "NSE"))
        self.assertGreater(score, 0)
        self.assertIn("order_block", {item.name for item in contributions})
        self.assertEqual(missing, ())
        partial = row("NSE:Y", "NSE", rsi=None, risk_reward=None)
        _, _, missing_partial = score_row(partial)
        self.assertEqual(set(missing_partial), {"rsi", "risk_reward"})
        explanation = rank_exchange(
            [row("NSE:X", "NSE")], exchange="NSE", now=NOW, min_magnitude=1
        ).top[0].explanation()
        self.assertIn("direction", explanation)
        self.assertIn("raw", explanation)

    def test_reproducible_for_the_same_input(self):
        rows = [strong("NSE:A", "NSE"), weak("NSE:B", "NSE"), strong("NSE:C", "NSE")]
        first = rank_exchange(rows, exchange="NSE", now=NOW, min_magnitude=10).to_dict()
        second = rank_exchange(rows, exchange="NSE", now=NOW, min_magnitude=10).to_dict()
        self.assertEqual(
            [(item["instrument_id"], item["score"]) for item in first["top"]],
            [(item["instrument_id"], item["score"]) for item in second["top"]],
        )

    def test_invalid_exchange_is_refused(self):
        with self.assertRaises(ValueError):
            rank_exchange([], exchange="NASDAQ")


class UniverseServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "uni.sqlite3")
        self.rows = [
            strong("NSE:AAA", "NSE"),
            weak("NSE:ZZZ", "NSE"),
            strong("BSE:BBB", "BSE"),
            weak("BSE:YYY", "BSE"),
            row(
                "NSE:OUT",
                "NSE",
                price=42.0,
                bullish=50.0,
                bearish=50.0,
                momentum=0.0,
                trend="sideways",
                rv=1.0,
                rsi=50.0,
                status="",
                direction="",
                vwap="",
                rr=None,
                change=0.0,
            ),
        ]
        self.service = UniverseService(
            lambda: {"instruments": list(self.rows)}, self.path, clock=lambda: NOW
        )

    def tearDown(self):
        self.service.store.close()
        self.tmp.cleanup()

    def test_refresh_persists_four_lists_and_combined_universe(self):
        body = self.service.refresh()
        self.assertTrue(body["ok"])
        self.assertEqual({item["exchange"] for item in body["universes"]}, {"NSE", "BSE"})
        rankings = self.service.rankings()
        self.assertTrue(rankings["rankings"]["NSE"]["top"])
        self.assertTrue(rankings["rankings"]["BSE"]["bottom"])
        universe = self.service.combined()["exchanges"]
        self.assertEqual(len(universe), 2)

    def test_user_selection_of_ranked_instrument_does_not_duplicate(self):
        self.service.refresh()
        result = self.service.select("NSE:AAA", actor="tester")
        sources = result["member"]["sources"]
        self.assertIn("AUTO_TOP_20", sources)
        self.assertIn("USER_SELECTED", sources)
        members = self.service.combined("NSE")["exchanges"][0]["members"]
        self.assertEqual(
            len([item for item in members if item["instrument_id"] == "NSE:AAA"]), 1
        )

    def test_user_selection_outside_ranking_is_added_once(self):
        self.service.refresh()
        self.service.select("NSE:OUT", actor="tester")
        members = self.service.combined("NSE")["exchanges"][0]["members"]
        selected = [item for item in members if item["instrument_id"] == "NSE:OUT"]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["sources"], ["USER_SELECTED"])
        self.assertEqual(selected[0]["ranking_membership"], [])

    def test_removing_a_selection_keeps_automatic_membership(self):
        self.service.refresh()
        self.service.select("NSE:AAA", actor="tester")
        self.service.unselect("NSE:AAA")
        members = self.service.combined("NSE")["exchanges"][0]["members"]
        member = next(item for item in members if item["instrument_id"] == "NSE:AAA")
        self.assertFalse(member["user_selected"])
        self.assertIn("AUTO_TOP_20", member["sources"])

    def test_selection_persists_in_a_second_service_instance(self):
        self.service.refresh()
        self.service.select("NSE:OUT", actor="tester")
        self.service.store.close()
        reopened = UniverseService(
            lambda: {"instruments": list(self.rows)}, self.path, clock=lambda: NOW
        )
        try:
            members = reopened.combined("NSE")["exchanges"][0]["members"]
            self.assertTrue(
                any(
                    item["instrument_id"] == "NSE:OUT" and item["user_selected"]
                    for item in members
                )
            )
        finally:
            reopened.store.close()

    def test_unknown_instrument_cannot_be_selected(self):
        with self.assertRaises(ValueError):
            self.service.select("NSE:NOPE")

    def test_exchange_mismatch_is_refused(self):
        with self.assertRaises(ValueError):
            self.service.select("NSE:AAA", exchange="BSE")

    def test_search_reports_membership_and_eligibility(self):
        self.service.refresh()
        body = self.service.search("AAA", exchange="NSE")
        self.assertEqual(len(body["instruments"]), 1)
        self.assertTrue(body["instruments"][0]["eligible"])
        self.assertEqual(body["instruments"][0]["ranking_membership"][0]["list"], "top")

    def test_rankings_survive_a_later_membership_change(self):
        self.service.refresh()
        first = self.service.store.latest_ranking("NSE")
        self.rows[0] = weak("NSE:AAA", "NSE")
        self.service.refresh()
        history = self.service.store.ranking_history("NSE")
        self.assertGreaterEqual(len(history), 2)
        stored = self.service.store.latest_ranking("NSE")
        self.assertNotEqual(first["run_id"], stored["run_id"])


class _Risk:
    def __init__(self, outcome: str = "approved"):
        self.outcome = outcome
        self.calls: list[dict] = []

    async def assess(self, action, **kwargs):
        self.calls.append({"action": action, **kwargs})
        return {
            "outcome": self.outcome,
            "decision_id": "risk_" + str(len(self.calls)),
            "risk_decision_id": "risk_" + str(len(self.calls)),
            "state_version": "state-1",
            "violations": (
                []
                if self.outcome == "approved"
                else [{"code": "LIMIT", "detail": "exposure limit"}]
            ),
        }


class _Execution:
    def __init__(self):
        self.config = ExecutionConfig()
        self.submissions: list[dict] = []

    async def submit(self, proposal_id, **kwargs):
        self.submissions.append({"proposal_id": proposal_id, **kwargs})
        return {
            "ok": True,
            "order": {
                "order_id": "ord_1",
                "status": "filled",
                "proposal_id": proposal_id,
                "requested_quantity": str(kwargs.get("quantity")),
            },
            "fills": [{"fill_id": "fill_1"}],
        }


class _Portfolios:
    def __init__(self, status: str = "active"):
        self.status = status

    def detail(self, portfolio_id):
        return {
            "portfolio": {
                "portfolio_id": portfolio_id,
                "status": self.status,
                "base_currency": "INR",
            }
        }


def _manual(
    risk=None,
    execution=None,
    session="open",
    portfolios=None,
    session_body=None,
    catalogue=None,
):
    instruments = [row("NSE:AAA", "NSE")]
    def prices(instrument_id: str) -> dict:
        return {"available": True, "price": 100.0, "as_of": BAR, "freshness": "fresh"}

    def snapshot() -> dict:
        if session_body is not None:
            return dict(session_body)
        return {"exchanges": {"NSE": {"status": session}, "BSE": {"status": "closed"}}}

    return ManualTradingService(
        prices=prices,
        instruments=lambda: list(instruments),
        session=snapshot,
        portfolios=portfolios or _Portfolios(),
        risk=risk or _Risk(),
        execution=execution or _Execution(),
        clock=lambda: NOW,
        catalogue=(lambda query: list(catalogue)) if catalogue is not None else None,
    )


PAYLOAD = {
    "instrument_id": "NSE:AAA",
    "exchange": "NSE",
    "portfolio_id": "pf_1",
    "side": "buy",
    "quantity": "10",
    "order_type": "market",
}


class ManualTradingTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_and_preview_reach_the_catalogue_outside_the_priced_universe(self):
        outside = row("NSE:FAR", "NSE", symbol="FAR", name="Far Outside Ltd")
        service = _manual(catalogue=[outside])
        body = service.instruments(query="far outside")
        self.assertEqual([item["instrument_id"] for item in body["instruments"]], ["NSE:FAR"])
        # The catalogue row is a valid identity, not merely a search hit.
        preview = await service.preview({**PAYLOAD, "instrument_id": "NSE:FAR"})
        self.assertTrue(preview["execution_allowed"])
        self.assertEqual(preview["order"]["instrument_id"], "NSE:FAR")

    def test_search_deduplicates_the_catalogue_and_priced_universe(self):
        duplicate = row("NSE:AAA", "NSE", symbol="AAA", name="Duplicate Ltd")
        body = _manual(catalogue=[duplicate]).instruments(query="aaa")
        self.assertEqual([item["instrument_id"] for item in body["instruments"]], ["NSE:AAA"])

    async def test_preview_returns_price_fees_and_risk(self):
        body = await _manual().preview(PAYLOAD)
        self.assertTrue(body["execution_allowed"])
        self.assertEqual(body["order"]["source"], "MANUAL")
        self.assertEqual(float(body["order"]["quantity"]), 10.0)
        self.assertTrue(body["preview_id"].startswith("prev_"))
        self.assertTrue(body["confirm_required"])

    async def test_preview_requires_confirmation_gate(self):
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().submit({**PAYLOAD})
        self.assertEqual(caught.exception.code, "CONFIRMATION_REQUIRED")

    async def test_closed_exchange_is_refused(self):
        with self.assertRaises(ManualOrderError) as caught:
            await _manual(session="closed").preview(PAYLOAD)
        self.assertEqual(caught.exception.code, "EXCHANGE_CLOSED")

    async def test_unknown_instrument_and_exchange_mismatch(self):
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().preview({**PAYLOAD, "instrument_id": "NSE:NOPE"})
        self.assertEqual(caught.exception.code, "INSTRUMENT_UNKNOWN")
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().preview({**PAYLOAD, "exchange": "BSE"})
        self.assertEqual(caught.exception.code, "EXCHANGE_MISMATCH")

    async def test_invalid_quantity_and_order_type(self):
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().preview({**PAYLOAD, "quantity": "0"})
        self.assertEqual(caught.exception.code, "QUANTITY_INVALID")
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().preview({**PAYLOAD, "order_type": "iceberg"})
        self.assertEqual(caught.exception.code, "ORDER_TYPE_UNSUPPORTED")
        with self.assertRaises(ManualOrderError) as caught:
            await _manual().preview({**PAYLOAD, "order_type": "limit"})
        self.assertEqual(caught.exception.code, "LIMIT_REQUIRED")

    async def test_inactive_portfolio_is_refused(self):
        with self.assertRaises(ManualOrderError) as caught:
            await _manual(portfolios=_Portfolios("suspended")).preview(PAYLOAD)
        self.assertEqual(caught.exception.code, "PORTFOLIO_INACTIVE")

    async def test_submit_uses_one_approved_manual_proposal(self):
        execution = _Execution()
        service = _manual(execution=execution)
        preview = await service.preview(PAYLOAD)
        body = await service.submit(
            {**PAYLOAD, "confirm": True, "preview_id": preview["preview_id"], "actor": "tester"}
        )
        self.assertTrue(body["ok"])
        self.assertEqual(body["source"], "MANUAL")
        self.assertEqual(len(execution.submissions), 1)
        call = execution.submissions[0]
        self.assertTrue(call["proposal_id"].startswith("man_"))
        self.assertEqual(call["proposal"]["status"], "approved")
        self.assertEqual(call["proposal"]["strategy_id"], "manual")
        self.assertEqual(call["proposal"]["risk_outcome"], "approved")
        self.assertEqual(call["proposal"]["source"], "MANUAL")

    async def test_changed_order_after_preview_is_refused(self):
        service = _manual()
        preview = await service.preview(PAYLOAD)
        with self.assertRaises(ManualOrderError) as caught:
            await service.submit(
                {**PAYLOAD, "quantity": "11", "confirm": True, "preview_id": preview["preview_id"]}
            )
        self.assertEqual(caught.exception.code, "PREVIEW_CHANGED")

    async def test_risk_rejection_never_reaches_execution(self):
        execution = _Execution()
        body = await _manual(risk=_Risk("rejected"), execution=execution).submit(
            {**PAYLOAD, "confirm": True}
        )
        self.assertFalse(body["ok"])
        self.assertEqual(body["code"], "RISK_REJECTED")
        self.assertEqual(execution.submissions, [])

    async def test_shared_session_snapshot_state_is_honoured(self):
        body = await _manual(session_body={"state": "open"}).preview(PAYLOAD)
        self.assertTrue(body["execution_allowed"])
        with self.assertRaises(ManualOrderError) as caught:
            await _manual(session_body={"state": "closed"}).preview(PAYLOAD)
        self.assertEqual(caught.exception.code, "EXCHANGE_CLOSED")

    async def test_sell_uses_reduce_position_risk_action(self):
        risk = _Risk()
        await _manual(risk=risk).preview({**PAYLOAD, "side": "sell"})
        self.assertEqual(risk.calls[0]["action"], "reduce_position")


class _ExecutionRisk:
    """An approved NM-08 decision that the real execution engine revalidates."""

    def __init__(self, now: datetime) -> None:
        self.decision: dict[str, Any] = {
            "decision_id": "rdec_manual_integration",
            "outcome": "approved",
            "action": "add_position",
            "portfolio_id": "pf_manual",
            "policy_version": "1.0.0",
            "state_version": "sv1",
            "expires_at": (now + timedelta(hours=2)).isoformat(),
            "restrictions": [],
        }
        self.store = SimpleNamespace(decision=self._decision)

    def _decision(self, decision_id: str) -> dict[str, Any] | None:
        return dict(self.decision) if decision_id == self.decision["decision_id"] else None

    async def assess(self, action: str, **kwargs: Any) -> dict[str, Any]:
        self.decision["action"] = action
        self.decision["instrument_id"] = kwargs.get("instrument_id")
        return dict(self.decision)


class _ExecutionMarket:
    def __init__(self, now: datetime) -> None:
        self.now = now
        self.price = Decimal("100")
        self.instrument = SimpleNamespace(
            instrument_id="XNSE:MANUAL",
            currency="INR",
            asset_class=SimpleNamespace(value="equity"),
            trading_status=SimpleNamespace(value="open"),
            metadata={"sector": "Technology"},
        )

    def get_instrument(self, instrument_id: str) -> Any:
        return self.instrument

    def latest(self, instrument_id: str) -> Any:
        return SimpleNamespace(
            usable=True,
            selected=SimpleNamespace(
                price=self.price,
                observed_at=self.now - timedelta(seconds=10),
                freshness=SimpleNamespace(value="fresh"),
                quality=SimpleNamespace(value="valid"),
            ),
        )

    def bars(self, instrument_id: str, limit: int = 30) -> Any:
        return SimpleNamespace(
            items=[
                SimpleNamespace(
                    close=self.price,
                    volume=Decimal("100000"),
                    partial=False,
                    observed_at=self.now - timedelta(seconds=20),
                )
            ]
        )


class _ExecutionPortfolios:
    def __init__(self, store: PortfolioStore, record: PortfolioRecord) -> None:
        self.store = store
        self.record = record

    def detail(self, portfolio_id: str) -> dict[str, Any]:
        return {"portfolio": self.record.to_dict()}


class ManualExecutionIntegrationTests(unittest.IsolatedAsyncioTestCase):
    """A manual proposal must travel the real NM-10 ledger path, not a mock."""

    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "manual-execution.sqlite3"
        self.now = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
        self.clock = lambda: self.now
        self.wallet_store = WalletStore(self.path, clock=self.clock)
        self.wallets = WalletEngine(self.wallet_store, clock=self.clock)
        self.wallet_store.create_wallet(
            "novamarket", wallet_id="pfw_manual", label="manual portfolio"
        )
        await self.wallets.deposit(
            "pfw_manual", "1000000", idempotency_key="fund-manual", reference="test"
        )
        self.portfolio_store = PortfolioStore(self.path, clock=self.clock)
        self.record = PortfolioRecord(
            portfolio_id="pf_manual",
            name="Manual integration book",
            horizon=PortfolioHorizon.SHORT,
            funding_wallet_id="pfw_manual",
            wallet_id="pfw_manual",
            initial_capital=Decimal("1000000"),
            status=PortfolioStatus.ACTIVE,
            created_at=self.now,
            updated_at=self.now,
        )
        self.portfolio_store.create_portfolio(self.record)
        self.portfolios = _ExecutionPortfolios(self.portfolio_store, self.record)
        self.risk = _ExecutionRisk(self.now)
        self.market = _ExecutionMarket(self.now)
        self.execution_store = ExecutionStore(self.path, clock=self.clock)
        self.execution = ExecutionEngine(
            self.execution_store,
            wallets=self.wallets,
            portfolios=self.portfolios,
            risk=self.risk,
            strategies=SimpleNamespace(proposal=lambda proposal_id: {}),
            market_data=self.market,
            clock=self.clock,
            config=ExecutionConfig(
                participation_rate=Decimal("1"),
                spread_bps=Decimal("0"),
                impact_coefficient_bps=Decimal("0"),
                maximum_slippage_bps=Decimal("150"),
            ),
        )
        self.manual = ManualTradingService(
            prices=lambda instrument_id: {
                "available": True,
                "price": 100.0,
                "as_of": self.now.isoformat(),
                "freshness": "fresh",
            },
            instruments=lambda: [
                {
                    "instrument_id": "XNSE:MANUAL",
                    "symbol": "MANUAL",
                    "name": "Manual Test Ltd",
                    "exchange": "NSE",
                }
            ],
            session=lambda: {"exchanges": {"NSE": {"status": "open"}}},
            portfolios=self.portfolios,
            risk=self.risk,
            execution=self.execution,
            clock=self.clock,
            exchange_for=lambda instrument_id: "NSE",
        )

    async def asyncTearDown(self) -> None:
        self.execution_store.close()
        self.wallet_store.close()
        self.portfolio_store.close()
        self.tmp.cleanup()

    async def test_confirmed_manual_buy_fills_and_updates_the_real_ledger(self) -> None:
        payload = {
            "instrument_id": "XNSE:MANUAL",
            "exchange": "NSE",
            "portfolio_id": "pf_manual",
            "side": "buy",
            "quantity": "10",
            "order_type": "market",
        }
        preview = await self.manual.preview(payload)
        self.assertTrue(preview["execution_allowed"])
        result = await self.manual.submit(
            {
                **payload,
                "confirm": True,
                "preview_id": preview["preview_id"],
                "idempotency_key": preview["preview_id"],
                "actor": "acceptance",
            }
        )
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["source"], "MANUAL")
        self.assertEqual(result["order"]["status"], "filled")
        self.assertEqual(len(result["fills"]), 1)
        position = self.portfolio_store.position("pf_manual", "XNSE:MANUAL")
        self.assertIsNotNone(position)
        self.assertEqual(position.quantity, Decimal("10.0000"))
        wallet = self.wallets.wallet("pfw_manual")["wallet"]["balance"]
        self.assertLess(Decimal(wallet["total"]), Decimal("1000000"))
        stored = self.execution_store.order(result["order"]["order_id"])
        self.assertIsNotNone(stored)
        self.assertEqual(stored.strategy_id, "manual")
        self.assertEqual(stored.status.value, "filled")

    async def test_repeating_the_confirmed_manual_order_replays_without_a_second_fill(self) -> None:
        payload = {
            "instrument_id": "XNSE:MANUAL",
            "exchange": "NSE",
            "portfolio_id": "pf_manual",
            "side": "buy",
            "quantity": "10",
            "order_type": "market",
        }
        preview = await self.manual.preview(payload)
        confirmed = {
            **payload,
            "confirm": True,
            "preview_id": preview["preview_id"],
            "idempotency_key": preview["preview_id"],
        }
        first = await self.manual.submit(confirmed)
        second = await self.manual.submit(confirmed)
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        self.assertEqual(first["order"]["order_id"], second["order"]["order_id"])
        self.assertEqual(len(self.execution_store.orders()), 1)
        self.assertEqual(len(self.execution_store.fills()), 1)


if __name__ == "__main__":
    unittest.main()


class CombinedRankingTests(unittest.TestCase):
    """The one NSE+BSE company universe behind both lists."""

    def _rows(self):
        return [
            strong("NSE:NTOP", "NSE", symbol="NTOP", name="NSE Top Limited", momentum=90.0),
            weak("NSE:NBOT", "NSE", symbol="NBOT", name="NSE Bottom Limited", momentum=-90.0),
            strong("BSE:BTOP", "BSE", symbol="BTOP", name="BSE Top Limited", momentum=88.0),
            weak("BSE:BBOT", "BSE", symbol="BBOT", name="BSE Bottom Limited", momentum=-88.0),
        ]

    def test_top_and_bottom_each_use_both_exchanges(self):
        result = rank_combined(self._rows(), now=NOW, limit=20, min_magnitude=10)
        self.assertEqual({item.exchange for item in result.top}, {"NSE", "BSE"})
        self.assertEqual({item.exchange for item in result.bottom}, {"NSE", "BSE"})
        self.assertIn("NSE:NTOP", [item.selected.instrument_id for item in result.top])
        self.assertIn("BSE:BTOP", [item.selected.instrument_id for item in result.top])
        self.assertIn("NSE:NBOT", [item.selected.instrument_id for item in result.bottom])
        self.assertIn("BSE:BBOT", [item.selected.instrument_id for item in result.bottom])

    def test_both_lists_use_the_same_company_universe_and_metric(self):
        result = rank_combined(self._rows(), now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.considered, 4)
        self.assertEqual(result.eligible, 4)
        coverage = result.to_dict()["coverage"]
        self.assertEqual(coverage["fresh_ranking_eligible_companies"], 4)
        self.assertEqual(coverage["considered_companies"], 4)
        self.assertEqual(coverage["companies"], 4)
        self.assertEqual(
            coverage["fresh_ranking_eligible_listings"],
            coverage["eligible_listings"],
        )
        self.assertEqual(coverage["listing_observations"], coverage["listing_count"])
        self.assertEqual(result.methodology_version, "uni-1-combined")
        payload = result.to_dict()
        self.assertEqual(payload["ranking_metric"], "composite score (uni-1 weighted sum)")
        self.assertEqual(payload["ranking_period"], COMBINED_RANKING_PERIOD)
        self.assertEqual(payload["snapshot_policy"], COMBINED_SNAPSHOT_POLICY)
        self.assertIn("top", payload["slot_report"])
        self.assertIn("bottom", payload["slot_report"])

    def test_dual_listed_company_appears_once_and_keeps_both_identifiers(self):
        rows = [
            strong("NSE:RELIANCE", "NSE", symbol="RELIANCE", name="Reliance Industries Limited"),
            strong("BSE:RELIANCE", "BSE", symbol="RELIANCE", name="Reliance Industries Limited"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 1)
        entry = result.top[0]
        self.assertEqual(entry.nse.instrument_id, "NSE:RELIANCE")
        self.assertEqual(entry.bse.instrument_id, "BSE:RELIANCE")
        self.assertEqual(entry.selected.exchange, "NSE")
        self.assertEqual(result.coverage["dual_listed_companies"], 1)
        self.assertEqual(result.coverage["fresh_ranking_eligible_companies"], 1)
        self.assertEqual(result.coverage["fresh_ranking_eligible_listings"], 2)
        self.assertEqual(result.coverage["listing_observations"], 2)

    def test_different_symbols_with_an_explicit_company_id_deduplicate(self):
        rows = [
            strong(
                "NSE:RELIANCE",
                "NSE",
                symbol="RELIANCE",
                name="Reliance Industries Limited",
                metadata={"company_id": "INE002A01018"},
            ),
            strong(
                "BSE:RIL",
                "BSE",
                symbol="RIL",
                name="Reliance Industries Ltd",
                metadata={"company_id": "INE002A01018"},
            ),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 1)
        entry = result.top[0]
        self.assertEqual(entry.identity_source, "company_id")
        self.assertEqual(entry.nse.symbol, "RELIANCE")
        self.assertEqual(entry.bse.symbol, "RIL")

    def test_share_classes_with_same_name_are_not_merged(self):
        rows = [
            strong("NSE:JISLJALEQS", "NSE", symbol="JISLJALEQS", name="Jain Irrigation Systems Limited"),
            strong("NSE:JISLDVREQS", "NSE", symbol="JISLDVREQS", name="Jain Irrigation Systems Limited"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 2)
        self.assertEqual(len({item.company_key for item in result.top}), 2)

    def test_missing_identity_is_not_guessed(self):
        rows = [
            strong("NSE:MYST", "NSE", symbol="MYST", name=""),
            strong("BSE:MYST", "BSE", symbol="MYST", name=""),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 2)
        self.assertEqual({item.identity_source for item in result.top}, {"unmapped"})

    def test_stale_listing_is_excluded_but_a_fresh_listing_keeps_the_company(self):
        stale = (NOW - timedelta(days=9)).isoformat()
        rows = [
            strong("NSE:RELIANCE", "NSE", symbol="RELIANCE", name="Reliance Industries Limited", as_of=stale),
            strong("BSE:RELIANCE", "BSE", symbol="RELIANCE", name="Reliance Industries Limited"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 1)
        entry = result.top[0]
        self.assertEqual(entry.selected.exchange, "BSE")
        self.assertTrue(entry.nse is not None and not entry.nse.eligible)
        self.assertTrue(entry.nse.eligibility.startswith("STALE_DATA"))

    def test_missing_and_invalid_prices_are_excluded(self):
        rows = [
            row("NSE:ZERO", "NSE", symbol="ZERO", name="Zero Ltd", price=0.0),
            row("BSE:BAD", "BSE", symbol="BAD", name="Bad Ltd", price=None),
            strong("NSE:OK", "NSE", symbol="OK", name="Okay Ltd"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual([item.selected.symbol for item in result.top], ["OK"])
        self.assertEqual({item.code for item in result.excluded}, {"INVALID_PRICE"})

    def test_descending_top_and_ascending_bottom_and_deterministic_ties(self):
        rows = [
            strong("NSE:A", "NSE", symbol="A", name="Alpha Ltd", momentum=90.0),
            strong("NSE:B", "NSE", symbol="B", name="Beta Ltd", momentum=90.0),
            weak("NSE:C", "NSE", symbol="C", name="Gamma Ltd", momentum=-90.0),
        ]
        first = rank_combined(rows, now=NOW, limit=2, min_magnitude=10)
        second = rank_combined(rows, now=NOW, limit=2, min_magnitude=10)
        self.assertEqual(
            [item.company_key for item in first.top],
            [item.company_key for item in second.top],
        )
        self.assertEqual(
            [item.score for item in first.top],
            sorted((item.score for item in first.top), reverse=True),
        )
        self.assertEqual(
            [item.score for item in first.bottom],
            sorted(item.score for item in first.bottom),
        )
        self.assertEqual([item.company_key for item in first.top], ["symbol:A|name:alpha", "symbol:B|name:beta"])

    def test_exactly_twenty_when_twenty_are_eligible(self):
        rows = [
            strong(f"NSE:S{i}", "NSE", symbol=f"S{i}", name=f"Strong {i} Ltd", momentum=50.0 + i)
            for i in range(20)
        ]
        rows += [
            weak(f"NSE:W{i}", "NSE", symbol=f"W{i}", name=f"Weak {i} Ltd", momentum=-50.0 - i)
            for i in range(20)
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(len(result.top), 20)
        self.assertEqual(len(result.bottom), 20)
        self.assertEqual(result.slot_report["top"]["slots_unavailable"], 0)
        self.assertEqual(result.slot_report["bottom"]["slots_unavailable"], 0)

    def test_short_universe_is_reported_not_padded(self):
        rows = [strong("NSE:ONE", "NSE", symbol="ONE", name="Only One Ltd")]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(len(result.top), 1)
        self.assertEqual(result.slot_report["top"]["slots_unavailable"], 19)
        self.assertIn("19 of 20", result.slot_report["top"]["reason"])
        self.assertEqual(result.coverage["top_bottom_overlap"], 1)

    def test_consistent_snapshot_and_no_blending(self):
        result = rank_combined(self._rows(), now=NOW, limit=20, min_magnitude=10)
        payload = result.to_dict()
        self.assertFalse(payload["snapshot_mixed"])
        expected = datetime.fromisoformat(BAR)
        self.assertEqual(datetime.fromisoformat(payload["market_data_at"]), expected)
        self.assertTrue(
            all(
                datetime.fromisoformat(item["market_data_at"]) == expected
                for item in payload["top"] + payload["bottom"]
            )
        )
        self.assertEqual(datetime.fromisoformat(payload["coverage"]["oldest_selected_bar"]), expected)
        self.assertEqual(datetime.fromisoformat(payload["coverage"]["newest_selected_bar"]), expected)

    def test_regression_old_nse_top_and_bse_bottom_is_not_reproduced(self):
        """The old UI could only show one exchange per list; a combined list must not."""
        rows = [
            strong("NSE:N1", "NSE", symbol="N1", name="NSE One Ltd", momentum=90.0),
            weak("NSE:N2", "NSE", symbol="N2", name="NSE Two Ltd", momentum=-90.0),
            strong("BSE:B1", "BSE", symbol="B1", name="BSE One Ltd", momentum=80.0),
            weak("BSE:B2", "BSE", symbol="B2", name="BSE Two Ltd", momentum=-80.0),
        ]
        result = rank_combined(rows, now=NOW, limit=2, min_magnitude=10)
        top_symbols = {item.selected.symbol for item in result.top}
        bottom_symbols = {item.selected.symbol for item in result.bottom}
        self.assertEqual(top_symbols, {"N1", "B1"})
        self.assertEqual(bottom_symbols, {"N2", "B2"})
        self.assertNotEqual({item.exchange for item in result.top}, {"NSE"})
        self.assertNotEqual({item.exchange for item in result.bottom}, {"BSE"})


class CombinedUniverseServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "uni.sqlite3")
        self.rows = [
            strong("NSE:AAA", "NSE", symbol="AAA", name="Alpha Ltd"),
            weak("NSE:ZZZ", "NSE", symbol="ZZZ", name="Zeta Ltd"),
            strong("BSE:AAA", "BSE", symbol="AAA", name="Alpha Ltd"),
            weak("BSE:YYY", "BSE", symbol="YYY", name="Why Ltd"),
        ]
        self.service = UniverseService(
            lambda: {"instruments": list(self.rows)}, self.path, clock=lambda: NOW
        )

    def tearDown(self):
        self.service.store.close()
        self.tmp.cleanup()

    def test_refresh_persists_combined_ranking_and_universe(self):
        body = self.service.refresh()
        self.assertEqual(body["combined"]["exchange"], "COMBINED")
        self.assertEqual(body["combined"]["coverage"]["companies"], 3)
        self.assertEqual(len(body["combined"]["top"]), 3)
        self.assertEqual(len(body["combined_universe"]["companies"]), 3)
        rankings = self.service.rankings()
        self.assertEqual(rankings["combined"]["exchange"], "COMBINED")
        self.assertEqual(len(rankings["combined"]["top"]), 3)
        self.assertEqual(len(rankings["rankings"]["NSE"]["top"]), 1)
        self.assertEqual(len(rankings["rankings"]["BSE"]["top"]), 1)

    def test_combined_universe_deduplicates_the_dual_listed_company(self):
        self.service.refresh()
        companies = self.service.combined()["combined"]["companies"]
        self.assertEqual([item["company_name"] for item in companies].count("Alpha Ltd"), 1)
        alpha = next(item for item in companies if item["company_name"] == "Alpha Ltd")
        self.assertEqual(alpha["nse"]["symbol"], "AAA")
        self.assertEqual(alpha["bse"]["symbol"], "AAA")

    def test_combined_status_reports_both_sources(self):
        self.service.refresh()
        status = self.service.status()
        self.assertEqual(status["combined"]["top"], 3)
        self.assertEqual(status["combined"]["bottom"], 3)
        self.assertEqual(status["combined"]["companies"], 3)
        self.assertEqual(status["combined"]["selected_sources"], {"NSE": 2, "BSE": 1})

    def test_existing_exchange_ranking_contract_is_unchanged(self):
        self.service.refresh()
        body = self.service.rankings()
        self.assertEqual(set(body["rankings"]), {"NSE", "BSE"})
        nse = body["rankings"]["NSE"]
        for key in ("exchange", "generated_at", "market_data_at", "top", "bottom", "excluded"):
            self.assertIn(key, nse)
        self.assertEqual(nse["exchange"], "NSE")
        combined = body["combined"]
        for key in ("exchange", "top", "bottom", "coverage", "ranking_metric", "ranking_period", "snapshot_policy"):
            self.assertIn(key, combined)
        self.assertEqual(combined["exchange"], "COMBINED")
        dual = [item for item in combined["top"] if item["nse"] and item["bse"]]
        self.assertEqual(len(dual), 1)
        self.assertEqual(dual[0]["company_name"], "Alpha Ltd")

    def test_isin_is_an_authoritative_cross_symbol_identity(self):
        rows = [
            strong(
                "NSE:ABC",
                "NSE",
                symbol="ABC",
                name="ABC Limited",
                metadata={"isin": "INE000A01001"},
            ),
            strong(
                "BSE:XYZ",
                "BSE",
                symbol="XYZ",
                name="ABC Ltd",
                metadata={"isin": "INE000A01001"},
            ),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 1)
        self.assertEqual(result.top[0].identity_source, "isin")
        self.assertEqual(result.top[0].bse.symbol, "XYZ")

    def test_issuer_id_does_not_merge_a_dvr_share_class(self):
        rows = [
            strong(
                "NSE:ABC",
                "NSE",
                symbol="ABC",
                name="ABC Limited",
                metadata={"issuer_id": "ISSUER1"},
            ),
            strong(
                "BSE:ABC-DVR",
                "BSE",
                symbol="ABC-DVR",
                name="ABC Limited",
                metadata={"issuer_id": "ISSUER1"},
            ),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 2)
        self.assertEqual(len({item.company_key for item in result.top}), 2)

    def test_same_symbol_with_different_names_is_not_merged(self):
        rows = [
            strong("NSE:SAME", "NSE", symbol="SAME", name="Alpha Industries Ltd"),
            strong("BSE:SAME", "BSE", symbol="SAME", name="Beta Industries Ltd"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 2)
        self.assertEqual(len({item.company_key for item in result.top}), 2)

    def test_two_stale_listings_exclude_the_company_entirely(self):
        stale = (NOW - timedelta(days=9)).isoformat()
        rows = [
            strong("NSE:OLD", "NSE", symbol="OLD", name="Old Ltd", as_of=stale),
            strong("BSE:OLD", "BSE", symbol="OLD", name="Old Ltd", as_of=stale),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 0)
        self.assertEqual(result.coverage["excluded_companies"], 1)
        self.assertEqual({item.code for item in result.excluded}, {"STALE_DATA"})
        self.assertEqual(result.universe()["company_count"], 1)
        self.assertEqual(result.universe()["companies"][0]["eligible"], False)

    def test_exclusion_audit_is_listing_level_while_summary_is_company_level(self):
        stale = (NOW - timedelta(days=9)).isoformat()
        rows = [
            strong("NSE:OLD", "NSE", symbol="OLD", name="Old Ltd", as_of=stale),
            strong("BSE:OLD", "BSE", symbol="OLD", name="Old Ltd", as_of=stale),
            strong("NSE:NEW", "NSE", symbol="NEW", name="New Ltd"),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        payload = result.to_dict()
        self.assertEqual(result.coverage["excluded_companies"], 1)
        self.assertEqual(result.coverage["excluded_listings"], 2)
        self.assertEqual(len(result.excluded), 2)
        self.assertEqual(payload["excluded_listing_count"], 2)
        self.assertEqual(len(payload["excluded_companies"]), 1)
        excluded = payload["excluded_companies"][0]
        self.assertIn("OLD", excluded["company_key"])
        self.assertEqual(set(excluded["exclusion_codes"]), {"STALE_DATA"})
        self.assertEqual(len(excluded["exclusion_reasons"]), 2)
        for side in ("top", "bottom"):
            report = payload["slot_report"][side]
            self.assertEqual(report["excluded"], 1)
            self.assertEqual(report["excluded_listings"], 2)
            self.assertEqual(report["exclusion_counts"], {"STALE_DATA": 1})
            self.assertEqual(report["exclusion_listing_counts"], {"STALE_DATA": 2})

    def test_extra_listing_of_an_eligible_company_does_not_inflate_excluded_companies(self):
        stale = (NOW - timedelta(days=9)).isoformat()
        rows = [
            strong("NSE:MIX", "NSE", symbol="MIX", name="Mixed Ltd"),
            strong("BSE:MIX", "BSE", symbol="MIX", name="Mixed Ltd", as_of=stale),
        ]
        result = rank_combined(rows, now=NOW, limit=20, min_magnitude=10)
        self.assertEqual(result.eligible, 1)
        self.assertEqual(result.coverage["excluded_companies"], 0)
        self.assertEqual(result.coverage["excluded_listings"], 1)
        self.assertEqual(result.coverage["eligible_listings"], 1)
        self.assertEqual([item.code for item in result.excluded], ["STALE_DATA"])
        self.assertEqual(result.slot_report["top"]["excluded"], 0)

    def test_reconcile_projects_stored_eligibility_copy_onto_the_fresh_population(self):
        rows = [
            strong("NSE:TOP", "NSE", symbol="TOP", name="Top Ltd", momentum=90.0),
            weak("NSE:BOTTOM", "NSE", symbol="BOTTOM", name="Bottom Ltd", momentum=-90.0),
        ]
        result = rank_combined(rows, now=NOW, limit=2, min_magnitude=10)
        payload = result.to_dict()
        payload["slot_report"]["top"]["reason"] = (
            "18 of 20 slots had no eligible company; only 2 eligible companies were available"
        )
        reconciled = reconcile_combined(payload, result.universe())
        reason = reconciled["slot_report"]["top"]["reason"]
        self.assertIn("no fresh ranking-eligible company", reason)
        self.assertIn("fresh ranking-eligible companies were available", reason)
        self.assertNotIn("no eligible company", reason)
        self.assertEqual(reconciled["eligible"], result.eligible)


class CombinedReadReconciliationTests(unittest.TestCase):
    """A stored ranking predating company-level fields still reads reconciled."""

    def test_old_listing_exclusions_project_to_one_company_row(self):
        listing = {
            "instrument_id": "NSE:OLD",
            "exchange": "NSE",
            "symbol": "OLD",
            "eligible": False,
            "eligibility": "STALE_DATA: newest bar is older than 5 days",
        }
        bse = {**listing, "instrument_id": "BSE:OLD", "exchange": "BSE"}
        ranking = {
            "considered": 2,
            "eligible": 1,
            "coverage": {"companies": 2, "excluded_companies": 1},
            "excluded": [
                {"instrument_id": "NSE:OLD", "exchange": "NSE", "symbol": "OLD", "code": "STALE_DATA", "detail": "newest bar is older than 5 days"},
                {"instrument_id": "BSE:OLD", "exchange": "BSE", "symbol": "OLD", "code": "STALE_DATA", "detail": "newest bar is older than 5 days"},
            ],
            "slot_report": {
                "top": {"selected": 1, "excluded": 2, "requested": 20},
                "bottom": {"selected": 1, "excluded": 2, "requested": 20},
            },
        }
        universe = {
            "companies": [
                {
                    "company_key": "symbol:OLD|name:old ltd",
                    "company_name": "Old Ltd",
                    "symbol": "OLD",
                    "eligible": False,
                    "listings": [listing, bse],
                    "nse": listing,
                    "bse": bse,
                },
                {
                    "company_key": "symbol:NEW|name:new ltd",
                    "company_name": "New Ltd",
                    "symbol": "NEW",
                    "eligible": True,
                    "selected_exchange": "NSE",
                    "listings": [{**listing, "instrument_id": "NSE:NEW", "symbol": "NEW", "eligible": True, "eligibility": ""}],
                },
            ]
        }
        view = reconcile_combined(ranking, universe)
        self.assertEqual(view["coverage"]["companies"], 2)
        self.assertEqual(view["coverage"]["excluded_companies"], 1)
        self.assertEqual(view["coverage"]["excluded_listings"], 2)
        self.assertEqual(len(view["excluded_companies"]), 1)
        self.assertEqual(view["excluded_companies"][0]["company_name"], "Old Ltd")
        self.assertEqual(view["excluded_companies"][0]["exclusion_codes"], ["STALE_DATA"])
        self.assertEqual(view["slot_report"]["top"]["excluded"], 1)
        self.assertEqual(view["slot_report"]["top"]["excluded_listings"], 2)

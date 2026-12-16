"""REL-02/REL-03: completed daily-bar guard and evaluation provenance."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from novacontrol.novamarket.decision.models import (
    EvaluationOutcome,
    decision_id,
    digest_payload,
)
from novacontrol.novamarket.decision.pipeline import AutonomyDecisionPipeline
from novacontrol.novamarket.marketdata.calendar import SessionState, calendar_for
from novacontrol.novamarket.marketdata.completeness import (
    BarCompletenessStatus,
    assess_daily_bar_completeness,
)
from novacontrol.novamarket.marketdata.models import AssetClass, Instrument

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")
NOW_SATURDAY = datetime(2026, 11, 28, 12, 0, tzinfo=IST)
NOW_MONDAY_OPEN = datetime(2026, 11, 30, 9, 20, tzinfo=IST)
NSE = Instrument.create(
    symbol="RELIANCE",
    exchange="NSE",
    mic="XNSE",
    currency="INR",
    timezone="Asia/Kolkata",
    asset_class=AssetClass.EQUITY,
    provider_symbols={"bhavcopy": "RELIANCE"},
)


def bar(day: int, *, month: int = 11, hour: int = 15, minute: int = 30) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=IST)


def verdict(bars, *, now=NOW_SATURDAY, instrument=NSE, calendar=None):
    return assess_daily_bar_completeness(
        instrument, bars, now=now, calendar=calendar
    )


class CompletenessTests(unittest.TestCase):
    def test_latest_completed_session_present(self) -> None:
        result = verdict([bar(25), bar(26), bar(27)])
        self.assertEqual(result.status, BarCompletenessStatus.COMPLETE)
        self.assertTrue(result.usable)
        self.assertEqual(result.expected_session.isoformat(), "2026-11-27")
        self.assertEqual(result.newest_bar_session.isoformat(), "2026-11-27")

    def test_latest_completed_session_missing(self) -> None:
        # A fresh quote cannot rescue a series that stops at 26 November.
        result = verdict([bar(25), bar(26)], now=NOW_SATURDAY)
        self.assertEqual(result.status, BarCompletenessStatus.MISSING_SESSION)
        self.assertFalse(result.usable)
        self.assertEqual(result.expected_session.isoformat(), "2026-11-27")
        self.assertEqual(result.newest_bar_session.isoformat(), "2026-11-26")

    def test_an_older_hole_is_not_hidden_by_the_newest_bar(self) -> None:
        # 26 November is a trading day.  The newest bar is current, but the
        # series is not complete: a newest-only check misses this defect.
        result = verdict([bar(25), bar(27)])
        self.assertEqual(result.status, BarCompletenessStatus.MISSING_SESSION)
        self.assertFalse(result.usable)
        self.assertEqual(result.newest_bar_session.isoformat(), "2026-11-27")
        self.assertEqual(
            [day.isoformat() for day in result.missing_sessions], ["2026-11-26"]
        )
        self.assertTrue(result.session_sequence_checked)
        self.assertIn("2026-11-26", result.reasons[0])

    def test_xbom_missing_2026_12_10_is_detected(self) -> None:
        bse = Instrument.create(
            symbol="RELIANCE",
            exchange="BSE",
            mic="XBOM",
            currency="INR",
            timezone="Asia/Kolkata",
            asset_class=AssetClass.EQUITY,
            provider_symbols={"bhavcopy": "RELIANCE"},
        )
        now = datetime(2026, 12, 11, 18, 0, tzinfo=IST)
        result = assess_daily_bar_completeness(
            bse,
            [bar(9, month=12), bar(11, month=12)],
            now=now,
        )
        self.assertEqual(result.status, BarCompletenessStatus.MISSING_SESSION)
        self.assertFalse(result.usable)
        self.assertEqual(result.expected_session.isoformat(), "2026-12-11")
        self.assertEqual(
            [day.isoformat() for day in result.missing_sessions], ["2026-12-10"]
        )

    def test_xbom_missing_2026_07_08_is_detected(self) -> None:
        bse = Instrument.create(
            symbol="RELIANCE",
            exchange="BSE",
            mic="XBOM",
            currency="INR",
            timezone="Asia/Kolkata",
            asset_class=AssetClass.EQUITY,
            provider_symbols={"bhavcopy": "RELIANCE"},
        )
        now = datetime(2026, 7, 9, 18, 0, tzinfo=IST)
        result = assess_daily_bar_completeness(
            bse,
            [
                datetime(2026, 7, 7, 15, 30, tzinfo=IST),
                datetime(2026, 7, 9, 15, 30, tzinfo=IST),
            ],
            now=now,
        )
        self.assertEqual(result.status, BarCompletenessStatus.MISSING_SESSION)
        self.assertFalse(result.usable)
        self.assertEqual(result.expected_session.isoformat(), "2026-07-09")
        self.assertEqual(
            [day.isoformat() for day in result.missing_sessions], ["2026-07-08"]
        )

    def test_holiday_in_the_window_is_not_called_missing(self) -> None:
        # 24 November 2026 is the published Gurpurb holiday; 25-27 November
        # are sessions.  A complete sequence must not report the holiday.
        result = verdict([bar(23), bar(25), bar(26), bar(27)])
        self.assertEqual(result.status, BarCompletenessStatus.COMPLETE)
        self.assertIn("2026-11-24", [day.isoformat() for day in result.holiday_sessions])

    def test_weekend_is_not_missing_data(self) -> None:
        result = verdict([bar(26), bar(27)], now=NOW_SATURDAY)
        self.assertEqual(result.status, BarCompletenessStatus.COMPLETE)
        self.assertEqual(result.session_state, "weekend")

    def test_exchange_holiday_is_not_missing_data(self) -> None:
        calendar = calendar_for(NSE)
        self.assertIsNotNone(calendar)
        holiday = next(
            day
            for day in sorted(calendar.holidays)
            if day.year == 2026
            and calendar.is_trading_day(day - timedelta(days=1))
        )
        moment = datetime(holiday.year, holiday.month, holiday.day, 12, 0, tzinfo=IST)
        expected = calendar.last_completed_session(moment)
        self.assertIsNotNone(expected)
        result = verdict(
            [
                datetime.combine(expected, datetime.min.time(), tzinfo=IST)
                .replace(hour=15, minute=30),
            ],
            now=moment,
        )
        self.assertEqual(result.status, BarCompletenessStatus.COMPLETE)
        self.assertEqual(result.session_state, "holiday")

    def test_current_session_open_uses_last_completed_bar(self) -> None:
        result = verdict([bar(26), bar(27)], now=NOW_MONDAY_OPEN)
        self.assertEqual(result.status, BarCompletenessStatus.COMPLETE)
        self.assertEqual(result.expected_session.isoformat(), "2026-11-27")
        self.assertEqual(result.session_state, "open")

    def test_incomplete_current_candle_is_rejected(self) -> None:
        result = verdict(
            [bar(26), bar(27), bar(30, hour=9, minute=15)],
            now=NOW_MONDAY_OPEN,
        )
        self.assertEqual(
            result.status, BarCompletenessStatus.INCOMPLETE_CURRENT_CANDLE
        )
        self.assertFalse(result.usable)

    def test_stale_bar_with_fresh_quote_is_refused(self) -> None:
        # The guard has no quote input by design: bar completeness is its own fact.
        result = verdict([bar(25), bar(26)], now=NOW_SATURDAY)
        self.assertEqual(result.status, BarCompletenessStatus.MISSING_SESSION)
        self.assertFalse(result.usable)

    def test_missing_calendar_coverage_fails_closed(self) -> None:
        result = verdict(
            [bar(27)],
            now=datetime(2030, 1, 2, 12, 0, tzinfo=IST),
        )
        self.assertEqual(result.status, BarCompletenessStatus.UNVERIFIED_CALENDAR)
        self.assertFalse(result.usable)

    def test_invalid_timestamp_fails_closed(self) -> None:
        result = verdict([datetime(2026, 11, 27, 15, 30)], now=NOW_SATURDAY)
        self.assertEqual(result.status, BarCompletenessStatus.INVALID_TIMESTAMP)
        self.assertFalse(result.usable)

    def test_duplicate_session_fails_closed(self) -> None:
        result = verdict([bar(27), bar(27)])
        self.assertEqual(result.status, BarCompletenessStatus.DUPLICATE_SESSION)
        self.assertFalse(result.usable)

    def test_unknown_exchange_fails_closed(self) -> None:
        unknown = Instrument.create(
            symbol="RELIANCE",
            exchange="ZZZZ",
            mic="ZZZZ",
            currency="INR",
            timezone="Asia/Kolkata",
            asset_class=AssetClass.EQUITY,
            provider_symbols={"x": "R"},
        )
        result = verdict([bar(27)], instrument=unknown)
        self.assertEqual(result.status, BarCompletenessStatus.UNVERIFIED_EXCHANGE)
        self.assertFalse(result.usable)

    def test_unknown_session_state_fails_closed(self) -> None:
        class UnknownCalendar:
            def local(self, moment):
                return moment

            def state(self, moment):
                return SessionState.UNKNOWN

            def coverage(self, moment):
                return True

        result = verdict([bar(27)], calendar=UnknownCalendar())
        self.assertEqual(result.status, BarCompletenessStatus.UNKNOWN_EXCHANGE_STATE)
        self.assertFalse(result.usable)

    def test_no_bars_fails_closed(self) -> None:
        result = verdict([], now=NOW_SATURDAY)
        self.assertEqual(result.status, BarCompletenessStatus.NO_BARS)
        self.assertFalse(result.usable)

    def test_timezone_boundary_uses_exchange_local_date(self) -> None:
        # 10:00 UTC is 15:30 IST on 27 November: a complete session.
        complete = verdict([datetime(2026, 11, 27, 10, 0, tzinfo=UTC)], now=NOW_SATURDAY)
        self.assertEqual(complete.status, BarCompletenessStatus.COMPLETE)
        self.assertEqual(complete.newest_bar_session.isoformat(), "2026-11-27")
        # 19:00 UTC is 00:30 IST on 28 November: not a completed session for
        # the 27 November expectation, and a weekend date.
        shifted = verdict([datetime(2026, 11, 27, 19, 0, tzinfo=UTC)], now=NOW_SATURDAY)
        self.assertEqual(shifted.status, BarCompletenessStatus.FUTURE_SESSION)
        self.assertEqual(shifted.newest_bar_session.isoformat(), "2026-11-28")


class _Market:
    def __init__(self, bars: list[datetime]) -> None:
        self._bars = [
            SimpleNamespace(observed_at=value) for value in bars
        ]
        self.bar_reads = 0

    def get_instrument(self, instrument_id: str) -> Instrument:
        return NSE

    def bars(self, instrument_id: str, **kwargs):
        self.bar_reads += 1
        return SimpleNamespace(items=list(self._bars))


class _Strategies:
    def __init__(self) -> None:
        self.evaluate_calls = 0

    def strategy(self, strategy_id: str) -> dict:
        return {
            "strategy": {
                "strategy_id": strategy_id,
                "version": "nm09-trend_sma-1.0",
                "status": "active",
                "config": {"fast_period": 3, "slow_period": 9},
            }
        }

    async def evaluate(self, *args, **kwargs):
        self.evaluate_calls += 1
        return {"signals": []}


class _Store:
    def __init__(self) -> None:
        self.evaluations = []

    def save_evaluation(self, evaluation):
        self.evaluations.append(evaluation)
        return evaluation.to_dict()


class PipelineCompletenessTests(unittest.IsolatedAsyncioTestCase):
    def pipeline(self, market, strategies, store, events):
        instance = object.__new__(AutonomyDecisionPipeline)
        instance._market_data = market
        instance._strategies = strategies
        instance._store = store
        instance._clock = lambda: NOW_SATURDAY
        instance._event = lambda *args, **kwargs: events.append((args, kwargs))
        return instance

    @staticmethod
    def args(cycle_id: str = "mon_1128", trading_date: str = "2026-11-28"):
        run = SimpleNamespace(run_id="drun_test", monitoring_cycle_id=cycle_id)
        cycle = {
            "cycle_id": cycle_id,
            "trading_date": trading_date,
            "session_eligible": True,
            "finished_at": "2026-11-28T06:30:00+00:00",
        }
        portfolio = {"portfolio_id": "pf_test", "horizon": "short_term"}
        strategy = {"strategy_id": "strat_test"}
        candidate = {
            "instrument_id": "XNSE:RELIANCE",
            "exchange": "NSE",
            "data_quality": "valid",
        }
        counts = {
            "evaluations": 0,
            "signals": 0,
            "invalid": 0,
            "proposals": 0,
            "approved": 0,
            "rejected": 0,
        }
        return run, cycle, portfolio, strategy, candidate, counts

    async def test_incomplete_bars_are_refused_before_the_strategy_runs(self) -> None:
        market = _Market([bar(25), bar(26)])
        strategies = _Strategies()
        store = _Store()
        events: list = []
        pipeline = self.pipeline(market, strategies, store, events)
        run, cycle, portfolio, strategy, candidate, counts = self.args()

        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )

        self.assertEqual(strategies.evaluate_calls, 0)
        self.assertEqual(counts["evaluations"], 1)
        self.assertEqual(len(store.evaluations), 1)
        evaluation = store.evaluations[0]
        self.assertEqual(evaluation.outcome, EvaluationOutcome.NO_ACTION)
        self.assertEqual(evaluation.conditions[0], "daily_bars_incomplete")
        self.assertEqual(evaluation.bar_session, "2026-11-26")
        self.assertEqual(evaluation.cycle_trading_date, "2026-11-28")
        self.assertTrue(evaluation.session_eligible)
        self.assertEqual(
            evaluation.daily_bar_completeness["status"], "missing_session"
        )
        self.assertEqual(
            evaluation.daily_bar_completeness["expected_session"], "2026-11-27"
        )
        self.assertTrue(events)

    async def test_unregistered_instrument_is_refused(self) -> None:
        class Unregistered(_Market):
            def get_instrument(self, instrument_id: str):
                return None

        strategies = _Strategies()
        store = _Store()
        pipeline = self.pipeline(Unregistered([]), strategies, store, [])
        run, cycle, portfolio, strategy, candidate, counts = self.args()

        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )

        self.assertEqual(strategies.evaluate_calls, 0)
        self.assertEqual(len(store.evaluations), 1)
        self.assertEqual(
            store.evaluations[0].daily_bar_completeness["status"],
            "unverified_exchange",
        )
        self.assertEqual(store.evaluations[0].bar_session, "")
        self.assertEqual(store.evaluations[0].cycle_trading_date, "2026-11-28")

    async def test_complete_bars_reach_the_strategy(self) -> None:
        market = _Market([bar(25), bar(26), bar(27)])
        strategies = _Strategies()
        store = _Store()
        pipeline = self.pipeline(market, strategies, store, [])
        run, cycle, portfolio, strategy, candidate, counts = self.args()

        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )

        self.assertEqual(strategies.evaluate_calls, 1)
        self.assertEqual(counts["evaluations"], 1)
        self.assertEqual(store.evaluations[0].bar_session, "2026-11-27")
        self.assertEqual(
            store.evaluations[0].daily_bar_completeness["status"], "complete"
        )

    async def test_two_providers_for_one_session_are_not_a_duplicate(self) -> None:
        # BSE can legitimately have two provider rows for one session.  The
        # pipeline dedupes by local session before the guard, as production does.
        market = _Market([bar(26), bar(27), bar(27)])
        strategies = _Strategies()
        store = _Store()
        pipeline = self.pipeline(market, strategies, store, [])
        run, cycle, portfolio, strategy, candidate, counts = self.args()

        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )

        self.assertEqual(strategies.evaluate_calls, 1)
        self.assertEqual(
            store.evaluations[0].daily_bar_completeness["status"], "complete"
        )

    async def test_same_cycle_and_cutoff_reuses_the_evaluation_id(self) -> None:
        market = _Market([bar(25), bar(26)])
        store = _Store()
        pipeline = self.pipeline(market, _Strategies(), store, [])
        run, cycle, portfolio, strategy, candidate, counts = self.args()

        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )
        await pipeline._evaluate_strategy(
            run, cycle, portfolio, strategy, [candidate], counts, actor="test"
        )

        self.assertEqual(len(store.evaluations), 2)
        self.assertEqual(
            store.evaluations[0].evaluation_id, store.evaluations[1].evaluation_id
        )

    async def test_new_cycle_creates_a_new_evaluation_id(self) -> None:
        market = _Market([bar(25), bar(26)])
        store = _Store()
        pipeline = self.pipeline(market, _Strategies(), store, [])
        first = self.args("mon_1128", "2026-11-28")
        second = self.args("mon_1130", "2026-11-30")

        for run, cycle, portfolio, strategy, candidate, counts in (first, second):
            await pipeline._evaluate_strategy(
                run, cycle, portfolio, strategy, [candidate], counts, actor="test"
            )

        self.assertNotEqual(
            store.evaluations[0].evaluation_id, store.evaluations[1].evaluation_id
        )
        self.assertEqual(store.evaluations[0].cycle_trading_date, "2026-11-28")
        self.assertEqual(store.evaluations[1].cycle_trading_date, "2026-11-30")

    def test_key_semantics_are_preserved(self) -> None:
        base = {
            "cycle": "mon_1128",
            "strategy": "strat_test",
            "version": "v1",
            "portfolio": "pf_test",
            "instrument": "XNSE:RELIANCE",
            "cutoff": "2026-11-28T06:30:00+00:00",
        }
        first = digest_payload(base)
        same = digest_payload(dict(base))
        later = digest_payload({**base, "cutoff": "2026-11-30T06:30:00+00:00"})
        new_cycle = digest_payload({**base, "cycle": "mon_1130"})
        self.assertEqual(first, same)
        self.assertNotEqual(first, later)
        self.assertNotEqual(first, new_cycle)
        self.assertEqual(decision_id("deval_", first), decision_id("deval_", same))


if __name__ == "__main__":
    unittest.main()

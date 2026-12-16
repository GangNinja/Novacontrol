"""Tests for the autonomous session orchestrator, market state and authorization.

The suite is deliberately deterministic: every instant is pinned with
``Asia/Kolkata`` and every store is a temporary SQLite file, so no test depends
on the wall clock, a provider or a live runtime.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.authorization import (
    AuthorizationCode,
    AuthorizationError,
    AuthorizationGrant,
    AuthorizationScope,
    authorization_contract,
    build_scope,
    verify_authorization,
)
from novacontrol.novamarket.autonomy.market_status import (
    MarketState,
    MarketStatusError,
    NoticeKind,
    SessionNotice,
    classify_market,
    transition_allowed,
)
from novacontrol.novamarket.autonomy.orchestrator import (
    AuthorizationOutcome,
    Lifecycle,
    OrchestratorHooks,
    SessionOrchestrator,
    StageOutcome,
)
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.preflight import (
    BarRecord,
    PortfolioRecord,
    QuoteProbe,
    ReadinessStage,
    StoreSnapshot,
    build_exchange_requirements,
    deferred_requirement_names,
    evaluate_c7_readiness,
    mandatory_requirement_names,
)

IST = ZoneInfo("Asia/Kolkata")


def ist(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=IST)


def utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC)


# ---------------------------------------------------------------------------
# market status
# ---------------------------------------------------------------------------


class MarketStatusTests(unittest.TestCase):
    def test_scheduled_day_before_premarket_window(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 30, 8, 30))
        self.assertIs(status.state, MarketState.SCHEDULED_SESSION)
        self.assertFalse(status.permits("activate"))
        self.assertTrue(status.permits("premarket"))
        self.assertTrue(status.blocks_decision)

    def test_pre_open_permits_premarket_not_activation(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 30, 9, 10))
        self.assertIs(status.state, MarketState.PRE_OPEN)
        self.assertTrue(status.permits("premarket"))
        self.assertFalse(status.permits("activate"))
        self.assertEqual(status.session_open, ist(2026, 11, 30, 9, 15).isoformat())

    def test_open_before_activation_target_still_blocks_decisions(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 30, 9, 20))
        self.assertIs(status.state, MarketState.OPEN)
        self.assertEqual(status.reason_code, "OPEN_BEFORE_ACTIVATION_TARGET")
        self.assertTrue(status.blocks_decision)

    def test_open_after_activation_target(self) -> None:
        status = classify_market("XBOM", ist(2026, 11, 30, 11, 0))
        self.assertIs(status.state, MarketState.OPEN)
        self.assertFalse(status.blocks_decision)
        self.assertTrue(status.permits("activate"))

    def test_after_close(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 30, 15, 31))
        self.assertIs(status.state, MarketState.CLOSED)
        self.assertFalse(status.permits("activate"))
        self.assertTrue(status.permits("reconcile"))

    def test_saturday_is_non_trading(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 28, 11, 0))
        self.assertIs(status.state, MarketState.NON_TRADING_DAY)
        self.assertEqual(status.reason_code, "WEEKEND")
        self.assertFalse(status.permits("premarket"))
        self.assertFalse(status.permits("activate"))
        self.assertEqual(status.next_session_open, ist(2026, 11, 30, 9, 15).isoformat())

    def test_sunday_is_non_trading(self) -> None:
        status = classify_market("XBOM", ist(2026, 11, 29, 11, 0))
        self.assertIs(status.state, MarketState.NON_TRADING_DAY)

    def test_verified_nse_holiday(self) -> None:
        status = classify_market("XNSE", ist(2026, 11, 24, 11, 0))
        self.assertIs(status.state, MarketState.NON_TRADING_DAY)
        self.assertEqual(status.reason_code, "EXCHANGE_HOLIDAY")
        self.assertIn("Gurpurb", status.reason)

    def test_bse_only_holiday_notice_does_not_close_nse(self) -> None:
        notice = SessionNotice(
            notice_id="bse-only-holiday",
            exchange="XBOM",
            trading_date=ist(2026, 11, 30, 0, 0).date(),
            kind=NoticeKind.EXCHANGE_HOLIDAY,
            source="BSE notice test",
            observed_at=ist(2026, 11, 29, 18, 0),
            reason="BSE-only closure",
        )
        bse = classify_market("XBOM", ist(2026, 11, 30, 11, 0), notices=[notice])
        nse = classify_market("XNSE", ist(2026, 11, 30, 11, 0), notices=[notice])
        self.assertIs(bse.state, MarketState.NON_TRADING_DAY)
        self.assertIs(nse.state, MarketState.OPEN)

    def test_special_session_on_a_weekend(self) -> None:
        notice = SessionNotice(
            notice_id="muhurat-2026",
            exchange="XNSE",
            trading_date=ist(2026, 11, 28, 0, 0).date(),
            kind=NoticeKind.MUHURAT_SESSION,
            source="NSE circular test",
            observed_at=ist(2026, 11, 20, 18, 0),
            reason="Muhurat trading",
            opens_at="18:00",
            closes_at="19:00",
        )
        status = classify_market("XNSE", ist(2026, 11, 28, 18, 30), notices=[notice])
        self.assertIs(status.state, MarketState.SPECIAL_SESSION)
        self.assertEqual(status.phase.value, "open")
        self.assertEqual(status.session_kind.value, "muhurat")
        self.assertTrue(status.permits("activate"))

    def test_changed_timings_use_notified_bounds(self) -> None:
        notice = SessionNotice(
            notice_id="short-day",
            exchange="XNSE",
            trading_date=ist(2026, 11, 30, 0, 0).date(),
            kind=NoticeKind.CHANGED_TIMINGS,
            source="Exchange circular test",
            observed_at=ist(2026, 11, 29, 18, 0),
            opens_at="09:15",
            closes_at="12:00",
        )
        late = classify_market("XNSE", ist(2026, 11, 30, 12, 30), notices=[notice])
        self.assertIs(late.state, MarketState.SPECIAL_SESSION)
        self.assertEqual(late.phase.value, "after_close")

    def test_emergency_closure_permits_only_bookkeeping(self) -> None:
        notice = SessionNotice(
            notice_id="emergency",
            exchange="XBOM",
            trading_date=ist(2026, 11, 30, 0, 0).date(),
            kind=NoticeKind.EMERGENCY_CLOSED,
            source="Exchange notice test",
            observed_at=ist(2026, 11, 30, 8, 0),
            reason="system failure",
        )
        status = classify_market("XBOM", ist(2026, 11, 30, 11, 0), notices=[notice])
        self.assertIs(status.state, MarketState.EMERGENCY_CLOSED)
        self.assertFalse(status.permits("premarket"))
        self.assertFalse(status.permits("activate"))
        self.assertTrue(status.permits("close"))

    def test_temporary_halt_blocks_new_decisions(self) -> None:
        notice = SessionNotice(
            notice_id="halt",
            exchange="XNSE",
            trading_date=ist(2026, 11, 30, 0, 0).date(),
            kind=NoticeKind.TEMPORARILY_HALTED,
            source="Exchange notice test",
            observed_at=ist(2026, 11, 30, 10, 0),
        )
        status = classify_market("XNSE", ist(2026, 11, 30, 11, 0), notices=[notice])
        self.assertIs(status.state, MarketState.TEMPORARILY_HALTED)
        self.assertFalse(status.permits("activate"))
        self.assertTrue(status.permits("monitor"))

    def test_unknown_exchange_is_calendar_unavailable(self) -> None:
        status = classify_market("XUNKNOWN", ist(2026, 11, 30, 11, 0))
        self.assertIs(status.state, MarketState.CALENDAR_UNAVAILABLE)
        self.assertEqual(status.permitted_actions, ("classify",))

    def test_conflicting_notices_are_status_unknown(self) -> None:
        day = ist(2026, 11, 30, 0, 0).date()
        first = SessionNotice(
            notice_id="special-a",
            exchange="XNSE",
            trading_date=day,
            kind=NoticeKind.SPECIAL_SESSION,
            source="source a",
            observed_at=ist(2026, 11, 29, 10, 0),
            opens_at="10:00",
            closes_at="11:00",
        )
        second = SessionNotice(
            notice_id="special-b",
            exchange="XNSE",
            trading_date=day,
            kind=NoticeKind.SPECIAL_SESSION,
            source="source b",
            observed_at=ist(2026, 11, 29, 11, 0),
            opens_at="12:00",
            closes_at="13:00",
        )
        status = classify_market(
            "XNSE", ist(2026, 11, 30, 11, 0), notices=[first, second]
        )
        self.assertIs(status.state, MarketState.STATUS_UNKNOWN)
        self.assertEqual(status.reason_code, "CONFLICTING_NOTICES")

    def test_closure_and_special_notice_conflict(self) -> None:
        day = ist(2026, 11, 30, 0, 0).date()
        closure = SessionNotice(
            notice_id="closure",
            exchange="XBOM",
            trading_date=day,
            kind=NoticeKind.EMERGENCY_CLOSED,
            source="source a",
            observed_at=ist(2026, 11, 29, 10, 0),
        )
        special = SessionNotice(
            notice_id="special",
            exchange="XBOM",
            trading_date=day,
            kind=NoticeKind.SPECIAL_SESSION,
            source="source b",
            observed_at=ist(2026, 11, 29, 11, 0),
            opens_at="12:00",
            closes_at="13:00",
        )
        status = classify_market(
            "XBOM", ist(2026, 11, 30, 11, 0), notices=[closure, special]
        )
        self.assertIs(status.state, MarketState.STATUS_UNKNOWN)

    def test_notice_validation_refuses_incomplete_special_session(self) -> None:
        with self.assertRaises(MarketStatusError):
            SessionNotice(
                notice_id="bad",
                exchange="XNSE",
                trading_date=ist(2026, 11, 30, 0, 0).date(),
                kind=NoticeKind.SPECIAL_SESSION,
                source="source",
                observed_at=ist(2026, 11, 29, 10, 0),
                opens_at="18:00",
            )

    def test_transitions(self) -> None:
        self.assertTrue(
            transition_allowed(MarketState.SCHEDULED_SESSION, MarketState.PRE_OPEN)
        )
        self.assertTrue(transition_allowed(MarketState.OPEN, MarketState.CLOSED))
        self.assertFalse(transition_allowed(MarketState.CLOSED, MarketState.OPEN))
        self.assertFalse(transition_allowed("nonsense", MarketState.OPEN))

    def test_classification_requires_timezone(self) -> None:
        with self.assertRaises(ValueError):
            classify_market("XNSE", datetime(2026, 11, 30, 11, 0))


# ---------------------------------------------------------------------------
# staged readiness
# ---------------------------------------------------------------------------


def _portfolio(mic: str = "XNSE") -> PortfolioRecord:
    return PortfolioRecord(
        portfolio_id=f"pf_{mic.lower()}",
        name=f"{mic} paper",
        status="active",
        horizon="short_term",
        currency="INR",
        wallet_status="active",
        balance="100000.00",
        initial_capital="100000.00",
        funding_amount="100000.00",
    )


def _snapshot(mic: str = "XNSE") -> StoreSnapshot:
    exchange = "NSE" if mic == "XNSE" else "BSE"
    suffix = ".NS" if mic == "XNSE" else ".BO"
    portfolio = _portfolio(mic)
    instrument = {
        "instrument_id": f"{mic}:RELIANCE",
        "symbol": "RELIANCE",
        "exchange": exchange,
        "mic": mic,
        "currency": "INR",
        "timezone": "Asia/Kolkata",
        "provider_symbols_json": json.dumps({"yahoo": f"RELIANCE{suffix}"}),
    }
    return StoreSnapshot(
        mic=mic,
        exchange=exchange,
        path=":memory:",
        integrity="ok",
        autonomy_config={
            "portfolio_ids": [portfolio.portfolio_id],
            "auto_start": 0,
            "lease_seconds": 60,
            "max_cycle_seconds": 30,
        },
        runtime={
            "mode": "disabled",
            "runtime_state": "stopped",
            "owner_id": "",
            "lease_token": "",
            "active_cycle_id": None,
        },
        monitoring={"exchange": mic},
        instruments=(instrument,),
        daily_bars=(
            BarRecord(
                observed_at=ist(2026, 11, 27, 15, 30).isoformat(),
                close="1380.00",
                provider="yahoo",
            ),
        ),
        portfolios=(portfolio,),
        strategies=(
            {
                "strategy_id": "nm09-trend_sma",
                "version": "1",
                "status": "active",
                "payload": {
                    "config": {
                        "fast_period": 3,
                        "slow_period": 9,
                        "max_data_age_hours": 24,
                    },
                    "horizons": ["short_term"],
                },
            },
        ),
        risk_policies={
            "short_term": {
                "max_data_age_hours": 24,
                "max_position_weight": "0.10",
                "max_invested_fraction": "0.50",
                "min_cash_fraction": "0.50",
                "max_drawdown_pct": "10",
            }
        },
        counts={
            "execution_orders": 0,
            "execution_fills": 0,
            "portfolio_positions": 0,
        },
        latest_cycle={
            "cycle_id": "mon_prev",
            "trading_date": "2026-11-27",
            "session_eligible": 1,
            "exchange": mic,
            "status": "completed",
        },
        data_providers=("yahoo",),
        universe=(f"{mic}:RELIANCE",),
    )


def _deferred_quote() -> QuoteProbe:
    return QuoteProbe(
        exchange="NSE",
        provider="yahoo",
        provider_symbol="",
        ok=False,
        error="deferred: market-open check",
    )


class StagedReadinessTests(unittest.TestCase):
    def test_premarket_defers_market_open_checks_explicitly(self) -> None:
        snapshot = _snapshot()
        report = evaluate_c7_readiness(
            [snapshot],
            {"XNSE": _deferred_quote()},
            now=ist(2026, 11, 30, 9, 5),
            stage=ReadinessStage.PREMARKET,
        )
        for name in (
            "quote_timestamp.XNSE",
            "quote_freshness.XNSE",
            "nm08_max_data_age.XNSE",
            "provider_readiness",
        ):
            self.assertNotIn(name, report.blocking)
        rows = {row.name: row for row in report.requirements}
        self.assertEqual(rows["quote_freshness.XNSE"].status.value, "NOT RUN")
        self.assertEqual(
            rows["quote_freshness.XNSE"].detail["deferred_to"], "market_open"
        )
        self.assertIn(
            "quote_freshness.XNSE",
            deferred_requirement_names(["XNSE"], ReadinessStage.PREMARKET),
        )
        self.assertNotIn(
            "quote_freshness.XNSE",
            mandatory_requirement_names(["XNSE"], stage=ReadinessStage.PREMARKET),
        )
        self.assertIn(
            "quote_freshness.XNSE",
            mandatory_requirement_names(
                ["XNSE"], stage=ReadinessStage.MARKET_OPEN
            ),
        )

    def test_premarket_does_not_fail_before_the_open(self) -> None:
        snapshot = _snapshot()
        report = evaluate_c7_readiness(
            [snapshot],
            {"XNSE": _deferred_quote()},
            now=ist(2026, 11, 30, 9, 5),
            stage=ReadinessStage.PREMARKET,
        )
        calendar = {row.name: row for row in report.requirements}[
            "calendar_coverage.XNSE"
        ]
        self.assertEqual(calendar.status.value, "PASS")
        self.assertTrue(calendar.detail["scheduled_trading_day"])

    def test_market_open_requires_a_real_quote(self) -> None:
        snapshot = _snapshot()
        report = evaluate_c7_readiness(
            [snapshot],
            {"XNSE": _deferred_quote()},
            now=ist(2026, 11, 30, 9, 35),
            stage=ReadinessStage.MARKET_OPEN,
        )
        self.assertIn("quote_freshness.XNSE", report.blocking)
        self.assertIn("provider_readiness", report.blocking)
        self.assertFalse(report.ready)

    def test_full_gate_still_blocks_a_missing_quote(self) -> None:
        snapshot = _snapshot()
        report = evaluate_c7_readiness(
            [snapshot],
            {"XNSE": _deferred_quote()},
            now=ist(2026, 11, 30, 9, 35),
        )
        self.assertFalse(report.ready)
        self.assertIn("quote_timestamp.XNSE", report.blocking)

    def test_stale_quote_is_not_eligible(self) -> None:
        snapshot = _snapshot()
        quote = QuoteProbe(
            exchange="NSE",
            provider="yahoo",
            provider_symbol="RELIANCE.NS",
            ok=True,
            price="1380.00",
            currency="INR",
            observed_at=ist(2026, 11, 27, 15, 30),
            retrieved_at=ist(2026, 11, 30, 9, 35),
            source_timezone="Asia/Kolkata",
            provider_delay_seconds=900,
        )
        items = build_exchange_requirements(
            snapshot, quote, now=ist(2026, 11, 30, 9, 35)
        )
        rows = {row.name: row for row in items}
        self.assertEqual(rows["quote_freshness.XNSE"].status.value, "FAIL")
        self.assertEqual(rows["nm08_max_data_age.XNSE"].status.value, "FAIL")

    def test_future_timestamp_is_refused(self) -> None:
        snapshot = _snapshot()
        quote = QuoteProbe(
            exchange="NSE",
            provider="yahoo",
            provider_symbol="RELIANCE.NS",
            ok=True,
            price="1380.00",
            currency="INR",
            observed_at=ist(2026, 11, 30, 10, 0),
            retrieved_at=ist(2026, 11, 30, 9, 35),
            source_timezone="Asia/Kolkata",
        )
        items = build_exchange_requirements(
            snapshot, quote, now=ist(2026, 11, 30, 9, 35)
        )
        rows = {row.name: row for row in items}
        self.assertEqual(rows["quote_timestamp.XNSE"].status.value, "FAIL")
        self.assertIn(
            "ahead of the retrieval", " ".join(rows["quote_timestamp.XNSE"].detail["reasons"])
        )

    def test_missing_source_timestamp_is_refused(self) -> None:
        snapshot = _snapshot()
        quote = QuoteProbe(
            exchange="NSE",
            provider="yahoo",
            provider_symbol="RELIANCE.NS",
            ok=True,
            price="1380.00",
            currency="INR",
            retrieved_at=ist(2026, 11, 30, 9, 35),
            source_timezone="Asia/Kolkata",
        )
        items = build_exchange_requirements(
            snapshot, quote, now=ist(2026, 11, 30, 9, 35)
        )
        rows = {row.name: row for row in items}
        self.assertEqual(rows["quote_timestamp.XNSE"].status.value, "FAIL")

    def test_wrong_exchange_mapping_is_refused(self) -> None:
        snapshot = _snapshot("XBOM")
        broken = dict(snapshot.instruments[0])
        broken["provider_symbols_json"] = json.dumps({"yahoo": "RELIANCE.NS"})
        replaced = replace(snapshot, instruments=(broken,))
        items = build_exchange_requirements(
            replaced, _deferred_quote(), now=ist(2026, 11, 30, 9, 5), stage="premarket"
        )
        rows = {row.name: row for row in items}
        self.assertEqual(rows["instrument_identity.XBOM"].status.value, "FAIL")
        self.assertIn(
            "other exchange",
            " ".join(rows["instrument_identity.XBOM"].detail["reasons"]),
        )


# ---------------------------------------------------------------------------
# authorization
# ---------------------------------------------------------------------------


def _scope(mic: str = "XNSE") -> AuthorizationScope:
    return build_scope(
        exchanges=(mic,),
        portfolios={mic: (f"pf_{mic.lower()}",)},
        instruments=(f"{mic}:RELIANCE",),
        strategy_fingerprint="strategy-v1",
        risk_fingerprint="risk-v1",
        execution_fingerprint="exec-v1",
    )


def _grant(mic: str = "XNSE", **overrides: object) -> AuthorizationGrant:
    body = {
        "authorization_id": f"auth_{mic.lower()}",
        "scope": _scope(mic),
        "granted_by": "operator",
        "granted_at": ist(2026, 11, 29, 18, 0),
        "effective_from": ist(2026, 11, 29, 18, 0),
        "expires_at": ist(2026, 12, 30, 0, 0),
        "reason": "recurring paper-only schedule",
    }
    body.update(overrides)
    return AuthorizationGrant(**body)  # type: ignore[arg-type]


class AuthorizationTests(unittest.TestCase):
    def test_missing_grant_blocks(self) -> None:
        check = verify_authorization(
            None,
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertFalse(check.allowed)
        self.assertIs(check.code, AuthorizationCode.MISSING)

    def test_valid_grant(self) -> None:
        grant = _grant()
        check = grant.check(
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
            portfolio_ids=("pf_xnse",),
        )
        self.assertTrue(check.allowed)
        self.assertIs(check.code, AuthorizationCode.VALID)
        self.assertIsNotNone(check.remaining_seconds)

    def test_expired_grant(self) -> None:
        grant = _grant(expires_at=ist(2026, 11, 29, 23, 0))
        check = grant.check(
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertFalse(check.allowed)
        self.assertIs(check.code, AuthorizationCode.EXPIRED)

    def test_not_yet_effective(self) -> None:
        grant = _grant(effective_from=ist(2026, 12, 1, 0, 0))
        check = grant.check(
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertIs(check.code, AuthorizationCode.NOT_YET_EFFECTIVE)

    def test_revoked_grant(self) -> None:
        grant = _grant(
            revoked_at=ist(2026, 11, 30, 8, 0), revocation_reason="operator halt"
        )
        check = grant.check(
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertIs(check.code, AuthorizationCode.REVOKED)

    def test_scope_mismatch_is_a_material_change(self) -> None:
        grant = _grant()
        check = grant.check(
            exchange="XNSE",
            required_fingerprint="changed-configuration",
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertIs(check.code, AuthorizationCode.SCOPE_MISMATCH)
        self.assertIn("new", check.reason)

    def test_exchange_not_covered(self) -> None:
        grant = _grant("XNSE")
        check = grant.check(
            exchange="XBOM",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
        )
        self.assertIs(check.code, AuthorizationCode.EXCHANGE_NOT_COVERED)

    def test_portfolio_not_covered(self) -> None:
        grant = _grant()
        check = grant.check(
            exchange="XNSE",
            required_fingerprint=_scope().digest(),
            now=ist(2026, 11, 30, 9, 5),
            portfolio_ids=("pf_other",),
        )
        self.assertIs(check.code, AuthorizationCode.PORTFOLIO_NOT_COVERED)

    def test_grant_refuses_live_or_broker_scope(self) -> None:
        with self.assertRaises(AuthorizationError):
            _grant(live_trading=True)
        with self.assertRaises(AuthorizationError):
            _grant(broker_connected=True)
        with self.assertRaises(AuthorizationError):
            _grant(recurring=False)

    def test_store_grant_revoke_and_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = AutonomyStore(Path(tmp) / "n.sqlite3")
            try:
                grant = _grant()
                stored = store.grant_authorization(grant, now=ist(2026, 11, 29, 18, 0))
                self.assertEqual(stored["authorization_id"], "auth_xnse")
                active = store.active_authorization(ist(2026, 11, 30, 9, 5))
                self.assertIsNotNone(active)
                events = store.authorization_events()
                self.assertEqual(events[0]["operation"], "grant")
                revoked = store.revoke_authorization(
                    "auth_xnse",
                    now=ist(2026, 11, 30, 8, 30),
                    reason="operator halt",
                    actor="operator",
                )
                self.assertIsNotNone(revoked["revoked_at"])
                self.assertIsNone(store.active_authorization(ist(2026, 11, 30, 9, 5)))
                events = store.authorization_events()
                self.assertEqual(events[0]["operation"], "revoke")
            finally:
                store.close()

    def test_contract_states_paper_only(self) -> None:
        contract = authorization_contract()
        self.assertTrue(contract["paper_only"])
        self.assertFalse(contract["live_trading"])
        self.assertFalse(contract["broker_connected"])
        self.assertTrue(contract["material_change_invalidates"])


# ---------------------------------------------------------------------------
# orchestrator
# ---------------------------------------------------------------------------


class _Hooks:
    """Recording hooks; every call is counted so duplication is visible."""

    def __init__(
        self,
        *,
        premarket_ready: bool = True,
        market_open_ready: bool = True,
        authorized: bool = True,
        runtime_valid: bool = True,
        monitoring: bool = False,
    ) -> None:
        self.premarket_ready = premarket_ready
        self.market_open_ready = market_open_ready
        self.authorized = authorized
        self.runtime_valid = runtime_valid
        self.monitoring = monitoring
        self.runtime_mode = "autonomous"
        self.premarket_calls: list[str] = []
        self.market_open_calls: list[str] = []
        self.authorization_calls: list[str] = []
        self.start_calls: list[str] = []
        self.start_monitoring_calls: list[str] = []
        self.stop_calls: list[tuple[str, str]] = []
        self.reconcile_calls: list[str] = []
        self.ingest_calls: list[str] = []

    def hooks(self) -> OrchestratorHooks:
        def premarket(exchange: str, moment: datetime) -> StageOutcome:
            self.premarket_calls.append(exchange)
            return StageOutcome(
                stage="premarket",
                ready=self.premarket_ready,
                blocking=() if self.premarket_ready else ("portfolio_selection.XNSE",),
                deferred=(
                    {
                        "precondition": "quote_freshness.XNSE",
                        "deferred_to": "market_open",
                    },
                ),
            )

        def market_open(exchange: str, moment: datetime) -> StageOutcome:
            self.market_open_calls.append(exchange)
            return StageOutcome(
                stage="market_open",
                ready=self.market_open_ready,
                blocking=() if self.market_open_ready else ("quote_freshness.XNSE",),
            )

        def authorization(exchange: str, moment: datetime) -> AuthorizationOutcome:
            self.authorization_calls.append(exchange)
            if self.authorized:
                return AuthorizationOutcome(
                    allowed=True,
                    code="VALID",
                    reason="covered",
                    authorization_id="auth_test",
                    scope_fingerprint="scope",
                )
            return AuthorizationOutcome(
                allowed=False, code="MISSING", reason="no grant"
            )

        def start(exchange: str, moment: datetime) -> dict[str, object]:
            self.start_calls.append(exchange)
            self.runtime_mode = "autonomous"
            return {"mode": "autonomous", "owner_id": f"owner-{exchange}"}

        def start_monitoring(exchange: str, moment: datetime) -> dict[str, object]:
            self.start_monitoring_calls.append(exchange)
            self.runtime_mode = "monitoring"
            return {"mode": "monitoring", "owner_id": f"monitor-{exchange}"}

        def stop(exchange: str, moment: datetime, reason: str) -> dict[str, object]:
            self.stop_calls.append((exchange, reason))
            return {"stopped": True}

        def runtime_status(exchange: str) -> dict[str, object]:
            return {
                "mode": self.runtime_mode,
                "lease": {"valid": self.runtime_valid, "owner": f"owner-{exchange}"},
            }

        def reconcile(exchange: str, moment: datetime) -> dict[str, object]:
            self.reconcile_calls.append(exchange)
            return {"ok": True, "orders": 0, "fills": 0, "positions": 0}

        def ingest(exchange: str, moment: datetime) -> dict[str, object]:
            self.ingest_calls.append(exchange)
            return {"status": "PENDING_PUBLICATION"}

        return OrchestratorHooks(
            premarket=premarket,
            market_open=market_open,
            authorization=authorization,
            start=start,
            start_monitoring=start_monitoring if self.monitoring else None,
            stop=stop,
            runtime_status=runtime_status,
            reconcile=reconcile,
            ingest=ingest,
        )


class OrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "novamarket.sqlite3"
        self.store = AutonomyStore(self.path)
        self.hooks = _Hooks()

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def orchestrator(self, exchange: str = "XNSE") -> SessionOrchestrator:
        return SessionOrchestrator(
            self.store, exchanges=[exchange], hooks=self.hooks.hooks()
        )

    def test_non_trading_day_runs_no_premarket_and_starts_nothing(self) -> None:
        result = self.orchestrator().tick(ist(2026, 11, 28, 9, 5))
        self.assertEqual(result.exchanges[0]["state"], MarketState.NON_TRADING_DAY.value)
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.NON_TRADING.value)
        self.assertEqual(self.hooks.premarket_calls, [])
        self.assertEqual(self.hooks.market_open_calls, [])
        self.assertEqual(self.hooks.start_calls, [])
        state = self.store.session_state("XNSE", "2026-11-28")
        self.assertEqual(state["next_action"], "next_session")

    def test_holiday_is_a_successful_non_trading_classification(self) -> None:
        result = self.orchestrator().tick(ist(2026, 11, 24, 9, 5))
        self.assertFalse(result.exchanges[0]["blocking"])
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.NON_TRADING.value)
        self.assertEqual(self.hooks.start_calls, [])

    def test_premarket_passes_and_waits_for_the_open(self) -> None:
        orchestrator = self.orchestrator()
        result = orchestrator.tick(ist(2026, 11, 30, 9, 5))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.PREPARED.value)
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        self.assertEqual(self.hooks.start_calls, [])
        self.assertEqual(self.hooks.market_open_calls, [])
        plan = orchestrator.plan(ist(2026, 11, 30, 9, 20))
        self.assertEqual(plan[0].action, "await_activation_target")

    def test_premarket_completed_after_open_is_marked_late(self) -> None:
        # The stage completes after the 09:15 open, so the window is late.
        # The schedule (09:00) is kept, and the delay is recorded, not hidden.
        # The stage starts at the 09:05 tick; completion is read at 09:20.
        orchestrator = SessionOrchestrator(
            self.store,
            exchanges=["XNSE"],
            hooks=self.hooks.hooks(),
            clock=lambda: ist(2026, 11, 30, 9, 20),
        )
        orchestrator.tick(ist(2026, 11, 30, 9, 5))
        action = self.store.session_action("XNSE:2026-11-30:premarket")
        detail = action["detail"]
        self.assertEqual(detail["window_status"], "late")
        # Scheduled 09:00, completed 09:20: exactly 1200 s late.
        self.assertEqual(detail["lateness_seconds"], 1200.0)
        self.assertIn("T03:30:00", detail["scheduled_at"])
        events = self.store.session_events(exchange="XNSE", limit=50)
        self.assertTrue(any(event["kind"] == "schedule.late" for event in events))

    def test_no_event_window_is_reported_as_missed(self) -> None:
        # The first tick is after the open, so the 09:00 window had no run.
        # The window is reported missed once; the stage still runs, late.
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 10, 0))
        orchestrator.tick(ist(2026, 11, 30, 10, 1))
        events = self.store.session_events(exchange="XNSE", limit=50)
        missed = [event for event in events if event["kind"] == "schedule.missed"]
        self.assertEqual(len(missed), 1)
        self.assertEqual(missed[0]["payload"]["window_status"], "missed")
        action = self.store.session_action("XNSE:2026-11-30:premarket")
        self.assertEqual(action["detail"]["window_status"], "missed")

    def test_restart_does_not_duplicate_missed_or_late_records(self) -> None:
        self.orchestrator().tick(ist(2026, 11, 30, 10, 0))
        # A restarted process reads the same store with a new orchestrator.
        restarted = self.orchestrator()
        restarted.tick(ist(2026, 11, 30, 10, 1))
        restarted.tick(ist(2026, 11, 30, 10, 2))
        events = self.store.session_events(exchange="XNSE", limit=200)
        self.assertEqual(
            sum(1 for event in events if event["kind"] == "schedule.missed"), 1
        )
        self.assertEqual(
            sum(1 for event in events if event["kind"] == "schedule.late"), 1
        )
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])

    def test_missing_authorization_blocks_activation(self) -> None:
        self.hooks.authorized = False
        orchestrator = self.orchestrator()
        result = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        row = result.exchanges[0]
        self.assertEqual(row["lifecycle"], Lifecycle.AWAITING_AUTHORIZATION.value)
        self.assertEqual(self.hooks.start_calls, [])
        # Market-open readiness is operational and runs without the financial
        # grant; only the runtime start is authorization-gated.
        self.assertEqual(self.hooks.market_open_calls, ["XNSE"])
        self.assertTrue(row["operational_ready"])
        self.assertTrue(row["activation_ready"])
        self.assertFalse(row["authorization_ready"])
        self.assertFalse(row["financial_execution_ready"])
        status = orchestrator.status(ist(2026, 11, 30, 9, 35))
        self.assertIn(
            "authorization:MISSING",
            status["exchanges"][0]["day"]["readiness_blockers"],
        )

    def test_missing_authorization_does_not_block_premarket_or_monitoring(self) -> None:
        self.hooks.authorized = False
        orchestrator = self.orchestrator()
        prepared = orchestrator.tick(ist(2026, 11, 30, 9, 5))
        row = prepared.exchanges[0]
        self.assertEqual(
            row["lifecycle"], Lifecycle.AWAITING_AUTHORIZATION.value
        )
        self.assertTrue(row["premarket_ready"])
        self.assertTrue(row["operational_ready"])
        self.assertFalse(row["authorization_ready"])
        self.assertFalse(row["financial_execution_ready"])
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        self.assertEqual(self.hooks.market_open_calls, [])

        opened = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        row = opened.exchanges[0]
        self.assertEqual(row["lifecycle"], Lifecycle.AWAITING_AUTHORIZATION.value)
        self.assertTrue(row["activation_ready"])
        self.assertFalse(row["financial_execution_ready"])
        self.assertEqual(self.hooks.market_open_calls, ["XNSE"])
        self.assertEqual(self.hooks.start_calls, [])
        state = self.store.session_state("XNSE", "2026-11-30")
        self.assertEqual(state["next_action"], "await_authorization")
        self.assertIsNotNone(state["next_action_at"])

    def test_missing_authorization_starts_monitoring_without_financial_execution(self) -> None:
        self.hooks = _Hooks(authorized=False, monitoring=True)
        orchestrator = self.orchestrator()

        result = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        row = result.exchanges[0]
        self.assertEqual(row["lifecycle"], Lifecycle.MONITORING.value)
        self.assertTrue(row["activation_ready"])
        self.assertFalse(row["authorization_ready"])
        self.assertFalse(row["financial_execution_ready"])
        self.assertEqual(self.hooks.start_calls, [])
        self.assertEqual(self.hooks.start_monitoring_calls, ["XNSE"])
        state = self.store.session_state("XNSE", "2026-11-30")
        self.assertEqual(state["activation_mode"], "monitoring")
        self.assertEqual(state["authorization_id"], "")

        # A later tick must supervise the monitoring lease, not stop it for the
        # missing financial grant.
        supervised = orchestrator.tick(ist(2026, 11, 30, 10, 0))
        self.assertEqual(
            supervised.exchanges[0]["lifecycle"], Lifecycle.MONITORING.value
        )
        self.assertEqual(self.hooks.stop_calls, [])
        self.assertEqual(self.hooks.start_calls, [])
        self.assertEqual(self.hooks.start_monitoring_calls, ["XNSE"])

    def test_late_authorization_activates_without_repeating_premarket(self) -> None:
        self.hooks.authorized = False
        orchestrator = self.orchestrator()
        blocked = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        self.assertEqual(
            blocked.exchanges[0]["lifecycle"],
            Lifecycle.AWAITING_AUTHORIZATION.value,
        )
        self.hooks.authorized = True
        activated = orchestrator.tick(ist(2026, 11, 30, 10, 0))
        self.assertEqual(activated.exchanges[0]["lifecycle"], Lifecycle.ACTIVE.value)
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])
        # Readiness is re-probed after the grant arrives; premarket and the
        # runtime start are not repeated.
        self.assertEqual(self.hooks.market_open_calls, ["XNSE", "XNSE"])
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        self.assertTrue(activated.exchanges[0]["financial_execution_ready"])

    def test_open_after_target_activates_once(self) -> None:
        orchestrator = self.orchestrator()
        first = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        self.assertEqual(first.exchanges[0]["lifecycle"], Lifecycle.ACTIVE.value)
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        second = orchestrator.tick(ist(2026, 11, 30, 9, 36))
        self.assertEqual(second.exchanges[0]["lifecycle"], Lifecycle.ACTIVE.value)
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        self.assertEqual(self.hooks.market_open_calls, ["XNSE"])

    def test_open_before_target_does_not_activate(self) -> None:
        orchestrator = self.orchestrator()
        result = orchestrator.tick(ist(2026, 11, 30, 9, 20))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.PREPARED.value)
        self.assertEqual(self.hooks.start_calls, [])

    def test_market_open_check_retries_but_never_starts_when_unready(self) -> None:
        self.hooks.market_open_ready = False
        orchestrator = self.orchestrator()
        first = orchestrator.tick(ist(2026, 11, 30, 9, 35))
        self.assertEqual(first.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        second = orchestrator.tick(ist(2026, 11, 30, 9, 36))
        self.assertEqual(second.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        self.assertEqual(self.hooks.start_calls, [])
        self.assertEqual(len(self.hooks.market_open_calls), 2)

    def test_late_start_is_refused(self) -> None:
        orchestrator = self.orchestrator()
        result = orchestrator.tick(ist(2026, 11, 30, 15, 20))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.CLOSED.value)
        self.assertEqual(self.hooks.start_calls, [])
        self.assertEqual(self.hooks.market_open_calls, [])

    def test_market_close_stops_and_reconciles_once(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 11, 0))
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        closed = orchestrator.tick(ist(2026, 11, 30, 15, 31))
        self.assertEqual(closed.exchanges[0]["lifecycle"], Lifecycle.RECONCILED.value)
        self.assertEqual(len(self.hooks.stop_calls), 1)
        self.assertEqual(self.hooks.reconcile_calls, ["XNSE"])
        again = orchestrator.tick(ist(2026, 11, 30, 15, 32))
        self.assertEqual(again.exchanges[0]["lifecycle"], Lifecycle.RECONCILED.value)
        self.assertEqual(len(self.hooks.stop_calls), 1)
        self.assertEqual(self.hooks.reconcile_calls, ["XNSE"])
        reconciliation_events = [
            event
            for event in self.store.session_events(exchange="XNSE")
            if event["kind"] == "reconciliation"
        ]
        self.assertEqual(len(reconciliation_events), 1)

    def test_restart_does_not_duplicate_activation(self) -> None:
        first = self.orchestrator()
        first.tick(ist(2026, 11, 30, 11, 0))
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        restarted = self.orchestrator()
        result = restarted.tick(ist(2026, 11, 30, 11, 5))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.ACTIVE.value)
        self.assertEqual(self.hooks.start_calls, ["XNSE"])

    def test_restart_after_stop_reconciles_the_persisted_day(self) -> None:
        first = self.orchestrator()
        first.tick(ist(2026, 11, 30, 11, 0))
        restarted = self.orchestrator()
        result = restarted.tick(ist(2026, 11, 30, 15, 31))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.RECONCILED.value)
        self.assertEqual(len(self.hooks.stop_calls), 1)

    def test_duplicate_premarket_is_not_replayed(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 9, 5))
        orchestrator.tick(ist(2026, 11, 30, 9, 6))
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])

    def test_blocked_premarket_is_not_silently_retried(self) -> None:
        self.hooks.premarket_ready = False
        orchestrator = self.orchestrator()
        first = orchestrator.tick(ist(2026, 11, 30, 9, 5))
        self.assertEqual(first.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        second = orchestrator.tick(ist(2026, 11, 30, 9, 6))
        self.assertEqual(second.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        self.assertEqual(self.hooks.premarket_calls, ["XNSE"])

    def test_halt_stops_and_reopening_reactivates(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 10, 0))
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        halt = SessionNotice(
            notice_id="halt-xnse",
            exchange="XNSE",
            trading_date=ist(2026, 11, 30, 0, 0).date(),
            kind=NoticeKind.TEMPORARILY_HALTED,
            source="exchange notice test",
            observed_at=ist(2026, 11, 30, 10, 30),
        )
        self.store.save_session_notice(halt)
        halted = orchestrator.tick(ist(2026, 11, 30, 10, 35))
        self.assertEqual(halted.exchanges[0]["lifecycle"], Lifecycle.HALTED.value)
        self.assertEqual(len(self.hooks.stop_calls), 1)
        self.store.revoke_session_notice(
            halt.notice_id, now=ist(2026, 11, 30, 10, 45), reason="reopened"
        )
        reopened = orchestrator.tick(ist(2026, 11, 30, 11, 0))
        self.assertEqual(reopened.exchanges[0]["lifecycle"], Lifecycle.ACTIVE.value)
        self.assertEqual(len(self.hooks.start_calls), 2)

    def test_supervision_reports_a_lost_lease(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 11, 0))
        self.hooks.runtime_valid = False
        result = orchestrator.tick(ist(2026, 11, 30, 11, 1))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)
        self.assertIn("lease", result.exchanges[0]["reason"])

    def test_exchanges_are_independent(self) -> None:
        other = _Hooks(authorized=False)
        nse = SessionOrchestrator(
            self.store, exchanges=["XNSE"], hooks=self.hooks.hooks()
        )
        bse = SessionOrchestrator(self.store, exchanges=["XBOM"], hooks=other.hooks())
        nse.tick(ist(2026, 11, 30, 11, 0))
        bse.tick(ist(2026, 11, 30, 11, 0))
        self.assertEqual(self.hooks.start_calls, ["XNSE"])
        self.assertEqual(other.start_calls, [])
        self.assertEqual(
            self.store.session_state("XBOM", "2026-11-30")["lifecycle"],
            Lifecycle.AWAITING_AUTHORIZATION.value,
        )
        self.assertEqual(
            self.store.session_state("XNSE", "2026-11-30")["lifecycle"],
            Lifecycle.ACTIVE.value,
        )

    def test_zero_order_session_records_reconciliation_counts(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 11, 0))
        result = orchestrator.tick(ist(2026, 11, 30, 15, 31))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.RECONCILED.value)
        actions = {
            row["action"]
            for row in self.store.session_actions(exchange="XNSE")
        }
        self.assertIn("reconcile", actions)
        self.assertEqual(self.hooks.reconcile_calls, ["XNSE"])
        events = self.store.session_events(exchange="XNSE")
        kinds = {row["kind"] for row in events}
        self.assertIn("reconciliation", kinds)

    def test_missing_hooks_fail_closed(self) -> None:
        orchestrator = SessionOrchestrator(self.store, exchanges=["XNSE"])
        result = orchestrator.tick(ist(2026, 11, 30, 9, 5))
        self.assertEqual(result.exchanges[0]["lifecycle"], Lifecycle.BLOCKED.value)

    def test_market_status_change_is_audited(self) -> None:
        orchestrator = self.orchestrator()
        orchestrator.tick(ist(2026, 11, 30, 9, 5))
        orchestrator.tick(ist(2026, 11, 30, 9, 20))
        kinds = [
            row["kind"]
            for row in self.store.session_events(exchange="XNSE")
        ]
        self.assertIn("market_state", kinds)

    def test_tick_requires_a_timezone_aware_clock(self) -> None:
        orchestrator = self.orchestrator()
        with self.assertRaises(ValueError):
            orchestrator.tick(datetime(2026, 11, 30, 9, 5))


if __name__ == "__main__":
    unittest.main()

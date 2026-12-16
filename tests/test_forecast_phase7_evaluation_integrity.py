"""Phase 7 evaluation-integrity and point-in-time data regression tests."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    sessions_between,
)
from novacontrol.novamarket.forecasting.data_foundation.corporate_action_registry import (
    CorporateActionLedger,
    ReviewStatus,
)
from novacontrol.novamarket.forecasting.data_foundation.corporate_actions import (
    ConflictingCorporateActionError,
    CorporateAction,
    InvalidCorporateActionError,
    RawBar,
    adjust_bars,
    adjust_bars_as_of,
    dividend_price_factor,
    make_cash_dividend_action,
)
from novacontrol.novamarket.forecasting.data_foundation.dividends import (
    ConflictingDividendError,
    DividendRecord,
    InvalidDividendError,
    aggregate_dividend_records,
    build_dividend_actions,
    parse_dividend_amount,
)
from novacontrol.novamarket.forecasting.data_foundation.feasibility import (
    build_feasibility_report,
)
from novacontrol.novamarket.forecasting.data_foundation.features import (
    FEATURES,
    WARMUP_BARS,
    build_features,
    sanitize_feature_values,
)
from novacontrol.novamarket.forecasting.data_foundation.holdout import (
    HoldoutReservation,
    HoldoutStatus,
    build_phase7_split_manifest,
    reserve_holdout,
)
from novacontrol.novamarket.forecasting.data_foundation.universe import (
    ListingDateStatus,
    SuspensionPeriod,
    SymbolPeriod,
    UniverseStatus,
)
from novacontrol.novamarket.forecasting.data_foundation.universe_history import (
    SymbolChange,
    UniverseHistory,
    UniverseRecord,
    UniverseVerification,
)

HERE = Path(__file__).resolve().parents[1]
ARTIFACTS = HERE / "tmp" / "forecast_phase7_evaluation_integrity"
PHASE6 = HERE / "tmp" / "forecast_phase6_data_foundation"
PHASE5 = HERE / "tmp" / "forecast_autonomous_improvement"


def _bar(
    day: date,
    close: float,
    instrument: str = "XNSE:TEST",
    *,
    volume: float = 1000.0,
) -> RawBar:
    return RawBar(
        instrument_id=instrument,
        session_date=day,
        open=close,
        high=close * 1.01,
        low=close * 0.99,
        close=close,
        volume=volume,
    )


def _action(**overrides) -> CorporateAction:
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "action_type": "split",
        "ex_date": date(2026, 2, 2),
        "price_factor": 2.0,
        "terms": "2:1 split",
        "source": "official exchange record",
        "verified": True,
        "announcement_reference": "REF-1",
    }
    values.update(overrides)
    return CorporateAction(**values)


def _dividend_record(**overrides) -> DividendRecord:
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "ex_date": date(2026, 2, 2),
        "amount": 2.0,
        "subject": "Dividend - Rs 2 Per Share",
        "source": "NSE corporate actions API",
        "source_url": "https://example.test/nse-ca",
        "retrieved_at": "2026-12-15T00:00:00Z",
        "isin": "INE000A01000",
        "record_date": date(2026, 2, 2),
        "verified": True,
        "announcement_reference": "NSE CA TEST 02-Feb-2026",
        "source_sha256": "abc",
    }
    values.update(overrides)
    return DividendRecord(**values)


def _record(**overrides) -> UniverseRecord:
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "isin": "INE000A01000",
        "name": "Test Ltd",
        "listing_date": date(2026, 1, 5),
        "listing_date_status": ListingDateStatus.OFFICIAL,
        "delisting_date": None,
        "status": UniverseStatus.CURRENT,
        "first_observed_session": date(2026, 1, 5),
        "suspension_periods": (),
        "symbol_history": (),
        "source": "official exchange master",
        "source_url": "https://example.test/master",
        "retrieved_at": "2026-12-15T00:00:00Z",
        "verification": UniverseVerification.OFFICIAL,
        "modeled": True,
    }
    values.update(overrides)
    return UniverseRecord(**values)


# ---------------------------------------------------------------------------
# Corporate actions and dividends
# ---------------------------------------------------------------------------


def test_dividend_factor_volume_preservation_and_split_combination():
    assert dividend_price_factor(100.0, 2.0) == pytest.approx(100.0 / 98.0)
    for previous, amount in ((0.0, 1.0), (-1.0, 1.0), (100.0, 0.0), (100.0, 100.0)):
        with pytest.raises(InvalidCorporateActionError):
            dividend_price_factor(previous, amount)

    dividend = make_cash_dividend_action(
        instrument_id="XNSE:TEST",
        exchange="XNSE",
        ex_date=date(2026, 2, 2),
        dividend_amount=2.0,
        previous_close=100.0,
        terms="cash dividend Rs 2 per share",
        source="official exchange record",
        verified=True,
    )
    assert dividend.action_type == "cash_dividend"
    assert dividend.volume_factor == 1.0
    bars = [_bar(date(2026, 1, 30), 100.0), _bar(date(2026, 2, 2), 100.0)]
    adjusted = adjust_bars(bars, [dividend])
    assert adjusted[0].close == pytest.approx(98.0)
    assert adjusted[0].volume == pytest.approx(1000.0)
    assert adjusted[0].raw.close == 100.0
    assert adjusted[1].close == pytest.approx(100.0)
    assert adjusted[1].volume == pytest.approx(1000.0)

    split = _action()
    combined = adjust_bars(bars, [split, dividend])
    assert combined[0].close == pytest.approx(49.0)
    assert combined[0].volume == pytest.approx(2000.0)
    assert combined[0].factor == pytest.approx(2.0 * 100.0 / 98.0)
    assert adjust_bars(bars, [split, dividend]) == combined


def test_adjust_bars_as_of_excludes_future_actions_and_bars():
    action = _action()
    bars = [
        _bar(date(2026, 1, 30), 100.0),
        _bar(date(2026, 2, 2), 50.0),
        _bar(date(2026, 2, 3), 52.0),
    ]
    before = adjust_bars_as_of(bars, [action], date(2026, 1, 30))
    assert len(before) == 1
    assert before[0].factor == 1.0
    assert before[0].close == pytest.approx(100.0)
    on_ex = adjust_bars_as_of(bars, [action], date(2026, 2, 2))
    assert len(on_ex) == 2
    assert on_ex[0].close == pytest.approx(50.0)
    assert on_ex[1].close == pytest.approx(50.0)
    with pytest.raises(TypeError):
        adjust_bars_as_of(bars, [action], "2026-02-02")  # type: ignore[arg-type]


def test_corporate_action_ledger_duplicate_conflict_correction_and_effective_read():
    ledger = CorporateActionLedger()
    action = _action()
    first = ledger.add(
        action,
        status=ReviewStatus.VERIFIED,
        reviewed_at="2026-12-15T00:00:00Z",
        reviewer="test",
        note="initial",
    )
    replay = ledger.add(
        action,
        status=ReviewStatus.VERIFIED,
        reviewed_at="2026-12-15T00:00:00Z",
        reviewer="test",
        note="replay",
    )
    assert replay == first
    with pytest.raises(ConflictingCorporateActionError):
        ledger.add(
            _action(price_factor=3.0),
            reviewed_at="2026-12-15T00:00:00Z",
            reviewer="test",
        )
    corrected = ledger.correct(
        action.key,
        _action(price_factor=2.5, terms="corrected 2.5:1 split"),
        reviewed_at="2026-12-15T01:00:00Z",
        reviewer="test",
        note="corrected factor",
    )
    assert corrected.version == 2
    assert ledger.active() == (_action(price_factor=2.5, terms="corrected 2.5:1 split"),)
    assert ledger.effective_as_of(date(2026, 2, 1)) == ()
    assert len(ledger.effective_as_of(date(2026, 2, 2))) == 1
    manifest = ledger.to_manifest()
    assert manifest["manifest_sha256"] == ledger.to_manifest()["manifest_sha256"]
    assert len(manifest["revisions"]) == 2
    assert any(item["status"] == "superseded" for item in manifest["revisions"])


def test_dividend_parse_aggregate_duplicate_and_conflict():
    assert parse_dividend_amount("Interim Dividend - Re 0.80 Per Sh") == pytest.approx(0.8)
    assert parse_dividend_amount("Dividend - Rs 5 Per Share") == pytest.approx(5.0)
    assert parse_dividend_amount("Special Dividend - Rs 2 Per Share") == pytest.approx(2.0)
    for subject in ("Bonus 1:1", "Distribution - Rs 3.60 Per Unit", ""):
        with pytest.raises(InvalidDividendError):
            parse_dividend_amount(subject)

    ordinary = _dividend_record(amount=5.0, subject="Dividend - Rs 5 Per Share")
    special = _dividend_record(amount=2.0, subject="Special Dividend - Rs 2 Per Share")
    duplicate = _dividend_record(amount=5.0, subject="Dividend - Rs 5 Per Share")
    aggregates = aggregate_dividend_records([ordinary, special, duplicate])
    assert len(aggregates) == 1
    assert aggregates[0].amount == pytest.approx(7.0)
    assert len(aggregates[0].components) == 2

    conflict = _dividend_record(
        amount=3.0,
        subject="Dividend - Rs 3 Per Share",
        source="different official source",
    )
    with pytest.raises(ConflictingDividendError):
        aggregate_dividend_records([ordinary, conflict])


def test_build_dividend_actions_dual_listing_and_unresolved_cases():
    bars = [
        _bar(date(2026, 1, 30), 100.0, "XNSE:TEST"),
        _bar(date(2026, 2, 2), 100.0, "XNSE:TEST"),
        _bar(date(2026, 1, 30), 100.0, "XBOM:TEST"),
        _bar(date(2026, 2, 2), 100.0, "XBOM:TEST"),
    ]
    records = [
        _dividend_record(instrument_id="XNSE:TEST", exchange="XNSE"),
        _dividend_record(instrument_id="XBOM:TEST", exchange="XBOM"),
    ]
    actions, report = build_dividend_actions(records, bars)
    assert len(actions) == 2
    assert report["instruments_with_actions"] == 2
    assert report["unresolved"] == []
    assert all(action.volume_factor == 1.0 for action in actions)

    missing = build_dividend_actions(
        [_dividend_record(ex_date=date(2026, 2, 3))], bars
    )
    assert missing[0] == []
    assert missing[1]["unresolved"]
    invalid = build_dividend_actions(
        [_dividend_record(amount=100.0)], bars
    )
    assert invalid[0] == []
    assert invalid[1]["unresolved"]


# ---------------------------------------------------------------------------
# Universe history
# ---------------------------------------------------------------------------


def test_universe_history_effective_reads_coverage_and_manifest():
    records = (
        _record(),
        _record(
            instrument_id="XNSE:NEW",
            isin="INE000A01001",
            listing_date=date(2026, 2, 1),
            first_observed_session=date(2026, 2, 1),
        ),
        _record(
            instrument_id="XNSE:DEL",
            isin="INE000A01002",
            listing_date=date(2026, 1, 5),
            first_observed_session=date(2026, 1, 5),
            status=UniverseStatus.DELISTED,
            delisting_date=date(2026, 3, 2),
        ),
        _record(
            instrument_id="XNSE:SUS",
            isin="INE000A01003",
            suspension_periods=(SuspensionPeriod(date(2026, 2, 10), date(2026, 2, 12)),),
        ),
        _record(
            instrument_id="XNSE:REN",
            isin="INE000A01004",
            symbol_history=(
                SymbolPeriod("OLD", date(2025, 1, 1), date(2026, 2, 1)),
                SymbolPeriod("REN", date(2026, 2, 2)),
            ),
        ),
        _record(
            instrument_id="XBOM:TEST",
            exchange="XBOM",
            isin="INE000A01000",
            listing_date=None,
            listing_date_status=ListingDateStatus.UNKNOWN,
            first_observed_session=date(2026, 1, 5),
            verification=UniverseVerification.BOUNDED,
            modeled=True,
        ),
        _record(
            instrument_id="XNSE:OLD",
            isin=None,
            listing_date=None,
            listing_date_status=ListingDateStatus.UNKNOWN,
            delisting_date=date(2025, 6, 1),
            status=UniverseStatus.DELISTED,
            first_observed_session=None,
            modeled=False,
            verification=UniverseVerification.OFFICIAL,
        ),
    )
    changes = (
        SymbolChange(
            old_symbol="OLD",
            new_symbol="REN",
            effective_date=date(2026, 2, 2),
            company="Test Ltd",
            source="official symbol-change list",
        ),
    )
    history = UniverseHistory(
        records=records,
        symbol_changes=changes,
        snapshot_date=date(2026, 12, 9),
        window_start=date(2025, 10, 29),
        window_end=date(2026, 12, 9),
        limitations=("BSE delisted history unavailable",),
    )
    assert history.eligible(date(2026, 1, 4)) == []
    assert {item.instrument_id for item in history.eligible(date(2026, 1, 5))} == {
        "XNSE:TEST",
        "XNSE:DEL",
        "XNSE:SUS",
        "XNSE:REN",
        "XBOM:TEST",
    }
    assert history.eligible(date(2026, 2, 1)) == history.eligible(date(2026, 2, 1))
    assert history.index()["XNSE:NEW"].eligibility(date(2026, 1, 31)).eligible is False
    assert history.index()["XNSE:DEL"].eligibility(date(2026, 3, 2)).eligible is False
    assert history.index()["XNSE:SUS"].eligibility(date(2026, 2, 10)).eligible is False
    assert history.index()["XNSE:SUS"].eligibility(date(2026, 2, 13)).eligible is True
    assert history.index()["XNSE:REN"].symbol_at(date(2026, 2, 1)) == "OLD"
    assert history.index()["XNSE:REN"].symbol_at(date(2026, 2, 2)) == "REN"
    assert history.index()["XBOM:TEST"].eligibility(date(2026, 1, 5)).uncertainty is True
    violations = history.find_lookahead_violations(
        [
            ("XNSE:NEW", date(2026, 1, 31)),
            ("XNSE:DEL", date(2026, 3, 2)),
            ("XNSE:MISSING", date(2026, 1, 5)),
        ]
    )
    assert {item.reason for item in violations} == {
        "before_listing",
        "after_delisting",
        "instrument_not_in_universe",
    }
    coverage = history.coverage()
    assert coverage["total_records"] == 7
    assert coverage["modeled_instruments"] == 6
    assert coverage["metadata_only_records"] == 1
    assert coverage["delisted_records"] == 2
    assert coverage["delisted_with_price_history"] == 1
    assert coverage["dual_listed_records"] == 2
    assert coverage["relevant_symbol_changes"] == 1
    assert coverage["is_point_in_time_complete"] is False
    assert coverage["survivorship_bias"] is True
    manifest = history.to_manifest()
    assert manifest["manifest_sha256"] == history.to_manifest()["manifest_sha256"]
    assert len(manifest["records"]) == 7


def test_universe_history_rejects_invalid_ranges_and_duplicates():
    with pytest.raises(ValueError):
        _record(status=UniverseStatus.DELISTED)
    with pytest.raises(ValueError):
        _record(
            listing_date=date(2026, 3, 1),
            status=UniverseStatus.DELISTED,
            delisting_date=date(2026, 2, 1),
        )
    with pytest.raises(ValueError):
        SuspensionPeriod(date(2026, 2, 2), date(2026, 2, 1))
    with pytest.raises(ValueError):
        SymbolChange("SAME", "SAME", date(2026, 2, 2), "Test", "official")
    with pytest.raises(ValueError):
        UniverseHistory(
            records=(_record(), _record()),
            symbol_changes=(),
            snapshot_date=date(2026, 12, 9),
            window_start=date(2025, 10, 29),
            window_end=date(2026, 12, 9),
        )
    with pytest.raises(ValueError):
        UniverseHistory(
            records=(_record(),),
            symbol_changes=(),
            snapshot_date=date(2026, 12, 9),
            window_start=date(2026, 12, 9),
            window_end=date(2025, 10, 29),
        )


# ---------------------------------------------------------------------------
# Holdout and feasibility
# ---------------------------------------------------------------------------


def test_holdout_reservation_status_and_contamination_guard():
    no_sessions = reserve_holdout(
        name="short_1_session",
        horizon_sessions=1,
        available_sessions=(),
        latest_verified_session=date(2026, 12, 9),
        source="test",
    )
    assert no_sessions.status is HoldoutStatus.NOT_YET_EVALUABLE
    assert no_sessions.reserved_start_date == date(2026, 12, 10)
    assert no_sessions.available_sessions == 0

    four = sessions_between(date(2026, 12, 10), date(2026, 12, 15), "XNSE")
    assert len(four) == 4
    not_enough = reserve_holdout(
        name="long_5_sessions",
        horizon_sessions=5,
        available_sessions=four,
        latest_verified_session=date(2026, 12, 9),
        source="test",
    )
    assert not_enough.status is HoldoutStatus.NOT_YET_EVALUABLE
    assert not_enough.available_sessions == 4

    six = sessions_between(date(2026, 12, 10), date(2026, 12, 17), "XNSE")
    assert len(six) >= 6
    available = reserve_holdout(
        name="long_5_sessions",
        horizon_sessions=5,
        available_sessions=six,
        latest_verified_session=date(2026, 12, 9),
        source="test",
    )
    assert available.status is HoldoutStatus.AVAILABLE
    assert available.reserved_end_date == six[5]

    boundaries = {
        "short_1_session": (date(2026, 9, 2), date(2026, 10, 21)),
        "medium_3_sessions": (date(2026, 9, 1), date(2026, 10, 19)),
        "long_5_sessions": (date(2026, 8, 31), date(2026, 10, 15)),
    }
    manifest = build_phase7_split_manifest(
        latest_verified_session=date(2026, 12, 9),
        phase6_boundaries=boundaries,
        dataset_content_sha256="a" * 64,
        feature_names_sha256="b" * 64,
        created_at="2026-12-15T00:00:00Z",
    )
    assert manifest.phase6_holdout_reused is True
    assert all(
        reservation.status is HoldoutStatus.NOT_YET_EVALUABLE
        for reservation in manifest.holdout_reservations
    )
    assert manifest.manifest_sha256() == manifest.manifest_sha256()
    manifest.assert_holdout_untouched([date(2026, 9, 15)])
    with pytest.raises(ValueError):
        manifest.assert_holdout_untouched([date(2026, 10, 21)])
    with pytest.raises(ValueError):
        manifest.assert_holdout_untouched([date(2026, 12, 10)])
    manifest.assert_holdout_untouched(
        [date(2026, 10, 21)], include_phase6_reused=False
    )
    with pytest.raises(ValueError):
        HoldoutReservation(
            name="bad",
            horizon_sessions=1,
            reserved_start_date=date(2026, 12, 9),
            latest_verified_session=date(2026, 12, 9),
            status=HoldoutStatus.NOT_YET_EVALUABLE,
            reason="bad",
            minimum_required_sessions=2,
        )


def test_feasibility_report_is_disabled_and_documents_limits():
    report = build_feasibility_report()
    assert report["integration_enabled"] is False
    assert report["decision"] == "DISABLED"
    assert report["fundamentals"]["available"] is False
    assert report["news"]["available"] is False
    assert report["feature_names_added"] == []
    assert report["no_paid_credentials"] is True
    assert report["no_scraping_violation"] is True
    assert report["fundamentals"]["sources"]
    assert report["news"]["sources"]
    assert any("look-ahead" in item for item in report["fundamentals"]["limitations"])
    assert any("look-ahead" in item for item in report["news"]["limitations"])


# ---------------------------------------------------------------------------
# Feature quality
# ---------------------------------------------------------------------------


def _synthetic_panel() -> pd.DataFrame:
    days = sessions_between(date(2026, 1, 1), date(2026, 12, 31), "XNSE")[:80]
    rows: list[dict[str, object]] = []
    for offset, instrument in enumerate(("XNSE:AAA", "XNSE:BBB")):
        close = 100.0 + offset * 20.0
        for index, day in enumerate(days):
            close *= 1.0 + (0.002 if index % 3 else -0.001)
            rows.append(
                {
                    "instrument": instrument,
                    "date": day.isoformat(),
                    "open": close * 0.999,
                    "high": close * 1.01,
                    "low": close * 0.99,
                    "close": close,
                    "volume": 10000.0 + index * 10.0,
                }
            )
    return pd.DataFrame(rows)


def test_feature_quality_atr14_ret60_formulas_and_prefix_invariance():
    panel = _synthetic_panel()
    built = build_features(panel.copy())
    sanitized = sanitize_feature_values(built.copy())
    assert sanitized[FEATURES].notna().all().all()
    assert built.loc[built["bar_index"] == WARMUP_BARS, "sma60_slope20"].isna().all()
    assert sanitized.loc[sanitized["bar_index"] == WARMUP_BARS, "sma60_slope20"].eq(0.0).all()

    own = panel[panel["instrument"] == "XNSE:AAA"].sort_values("date").reset_index(drop=True)
    row = built[(built["instrument"] == "XNSE:AAA") & (built["bar_index"] == 60)].iloc[0]
    assert row["ret60"] == pytest.approx(own.loc[60, "close"] / own.loc[0, "close"] - 1.0)
    previous = own["close"].shift(1)
    true_range = pd.concat(
        [
            own["high"] - own["low"],
            (own["high"] - previous).abs(),
            (own["low"] - previous).abs(),
        ],
        axis=1,
    ).max(axis=1)
    expected_atr = true_range.iloc[47:61].mean() / own.loc[60, "close"]
    assert row["atr14_pct"] == pytest.approx(expected_atr)

    cutoff = own.loc[70, "date"]
    truncated = sanitize_feature_values(build_features(panel[panel["date"] <= cutoff].copy()))
    full_cut = sanitized[sanitized["date"] == cutoff][["instrument", "date", "atr14_pct", "ret60"]]
    trunc_cut = truncated[truncated["date"] == cutoff][["instrument", "date", "atr14_pct", "ret60"]]
    merged = full_cut.merge(trunc_cut, on=["instrument", "date"], suffixes=("_full", "_trunc"))
    for feature in ("atr14_pct", "ret60"):
        np.testing.assert_allclose(
            merged[f"{feature}_full"].to_numpy(dtype=float),
            merged[f"{feature}_trunc"].to_numpy(dtype=float),
            rtol=1e-10,
            atol=1e-10,
        )


def test_feature_quality_raw_action_jump_is_removed_by_adjustment():
    days = sessions_between(date(2026, 1, 1), date(2026, 12, 31), "XNSE")[:80]
    ex_date = days[65]
    raw_rows: list[dict[str, object]] = []
    adjusted_rows: list[dict[str, object]] = []
    for offset, instrument in enumerate(("XNSE:AAA", "XNSE:BBB")):
        base = 100.0 + offset * 50.0
        for index, day in enumerate(days):
            raw_close = base * (2.0 if index < 65 else 1.0)
            raw_volume = 1000.0 if index < 65 else 2000.0
            raw_rows.append(
                {
                    "instrument": instrument,
                    "date": day.isoformat(),
                    "open": raw_close,
                    "high": raw_close * 1.01,
                    "low": raw_close * 0.99,
                    "close": raw_close,
                    "volume": raw_volume,
                }
            )
            adjusted_rows.append(
                {
                    "instrument": instrument,
                    "date": day.isoformat(),
                    "open": base,
                    "high": base * 1.01,
                    "low": base * 0.99,
                    "close": base,
                    "volume": 2000.0,
                }
            )
    raw_features = build_features(pd.DataFrame(raw_rows))
    adjusted_features = build_features(pd.DataFrame(adjusted_rows))
    raw_ex = raw_features[
        (raw_features["instrument"] == "XNSE:AAA")
        & (raw_features["date"] == ex_date.isoformat())
    ].iloc[0]
    adjusted_ex = adjusted_features[
        (adjusted_features["instrument"] == "XNSE:AAA")
        & (adjusted_features["date"] == ex_date.isoformat())
    ].iloc[0]
    assert raw_ex["ret60"] < -0.4
    assert abs(adjusted_ex["ret60"]) < 0.05
    assert raw_ex["atr14_pct"] > adjusted_ex["atr14_pct"]


# ---------------------------------------------------------------------------
# Saved Phase 7 evidence
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not ARTIFACTS.exists(), reason="Phase 7 generated artifacts are absent")
def test_phase7_dataset_actions_universe_and_holdout_artifacts():
    meta = json.loads((ARTIFACTS / "dataset_meta_v7.json").read_text(encoding="utf-8"))
    quality = json.loads((ARTIFACTS / "data_quality_report_v7.json").read_text(encoding="utf-8"))
    actions = json.loads((ARTIFACTS / "corporate_actions_v7.json").read_text(encoding="utf-8"))
    universe = json.loads((ARTIFACTS / "universe_history_v7.json").read_text(encoding="utf-8"))
    holdout = json.loads((ARTIFACTS / "holdout_manifest_v7.json").read_text(encoding="utf-8"))
    feasibility = json.loads(
        (ARTIFACTS / "fundamentals_news_feasibility_v7.json").read_text(encoding="utf-8")
    )
    assert meta["phase"] == 7
    assert quality["passed"] is True
    assert all(quality["checks"].values())
    assert quality["residual_abnormal_jumps"] == []
    assert actions["counts"]["split_bonus_actions"] == 11
    assert actions["counts"]["dividend_actions"] == 243
    assert actions["counts"]["total_actions"] == 254
    assert actions["counts"]["instruments_with_dividends"] == 141
    assert all(item["supported"] for item in actions["verification"])
    assert universe["coverage"]["modeled_instruments"] == 150
    assert universe["coverage"]["metadata_only_records"] == 416
    assert universe["coverage"]["delisted_in_window"] == 0
    assert universe["coverage"]["dual_listed_records"] == 98
    assert universe["coverage"]["is_point_in_time_complete"] is False
    assert universe["lookahead_violations"] == []
    assert holdout["new_holdout"]["status"] == "NOT_YET_EVALUABLE"
    assert holdout["new_holdout"]["evaluated"] is False
    assert holdout["new_holdout"]["used_for_model_selection"] is False
    assert holdout["phase6_holdout_reused"] is True
    assert feasibility["integration_enabled"] is False

    dataset = np.load(ARTIFACTS / "dataset_v7.npz", allow_pickle=False)
    arrays = {key: dataset[key] for key in dataset.files}
    digest = hashlib.sha256()
    digest.update("|".join(FEATURES).encode("utf-8"))
    for key in sorted(arrays):
        digest.update(key.encode("utf-8"))
        digest.update(np.ascontiguousarray(arrays[key]).tobytes())
    assert digest.hexdigest() == meta["hashes"]["dataset_content_sha256"]
    assert hashlib.sha256((ARTIFACTS / "dataset_v7.npz").read_bytes()).hexdigest() == (
        meta["hashes"]["dataset_file_sha256"]
    )
    for horizon in ("short_1_session", "medium_3_sessions", "long_5_sessions"):
        detail = meta["horizons"][horizon]
        assert detail["split_audit"]["passed"] is True
        assert detail["label_audit"]["passed"] is True
        assert detail["label_audit"]["error_count"] == 0
        assert detail["missing_target_breakdown"]["target_session_bar_missing"] == 0


@pytest.mark.skipif(
    not (ARTIFACTS / "feature_quality_report_v7.json").exists()
    or not (ARTIFACTS / "baseline_results_v7.json").exists(),
    reason="Phase 7 feature or baseline artifacts are absent",
)
def test_phase7_feature_quality_and_baseline_artifacts():
    feature = json.loads(
        (ARTIFACTS / "feature_quality_report_v7.json").read_text(encoding="utf-8")
    )
    assert all(feature["checks"].values())
    assert feature["summary"]["features_removed_for_psi"] == []
    assert feature["summary"]["targets_final_classification"] == {
        "atr14_pct": "Genuine regime-sensitive drift",
        "ret60": "Genuine regime-sensitive drift",
    }
    for item in feature["investigations"]:
        assert item["recomputation"]["passed"] is True
        assert item["raw_vs_adjusted"]["unexplained_changed_rows"] == 0
        assert item["prefix_invariance"]["passed"] is True
    for horizon in feature["horizons"].values():
        assert "train vs validation" in horizon["method"]

    baseline = json.loads((ARTIFACTS / "baseline_results_v7.json").read_text(encoding="utf-8"))
    assert baseline["protocol"]["holdout_evaluated"] is False
    assert baseline["protocol"]["holdout_status"] == "NOT_YET_EVALUABLE"
    for horizon in ("short_1_session", "medium_3_sessions", "long_5_sessions"):
        detail = baseline["horizons"][horizon]
        assert detail["holdout_evaluated"] is False
        assert detail["split_counts"]["holdout"] == "NOT_EVALUATED"
        assert list(detail["splits"].keys()) == ["validation"]
        assert len(detail["splits"]["validation"]["models"]) == 12
        assert detail["acceptance"]["forecasting_performance_verdict"] == "FAIL"
        assert detail["acceptance"]["any_model_meets_research_target"] is False
        assert detail["acceptance"]["any_model_meets_strict_target"] is False
        for record in detail["splits"]["validation"]["models"].values():
            assert record["metrics"]["coverage"] == 1.0
            assert record["metrics"]["abstentions"] == 0
            assert all(
                value is True
                for value in record["consistency"].values()
                if isinstance(value, bool)
            )
            assert "weighted_precision" in record["metrics"]
            assert "weighted_recall" in record["metrics"]
            assert {"tp", "tn", "fp", "fn"} <= set(record["binary_up_down_metrics"])
            assert len(record["per_instrument"]) == 150
            assert record["regime_metrics"]
            assert "cluster_bootstrap_date" in record
            assert "cluster_bootstrap_instrument" in record


@pytest.mark.skipif(not ARTIFACTS.exists(), reason="Phase 7 generated artifacts are absent")
def test_phase7_source_provenance_and_phase6_evidence_unchanged():
    fetch = json.loads((ARTIFACTS / "source_fetch_manifest.json").read_text(encoding="utf-8"))
    assert fetch["sources"]["nse_corporate_actions_window"]["http_status"] == 200
    assert fetch["sources"]["nse_delisted"]["http_status"] == 200
    assert fetch["sources"]["nse_symbol_changes"]["http_status"] == 200
    assert fetch["sources"]["bse_scrip_master"]["http_status"] == 200
    assert fetch["sources"]["bse_corporate_actions_window"]["http_status"] == 403
    assert fetch["sources"]["bse_delisted_scrips"]["http_status"] == 403
    actions = json.loads((ARTIFACTS / "corporate_actions_v7.json").read_text(encoding="utf-8"))
    assert actions["source"]["sha256"] == fetch["sources"]["nse_corporate_actions_window"]["sha256"]
    assert actions["ledger"]["manifest_sha256"]
    records = json.loads((ARTIFACTS / "dividend_records_v7.json").read_text(encoding="utf-8"))
    nestle = [
        item
        for item in records["aggregates"]
        if item["instrument_id"] == "XNSE:NESTLEIND" and item["ex_date"] == "2026-07-10"
    ]
    assert len(nestle) == 1
    assert nestle[0]["amount"] == pytest.approx(7.0)
    assert len(nestle[0]["components"]) == 2

    if (PHASE6 / "dataset.npz").exists():
        assert hashlib.sha256((PHASE6 / "dataset.npz").read_bytes()).hexdigest() == (
            "fbe32f629ace5950e036afee79168e1079b7de147cd35f12d136baaa3902bc67"
        )
    if (PHASE5 / "dataset.npz").exists():
        assert hashlib.sha256((PHASE5 / "dataset.npz").read_bytes()).hexdigest() == (
            "8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f"
        )

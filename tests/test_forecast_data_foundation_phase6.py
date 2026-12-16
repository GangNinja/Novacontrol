"""Phase 6 historical data foundation regression tests.

Covers verified calendar, corporate-action adjustment, point-in-time universe
bounding, quality/effective reads, label integrity, leakage-safe features,
chronological splits, cluster-aware evaluation helpers, fixed baselines and
the saved Phase 6 evidence artifacts.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from novacontrol.novamarket.forecasting.data_foundation.baselines import (
    majority_label,
    majority_predictions,
    nm06_label,
    persistence_label,
    sma20_label,
)
from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    CalendarCoverageError,
    UnknownExchangeError,
    UnknownSessionError,
    audit_instrument_calendar,
    audit_session_completeness,
    calendar_metadata,
    exchange_for_instrument,
    is_session,
    local_session_date,
    next_session,
    normalize_exchange,
    previous_session,
    session_lag,
    sessions_between,
    shift_sessions,
)
from novacontrol.novamarket.forecasting.data_foundation.corporate_actions import (
    ConflictingCorporateActionError,
    CorporateAction,
    DuplicateCorporateActionError,
    InvalidBarError,
    InvalidCorporateActionError,
    RawBar,
    UnverifiedCorporateActionError,
    adjust_bars,
    cumulative_factor,
    detect_price_jumps,
    reconcile_price_jumps,
    validate_action_set,
    verify_action_against_prices,
)
from novacontrol.novamarket.forecasting.data_foundation.evaluation_helpers import (
    cluster_bootstrap_metrics,
    ninety_ninety_summary,
    summarize_group_accuracy,
)
from novacontrol.novamarket.forecasting.data_foundation.features import (
    FEATURE_GROUPS,
    FEATURES,
    add_market_regime,
    build_features,
    sanitize_feature_values,
)
from novacontrol.novamarket.forecasting.data_foundation.labels import (
    CLASS_NAMES,
    LabeledRow,
    LabelSpec,
    audit_labeled_rows,
    classify_return,
    label_codes,
    target_session,
)
from novacontrol.novamarket.forecasting.data_foundation.quality import (
    HistoricalBarRecord,
    QualityStatus,
    assess_quality,
    canonical_effective_hash,
    detect_abnormal_jumps,
    detect_stale_records,
    effective_read,
    validate_ohlcv_values,
)
from novacontrol.novamarket.forecasting.data_foundation.splits import (
    SplitSpec,
    chronological_split_indices,
    split_audit,
)
from novacontrol.novamarket.forecasting.data_foundation.universe import (
    InstrumentListing,
    ListingDateStatus,
    PointInTimeUniverse,
    SuspensionPeriod,
    SymbolPeriod,
    UniverseStatus,
    eligibility_decision,
    symbol_at,
)
from novacontrol.novamarket.forecasting.estimators import MODEL_IDS
from novacontrol.novamarket.forecasting.evaluation import (
    ABSTAIN,
    CLASSES,
    consistency_checks,
    evaluate_predictions,
)
from novacontrol.novamarket.forecasting.models import ForecastPolicy

HERE = Path(__file__).resolve().parents[1]
ARTIFACTS = HERE / "tmp" / "forecast_phase6_data_foundation"
PHASE5 = HERE / "tmp" / "forecast_autonomous_improvement"


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------


def test_calendar_verified_dates_special_sessions_and_coverage():
    assert is_session("XNSE", date(2026, 1, 1)) is True
    assert is_session("XNSE", date(2026, 1, 15)) is False
    assert is_session("XNSE", date(2026, 1, 26)) is False
    assert is_session("XNSE", date(2026, 11, 8)) is True  # Sunday Muhurat
    assert is_session("XBOM", date(2026, 11, 8)) is True
    assert is_session("XNSE", date(2025, 10, 21)) is True  # 2025 Muhurat
    assert is_session("XNSE", date(2026, 11, 7)) is False
    assert is_session("XNSE", date(2026, 11, 9)) is True

    with pytest.raises(UnknownExchangeError):
        is_session("XNYS", date(2026, 1, 2))
    with pytest.raises(CalendarCoverageError):
        is_session("XNSE", date(2024, 12, 31))
    with pytest.raises(CalendarCoverageError):
        is_session("XNSE", date(2027, 1, 1))
    with pytest.raises(TypeError):
        is_session("XNSE", datetime(2026, 1, 2, 10, 0))

    sessions = sessions_between(date(2025, 10, 29), date(2026, 12, 9), "XNSE")
    assert len(sessions) == 275
    assert sessions[0] == date(2025, 10, 29)
    assert sessions[-1] == date(2026, 12, 9)
    assert date(2026, 11, 8) in sessions
    assert date(2026, 1, 15) not in sessions
    assert "Official NSE and BSE bhavcopy" in " ".join(calendar_metadata()["sources"])


def test_calendar_session_shifts_skip_holidays_and_cover_special_session():
    assert target_session(date(2026, 1, 14), 1, "XNSE") == date(2026, 1, 16)
    assert target_session(date(2026, 11, 6), 1, "XNSE") == date(2026, 11, 8)
    assert target_session(date(2026, 11, 8), 1, "XNSE") == date(2026, 11, 9)
    assert next_session(date(2026, 1, 14), "XNSE") == date(2026, 1, 16)
    assert previous_session(date(2026, 1, 16), "XNSE") == date(2026, 1, 14)
    assert shift_sessions(date(2026, 11, 6), 1, "XNSE") == date(2026, 11, 8)
    assert shift_sessions(date(2026, 11, 8), -1, "XNSE") == date(2026, 11, 6)
    assert session_lag(date(2026, 1, 14), date(2026, 1, 16), "XNSE") == 1
    assert session_lag(date(2026, 1, 16), date(2026, 1, 14), "XNSE") == -1
    assert sessions_between(date(2026, 1, 14), date(2026, 1, 16), "XNSE") == [
        date(2026, 1, 14),
        date(2026, 1, 16),
    ]
    with pytest.raises(UnknownSessionError):
        shift_sessions(date(2026, 1, 15), 1, "XNSE")
    with pytest.raises(UnknownSessionError):
        session_lag(date(2026, 1, 15), date(2026, 1, 16), "XNSE")
    with pytest.raises(ValueError):
        next_session(date(2026, 1, 14), "XNSE", count=0)
    with pytest.raises(ValueError):
        target_session(date(2026, 1, 14), 0, "XNSE")


def test_calendar_timezone_and_instrument_mapping():
    assert local_session_date(
        datetime(2026, 1, 1, 20, 0, tzinfo=UTC), "XNSE"
    ) == date(2026, 1, 2)
    assert local_session_date(
        datetime(2026, 1, 2, 18, 29, tzinfo=UTC), "XNSE"
    ) == date(2026, 1, 2)
    with pytest.raises(ValueError):
        local_session_date(datetime(2026, 1, 2, 10, 0), "XNSE")
    assert exchange_for_instrument("NSE:RELIANCE") == "XNSE"
    assert exchange_for_instrument("XBOM:TCS") == "XBOM"
    assert normalize_exchange("bse") == "XBOM"
    with pytest.raises(UnknownExchangeError):
        exchange_for_instrument("XNYS:IBM")
    with pytest.raises(UnknownExchangeError):
        normalize_exchange("SGX")


def test_calendar_completeness_audit_detects_missing_duplicate_and_unexpected():
    start, end = date(2026, 1, 14), date(2026, 1, 20)
    expected = sessions_between(start, end, "XNSE")
    assert expected == [
        date(2026, 1, 14),
        date(2026, 1, 16),
        date(2026, 1, 19),
        date(2026, 1, 20),
    ]
    complete = audit_session_completeness("XNSE", expected, start, end)
    assert complete.is_complete is True
    assert complete.missing_sessions == ()
    assert complete.duplicate_sessions == ()
    assert complete.coverage_ratio == 1.0
    assert complete.latest_session_present is True

    observed = [
        date(2026, 1, 14),
        date(2026, 1, 14),
        date(2026, 1, 16),
        date(2026, 1, 17),  # Saturday
        date(2026, 1, 15),  # holiday
        date(2026, 1, 20),
    ]
    audit = audit_session_completeness("XNSE", observed, start, end, instrument_id="XNSE:TEST")
    assert audit.is_complete is False
    assert audit.latest_session_present is True
    assert audit.missing_sessions == (date(2026, 1, 19),)
    assert audit.duplicate_sessions == (date(2026, 1, 14),)
    assert date(2026, 1, 17) in audit.weekend_sessions
    assert date(2026, 1, 15) in audit.holiday_sessions
    assert date(2026, 1, 17) in audit.unexpected_sessions
    assert audit.coverage_ratio == pytest.approx(0.75)
    assert audit.to_dict()["instrument_id"] == "XNSE:TEST"

    wrong_mapping = audit_instrument_calendar(
        "XNSE:TEST", expected, start, end, expected_exchange="XBOM"
    )
    assert wrong_mapping.is_complete is False
    assert wrong_mapping.calendar_mapping_error is not None


# ---------------------------------------------------------------------------
# Corporate actions
# ---------------------------------------------------------------------------


def _action(**overrides):
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "action_type": "split",
        "ex_date": date(2026, 2, 2),
        "price_factor": 2.0,
        "terms": "2:1 split",
        "source": "test exchange circular",
        "verified": True,
        "announcement_reference": "REF-1",
    }
    values.update(overrides)
    return CorporateAction(**values)


def _bar(day: date, close: float, instrument: str = "XNSE:TEST", **overrides) -> RawBar:
    values = {
        "instrument_id": instrument,
        "session_date": day,
        "open": close,
        "high": close * 1.01,
        "low": close * 0.99,
        "close": close,
        "volume": 1000.0,
    }
    values.update(overrides)
    return RawBar(**values)


def test_corporate_action_validation_rejects_bad_and_conflicting_records():
    for factor in (0.0, -1.0, 1.0, float("nan"), float("inf"), True):
        with pytest.raises(InvalidCorporateActionError):
            _action(price_factor=factor)
    with pytest.raises(InvalidCorporateActionError):
        _action(instrument_id="XBOM:TEST", exchange="XNSE")
    with pytest.raises(InvalidCorporateActionError):
        _action(terms=" ")
    with pytest.raises(InvalidCorporateActionError):
        _action(source="")
    with pytest.raises(InvalidCorporateActionError):
        _action(ex_date=datetime(2026, 2, 2, 10, 0))

    first = _action()
    with pytest.raises(DuplicateCorporateActionError):
        validate_action_set([first, _action()])
    with pytest.raises(ConflictingCorporateActionError):
        validate_action_set([first, _action(price_factor=3.0)])
    assert validate_action_set([first]) == (first,)


def test_adjust_bars_backward_adjustment_preserves_raw_and_cumulates():
    actions = [_action()]
    bars = [
        _bar(date(2026, 1, 30), 100.0),
        _bar(date(2026, 2, 2), 50.0),
        _bar(date(2026, 2, 3), 52.0),
    ]
    adjusted = adjust_bars(bars, actions)
    before, ex_date, after = adjusted
    assert before.close == pytest.approx(50.0)
    assert before.volume == pytest.approx(2000.0)
    assert before.factor == pytest.approx(2.0)
    assert before.raw.close == 100.0  # raw is retained untouched
    assert len(before.applied_actions) == 1
    assert ex_date.close == 50.0 and ex_date.factor == 1.0
    assert ex_date.applied_actions == ()
    assert after.close == 52.0 and after.factor == 1.0
    assert cumulative_factor(actions, "XNSE:TEST", date(2026, 1, 30)) == 2.0
    assert cumulative_factor(actions, "XNSE:TEST", date(2026, 2, 2)) == 1.0

    earlier = _action(ex_date=date(2026, 1, 20), action_type="split", price_factor=5.0)
    two = adjust_bars(
        [_bar(date(2026, 1, 10), 100.0), _bar(date(2026, 1, 30), 100.0)],
        [earlier, _action()],
    )
    assert two[0].factor == pytest.approx(10.0)
    assert two[0].close == pytest.approx(10.0)
    assert two[1].factor == pytest.approx(2.0)

    unverified = _action(verified=False)
    with pytest.raises(UnverifiedCorporateActionError):
        adjust_bars([_bar(date(2026, 1, 30), 100.0)], [unverified])
    not_applied = adjust_bars(
        [_bar(date(2026, 1, 30), 100.0)], [unverified], require_verified=False
    )[0]
    assert not_applied.factor == 1.0 and not_applied.close == 100.0
    with pytest.raises(InvalidBarError):
        adjust_bars([_bar(date(2026, 1, 30), 100.0, high=90.0, low=95.0)], [])


def test_action_price_gap_verification_jump_reconciliation():
    action = _action()
    bars = [_bar(date(2026, 1, 30), 100.0), _bar(date(2026, 2, 2), 50.0)]
    verification = verify_action_against_prices(action, bars)
    assert verification["supported"] is True
    wrong = verify_action_against_prices(_action(price_factor=3.0), bars)
    assert wrong["supported"] is False

    raw_bars = [
        _bar(date(2026, 1, 30), 100.0),
        _bar(date(2026, 2, 2), 50.0),
        _bar(date(2026, 2, 3), 62.0),  # genuine +24% move without action
    ]
    jumps = detect_price_jumps(raw_bars, threshold=0.15)
    assert len(jumps) == 2
    reconciled = reconcile_price_jumps(jumps, [action])
    assert len(reconciled["explained"]) == 1
    assert reconciled["explained"][0]["session_date"] == "2026-02-02"
    assert len(reconciled["unexplained"]) == 1
    assert reconciled["unexplained"][0]["session_date"] == "2026-02-03"
    assert detect_price_jumps(raw_bars, threshold=0.6) == []


# ---------------------------------------------------------------------------
# Universe
# ---------------------------------------------------------------------------


def _listing(**overrides):
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "listing_date": date(2026, 1, 5),
        "listing_date_status": ListingDateStatus.OFFICIAL,
        "status": UniverseStatus.CURRENT,
        "first_observed_session": date(2026, 1, 5),
        "name": "Test Ltd",
    }
    values.update(overrides)
    return InstrumentListing(**values)


def test_universe_point_in_time_listing_delisting_suspension_and_symbols():
    listed = _listing()
    assert eligibility_decision(listed, date(2026, 1, 4)).eligible is False
    assert eligibility_decision(listed, date(2026, 1, 4)).reason == "before_listing"
    assert eligibility_decision(listed, date(2026, 1, 5)).eligible is True

    unknown = _listing(
        listing_date=None,
        listing_date_status=ListingDateStatus.UNKNOWN,
        first_observed_session=date(2026, 2, 1),
    )
    before = eligibility_decision(unknown, date(2026, 1, 31))
    assert before.eligible is False and before.uncertainty is True
    after = eligibility_decision(unknown, date(2026, 2, 1))
    assert after.eligible is True and after.uncertainty is True
    assert after.reason == "first_observed_session_bound"

    delisted = _listing(status=UniverseStatus.DELISTED, delisting_date=date(2026, 3, 2))
    assert eligibility_decision(delisted, date(2026, 3, 1)).eligible is True
    assert eligibility_decision(delisted, date(2026, 3, 2)).reason == "after_delisting"
    assert eligibility_decision(delisted, date(2026, 3, 2)).eligible is False

    suspended = _listing(
        suspension_periods=(SuspensionPeriod(date(2026, 2, 10), date(2026, 2, 12)),)
    )
    assert eligibility_decision(suspended, date(2026, 2, 10)).reason == "suspended"
    assert eligibility_decision(suspended, date(2026, 2, 13)).eligible is True

    renamed = _listing(
        symbol_history=(
            SymbolPeriod("OLD", date(2025, 1, 1), date(2026, 2, 1)),
            SymbolPeriod("NEW", date(2026, 2, 2)),
        )
    )
    assert symbol_at(renamed, date(2026, 2, 1)) == "OLD"
    assert symbol_at(renamed, date(2026, 2, 2)) == "NEW"
    assert renamed.instrument_id == "XNSE:TEST"


def test_universe_coverage_lookahead_and_manifest_limitations():
    listings = (
        _listing(instrument_id="XNSE:AAA", exchange="XNSE"),
        _listing(
            instrument_id="XBOM:BBB",
            exchange="XBOM",
            listing_date=None,
            listing_date_status=ListingDateStatus.UNKNOWN,
            first_observed_session=date(2026, 2, 1),
        ),
        _listing(
            instrument_id="XNSE:CCC",
            exchange="XNSE",
            status=UniverseStatus.DELISTED,
            delisting_date=date(2026, 3, 2),
        ),
    )
    universe = PointInTimeUniverse(
        listings=listings,
        snapshot_date=date(2026, 12, 9),
        current_snapshot_only=True,
        suspension_history_complete=False,
        symbol_history_complete=False,
        source_scope_note="test snapshot",
    )
    assert universe.eligible(date(2026, 1, 4)) == []
    assert [item.instrument_id for item in universe.eligible(date(2026, 1, 5))] == [
        "XNSE:AAA",
        "XNSE:CCC",
    ]
    violations = universe.find_lookahead_violations(
        [
            ("XNSE:AAA", date(2026, 1, 4)),
            ("XBOM:BBB", date(2026, 1, 31)),
            ("XNSE:CCC", date(2026, 3, 5)),
            ("XNSE:MISSING", date(2026, 1, 5)),
        ]
    )
    assert {item.reason for item in violations} == {
        "before_listing",
        "before_first_observed_session",
        "after_delisting",
        "instrument_not_in_universe",
    }
    coverage = universe.coverage()
    assert coverage.current_snapshot_only is True
    assert coverage.survivorship_bias is True
    assert coverage.is_point_in_time_complete is False
    assert coverage.delisted_instruments == 1
    assert coverage.official_listing_dates == 2
    assert coverage.unknown_listing_dates == 1
    assert coverage.first_observed_bounded == 1
    assert len(coverage.limitations) >= 3
    manifest = universe.to_manifest()
    assert manifest["coverage"]["is_point_in_time_complete"] is False
    assert len(manifest["listings"]) == 3

    complete = PointInTimeUniverse(
        listings=[_listing()],
        snapshot_date=date(2026, 12, 9),
        current_snapshot_only=False,
    )
    assert complete.coverage().is_point_in_time_complete is True

    with pytest.raises(ValueError):
        PointInTimeUniverse(
            listings=[_listing(), _listing()], snapshot_date=date(2026, 12, 9)
        )
    with pytest.raises(ValueError):
        _listing(status=UniverseStatus.DELISTED)
    with pytest.raises(ValueError):
        SymbolPeriod("BAD", date(2026, 2, 2), date(2026, 2, 1))


# ---------------------------------------------------------------------------
# Quality and effective reads
# ---------------------------------------------------------------------------


def _record(**overrides):
    values = {
        "instrument_id": "XNSE:TEST",
        "exchange": "XNSE",
        "session_date": date(2026, 1, 2),
        "provider": "official_bhavcopy",
        "source_type": "exchange_bhavcopy",
        "retrieved_at": "2026-12-15T00:00:00Z",
        "raw_open": 100.0,
        "raw_high": 102.0,
        "raw_low": 99.0,
        "raw_close": 101.0,
        "raw_volume": 1000.0,
        "source_url": "https://example.test/bhavcopy",
        "source_sha256": "abc123",
    }
    values.update(overrides)
    return HistoricalBarRecord(**values)


def test_quality_flags_and_effective_read_for_invalid_holiday_record():
    assert validate_ohlcv_values(100.0, 102.0, 99.0, 101.0, 1000.0) == ()
    assert "zero_volume" in validate_ohlcv_values(100.0, 102.0, 99.0, 101.0, 0.0)
    assert "high_below_low" in validate_ohlcv_values(100.0, 98.0, 99.0, 101.0, 10.0)
    assert "close_above_high" in validate_ohlcv_values(100.0, 102.0, 99.0, 103.0, 10.0)
    assert "missing_value" in validate_ohlcv_values(None, 102.0, 99.0, 101.0, 10.0)
    assert "negative_volume" in validate_ohlcv_values(100.0, 102.0, 99.0, 101.0, -1.0)

    holiday = _record(session_date=date(2026, 1, 15))
    result = effective_read([holiday])
    classified = result.records[0]
    assert classified.quality_status is QualityStatus.INVALID
    assert "holiday_session" in classified.quality_flags
    assert classified.effective is False
    assert classified.effective_reason == "invalid_record"
    assert result.summary["invalid_rows"] == 1
    assert result.summary["effective_rows"] == 0
    assert assess_quality(result.records, result)["passed"] is False

    outside = effective_read([_record(session_date=date(2024, 12, 31))])
    assert "calendar_out_of_coverage" in outside.records[0].quality_flags
    assert outside.records[0].effective is False


def test_quality_duplicate_policy_preserves_all_rows_and_flags_conflicts():
    first = _record(retrieved_at="2026-12-15T00:00:01Z")
    second = _record(retrieved_at="2026-12-15T00:00:02Z")
    identical = effective_read([first, second])
    assert len(identical.records) == 2
    assert sum(1 for record in identical.records if record.effective) == 1
    winner = next(record for record in identical.records if record.effective)
    assert winner.retrieved_at == "2026-12-15T00:00:01Z"
    assert winner.duplicate_class == "identical_duplicate"
    assert winner.quality_status is QualityStatus.WARNING
    assert identical.summary["identical_duplicates_superseded"] == 1

    yahoo = _record(
        provider="yahoo",
        source_type="secondary_api",
        raw_close=103.0,
        raw_high=104.0,
    )
    official = _record()
    resolved = effective_read([yahoo, official])
    effective = [record for record in resolved.records if record.effective]
    assert len(effective) == 1
    assert effective[0].provider == "official_bhavcopy"
    assert effective[0].conflict_class == "resolved_by_precedence"
    assert effective[0].effective_reason == "precedence:official_bhavcopy"
    assert resolved.summary["conflicts_resolved_by_precedence"] == 1

    conflict_a = _record(raw_close=101.0, raw_high=102.0)
    conflict_b = _record(raw_close=104.0, raw_high=105.0)
    quarantined = effective_read([conflict_a, conflict_b])
    assert not any(record.effective for record in quarantined.records)
    assert all(record.quality_status is QualityStatus.QUARANTINED for record in quarantined.records)
    assert quarantined.summary["conflicts_quarantined"] == 2
    quality = assess_quality(quarantined.records, quarantined)
    assert quality["checks"]["no_unresolved_duplicate_conflicts"] is False
    assert quality["passed"] is False


def test_quality_stale_rows_jumps_hash_and_clean_pass():
    clean_records = [
        _record(
            session_date=date(2026, 1, 2),
            raw_open=100.0,
            raw_high=102.0,
            raw_low=99.0,
            raw_close=101.0,
        ),
        _record(
            session_date=date(2026, 1, 5),
            raw_open=101.0,
            raw_high=103.0,
            raw_low=100.0,
            raw_close=102.0,
        ),
    ]
    clean = effective_read(clean_records)
    quality = assess_quality(clean.records, clean)
    assert quality["passed"] is True
    assert all(quality["checks"].values())
    assert canonical_effective_hash(clean.records) == canonical_effective_hash(
        list(reversed(clean.records))
    )
    changed = effective_read(
        [
            clean_records[0],
            _record(session_date=date(2026, 1, 5), raw_close=102.5, raw_high=103.5),
        ]
    )
    assert canonical_effective_hash(clean.records) != canonical_effective_hash(changed.records)

    stale_records = [
        _record(session_date=date(2026, 1, 2), raw_volume=1000.0),
        _record(session_date=date(2026, 1, 5), raw_volume=0.0),
    ]
    stale_effective = effective_read(stale_records)
    stale = detect_stale_records(stale_effective.records)
    assert len(stale) == 1
    assert "stale_zero_volume" in stale[0]["flags"]
    assert assess_quality(stale_effective.records, stale_effective)["passed"] is False

    jump_records = [
        _record(
            session_date=date(2026, 1, 2),
            raw_open=100.0,
            raw_high=102.0,
            raw_low=99.0,
            raw_close=100.0,
        ),
        _record(
            session_date=date(2026, 1, 5),
            raw_open=150.0,
            raw_high=152.0,
            raw_low=149.0,
            raw_close=150.0,
        ),
    ]
    jump_effective = effective_read(jump_records)
    jumps = detect_abnormal_jumps(jump_effective.records, threshold=0.35)
    assert len(jumps) == 1
    assert assess_quality(jump_effective.records, jump_effective)["passed"] is False
    relaxed = assess_quality(
        jump_effective.records, jump_effective, jump_threshold=0.6
    )
    assert relaxed["passed"] is True


# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------


def test_label_classification_edges_and_codes():
    assert classify_return(0.005) == "sideways"
    assert classify_return(-0.005) == "sideways"
    assert classify_return(0.0) == "sideways"
    assert classify_return(0.0050001) == "up"
    assert classify_return(-0.0050001) == "down"
    with pytest.raises(ValueError):
        classify_return(float("nan"))
    with pytest.raises(ValueError):
        classify_return(0.01, threshold=0.0)

    codes = label_codes([0.01, -0.01, 0.0, 0.005, -0.005, np.nan, np.inf])
    assert codes.tolist() == [0, 1, 2, 2, 2, -1, -1]
    assert codes.dtype == np.int8
    assert target_session(date(2026, 1, 14), 1, "XNSE") == date(2026, 1, 16)
    assert target_session(date(2026, 11, 6), 1, "XNSE") == date(2026, 11, 8)


def test_label_spec_validation_and_audit_never_repairs_rows():
    spec = LabelSpec(horizon_sessions=1)
    assert spec.to_dict()["price_convention"].startswith("split/bonus-adjusted")
    for kwargs in (
        {"horizon_sessions": 0},
        {"horizon_sessions": 1, "up_threshold": -0.01},
        {"horizon_sessions": 1, "up_threshold": 0.005, "down_threshold": -0.006},
        {"horizon_sessions": 1, "up_threshold": float("nan")},
    ):
        with pytest.raises(ValueError):
            LabelSpec(**kwargs)

    good = LabeledRow(
        instrument_id="XNSE:TEST",
        exchange="XNSE",
        origin_date=date(2026, 1, 14),
        target_date=date(2026, 1, 16),
        origin_close=100.0,
        target_close=101.0,
        horizon_sessions=1,
        future_return=0.01,
        label="up",
    )
    audit = audit_labeled_rows([good], spec)
    assert audit["passed"] is True
    assert audit["errors"] == []
    assert audit["label_distribution"] == {"up": 1, "down": 0, "sideways": 0}

    bad_rows = [
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 14), date(2026, 1, 19),
            100.0, 101.0, 1, 0.01, "up",
        ),
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 14), date(2026, 1, 16),
            100.0, 101.0, 1, 0.01, "sideways",
        ),
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 14), date(2026, 1, 16),
            100.0, 101.0, 3, 0.01, "up",
        ),
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 15), date(2026, 1, 19),
            100.0, 101.0, 1, 0.01, "up",
        ),
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 14), date(2026, 1, 16),
            0.0, 101.0, 1, 0.01, "up",
        ),
        LabeledRow(
            "XNSE:TEST", "XNSE", date(2026, 1, 14), date(2026, 1, 16),
            100.0, 101.0, 1, 0.02, "up",
        ),
    ]
    bad_audit = audit_labeled_rows(bad_rows, spec)
    assert bad_audit["passed"] is False
    errors = {error["error"] for error in bad_audit["errors"]}
    assert any(value.startswith("target_session_mismatch") for value in errors)
    assert any(value.startswith("label_mismatch") for value in errors)
    assert "horizon_mismatch" in errors
    assert any(value.startswith("calendar_error") for value in errors)
    assert "non_positive_or_non_finite_price" in errors
    assert "future_return_mismatch" in errors
    assert bad_audit["rows"] == len(bad_rows)


# ---------------------------------------------------------------------------
# Features and leakage
# ---------------------------------------------------------------------------


def _synthetic_panel() -> pd.DataFrame:
    days = sessions_between(date(2026, 1, 1), date(2026, 12, 31), "XNSE")[:110]
    rng = np.random.default_rng(7)
    rows: list[dict[str, object]] = []
    for offset, instrument in enumerate(("XNSE:AAA", "XNSE:BBB", "XBOM:CCC")):
        returns = rng.normal(0.0005, 0.01, len(days))
        close = 100.0 * (offset + 1) * np.cumprod(1.0 + returns)
        for index, day in enumerate(days):
            c = float(close[index])
            o = float(c * (1.0 + rng.normal(0.0, 0.003)))
            high = max(o, c) * (1.0 + abs(float(rng.normal(0.0, 0.004))) + 0.001)
            low = min(o, c) * (1.0 - abs(float(rng.normal(0.0, 0.004))) - 0.001)
            rows.append(
                {
                    "instrument": instrument,
                    "date": day.isoformat(),
                    "open": o,
                    "high": high,
                    "low": low,
                    "close": c,
                    "volume": float(10000 + rng.integers(0, 5000)),
                }
            )
    return pd.DataFrame(rows)


def test_feature_set_and_formulas_match_raw_bars():
    assert len(FEATURES) == 54
    assert set(FEATURES) == {
        name for members in FEATURE_GROUPS.values() for name in members
    }
    panel = _synthetic_panel()
    built = build_features(panel)
    sanitized = sanitize_feature_values(built.copy())
    assert sanitized[FEATURES].notna().all().all()
    assert np.isfinite(sanitized[FEATURES].to_numpy(dtype=float)).all()
    assert built["bar_index"].max() == 109

    row = built[(built["instrument"] == "XNSE:AAA") & (built["bar_index"] == 60)].iloc[0]
    own = panel[panel["instrument"] == "XNSE:AAA"].sort_values("date").reset_index(drop=True)
    date = row["date"]
    assert row["ret1"] == pytest.approx(own.loc[60, "close"] / own.loc[59, "close"] - 1.0)
    assert row["ret5"] == pytest.approx(own.loc[60, "close"] / own.loc[55, "close"] - 1.0)
    assert row["sma20_dist"] == pytest.approx(
        own.loc[60, "close"] / own.loc[41:60, "close"].mean() - 1.0
    )
    same_day = panel[panel["date"] == date].sort_values("instrument")
    raw_returns = []
    for instrument in same_day["instrument"]:
        series = panel[panel["instrument"] == instrument].sort_values("date").reset_index(drop=True)
        position = int(series.index[series["date"] == date][0])
        raw_returns.append(series.loc[position, "close"] / series.loc[position - 1, "close"] - 1.0)
    raw_returns_array = np.asarray(raw_returns)
    assert row["mkt_ret1"] == pytest.approx(float(np.mean(raw_returns_array)))
    assert row["breadth_up"] == pytest.approx(float(np.mean(raw_returns_array > 0.0)))
    advancers = int(np.sum(raw_returns_array > 0.0))
    decliners = int(np.sum(raw_returns_array < 0.0))
    assert row["ad_ratio"] == pytest.approx(np.log((advancers + 1.0) / (decliners + 1.0)))
    assert row["dow_mon"] in (0.0, 1.0)
    assert row["dow_fri"] in (0.0, 1.0)
    assert row["bb_pos20"] >= -3.0 and row["bb_pos20"] <= 3.0
    assert built.loc[built["bar_index"] == 60, "sma60_slope20"].isna().all()
    assert sanitized.loc[sanitized["bar_index"] == 60, "sma60_slope20"].eq(0.0).all()


def test_features_and_regimes_are_prefix_invariant_and_future_blind():
    panel = _synthetic_panel()
    days = sorted(panel["date"].unique())
    cutoff = days[70]
    full_built = build_features(panel)
    full = sanitize_feature_values(full_built.copy())
    truncated = sanitize_feature_values(
        build_features(panel[panel["date"] <= cutoff].copy()).copy()
    )
    merged = full[full["date"] <= cutoff].merge(
        truncated, on=["instrument", "date"], suffixes=("_full", "_trunc")
    )
    assert len(merged) == len(truncated)
    for feature in FEATURES:
        np.testing.assert_allclose(
            merged[f"{feature}_full"].to_numpy(dtype=float),
            merged[f"{feature}_trunc"].to_numpy(dtype=float),
            rtol=1e-10,
            atol=1e-10,
            err_msg=feature,
        )

    perturbed_panel = panel.copy()
    future_mask = perturbed_panel["date"] > cutoff
    for column in ("open", "high", "low", "close"):
        perturbed_panel.loc[future_mask, column] = (
            perturbed_panel.loc[future_mask, column].astype(float) * 3.0
        )
    perturbed_panel.loc[future_mask, "volume"] = (
        perturbed_panel.loc[future_mask, "volume"].astype(float) * 10.0
    )
    perturbed = sanitize_feature_values(build_features(perturbed_panel).copy())
    merged_perturbed = full[full["date"] <= cutoff].merge(
        perturbed, on=["instrument", "date"], suffixes=("_full", "_perturbed")
    )
    for feature in FEATURES:
        np.testing.assert_allclose(
            merged_perturbed[f"{feature}_full"].to_numpy(dtype=float),
            merged_perturbed[f"{feature}_perturbed"].to_numpy(dtype=float),
            rtol=0.0,
            atol=1e-14,
            err_msg=feature,
        )

    full_regime = add_market_regime(full_built.copy())
    truncated_regime = add_market_regime(
        build_features(panel[panel["date"] <= cutoff].copy())
    )
    regime_merged = (
        full_regime[full_regime["date"] <= cutoff][["instrument", "date", "regime"]]
        .merge(
            truncated_regime[["instrument", "date", "regime"]],
            on=["instrument", "date"],
            suffixes=("_full", "_trunc"),
        )
    )
    assert len(regime_merged) == len(truncated_regime)
    assert (regime_merged["regime_full"] == regime_merged["regime_trunc"]).all()
    assert set(regime_merged["regime_full"]) <= {
        "up_low_vol",
        "up_high_vol",
        "down_low_vol",
        "down_high_vol",
        "unknown",
    }


# ---------------------------------------------------------------------------
# Splits
# ---------------------------------------------------------------------------


def test_chronological_splits_date_grouped_target_purged_and_disjoint():
    sessions = sessions_between(date(2026, 1, 1), date(2026, 12, 31), "XNSE")
    origin_days = sessions[10:40]
    origins = [day for day in origin_days for _ in range(2)]
    targets = [target_session(day, 2, "XNSE") for day in origins]
    dev_cut = sessions[20]
    hold_start = sessions[30]
    splits = chronological_split_indices(
        origins, targets, development_cut_date=dev_cut, holdout_start_date=hold_start
    )
    spec = SplitSpec("test", 2, dev_cut, hold_start)
    audit = split_audit(origins, targets, splits, spec)
    assert audit["passed"] is True
    assert all(audit["checks"].values())
    assert all(
        len({origins[index] for index in indices}) == len(indices) / 2
        for indices in splits.values()
        if indices
    )
    assert all(origins[index] < dev_cut for index in splits["train"])
    assert all(dev_cut <= origins[index] < hold_start for index in splits["validation"])
    assert all(origins[index] >= hold_start for index in splits["holdout"])
    assert all(targets[index] < dev_cut for index in splits["train"])
    assert all(targets[index] < hold_start for index in splits["validation"])
    assert len(splits["purged"]) > 0
    crossed = {
        origins[index]: set()
        for indices in splits.values()
        for index in indices
    }
    for name, indices in splits.items():
        for index in indices:
            crossed[origins[index]].add(name)
    assert all(len(names) == 1 for names in crossed.values())
    assert sum(len(indices) for indices in splits.values()) == len(origins)
    assert splits["embargo"] == []


def test_chronological_splits_embargo_moves_leading_sessions_and_validates():
    sessions = sessions_between(date(2026, 1, 1), date(2026, 12, 31), "XNSE")
    origin_days = sessions[10:40]
    origins = [day for day in origin_days for _ in range(2)]
    targets = [target_session(day, 2, "XNSE") for day in origins]
    dev_cut = sessions[20]
    hold_start = sessions[30]
    base = chronological_split_indices(
        origins, targets, development_cut_date=dev_cut, holdout_start_date=hold_start
    )
    embargoed = chronological_split_indices(
        origins,
        targets,
        development_cut_date=dev_cut,
        holdout_start_date=hold_start,
        embargo_sessions=2,
    )
    embargo_dates = {origins[index] for index in embargoed["embargo"]}
    assert sessions[20] in embargo_dates
    assert sessions[21] in embargo_dates
    assert sessions[30] in embargo_dates
    assert sessions[31] in embargo_dates
    assert len(embargo_dates) == 4
    assert len(embargoed["embargo"]) == 8
    assert not any(origins[index] in embargo_dates for index in embargoed["validation"])
    assert not any(origins[index] in embargo_dates for index in embargoed["holdout"])
    assert len(embargoed["holdout"]) == len(base["holdout"]) - 4
    assert split_audit(
        origins,
        targets,
        embargoed,
        SplitSpec("test", 2, dev_cut, hold_start, embargo_sessions=2),
    )["passed"] is True

    with pytest.raises(ValueError):
        chronological_split_indices(
            [origins[0]], [], development_cut_date=dev_cut, holdout_start_date=hold_start
        )
    with pytest.raises(ValueError):
        chronological_split_indices(
            [date(2026, 1, 2)],
            [date(2026, 1, 2)],
            development_cut_date=dev_cut,
            holdout_start_date=hold_start,
        )
    with pytest.raises(ValueError):
        chronological_split_indices(
            origins[:2],
            targets[:2],
            development_cut_date=dev_cut,
            holdout_start_date=hold_start,
            embargo_sessions=-1,
        )
    with pytest.raises(ValueError):
        SplitSpec("bad", 1, date(2026, 2, 1), date(2026, 1, 1))
    with pytest.raises(ValueError):
        SplitSpec("bad", 0, date(2026, 1, 1), date(2026, 2, 1))


# ---------------------------------------------------------------------------
# Evaluation helpers and baselines
# ---------------------------------------------------------------------------


def test_ninety_ninety_summary_and_recall_accuracy_implication():
    actual = [name for name in CLASSES for _ in range(10)]
    predicted = list(actual)
    perfect = evaluate_predictions(
        actual, predicted, probabilities=np.tile([0.9, 0.05, 0.05], (30, 1))
    )
    summary = ninety_ninety_summary(perfect)
    assert summary["meets_research_70_accuracy"] is True
    assert summary["meets_strict_90_90"] is True
    assert summary["accuracy_floor_if_all_class_recall_at_least_90"] == 0.90
    assert "weighted average" in str(summary["implication"])
    assert summary["all_class_recall_at_least_90"] is True

    bad_actual = [name for name in CLASSES for _ in range(10)]
    bad = evaluate_predictions(bad_actual, ["up"] * 30)
    bad_summary = ninety_ninety_summary(bad)
    assert bad_summary["meets_research_70_accuracy"] is False
    assert bad_summary["meets_strict_90_90"] is False
    assert bad_summary["all_class_recall_at_least_90"] is False

    abstained = evaluate_predictions(["up"] * 10, [ABSTAIN] * 10)
    abstain_summary = ninety_ninety_summary(abstained)
    assert abstain_summary["coverage"] == 0.0
    assert abstain_summary["covered_accuracy"] is None
    assert abstain_summary["meets_research_70_accuracy"] is False

    generator = np.random.default_rng(13)
    for _ in range(20):
        sample_actual = generator.choice(CLASSES, size=150, p=[0.4, 0.35, 0.25]).tolist()
        sample_predicted = generator.choice(CLASSES, size=150).tolist()
        result = evaluate_predictions(sample_actual, sample_predicted)
        sample_summary = ninety_ninety_summary(result)
        if all(value.recall >= 0.90 for value in result.per_class.values()):
            assert result.accuracy >= 0.90 - 1e-12
            assert sample_summary["accuracy"] >= 0.90


def test_cluster_bootstrap_groups_whole_clusters_and_rejects_bad_inputs():
    actual = ["up", "down", "up", "down", "sideways", "up"] * 2
    predicted = ["up", "down", "down", "down", "up", "up"] * 2
    dates = [
        "2026-01-02", "2026-01-02", "2026-01-05", "2026-01-05", "2026-01-06", "2026-01-06"
    ] * 2
    instruments = ["XNSE:AAA"] * 6 + ["XNSE:BBB"] * 6
    result = evaluate_predictions(actual, predicted, dates=dates)
    by_date = cluster_bootstrap_metrics(actual, predicted, dates, rounds=30, seed=7)
    by_instrument = cluster_bootstrap_metrics(actual, predicted, instruments, rounds=30, seed=7)
    expected_keys = {
        "accuracy",
        "macro_f1",
        "balanced_accuracy",
        "recall_sideways",
        "precision_up",
        "coverage",
    }
    for intervals in (by_date, by_instrument):
        assert expected_keys <= set(intervals)
        for interval in intervals.values():
            assert interval["low"] <= interval["high"]
            assert 0.0 <= interval["low"] <= 1.0
            assert 0.0 <= interval["high"] <= 1.0
        assert intervals["accuracy"]["value"] == round(result.accuracy, 6)
        assert intervals["macro_f1"]["value"] == round(result.macro_f1, 6)
        assert intervals["coverage"]["value"] == round(result.coverage, 6)
    assert cluster_bootstrap_metrics(actual, predicted, dates, rounds=30, seed=7) == by_date
    with pytest.raises(ValueError):
        cluster_bootstrap_metrics(actual, predicted, dates[:-1], rounds=10)
    with pytest.raises(ValueError):
        cluster_bootstrap_metrics(
            actual + ["up"], predicted + ["unknown"], dates + ["2026-01-07"], rounds=10
        )
    with pytest.raises(ValueError):
        cluster_bootstrap_metrics(actual, predicted, dates, rounds=0)
    with pytest.raises(ValueError):
        cluster_bootstrap_metrics(actual, predicted, dates, confidence=1.0)


def test_group_accuracy_summary_abstentions_and_sample_filter():
    actual = ["up", "down", "sideways", "up", "up", "down"]
    predicted = ["up", "down", "up", "down", "up", "up"]
    dates = ["d1", "d1", "d2", "d2", "d3", "d3"]
    summary = summarize_group_accuracy(actual, predicted, dates, min_samples=2)
    assert summary["groups_total"] == 3
    assert summary["groups_evaluated"] == 3
    assert summary["mean_accuracy"] == pytest.approx((1.0 + 0.0 + 0.5) / 3)
    assert summary["mean_directional_accuracy"] == pytest.approx((1.0 + 0.0 + 0.5) / 3)
    filtered = summarize_group_accuracy(actual[:4], predicted[:4], dates[:4], min_samples=3)
    assert filtered["groups_evaluated"] == 0
    assert filtered["mean_accuracy"] == 0.0
    abstain = summarize_group_accuracy(
        ["up", "down"], [ABSTAIN, ABSTAIN], ["d1", "d1"], min_samples=2
    )
    assert abstain["mean_accuracy"] == 0.0
    assert abstain["groups_with_directional"] == 0
    with pytest.raises(ValueError):
        summarize_group_accuracy(actual, predicted, dates[:-1])


def test_rule_baselines_and_nm06_adapter():
    assert majority_label(["up", "up", "down", "sideways"]) == "up"
    assert majority_label(["down", "sideways"]) == "down"
    assert majority_predictions(["down", "down", "up"], 3) == ["down", "down", "down"]
    with pytest.raises(ValueError):
        majority_label([])
    with pytest.raises(ValueError):
        majority_label(["invalid"])
    with pytest.raises(ValueError):
        majority_predictions(["up"], -1)

    assert persistence_label([100.0, 101.0], 1) == "up"
    assert persistence_label([100.0, 100.5], 1) == "sideways"
    assert persistence_label([100.0, 99.0], 1) == "down"
    assert persistence_label([100.0, 102.0, 103.0], 2) == "up"
    with pytest.raises(ValueError):
        persistence_label([100.0], 1)
    with pytest.raises(ValueError):
        persistence_label([100.0, 99.0], 0)

    increasing = [float(100 + index) for index in range(25)]
    decreasing = [float(125 - index) for index in range(25)]
    flat = [100.0] * 25
    assert sma20_label(increasing) == "up"
    assert sma20_label(decreasing) == "down"
    assert sma20_label(flat) == "sideways"
    with pytest.raises(ValueError):
        sma20_label([100.0] * 5)
    with pytest.raises(ValueError):
        sma20_label(increasing, window=0)

    closes = [100.0 * (1.001**index) for index in range(100)]
    policy = ForecastPolicy()
    for model_id in MODEL_IDS:
        label, probabilities = nm06_label(model_id, closes, 1, policy)
        assert label in CLASS_NAMES
        if model_id == "zero_return":
            assert probabilities is None
            assert label == "sideways"
        else:
            assert probabilities is not None
            assert len(probabilities) == 3
            assert sum(probabilities) == pytest.approx(1.0, abs=1e-6)
            assert all(0.0 <= value <= 1.0 for value in probabilities)


def test_consistency_checks_remain_consistent_for_evaluation_module():
    actual = ["up"] * 5 + ["down"] * 5 + ["sideways"] * 5
    predicted = ["up"] * 4 + ["down"] + ["down"] * 4 + ["up"] + ["sideways"] * 4 + [ABSTAIN]
    result = evaluate_predictions(actual, predicted)
    checks = consistency_checks(result)
    assert all(value is True for value in checks.values() if isinstance(value, bool))


# ---------------------------------------------------------------------------
# Saved Phase 6 artifacts (integration evidence)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not ARTIFACTS.exists(), reason="Phase 6 generated artifacts are absent")
def test_phase6_dataset_artifact_hashes_and_audits():
    meta = json.loads((ARTIFACTS / "dataset_meta.json").read_text(encoding="utf-8"))
    quality = json.loads((ARTIFACTS / "data_quality_report.json").read_text(encoding="utf-8"))
    universe = json.loads((ARTIFACTS / "universe_manifest.json").read_text(encoding="utf-8"))
    actions = json.loads(
        (ARTIFACTS / "corporate_action_verification.json").read_text(encoding="utf-8")
    )
    assert quality["passed"] is True
    assert meta["quality"]["passed"] is True
    assert all(meta["quality"]["checks"].values())
    assert quality["residual_abnormal_jumps"] == []
    summary = meta["quality"]["effective_summary"]
    assert summary["instruments"] == 150
    assert summary["input_rows"] == 41093
    assert summary["effective_rows"] == 41093
    coverage = meta["universe"]
    assert coverage["is_point_in_time_complete"] is False
    assert coverage["survivorship_bias"] is True
    assert coverage["total_instruments"] == 150
    assert coverage["official_listing_dates"] == 101
    assert coverage["unknown_listing_dates"] == 49
    assert universe["coverage"]["is_point_in_time_complete"] is False
    assert actions["all_actions_supported_by_official_price_gap"] is True
    assert len(actions["price_gap_verification"]) == 11
    assert all(item["supported"] is True for item in actions["price_gap_verification"])

    for horizon in ("short_1_session", "medium_3_sessions", "long_5_sessions"):
        detail = meta["horizons"][horizon]
        assert detail["split_audit"]["passed"] is True
        assert detail["label_audit"]["passed"] is True
        assert detail["label_audit"]["error_count"] == 0
        assert detail["missing_target_breakdown"]["target_session_bar_missing"] == 0

    dataset = np.load(ARTIFACTS / "dataset.npz", allow_pickle=False)
    arrays = {key: dataset[key] for key in dataset.files}
    digest = hashlib.sha256()
    digest.update("|".join(FEATURES).encode("utf-8"))
    for key in sorted(arrays):
        digest.update(key.encode("utf-8"))
        digest.update(np.ascontiguousarray(arrays[key]).tobytes())
    assert digest.hexdigest() == meta["hashes"]["dataset_content_sha256"]
    file_digest = hashlib.sha256((ARTIFACTS / "dataset.npz").read_bytes()).hexdigest()
    assert file_digest == meta["hashes"]["dataset_file_sha256"]


@pytest.mark.skipif(
    not (ARTIFACTS / "feature_drift_report.json").exists()
    or not (ARTIFACTS / "baseline_results.json").exists(),
    reason="Phase 6 drift or baseline artifacts are absent",
)
def test_phase5_untouched_drift_and_baseline_evidence_artifacts():
    phase5_file = PHASE5 / "dataset.npz"
    if phase5_file.exists():
        assert hashlib.sha256(phase5_file.read_bytes()).hexdigest() == (
            "8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f"
        )
    drift = json.loads((ARTIFACTS / "feature_drift_report.json").read_text(encoding="utf-8"))
    reproduction = drift["phase5_reproduction"]
    assert reproduction["horizons"]["short_1_session"]["count_over_0_2"] == 14
    assert reproduction["horizons"]["medium_3_sessions"]["count_over_0_2"] == 14
    assert reproduction["horizons"]["long_5_sessions"]["count_over_0_2"] == 4
    assert len(reproduction["short_medium_union"]) == 14
    assert drift["checks"]["raw_verification_all_passed"] is True
    assert drift["checks"]["prefix_invariance"]["passed"] is True
    assert drift["summary"]["features_removed_for_psi"] == []
    assert {item["feature"] for item in drift["investigations"]} >= set(
        reproduction["short_medium_union"]
    )
    classifications = {item["classification"] for item in drift["investigations"]}
    assert classifications <= {
        "Stable",
        "Genuine regime-sensitive drift",
        "Data-quality affected",
        "Leakage affected",
        "Unreliable",
        "Insufficient evidence",
    }

    baseline = json.loads((ARTIFACTS / "baseline_results.json").read_text(encoding="utf-8"))
    for horizon in ("short_1_session", "medium_3_sessions", "long_5_sessions"):
        detail = baseline["horizons"][horizon]
        assert detail["acceptance"]["any_model_meets_research_target"] is False
        assert detail["acceptance"]["any_model_meets_strict_target"] is False
        holdout = detail["splits"]["holdout"]["models"]
        assert len(holdout) == 12
        for record in holdout.values():
            checks = record["consistency"]
            assert all(value is True for value in checks.values() if isinstance(value, bool))
            assert record["metrics"]["coverage"] == 1.0
        assert "accuracy" in detail["validation_selected_holdout"]["metrics"]
        assert "cluster_bootstrap_date" in detail["validation_selected_holdout"]

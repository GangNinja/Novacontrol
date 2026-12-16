"""Deterministic session identity, duplicate and conflict diagnostics."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from novacontrol.novamarket.marketdata.dedupe import (
    bar_values_match,
    daily_bar_diagnostics,
    daily_bar_identity,
    one_close_per_session,
)

DAY = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
YAHOO_DAY = datetime(2026, 12, 9, 3, 45, tzinfo=UTC)


def _bar(
    provider: str,
    *,
    open: str = "100.00",
    high: str = "104.00",
    low: str = "99.00",
    close: str = "103.00",
    observed: datetime = DAY,
    instrument: str = "XBOM:RELIANCE",
) -> SimpleNamespace:
    return SimpleNamespace(
        instrument_id=instrument,
        provider=provider,
        interval="1d",
        open=open,
        high=high,
        low=low,
        close=close,
        volume="1000",
        observed_at=observed,
        source_timezone="Asia/Kolkata",
        bar_id=f"bar_{provider}",
    )


def test_identity_is_one_per_instrument_session_and_ignores_provider() -> None:
    yahoo = _bar("yahoo", observed=YAHOO_DAY)
    official = _bar("bse_bhavcopy")
    assert daily_bar_identity(yahoo) == daily_bar_identity(official)
    assert daily_bar_identity(yahoo) == "XBOM:RELIANCE|1d|2026-12-09"


def test_identical_values_with_float_noise_are_one_duplicate_not_a_conflict() -> None:
    official = _bar("bse_bhavcopy")
    yahoo = _bar(
        "yahoo",
        open="100.000001",
        high="104.000004",
        low="98.999999",
        close="103.000002",
        observed=YAHOO_DAY,
    )
    assert bar_values_match(official, yahoo) is True
    report = daily_bar_diagnostics([official, yahoo])
    assert report.identical_cross_provider == ("2026-12-09",)
    assert report.conflicting == ()
    assert report.same_provider == ()
    assert report.duplicate_sessions == ("2026-12-09",)


def test_a_conflicting_close_is_separated_from_an_identical_duplicate() -> None:
    official = _bar("bse_bhavcopy")
    yahoo = _bar("yahoo", close="103.50", observed=YAHOO_DAY)
    report = daily_bar_diagnostics([official, yahoo])
    assert report.conflicting == ("2026-12-09",)
    assert report.identical_cross_provider == ()
    assert report.has_conflict is True


def test_conflicting_high_or_low_is_a_conflict() -> None:
    official = _bar("bse_bhavcopy")
    high = _bar("yahoo", high="104.50", observed=YAHOO_DAY)
    low = _bar("nse_bhavcopy", low="98.50", observed=YAHOO_DAY)
    assert daily_bar_diagnostics([official, high]).conflicting == ("2026-12-09",)
    assert daily_bar_diagnostics([official, low]).conflicting == ("2026-12-09",)


def test_same_provider_identical_rows_are_reported_separately() -> None:
    first = _bar("bse_bhavcopy")
    second = _bar("bse_bhavcopy", open="100.001")
    report = daily_bar_diagnostics([first, second])
    assert report.same_provider == ("2026-12-09",)
    assert report.identical_cross_provider == ()
    assert report.conflicting == ()


def test_effective_close_prefers_the_official_row() -> None:
    yahoo = _bar("yahoo", close="103.50", observed=YAHOO_DAY)
    official = _bar("bse_bhavcopy", close="103.00")
    chosen = one_close_per_session([yahoo, official])
    assert len(chosen) == 1
    assert chosen[0].provider == "bse_bhavcopy"
    assert chosen[0].close == "103.00"

"""Fail-closed C7 readiness and validated paper-portfolio selection.

Pins the 30 November 2026 defect: the gate returned ``ready=true`` with 20 PASS,
3 NOT RUN and 2 WARN, while a stale BSE quote and empty ``portfolio_ids`` went
unreported. Every mandatory prerequisite now has to PASS, a required check that
never ran cannot disappear, and the paper selection has one validated door.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from novacontrol.novamarket.autonomy.models import (
    AutonomyStateError,
    AutonomyValidationError,
)
from novacontrol.novamarket.autonomy.portfolio_config import (
    PortfolioSelectionError,
    apply_portfolio_selection,
    read_candidates,
    select_paper_portfolios,
    validate_selection,
)
from novacontrol.novamarket.autonomy.readiness import (
    ReadinessError,
    Requirement,
    RequirementStatus,
    evaluate_readiness,
)
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.marketdata.dedupe import (
    CONFLICT_REVIEW_RECORD_KIND,
    OFFICIAL_AUTHORITATIVE_RESOLUTION,
)
from novacontrol.novamarket.preflight import (
    NM08_MAX_DATA_AGE_HOURS,
    QuoteProbe,
    build_optional_requirements,
    evaluate_c7_readiness,
    mandatory_requirement_names,
    read_store_snapshot,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 30, 9, 35, tzinfo=IST)
FRESH_BSE_OBSERVED = datetime(2026, 11, 30, 3, 50, 42, tzinfo=UTC)
FRESH_RETRIEVED = datetime(2026, 11, 30, 4, 5, 49, tzinfo=UTC)
FRIDAY_OBSERVED = datetime(2026, 11, 27, 10, 29, 58, tzinfo=UTC)
FRIDAY_RETRIEVED = datetime(2026, 11, 30, 3, 50, 3, tzinfo=UTC)

_EXTRA_SCHEMA = """
CREATE TABLE IF NOT EXISTS market_instruments (
    instrument_id TEXT PRIMARY KEY, symbol TEXT NOT NULL, name TEXT NOT NULL DEFAULT '',
    asset_class TEXT NOT NULL DEFAULT 'equity', exchange TEXT NOT NULL,
    mic TEXT NOT NULL, currency TEXT NOT NULL, timezone TEXT NOT NULL,
    provider_symbols_json TEXT NOT NULL DEFAULT '{}',
    trading_status TEXT NOT NULL DEFAULT 'unknown',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS market_bars (
    instrument_id TEXT NOT NULL, interval TEXT NOT NULL, observed_at TEXT NOT NULL,
    close TEXT NOT NULL, open TEXT, high TEXT, low TEXT, volume TEXT,
    provider TEXT NOT NULL, bar_id TEXT NOT NULL DEFAULT '',
    source_timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata'
);
CREATE TABLE IF NOT EXISTS market_corrections (
    id INTEGER PRIMARY KEY AUTOINCREMENT, record_kind TEXT NOT NULL,
    record_id TEXT NOT NULL, instrument_id TEXT NOT NULL, provider TEXT NOT NULL,
    previous_payload_json TEXT NOT NULL, incoming_payload_json TEXT NOT NULL,
    detected_at TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS portfolios (
    portfolio_id TEXT PRIMARY KEY, name TEXT NOT NULL, horizon TEXT NOT NULL,
    funding_wallet_id TEXT NOT NULL, wallet_id TEXT NOT NULL,
    initial_capital TEXT NOT NULL, realized_pnl TEXT NOT NULL DEFAULT '0.00',
    status TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT '', last_evaluated_at TEXT,
    last_rebalanced_at TEXT, closed_at TEXT, close_reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS wallets (
    wallet_id TEXT PRIMARY KEY, owner TEXT NOT NULL, label TEXT NOT NULL DEFAULT '',
    currency TEXT NOT NULL, status TEXT NOT NULL, system INTEGER NOT NULL DEFAULT 0,
    balance TEXT NOT NULL, balance_paise INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS portfolio_capital (
    id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id TEXT NOT NULL,
    transaction_id TEXT NOT NULL, direction TEXT NOT NULL, amount TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS strategies (
    strategy_id TEXT PRIMARY KEY, version TEXT NOT NULL, status TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS risk_policies (
    policy_id TEXT PRIMARY KEY, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS execution_orders (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE IF NOT EXISTS execution_fills (id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE IF NOT EXISTS portfolio_positions (id INTEGER PRIMARY KEY AUTOINCREMENT);
"""


def _store(tmp_path: Path, mic: str = "XNSE", **options: object) -> Path:
    """An isolated store with the schema and rows a C7 environment needs."""

    path = tmp_path / f"{mic.lower()}.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    AutonomyStore(path).close()
    portfolio_ids = tuple(
        options.get("portfolio_ids", (f"pf_{mic.lower()}",))
    )  # type: ignore[arg-type]
    stored_portfolios = tuple(
        options.get("portfolios", portfolio_ids)
    )  # type: ignore[arg-type]
    exchange = str(options.get("monitoring_exchange", mic))
    instrument_mic = str(options.get("instrument_mic", mic))
    extra_mic = options.get("extra_instrument_mic")
    currency = str(options.get("currency", "INR"))
    wallet_status = str(options.get("wallet_status", "active"))
    balance = str(options.get("balance", "100000.00"))
    funding = options.get("funding", "100000.00")
    portfolio_status = str(options.get("portfolio_status", "active"))
    periods = tuple(options.get("strategy_periods", (3, 9)))  # type: ignore[arg-type]
    horizons = options.get("horizons", ["short_term"])
    risk_max_age = options.get("risk_max_age", 24)
    bar_sessions = options.get("bar_sessions", ["2026-11-27"])
    duplicate_sessions = options.get("duplicate_bar_sessions")
    official_bar = options.get("official_bar") or {
        "open": "1380.00",
        "high": "1390.00",
        "low": "1375.00",
        "close": "1382.60",
        "volume": "1000",
    }
    cycle_present = bool(options.get("cycle_present", True))
    cycle_eligible = int(options.get("cycle_eligible", 1))
    counts = int(options.get("orders", 0))

    conn = sqlite3.connect(path)
    try:
        conn.executescript(_EXTRA_SCHEMA)
        conn.execute(
            "UPDATE autonomy_config SET portfolio_ids_json = ?, auto_start = ?, "
            "lease_seconds = 60, max_cycle_seconds = 30 WHERE id = 1",
            (
                json.dumps(list(portfolio_ids)),
                1 if options.get("auto_start") else 0,
            ),
        )
        conn.execute(
            "UPDATE autonomy_runtime SET mode = ?, runtime_state = ?, owner_id = ?, "
            "lease_token = ?, active_cycle_id = ? WHERE id = 1",
            (
                str(options.get("mode", "disabled")),
                str(options.get("runtime_state", "stopped")),
                str(options.get("owner", "")),
                str(options.get("lease", "")),
                options.get("active_cycle"),
            ),
        )
        conn.execute(
            "UPDATE autonomy_monitoring_config SET exchange = ? WHERE id = 1",
            (exchange,),
        )
        symbol = "RELIANCE"
        suffix = ".NS" if mic == "XNSE" else ".BO"
        venues = [
            (instrument_mic, "NSE" if instrument_mic == "XNSE" else "BSE", suffix)
        ]
        if extra_mic:
            venues.append(
                (
                    str(extra_mic),
                    "NSE" if extra_mic == "XNSE" else "BSE",
                    ".NS" if extra_mic == "XNSE" else ".BO",
                )
            )
        for venue_mic, venue, venue_suffix in venues:
            conn.execute(
                "INSERT INTO market_instruments (instrument_id, symbol, name, "
                "asset_class, exchange, mic, currency, timezone, "
                "provider_symbols_json, created_at, updated_at) "
                "VALUES (?, ?, 'Reliance Industries Ltd', 'equity', ?, ?, 'INR', "
                "'Asia/Kolkata', ?, '2026-11-26T00:00:00+00:00', "
                "'2026-11-26T00:00:00+00:00')",
                (
                    f"{venue_mic}:{symbol}",
                    symbol,
                    venue,
                    venue_mic,
                    json.dumps({"yahoo": f"{symbol}{venue_suffix}"}),
                ),
            )
        for session in bar_sessions:  # type: ignore[union-attr]
            observed = f"{session}T10:00:00+00:00"
            conn.execute(
                "INSERT INTO market_bars (instrument_id, interval, observed_at, "
                "close, open, high, low, volume, provider, bar_id, source_timezone) "
                "VALUES (?, '1d', ?, ?, ?, ?, ?, ?, 'bse_bhavcopy', ?, 'Asia/Kolkata')",
                (
                    f"{instrument_mic}:{symbol}",
                    observed,
                    official_bar["close"],  # type: ignore[index]
                    official_bar["open"],  # type: ignore[index]
                    official_bar["high"],  # type: ignore[index]
                    official_bar["low"],  # type: ignore[index]
                    official_bar["volume"],  # type: ignore[index]
                    f"bar_bse_{instrument_mic}_{session.replace('-', '')}",
                ),
            )
            duplicate_here = bool(options.get("duplicate_bar_session")) and (
                duplicate_sessions is None
                or session in duplicate_sessions  # type: ignore[operator]
            )
            if duplicate_here:
                candidate_bar = options.get("candidate_bar")
                if candidate_bar is None:
                    duplicate_close = (
                        "1399.00"
                        if options.get("conflicting_bar_close")
                        else "1382.600001"
                        if options.get("duplicate_bar_noise")
                        else "1382.60"
                    )
                    duplicate_open = (
                        "1500.00"
                        if options.get("conflicting_bar_ohlc")
                        else "1380.00"
                    )
                    candidate_bar = {
                        "open": duplicate_open,
                        "high": "1390.00",
                        "low": "1375.00",
                        "close": duplicate_close,
                        "volume": "1000",
                    }
                conn.execute(
                    "INSERT INTO market_bars (instrument_id, interval, observed_at, "
                    "close, open, high, low, volume, provider, bar_id, source_timezone) "
                    "VALUES (?, '1d', ?, ?, ?, ?, ?, ?, 'yahoo', ?, 'Asia/Kolkata')",
                    (
                        f"{instrument_mic}:{symbol}",
                        f"{session}T03:45:00+00:00",
                        candidate_bar["close"],  # type: ignore[index]
                        candidate_bar["open"],  # type: ignore[index]
                        candidate_bar["high"],  # type: ignore[index]
                        candidate_bar["low"],  # type: ignore[index]
                        candidate_bar["volume"],  # type: ignore[index]
                        f"bar_yahoo_{instrument_mic}_{session.replace('-', '')}",
                    ),
                )
        portfolios: list[str] = list(stored_portfolios)
        if options.get("second_portfolio"):
            portfolios.append("pf_b")
        for index, portfolio_id in enumerate(portfolios):
            wallet_id = f"pfw_{portfolio_id}"
            conn.execute(
                "INSERT INTO wallets (wallet_id, owner, label, currency, status, "
                "balance) VALUES (?, 'novamarket:portfolio', 'paper', ?, ?, ?)",
                (wallet_id, currency, wallet_status, balance),
            )
            conn.execute(
                "INSERT INTO portfolios (portfolio_id, name, horizon, "
                "funding_wallet_id, wallet_id, initial_capital, status, created_at, "
                "updated_at) VALUES (?, ?, ?, 'wal_funding', ?, '100000.00', ?, "
                "'2026-11-26T00:00:00+00:00', '2026-11-26T00:00:00+00:00')",
                (
                    portfolio_id,
                    f"paper {portfolio_id}",
                    str(options.get("horizon", "short_term")),
                    wallet_id,
                    portfolio_status if index == 0 else "active",
                ),
            )
            if funding is not None:
                conn.execute(
                    "INSERT INTO portfolio_capital (portfolio_id, transaction_id, "
                    "direction, amount, at) VALUES (?, ?, 'funding', ?, "
                    "'2026-11-26T00:00:00+00:00')",
                    (portfolio_id, f"txn_{portfolio_id}", str(funding)),
                )
        conn.execute(
            "INSERT INTO strategies (strategy_id, version, status, payload) "
            "VALUES ('strat_a', 'nm09-trend_sma-1.0', 'active', ?)",
            (
                json.dumps(
                    {
                        "strategy_id": "strat_a",
                        "version": "nm09-trend_sma-1.0",
                        "status": "active",
                        "horizons": horizons,
                        "config": {
                            "fast_period": periods[0],
                            "slow_period": periods[1],
                            "max_data_age_hours": 72.0,
                        },
                    }
                ),
            ),
        )
        conn.execute(
            "INSERT INTO risk_policies (policy_id, payload) VALUES "
            "('short_term', ?)",
            (
                json.dumps(
                    {
                        "policy_id": "short_term",
                        "version": "nm08-risk-1.0",
                        "max_data_age_hours": risk_max_age,
                        "max_position_weight": "0.25",
                        "max_invested_fraction": "0.90",
                        "min_cash_fraction": "0.10",
                        "max_drawdown_pct": "12",
                    }
                ),
            ),
        )
        if cycle_present:
            conn.execute(
                "INSERT INTO autonomy_monitoring_cycles (cycle_id, cycle_key, "
                "owner_id, mode, exchange, trading_date, calendar_verified, "
                "session_eligible, phase, status, started_at) VALUES "
                "('mon_prev', 'key_prev', 'owner', 'monitoring', ?, '2026-11-27', 1, "
                "?, 'completed', 'completed', '2026-11-27T04:00:00+00:00')",
                (mic, cycle_eligible),
            )
        for _ in range(counts):
            conn.execute("INSERT INTO execution_orders DEFAULT VALUES")
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()
    (path.parent / "novamarket.json").write_text(
        json.dumps(
            {
                "config": {
                    "data_providers": ["yahoo"],
                    "universe": [f"{mic}:RELIANCE"],
                }
            }
        ),
        encoding="utf-8",
    )
    return path


def _quote(
    mic: str,
    *,
    observed: datetime = FRESH_BSE_OBSERVED,
    retrieved: datetime = FRESH_RETRIEVED,
    ok: bool = True,
    error: str = "",
    currency: str = "INR",
    timezone: str = "Asia/Kolkata",
    delay: int = 900,
) -> QuoteProbe:
    return QuoteProbe(
        exchange="NSE" if mic == "XNSE" else "BSE",
        provider="yahoo",
        provider_symbol="RELIANCE.NS" if mic == "XNSE" else "RELIANCE.BO",
        ok=ok,
        price="1383.10",
        currency=currency,
        observed_at=observed,
        retrieved_at=retrieved,
        source_timezone=timezone,
        provider_delay_seconds=delay,
        error=error,
    )


def _report(tmp_path: Path, **options: object) -> object:
    xnse = read_store_snapshot(
        _store(
            tmp_path,
            "XNSE",
            **{key: value for key, value in options.items() if not key.startswith("xbom_")},
        ),
        mic="XNSE",
    )
    xbom = read_store_snapshot(
        _store(
            tmp_path,
            "XBOM",
            **{
                key.removeprefix("xbom_"): value
                for key, value in options.items()
                if key.startswith("xbom_")
            },
        ),
        mic="XBOM",
    )
    quotes = {
        "XNSE": _quote("XNSE", observed=FRESH_BSE_OBSERVED),
        "XBOM": _quote("XBOM", observed=FRESH_BSE_OBSERVED),
    }
    return evaluate_c7_readiness([xnse, xbom], quotes, now=NOW)


BSE_CONFLICT_WINDOW_SESSIONS = [
    "2026-11-13",
    "2026-11-16",
    "2026-11-17",
    "2026-11-18",
    "2026-11-19",
    "2026-11-20",
    "2026-11-23",
    "2026-11-25",
    "2026-11-26",
    "2026-11-27",
]

KNOWN_XBOM_CONFLICTS = [
    (
        "2026-11-13",
        {
            "open": "1337.00",
            "high": "1351.00",
            "low": "1324.05",
            "close": "1339.60",
            "volume": "1553535",
        },
        {
            "open": "1332.0999755859375",
            "high": "1351.0",
            "low": "1330.0",
            "close": "1339.5999755859375",
            "volume": "1553535",
        },
    ),
    (
        "2026-11-23",
        {
            "open": "1377.60",
            "high": "1389.95",
            "low": "1347.50",
            "close": "1352.50",
            "volume": "558137",
        },
        {
            "open": "1384.300048828125",
            "high": "1387.300048828125",
            "low": "1347.5",
            "close": "1352.5",
            "volume": "558137",
        },
    ),
]


def _record_conflict_review(
    path: Path,
    session: str,
    *,
    source_sha256: str = "a" * 64,
    resolution: str = OFFICIAL_AUTHORITATIVE_RESOLUTION,
    source_file: str = "BSE_official.csv",
) -> None:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM market_bars WHERE interval = '1d' "
                "AND substr(observed_at, 1, 10) = ? ORDER BY provider",
                (session,),
            )
        ]
        official = next(row for row in rows if row["provider"] == "bse_bhavcopy")
        candidate = next(row for row in rows if row["provider"] != "bse_bhavcopy")
        keys = (
            "bar_id",
            "provider",
            "observed_at",
            "open",
            "high",
            "low",
            "close",
            "volume",
        )
        detail = {
            "resolution": resolution,
            "source_file": source_file,
            "source_sha256": source_sha256,
            "official_bar_id": official["bar_id"],
            "trade_date": session,
        }
        conn.execute(
            "INSERT INTO market_corrections (record_kind, record_id, "
            "instrument_id, provider, previous_payload_json, "
            "incoming_payload_json, detected_at, detail) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                CONFLICT_REVIEW_RECORD_KIND,
                f"{official['instrument_id']}|1d|{session}",
                official["instrument_id"],
                "bse_bhavcopy",
                json.dumps({key: candidate[key] for key in keys}),
                json.dumps({key: official[key] for key in keys}),
                "2026-11-30T00:00:00+00:00",
                json.dumps(detail),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _conflict_report(
    tmp_path: Path,
    session: str,
    official_bar: dict[str, str],
    candidate_bar: dict[str, str],
    **review: object,
) -> tuple[object, Path]:
    xnse = read_store_snapshot(_store(tmp_path, "XNSE"), mic="XNSE")
    xbom_path = _store(
        tmp_path,
        "XBOM",
        bar_sessions=BSE_CONFLICT_WINDOW_SESSIONS,
        duplicate_bar_session=True,
        duplicate_bar_sessions=[session],
        official_bar=official_bar,
        candidate_bar=candidate_bar,
    )
    _record_conflict_review(xbom_path, session, **review)  # type: ignore[arg-type]
    xbom = read_store_snapshot(xbom_path, mic="XBOM")
    quotes = {
        "XNSE": _quote("XNSE", observed=FRESH_BSE_OBSERVED),
        "XBOM": _quote("XBOM", observed=FRESH_BSE_OBSERVED),
    }
    return evaluate_c7_readiness([xnse, xbom], quotes, now=NOW), xbom_path


# --------------------------------------------------------------------------
# Aggregation semantics: fail closed, never by aggregate count
# --------------------------------------------------------------------------


def test_all_mandatory_pass_is_ready() -> None:
    report = evaluate_readiness(
        [
            Requirement("a", RequirementStatus.PASS),
            Requirement("b", "PASS"),
            Requirement("optional", "NOT RUN", mandatory=False),
        ],
        required=["a", "b"],
        now=NOW,
    )
    assert report.ready is True
    assert report.blocking == ()
    assert report.counts["pass"] == 2


def test_mandatory_fail_blocks() -> None:
    report = evaluate_readiness([Requirement("a", "FAIL", detail="broke")], now=NOW)
    assert report.ready is False
    assert report.blocking == ("a",)
    assert "failed: broke" in report.unmet[0]["reason"]


def test_mandatory_not_run_blocks() -> None:
    report = evaluate_readiness(
        [Requirement("a", "NOT RUN", detail="no provider call")], now=NOW
    )
    assert report.ready is False
    assert "did not run" in report.unmet[0]["reason"]


def test_mandatory_blocked_blocks() -> None:
    report = evaluate_readiness([Requirement("a", "BLOCKED")], now=NOW)
    assert report.ready is False
    assert report.blocking == ("a",)


def test_mandatory_warn_blocks_without_justification() -> None:
    report = evaluate_readiness(
        [Requirement("a", "WARN", detail="bar is 65.83h old")], now=NOW
    )
    assert report.ready is False
    assert "no documented non-blocking justification" in report.unmet[0]["reason"]


def test_mandatory_warn_passes_only_with_documented_justification() -> None:
    report = evaluate_readiness(
        [
            Requirement(
                "a",
                "WARN",
                non_blocking_reason="provider contract documents a 900s delay",
            )
        ],
        now=NOW,
    )
    assert report.ready is True
    assert report.unmet == ()


def test_optional_diagnostics_never_block() -> None:
    report = evaluate_readiness(
        [
            Requirement("a", "PASS"),
            Requirement("warn", "WARN", mandatory=False),
            Requirement("not_run", "NOT RUN", mandatory=False),
            Requirement("fail", "FAIL", mandatory=False),
        ],
        now=NOW,
    )
    assert report.ready is True
    assert report.blocking == ()


def test_unknown_status_is_blocked() -> None:
    report = evaluate_readiness([Requirement("a", "SKIPPED-ISH")], now=NOW)
    assert report.ready is False
    assert "unrecognised status" in report.unmet[0]["reason"]


def test_a_required_check_with_no_evidence_cannot_disappear() -> None:
    report = evaluate_readiness(
        [Requirement("a", "PASS")], required=["a", "live_quote_freshness"], now=NOW
    )
    assert report.ready is False
    assert report.blocking == ("live_quote_freshness",)
    assert "no evidence was supplied" in report.unmet[0]["reason"]


def test_duplicate_requirement_is_refused() -> None:
    with pytest.raises(ReadinessError, match="duplicate"):
        evaluate_readiness(
            [Requirement("a", "PASS"), Requirement("a", "FAIL")], now=NOW
        )


def test_blank_name_and_wrong_type_are_refused() -> None:
    with pytest.raises(ReadinessError):
        Requirement("  ", "PASS")
    with pytest.raises(ReadinessError):
        evaluate_readiness(["not-a-requirement"], now=NOW)  # type: ignore[list-item]


def test_reported_unrecognised_status_is_kept_for_the_report() -> None:
    report = evaluate_readiness([Requirement("a", "green")], now=NOW)
    assert report.requirements[0].reported_status == "green"
    assert report.requirements[0].status is RequirementStatus.BLOCKED


def test_the_historical_20_3_2_preflight_can_never_be_ready() -> None:
    """The exact 30 November report: 20 PASS / 3 NOT RUN / 2 WARN, ready=true."""

    names = [f"pass_{index}" for index in range(20)]
    items = [Requirement(name, "PASS") for name in names]
    items += [
        Requirement("live_quote_freshness", "NOT RUN", detail="no provider call"),
        Requirement("live_provider_availability", "NOT RUN", detail="no call"),
        Requirement("runtime_lease", "NOT RUN", detail="no runtime started"),
        Requirement("strategy_age_gate.XNSE", "WARN", detail="65.83h bar"),
        Requirement("strategy_age_gate.XBOM", "WARN", detail="65.83h bar"),
    ]
    report = evaluate_readiness(items, now=NOW)
    assert report.ready is False
    assert report.counts["pass"] == 20
    assert report.counts["not_run"] == 3
    assert report.counts["warn"] == 2
    assert set(report.blocking) == {
        "live_quote_freshness",
        "live_provider_availability",
        "runtime_lease",
        "strategy_age_gate.XNSE",
        "strategy_age_gate.XBOM",
    }


# --------------------------------------------------------------------------
# The assembled C7 gate
# --------------------------------------------------------------------------


def test_a_complete_environment_is_ready(tmp_path: Path) -> None:
    report = _report(tmp_path)
    assert report.ready is True, report.unmet  # type: ignore[attr-defined]
    names = {row["precondition"] for row in report.to_dict()["items"]}  # type: ignore[attr-defined]
    assert set(mandatory_requirement_names(["XNSE", "XBOM"])) <= names
    assert report.counts["blocking"] == 0  # type: ignore[attr-defined]


def test_empty_portfolio_ids_block_readiness(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        portfolio_ids=(),
        portfolios=("pf_xnse",),
        xbom_portfolio_ids=(),
        xbom_portfolios=("pf_xbom",),
    )
    assert report.ready is False
    assert "portfolio_selection.XNSE" in report.blocking
    row = report.item("portfolio_selection.XNSE")
    assert row is not None and "portfolio_ids is empty" in str(row.detail)


def test_the_stale_bse_quote_blocks_readiness(tmp_path: Path) -> None:
    xnse = read_store_snapshot(_store(tmp_path, "XNSE"), mic="XNSE")
    xbom = read_store_snapshot(_store(tmp_path, "XBOM"), mic="XBOM")
    quotes = {
        "XNSE": _quote("XNSE", observed=FRESH_BSE_OBSERVED),
        "XBOM": _quote(
            "XBOM", observed=FRIDAY_OBSERVED, retrieved=FRIDAY_RETRIEVED
        ),
    }
    report = evaluate_c7_readiness([xnse, xbom], quotes, now=NOW)
    assert report.ready is False
    assert {
        "quote_timestamp.XBOM",
        "quote_freshness.XBOM",
        "nm08_max_data_age.XBOM",
    } <= set(report.blocking)
    freshness = report.item("quote_freshness.XBOM")
    assert freshness is not None and freshness.status is RequirementStatus.FAIL
    assert "stale" in str(freshness.detail).lower()
    # NSE is unaffected: the gate reports per exchange, never in aggregate.
    assert "quote_freshness.XNSE" not in report.blocking


def test_a_previous_session_quote_is_not_current_while_open(tmp_path: Path) -> None:
    xnse = read_store_snapshot(_store(tmp_path, "XNSE"), mic="XNSE")
    xbom = read_store_snapshot(_store(tmp_path, "XBOM"), mic="XBOM")
    quotes = {
        "XNSE": _quote("XNSE"),
        "XBOM": _quote(
            "XBOM",
            observed=datetime(2026, 11, 27, 4, 0, tzinfo=UTC),
            retrieved=FRIDAY_RETRIEVED,
        ),
    }
    report = evaluate_c7_readiness([xnse, xbom], quotes, now=NOW)
    stamp = report.item("quote_timestamp.XBOM")
    assert stamp is not None and stamp.satisfied is False
    assert "not today's session" in stamp.reason


def test_a_provider_failure_blocks_and_is_named(tmp_path: Path) -> None:
    xnse = read_store_snapshot(_store(tmp_path, "XNSE"), mic="XNSE")
    xbom = read_store_snapshot(_store(tmp_path, "XBOM"), mic="XBOM")
    quotes = {
        "XNSE": _quote("XNSE"),
        "XBOM": _quote("XBOM", ok=False, error="ProviderTimeoutError: timed out"),
    }
    report = evaluate_c7_readiness([xnse, xbom], quotes, now=NOW)
    assert report.ready is False
    assert "provider_readiness" in report.blocking
    assert "ProviderTimeoutError" in str(report.item("provider_readiness").detail)  # type: ignore[union-attr]


def test_a_portfolio_from_the_other_environment_blocks_isolation(tmp_path: Path) -> None:
    xnse = read_store_snapshot(
        _store(tmp_path, "XNSE", portfolio_ids=("pf_shared",)), mic="XNSE"
    )
    # XBOM selects the id that XNSE also holds.
    xbom = read_store_snapshot(
        _store(tmp_path, "XBOM", portfolio_ids=("pf_shared",)), mic="XBOM"
    )
    report = evaluate_c7_readiness(
        [xnse, xbom],
        {"XNSE": _quote("XNSE"), "XBOM": _quote("XBOM")},
        now=NOW,
    )
    assert report.ready is False
    association = report.item("portfolio_exchange_association.XNSE")
    assert association is not None and association.satisfied is False
    assert "other environment" in association.reason


def test_an_instrument_from_another_exchange_blocks_isolation(tmp_path: Path) -> None:
    report = _report(tmp_path, extra_instrument_mic="XBOM")
    assert report.ready is False
    association = report.item("portfolio_exchange_association.XNSE")
    assert association is not None and association.satisfied is False
    assert "another exchange's instrument" in association.reason


def test_a_missing_completed_session_blocks_the_bar_requirement(
    tmp_path: Path,
) -> None:
    report = _report(tmp_path, bar_sessions=["2026-11-26"])
    assert report.ready is False
    bar = report.item("daily_bar_completeness.XNSE")
    assert bar is not None and bar.satisfied is False
    assert "missing" in bar.reason
    assert "2026-11-27" in bar.reason


def test_an_older_missing_session_blocks_even_when_the_newest_bar_exists(
    tmp_path: Path,
) -> None:
    # 24 November is a holiday; 25 and 26 are missing.  The newest bar is the
    # last completed session, so only a sequence check can find the hole.
    report = _report(
        tmp_path, bar_sessions=["2026-11-24", "2026-11-27"]
    )
    assert report.ready is False
    bar = report.item("daily_bar_completeness.XNSE")
    assert bar is not None and bar.satisfied is False
    assert "2026-11-25" in bar.reason and "2026-11-26" in bar.reason
    assert bar.detail["session_sequence_checked"] is True
    assert bar.detail["missing_session_count"] == 2


def test_conflicting_provider_closes_block_the_bar_requirement(
    tmp_path: Path,
) -> None:
    report = _report(
        tmp_path,
        duplicate_bar_session=True,
        conflicting_bar_close=True,
    )
    assert report.ready is False
    bar = report.item("daily_bar_completeness.XNSE")
    assert bar is not None and bar.satisfied is False
    assert "provider records disagree" in bar.reason
    assert "2026-11-27" in bar.detail["provider_conflicts"]


def test_conflicting_provider_ohlc_with_an_equal_close_is_a_conflict(
    tmp_path: Path,
) -> None:
    """The store snapshot must load OHLC, not compare close-only rows."""

    report = _report(
        tmp_path,
        duplicate_bar_session=True,
        conflicting_bar_ohlc=True,
    )
    assert report.ready is False
    bar = report.item("daily_bar_completeness.XNSE")
    assert bar is not None and bar.satisfied is False
    assert "2026-11-27" in bar.detail["provider_conflicts"]


@pytest.mark.parametrize(
    ("session", "official_bar", "candidate_bar"), KNOWN_XBOM_CONFLICTS
)
def test_verified_official_review_resolves_known_conflict_without_deleting_rows(
    tmp_path: Path,
    session: str,
    official_bar: dict[str, str],
    candidate_bar: dict[str, str],
) -> None:
    report, xbom_path = _conflict_report(
        tmp_path, session, official_bar, candidate_bar
    )
    assert report.ready is True, report.unmet  # type: ignore[attr-defined]
    bar = report.item("daily_bar_completeness.XBOM")  # type: ignore[attr-defined]
    assert bar is not None and bar.satisfied is True
    detail = bar.detail or {}
    assert session in detail["provider_conflicts"]
    assert session in detail["resolved_provider_conflicts"]
    assert detail["unresolved_provider_conflicts"] == []
    conn = sqlite3.connect(xbom_path)
    try:
        rows = conn.execute(
            "SELECT provider, open, high, low, close, volume FROM market_bars "
            "WHERE interval = '1d' AND substr(observed_at, 1, 10) = ? "
            "ORDER BY provider",
            (session,),
        ).fetchall()
    finally:
        conn.close()
    assert {row[0] for row in rows} == {"bse_bhavcopy", "yahoo"}
    official_row = next(row for row in rows if row[0] == "bse_bhavcopy")
    assert official_row[4] == official_bar["close"]
    assert official_row[5] == official_bar["volume"]


def test_unverified_conflict_review_does_not_hide_a_provider_conflict(
    tmp_path: Path,
) -> None:
    session, official_bar, candidate_bar = KNOWN_XBOM_CONFLICTS[0]
    report, _ = _conflict_report(
        tmp_path,
        session,
        official_bar,
        candidate_bar,
        source_sha256="not-a-sha256",
    )
    assert report.ready is False  # type: ignore[attr-defined]
    bar = report.item("daily_bar_completeness.XBOM")  # type: ignore[attr-defined]
    assert bar is not None and bar.satisfied is False
    detail = bar.detail or {}
    assert session in detail["provider_conflicts"]
    assert session in detail["unresolved_provider_conflicts"]
    assert detail["resolved_provider_conflicts"] == []


def test_an_active_lease_blocks_the_environment(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        mode="monitoring",
        runtime_state="running",
        owner="runtime-1",
        lease="lease-token",
        auto_start=True,
    )
    assert report.ready is False
    isolation = report.item("runtime_isolation.XNSE")
    assert isolation is not None and isolation.satisfied is False
    assert isolation.status is RequirementStatus.BLOCKED


def test_a_risk_policy_above_the_nm08_ceiling_is_refused(tmp_path: Path) -> None:
    report = _report(tmp_path, risk_max_age=48)
    assert report.ready is False
    risk = report.item("risk_configuration.XNSE")
    assert risk is not None and "NM-08 ceiling" in risk.reason
    assert NM08_MAX_DATA_AGE_HOURS == 24


def test_an_ambiguous_environment_is_blocked_not_guessed(tmp_path: Path) -> None:
    report = _report(tmp_path, second_portfolio=True)
    assert report.ready is False
    selection = report.item("portfolio_selection.XNSE")
    assert selection is not None
    assert "ambiguous" in selection.reason


def test_two_provider_rows_for_one_session_are_a_diagnostic_not_a_blocker(
    tmp_path: Path,
) -> None:
    report = _report(tmp_path, duplicate_bar_session=True)
    assert report.ready is True, report.unmet  # type: ignore[attr-defined]
    provenance = report.item("daily_bar_provenance.XNSE")
    assert provenance is not None
    assert provenance.status is RequirementStatus.WARN


def test_sub_paisa_provider_noise_is_not_a_conflict(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        duplicate_bar_session=True,
        duplicate_bar_noise=True,
    )
    assert report.ready is True, report.unmet  # type: ignore[attr-defined]
    bar = report.item("daily_bar_completeness.XNSE")
    assert bar is not None and bar.satisfied is True
    detail = bar.detail or {}
    assert "2026-11-27" in detail["identical_duplicate_sessions"]
    assert detail["provider_conflicts"] == []


def test_optional_checks_are_declared_optional() -> None:
    items = build_optional_requirements()
    assert items and all(item.mandatory is False for item in items)
    report = evaluate_readiness(items, now=NOW)
    assert report.ready is True


def test_snapshot_is_read_only_and_reports_integrity(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE")
    before = path.stat().st_mtime_ns
    snapshot = read_store_snapshot(path, mic="XNSE")
    assert snapshot.integrity == "ok"
    assert snapshot.exchange == "NSE"
    assert snapshot.latest_cycle is not None
    assert snapshot.daily_bar_sessions == ("2026-11-27",)
    assert path.stat().st_mtime_ns == before


# --------------------------------------------------------------------------
# The validated portfolio-selection door
# --------------------------------------------------------------------------


def test_selection_is_unambiguous_with_one_valid_portfolio(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE")
    proposal = select_paper_portfolios(path, mic="XNSE")
    assert proposal["proposed"] == "pf_xnse"
    assert proposal["ambiguous"] is False
    assert validate_selection(path, mic="XNSE", portfolio_ids=["pf_xnse"]) == ()


def test_two_valid_portfolios_are_reported_as_ambiguous(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE", second_portfolio=True)
    proposal = select_paper_portfolios(path, mic="XNSE")
    assert proposal["proposed"] is None
    assert proposal["ambiguous"] is True


def test_a_closed_or_unfunded_portfolio_is_not_selectable(tmp_path: Path) -> None:
    closed = _store(tmp_path / "closed", "XNSE", portfolio_status="closed")
    issues = validate_selection(closed, mic="XNSE", portfolio_ids=["pf_xnse"])
    assert any("not active" in issue for issue in issues)

    unfunded = _store(tmp_path / "unfunded", "XNSE", funding=None)
    issues = validate_selection(unfunded, mic="XNSE", portfolio_ids=["pf_xnse"])
    assert any("funding" in issue for issue in issues)

    foreign = _store(tmp_path / "foreign", "XNSE", currency="USD")
    issues = validate_selection(foreign, mic="XNSE", portfolio_ids=["pf_xnse"])
    assert any("INR" in issue for issue in issues)


def test_an_unknown_portfolio_is_refused(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE")
    issues = validate_selection(path, mic="XNSE", portfolio_ids=["pf_missing"])
    assert any("no such portfolio" in issue for issue in issues)
    with pytest.raises(PortfolioSelectionError):
        apply_portfolio_selection(
            path, mic="XNSE", portfolio_ids=["pf_missing"], now=NOW
        )
    candidates = read_candidates(path, mic="XNSE")
    assert [row.portfolio_id for row in candidates] == ["pf_xnse"]


def test_applying_the_selection_preserves_unrelated_settings(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE", portfolio_ids=(), portfolios=("pf_a",))
    result = apply_portfolio_selection(
        path, mic="XNSE", portfolio_ids=["pf_a"], now=NOW
    )
    assert result["changed"] is True
    assert result["before"]["portfolio_ids"] == []
    assert result["after"]["portfolio_ids"] == ["pf_a"]
    assert result["after"]["config_version"] == result["before"]["config_version"] + 1
    for key in ("lease_seconds", "max_cycle_seconds", "paused_exit_policy", "auto_start"):
        assert result["after"][key] == result["before"][key]


def test_the_selection_cannot_change_while_the_runtime_is_leased(
    tmp_path: Path,
) -> None:
    path = _store(
        tmp_path,
        "XNSE",
        mode="monitoring",
        runtime_state="running",
        owner="runtime-1",
        lease="lease-token",
    )
    with pytest.raises(AutonomyStateError):
        apply_portfolio_selection(
            path, mic="XNSE", portfolio_ids=["pf_xnse"], now=NOW
        )


def test_the_store_refuses_blank_and_duplicate_ids(tmp_path: Path) -> None:
    path = _store(tmp_path, "XNSE")
    store = AutonomyStore(path)
    try:
        with pytest.raises(AutonomyValidationError):
            store.set_portfolio_ids(["  "], now=NOW)
        with pytest.raises(AutonomyValidationError):
            store.set_portfolio_ids(["pf_a", "pf_a"], now=NOW)
        with pytest.raises(AutonomyValidationError):
            store.set_portfolio_ids("pf_a", now=NOW)
    finally:
        store.close()

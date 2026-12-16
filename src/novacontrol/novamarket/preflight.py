"""C7 pre-session readiness inspection, read-only on the acceptance stores.

The 30 November 2026 C7 campaign reported ``ready=true`` with 20 PASS, 3 NOT RUN
and 2 WARN. Two of the blockers it hid were real: a BSE quote 65.33 hours old
(the Yahoo ``.BO`` feed is delayed by 900 seconds, and the probe ran five
minutes into the session, before any delayed BSE print existed) and empty
``portfolio_ids`` in both isolated stores, which the gate never examined.

This module assembles the EXPLICIT prerequisites a C7 session needs, per
exchange, and hands them to :mod:`novacontrol.novamarket.autonomy.readiness`,
which decides fail-closed. It reads the stores with a read-only connection and
makes no trade, no cycle, no lease and no portfolio change.

A quote is accepted only when it is a REAL provider observation that is current
for the exchange: the provider timestamp is used as given, the age is measured
from it, the exchange timezone decides the session date, and an observation from
an earlier session is refused while the market is open. A closed market cannot
be reported ready — a live quote cannot be verified then.
"""

from __future__ import annotations

import json
import pkgutil
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.models import (
    BROKER_CONNECTED,
    HORIZON_MAPPING,
    LIVE_TRADING,
    PAPER_ONLY,
    RELEASE_GATE,
    TRADING_IMPLEMENTED,
)
from novacontrol.novamarket.autonomy.readiness import (
    ReadinessReport,
    Requirement,
    RequirementStatus,
    evaluate_readiness,
)
from novacontrol.novamarket.decision.models import digest_payload
from novacontrol.novamarket.execution.config import ExecutionConfig
from novacontrol.novamarket.marketdata.calendar import SessionState, calendar_by_mic
from novacontrol.novamarket.marketdata.dedupe import (
    CONFLICT_REVIEW_RECORD_KIND,
    OFFICIAL_AUTHORITATIVE_RESOLUTION,
    OFFICIAL_DAILY_PROVIDERS,
    bar_session_date,
    bar_values_match,
    daily_bar_diagnostics,
    daily_bar_identity,
    one_close_per_session,
)
from novacontrol.novamarket.marketdata.freshness import assess_quote
from novacontrol.novamarket.marketdata.models import (
    AssetClass,
    Freshness,
    Instrument,
    PriceObservation,
)

#: The two C7 paper environments, keyed by MIC, with their canonical venue name.
C7_EXCHANGES: Mapping[str, str] = {"XNSE": "NSE", "XBOM": "BSE"}

#: Yahoo's provider symbol suffix for each venue. A ``.NS`` price must never be
#: presented as BSE data, and a ``.BO`` price must never be presented as NSE.
C7_YAHOO_SUFFIX: Mapping[str, str] = {"XNSE": ".NS", "XBOM": ".BO"}

#: NM-08's short-term maximum observation age. This is a CEILING: remediation
#: must never raise it, and a preflight must never pass a quote beyond it.
NM08_MAX_DATA_AGE_HOURS = 24

#: The strategy the isolated environments run (nm09-trend_sma, short term).
C7_STRATEGY_PERIODS: tuple[int, int] = (3, 9)

IST = ZoneInfo("Asia/Kolkata")

#: Per-exchange mandatory prerequisites. ``{mic}`` is formatted per store.
_EXCHANGE_CHECKS: tuple[str, ...] = (
    "calendar_coverage",
    "runtime_isolation",
    "paper_environment",
    "instrument_identity",
    "portfolio_selection",
    "portfolio_validity",
    "portfolio_exchange_association",
    "quote_timestamp",
    "quote_freshness",
    "nm08_max_data_age",
    "daily_bar_completeness",
    "strategy_configuration",
    "risk_configuration",
    "execution_configuration",
    "clean_lifecycle",
    "idempotency_scope",
)

#: Prerequisites shared by both environments.
_SHARED_CHECKS: tuple[str, ...] = ("provider_readiness", "no_real_money_path")

#: Checks that only a live market-open observation can establish.  They are
#: DEFERRED (never PASSed and never prematurely FAILed) before the open.
MARKET_OPEN_CHECKS: tuple[str, ...] = (
    "quote_timestamp",
    "quote_freshness",
    "nm08_max_data_age",
)


class ReadinessStage(StrEnum):
    """The staged readiness ladder a C7 session must climb in order."""

    MARKET_STATUS = "market_status"
    PREMARKET = "premarket"
    AUTHORIZATION = "authorization"
    MARKET_OPEN = "market_open"
    TRADING_ELIGIBILITY = "trading_eligibility"

    @property
    def defers_market_open_checks(self) -> bool:
        return self in (
            ReadinessStage.MARKET_STATUS,
            ReadinessStage.PREMARKET,
            ReadinessStage.AUTHORIZATION,
        )


def deferred_requirement_names(
    mics: Sequence[str], stage: ReadinessStage | str
) -> tuple[str, ...]:
    """The checks this stage explicitly defers to market open."""

    resolved = ReadinessStage(str(stage))
    if not resolved.defers_market_open_checks:
        return ()
    names: list[str] = []
    for mic in mics:
        names.extend(f"{check}.{mic}" for check in MARKET_OPEN_CHECKS)
    names.append("provider_readiness")
    return tuple(names)


def mandatory_requirement_names(
    mics: Sequence[str], *, stage: ReadinessStage | str = ReadinessStage.TRADING_ELIGIBILITY
) -> tuple[str, ...]:
    """The mandatory set a C7 report at ``stage`` must carry."""

    resolved = ReadinessStage(str(stage))
    deferred = set(deferred_requirement_names(mics, resolved))
    names: list[str] = []
    for mic in mics:
        names.extend(f"{check}.{mic}" for check in _EXCHANGE_CHECKS)
    names.extend(_SHARED_CHECKS)
    return tuple(name for name in names if name not in deferred)


def _deferred_market_open_requirements(
    mic: str, stage: ReadinessStage
) -> list[Requirement]:
    """Explicit deferral rows: NOT RUN, optional, and named for what they are.

    A deferred check is neither a pass nor a failure.  It is excluded from the
    mandatory set for this stage and must be re-evaluated at ``market_open``;
    the evaluator there includes it, so a deferred check cannot be lost.
    """

    rows: list[Requirement] = []
    for name in MARKET_OPEN_CHECKS:
        rows.append(
            Requirement(
                f"{name}.{mic}",
                RequirementStatus.NOT_RUN,
                mandatory=False,
                detail={
                    "deferred_to": ReadinessStage.MARKET_OPEN.value,
                    "deferred_at_stage": stage.value,
                    "reason": (
                        "a live market-open observation is required; this is not "
                        "a pass and it is not a failure"
                    ),
                },
            )
        )
    return rows


@dataclass(frozen=True, slots=True)
class PortfolioRecord:
    """One stored portfolio and the wallet/funding evidence behind it."""

    portfolio_id: str
    name: str
    status: str
    horizon: str
    currency: str
    wallet_status: str
    balance: str
    initial_capital: str
    funding_amount: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "portfolio_id": self.portfolio_id,
            "name": self.name,
            "status": self.status,
            "horizon": self.horizon,
            "currency": self.currency,
            "wallet_status": self.wallet_status,
            "balance": self.balance,
            "initial_capital": self.initial_capital,
            "funding_amount": self.funding_amount,
        }


@dataclass(frozen=True, slots=True)
class BarRecord:
    observed_at: str
    close: str
    provider: str
    instrument_id: str = ""
    interval: str = "1d"
    open: str = ""
    high: str = ""
    low: str = ""
    volume: str = ""
    bar_id: str = ""
    source_timezone: str = "UTC"

    @property
    def identity(self) -> str | None:
        """The deterministic provider-independent session identity."""

        return daily_bar_identity(self)


@dataclass(frozen=True, slots=True)
class StoreSnapshot:
    """Everything the gate needs from one isolated environment."""

    mic: str
    exchange: str
    path: str
    integrity: str
    autonomy_config: Mapping[str, Any]
    runtime: Mapping[str, Any]
    monitoring: Mapping[str, Any]
    instruments: tuple[Mapping[str, Any], ...]
    daily_bars: tuple[BarRecord, ...]
    portfolios: tuple[PortfolioRecord, ...]
    strategies: tuple[Mapping[str, Any], ...]
    risk_policies: Mapping[str, Mapping[str, Any]]
    counts: Mapping[str, int]
    latest_cycle: Mapping[str, Any] | None
    data_providers: tuple[str, ...]
    universe: tuple[str, ...]
    conflict_reviews: tuple[Mapping[str, Any], ...] = ()

    def portfolio(self, portfolio_id: str) -> PortfolioRecord | None:
        for row in self.portfolios:
            if row.portfolio_id == portfolio_id:
                return row
        return None

    @property
    def daily_bar_sessions(self) -> tuple[str, ...]:
        sessions: list[str] = []
        for bar in self.daily_bars:
            moment = _parse_dt(bar.observed_at)
            if moment is None:
                continue
            sessions.append(moment.astimezone(IST).date().isoformat())
        return tuple(dict.fromkeys(sessions))

    def duplicate_bar_sessions(self) -> tuple[str, ...]:
        seen: set[str] = set()
        duplicated: list[str] = []
        for bar in self.daily_bars:
            moment = _parse_dt(bar.observed_at)
            if moment is None:
                continue
            session = moment.astimezone(IST).date().isoformat()
            if session in seen:
                duplicated.append(session)
            else:
                seen.add(session)
        return tuple(dict.fromkeys(duplicated))

    def to_dict(self) -> dict[str, Any]:
        return {
            "mic": self.mic,
            "exchange": self.exchange,
            "path": self.path,
            "integrity": self.integrity,
            "autonomy_config": dict(self.autonomy_config),
            "runtime": dict(self.runtime),
            "monitoring": dict(self.monitoring),
            "instruments": [dict(row) for row in self.instruments],
            "daily_bars": {
                "count": len(self.daily_bars),
                "distinct_sessions": len(self.daily_bar_sessions),
                "newest": self.daily_bars[-1].observed_at if self.daily_bars else None,
                "duplicate_sessions": list(self.duplicate_bar_sessions()),
            },
            "portfolios": [row.to_dict() for row in self.portfolios],
            "strategies": [dict(row) for row in self.strategies],
            "risk_policies": {
                key: dict(value) for key, value in self.risk_policies.items()
            },
            "counts": dict(self.counts),
            "latest_cycle": dict(self.latest_cycle) if self.latest_cycle else None,
            "data_providers": list(self.data_providers),
            "universe": list(self.universe),
        }


@dataclass(frozen=True, slots=True)
class QuoteProbe:
    """One real provider observation, with both timestamps kept separate."""

    exchange: str
    provider: str
    provider_symbol: str
    ok: bool
    price: str = ""
    currency: str = ""
    observed_at: datetime | None = None
    retrieved_at: datetime | None = None
    source_timezone: str = ""
    provider_delay_seconds: int = 0
    error: str = ""
    market_state: str = ""
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @property
    def age_seconds(self) -> float | None:
        if self.observed_at is None or self.retrieved_at is None:
            return None
        return max((self.retrieved_at - self.observed_at).total_seconds(), 0.0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "provider": self.provider,
            "provider_symbol": self.provider_symbol,
            "ok": self.ok,
            "price": self.price,
            "currency": self.currency,
            "observed_at": self.observed_at.isoformat() if self.observed_at else None,
            "retrieved_at": (
                self.retrieved_at.isoformat() if self.retrieved_at else None
            ),
            "source_timezone": self.source_timezone,
            "provider_delay_seconds": self.provider_delay_seconds,
            "age_seconds": (
                round(self.age_seconds, 3) if self.age_seconds is not None else None
            ),
            "age_hours": (
                round(self.age_seconds / 3600.0, 3)
                if self.age_seconds is not None
                else None
            ),
            "error": self.error,
            "market_state": self.market_state,
            "metadata": dict(self.metadata),
        }


def _parse_dt(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _decimal(value: object) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return result if result.is_finite() else None


def _rows(
    conn: sqlite3.Connection, sql: str, params: Sequence[Any] = ()
) -> list[sqlite3.Row]:
    try:
        return conn.execute(sql, params).fetchall()
    except sqlite3.Error:
        return []


def _json_object(text: object) -> dict[str, Any]:
    try:
        value = json.loads(str(text or ""))
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def read_store_snapshot(path: str | Path, *, mic: str) -> StoreSnapshot:
    """Read one environment without writing to it."""

    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"store does not exist: {target}")
    conn = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        integrity_row = conn.execute("PRAGMA integrity_check").fetchone()
        integrity = str(integrity_row[0]) if integrity_row else "unknown"
        config_row = conn.execute("SELECT * FROM autonomy_config WHERE id = 1").fetchone()
        autonomy = dict(config_row) if config_row else {}
        autonomy["portfolio_ids"] = _portfolio_ids(autonomy.pop("portfolio_ids_json", "[]"))
        runtime_row = conn.execute("SELECT * FROM autonomy_runtime WHERE id = 1").fetchone()
        monitoring_row = conn.execute(
            "SELECT * FROM autonomy_monitoring_config WHERE id = 1"
        ).fetchone()
        instruments = tuple(
            dict(row)
            for row in _rows(
                conn,
                "SELECT instrument_id, symbol, exchange, mic, currency, timezone, "
                "provider_symbols_json FROM market_instruments ORDER BY instrument_id",
            )
        )
        bars = tuple(
            BarRecord(
                observed_at=str(row["observed_at"]),
                close=str(row["close"]),
                provider=str(row["provider"]),
                instrument_id=str(row["instrument_id"]),
                interval=str(row["interval"]),
                # Older/minimal fixtures only carry the close column.  A
                # missing OHLC field is not invented; the identity falls back
                # to the close-only comparison.  sqlite3.Row tests values (not
                # column names) with ``in``, so its key view is required here.
                open=str(row["open"]) if "open" in row.keys() else "",  # noqa: SIM118
                high=str(row["high"]) if "high" in row.keys() else "",  # noqa: SIM118
                low=str(row["low"]) if "low" in row.keys() else "",  # noqa: SIM118
                volume=(
                    str(row["volume"])
                    if "volume" in row.keys() and row["volume"] is not None  # noqa: SIM118
                    else ""
                ),
                bar_id=(
                    str(row["bar_id"] or "")
                    if "bar_id" in row.keys()  # noqa: SIM118
                    else ""
                ),
                source_timezone=(
                    str(row["source_timezone"] or "UTC")
                    if "source_timezone" in row.keys()  # noqa: SIM118
                    else "UTC"
                ),
            )
            for row in _rows(
                conn,
                "SELECT * FROM market_bars WHERE interval = '1d' "
                "ORDER BY observed_at",
            )
        )
        portfolios: list[PortfolioRecord] = []
        for row in _rows(
            conn,
            "SELECT p.portfolio_id, p.name, p.status, p.horizon, p.wallet_id, "
            "p.initial_capital, w.currency, w.status AS wallet_status, w.balance "
            "FROM portfolios p LEFT JOIN wallets w ON w.wallet_id = p.wallet_id "
            "ORDER BY p.portfolio_id",
        ):
            funding = conn.execute(
                "SELECT amount FROM portfolio_capital WHERE portfolio_id = ? "
                "AND direction = 'funding' ORDER BY at LIMIT 1",
                (str(row["portfolio_id"]),),
            ).fetchone()
            portfolios.append(
                PortfolioRecord(
                    portfolio_id=str(row["portfolio_id"]),
                    name=str(row["name"] or ""),
                    status=str(row["status"] or ""),
                    horizon=str(row["horizon"] or ""),
                    currency=str(row["currency"] or ""),
                    wallet_status=str(row["wallet_status"] or ""),
                    balance=str(row["balance"] or ""),
                    initial_capital=str(row["initial_capital"] or ""),
                    funding_amount=str(funding["amount"]) if funding else "",
                )
            )
        strategies: list[dict[str, Any]] = []
        for row in _rows(
            conn,
            "SELECT strategy_id, version, status, payload FROM strategies "
            "WHERE status = 'active'",
        ):
            payload: Any
            try:
                payload = json.loads(str(row["payload"]))
            except (TypeError, ValueError):
                payload = {}
            strategies.append(
                {
                    "strategy_id": str(row["strategy_id"]),
                    "version": str(row["version"]),
                    "status": str(row["status"]),
                    "payload": payload if isinstance(payload, dict) else {},
                }
            )
        policies: dict[str, Mapping[str, Any]] = {}
        for row in _rows(conn, "SELECT policy_id, payload FROM risk_policies"):
            try:
                body = json.loads(str(row["payload"]))
            except (TypeError, ValueError):
                continue
            if isinstance(body, dict):
                policies[str(row["policy_id"])] = body
        counts = {
            table: int(
                (conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone() or [0])[0]
            )
            for table in ("execution_orders", "execution_fills", "portfolio_positions")
        }
        cycle_row = conn.execute(
            "SELECT cycle_id, trading_date, session_eligible, exchange, status "
            "FROM autonomy_monitoring_cycles ORDER BY started_at DESC LIMIT 1"
        ).fetchone() if _has_table(conn, "autonomy_monitoring_cycles") else None
        review_rows = _rows(
            conn,
            "SELECT record_id, instrument_id, provider, previous_payload_json, "
            "incoming_payload_json, detected_at, detail FROM market_corrections "
            "WHERE record_kind = ? ORDER BY id",
            (CONFLICT_REVIEW_RECORD_KIND,),
        )
        conflict_reviews = tuple(
            {
                "record_id": str(row["record_id"]),
                "instrument_id": str(row["instrument_id"]),
                "provider": str(row["provider"]),
                "previous": _json_object(row["previous_payload_json"]),
                "incoming": _json_object(row["incoming_payload_json"]),
                "detected_at": str(row["detected_at"]),
                "detail": _json_object(row["detail"]),
            }
            for row in review_rows
        )
    finally:
        conn.close()

    config_json: Mapping[str, Any] = {}
    settings = target.parent / "novamarket.json"
    if settings.exists():
        try:
            body = json.loads(settings.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            body = {}
        if isinstance(body, dict) and isinstance(body.get("config"), dict):
            config_json = body["config"]
    providers = config_json.get("data_providers")
    universe = config_json.get("universe")
    return StoreSnapshot(
        mic=mic,
        exchange=C7_EXCHANGES.get(mic, mic),
        path=str(target),
        integrity=integrity,
        autonomy_config=autonomy,
        runtime=dict(runtime_row) if runtime_row else {},
        monitoring=dict(monitoring_row) if monitoring_row else {},
        instruments=instruments,
        daily_bars=bars,
        portfolios=tuple(portfolios),
        strategies=tuple(strategies),
        risk_policies=policies,
        counts=counts,
        latest_cycle=dict(cycle_row) if cycle_row else None,
        data_providers=tuple(str(item) for item in providers or ()),
        universe=tuple(str(item) for item in universe or ()),
        conflict_reviews=conflict_reviews,
    )


def _portfolio_ids(raw: object) -> tuple[str, ...]:
    try:
        value = json.loads(str(raw or "[]"))
    except (TypeError, ValueError):
        return ()
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value if isinstance(item, str) and item.strip())


def _has_table(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _conflict_review_resolves(
    review: Mapping[str, Any], session_bars: Sequence[BarRecord]
) -> bool:
    """True only for a complete, verified official-authority review.

    A conflicting cross-provider session stays a blocker until an append-only
    conflict review names the official provider, carries a SHA-256 source hash,
    matches the stored official row exactly within one paisa (and volume
    exactly), records the candidate provider row that disagrees, and the
    deterministic reader chooses that official row for the session.
    """

    detail = review.get("detail")
    if not isinstance(detail, Mapping):
        return False
    if detail.get("resolution") != OFFICIAL_AUTHORITATIVE_RESOLUTION:
        return False
    source_file = str(detail.get("source_file") or "").strip()
    source_sha = str(detail.get("source_sha256") or "").strip().lower()
    if not source_file or len(source_sha) != 64:
        return False
    if any(ch not in "0123456789abcdef" for ch in source_sha):
        return False
    official_provider = str(review.get("provider") or "")
    if official_provider not in OFFICIAL_DAILY_PROVIDERS:
        return False
    instrument_id = str(review.get("instrument_id") or "")
    record_id = str(review.get("record_id") or "")
    incoming = review.get("incoming")
    previous = review.get("previous")
    if not isinstance(incoming, Mapping) or not isinstance(previous, Mapping):
        return False
    group = [
        bar
        for bar in session_bars
        if bar.instrument_id == instrument_id and bar.interval == "1d"
    ]
    official_bars = [bar for bar in group if bar.provider == official_provider]
    if len(official_bars) != 1:
        return False
    official = official_bars[0]
    if not record_id or record_id != official.identity:
        return False
    if not official.bar_id or str(detail.get("official_bar_id") or "") != official.bar_id:
        return False
    if str(incoming.get("provider") or "") != official_provider:
        return False
    if str(incoming.get("observed_at") or "") != official.observed_at:
        return False
    if not bar_values_match(official, incoming):
        return False
    if str(incoming.get("volume", "")) != (official.volume or ""):
        return False
    candidate_provider = str(previous.get("provider") or "")
    if not candidate_provider or candidate_provider == official_provider:
        return False
    candidates = [
        bar
        for bar in group
        if bar.provider == candidate_provider
        and bar.bar_id == str(previous.get("bar_id") or "")
        and str(previous.get("observed_at") or "") == bar.observed_at
        and bar_values_match(bar, previous)
        and str(previous.get("volume", "")) == (bar.volume or "")
    ]
    if not candidates:
        return False
    chosen = one_close_per_session(group)
    if len(chosen) != 1:
        return False
    winner = chosen[0]
    return bool(
        winner.provider == official_provider and winner.bar_id == official.bar_id
    )


def _verified_conflict_resolutions(
    snapshot: StoreSnapshot, diagnostics: Any
) -> tuple[list[str], list[str]]:
    """Split declared provider conflicts into verified-resolved and unresolved."""

    resolved: list[str] = []
    unresolved: list[str] = []
    for session in diagnostics.conflicting:
        session_bars = [
            bar
            for bar in snapshot.daily_bars
            if (day := bar_session_date(bar)) is not None
            and day.isoformat() == session
        ]
        if any(
            _conflict_review_resolves(review, session_bars)
            for review in snapshot.conflict_reviews
        ):
            resolved.append(session)
        else:
            unresolved.append(session)
    return resolved, unresolved


def _pass(name: str, detail: object = None, *, mandatory: bool = True) -> Requirement:
    return Requirement(name, RequirementStatus.PASS, mandatory=mandatory, detail=detail)


def _fail(
    name: str,
    detail: object,
    *,
    status: RequirementStatus = RequirementStatus.FAIL,
    mandatory: bool = True,
) -> Requirement:
    return Requirement(name, status, mandatory=mandatory, detail=detail)


def _calendar(mic: str) -> Any:
    return calendar_by_mic(mic)


def _instrument_for(snapshot: StoreSnapshot) -> Instrument | None:
    if len(snapshot.instruments) != 1:
        return None
    row = snapshot.instruments[0]
    try:
        symbols = json.loads(str(row.get("provider_symbols_json") or "{}"))
    except (TypeError, ValueError):
        symbols = {}
    if not isinstance(symbols, dict):
        symbols = {}
    return Instrument.create(
        symbol=str(row.get("symbol") or ""),
        exchange=str(row.get("exchange") or snapshot.exchange),
        mic=str(row.get("mic") or snapshot.mic),
        currency=str(row.get("currency") or ""),
        timezone=str(row.get("timezone") or ""),
        asset_class=AssetClass.EQUITY,
        provider_symbols={str(k): str(v) for k, v in symbols.items()},
    )


def build_exchange_requirements(
    snapshot: StoreSnapshot,
    quote: QuoteProbe | None,
    *,
    now: datetime,
    expected_portfolio_ids: Sequence[str] | None = None,
    other: StoreSnapshot | None = None,
    stage: ReadinessStage | str = ReadinessStage.TRADING_ELIGIBILITY,
) -> list[Requirement]:
    """Every prerequisite for one exchange, from its own evidence."""

    resolved_stage = ReadinessStage(str(stage))
    defer_open = resolved_stage.defers_market_open_checks
    mic = snapshot.mic
    calendar = _calendar(mic)
    state = calendar.state(now) if calendar else None
    coverage = bool(calendar.coverage(now)) if calendar else False
    last_close = calendar.last_session_close(now) if calendar else None
    resolved_now = now.astimezone(IST)
    items: list[Requirement] = []

    # -- exchange session ----------------------------------------------------
    open_now = state in (SessionState.OPEN, SessionState.CONTINUOUS)
    premarket_ok = bool(
        calendar is not None
        and coverage
        and calendar.is_trading_day(resolved_now.date())
    )
    if calendar is None:
        items.append(_fail(f"calendar_coverage.{mic}", "no verified calendar"))
    elif defer_open and premarket_ok:
        items.append(
            _pass(
                f"calendar_coverage.{mic}",
                {
                    "state": state.value if state else "unknown",
                    "coverage_verified": coverage,
                    "stage": resolved_stage.value,
                    "scheduled_trading_day": True,
                    "last_completed_session": last_close.date().isoformat()
                    if last_close
                    else None,
                    "last_close": last_close.isoformat() if last_close else None,
                    "note": (
                        "the calendar classifies this day as a scheduled trading "
                        "day; whether the market is actually open is a market-open "
                        "check"
                    ),
                },
            )
        )
    elif not open_now:
        items.append(
            _fail(
                f"calendar_coverage.{mic}",
                {
                    "state": state.value if state else "unknown",
                    "reason": (
                        "the exchange is not open; a live quote and a session-bound "
                        "cycle cannot be verified"
                    ),
                },
                status=RequirementStatus.BLOCKED,
            )
        )
    elif not coverage:
        items.append(
            _fail(
                f"calendar_coverage.{mic}",
                {
                    "state": state.value if state else "unknown",
                    "reason": "holiday coverage is not verified",
                },
                status=RequirementStatus.BLOCKED,
            )
        )
    else:
        items.append(
            _pass(
                f"calendar_coverage.{mic}",
                {
                    "state": state.value if state else "unknown",
                    "coverage_verified": coverage,
                    "last_completed_session": last_close.date().isoformat()
                    if last_close
                    else None,
                    "last_close": last_close.isoformat() if last_close else None,
                },
            )
        )

    # -- runtime isolation ---------------------------------------------------
    runtime = snapshot.runtime
    autonomy = snapshot.autonomy_config
    mode = str(runtime.get("mode") or "")
    runtime_state = str(runtime.get("runtime_state") or "")
    lease_owner = str(runtime.get("owner_id") or "").strip()
    lease_token = str(runtime.get("lease_token") or "").strip()
    active_cycle = runtime.get("active_cycle_id")
    auto_start = bool(autonomy.get("auto_start"))
    isolation_ok = (
        mode == "disabled"
        and runtime_state == "stopped"
        and not lease_owner
        and not lease_token
        and not active_cycle
        and not auto_start
    )
    isolation_detail = {
        "mode": mode,
        "runtime_state": runtime_state,
        "owner_id": lease_owner,
        "lease_token_present": bool(lease_token),
        "lease_expires_at": runtime.get("lease_expires_at"),
        "active_cycle_id": active_cycle,
        "auto_start": auto_start,
        "lease_seconds": autonomy.get("lease_seconds"),
        "max_cycle_seconds": autonomy.get("max_cycle_seconds"),
    }
    items.append(
        _pass(f"runtime_isolation.{mic}", isolation_detail)
        if isolation_ok
        else _fail(
            f"runtime_isolation.{mic}",
            {
                **isolation_detail,
                "reason": "the runtime is not stopped and unleased, or can auto-start",
            },
            status=RequirementStatus.BLOCKED,
        )
    )

    # -- paper-only build and venue -----------------------------------------
    venue_ok = bool(snapshot.universe) and all(
        item.startswith(f"{mic}:") for item in snapshot.universe
    )
    paper_ok = (
        PAPER_ONLY
        and not LIVE_TRADING
        and not BROKER_CONNECTED
        and TRADING_IMPLEMENTED
        and RELEASE_GATE == "open"
        and str(snapshot.monitoring.get("exchange") or "") == mic
        and "yahoo" in snapshot.data_providers
        and venue_ok
    )
    items.append(
        _pass(
            f"paper_environment.{mic}",
            {
                "paper_only": PAPER_ONLY,
                "live_trading": LIVE_TRADING,
                "broker_connected": BROKER_CONNECTED,
                "trading_implemented": TRADING_IMPLEMENTED,
                "release_gate": RELEASE_GATE,
                "monitoring_exchange": snapshot.monitoring.get("exchange"),
                "configured_providers": list(snapshot.data_providers),
                "universe": list(snapshot.universe),
            },
        )
        if paper_ok
        else _fail(
            f"paper_environment.{mic}",
            {
                "reason": (
                    "the environment is not a paper-only, single-venue environment "
                    "or its configured provider/universe does not match the exchange"
                ),
                "paper_only": PAPER_ONLY,
                "live_trading": LIVE_TRADING,
                "broker_connected": BROKER_CONNECTED,
                "monitoring_exchange": snapshot.monitoring.get("exchange"),
                "configured_providers": list(snapshot.data_providers),
                "universe": list(snapshot.universe),
            },
        )
    )

    # -- instrument identity -------------------------------------------------
    instrument = _instrument_for(snapshot)
    suffix = C7_YAHOO_SUFFIX.get(mic, "")
    identity_reasons: list[str] = []
    if instrument is None:
        identity_reasons.append(
            f"expected exactly one instrument, found {len(snapshot.instruments)}"
        )
    else:
        row = snapshot.instruments[0]
        yahoo = instrument.provider_symbol("yahoo")
        if str(row.get("mic") or "") != mic:
            identity_reasons.append(f"instrument MIC {row.get('mic')!r} != {mic!r}")
        if str(row.get("exchange") or "") != snapshot.exchange:
            identity_reasons.append(
                f"instrument exchange {row.get('exchange')!r} != {snapshot.exchange!r}"
            )
        if instrument.currency.upper() != "INR":
            identity_reasons.append(f"currency {instrument.currency!r} != 'INR'")
        if instrument.timezone != "Asia/Kolkata":
            identity_reasons.append(
                f"timezone {instrument.timezone!r} != 'Asia/Kolkata'"
            )
        if suffix and not yahoo.upper().endswith(suffix):
            identity_reasons.append(
                f"Yahoo mapping {yahoo!r} does not end in {suffix!r}"
            )
        other_suffix = ".BO" if suffix == ".NS" else ".NS"
        if suffix and yahoo.upper().endswith(other_suffix):
            identity_reasons.append(
                f"Yahoo mapping {yahoo!r} points at the other exchange"
            )
    items.append(
        _pass(
            f"instrument_identity.{mic}",
            {
                "instrument_id": instrument.instrument_id if instrument else None,
                "symbol": instrument.symbol if instrument else None,
                "exchange": snapshot.exchange,
                "mic": mic,
                "currency": instrument.currency if instrument else None,
                "timezone": instrument.timezone if instrument else None,
                "yahoo_symbol": instrument.provider_symbol("yahoo")
                if instrument
                else None,
            },
        )
        if not identity_reasons
        else _fail(
            f"instrument_identity.{mic}", {"reasons": identity_reasons}
        )
    )

    # -- portfolio selection -------------------------------------------------
    selected = tuple(str(item) for item in autonomy.get("portfolio_ids") or ())
    active = tuple(
        row.portfolio_id
        for row in snapshot.portfolios
        if row.status.lower() == "active" and row.horizon in HORIZON_MAPPING
    )
    expected: tuple[str, ...] | None
    if expected_portfolio_ids is None:
        expected = active if len(active) == 1 else None
    else:
        expected = tuple(expected_portfolio_ids)
    if expected is None:
        items.append(
            _fail(
                f"portfolio_selection.{mic}",
                {
                    "selected": list(selected),
                    "active_candidates": list(active),
                    "reason": (
                        "the intended paper portfolio is ambiguous; operator "
                        "clarification is required"
                        if active
                        else "no active stored portfolio is eligible"
                    ),
                },
                status=RequirementStatus.BLOCKED,
            )
        )
        selection_ok = False
    else:
        selection_ok = bool(selected) and selected == expected
        if not selected:
            items.append(
                _fail(
                    f"portfolio_selection.{mic}",
                    {
                        "selected": [],
                        "expected": list(expected),
                        "reason": (
                            "portfolio_ids is empty; the runtime would silently fall "
                            "back to every active portfolio"
                        ),
                    },
                    status=RequirementStatus.BLOCKED,
                )
            )
        elif selection_ok:
            items.append(
                _pass(
                    f"portfolio_selection.{mic}",
                    {"selected": list(selected), "expected": list(expected)},
                )
            )
        else:
            items.append(
                _fail(
                    f"portfolio_selection.{mic}",
                    {
                        "selected": list(selected),
                        "expected": list(expected),
                        "reason": "the stored selection is not the intended paper book",
                    },
                )
            )

    # -- portfolio validity --------------------------------------------------
    validity: list[str] = []
    if not selected:
        validity.append("no portfolio is selected")
    for portfolio_id in selected:
        entry = snapshot.portfolio(portfolio_id)
        if entry is None:
            validity.append(f"{portfolio_id}: no such portfolio in this environment")
            continue
        if entry.status.lower() != "active":
            validity.append(f"{portfolio_id}: status {entry.status!r} is not active")
        if entry.horizon not in HORIZON_MAPPING:
            validity.append(
                f"{portfolio_id}: horizon {entry.horizon!r} is not evaluated"
            )
        if entry.currency.upper() != "INR":
            validity.append(f"{portfolio_id}: currency {entry.currency!r} is not INR")
        if entry.wallet_status.lower() != "active":
            validity.append(
                f"{portfolio_id}: wallet status {entry.wallet_status!r} is not active"
            )
        balance = _decimal(entry.balance)
        if balance is None or balance <= 0:
            validity.append(
                f"{portfolio_id}: wallet balance {entry.balance!r} is not positive"
            )
        funding = _decimal(entry.funding_amount)
        if funding is None or funding <= 0:
            validity.append(f"{portfolio_id}: no positive funding ledger entry")
    items.append(
        _pass(
            f"portfolio_validity.{mic}",
            {
                "portfolios": [
                    row.to_dict()
                    for row in snapshot.portfolios
                    if row.portfolio_id in selected
                ]
            },
        )
        if not validity
        else _fail(f"portfolio_validity.{mic}", {"reasons": validity})
    )

    # -- exchange isolation --------------------------------------------------
    foreign_ids = (
        tuple(
            row.portfolio_id
            for row in other.portfolios
            if row.portfolio_id in selected
        )
        if other is not None
        else ()
    )
    instrument_mics = tuple(
        str(row.get("mic") or "") for row in snapshot.instruments
    )
    foreign_mics = sorted({item for item in instrument_mics if item and item != mic})
    association_reasons: list[str] = []
    if not selected:
        association_reasons.append("no portfolio is selected")
    if foreign_ids:
        association_reasons.append(
            "the selection names the other environment's portfolio(s): "
            + ", ".join(foreign_ids)
        )
    if foreign_mics:
        association_reasons.append(
            "the environment holds another exchange's instrument(s): "
            + ", ".join(foreign_mics)
        )
    if str(snapshot.monitoring.get("exchange") or "") != mic:
        association_reasons.append(
            "the monitoring exchange is "
            f"{snapshot.monitoring.get('exchange')!r}, not {mic!r}"
        )
    items.append(
        _pass(
            f"portfolio_exchange_association.{mic}",
            {
                "selected": list(selected),
                "instrument_mics": list(instrument_mics),
                "monitoring_exchange": snapshot.monitoring.get("exchange"),
            },
        )
        if not association_reasons
        else _fail(
            f"portfolio_exchange_association.{mic}",
            {"reasons": association_reasons},
        )
    )

    # -- quote timestamps and freshness -------------------------------------
    if defer_open:
        items.extend(_deferred_market_open_requirements(mic, resolved_stage))
    elif quote is None:
        items.append(
            _fail(
                f"quote_timestamp.{mic}",
                "no provider quote was requested",
                status=RequirementStatus.NOT_RUN,
            )
        )
        items.append(
            _fail(
                f"quote_freshness.{mic}",
                "no provider quote was requested",
                status=RequirementStatus.NOT_RUN,
            )
        )
        items.append(
            _fail(
                f"nm08_max_data_age.{mic}",
                "no provider quote was requested",
                status=RequirementStatus.NOT_RUN,
            )
        )
    else:
        stamp_reasons: list[str] = []
        if not quote.ok:
            stamp_reasons.append(quote.error or "the provider call failed")
        if quote.observed_at is None:
            stamp_reasons.append("no source timestamp")
        if quote.retrieved_at is None:
            stamp_reasons.append("no retrieval timestamp")
        if (
            quote.observed_at is not None
            and quote.retrieved_at is not None
            and quote.observed_at > quote.retrieved_at
        ):
            stamp_reasons.append("the source timestamp is ahead of the retrieval")
        if quote.currency.upper() != "INR":
            stamp_reasons.append(f"quote currency {quote.currency!r} is not INR")
        if quote.source_timezone != "Asia/Kolkata":
            stamp_reasons.append(
                f"source timezone {quote.source_timezone!r} is not Asia/Kolkata"
            )
        observed_session = (
            quote.observed_at.astimezone(IST).date() if quote.observed_at else None
        )
        if (
            open_now
            and observed_session is not None
            and observed_session != resolved_now.date()
        ):
            stamp_reasons.append(
                "the quote is from "
                f"{observed_session.isoformat()}, not today's session "
                f"({resolved_now.date().isoformat()}); a previous session's print "
                "is not a live quote"
            )
        stamp_detail = quote.to_dict()
        items.append(
            _pass(f"quote_timestamp.{mic}", stamp_detail)
            if not stamp_reasons
            else _fail(
                f"quote_timestamp.{mic}", {**stamp_detail, "reasons": stamp_reasons}
            )
        )

        if not quote.ok or instrument is None or quote.observed_at is None:
            items.append(
                _fail(
                    f"quote_freshness.{mic}",
                    {
                        "reason": quote.error
                        or "no usable quote observation is available",
                        "quote": quote.to_dict(),
                    },
                    status=RequirementStatus.BLOCKED,
                )
            )
        elif not open_now:
            items.append(
                _fail(
                    f"quote_freshness.{mic}",
                    {
                        "reason": (
                            "the exchange is not open, so a live quote cannot be "
                            "verified; a closed market is never treated as fresh"
                        ),
                        "quote": quote.to_dict(),
                    },
                    status=RequirementStatus.BLOCKED,
                )
            )
        else:
            assessment = assess_quote(
                instrument,
                PriceObservation.create(
                    instrument_id=instrument.instrument_id,
                    provider=quote.provider,
                    price=quote.price or "0",
                    currency=quote.currency or instrument.currency,
                    observed_at=quote.observed_at,
                    retrieved_at=quote.retrieved_at or quote.observed_at,
                    source_timezone=quote.source_timezone or instrument.timezone,
                ),
                now=quote.retrieved_at or now,
                provider_delay_seconds=quote.provider_delay_seconds,
            )
            detail = {
                "freshness": assessment.freshness.value,
                "age_seconds": assessment.to_dict()["age_seconds"],
                "market_state": assessment.market_state.value,
                "reasons": list(assessment.reasons),
                "provider_delay_seconds": quote.provider_delay_seconds,
                "source_timestamp": quote.observed_at.isoformat(),
                "retrieval_timestamp": (
                    quote.retrieved_at.isoformat() if quote.retrieved_at else None
                ),
            }
            items.append(
                _pass(f"quote_freshness.{mic}", detail)
                if assessment.freshness is Freshness.FRESH
                else _fail(f"quote_freshness.{mic}", detail)
            )

        policy = snapshot.risk_policies.get("short_term") or {}
        limit = _decimal(policy.get("max_data_age_hours"))
        if limit is None:
            limit = Decimal(NM08_MAX_DATA_AGE_HOURS)
        age_hours = (
            (quote.age_seconds / 3600.0)
            if quote.age_seconds is not None
            else None
        )
        age_ok = (
            quote.ok
            and age_hours is not None
            and Decimal(str(age_hours)) <= limit
            and Decimal(str(limit)) <= Decimal(NM08_MAX_DATA_AGE_HOURS)
        )
        age_detail = {
            "quote_age_hours": round(age_hours, 3) if age_hours is not None else None,
            "nm08_max_data_age_hours": str(limit),
            "nm08_ceiling_hours": NM08_MAX_DATA_AGE_HOURS,
            "source_timestamp": (
                quote.observed_at.isoformat() if quote.observed_at else None
            ),
        }
        items.append(
            _pass(f"nm08_max_data_age.{mic}", age_detail)
            if age_ok
            else _fail(
                f"nm08_max_data_age.{mic}",
                {
                    **age_detail,
                    "reason": (
                        "the quote is older than NM-08's maximum data age, or the "
                        "policy was configured above the 24-hour ceiling"
                    ),
                },
            )
        )

    # -- completed daily bar -------------------------------------------------
    buffer_date = last_close.date() if last_close else None
    sessions = snapshot.daily_bar_sessions
    newest_session = sessions[-1] if sessions else ""
    calendar = calendar_by_mic(mic)
    stored_days: set[date] = set()
    for session in sessions:
        try:
            stored_days.add(date.fromisoformat(session))
        except ValueError:
            continue
    missing_sessions: list[str] = []
    holiday_sessions: list[str] = []
    if calendar is not None and buffer_date is not None and stored_days:
        start = min(stored_days)
        if (buffer_date - start).days > 366:
            start = buffer_date - timedelta(days=366)
        cursor = start
        while cursor <= buffer_date:
            if calendar.is_trading_day(cursor):
                if cursor not in stored_days:
                    missing_sessions.append(cursor.isoformat())
            elif calendar.holiday_name(cursor):
                holiday_sessions.append(cursor.isoformat())
            cursor += timedelta(days=1)

    diagnostics = daily_bar_diagnostics(snapshot.daily_bars)
    provider_conflicts = list(diagnostics.conflicting)
    resolved_conflicts, unresolved_conflicts = _verified_conflict_resolutions(
        snapshot, diagnostics
    )
    same_provider_duplicates = list(diagnostics.same_provider)
    identical_duplicates = list(diagnostics.identical_cross_provider)
    identities = sorted(
        identity
        for bar in snapshot.daily_bars
        if (identity := bar.identity) is not None
    )

    bar_detail = {
        "stored_last_session": newest_session or None,
        "exchange_last_completed_session": buffer_date.isoformat()
        if buffer_date
        else None,
        "bars": len(snapshot.daily_bars),
        "distinct_sessions": len(sessions),
        "providers": sorted({bar.provider for bar in snapshot.daily_bars}),
        "duplicate_sessions": list(snapshot.duplicate_bar_sessions())[:10],
        "identical_duplicate_sessions": sorted(identical_duplicates)[:10],
        "missing_sessions": missing_sessions[:20],
        "missing_session_count": len(missing_sessions),
        "holiday_sessions_skipped": holiday_sessions[:10],
        "provider_conflicts": sorted(provider_conflicts)[:10],
        "resolved_provider_conflicts": sorted(resolved_conflicts)[:10],
        "unresolved_provider_conflicts": sorted(unresolved_conflicts)[:10],
        "same_provider_duplicates": sorted(same_provider_duplicates)[:10],
        "duplicate_identity_examples": identities[:10],
        "duplicate_policy": (
            "identity is instrument|interval|local session; an official "
            "bhavcopy close wins; identical OHLC within one paisa is an "
            "idempotent duplicate, a different OHLC is a conflict"
        ),
        "conflict_review_policy": (
            "a provider conflict stays blocking unless an append-only "
            "daily_bar_conflict_review record proves the official source "
            "hash, official row, candidate row, and effective-read winner"
        ),
        "session_sequence_checked": calendar is not None,
    }
    if buffer_date is None:
        items.append(
            _fail(
                f"daily_bar_completeness.{mic}",
                {**bar_detail, "reason": "no verified last completed session"},
                status=RequirementStatus.BLOCKED,
            )
        )
    elif missing_sessions:
        items.append(
            _fail(
                f"daily_bar_completeness.{mic}",
                {
                    **bar_detail,
                    "reason": (
                        "expected sessions are missing before the newest stored bar: "
                        + ", ".join(missing_sessions[:10])
                    ),
                },
            )
        )
    elif unresolved_conflicts:
        items.append(
            _fail(
                f"daily_bar_completeness.{mic}",
                {
                    **bar_detail,
                    "reason": (
                        "provider records disagree for unresolved session(s): "
                        + ", ".join(sorted(unresolved_conflicts)[:10])
                    ),
                },
            )
        )
    elif same_provider_duplicates:
        items.append(
            _fail(
                f"daily_bar_completeness.{mic}",
                {
                    **bar_detail,
                    "reason": (
                        "the same provider stored more than one daily bar for "
                        "session(s): "
                        + ", ".join(sorted(same_provider_duplicates)[:10])
                    ),
                },
            )
        )
    elif newest_session == buffer_date.isoformat():
        items.append(_pass(f"daily_bar_completeness.{mic}", bar_detail))
    else:
        items.append(
            _fail(
                f"daily_bar_completeness.{mic}",
                {
                    **bar_detail,
                    "reason": (
                        "the newest stored daily bar is not the exchange's last "
                        "completed session"
                    ),
                },
            )
        )
    items.append(
        _pass(
            f"daily_bar_provenance.{mic}",
            bar_detail,
            mandatory=False,
        )
        if not snapshot.duplicate_bar_sessions()
        else Requirement(
            f"daily_bar_provenance.{mic}",
            RequirementStatus.WARN,
            mandatory=False,
            detail={
                **bar_detail,
                "note": (
                    "one session has two provider rows (Yahoo bar-start and official "
                    "bhavcopy close); the reader prefers the official close"
                ),
            },
        )
    )

    # -- strategy, risk and execution configuration --------------------------
    strategy_reasons: list[str] = []
    if len(snapshot.strategies) != 1:
        strategy_reasons.append(
            f"expected exactly one active strategy, found {len(snapshot.strategies)}"
        )
    else:
        payload = snapshot.strategies[0].get("payload") or {}
        config = payload.get("config") if isinstance(payload, dict) else None
        config = config if isinstance(config, dict) else {}
        periods = (config.get("fast_period"), config.get("slow_period"))
        if periods != C7_STRATEGY_PERIODS:
            strategy_reasons.append(
                f"fast/slow periods are {periods}, expected {C7_STRATEGY_PERIODS}"
            )
        horizons = payload.get("horizons") if isinstance(payload, dict) else None
        if not isinstance(horizons, list) or not set(horizons) & set(HORIZON_MAPPING):
            strategy_reasons.append("the strategy has no evaluated horizon")
        max_age = _decimal(config.get("max_data_age_hours"))
        if max_age is None or max_age <= 0:
            strategy_reasons.append("the strategy's max_data_age_hours is invalid")
    items.append(
        _pass(
            f"strategy_configuration.{mic}",
            {"strategies": [dict(row) for row in snapshot.strategies]},
        )
        if not strategy_reasons
        else _fail(
            f"strategy_configuration.{mic}", {"reasons": strategy_reasons}
        )
    )

    risk = snapshot.risk_policies.get("short_term") or {}
    risk_reasons: list[str] = []
    if not risk:
        risk_reasons.append("the short_term risk policy is missing")
    else:
        max_age = _decimal(risk.get("max_data_age_hours"))
        if max_age is None:
            risk_reasons.append("max_data_age_hours is missing or invalid")
        elif max_age > Decimal(NM08_MAX_DATA_AGE_HOURS):
            risk_reasons.append(
                f"max_data_age_hours {max_age} exceeds the {NM08_MAX_DATA_AGE_HOURS}h "
                "NM-08 ceiling"
            )
        for key in (
            "max_position_weight",
            "max_invested_fraction",
            "min_cash_fraction",
            "max_drawdown_pct",
        ):
            if _decimal(risk.get(key)) is None:
                risk_reasons.append(f"{key} is missing or invalid")
    items.append(
        _pass(
            f"risk_configuration.{mic}",
            {
                "policy_id": "short_term",
                "version": risk.get("version"),
                "max_data_age_hours": risk.get("max_data_age_hours"),
                "max_position_weight": risk.get("max_position_weight"),
                "max_invested_fraction": risk.get("max_invested_fraction"),
                "min_cash_fraction": risk.get("min_cash_fraction"),
                "max_drawdown_pct": risk.get("max_drawdown_pct"),
            },
        )
        if not risk_reasons
        else _fail(f"risk_configuration.{mic}", {"reasons": risk_reasons})
    )

    execution_reasons: list[str] = []
    try:
        execution = ExecutionConfig()
    except Exception as exc:  # noqa: BLE001 - any default drift must fail closed
        execution = None
        execution_reasons.append(f"{type(exc).__name__}: {exc}")
    if execution is not None:
        if not execution.require_fresh_data:
            execution_reasons.append("require_fresh_data is disabled")
        if execution.stale_after_seconds > 300:
            execution_reasons.append(
                f"stale_after_seconds {execution.stale_after_seconds} > 300"
            )
        if execution.allow_bar_fallback:
            execution_reasons.append("bar fallback is enabled")
        if not Decimal("0") < execution.participation_rate <= Decimal("1"):
            execution_reasons.append("participation_rate is outside (0, 1]")
    items.append(
        _pass(
            f"execution_configuration.{mic}",
            {
                "version": execution.version if execution else None,
                "require_fresh_data": execution.require_fresh_data
                if execution
                else None,
                "stale_after_seconds": execution.stale_after_seconds
                if execution
                else None,
                "participation_rate": str(execution.participation_rate)
                if execution
                else None,
                "allow_bar_fallback": execution.allow_bar_fallback
                if execution
                else None,
                "orders": snapshot.counts.get("execution_orders"),
                "fills": snapshot.counts.get("execution_fills"),
                "positions": snapshot.counts.get("portfolio_positions"),
            },
        )
        if not execution_reasons
        else _fail(
            f"execution_configuration.{mic}", {"reasons": execution_reasons}
        )
    )

    lifecycle_counts = {
        "orders": snapshot.counts.get("execution_orders", 0),
        "fills": snapshot.counts.get("execution_fills", 0),
        "positions": snapshot.counts.get("portfolio_positions", 0),
    }
    items.append(
        _pass(f"clean_lifecycle.{mic}", lifecycle_counts)
        if not any(lifecycle_counts.values())
        else _fail(
            f"clean_lifecycle.{mic}",
            {
                **lifecycle_counts,
                "reason": "the environment is not a clean pre-session paper book",
            },
        )
    )

    cycle = snapshot.latest_cycle or {}
    previous = digest_payload(
        {
            "cycle": cycle.get("cycle_id") or "",
            "strategy": snapshot.strategies[0].get("strategy_id")
            if snapshot.strategies
            else "",
            "version": snapshot.strategies[0].get("version")
            if snapshot.strategies
            else "",
            "portfolio": list(selected),
            "instrument": instrument.instrument_id if instrument else "",
            "cutoff": cycle.get("trading_date") or "",
        }
    )
    fresh_key = digest_payload(
        {
            "cycle": f"c7_{mic}_{resolved_now.date().isoformat()}",
            "strategy": snapshot.strategies[0].get("strategy_id")
            if snapshot.strategies
            else "",
            "version": snapshot.strategies[0].get("version")
            if snapshot.strategies
            else "",
            "portfolio": list(selected),
            "instrument": instrument.instrument_id if instrument else "",
            "cutoff": resolved_now.isoformat(),
        }
    )
    idempotency_ok = bool(cycle) and bool(cycle.get("session_eligible")) and (
        previous != fresh_key
    )
    items.append(
        _pass(
            f"idempotency_scope.{mic}",
            {
                "previous_cycle_evaluation_key": previous,
                "new_session_evaluation_key": fresh_key,
                "previous_cycle": dict(cycle) if cycle else None,
            },
        )
        if idempotency_ok
        else _fail(
            f"idempotency_scope.{mic}",
            {
                "reason": (
                    "no session-eligible previous cycle, or the new session would "
                    "reuse an evaluated key"
                ),
                "previous_cycle": dict(cycle) if cycle else None,
            },
        )
    )
    return items


def _package_has_broker_module() -> bool:
    """Whether an execution broker client exists in the NovaMarket package."""

    try:
        import novacontrol.novamarket as package
    except Exception:  # noqa: BLE001 - an import failure is reported as "unknown"
        return True
    for module in pkgutil.iter_modules(package.__path__):
        name = module.name.lower()
        if "broker" in name and "brokerage" not in name:
            return True
    return False


def build_shared_requirements(
    snapshots: Sequence[StoreSnapshot],
    quotes: Mapping[str, QuoteProbe],
    *,
    stage: ReadinessStage | str = ReadinessStage.TRADING_ELIGIBILITY,
) -> list[Requirement]:
    """Prerequisites that span both isolated environments."""

    resolved_stage = ReadinessStage(str(stage))
    quote_rows: dict[str, Any] = {}
    provider_reasons: list[str] = []
    for snapshot in snapshots:
        quote = quotes.get(snapshot.mic)
        if quote is None:
            provider_reasons.append(f"{snapshot.mic}: no quote was requested")
            quote_rows[snapshot.mic] = None
            continue
        quote_rows[snapshot.mic] = quote.to_dict()
        if not quote.ok:
            provider_reasons.append(
                f"{snapshot.mic}: {quote.provider} failed: {quote.error}"
            )
        if "yahoo" not in snapshot.data_providers:
            provider_reasons.append(
                f"{snapshot.mic}: yahoo is not a configured provider"
            )
    if resolved_stage.defers_market_open_checks:
        items = [
            Requirement(
                "provider_readiness",
                RequirementStatus.NOT_RUN,
                mandatory=False,
                detail={
                    "deferred_to": ReadinessStage.MARKET_OPEN.value,
                    "deferred_at_stage": resolved_stage.value,
                    "reason": (
                        "provider availability is established by a real market-open "
                        "request, not by a pre-market assumption"
                    ),
                },
            )
        ]
    else:
        items = [
            _pass("provider_readiness", quote_rows, mandatory=True)
            if not provider_reasons
            else Requirement(
                "provider_readiness",
                RequirementStatus.BLOCKED,
                mandatory=True,
                detail={"reasons": provider_reasons, "quotes": quote_rows},
            )
        ]

    broker_module = _package_has_broker_module()
    orders = sum(row.counts.get("execution_orders", 0) for row in snapshots)
    fills = sum(row.counts.get("execution_fills", 0) for row in snapshots)
    real_money_reasons: list[str] = []
    if not PAPER_ONLY or LIVE_TRADING or BROKER_CONNECTED:
        real_money_reasons.append(
            "the build's paper/live safety constants are not the approved state"
        )
    if broker_module:
        real_money_reasons.append("a broker client module is present")
    if orders or fills:
        real_money_reasons.append(
            f"execution records exist (orders={orders}, fills={fills})"
        )
    items.append(
        _pass(
            "no_real_money_path",
            {
                "paper_only": PAPER_ONLY,
                "live_trading": LIVE_TRADING,
                "broker_connected": BROKER_CONNECTED,
                "broker_module_present": broker_module,
                "orders": orders,
                "fills": fills,
            },
        )
        if not real_money_reasons
        else _fail(
            "no_real_money_path", {"reasons": real_money_reasons}
        )
    )
    return items


def build_optional_requirements() -> list[Requirement]:
    """Diagnostics that may stay NOT RUN without blocking readiness."""

    return [
        Requirement(
            "risk_negative_suite",
            RequirementStatus.NOT_RUN,
            mandatory=False,
            detail="run tests/test_novamarket_risk.py separately; not part of this gate",
        ),
        Requirement(
            "failure_recovery_suite",
            RequirementStatus.NOT_RUN,
            mandatory=False,
            detail="run the AT-04/05/06 recovery suites separately",
        ),
        Requirement(
            "expected_signal_preview",
            RequirementStatus.NOT_RUN,
            mandatory=False,
            detail=(
                "no signal is computed by the readiness gate; a signal preview "
                "would require running the strategy"
            ),
        ),
    ]


def evaluate_c7_readiness(
    snapshots: Sequence[StoreSnapshot],
    quotes: Mapping[str, QuoteProbe],
    *,
    now: datetime,
    expected_portfolio_ids: Mapping[str, Sequence[str]] | None = None,
    stage: ReadinessStage | str = ReadinessStage.TRADING_ELIGIBILITY,
) -> ReadinessReport:
    """The fail-closed C7 verdict over both isolated environments at ``stage``.

    ``TRADING_ELIGIBILITY`` (the default) is the full gate and is exactly the
    historical behaviour.  ``PREMARKET``/``AUTHORIZATION`` defer the live
    market-open checks explicitly; ``MARKET_OPEN`` re-includes them.
    """

    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("C7 readiness needs a timezone-aware 'now'")
    resolved_stage = ReadinessStage(str(stage))
    items: list[Requirement] = []
    for index, snapshot in enumerate(snapshots):
        other = next(
            (
                candidate
                for position, candidate in enumerate(snapshots)
                if position != index and candidate.mic != snapshot.mic
            ),
            None,
        )
        expected = (
            expected_portfolio_ids.get(snapshot.mic)
            if expected_portfolio_ids is not None
            else None
        )
        items.extend(
            build_exchange_requirements(
                snapshot,
                quotes.get(snapshot.mic),
                now=now,
                expected_portfolio_ids=expected,
                other=other,
                stage=resolved_stage,
            )
        )
    items.extend(build_shared_requirements(snapshots, quotes, stage=resolved_stage))
    items.extend(build_optional_requirements())
    required = mandatory_requirement_names(
        [row.mic for row in snapshots], stage=resolved_stage
    )
    return evaluate_readiness(items, required=required, now=now)


__all__ = [
    "C7_EXCHANGES",
    "C7_YAHOO_SUFFIX",
    "MARKET_OPEN_CHECKS",
    "NM08_MAX_DATA_AGE_HOURS",
    "ReadinessStage",
    "deferred_requirement_names",
    "BarRecord",
    "PortfolioRecord",
    "QuoteProbe",
    "StoreSnapshot",
    "build_exchange_requirements",
    "build_optional_requirements",
    "build_shared_requirements",
    "evaluate_c7_readiness",
    "mandatory_requirement_names",
    "read_store_snapshot",
]

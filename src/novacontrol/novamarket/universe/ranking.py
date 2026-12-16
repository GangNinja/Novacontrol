"""Exchange-specific ranked universes (Top 20 / Bottom 20).

The ranking is a pure function over the board rows the existing NM-14
``MarketWorkbench`` already produces from stored closed OHLCV bars.  It never
fetches, never invents a price and never looks past the newest stored bar: a
row whose data timestamp is in the future is excluded, not scored.

Scoring is deliberately additive and transparent.  Every component declares
its weight, the raw value it read and the contribution it made, so a ranking
can always explain itself.  Missing components contribute zero and are named;
they are never silently replaced by a neutral value that would look measured.

The methodology version is part of every stored snapshot.  Changing a weight
is a methodology change and therefore a new version.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

METHODOLOGY_VERSION = "uni-1"
METHODOLOGY_NAME = "NovaMarket exchange-specific composite ranking"

#: The combined ranking uses the same score function and the same stored bars.
#: Only the universe/deduplication layer is new, so the scoring version stays
#: ``uni-1`` and the combined recipe is named separately.
COMBINED_EXCHANGE = "COMBINED"
COMBINED_METHODOLOGY_VERSION = "uni-1-combined"
COMBINED_METHODOLOGY_NAME = "NovaMarket combined NSE+BSE composite ranking"
COMBINED_RANKING_PERIOD = "latest stored closed daily bar (1d); 20-bar VWAP/volume/RSI context"

#: Components in evaluation order.  ``(name, weight, description)``.
COMPONENTS: tuple[tuple[str, float, str], ...] = (
    ("directional", 25.0, "bullish_score minus bearish_score (NM-14 structure)"),
    ("momentum", 20.0, "NM-14 momentum score, clamped to +/-100"),
    ("trend", 10.0, "closed-bar trend: up / sideways / down"),
    ("volume", 10.0, "relative volume versus its 20-bar average"),
    ("rsi", 10.0, "RSI-14 distance from 50, direction-signed"),
    ("order_block", 10.0, "confirmed block direction; mitigated halves it"),
    ("vwap", 5.0, "price above or below the 20-bar VWAP"),
    ("risk_reward", 5.0, "declared risk/reward of the active block"),
    ("change", 5.0, "latest session change, clamped to +/-5%"),
)

TOTAL_WEIGHT = sum(weight for _, weight, _ in COMPONENTS)

#: A score below this magnitude is not a directional candidate.
DEFAULT_MIN_MAGNITUDE = 20.0

#: The newest acceptable daily bar age.  Five calendar days covers the longest
#: routine weekend plus one holiday without ever treating a stale price as live.
MAX_BAR_AGE = timedelta(days=5)

COMBINED_SNAPSHOT_POLICY = (
    "one snapshot per refresh; newest eligible closed bar sets the snapshot; "
    f"bars older than {MAX_BAR_AGE.days} calendar days are excluded; "
    "each row discloses its own bar timestamp"
)

#: Tolerance for a bar whose timestamp is fractionally ahead of the clock.
FUTURE_TOLERANCE = timedelta(minutes=5)

SUPPORTED_EXCHANGES = ("NSE", "BSE")

_EXCHANGE_ALIASES = {
    "NSE": "NSE",
    "XNSE": "NSE",
    "NSI": "NSE",
    "BSE": "BSE",
    "XBOM": "BSE",
    "BOM": "BSE",
}

#: Eligibility codes.  These are reported verbatim, never translated to "no data".
EXCLUDED_IDENTITY = "INSTRUMENT_IDENTITY_INCOMPLETE"
EXCLUDED_EXCHANGE = "UNSUPPORTED_EXCHANGE"
EXCLUDED_PRICE = "INVALID_PRICE"
EXCLUDED_FUTURE = "FUTURE_DATA_TIMESTAMP"
EXCLUDED_STALE = "STALE_DATA"
EXCLUDED_UNAVAILABLE = "DATA_UNAVAILABLE"
EXCLUDED_HISTORY = "INSUFFICIENT_HISTORY"
EXCLUDED_ANALYTICS = "ANALYTICS_INCOMPLETE"


def normalize_exchange(value: object) -> str:
    """Map an exchange code or MIC onto ``NSE``/``BSE`` (empty when unknown)."""

    return _EXCHANGE_ALIASES.get(str(value or "").strip().upper(), "")


@dataclass(frozen=True, slots=True)
class Contribution:
    name: str
    weight: float
    raw: float | None
    value: float
    note: str = ""

    @property
    def available(self) -> bool:
        return self.raw is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "component": self.name,
            "weight": self.weight,
            "raw": self.raw,
            "contribution": round(self.value, 4),
            "available": self.available,
            "note": self.note,
        }


@dataclass(frozen=True, slots=True)
class RankingEntry:
    instrument_id: str
    exchange: str
    symbol: str
    name: str
    score: float
    price: float | None
    change_pct: float | None
    market_data_at: str
    direction: str
    contributions: tuple[Contribution, ...]
    missing: tuple[str, ...]
    order_block_status: str
    order_block_direction: str
    sector: str | None

    def explanation(self) -> str:
        strongest = sorted(
            (item for item in self.contributions if item.available),
            key=lambda item: abs(item.value),
            reverse=True,
        )[:3]
        parts = [
            f"{item.name} {item.value:+.1f} (raw {_fmt(item.raw)})"
            for item in strongest
        ]
        head = "Positive" if self.score > 0 else "Negative"
        tail = f"; missing {', '.join(self.missing)}" if self.missing else ""
        return f"{head} score {self.score:+.1f}: " + ", ".join(parts) + tail

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "name": self.name,
            "score": round(self.score, 4),
            "price": self.price,
            "change_pct": self.change_pct,
            "market_data_at": self.market_data_at,
            "direction": self.direction,
            "order_block_status": self.order_block_status,
            "order_block_direction": self.order_block_direction,
            "sector": self.sector,
            "contributions": [item.to_dict() for item in self.contributions],
            "missing_components": list(self.missing),
            "explanation": self.explanation(),
        }


@dataclass(frozen=True, slots=True)
class Exclusion:
    instrument_id: str
    exchange: str
    symbol: str
    code: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "code": self.code,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class RankingResult:
    exchange: str
    generated_at: str
    market_data_at: str
    methodology_version: str
    top: tuple[RankingEntry, ...]
    bottom: tuple[RankingEntry, ...]
    excluded: tuple[Exclusion, ...]
    considered: int
    eligible: int
    min_magnitude: float
    slot_report: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "generated_at": self.generated_at,
            "market_data_at": self.market_data_at,
            "methodology": {
                "version": self.methodology_version,
                "name": METHODOLOGY_NAME,
                "total_weight": TOTAL_WEIGHT,
                "components": [
                    {"component": name, "weight": weight, "basis": basis}
                    for name, weight, basis in COMPONENTS
                ],
                "min_magnitude": self.min_magnitude,
                "top_rule": "score >= min_magnitude, highest first, at most 20",
                "bottom_rule": "score <= -min_magnitude, lowest first, at most 20",
                "look_ahead": "only stored closed bars at or before the scoring clock",
            },
            "considered": self.considered,
            "eligible": self.eligible,
            "top": [item.to_dict() for item in self.top],
            "bottom": [item.to_dict() for item in self.bottom],
            "excluded": [item.to_dict() for item in self.excluded],
            "slot_report": dict(self.slot_report),
        }


def _fmt(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _number(value: object) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if parsed != parsed or parsed in (float("inf"), float("-inf")):
        return None
    return parsed


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _parse_time(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        moment = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def _trend_value(raw: object) -> float | None:
    text = str(raw or "").strip().lower()
    if text in {"up", "uptrend", "bullish", "rising", "higher"}:
        return 1.0
    if text in {"down", "downtrend", "bearish", "falling", "lower"}:
        return -1.0
    if text in {"sideways", "flat", "range", "neutral"}:
        return 0.0
    return None


def _block_value(status: object, direction: object) -> tuple[float | None, str]:
    state = str(status or "").strip().lower().replace("-", "_").replace(" ", "_")
    side = str(direction or "").strip().lower()
    if not state and not side:
        return None, "no block"
    if state in {"invalidated", "failed", "broken", "expired"}:
        return 0.0, f"block {state}"
    if side not in {"bullish", "bearish"}:
        return None, f"block direction {side or 'unknown'}"
    base = 1.0 if side == "bullish" else -1.0
    if state in {"mitigated", "partially_mitigated", "tested"}:
        return base * 0.5, f"{side} block {state}"
    if state in {"confirmed", "active", "valid"}:
        return base, f"{side} block {state}"
    # A forming/developing block is evidence, not confirmation.
    return base * 0.25, f"{side} block {state or 'forming'}"


def _eligibility(
    row: Mapping[str, Any], *, now: datetime
) -> tuple[str, str] | None:
    instrument_id = str(row.get("instrument_id") or "").strip()
    exchange = normalize_exchange(row.get("exchange"))
    symbol = str(row.get("symbol") or "").strip()
    if not instrument_id or not symbol or not exchange:
        return EXCLUDED_IDENTITY, "instrument_id, symbol and exchange are required"
    if exchange not in SUPPORTED_EXCHANGES:
        return EXCLUDED_EXCHANGE, f"exchange {exchange!r} is outside NSE/BSE"
    price = _number(row.get("last_price"))
    if price is None or price <= 0:
        return EXCLUDED_PRICE, "last closed price is missing or not positive"
    state = str(row.get("data_state") or "").strip().lower()
    if state in {"error", "unavailable", "invalid", "missing"}:
        return EXCLUDED_UNAVAILABLE, f"data state is {state}"
    coverage = row.get("coverage")
    if isinstance(coverage, Mapping) and coverage.get("sufficient") is False:
        return EXCLUDED_HISTORY, str(coverage.get("detail") or "history is insufficient")
    moment = _parse_time(row.get("as_of"))
    if moment is None:
        return EXCLUDED_STALE, "the market-data timestamp is missing or unreadable"
    if moment > now + FUTURE_TOLERANCE:
        return EXCLUDED_FUTURE, f"bar timestamp {moment.isoformat()} is ahead of the clock"
    if now - moment > MAX_BAR_AGE:
        return EXCLUDED_STALE, (
            f"newest bar {moment.isoformat()} is older than {MAX_BAR_AGE.days} days"
        )
    bullish = _number(row.get("bullish_score"))
    bearish = _number(row.get("bearish_score"))
    momentum = _number(row.get("momentum_score"))
    if bullish is None and bearish is None and momentum is None:
        return EXCLUDED_ANALYTICS, "no directional or momentum score was calculated"
    return None


def eligibility_reason(
    row: Mapping[str, Any], *, now: datetime | None = None
) -> tuple[str, str] | None:
    """Public eligibility check: ``None`` when the row may be ranked."""

    return _eligibility(row, now=(now or datetime.now(UTC)).astimezone(UTC))


def score_row(row: Mapping[str, Any]) -> tuple[float, tuple[Contribution, ...], tuple[str, ...]]:
    """Score one board row; missing components contribute zero and are named."""

    contributions: list[Contribution] = []
    missing: list[str] = []

    def add(name: str, raw: float | None, scaled: float, weight: float, note: str = "") -> None:
        if raw is None:
            missing.append(name)
            contributions.append(Contribution(name, weight, None, 0.0, note))
            return
        contributions.append(
            Contribution(name, weight, raw, _clamp(scaled, -1.0, 1.0) * weight, note)
        )

    bullish = _number(row.get("bullish_score"))
    bearish = _number(row.get("bearish_score"))
    directional = (
        None
        if bullish is None and bearish is None
        else (bullish or 0.0) - (bearish or 0.0)
    )
    add("directional", directional, (directional or 0.0) / 100.0, 25.0)

    momentum = _number(row.get("momentum_score"))
    add("momentum", momentum, (momentum or 0.0) / 100.0, 20.0)

    trend = _trend_value(row.get("trend"))
    add("trend", trend, trend or 0.0, 10.0, str(row.get("trend") or ""))

    volume = _number(row.get("relative_volume"))
    add("volume", volume, (volume - 1.0) if volume is not None else 0.0, 10.0)

    rsi = _number(row.get("rsi14"))
    add("rsi", rsi, ((rsi - 50.0) / 25.0) if rsi is not None else 0.0, 10.0)

    block, block_note = _block_value(
        row.get("order_block_status"), row.get("order_block_direction")
    )
    add("order_block", block, block or 0.0, 10.0, block_note)

    vwap = str(row.get("vwap_relation") or "").strip().lower()
    if vwap in {"above", "over", "premium"}:
        vwap_value: float | None = 1.0
    elif vwap in {"below", "under", "discount"}:
        vwap_value = -1.0
    else:
        vwap_value = None
    add("vwap", vwap_value, vwap_value or 0.0, 5.0, vwap or "no VWAP relation")

    rr = _number(row.get("risk_reward"))
    direction_sign = 1.0 if (directional or 0.0) >= 0 else -1.0
    add(
        "risk_reward",
        rr,
        direction_sign * _clamp((rr or 0.0) / 3.0, 0.0, 1.0) if rr is not None else 0.0,
        5.0,
    )

    change = _number(row.get("change_pct"))
    add("change", change, _clamp((change or 0.0) / 5.0, -1.0, 1.0), 5.0)

    return sum(item.value for item in contributions), tuple(contributions), tuple(missing)


def rank_exchange(
    rows: Iterable[Mapping[str, Any]],
    *,
    exchange: str,
    now: datetime | None = None,
    limit: int = 20,
    min_magnitude: float = DEFAULT_MIN_MAGNITUDE,
) -> RankingResult:
    """Rank one exchange independently.  Never pads a short list to ``limit``."""

    target = normalize_exchange(exchange)
    if target not in SUPPORTED_EXCHANGES:
        raise ValueError(f"unsupported exchange {exchange!r}; expected NSE or BSE")
    clock = (now or datetime.now(UTC)).astimezone(UTC)
    size = max(1, min(int(limit), 100))
    threshold = abs(float(min_magnitude))
    entries: list[RankingEntry] = []
    excluded: list[Exclusion] = []
    newest: datetime | None = None
    considered = 0

    for row in rows:
        row_exchange = normalize_exchange(row.get("exchange"))
        if row_exchange != target:
            continue
        considered += 1
        reason = _eligibility(row, now=clock)
        if reason is not None:
            code, detail = reason
            excluded.append(
                Exclusion(
                    str(row.get("instrument_id") or ""),
                    row_exchange,
                    str(row.get("symbol") or ""),
                    code,
                    detail,
                )
            )
            continue
        moment = _parse_time(row.get("as_of"))
        if moment is not None and (newest is None or moment > newest):
            newest = moment
        score, contributions, missing = score_row(row)
        direction = "bullish" if score > 0 else "bearish" if score < 0 else "neutral"
        entries.append(
            RankingEntry(
                instrument_id=str(row.get("instrument_id")),
                exchange=target,
                symbol=str(row.get("symbol") or ""),
                name=str(row.get("name") or row.get("symbol") or ""),
                score=score,
                price=_number(row.get("last_price")),
                change_pct=_number(row.get("change_pct")),
                market_data_at=moment.isoformat() if moment else "",
                direction=direction,
                contributions=contributions,
                missing=missing,
                order_block_status=str(row.get("order_block_status") or ""),
                order_block_direction=str(row.get("order_block_direction") or ""),
                sector=str(row.get("sector") or "") or None,
            )
        )

    ordered = sorted(entries, key=lambda item: (-item.score, item.instrument_id))
    top = tuple(item for item in ordered if item.score >= threshold)[:size]
    bottom = tuple(
        item for item in sorted(ordered, key=lambda item: (item.score, item.instrument_id))
        if item.score <= -threshold
    )[:size]

    exclusion_counts: dict[str, int] = {}
    exclusion_examples: dict[str, str] = {}
    for item in excluded:
        exclusion_counts[item.code] = exclusion_counts.get(item.code, 0) + 1
        exclusion_examples.setdefault(item.code, item.detail)

    def report(selected: int, side: str) -> dict[str, Any]:
        shortfall = max(0, size - selected)
        reason = ""
        if shortfall:
            reason = (
                f"{shortfall} of {size} slots had no eligible instrument at or beyond the "
                f"{threshold:.0f}-point {side} threshold"
            )
            if len(entries) < size:
                reason += f"; only {len(entries)} eligible instrument{'s' if len(entries) != 1 else ''} were available"
            if exclusion_counts:
                breakdown = ", ".join(
                    f"{code} x{count}"
                    for code, count in sorted(exclusion_counts.items())
                )
                reason += f"; {len(excluded)} excluded: {breakdown}"
            elif considered < size:
                reason += f"; only {considered} instrument{'s' if considered != 1 else ''} were considered"
        return {
            "side": side,
            "requested": size,
            "selected": selected,
            "slots_unavailable": shortfall,
            "eligible": len(entries),
            "considered": considered,
            "excluded": len(excluded),
            "exclusion_counts": dict(sorted(exclusion_counts.items())),
            "exclusion_examples": dict(sorted(exclusion_examples.items())),
            "reason": reason,
        }

    return RankingResult(
        exchange=target,
        generated_at=clock.isoformat(),
        market_data_at=newest.isoformat() if newest else "",
        methodology_version=METHODOLOGY_VERSION,
        top=top,
        bottom=bottom,
        excluded=tuple(excluded),
        considered=considered,
        eligible=len(entries),
        min_magnitude=threshold,
        slot_report={"top": report(len(top), "top"), "bottom": report(len(bottom), "bottom")},
    )


def rank_all(
    rows: Sequence[Mapping[str, Any]],
    *,
    now: datetime | None = None,
    limit: int = 20,
    min_magnitude: float = DEFAULT_MIN_MAGNITUDE,
) -> dict[str, RankingResult]:
    """Rank both exchanges from one read of the same stored bars."""

    return {
        exchange: rank_exchange(
            rows,
            exchange=exchange,
            now=now,
            limit=limit,
            min_magnitude=min_magnitude,
        )
        for exchange in SUPPORTED_EXCHANGES
    }


# -- combined NSE + BSE company universe ------------------------------------

_COMPANY_ID_FIELDS = ("isin", "company_id", "issuer_id", "company_key")
_LEGAL_SUFFIXES = (
    "limited",
    "ltd",
    "plc",
    "inc",
    "incorporated",
    "corporation",
    "corp",
    "company",
    "co",
    "llp",
    "private",
    "pvt",
)


def _normalise_symbol(value: object) -> str:
    return str(value or "").strip().upper()


def normalize_company_name(value: object) -> str:
    """Normalise a legal company name for identity comparison only.

    The result is never displayed and is never used on its own to merge two
    instruments.  It strips punctuation and trailing legal suffixes so
    ``Reliance Industries Limited`` and ``Reliance Industries Ltd.`` compare
    equal; share-class markers (DVR, RE, PP) are deliberately preserved.
    """

    text = str(value or "").strip().lower().replace("&", " and ")
    text = text.replace("'", "")
    text = " ".join(text.split())
    for suffix in _LEGAL_SUFFIXES:
        if text.endswith(" " + suffix):
            text = text[: -(len(suffix) + 1)].strip()
            break
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def _identity_value(row: Mapping[str, Any], field: str) -> str:
    for source in (row, row.get("metadata")):
        if not isinstance(source, Mapping):
            continue
        value = source.get(field)
        if value not in (None, ""):
            return str(value).strip().upper()
    return ""


def _share_class_marker(row: Mapping[str, Any]) -> str:
    """Keep an issuer id from collapsing genuinely different share classes.

    ``company_id``/``issuer_id`` identify the issuer, not always the security.
    An explicit class field or a DVR/RE/PP symbol token is therefore part of
    the key when those issuer ids are used.  A plain equity row has no marker
    and still deduplicates across exchanges.
    """

    for field in ("share_class", "security_type", "series"):
        value = _identity_value(row, field)
        if value:
            return "".join(ch if ch.isalnum() else "_" for ch in value).strip("_")
    symbol = _normalise_symbol(row.get("symbol"))
    tokens = symbol.replace("-", " ").replace("_", " ").replace(".", " ").split()
    for token in tokens:
        if token in {"DVR", "RE", "PP"}:
            return token
    name = str(row.get("name") or "").upper()
    for phrase in ("DVR", "PREFERENCE", "PARTLY PAID", "RIGHTS ENTITLEMENT"):
        if phrase in name:
            return phrase.replace(" ", "_")
    return ""


def company_identity(row: Mapping[str, Any]) -> tuple[str, str]:
    """Return a conservative cross-exchange company key and its source.

    Priority:

    1. an explicit ISIN, company/issuer id or declared ``company_key``;
    2. the same exchange symbol with the same normalised legal name;
    3. the instrument id alone (never merged).

    Different symbols are therefore merged **only** through an authoritative
    id.  A shared display name with different symbols is not enough, which
    keeps genuine DVR/preference share classes separate.  A missing name or
    symbol is never guessed at.
    """

    for field in _COMPANY_ID_FIELDS:
        value = _identity_value(row, field)
        if value:
            marker = (
                _share_class_marker(row)
                if field in {"company_id", "issuer_id"}
                else ""
            )
            suffix = f"|class:{marker}" if marker else ""
            return f"{field}:{value}{suffix}", field
    instrument_id = str(row.get("instrument_id") or "").strip()
    symbol = _normalise_symbol(row.get("symbol"))
    name = normalize_company_name(row.get("name"))
    if symbol and name:
        return f"symbol:{symbol}|name:{name}", "symbol+name"
    return f"instrument:{instrument_id}", "unmapped"


@dataclass(frozen=True, slots=True)
class Listing:
    instrument_id: str
    exchange: str
    symbol: str
    name: str
    market_data_at: str
    price: float | None
    freshness: str
    provider: str
    eligible: bool
    eligibility: str
    selected: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "name": self.name,
            "market_data_at": self.market_data_at,
            "price": self.price,
            "freshness": self.freshness,
            "provider": self.provider,
            "eligible": self.eligible,
            "eligibility": self.eligibility,
            "selected": self.selected,
        }


@dataclass(frozen=True, slots=True)
class CombinedEntry:
    company_key: str
    company_name: str
    selected: RankingEntry
    listings: tuple[Listing, ...]
    identity_source: str

    @property
    def nse(self) -> Listing | None:
        return next((item for item in self.listings if item.exchange == "NSE"), None)

    @property
    def bse(self) -> Listing | None:
        return next((item for item in self.listings if item.exchange == "BSE"), None)

    @property
    def exchange(self) -> str:
        return self.selected.exchange

    @property
    def score(self) -> float:
        return self.selected.score

    def to_dict(self) -> dict[str, Any]:
        payload = self.selected.to_dict()
        payload.update(
            {
                "company_key": self.company_key,
                "company_name": self.company_name,
                "name": self.company_name,
                "selected_exchange": self.selected.exchange,
                "nse": self.nse.to_dict() if self.nse else None,
                "bse": self.bse.to_dict() if self.bse else None,
                "listings": [item.to_dict() for item in self.listings],
                "identity_source": self.identity_source,
                "source_selection": (
                    "newest eligible bar, then deeper closed-bar history, then "
                    "freshness, then NSE as the primary listing, then instrument id"
                ),
            }
        )
        return payload

    def universe_member(self) -> dict[str, Any]:
        payload = self.selected.to_dict()
        return {
            "company_key": self.company_key,
            "company_name": self.company_name,
            "instrument_id": self.selected.instrument_id,
            "symbol": self.selected.symbol,
            "selected_exchange": self.selected.exchange,
            "score": round(self.selected.score, 4),
            "price": self.selected.price,
            "change_pct": self.selected.change_pct,
            "market_data_at": self.selected.market_data_at,
            "sector": self.selected.sector,
            "direction": self.selected.direction,
            "identity_source": self.identity_source,
            "nse": self.nse.to_dict() if self.nse else None,
            "bse": self.bse.to_dict() if self.bse else None,
            "listings": [item.to_dict() for item in self.listings],
            "eligible": True,
            "contributions": payload.get("contributions") or [],
            "missing_components": payload.get("missing_components") or [],
        }


@dataclass(frozen=True, slots=True)
class CombinedRankingResult:
    generated_at: str
    market_data_at: str
    methodology_version: str
    top: tuple[CombinedEntry, ...]
    bottom: tuple[CombinedEntry, ...]
    excluded: tuple[Exclusion, ...]
    entries: tuple[CombinedEntry, ...]
    universe_members: tuple[Mapping[str, Any], ...]
    coverage: Mapping[str, Any]
    min_magnitude: float
    slot_report: Mapping[str, Any] = field(default_factory=dict)

    @property
    def eligible(self) -> int:
        return len(self.entries)

    @property
    def considered(self) -> int:
        return int(self.coverage.get("companies") or 0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": COMBINED_EXCHANGE,
            "generated_at": self.generated_at,
            "market_data_at": self.market_data_at,
            "methodology": {
                "version": self.methodology_version,
                "name": COMBINED_METHODOLOGY_NAME,
                "total_weight": TOTAL_WEIGHT,
                "components": [
                    {"component": name, "weight": weight, "basis": basis}
                    for name, weight, basis in COMPONENTS
                ],
                "min_magnitude": self.min_magnitude,
                "threshold_applied": False,
                "top_rule": "highest composite score first, exactly up to 20",
                "bottom_rule": "lowest composite score first, exactly up to 20",
                "universe_rule": (
                    "one company once; NSE and BSE listings share an explicit ISIN/company id "
                    "or the same symbol and normalised legal name"
                ),
                "source_rule": (
                    "one listing per company, chosen by data quality; prices and volumes "
                    "from the two exchanges are never blended"
                ),
                "look_ahead": "only stored closed bars at or before the scoring clock",
            },
            "ranking_metric": "composite score (uni-1 weighted sum)",
            "ranking_period": COMBINED_RANKING_PERIOD,
            "snapshot_policy": COMBINED_SNAPSHOT_POLICY,
            "snapshot_mixed": bool(self.coverage.get("snapshot_mixed")),
            "considered": int(self.coverage.get("companies") or 0),
            "eligible": len(self.entries),
            "coverage": dict(self.coverage),
            "top": [item.to_dict() for item in self.top],
            "bottom": [item.to_dict() for item in self.bottom],
            "excluded": [item.to_dict() for item in self.excluded],
            "excluded_listing_count": len(self.excluded),
            "excluded_companies": [
                dict(item) for item in self.universe_members if not item.get("eligible")
            ],
            "slot_report": dict(self.slot_report),
        }

    def universe(self) -> dict[str, Any]:
        return {
            "exchange": COMBINED_EXCHANGE,
            "generated_at": self.generated_at,
            "methodology_version": self.methodology_version,
            "market_data_at": self.market_data_at,
            "coverage": dict(self.coverage),
            "company_count": len(self.universe_members),
            "eligible_company_count": len(self.entries),
            "excluded_company_count": sum(
                1 for item in self.universe_members if not item.get("eligible")
            ),
            "companies": [dict(item) for item in self.universe_members],
        }


def _closed_bars(row: Mapping[str, Any]) -> int:
    coverage = row.get("coverage")
    if not isinstance(coverage, Mapping):
        return 0
    for field_name in ("closed_bars", "stored_bars"):
        value = _number(coverage.get(field_name))
        if value is not None:
            return int(value)
    return 0


def _freshness_rank(value: object) -> int:
    text = str(value or "").strip().lower()
    if text == "fresh":
        return 3
    if text in {"closed_market", "recent"}:
        return 2
    if text in {"delayed", "aging"}:
        return 1
    return 0


def _listing_priority(row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Data-quality ordering for the one listing used per company.

    Score is deliberately absent: choosing the listing with the higher score
    would inflate the Top list and deepen the Bottom list.
    """

    moment = _parse_time(row.get("as_of"))
    timestamp = moment.timestamp() if moment is not None else 0.0
    exchange = normalize_exchange(row.get("exchange"))
    return (
        -timestamp,
        -_closed_bars(row),
        -_freshness_rank(row.get("freshness")),
        -{"NSE": 2, "BSE": 1}.get(exchange, 0),
        str(row.get("instrument_id") or ""),
    )


def _listing(row: Mapping[str, Any], *, selected: bool, now: datetime) -> Listing:
    moment = _parse_time(row.get("as_of"))
    reason = _eligibility(row, now=now)
    # The display helper only needs the recorded reason; eligibility itself
    # was already decided against the shared scoring clock.
    return Listing(
        instrument_id=str(row.get("instrument_id") or ""),
        exchange=normalize_exchange(row.get("exchange")),
        symbol=str(row.get("symbol") or ""),
        name=str(row.get("name") or row.get("symbol") or ""),
        market_data_at=moment.isoformat() if moment else "",
        price=_number(row.get("last_price")),
        freshness=str(row.get("freshness") or ""),
        provider=str(row.get("provider") or ""),
        eligible=reason is None,
        eligibility="" if reason is None else f"{reason[0]}: {reason[1]}",
        selected=selected,
    )


def rank_combined(
    rows: Iterable[Mapping[str, Any]],
    *,
    now: datetime | None = None,
    limit: int = 20,
    min_magnitude: float = DEFAULT_MIN_MAGNITUDE,
) -> CombinedRankingResult:
    """Rank the one deduplicated NSE+BSE company universe.

    The score function, bar, freshness gate and clock are identical to
    :func:`rank_exchange`.  A company with two listings contributes one entry;
    the listing is chosen by data quality before it is scored, never by the
    score itself, and the two listings' prices/volumes are never mixed.
    """

    clock = (now or datetime.now(UTC)).astimezone(UTC)
    size = max(1, min(int(limit), 100))
    threshold = abs(float(min_magnitude))
    groups: dict[str, list[Mapping[str, Any]]] = {}
    identity_sources: dict[str, str] = {}
    for row in rows:
        exchange = normalize_exchange(row.get("exchange"))
        if exchange not in SUPPORTED_EXCHANGES:
            continue
        key, source = company_identity(row)
        groups.setdefault(key, []).append(row)
        identity_sources.setdefault(key, source)

    entries: list[CombinedEntry] = []
    universe_members: list[Mapping[str, Any]] = []
    excluded: list[Exclusion] = []
    excluded_companies = 0
    for key, group in groups.items():
        eligible_rows: list[Mapping[str, Any]] = []
        reasons: list[tuple[Mapping[str, Any], str, str]] = []
        for row in group:
            reason = _eligibility(row, now=clock)
            if reason is None:
                eligible_rows.append(row)
            else:
                reasons.append((row, reason[0], reason[1]))
        # Every ineligible listing is auditable, including the stale leg of a
        # company whose other exchange listing is valid.  Company coverage is
        # counted separately below so 123 listing rows never masquerade as 123
        # excluded companies.
        for row, code, detail in reasons:
            excluded.append(
                Exclusion(
                    str(row.get("instrument_id") or ""),
                    normalize_exchange(row.get("exchange")),
                    str(row.get("symbol") or ""),
                    code,
                    detail,
                )
            )
        if not eligible_rows:
            excluded_companies += 1
            first = group[0]
            listings = tuple(_listing(row, selected=False, now=clock) for row in group)
            moment = _parse_time(first.get("as_of"))
            universe_members.append(
                {
                    "company_key": key,
                    "company_name": max(
                        (str(row.get("name") or "").strip() for row in group),
                        key=len,
                        default=str(first.get("symbol") or ""),
                    ),
                    "instrument_id": str(first.get("instrument_id") or ""),
                    "symbol": str(first.get("symbol") or ""),
                    "selected_exchange": "",
                    "score": None,
                    "price": _number(first.get("last_price")),
                    "change_pct": _number(first.get("change_pct")),
                    "market_data_at": moment.isoformat() if moment else "",
                    "sector": str(first.get("sector") or "") or None,
                    "direction": "",
                    "identity_source": identity_sources.get(key, "unmapped"),
                    "nse": next((item.to_dict() for item in listings if item.exchange == "NSE"), None),
                    "bse": next((item.to_dict() for item in listings if item.exchange == "BSE"), None),
                    "listings": [item.to_dict() for item in listings],
                    "eligible": False,
                    "eligibility": "; ".join(
                        sorted({f"{code}: {detail}" for _row, code, detail in reasons})
                    ),
                    "exclusion_codes": sorted({code for _row, code, _detail in reasons}),
                    "exclusion_reasons": [
                        {
                            "instrument_id": str(row.get("instrument_id") or ""),
                            "exchange": normalize_exchange(row.get("exchange")),
                            "symbol": str(row.get("symbol") or ""),
                            "code": code,
                            "detail": detail,
                        }
                        for row, code, detail in reasons
                    ],
                    "contributions": [],
                    "missing_components": [],
                }
            )
            continue
        chosen = sorted(eligible_rows, key=_listing_priority)[0]
        moment = _parse_time(chosen.get("as_of"))
        score, contributions, missing = score_row(chosen)
        direction = "bullish" if score > 0 else "bearish" if score < 0 else "neutral"
        company_name = max(
            (str(row.get("name") or "").strip() for row in group),
            key=len,
            default=str(chosen.get("symbol") or ""),
        )
        selected = RankingEntry(
            instrument_id=str(chosen.get("instrument_id") or ""),
            exchange=normalize_exchange(chosen.get("exchange")),
            symbol=str(chosen.get("symbol") or ""),
            name=company_name,
            score=score,
            price=_number(chosen.get("last_price")),
            change_pct=_number(chosen.get("change_pct")),
            market_data_at=moment.isoformat() if moment else "",
            direction=direction,
            contributions=contributions,
            missing=missing,
            order_block_status=str(chosen.get("order_block_status") or ""),
            order_block_direction=str(chosen.get("order_block_direction") or ""),
            sector=str(chosen.get("sector") or "") or None,
        )
        listings = tuple(
            _listing(
                row,
                selected=str(row.get("instrument_id") or "") == selected.instrument_id,
                now=clock,
            )
            for row in group
        )
        entry = CombinedEntry(
            company_key=key,
            company_name=company_name,
            selected=selected,
            listings=listings,
            identity_source=identity_sources.get(key, "unmapped"),
        )
        entries.append(entry)
        universe_members.append(entry.universe_member())

    descending = sorted(entries, key=lambda item: (-item.score, item.company_key))
    ascending = sorted(entries, key=lambda item: (item.score, item.company_key))
    top = tuple(descending[:size])
    bottom = tuple(ascending[:size])

    snapshot_times = sorted(
        {
            item.selected.market_data_at
            for item in entries
            if item.selected.market_data_at
        }
    )
    snapshot_mixed = len(snapshot_times) > 1
    snapshot_at = snapshot_times[-1] if snapshot_times else ""
    lag_seconds = 0.0
    if len(snapshot_times) > 1:
        first_snapshot = _parse_time(snapshot_times[0])
        last_snapshot = _parse_time(snapshot_times[-1])
        if first_snapshot is not None and last_snapshot is not None:
            lag_seconds = max(
                0.0, (last_snapshot - first_snapshot).total_seconds()
            )

    nse_listings = sum(1 for group in groups.values() for row in group if normalize_exchange(row.get("exchange")) == "NSE")
    bse_listings = sum(1 for group in groups.values() for row in group if normalize_exchange(row.get("exchange")) == "BSE")
    dual_listed = sum(
        1
        for group in groups.values()
        if {normalize_exchange(row.get("exchange")) for row in group} >= {"NSE", "BSE"}
    )
    nse_only = sum(
        1
        for group in groups.values()
        if {normalize_exchange(row.get("exchange")) for row in group} == {"NSE"}
    )
    bse_only = sum(
        1
        for group in groups.values()
        if {normalize_exchange(row.get("exchange")) for row in group} == {"BSE"}
    )
    selected_sources: dict[str, int] = {}
    for item in entries:
        selected_sources[item.exchange] = selected_sources.get(item.exchange, 0) + 1
    identity_counts: dict[str, int] = {}
    for key in groups:
        source = identity_sources.get(key, "unmapped")
        identity_counts[source] = identity_counts.get(source, 0) + 1
    overlap_keys = {item.company_key for item in top} & {item.company_key for item in bottom}
    eligible_listing_count = sum(
        1
        for member in universe_members
        for listing in member.get("listings", [])
        if listing.get("eligible")
    )
    coverage = {
        "companies": len(groups),
        "eligible_companies": len(entries),
        "fresh_ranking_eligible_companies": len(entries),
        "considered_companies": len(groups),
        "excluded_companies": excluded_companies,
        "nse_listings": nse_listings,
        "bse_listings": bse_listings,
        "listing_count": nse_listings + bse_listings,
        "eligible_listings": eligible_listing_count,
        "fresh_ranking_eligible_listings": eligible_listing_count,
        "listing_observations": nse_listings + bse_listings,
        "excluded_listings": len(excluded),
        "dual_listed_companies": dual_listed,
        "nse_only_companies": nse_only,
        "bse_only_companies": bse_only,
        "selected_sources": dict(sorted(selected_sources.items())),
        "identity_sources": dict(sorted(identity_counts.items())),
        "snapshot_at": snapshot_at,
        "snapshot_mixed": snapshot_mixed,
        "oldest_selected_bar": snapshot_times[0] if snapshot_times else "",
        "newest_selected_bar": snapshot_at,
        "max_snapshot_lag_seconds": round(lag_seconds, 1),
        "top_bottom_overlap": len(overlap_keys),
        "top_bottom_overlap_keys": sorted(overlap_keys),
        "partial_coverage": excluded_companies > 0 or snapshot_mixed,
    }

    company_exclusion_counts: dict[str, int] = {}
    listing_exclusion_counts: dict[str, int] = {}
    exclusion_examples: dict[str, str] = {}
    for listing_exclusion in excluded:
        code = listing_exclusion.code
        listing_exclusion_counts[code] = listing_exclusion_counts.get(code, 0) + 1
        exclusion_examples.setdefault(code, listing_exclusion.detail)
    for member in universe_members:
        if member.get("eligible"):
            continue
        for code in member.get("exclusion_codes", []):
            company_exclusion_counts[code] = company_exclusion_counts.get(code, 0) + 1

    def report(selected: int, side: str) -> dict[str, Any]:
        shortfall = max(0, size - selected)
        reason = ""
        if shortfall:
            reason = (
                f"{shortfall} of {size} slots had no fresh ranking-eligible company; only "
                f"{len(entries)} fresh ranking-eligible compan{'y' if len(entries) == 1 else 'ies'} "
                f"were available"
            )
            if company_exclusion_counts:
                breakdown = ", ".join(
                    f"{code} x{count}"
                    for code, count in sorted(company_exclusion_counts.items())
                )
                reason += (
                    f"; {excluded_companies} companies ({len(excluded)} listing "
                    f"observations) excluded: {breakdown}"
                )
        return {
            "side": side,
            "requested": size,
            "selected": selected,
            "slots_unavailable": shortfall,
            "eligible": len(entries),
            "considered": len(groups),
            "excluded": excluded_companies,
            "excluded_listings": len(excluded),
            "exclusion_counts": dict(sorted(company_exclusion_counts.items())),
            "exclusion_listing_counts": dict(sorted(listing_exclusion_counts.items())),
            "exclusion_examples": dict(sorted(exclusion_examples.items())),
            "reason": reason,
        }

    return CombinedRankingResult(
        generated_at=clock.isoformat(),
        market_data_at=snapshot_at,
        methodology_version=COMBINED_METHODOLOGY_VERSION,
        top=top,
        bottom=bottom,
        excluded=tuple(excluded),
        entries=tuple(entries),
        universe_members=tuple(universe_members),
        coverage=coverage,
        min_magnitude=threshold,
        slot_report={"top": report(len(top), "top"), "bottom": report(len(bottom), "bottom")},
    )

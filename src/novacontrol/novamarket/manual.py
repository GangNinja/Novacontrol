"""Manual paper BUY/SELL over the ONE NM-08/NM-10 path.

A manual order is a proposal like any other: it carries a real risk decision,
is validated by the paper execution engine (session, quote, quantity, funds,
inventory, duplication), and is filled by the same simulated executor that
fills autonomous orders.  The only difference is attribution: the proposal id
is prefixed ``man_`` and the strategy is ``manual``, so the order history can
label it MANUAL without a second ledger.

Manual orders are never market orders against a closed exchange: the session
and quote are checked before the proposal leaves this module.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from .execution.models import OrderSide, money
from .execution.models import quantity as parse_quantity
from .execution.pricing import fee_breakdown

MANUAL_STRATEGY_ID = "manual"
MANUAL_STRATEGY_VERSION = "manual-v1"
VALID_ORDER_TYPES = ("market", "limit", "stop", "stop_limit")
PREVIEW_TTL = timedelta(minutes=5)


class ManualOrderError(ValueError):
    """A manual order cannot be accepted; ``code`` names why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _text(value: object) -> str:
    return str(value or "").strip()


def _float(value: object) -> float | None:
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return parsed


def _exchange_open(snapshot: Mapping[str, Any], exchange: str) -> tuple[bool, str]:
    exchanges = snapshot.get("exchanges")
    if isinstance(exchanges, Mapping):
        row = exchanges.get(exchange) or exchanges.get(exchange.upper())
        if isinstance(row, Mapping):
            status = _text(row.get("status") or row.get("state")).lower()
            if status:
                return status in {"open", "special_session", "special"}, status
            flag = row.get("open", row.get("is_open", row.get("tradable")))
            if isinstance(flag, bool):
                return flag, "open" if flag else "closed"
    # The shared NSE/BSE snapshot carries one top-level ``state``; a per-exchange
    # map is supported when a caller supplies one.
    status = _text(snapshot.get("status") or snapshot.get("state")).lower()
    if status:
        return status in {"open", "special_session", "special", "continuous"}, status
    return False, "unknown"


class ManualTradingService:
    """Preview, confirm and submit manual paper orders."""

    def __init__(
        self,
        *,
        prices: Callable[[str], Mapping[str, Any]],
        instruments: Callable[[], list[Mapping[str, Any]]],
        session: Callable[[], Mapping[str, Any]],
        portfolios: Any,
        risk: Any,
        execution: Any,
        clock: Callable[[], datetime] | None = None,
        exchange_for: Callable[[str], str] | None = None,
        position: Callable[[str, str], Any] | None = None,
        catalogue: Callable[[str], list[Mapping[str, Any]]] | None = None,
    ) -> None:
        self._prices = prices
        self._instruments = instruments
        # The priced universe is intentionally small; the catalogue is the
        # canonical 4,000+ instrument registry. Manual search must not hide a
        # valid MIC-qualified instrument merely because it is outside the
        # priced subset — preview still fails closed when no quote exists.
        self._catalogue = catalogue or (lambda query: [])
        self._session = session
        self._portfolios = portfolios
        self._risk = risk
        self._execution = execution
        self._clock = clock or (lambda: datetime.now(UTC))
        self._exchange_for = exchange_for or (lambda instrument_id: "")
        self._position = position

    # -- validation ----------------------------------------------------------
    def _identity(self, instrument_id: str, exchange: str) -> dict[str, Any]:
        key = _text(instrument_id)
        if not key:
            raise ManualOrderError("INSTRUMENT_REQUIRED", "instrument_id is required")
        row = next(
            (
                dict(item)
                for item in [*self._instruments(), *self._catalogue(key)]
                if _text(item.get("instrument_id")) == key
            ),
            None,
        )
        if row is None:
            raise ManualOrderError(
                "INSTRUMENT_UNKNOWN", f"unknown or unloaded instrument {key!r}"
            )
        detected = _text(row.get("exchange") or self._exchange_for(key)).upper()
        if detected.startswith("X"):
            detected = detected[1:]
        if exchange and detected and detected != exchange.upper():
            raise ManualOrderError(
                "EXCHANGE_MISMATCH",
                f"instrument {key!r} belongs to {detected}, not {exchange.upper()}",
            )
        if detected not in {"NSE", "BSE"}:
            raise ManualOrderError(
                "EXCHANGE_UNSUPPORTED", "only NSE and BSE paper instruments are supported"
            )
        row["exchange"] = detected
        return row

    def _reference(self, instrument_id: str) -> dict[str, Any]:
        quote = dict(self._prices(instrument_id))
        price = _float(quote.get("price"))
        if not quote.get("available") or price is None or price <= 0:
            raise ManualOrderError(
                "QUOTE_UNAVAILABLE",
                "no acceptable stored price or usable quote exists for this instrument",
            )
        if not _text(quote.get("as_of")):
            raise ManualOrderError("QUOTE_UNDATED", "the reference price has no timestamp")
        return quote

    def _portfolio(self, portfolio_id: str) -> dict[str, Any]:
        key = _text(portfolio_id)
        if not key:
            raise ManualOrderError("PORTFOLIO_REQUIRED", "a paper portfolio is required")
        try:
            detail = self._portfolios.detail(key)
        except Exception as exc:  # noqa: BLE001 - unknown portfolios fail closed
            raise ManualOrderError("PORTFOLIO_UNKNOWN", f"portfolio {key!r}: {exc}") from exc
        body = dict(detail.get("portfolio") or detail)
        status = _text(body.get("status")).split(".")[-1].lower()
        if status and status != "active":
            raise ManualOrderError(
                "PORTFOLIO_INACTIVE", f"portfolio {key!r} is {status}, not active"
            )
        return body

    def _quantity(self, side: str, raw: object) -> Decimal:
        if raw in (None, ""):
            raise ManualOrderError("QUANTITY_REQUIRED", "quantity is required")
        try:
            value: Decimal = parse_quantity(raw)
        except Exception as exc:  # noqa: BLE001
            raise ManualOrderError("QUANTITY_INVALID", f"invalid quantity: {exc}") from exc
        if value <= 0:
            raise ManualOrderError("QUANTITY_INVALID", "quantity must be positive")
        if side == "sell" and self._position is None:
            return value
        return value

    def _order_type(self, raw: object) -> str:
        value = _text(raw or "market").lower().replace("-", "_")
        if value not in VALID_ORDER_TYPES:
            raise ManualOrderError(
                "ORDER_TYPE_UNSUPPORTED",
                f"unsupported order type {raw!r}; supported: {', '.join(VALID_ORDER_TYPES)}",
            )
        return value

    def _normalise(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        side = _text(payload.get("side")).lower()
        if side not in {"buy", "sell"}:
            raise ManualOrderError("SIDE_INVALID", "side must be BUY or SELL")
        instrument = self._identity(
            _text(payload.get("instrument_id")), _text(payload.get("exchange"))
        )
        exchange = instrument["exchange"]
        order_type = self._order_type(payload.get("order_type"))
        limit_price = payload.get("limit_price")
        trigger_price = payload.get("trigger_price")
        if order_type in {"limit", "stop_limit"} and limit_price in (None, ""):
            raise ManualOrderError("LIMIT_REQUIRED", f"{order_type} requires a limit price")
        if order_type in {"stop", "stop_limit"} and trigger_price in (None, ""):
            raise ManualOrderError("TRIGGER_REQUIRED", f"{order_type} requires a trigger price")
        if order_type == "market" and limit_price not in (None, ""):
            raise ManualOrderError(
                "LIMIT_ON_MARKET", "a market order must not carry a limit price"
            )
        opening, session_state = _exchange_open(dict(self._session()), exchange)
        if not opening:
            raise ManualOrderError(
                "EXCHANGE_CLOSED",
                f"{exchange} is {session_state}; manual paper orders need an open session",
            )
        quote = self._reference(instrument["instrument_id"])
        portfolio = self._portfolio(_text(payload.get("portfolio_id")))
        quantity = self._quantity(side, payload.get("quantity"))
        price = Decimal(str(quote.get("price")))
        reference = money(price)
        estimated = money(quantity * price)
        return {
            "instrument": instrument,
            "exchange": exchange,
            "side": side,
            "order_type": order_type,
            "quantity": quantity,
            "limit_price": money(limit_price) if limit_price not in (None, "") else None,
            "trigger_price": money(trigger_price) if trigger_price not in (None, "") else None,
            "quote": quote,
            "portfolio": portfolio,
            "portfolio_id": _text(payload.get("portfolio_id")),
            "reference_price": reference,
            "estimated_value": estimated,
        }

    @staticmethod
    def _fingerprint(body: Mapping[str, Any]) -> str:
        raw = "|".join(
            [
                str(body.get("instrument", {}).get("instrument_id")),
                str(body.get("side")),
                str(body.get("order_type")),
                str(body.get("quantity")),
                str(body.get("limit_price") or ""),
                str(body.get("trigger_price") or ""),
                str(body.get("portfolio_id")),
            ]
        )
        return "prev_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    def instruments(
        self, *, query: str = "", exchange: str = "", limit: int = 25
    ) -> dict[str, Any]:
        needle = _text(query).lower()
        target = _text(exchange).upper()
        rows = []
        seen: set[str] = set()
        # Catalogue first, then the priced universe for rows the catalogue does
        # not yet know. Both are filtered by symbol, company name and canonical
        # ID, so a search cannot silently miss a valid instrument.
        for item in [*self._catalogue(needle), *self._instruments()]:
            row = dict(item)
            instrument_id = _text(row.get("instrument_id"))
            if not instrument_id or instrument_id in seen:
                continue
            detected = _text(row.get("exchange") or row.get("mic")).upper().lstrip("X")
            if target and detected != target:
                continue
            if needle and needle not in _text(row.get("symbol")).lower() and needle not in _text(
                row.get("name")
            ).lower() and needle not in instrument_id.lower():
                continue
            price = _float(row.get("last_price"))
            as_of = _text(row.get("as_of"))
            if price is None:
                try:
                    quote = dict(self._prices(instrument_id))
                except Exception:  # noqa: BLE001 - a missing quote is not a search failure
                    quote = {}
                if quote.get("available"):
                    price = _float(quote.get("price"))
                    as_of = _text(quote.get("as_of"))
            seen.add(instrument_id)
            rows.append(
                {
                    "instrument_id": instrument_id,
                    "exchange": detected,
                    "symbol": row.get("symbol"),
                    "name": row.get("name"),
                    "price": price,
                    "as_of": as_of or None,
                }
            )
            if len(rows) >= max(1, min(int(limit), 100)):
                break
        return {"ok": True, "instruments": rows}

    # -- preview / submit ----------------------------------------------------
    async def preview(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        body = self._normalise(payload)
        preview_id = self._fingerprint(body)
        notional = body["estimated_value"]
        risk_action = "add_position" if body["side"] == "buy" else "reduce_position"
        risk = await self._risk.assess(
            risk_action,
            portfolio_id=body["portfolio_id"],
            proposal_id=preview_id,
            instrument_id=body["instrument"]["instrument_id"],
            side=body["side"],
            notional=notional,
            actor="manual-preview",
        )
        outcome = _text(risk.get("outcome")).lower()
        engine = self._execution
        fees = fee_breakdown(notional, OrderSide(body["side"]), engine.config)
        expires_at = (self._clock() + PREVIEW_TTL).isoformat()
        return {
            "ok": outcome == "approved",
            "preview_id": preview_id,
            "expires_at": expires_at,
            "order": {
                "exchange": body["exchange"],
                "instrument_id": body["instrument"]["instrument_id"],
                "symbol": body["instrument"].get("symbol"),
                "name": body["instrument"].get("name"),
                "side": body["side"].upper(),
                "quantity": str(body["quantity"]),
                "order_type": body["order_type"],
                "limit_price": str(body["limit_price"]) if body["limit_price"] else None,
                "trigger_price": str(body["trigger_price"]) if body["trigger_price"] else None,
                "reference_price": str(body["reference_price"]),
                "estimated_value": str(body["estimated_value"]),
                "portfolio_id": body["portfolio_id"],
                "source": "MANUAL",
            },
            "quote": {
                "price": _float(body["quote"].get("price")),
                "as_of": body["quote"].get("as_of"),
                "freshness": body["quote"].get("freshness"),
                "basis": body["quote"].get("price_basis"),
            },
            "fees": {key: str(value) for key, value in fees.items()},
            "risk": {
                "outcome": outcome or "unknown",
                "decision_id": risk.get("decision_id") or risk.get("risk_decision_id"),
                "violations": list(risk.get("violations") or ()),
                "restrictions": list(risk.get("restrictions") or ()),
                "policy_version": risk.get("policy_version"),
            },
            "confirm_required": True,
            "execution_allowed": outcome == "approved",
        }

    async def submit(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        confirmed = payload.get("confirm") is True
        if not confirmed:
            raise ManualOrderError(
                "CONFIRMATION_REQUIRED",
                "manual paper orders require confirm=true after an approved preview",
            )
        body = self._normalise(payload)
        expected = self._fingerprint(body)
        supplied = _text(payload.get("preview_id"))
        if supplied and supplied != expected:
            raise ManualOrderError(
                "PREVIEW_CHANGED",
                "the order changed after its preview; review and confirm the new order",
            )
        instrument_id = body["instrument"]["instrument_id"]
        notional = body["estimated_value"]
        risk_action = "add_position" if body["side"] == "buy" else "reduce_position"
        seed = "|".join(
            [
                expected,
                body["portfolio_id"],
                _text(payload.get("idempotency_key")),
            ]
        )
        proposal_id = "man_" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]
        risk = await self._risk.assess(
            risk_action,
            portfolio_id=body["portfolio_id"],
            proposal_id=proposal_id,
            instrument_id=instrument_id,
            side=body["side"],
            notional=notional,
            actor=str(payload.get("actor") or "manual-operator"),
        )
        outcome = _text(risk.get("outcome")).lower()
        if outcome != "approved":
            return {
                "ok": False,
                "code": "RISK_REJECTED",
                "risk": dict(risk),
                "order": None,
                "fills": [],
            }
        decision_id = _text(risk.get("risk_decision_id") or risk.get("decision_id"))
        if not decision_id:
            raise ManualOrderError(
                "RISK_DECISION_MISSING", "the risk assessment returned no decision id"
            )
        proposal = {
            "proposal_id": proposal_id,
            "status": "approved",
            "decision_status": "risk_approved",
            "risk_outcome": "approved",
            "risk_decision_id": decision_id,
            "risk_state_version": _text(risk.get("state_version")),
            "action": body["side"],
            "side": body["side"],
            "portfolio_id": body["portfolio_id"],
            "instrument_id": instrument_id,
            "strategy_id": MANUAL_STRATEGY_ID,
            "strategy_version": MANUAL_STRATEGY_VERSION,
            "notional": str(notional),
            "reference_price": str(body["reference_price"]),
            "reason": _text(payload.get("note")) or "manual paper order",
            "source": "MANUAL",
        }
        result = await self._execution.submit(
            proposal_id,
            proposal=proposal,
            quantity=body["quantity"],
            order_type=body["order_type"],
            limit_price=body["limit_price"],
            trigger_price=body["trigger_price"],
            idempotency_key=_text(payload.get("idempotency_key")),
            actor=str(payload.get("actor") or "manual-operator"),
            execute=True,
        )
        order = dict(result.get("order") or {})
        order["source"] = "MANUAL"
        return {
            "ok": bool(result.get("ok", True)),
            "source": "MANUAL",
            "proposal_id": proposal_id,
            "risk": dict(risk),
            "order": order,
            "fills": list(result.get("fills") or ()),
            "replayed": bool(result.get("replayed")),
        }

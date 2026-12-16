"""Read-only preflight for a live NSE/BSE manual paper-trading session.

What this checks
----------------
The API is reachable and running, execution is paper-only, every portfolio is
simulated, market data and the Yahoo provider are healthy, the wallet ledger
reconciles, every book's wallet exists, risk policies are loaded, the requested
instruments are available, the official NSE/BSE calendar says the session date
is scheduled, the synthetic ACCEPT position is still stale/unclassified, the 16
wallet decisions are still unapproved, and the quote freshness/session state is
reported exactly as the application sees it.

What this never does
--------------------
It uses ``GET`` only by default.  ``--reconcile`` adds the non-mutating
``POST /market/wallet/reconcile`` integrity check, whose store method repairs
nothing and writes no ledger row.  It does not preview, confirm or submit an
order, does not transfer or consolidate cash, does not write a ledger row, does
not change a risk policy and does not take an approval token.  A live order is
still a separate, explicitly approved operator action.

Usage::

    PYTHONPATH=src python scripts/open_session_preflight.py \
        --base-url http://127.0.0.1:8035 \
        --instrument XNSE:RELIANCE --instrument XNSE:AARTIIND \
        --output docs/evidence/novamarket_paper_trading/preflight.json

Before the session, run without ``--require-open``: a closed market is reported
as ``READY_MARKET_CLOSED`` (exit 0) so the rest of the readiness chain can be
verified.  During the session, add ``--require-open``; a closed or stale market
then blocks with exit 1.  An unreachable API or missing token exits 2.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta, timezone
from datetime import date as date_type
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INSTRUMENTS = ("XNSE:RELIANCE", "XNSE:AARTIIND")
OPEN_STATES = {"open", "continuous", "special_session", "special"}
FRESH_STATES = {"fresh", "delayed"}

IST = timezone(timedelta(hours=5, minutes=30))
CALENDAR_YEAR = 2026
CORE_PORTFOLIO_ID = "pf_769a851683bb48ff494a"
ACCEPT_PORTFOLIO_ID = "pf_31198029410129e5f227"
SCENARIO_MAX_NOTIONAL = 1500.00
DEFAULT_CLASSIFICATION_EVIDENCE = (
    ROOT / "docs/evidence/novamarket_wallet/classification/wallet-classification.json"
)
DEFAULT_APPROVAL_FILE = (
    ROOT / "docs/evidence/novamarket_paper_trading/operator-approval.json"
)

NSE_CALENDAR_SOURCE = {
    "name": "Trading holidays for the calendar year 2026",
    "publisher": "National Stock Exchange of India Limited, Capital Market Segment",
    "reference": "NSE/CMTR/71775 (Circular 172/2025)",
    "published": "2025-12-12",
    "url": "https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf",
    "note": (
        "The annual circular lists 15 weekday holidays. The 15-Jan-2026 MCGM "
        "election day was added to the NSE calendar after this circular and is "
        "listed by BSE."
    ),
}
BSE_CALENDAR_SOURCE = {
    "name": "Trading Holidays for 2026 - Equity Segment, Equity Derivative Segment",
    "publisher": "BSE Ltd.",
    "url": "https://www.bseindia.com/static/markets/marketinfo/listholi",
    "checked": "2026-12-06",
    "note": (
        "Lists 16 weekday holidays including 15-Jan-2026. The exchange may alter "
        "or change a holiday by a separate circular."
    ),
}
MARKET_HOURS_SOURCE = {
    "name": "Market Timings - NSE India",
    "url": "https://www.nseindia.com/market-data/market-timings",
}
# Fail closed: a date is only a scheduled trading day when NEITHER exchange lists
# it as a holiday.  The 15-Jan-2026 entry is on BSE's official list and was added
# to NSE's calendar after circular 172/2025; it is already in the past.
EQUITY_HOLIDAYS_2026: dict[date_type, str] = {
    date_type(2026, 1, 15): "MCGM Election day (BSE; added to the NSE calendar later)",
    date_type(2026, 1, 26): "Republic Day",
    date_type(2026, 3, 3): "Holi",
    date_type(2026, 3, 26): "Shri Ram Navami",
    date_type(2026, 3, 31): "Shri Mahavir Jayanti",
    date_type(2026, 4, 3): "Good Friday",
    date_type(2026, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date_type(2026, 5, 1): "Maharashtra Day",
    date_type(2026, 5, 28): "Bakri Id",
    date_type(2026, 6, 26): "Muharram",
    date_type(2026, 9, 14): "Ganesh Chaturthi",
    date_type(2026, 10, 2): "Mahatma Gandhi Jayanti",
    date_type(2026, 10, 20): "Dussehra",
    date_type(2026, 11, 10): "Diwali-Balipratipada",
    date_type(2026, 11, 24): "Prakash Gurpurb Sri Guru Nanak Dev",
    date_type(2026, 12, 25): "Christmas",
}
MARKET_HOURS_IST = {
    "pre_open": "09:00-09:15",
    "continuous": "09:15-15:30",
    "closing_session": "15:40-16:00",
}
RECOMMENDED_EXECUTION_WINDOW_IST = "09:20-15:10"


class ApiUnavailable(RuntimeError):
    """The API could not be reached at all."""


class Api:
    def __init__(self, base_url: str, token: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def get(self, path: str) -> tuple[int, Any]:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                try:
                    return response.status, json.loads(raw)
                except json.JSONDecodeError:
                    return response.status, raw.decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                parsed: Any = json.loads(body)
            except json.JSONDecodeError:
                parsed = body
            return exc.code, parsed
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ApiUnavailable(f"{path}: {exc}") from exc

    def post(self, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload or {}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                try:
                    return response.status, json.loads(raw)
                except json.JSONDecodeError:
                    return response.status, raw.decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                parsed: Any = json.loads(body)
            except json.JSONDecodeError:
                parsed = body
            return exc.code, parsed
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ApiUnavailable(f"{path}: {exc}") from exc


def _load_token(env_file: Path, token_env: str, token_file: Path | None) -> str:
    if token_file is not None:
        token = token_file.read_text(encoding="utf-8").strip()
        if token:
            return token
        raise ValueError(f"token file is empty: {token_file}")
    token = os.environ.get(token_env, "").strip()
    if token:
        return token
    if not env_file.is_file():
        raise ValueError(f"no token: set {token_env} or provide --env-file")
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("export "):
            stripped = stripped.removeprefix("export ").strip()
        if not stripped.startswith(f"{token_env}="):
            continue
        value = stripped.split("=", 1)[1].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if value:
            return value
    raise ValueError(f"{token_env} is not set in the environment or {env_file}")


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _session_date(value: str | None) -> date_type:
    if value:
        return date_type.fromisoformat(value)
    return datetime.now(UTC).astimezone(IST).date()


def _calendar_check(
    checks: list[dict[str, Any]],
    session_date: date_type,
    *,
    require_open: bool,
) -> dict[str, Any]:
    weekday = session_date.strftime("%A")
    holiday = EQUITY_HOLIDAYS_2026.get(session_date)
    if session_date.weekday() >= 5:
        state = "CLOSED_WEEKEND"
        detail = (
            f"{session_date.isoformat()} is a {weekday}; NSE and BSE equity markets "
            "are closed at the weekend."
        )
    elif holiday:
        state = "CLOSED_HOLIDAY"
        detail = (
            f"{session_date.isoformat()} is a {weekday} and a listed NSE/BSE equity "
            f"holiday: {holiday}."
        )
    else:
        state = "SCHEDULED_TRADING_DAY"
        detail = (
            f"{session_date.isoformat()} is a {weekday}; no NSE or BSE equity holiday "
            f"is listed. Continuous session {MARKET_HOURS_IST['continuous']} IST; "
            f"recommended execution window {RECOMMENDED_EXECUTION_WINDOW_IST} IST."
        )
    status = "PASS" if state == "SCHEDULED_TRADING_DAY" else (
        "FAIL" if require_open else "WARN"
    )
    _check(
        checks,
        check_id="session.calendar",
        label="Official NSE/BSE trading calendar",
        status=status,
        detail=detail,
        mandatory=require_open,
        evidence={
            "date": session_date.isoformat(),
            "weekday": weekday,
            "state": state,
            "holiday": holiday,
            "nse_source": NSE_CALENDAR_SOURCE,
            "bse_source": BSE_CALENDAR_SOURCE,
            "market_hours_ist": MARKET_HOURS_IST,
            "recommended_execution_window_ist": RECOMMENDED_EXECUTION_WINDOW_IST,
            "market_hours_source": MARKET_HOURS_SOURCE,
        },
    )
    return {
        "date": session_date.isoformat(),
        "weekday": weekday,
        "state": state,
        "holiday": holiday,
        "nse_source": NSE_CALENDAR_SOURCE,
        "bse_source": BSE_CALENDAR_SOURCE,
        "market_hours_ist": MARKET_HOURS_IST,
        "recommended_execution_window_ist": RECOMMENDED_EXECUTION_WINDOW_IST,
        "market_hours_source": MARKET_HOURS_SOURCE,
    }


def _classification_checks(
    checks: list[dict[str, Any]],
    path: Path,
    *,
    core_portfolio_id: str,
    accept_portfolio_id: str,
) -> dict[str, Any]:
    payload = _load_json(path)
    if payload is None:
        _check(
            checks,
            check_id="wallet.classification_evidence",
            label="Wallet classification evidence",
            status="WARN",
            detail=f"classification evidence is not readable at {path}",
            mandatory=False,
        )
        return {"available": False, "core": None, "accept": None, "unapproved": []}

    books = [row for row in payload.get("books", []) if isinstance(row, dict)]
    core = next(
        (row for row in books if str(row.get("portfolio_id")) == core_portfolio_id), None
    )
    accept = next(
        (row for row in books if str(row.get("portfolio_id")) == accept_portfolio_id), None
    )
    accept_positions = [
        row
        for row in ((accept or {}).get("positions") or [])
        if isinstance(row, dict) and str(row.get("instrument_id")) == "XNSE:ACCEPT"
    ]
    accept_position = accept_positions[0] if accept_positions else None
    accept_code = str(((accept or {}).get("classification") or {}).get("code") or "")
    stale = bool((accept_position or {}).get("price_is_stale"))
    accept_ok = bool(accept_position) and stale and accept_code == (
        "ACCEPTANCE_FIXTURE_UNCLASSIFIED"
    )
    _check(
        checks,
        check_id="portfolio.accept_mark",
        label="Synthetic ACCEPT position and stale mark",
        status="PASS" if accept_ok else "WARN",
        detail=(
            (
                "XNSE:ACCEPT is fixture-priced and stale: "
                f"quantity={accept_position.get('quantity')}, "
                f"last_price={accept_position.get('last_price')}, "
                f"priced_at={accept_position.get('priced_at')}, "
                f"age={accept_position.get('price_age_days')}d, "
                f"classification={accept_code}. It is not a price basis for the "
                "RELIANCE order and its proposals are not applied."
            )
            if accept_position
            else "XNSE:ACCEPT position was not found in the classification evidence."
        ),
        mandatory=False,
        evidence={"book": accept, "position": accept_position},
    )

    applied = [
        row.get("portfolio_id")
        for row in books
        if isinstance(row.get("proposed_allocation"), dict)
        and row["proposed_allocation"].get("applied") is True
    ]
    decisions = [
        row for row in payload.get("operator_decisions", []) if isinstance(row, dict)
    ]
    unapproved = [row for row in decisions if row.get("approved") is not True]
    _check(
        checks,
        check_id="wallet.classifications",
        label="Wallet classification decisions",
        status="PASS" if not unapproved else "WARN",
        detail=(
            f"{len(decisions)} decision row(s); {len(unapproved)} unapproved; "
            f"proposals applied={applied or 'none'}. No balance moved."
        ),
        mandatory=False,
        evidence={
            "decisions": len(decisions),
            "unapproved": len(unapproved),
            "applied": applied,
            "integrity": payload.get("integrity"),
        },
    )

    core_code = str(((core or {}).get("classification") or {}).get("code") or "")
    core_decision = next(
        (
            row
            for row in decisions
            if str(row.get("reference")) == f"book:{core_portfolio_id}"
        ),
        None,
    )
    _check(
        checks,
        check_id="portfolio.core_classification",
        label="Core book classification and retention",
        status="PASS" if core_code == "OPERATOR_PAPER_CAPITAL" else "WARN",
        detail=(
            f"classification={core_code or 'missing'}; retention decision "
            f"approved={bool((core_decision or {}).get('approved'))}. "
            "Verified paper origin is not the same as a signed retention approval."
        ),
        mandatory=False,
        evidence={"book": core, "decision": core_decision},
    )
    return {
        "available": True,
        "path": str(path),
        "integrity": payload.get("integrity"),
        "core": core,
        "core_decision": core_decision,
        "accept": accept,
        "accept_position": accept_position,
        "unapproved": unapproved,
        "applied": applied,
    }


def _fee_estimate(notional: float, fees: dict[str, Any] | None) -> dict[str, float]:
    components = (fees or {}).get("components_bps") or {}

    def bps(name: str, default: float = 0.0) -> float:
        try:
            return float(components.get(name, default))
        except (TypeError, ValueError):
            return default

    brokerage = round(notional * bps("brokerage") / 10000, 2)
    exchange = round(notional * bps("exchange_transaction") / 10000, 2)
    sebi = round(notional * bps("sebi_turnover") / 10000, 2)
    stamp = round(notional * bps("stamp_duty_buy") / 10000, 2)
    gst = round((brokerage + exchange + sebi) * bps("gst_percent", 18.0) / 100, 2)
    return {
        "brokerage": brokerage,
        "exchange_transaction": exchange,
        "sebi_turnover": sebi,
        "stamp_duty": stamp,
        "gst": gst,
        "total": round(brokerage + exchange + sebi + stamp + gst, 2),
    }


def _operator_approval_check(
    checks: list[dict[str, Any]],
    path: Path,
    *,
    scenario: dict[str, Any],
    session_date: date_type,
    require_open: bool,
) -> dict[str, Any]:
    approval = _load_json(path)
    expected = str(scenario.get("preview_id_expected") or "")
    problems: list[str] = []
    if approval is None:
        problems.append(f"no approval file at {path}")
    else:
        if approval.get("approved") is not True:
            problems.append("approved is not true")
        if str(approval.get("preview_id") or "") != expected:
            problems.append("preview_id does not match the scenario fingerprint")
        if str(approval.get("session_date") or "") != session_date.isoformat():
            problems.append("session_date does not match the authorised session")
        if str(approval.get("portfolio_id") or "").strip() != str(
            scenario.get("portfolio_id") or ""
        ):
            problems.append("portfolio_id does not match the prepared Core book")
        if str(approval.get("instrument_id") or "").strip().upper() != str(
            scenario.get("instrument_id") or ""
        ).upper():
            problems.append("instrument_id does not match the prepared instrument")
        if str(approval.get("side") or "").strip().lower() != str(
            scenario.get("side") or ""
        ).lower():
            problems.append("side does not match the prepared order")
        if str(approval.get("order_type") or "").strip().lower() != str(
            scenario.get("order_type") or ""
        ).lower():
            problems.append("order_type does not match the prepared order")
        try:
            approved_quantity = float(str(approval.get("quantity")))
        except (TypeError, ValueError):
            approved_quantity = None
        try:
            expected_quantity = float(str(scenario.get("quantity")))
        except (TypeError, ValueError):
            expected_quantity = None
        if (
            approved_quantity is None
            or expected_quantity is None
            or abs(approved_quantity - expected_quantity) > 1e-9
        ):
            problems.append("quantity does not match the prepared order")
        raw_cap = approval.get("max_notional")
        try:
            cap = float(str(raw_cap)) if raw_cap is not None else None
        except (TypeError, ValueError):
            cap = None
        if cap is None or cap < float(scenario.get("estimated_notional") or 0):
            problems.append("max_notional is missing or below the preview notional")
        elif cap > SCENARIO_MAX_NOTIONAL:
            problems.append(
                f"max_notional exceeds the prepared INR {SCENARIO_MAX_NOTIONAL:,.2f} cap"
            )
        actions = approval.get("allowed_actions")
        action_text = [str(item).lower() for item in actions] if isinstance(actions, list) else []
        if "preview" not in action_text or "submit_one_order" not in action_text:
            problems.append("allowed_actions must include preview and submit_one_order")
        forbidden = {
            "transfer",
            "withdrawal",
            "deposit",
            "consolidation",
            "allocation",
            "archive",
        }
        if any(word in action for action in action_text for word in forbidden):
            problems.append("allowed_actions must not authorize cash movement or consolidation")
        if approval.get("core_book_retention_confirmed") is not True:
            problems.append("core_book_retention_confirmed is not true")
        if not str(approval.get("operator") or "").strip():
            problems.append("operator name is missing")
        if not str(approval.get("operator_role") or "").strip():
            problems.append("operator role is missing")
        if not str(approval.get("authorization_reference") or "").strip():
            problems.append("authorization reference is missing")
        raw_authorized = str(approval.get("authorized_at") or "").strip()
        try:
            datetime.fromisoformat(raw_authorized.replace("Z", "+00:00"))
        except ValueError:
            problems.append("authorized_at is not an ISO-8601 timestamp")
    valid = not problems
    _check(
        checks,
        check_id="operator.approval",
        label="Per-order operator approval",
        status="PASS" if valid else ("FAIL" if require_open else "WARN"),
        detail=(
            f"approval file {path} is valid for {expected}"
            if valid
            else "order preview/submit is blocked: " + "; ".join(problems)
        ),
        mandatory=require_open,
        evidence={
            "path": str(path),
            "provided": approval is not None,
            "valid": valid,
            "problems": problems,
            "approval": approval,
        },
    )
    return {
        "path": str(path),
        "provided": approval is not None,
        "valid": valid,
        "problems": problems,
        "approval": approval,
    }


def _check(
    checks: list[dict[str, Any]],
    *,
    check_id: str,
    label: str,
    status: str,
    detail: str,
    mandatory: bool = True,
    evidence: dict[str, Any] | None = None,
) -> None:
    checks.append(
        {
            "id": check_id,
            "label": label,
            "status": status,
            "mandatory": mandatory,
            "detail": detail,
            "evidence": evidence or {},
        }
    )


def _get(
    api: Api,
    checks: list[dict[str, Any]],
    *,
    check_id: str,
    label: str,
    path: str,
    mandatory: bool = True,
) -> Any | None:
    status, payload = api.get(path)
    if status != 200:
        _check(
            checks,
            check_id=check_id,
            label=label,
            status="FAIL",
            detail=f"GET {path} returned HTTP {status}",
            mandatory=mandatory,
            evidence={"path": path, "status": status, "payload": payload},
        )
        return None
    return payload


def _wallet_balance_map(wallets_payload: Any) -> dict[str, dict[str, Any]]:
    rows = wallets_payload.get("wallets", []) if isinstance(wallets_payload, dict) else []
    return {
        str(row.get("wallet_id") or ""): row
        for row in rows
        if isinstance(row, dict) and row.get("wallet_id")
    }


def _session_state(quotes: list[dict[str, Any]]) -> tuple[str, list[str]]:
    states: list[str] = []
    for quote in quotes:
        freshness = quote.get("freshness")
        nested = freshness.get("market_state") if isinstance(freshness, dict) else None
        state = str(nested or quote.get("market_state") or "").strip().lower()
        if state:
            states.append(state)
    if any(state in OPEN_STATES for state in states):
        return "open", sorted(set(states))
    if states:
        return "closed", sorted(set(states))
    return "unknown", []


def _instrument_check(
    api: Api,
    checks: list[dict[str, Any]],
    instrument_id: str,
) -> dict[str, Any]:
    symbol = instrument_id.split(":", 1)[-1]
    query = urllib.parse.urlencode({"query": symbol, "limit": 10})
    payload = _get(
        api,
        checks,
        check_id=f"instrument.{instrument_id}",
        label=f"Instrument available: {instrument_id}",
        path=f"/market/manual/instruments?{query}",
    )
    if payload is None:
        return {"instrument_id": instrument_id, "available": False}
    rows = payload.get("instruments", []) if isinstance(payload, dict) else []
    match = next(
        (
            row
            for row in rows
            if isinstance(row, dict) and str(row.get("instrument_id")) == instrument_id
        ),
        None,
    )
    if match is None:
        _check(
            checks,
            check_id=f"instrument.{instrument_id}",
            label=f"Instrument available: {instrument_id}",
            status="FAIL",
            detail=f"{instrument_id} is not returned by the manual instrument search",
            evidence={"returned": [row.get("instrument_id") for row in rows]},
        )
        return {"instrument_id": instrument_id, "available": False, "search": payload}
    _check(
        checks,
        check_id=f"instrument.{instrument_id}",
        label=f"Instrument available: {instrument_id}",
        status="PASS",
        detail=(
            f"{match.get('symbol')} on {match.get('exchange')} is available at "
            f"{match.get('price')} as of {match.get('as_of')}"
        ),
        evidence={"instrument": match},
    )
    return {
        "instrument_id": instrument_id,
        "available": True,
        "symbol": match.get("symbol"),
        "exchange": match.get("exchange"),
        "reference_price": match.get("price"),
        "as_of": match.get("as_of"),
    }


def _quote_check(
    api: Api,
    checks: list[dict[str, Any]],
    instrument_id: str,
    *,
    session: str,
) -> dict[str, Any]:
    encoded = urllib.parse.quote(instrument_id, safe=":")
    payload = _get(
        api,
        checks,
        check_id=f"quote.{instrument_id}",
        label=f"Quote and freshness: {instrument_id}",
        path=f"/market/data/quote/{encoded}",
    )
    if payload is None:
        return {"instrument_id": instrument_id, "available": False}
    quote = payload.get("quote") or {}
    selected = quote.get("selected") or {}
    freshness = payload.get("freshness") or {}
    state = str(freshness.get("market_state") or "").strip().lower()
    freshness_state = str(freshness.get("freshness") or "").strip().lower()
    usable = bool(quote.get("usable")) and bool(selected)
    currency = str(selected.get("currency") or "")
    reasons = list(freshness.get("reasons") or [])
    detail = (
        f"market_state={state or 'unknown'}, freshness={freshness_state or 'unknown'}, "
        f"price={selected.get('price')} {currency}, "
        f"observed_at={selected.get('observed_at')}, age={freshness.get('age_seconds')}s, "
        f"last_completed_session={freshness.get('last_completed_session')}"
    )
    if reasons:
        detail += f"; reasons: {'; '.join(str(reason) for reason in reasons)}"

    status = "PASS"
    if not usable:
        status = "FAIL"
    elif session == "open":
        if freshness_state not in FRESH_STATES:
            status = "FAIL"
            detail = f"market is open but quote is {freshness_state or 'unknown'}; " + detail
    elif freshness_state == "stale":
        status = "WARN"
    elif freshness_state == "closed_market":
        status = "PASS"

    _check(
        checks,
        check_id=f"quote.{instrument_id}",
        label=f"Quote and freshness: {instrument_id}",
        status=status,
        detail=detail,
        evidence={
            "quote": selected,
            "freshness": freshness,
            "currency": currency,
            "usable": usable,
        },
    )
    return {
        "instrument_id": instrument_id,
        "available": bool(selected),
        "price": selected.get("price"),
        "currency": currency,
        "observed_at": selected.get("observed_at"),
        "freshness": freshness_state,
        "market_state": state,
        "usable": usable,
        "age_seconds": freshness.get("age_seconds"),
        "last_completed_session": freshness.get("last_completed_session"),
        "reasons": reasons,
    }


def _scenario(
    portfolios: list[dict[str, Any]],
    instruments: list[dict[str, Any]],
    risk_policies: list[dict[str, Any]],
    *,
    execution: dict[str, Any] | None = None,
    wallet_summary: dict[str, Any] | None = None,
    fee_config: dict[str, Any] | None = None,
    session_date: str = "",
) -> dict[str, Any]:
    active = [
        row
        for row in portfolios
        if isinstance(row, dict) and str(row.get("status")) == "active"
    ]
    preferred = next(
        (
            row
            for row in active
            if str(row.get("portfolio_id")) == "pf_769a851683bb48ff494a"
        ),
        active[0] if active else None,
    )
    instrument = next(
        (
            row
            for row in instruments
            if row.get("available") and row.get("instrument_id") == "XNSE:RELIANCE"
        ),
        next((row for row in instruments if row.get("available")), None),
    )
    policy = next(
        (
            row
            for row in risk_policies
            if str(row.get("policy_id"))
            == str((preferred or {}).get("horizon") or "short_term")
        ),
        None,
    )
    quantity = 1
    price = None
    if instrument and instrument.get("reference_price") is not None:
        try:
            price = float(str(instrument["reference_price"]))
        except (TypeError, ValueError):
            price = None
    notional = round(price * quantity, 2) if price is not None else None
    envelope: dict[str, Any] = {"status": "NOT_CHECKED"}
    cash = 0.0
    if (
        preferred is not None
        and policy is not None
        and price is not None
        and notional is not None
    ):
        capital = float(preferred.get("initial_capital") or 0)
        max_position = float(policy.get("max_position_weight") or 0) * capital
        min_cash = float(policy.get("min_cash_fraction") or 0) * capital
        cash_row = preferred.get("cash")
        cash_value = cash_row.get("available") if isinstance(cash_row, dict) else None
        cash = float(str(cash_value or capital))
        fits = bool(
            capital > 0
            and notional <= max_position
            and cash - notional >= min_cash
        )
        envelope = {
            "status": "FITS_CURRENT_LIMITS" if fits else "OUTSIDE_CURRENT_LIMITS",
            "policy_id": policy.get("policy_id"),
            "capital": round(capital, 2),
            "max_position_value": round(max_position, 2),
            "min_cash_value": round(min_cash, 2),
            "cash_before": round(cash, 2),
            "notional": notional,
            "cash_after": round(cash - notional, 2),
            "note": (
                "Informational arithmetic only; the live NM-08 risk decision and the "
                "manual preview remain authoritative."
            ),
        }
    portfolio_id = str((preferred or {}).get("portfolio_id") or "")
    instrument_id = str((instrument or {}).get("instrument_id") or "")
    preview_id = "prev_" + hashlib.sha256(
        "|".join(
            [instrument_id, "buy", "market", "1.0000", "", "", portfolio_id]
        ).encode("utf-8")
    ).hexdigest()[:20]
    cash_before = round(float(cash), 2) if price is not None else None
    buy_fees = _fee_estimate(notional or 0.0, fee_config)
    cash_after = (
        round(cash_before - (notional + buy_fees["total"]), 2)
        if cash_before is not None and notional is not None
        else None
    )
    limit_price = (
        round(math.floor((price * 0.95) / 0.05) * 0.05, 2) if price is not None else None
    )
    limit_notional = (
        round(limit_price * quantity, 2) if limit_price is not None else None
    )
    limit_fees = _fee_estimate(limit_notional or 0.0, fee_config)
    counts = (execution or {}).get("counts") or {}
    summary = wallet_summary or {}
    orders_before = int(counts.get("orders") or 0)
    fills_before = int(counts.get("fills") or 0)
    transactions_before = int(summary.get("transactions") or 0)
    entries_before = int(summary.get("ledger_entries") or 0)
    required_statement = (
        "I authorize ONE simulated paper order only: BUY 1 XNSE:RELIANCE, market, "
        f"portfolio {portfolio_id} (Core short-term book), preview fingerprint "
        f"{preview_id}, maximum notional INR {SCENARIO_MAX_NOTIONAL:,.2f}, on the NSE "
        f"session of {session_date}. I confirm the Core book remains operator paper "
        "capital. Scope: preview, submit this one order, observe the fill, and cancel "
        "only the separately approved limit order. No real money, broker, wallet "
        "transfer, consolidation, or allocation is authorized."
    )
    return {
        "operator_approval_required": True,
        "approved": False,
        "portfolio_id": portfolio_id,
        "portfolio_name": (preferred or {}).get("name"),
        "instrument_id": instrument_id,
        "exchange": (instrument or {}).get("exchange"),
        "side": "buy",
        "quantity": quantity,
        "order_type": "market",
        "reference_price": price,
        "estimated_notional": notional,
        "max_notional": SCENARIO_MAX_NOTIONAL,
        "preview_id_expected": preview_id,
        "risk_envelope_precheck": envelope,
        "fee_estimate_at_reference": buy_fees,
        "expected_state": {
            "before": {
                "portfolio_cash": f"{cash_before:.2f}" if cash_before is not None else None,
                "portfolio_reserved": "0.00",
                "position_quantity": "0",
                "orders": orders_before,
                "fills": fills_before,
                "wallet_transactions": transactions_before,
                "ledger_entries": entries_before,
            },
            "after_filled_market_order": {
                "portfolio_cash": (
                    f"{cash_after:.2f} at the reference price before slippage"
                    if cash_after is not None
                    else None
                ),
                "position_quantity": "1.0000",
                "orders": orders_before + 1,
                "fills": fills_before + 1,
                "wallet_transactions": transactions_before + 2,
                "ledger_entries": entries_before + 4,
                "active_cash_reservations": 0,
            },
            "after_open_limit_order": {
                "orders": orders_before + 1,
                "fills": fills_before,
                "wallet_transactions": transactions_before,
                "ledger_entries": entries_before,
                "active_cash_reservations": 1,
                "note": "Only if the separately approved limit order remains open.",
            },
            "ledger_effect": (
                "two balanced transactions (gross + fees) and four entries: "
                "book wallet debit / clearing wallet credit for each"
            ),
            "portfolio_effect": (
                "one position at the actual fill price; cash debited by gross + fees; "
                "no realized P&L on a buy"
            ),
            "note": (
                "The preview and fill are authoritative; slippage and fee rounding "
                "change the exact debit. Do not exceed max_notional."
            ),
        },
        "duplicate_protection": {
            "preview_id": preview_id,
            "idempotency_key": preview_id,
            "rule": (
                "submit requires confirm=true and a preview_id equal to the "
                "recomputed fingerprint; replaying the same preview_id + "
                "idempotency_key returns the same order and never a second fill"
            ),
            "automated_evidence": (
                "test_repeating_the_confirmed_manual_order_replays_without_a_second_fill"
            ),
        },
        "cancellation": {
            "required_separately": True,
            "portfolio_id": portfolio_id,
            "instrument_id": instrument_id,
            "side": "buy",
            "quantity": quantity,
            "order_type": "limit",
            "limit_price": f"{limit_price:.2f}" if limit_price is not None else None,
            "limit_basis": "5% below the reference price, rounded down to the INR 0.05 tick",
            "estimated_notional": limit_notional,
            "fee_estimate": limit_fees,
            "expected_initial_status": "open",
            "expected_reservation": "notional + fees; record the exact reservation from submit",
            "cancel_route": "POST /market/execution/orders/{order_id}/cancel",
            "expected_after_cancel": {
                "order_status": "cancelled",
                "fills": 0,
                "active_cash_reservations": 0,
                "available_cash_restored": True,
            },
            "stop_if_filled": (
                "If the limit order fills before cancellation, record the fill "
                "honestly; do not describe it as a cancellation."
            ),
        },
        "operator_approval": {
            "required_statement": required_statement,
            "required_fields": [
                "approved=true",
                "operator",
                "authorized_at",
                "session_date",
                "preview_id",
                "max_notional",
                "allowed_actions",
                "authorization_reference",
            ],
        },
        "note": (
            "This is a proposed small acceptance scenario, not an order. Submit only "
            "after explicit operator approval and only if the live preview and risk "
            "decision accept it."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8035")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--token-env", default="NOVACONTROL_ADMIN_TOKEN")
    parser.add_argument("--token-file", type=Path, default=None)
    parser.add_argument(
        "--instrument",
        action="append",
        dest="instruments",
        default=None,
        help="instrument id to verify; repeatable (default: RELIANCE and AARTIIND)",
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument(
        "--session-date",
        default=None,
        help="exchange session date YYYY-MM-DD (default: today in IST)",
    )
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help=(
            "call the non-mutating /market/wallet/reconcile integrity check; it "
            "repairs nothing and writes no ledger row"
        ),
    )
    parser.add_argument(
        "--classification-evidence",
        type=Path,
        default=DEFAULT_CLASSIFICATION_EVIDENCE,
        help="read-only wallet classification JSON",
    )
    parser.add_argument(
        "--approval-file",
        type=Path,
        default=DEFAULT_APPROVAL_FILE,
        help="operator approval JSON for this exact scenario",
    )
    parser.add_argument(
        "--require-open",
        action="store_true",
        help="block unless NSE/BSE is actually open with fresh quotes",
    )
    parser.add_argument(
        "--skip-provider-probe",
        action="store_true",
        help="do not make the live Yahoo provider probe (health is then a warning)",
    )
    args = parser.parse_args(argv)
    try:
        session_date = _session_date(args.session_date)
    except ValueError as exc:
        print(f"invalid --session-date: {exc}", file=sys.stderr)
        return 2

    instruments = tuple(args.instruments or DEFAULT_INSTRUMENTS)
    generated_at = datetime.now(UTC)
    try:
        token = _load_token(args.env_file, args.token_env, args.token_file)
    except (OSError, ValueError) as exc:
        print(f"cannot load the API token: {exc}", file=sys.stderr)
        return 2
    api = Api(args.base_url, token, args.timeout)
    checks: list[dict[str, Any]] = []

    try:
        health = _get(
            api,
            checks,
            check_id="api.health",
            label="API health",
            path="/health",
        )
    except ApiUnavailable as exc:
        print(f"API unreachable: {exc}", file=sys.stderr)
        return 2
    if health is not None:
        ok = isinstance(health, dict) and str(health.get("status")) == "ok"
        _check(
            checks,
            check_id="api.health",
            label="API health",
            status="PASS" if ok else "FAIL",
            detail=f"status={health.get('status') if isinstance(health, dict) else health}",
            evidence=health if isinstance(health, dict) else {},
        )

    status = _get(
        api,
        checks,
        check_id="market.lifecycle",
        label="NovaMarket lifecycle",
        path="/market/status",
    )
    if status is not None:
        config = status.get("config") or {}
        ok = bool(
            str(status.get("lifecycle")) == "running"
            and status.get("enabled") is True
            and status.get("operational") is True
            and config.get("enabled") is True
        )
        _check(
            checks,
            check_id="market.lifecycle",
            label="NovaMarket lifecycle",
            status="PASS" if ok else "FAIL",
            detail=(
                f"lifecycle={status.get('lifecycle')}, enabled={status.get('enabled')}, "
                f"operational={status.get('operational')}, mode={config.get('mode')}"
            ),
            evidence={
                "lifecycle": status.get("lifecycle"),
                "enabled": status.get("enabled"),
                "operational": status.get("operational"),
                "mode": config.get("mode"),
            },
        )

    execution = _get(
        api,
        checks,
        check_id="execution.paper_only",
        label="Paper-only execution",
        path="/market/execution/status",
    )
    if execution is not None:
        ok = bool(
            execution.get("paper_only") is True
            and execution.get("live_trading") is False
            and execution.get("broker_connected") is False
            and execution.get("operational") is True
        )
        _check(
            checks,
            check_id="execution.paper_only",
            label="Paper-only execution",
            status="PASS" if ok else "FAIL",
            detail=(
                f"paper_only={execution.get('paper_only')}, "
                f"live_trading={execution.get('live_trading')}, "
                f"broker_connected={execution.get('broker_connected')}, "
                f"orders={((execution.get('counts') or {}).get('orders'))}"
            ),
            evidence={
                "paper_only": execution.get("paper_only"),
                "live_trading": execution.get("live_trading"),
                "broker_connected": execution.get("broker_connected"),
                "counts": execution.get("counts"),
            },
        )

    portfolios_payload = _get(
        api,
        checks,
        check_id="portfolio.mode",
        label="Portfolios are simulated",
        path="/market/portfolios",
    )
    portfolios: list[dict[str, Any]] = []
    if isinstance(portfolios_payload, dict):
        portfolios = [
            row for row in portfolios_payload.get("portfolios", []) if isinstance(row, dict)
        ]
    if portfolios_payload is not None:
        bad = [
            row.get("portfolio_id")
            for row in portfolios
            if row.get("is_simulated") is not True or row.get("executes_orders") is not False
        ]
        _check(
            checks,
            check_id="portfolio.mode",
            label="Portfolios are simulated",
            status="PASS" if not bad else "FAIL",
            detail=(
                f"{len(portfolios)} portfolio(s); all is_simulated=true and "
                "executes_orders=false"
                if not bad
                else f"non-simulated or order-executing portfolios: {bad}"
            ),
            evidence={"portfolios": len(portfolios), "non_simulated": bad},
        )

    data_status = _get(
        api,
        checks,
        check_id="market_data.store",
        label="Market-data store",
        path="/market/data/status",
    )
    if data_status is not None:
        store = data_status.get("store") or {}
        ok = bool(store.get("ok")) and bool(store.get("append_only", True))
        _check(
            checks,
            check_id="market_data.store",
            label="Market-data store",
            status="PASS" if ok else "FAIL",
            detail=(
                f"ok={store.get('ok')}, instruments={store.get('instruments')}, "
                f"observations={store.get('observations')}, bars={store.get('bars')}, "
                f"providers={store.get('providers')}"
            ),
            evidence=store,
        )

    provider_path = "/market/data/providers"
    if not args.skip_provider_probe:
        provider_path += "?probe=true"
    providers_payload = _get(
        api,
        checks,
        check_id="providers.health",
        label="Enabled provider health",
        path=provider_path,
    )
    if providers_payload is not None:
        providers = [
            row for row in providers_payload.get("providers", []) if isinstance(row, dict)
        ]
        enabled = [row for row in providers if row.get("enabled") is True]
        healthy = [
            row
            for row in enabled
            if (row.get("health") or {}).get("status") == "ok"
            and (row.get("health") or {}).get("available") is True
        ]
        if args.skip_provider_probe:
            provider_status = "WARN"
            detail = "provider health was not probed (--skip-provider-probe)"
        elif enabled and len(healthy) == len(enabled):
            provider_status = "PASS"
            detail = f"{len(healthy)}/{len(enabled)} enabled provider(s) healthy"
        else:
            provider_status = "FAIL"
            detail = (
                f"{len(healthy)}/{len(enabled)} enabled provider(s) healthy; "
                f"enabled={[row.get('provider') for row in enabled]}"
            )
        _check(
            checks,
            check_id="providers.health",
            label="Enabled provider health",
            status=provider_status,
            detail=detail,
            evidence={
                "providers": [
                    {
                        "provider": row.get("provider"),
                        "enabled": row.get("enabled"),
                        "health": row.get("health"),
                    }
                    for row in providers
                ]
            },
        )

    fees_payload = _get(
        api,
        checks,
        check_id="execution.fees",
        label="Paper fee schedule",
        path="/market/execution/fees",
        mandatory=False,
    )
    if fees_payload is not None:
        _check(
            checks,
            check_id="execution.fees",
            label="Paper fee schedule",
            status=(
                "PASS"
                if fees_payload.get("simulated") is True
                and isinstance(fees_payload.get("components_bps"), dict)
                else "WARN"
            ),
            detail=(
                f"simulated={fees_payload.get('simulated')}, "
                f"components={fees_payload.get('components_bps')}"
            ),
            mandatory=False,
            evidence=fees_payload,
        )

    wallets_payload = _get(
        api,
        checks,
        check_id="wallet.ledger",
        label="Wallet ledger reconciliation",
        path="/market/wallet/status",
    )
    if wallets_payload is not None:
        summary = wallets_payload.get("summary") or {}
        reconciliation = wallets_payload.get("last_reconciliation") or {}
        reconcile_error = ""
        if args.reconcile:
            try:
                reconcile_status, reconcile_payload = api.post(
                    "/market/wallet/reconcile"
                )
            except ApiUnavailable as exc:
                reconcile_status, reconcile_payload = 0, str(exc)
            if reconcile_status == 200 and isinstance(reconcile_payload, dict):
                reconciliation = reconcile_payload
            else:
                reconcile_error = (
                    "POST /market/wallet/reconcile returned "
                    f"{reconcile_status}: {reconcile_payload}"
                )
        summary_ok = bool(
            int(summary.get("ledger_paise") or 0) == 0
            and int(summary.get("ledger_entries") or 0) > 0
        )
        if reconciliation:
            ok = bool(
                reconciliation.get("ok") is True
                and str(reconciliation.get("ledger_sum")) == "0.00"
                and str(reconciliation.get("difference")) == "0.00"
                and summary_ok
            )
            status = "PASS" if ok else "FAIL"
            detail = (
                f"ok={reconciliation.get('ok')}, wallets={summary.get('wallets')}, "
                f"transactions={summary.get('transactions')}, "
                f"entries={summary.get('ledger_entries')}, "
                f"ledger_sum={reconciliation.get('ledger_sum')}, "
                f"difference={reconciliation.get('difference')}, "
                f"last_checked={reconciliation.get('checked_at')}"
            )
        else:
            status = "FAIL" if (args.require_open or reconcile_error) else "WARN"
            detail = (
                "no reconciliation has been recorded in this API process; "
                f"live ledger summary sum={summary.get('ledger_sum')}, "
                f"entries={summary.get('ledger_entries')}. Run with --reconcile "
                "for the non-mutating per-wallet integrity check."
            )
            if reconcile_error:
                detail += f"; {reconcile_error}"
        _check(
            checks,
            check_id="wallet.ledger",
            label="Wallet ledger reconciliation",
            status=status,
            mandatory=True,
            detail=detail,
            evidence={
                "summary": summary,
                "reconciliation": reconciliation,
                "reconcile_requested": args.reconcile,
                "reconcile_error": reconcile_error,
            },
        )

    wallets = _wallet_balance_map(wallets_payload)
    if portfolios and wallets:
        missing = [
            {
                "portfolio_id": row.get("portfolio_id"),
                "wallet_id": row.get("wallet_id"),
                "funding_wallet_id": row.get("funding_wallet_id"),
            }
            for row in portfolios
            if str(row.get("wallet_id")) not in wallets
            or str(row.get("funding_wallet_id")) not in wallets
        ]
        negative = [
            row.get("portfolio_id")
            for row in portfolios
            if str(row.get("wallet_id")) in wallets
            and float(
                ((wallets[str(row["wallet_id"])].get("balance") or {}).get("total")) or 0
            )
            < 0
        ]
        _check(
            checks,
            check_id="wallet.portfolio_links",
            label="Portfolio wallets resolve",
            status="PASS" if not missing and not negative else "FAIL",
            detail=(
                f"{len(portfolios)} portfolio(s) reference existing wallets with "
                "non-negative cash"
                if not missing and not negative
                else f"missing={missing}, negative={negative}"
            ),
            evidence={"missing": missing, "negative": negative},
        )

    risk_payload = _get(
        api,
        checks,
        check_id="risk.policies",
        label="Risk policies",
        path="/market/risk/status",
    )
    risk_policies: list[dict[str, Any]] = []
    if isinstance(risk_payload, dict):
        risk_policies = [
            row for row in risk_payload.get("policies", []) if isinstance(row, dict)
        ]
    if risk_payload is not None:
        policy_ids = {str(row.get("policy_id")) for row in risk_policies}
        ok = bool(risk_payload.get("initialised")) and {
            "short_term",
            "medium_term",
            "long_term",
        }.issubset(policy_ids)
        _check(
            checks,
            check_id="risk.policies",
            label="Risk policies",
            status="PASS" if ok else "FAIL",
            detail=(
                f"initialised={risk_payload.get('initialised')}, "
                f"policy_version={risk_payload.get('policy_version')}, "
                f"policies={sorted(policy_ids)}"
            ),
            evidence={
                "initialised": risk_payload.get("initialised"),
                "policy_version": risk_payload.get("policy_version"),
                "policies": sorted(policy_ids),
            },
        )

    overrides_payload = _get(
        api,
        checks,
        check_id="risk.overrides",
        label="No active risk overrides",
        path="/market/risk/overrides",
    )
    if overrides_payload is not None:
        overrides = overrides_payload.get("overrides") or []
        _check(
            checks,
            check_id="risk.overrides",
            label="No active risk overrides",
            status="PASS" if not overrides else "WARN",
            detail=f"{len(overrides)} override(s) recorded",
            mandatory=False,
            evidence={"overrides": overrides},
        )

    audit_payload = _get(
        api,
        checks,
        check_id="audit.status",
        label="Audit log",
        path="/audit",
    )
    if audit_payload is not None:
        ok = bool(
            audit_payload.get("degraded") is False
            and int(audit_payload.get("write_failures") or 0) == 0
            and int(audit_payload.get("records") or 0) > 0
        )
        _check(
            checks,
            check_id="audit.status",
            label="Audit log",
            status="PASS" if ok else "FAIL",
            detail=(
                f"records={audit_payload.get('records')}, "
                f"write_failures={audit_payload.get('write_failures')}, "
                f"degraded={audit_payload.get('degraded')}, "
                f"newest={audit_payload.get('newest')}"
            ),
            evidence=audit_payload,
        )

    instrument_rows = [
        _instrument_check(api, checks, instrument_id) for instrument_id in instruments
    ]
    quote_rows = [
        _quote_check(
            api,
            checks,
            instrument_id,
            session="unknown",
        )
        for instrument_id in instruments
    ]
    session, market_states = _session_state(quote_rows)

    if session == "open":
        _check(
            checks,
            check_id="session.state",
            label="NSE/BSE session",
            status="PASS",
            detail=f"market_state={market_states}",
            evidence={"market_state": market_states},
        )
    elif session == "closed":
        _check(
            checks,
            check_id="session.state",
            label="NSE/BSE session",
            status="FAIL" if args.require_open else "WARN",
            detail=(
                f"market_state={market_states}; manual paper orders need an open session"
            ),
            mandatory=args.require_open,
            evidence={"market_state": market_states},
        )
    else:
        _check(
            checks,
            check_id="session.state",
            label="NSE/BSE session",
            status="WARN",
            detail="no quote exposed a market_state",
            mandatory=False,
        )

    # The per-instrument freshness checks were evaluated with session="unknown";
    # re-evaluate them once the aggregate session is known so an open market with
    # a closed/stale quote fails rather than passing as an expected closure.
    for row in quote_rows:
        if not row.get("available"):
            continue
        freshness = str(row.get("freshness") or "")
        if session == "open" and freshness not in FRESH_STATES:
            checks = [
                check
                for check in checks
                if check["id"] != f"quote.{row['instrument_id']}"
            ]
            _check(
                checks,
                check_id=f"quote.{row['instrument_id']}",
                label=f"Quote and freshness: {row['instrument_id']}",
                status="FAIL",
                detail=(
                    f"market is open but quote freshness is {freshness}; "
                    f"observed_at={row.get('observed_at')}"
                ),
                evidence=row,
            )

    calendar = _calendar_check(checks, session_date, require_open=args.require_open)
    classification = _classification_checks(
        checks,
        args.classification_evidence,
        core_portfolio_id=CORE_PORTFOLIO_ID,
        accept_portfolio_id=ACCEPT_PORTFOLIO_ID,
    )
    scenario = _scenario(
        portfolios,
        instrument_rows,
        risk_policies,
        execution=execution,
        wallet_summary=(wallets_payload or {}).get("summary") or {},
        fee_config=fees_payload,
        session_date=session_date.isoformat(),
    )
    operator_approval = _operator_approval_check(
        checks,
        args.approval_file,
        scenario=scenario,
        session_date=session_date,
        require_open=args.require_open,
    )

    blocking = [
        check
        for check in checks
        if check["mandatory"] and check["status"] in {"FAIL", "BLOCKED"}
    ]
    if blocking:
        overall = "BLOCKED"
    elif session == "open":
        overall = "READY"
    else:
        overall = "READY_MARKET_CLOSED"

    if blocking:
        execution_readiness = "BLOCKED"
    elif not operator_approval["valid"]:
        execution_readiness = "BLOCKED_PENDING_OPERATOR_APPROVAL"
    elif session == "open":
        execution_readiness = "READY"
    else:
        execution_readiness = "READY_FOR_OPEN_SESSION"

    unapproved = classification.get("unapproved") or []
    core_decision = classification.get("core_decision") or {}
    required_approvals = [
        {
            "id": "order.preview_submit",
            "status": "SATISFIED" if operator_approval["valid"] else "REQUIRED",
            "blocks": "order preview and submission",
            "requirement": (
                "Signed operator approval matching preview_id "
                f"{scenario['preview_id_expected']}, session "
                f"{session_date.isoformat()}, max notional >= INR "
                f"{float(scenario.get('estimated_notional') or 0):.2f}, with operator "
                "name and authorization reference."
            ),
        },
        {
            "id": "wallet.core_book_retention",
            "status": (
                "SATISFIED" if core_decision.get("approved") is True else "REQUIRED"
            ),
            "blocks": "use of the Core book under the stated acceptance rule",
            "requirement": (
                f"Approve decision row book:{CORE_PORTFOLIO_ID} (RETAIN) with "
                "approver, date and authorization reference."
            ),
        },
        {
            "id": "wallet.classification_consolidation",
            "status": "SATISFIED" if not unapproved else "UNAPPROVED",
            "blocks": "wallet consolidation or any allocation (not this single order)",
            "requirement": (
                f"{len(unapproved)} wallet decision row(s) remain unapproved; every "
                "proposal stays applied=false until explicit authorisation."
            ),
        },
    ]

    report = {
        "generated_at": generated_at.isoformat(),
        "base_url": args.base_url,
        "require_open": args.require_open,
        "provider_probe": not args.skip_provider_probe,
        "overall": overall,
        "execution_readiness": execution_readiness,
        "market_state": session,
        "market_states": market_states,
        "session_date": session_date.isoformat(),
        "calendar": calendar,
        "classification": classification,
        "operator_approval": operator_approval,
        "required_operator_approvals": required_approvals,
        "blockers": [
            {"id": check["id"], "detail": check["detail"]} for check in blocking
        ],
        "checks": checks,
        "instruments": instrument_rows,
        "quotes": quote_rows,
        "scenario": scenario,
        "safety": {
            "read_only": True,
            "financial_mutations": 0,
            "http_methods": ["GET"]
            + (
                ["POST /market/wallet/reconcile (non-mutating integrity check)"]
                if args.reconcile
                else []
            ),
            "reconcile_requests": 1 if args.reconcile else 0,
            "orders_previewed": 0,
            "orders_submitted": 0,
            "ledger_rows_written": 0,
            "risk_policies_changed": 0,
        },
        "next_step": (
            "Calendar and readiness checks pass; obtain the signed operator approval, "
            "then run again with --require-open during the session before previewing "
            "the one approved order."
            if overall == "READY"
            else (
                (
                    f"{session_date.isoformat()} is a scheduled trading day, but the "
                    "market is currently closed. Wait for the continuous session, "
                    "obtain the signed operator approval, and run again with "
                    "--require-open before previewing an order."
                )
                if overall == "READY_MARKET_CLOSED"
                else "Resolve every blocker before any manual paper order is attempted."
            )
        ),
    }

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    counts: dict[str, int] = {}
    for check in checks:
        counts[check["status"]] = counts.get(check["status"], 0) + 1
    print(
        json.dumps(
            {
                "overall": overall,
                "execution_readiness": execution_readiness,
                "market_state": session,
                "market_states": market_states,
                "session_date": session_date.isoformat(),
                "calendar_state": calendar["state"],
                "operator_approval_valid": operator_approval["valid"],
                "counts": counts,
                "blocking": [check["id"] for check in blocking],
                "scenario": {
                    "portfolio_id": scenario["portfolio_id"],
                    "instrument_id": scenario["instrument_id"],
                    "side": scenario["side"],
                    "quantity": scenario["quantity"],
                    "order_type": scenario["order_type"],
                    "preview_id_expected": scenario["preview_id_expected"],
                    "max_notional": scenario["max_notional"],
                    "approved": scenario["approved"],
                },
            },
            indent=2,
        )
    )
    return 0 if overall in {"READY", "READY_MARKET_CLOSED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())

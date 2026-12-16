"""Deterministic premarket preparation verdicts.

The session orchestrator owns *when* preparation runs and the fail-closed
readiness evaluator owns *which prerequisite failed*.  This module only turns
those facts, plus the measured data-refresh and strategy-evaluation reports,
into the single operator-facing status the host and dashboard display.

It never refreshes data, creates a proposal, approves anything or mutates the
financial book.  A data problem is reported as ``WAITING_FOR_DATA``; a
structural problem (configuration, portfolio, strategy, risk, calendar) as
``BLOCKED``.  Warnings are never converted into a pass.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.autonomy.readiness import ReadinessReport


class PreparationVerdict(StrEnum):
    READY = "READY"
    READY_WITH_WARNINGS = "READY_WITH_WARNINGS"
    MARKET_CLOSED = "MARKET_CLOSED"
    WAITING_FOR_DATA = "WAITING_FOR_DATA"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"

    @property
    def allows_activation(self) -> bool:
        return self in (PreparationVerdict.READY, PreparationVerdict.READY_WITH_WARNINGS)


#: A failed prerequisite in one of these families is a data condition, not a
#: misconfiguration.  The distinction decides WAITING_FOR_DATA vs BLOCKED.
_DATA_PRECONDITIONS = frozenset(
    {
        "quote_timestamp",
        "quote_freshness",
        "nm08_max_data_age",
        "daily_bar_completeness",
        "provider_readiness",
    }
)

_MARKET_CLOSED_STATES = frozenset(
    {
        "NON_TRADING_DAY",
        "CLOSED",
        "EMERGENCY_CLOSED",
        "TEMPORARILY_HALTED",
    }
)
_CALENDAR_UNKNOWN_STATES = frozenset({"CALENDAR_UNAVAILABLE", "STATUS_UNKNOWN"})


def _reason_list(values: Any) -> list[str]:
    if not values:
        return []
    if isinstance(values, str):
        return [values] if values.strip() else []
    return [str(value).strip() for value in values if str(value).strip()]


def _readiness_dict(readiness: ReadinessReport | Mapping[str, Any] | None) -> dict[str, Any]:
    if readiness is None:
        return {}
    if isinstance(readiness, ReadinessReport):
        return readiness.to_dict()
    return dict(readiness)


def _data_related(name: str) -> bool:
    return str(name).rsplit(".", 1)[0] in _DATA_PRECONDITIONS


@dataclass(frozen=True, slots=True)
class PreparationReport:
    """One exchange's premarket preparation evidence."""

    exchange: str
    trading_date: str
    verdict: PreparationVerdict
    reasons: tuple[str, ...] = ()
    readiness: Mapping[str, Any] = field(default_factory=dict)
    refresh: Mapping[str, Any] = field(default_factory=dict)
    proposals: Mapping[str, Any] = field(default_factory=dict)
    market: Mapping[str, Any] = field(default_factory=dict)
    generated_at: str = ""
    retryable: bool = False
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "trading_date": self.trading_date,
            "verdict": self.verdict.value,
            "allows_activation": self.verdict.allows_activation,
            "reasons": list(self.reasons),
            "readiness": dict(self.readiness),
            "refresh": dict(self.refresh),
            "proposals": dict(self.proposals),
            "market": dict(self.market),
            "generated_at": self.generated_at,
            "retryable": self.retryable,
            "error": self.error,
            "automated": True,
            "operator_approval": False,
        }


def build_preparation_report(
    *,
    exchange: str,
    trading_date: str,
    market: Mapping[str, Any] | None,
    readiness: ReadinessReport | Mapping[str, Any] | None,
    refresh: Mapping[str, Any] | None = None,
    proposals: Mapping[str, Any] | None = None,
    generated_at: datetime | str = "",
    error: str = "",
) -> PreparationReport:
    """Return the single premarket verdict, with every unmet condition named.

    ``readiness`` must be the fail-closed C7 report produced at the PREMARKET
    stage.  The caller remains responsible for running it and for refusing
    activation when the returned verdict does not allow it.
    """

    market_body = dict(market or {})
    readiness_body = _readiness_dict(readiness)
    refresh_body = dict(refresh or {})
    proposals_body = dict(proposals or {})
    moment = generated_at.isoformat() if isinstance(generated_at, datetime) else str(generated_at)
    reasons: list[str] = []
    if error:
        reasons.append(error)

    state = str(market_body.get("state") or "").upper()
    calendar_verified = market_body.get("calendar_verified")
    if (
        not state
        or calendar_verified is not True
        or state in _CALENDAR_UNKNOWN_STATES
    ):
        return PreparationReport(
            exchange=exchange,
            trading_date=trading_date,
            verdict=PreparationVerdict.BLOCKED,
            reasons=tuple(
                reasons
                + [
                    "the exchange calendar is unavailable or unverified"
                    if state not in _CALENDAR_UNKNOWN_STATES
                    else "the exchange calendar is unavailable"
                ]
            ),
            readiness=readiness_body,
            refresh=refresh_body,
            proposals=proposals_body,
            market=market_body,
            generated_at=moment,
            retryable=False,
            error=error,
        )
    if state in _MARKET_CLOSED_STATES:
        reasons.append(f"the exchange is {state.replace('_', ' ').lower()}")
        return PreparationReport(
            exchange=exchange,
            trading_date=trading_date,
            verdict=PreparationVerdict.MARKET_CLOSED,
            reasons=tuple(reasons),
            readiness=readiness_body,
            refresh=refresh_body,
            proposals=proposals_body,
            market=market_body,
            generated_at=moment,
            retryable=False,
            error=error,
        )

    unmet = readiness_body.get("unmet") or ()
    blocking = _reason_list(readiness_body.get("blocking"))
    for item in (unmet if isinstance(unmet, (list, tuple)) else ()):
        if not isinstance(item, Mapping):
            continue
        name = str(item.get("precondition") or "").strip()
        reason = str(item.get("reason") or "").strip()
        if name:
            reasons.append(f"{name}: {reason}" if reason else name)
    if not reasons:
        reasons.extend(blocking)

    refresh_status = str(refresh_body.get("status") or "").lower()
    refresh_errors = _reason_list(refresh_body.get("errors"))
    refresh_requested = int(refresh_body.get("requested") or 0)
    refresh_available = int(refresh_body.get("available") or 0)
    refresh_fixtures = int(refresh_body.get("fixtures") or 0)
    refresh_unavailable = int(refresh_body.get("unavailable") or 0)
    refresh_skipped = int(refresh_body.get("skipped") or 0)
    if refresh_status in {"failed", "no_instruments", "backoff", "running"}:
        reasons.extend(
            refresh_errors
            or [
                "market-data refresh is still running"
                if refresh_status == "running"
                else "market-data refresh is waiting for its retry window"
                if refresh_status == "backoff"
                else f"market-data refresh {refresh_status}"
            ]
        )
    elif refresh_requested and refresh_available == 0 and refresh_fixtures < refresh_requested:
        reasons.append("no requested instrument has a source-timestamped observation")

    proposal_status = str(proposals_body.get("status") or "").lower()
    proposal_orders = int(proposals_body.get("orders_submitted") or 0)
    if proposal_orders:
        reasons.append(
            f"pre-market preparation attempted {proposal_orders} order submission(s); "
            "automation is not authorized to trade"
        )
    elif proposal_status == "blocked":
        reasons.append(
            str(proposals_body.get("reason") or "strategy preparation is blocked")
        )
    elif proposal_status == "failed":
        reasons.append("strategy preparation failed")

    if error or proposal_orders:
        verdict = PreparationVerdict.FAILED
    elif readiness is None:
        verdict = PreparationVerdict.BLOCKED
        reasons.append("pre-market readiness evidence was not produced")
    elif proposal_status == "blocked":
        verdict = PreparationVerdict.BLOCKED
    elif proposal_status == "failed":
        verdict = PreparationVerdict.FAILED
    elif not bool(readiness_body.get("ready")):
        names = [
            str(item.get("precondition") or "")
            for item in unmet
            if isinstance(item, Mapping)
        ] or blocking
        verdict = (
            PreparationVerdict.WAITING_FOR_DATA
            if names and all(_data_related(name) for name in names if name)
            else PreparationVerdict.BLOCKED
        )
    elif refresh_status in {
        "failed",
        "no_instruments",
        "backoff",
        "running",
    } or (
        refresh_requested
        and refresh_available == 0
        and refresh_fixtures < refresh_requested
    ):
        verdict = PreparationVerdict.WAITING_FOR_DATA
    else:
        counts = readiness_body.get("counts") or {}
        warning_count = int(counts.get("warn") or 0) if isinstance(counts, Mapping) else 0
        proposal_errors = proposals_body.get("errors") or ()
        if (
            warning_count
            or refresh_unavailable
            or refresh_skipped > refresh_fixtures
            or proposal_errors
        ):
            verdict = PreparationVerdict.READY_WITH_WARNINGS
        else:
            verdict = PreparationVerdict.READY

    if verdict is PreparationVerdict.READY_WITH_WARNINGS and not reasons:
        reasons.append("preparation completed with documented warnings")
    if not reasons and verdict is PreparationVerdict.READY:
        reasons.append("all mandatory pre-market prerequisites passed")
    return PreparationReport(
        exchange=exchange,
        trading_date=trading_date,
        verdict=verdict,
        reasons=tuple(dict.fromkeys(reasons)),
        readiness=readiness_body,
        refresh=refresh_body,
        proposals=proposals_body,
        market=market_body,
        generated_at=moment,
        retryable=verdict in (PreparationVerdict.WAITING_FOR_DATA, PreparationVerdict.FAILED),
        error=error,
    )


__all__ = [
    "PreparationReport",
    "PreparationVerdict",
    "build_preparation_report",
]

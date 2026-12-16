"""Label definitions and integrity checks for Phase 6 horizons.

Labels use split/bonus-adjusted official exchange closes:

* 1, 3 and 5 verified exchange sessions after the origin;
* the target date is the exact calendar session, never a row shift;
* ``up`` when return > +0.5%, ``down`` when return < -0.5%, and ``sideways``
  when the return is within [-0.5%, +0.5%] inclusive;
* a missing target bar leaves the label missing and the row is not scored.

A row shift across a holiday or a missing instrument bar would silently
compare different dates; this module records and checks the exact target
session instead.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
from numpy.typing import NDArray

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    CalendarCoverageError,
    CalendarError,
    is_session,
    shift_sessions,
)

CLASS_NAMES: tuple[str, ...] = ("up", "down", "sideways")
CLASS_INDEX: dict[str, int] = {"up": 0, "down": 1, "sideways": 2}
DEFAULT_THRESHOLD = 0.005


@dataclass(frozen=True, slots=True)
class LabelSpec:
    """Explicit target and threshold definition for one horizon."""

    horizon_sessions: int
    up_threshold: float = DEFAULT_THRESHOLD
    down_threshold: float = -DEFAULT_THRESHOLD
    price_convention: str = "split/bonus-adjusted official exchange close"

    def __post_init__(self) -> None:
        if self.horizon_sessions < 1:
            raise ValueError("horizon_sessions must be positive")
        if not math.isfinite(self.up_threshold) or not math.isfinite(self.down_threshold):
            raise ValueError("thresholds must be finite")
        if not 0.0 < self.up_threshold < 1.0:
            raise ValueError("up_threshold must be within (0, 1)")
        if not -1.0 < self.down_threshold < 0.0:
            raise ValueError("down_threshold must be within (-1, 0)")
        if not math.isclose(self.down_threshold, -self.up_threshold, abs_tol=1e-12):
            raise ValueError("thresholds must be symmetric around zero (+/- 0.5% by default)")

    def to_dict(self) -> dict[str, object]:
        return {
            "horizon_sessions": self.horizon_sessions,
            "up_threshold": self.up_threshold,
            "down_threshold": self.down_threshold,
            "price_convention": self.price_convention,
            "sideways_rule": (
                f"{self.down_threshold:+.6f} <= return <= {self.up_threshold:+.6f}"
            ),
            "target_rule": (
                "exact verified exchange session h sessions after the origin; "
                "missing target bar means missing label"
            ),
        }


def classify_return(value: float, threshold: float = DEFAULT_THRESHOLD) -> str:
    """Classify one future return; the +/- threshold edges are sideways."""
    if not math.isfinite(value):
        raise ValueError("future return must be finite")
    if not math.isfinite(threshold) or not 0.0 < threshold < 1.0:
        raise ValueError("threshold must be within (0, 1)")
    if value > threshold:
        return "up"
    if value < -threshold:
        return "down"
    return "sideways"


def label_codes(
    future_returns: NDArray[np.float64] | Sequence[float],
    threshold: float = DEFAULT_THRESHOLD,
) -> NDArray[np.int8]:
    """Integer class codes matching ``CLASS_NAMES``; -1 marks missing."""
    values = np.asarray(future_returns, dtype=np.float64)
    codes = np.full(values.shape, -1, dtype=np.int8)
    finite = np.isfinite(values)
    codes[finite & (values > threshold)] = 0
    codes[finite & (values < -threshold)] = 1
    codes[finite & (values >= -threshold) & (values <= threshold)] = 2
    return codes


def target_session(origin: date, horizon_sessions: int, exchange: str) -> date:
    """Exact verified target session ``horizon_sessions`` after ``origin``."""
    if horizon_sessions < 1:
        raise ValueError("horizon_sessions must be positive")
    if isinstance(origin, datetime) or not isinstance(origin, date):
        raise TypeError("origin must be datetime.date")
    return shift_sessions(origin, horizon_sessions, exchange)


@dataclass(frozen=True, slots=True)
class LabeledRow:
    """One labeled observation for audit and leakage tests."""

    instrument_id: str
    exchange: str
    origin_date: date
    target_date: date
    origin_close: float
    target_close: float
    horizon_sessions: int
    future_return: float
    label: str


def audit_labeled_rows(
    rows: Sequence[LabeledRow],
    spec: LabelSpec,
) -> dict[str, object]:
    """Validate target dates, returns and classes; never repair a bad label."""
    errors: list[dict[str, object]] = []
    for row in rows:
        try:
            expected_target = target_session(
                row.origin_date, spec.horizon_sessions, row.exchange
            )
        except CalendarError as exc:
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": f"calendar_error:{exc}",
                }
            )
            continue
        if row.horizon_sessions != spec.horizon_sessions:
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": "horizon_mismatch",
                }
            )
        if row.target_date != expected_target:
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": (
                        f"target_session_mismatch: got {row.target_date.isoformat()}, "
                        f"expected {expected_target.isoformat()}"
                    ),
                }
            )
        if row.target_date <= row.origin_date:
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": "target_not_after_origin",
                }
            )
        for role, day in (("origin", row.origin_date), ("target", row.target_date)):
            try:
                if not is_session(row.exchange, day):
                    errors.append(
                        {
                            "instrument_id": row.instrument_id,
                            "origin_date": row.origin_date.isoformat(),
                            "error": f"{role}_not_a_verified_session",
                        }
                    )
            except CalendarCoverageError:
                errors.append(
                    {
                        "instrument_id": row.instrument_id,
                        "origin_date": row.origin_date.isoformat(),
                        "error": f"{role}_outside_calendar_coverage",
                    }
                )
        if not (
            math.isfinite(row.origin_close)
            and math.isfinite(row.target_close)
            and row.origin_close > 0.0
            and row.target_close > 0.0
        ):
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": "non_positive_or_non_finite_price",
                }
            )
            continue
        expected_return = row.target_close / row.origin_close - 1.0
        if not math.isclose(expected_return, row.future_return, rel_tol=1e-9, abs_tol=1e-12):
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": "future_return_mismatch",
                }
            )
        expected_label = classify_return(
            expected_return,
            spec.up_threshold,
        )
        if row.label != expected_label:
            errors.append(
                {
                    "instrument_id": row.instrument_id,
                    "origin_date": row.origin_date.isoformat(),
                    "error": f"label_mismatch: got {row.label}, expected {expected_label}",
                }
            )
    counts = Counter(row.label for row in rows)
    return {
        "rows": len(rows),
        "horizon_sessions": spec.horizon_sessions,
        "thresholds": {
            "up_threshold": spec.up_threshold,
            "down_threshold": spec.down_threshold,
        },
        "errors": errors,
        "passed": not errors,
        "label_distribution": {
            name: int(counts.get(name, 0)) for name in CLASS_NAMES
        },
    }


__all__ = [
    "CLASS_INDEX",
    "CLASS_NAMES",
    "DEFAULT_THRESHOLD",
    "LabelSpec",
    "LabeledRow",
    "audit_labeled_rows",
    "classify_return",
    "label_codes",
    "target_session",
]

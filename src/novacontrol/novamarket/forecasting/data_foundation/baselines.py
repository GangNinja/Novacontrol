"""Deterministic rule baselines and NM-06 estimator adapters for Phase 6.

Definitions
-----------
* Majority: the most frequent training label (ties: up, down, sideways).
* Persistence: repeat the direction of the most recent realized
  ``horizon``-session return using the same +/-0.5% thresholds.
* SMA-20: up when the origin close is above the 20-session simple moving
  average, down when below, sideways on exact equality.
* NM-06: the existing ``forecasting.estimators.forecast`` predictive
  distribution.  Probabilistic estimators use their class probabilities;
  ``zero_return`` has no distribution, so its point forecast is classified with
  the policy's +/-0.5% threshold (zero -> sideways).
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence

from novacontrol.novamarket.forecasting.data_foundation.labels import (
    CLASS_NAMES,
    DEFAULT_THRESHOLD,
    classify_return,
)
from novacontrol.novamarket.forecasting.estimators import forecast
from novacontrol.novamarket.forecasting.models import ForecastPolicy


def majority_label(labels: Sequence[str]) -> str:
    """Most frequent label in the training slice; deterministic tie break."""
    if not labels:
        raise ValueError("majority_label needs at least one training label")
    counts = Counter(labels)
    if any(name not in CLASS_NAMES for name in counts):
        raise ValueError("majority_label only accepts up/down/sideways")
    return max(CLASS_NAMES, key=lambda name: (counts.get(name, 0), -CLASS_NAMES.index(name)))


def majority_predictions(train_labels: Sequence[str], count: int) -> list[str]:
    """Repeat the training majority for ``count`` evaluation rows."""
    if count < 0:
        raise ValueError("count must be non-negative")
    return [majority_label(train_labels)] * count


def persistence_label(
    closes: Sequence[float],
    horizon_sessions: int,
    threshold: float = DEFAULT_THRESHOLD,
) -> str:
    """Repeat the label of the most recent realized ``h``-session return."""
    if horizon_sessions < 1:
        raise ValueError("horizon_sessions must be positive")
    if len(closes) <= horizon_sessions:
        raise ValueError("not enough closes for the persistence baseline")
    previous = float(closes[-1 - horizon_sessions])
    current = float(closes[-1])
    if not (math.isfinite(previous) and math.isfinite(current)) or previous <= 0.0:
        raise ValueError("persistence baseline needs finite positive closes")
    return classify_return(current / previous - 1.0, threshold)


def sma20_label(closes: Sequence[float], window: int = 20) -> str:
    """Close above/below its 20-session SMA, sideways on exact equality."""
    if window < 1:
        raise ValueError("window must be positive")
    if len(closes) < window:
        raise ValueError("not enough closes for the SMA baseline")
    recent = [float(value) for value in closes[-window:]]
    if any(not math.isfinite(value) or value <= 0.0 for value in recent):
        raise ValueError("SMA baseline needs finite positive closes")
    average = sum(recent) / float(window)
    close = recent[-1]
    if close > average:
        return "up"
    if close < average:
        return "down"
    return "sideways"


def nm06_label(
    model_id: str,
    closes: Sequence[float],
    horizon_sessions: int,
    policy: ForecastPolicy | None = None,
) -> tuple[str, tuple[float, float, float] | None]:
    """Return the NM-06 class and class probabilities (or ``None``)."""
    active_policy = policy or ForecastPolicy()
    output = forecast(model_id, closes, horizon_sessions, active_policy)
    if output.p_up is not None and output.p_down is not None and output.p_sideways is not None:
        probabilities = (float(output.p_up), float(output.p_down), float(output.p_sideways))
        # Class order matches labels.CLASS_NAMES: up, down, sideways.
        best = max(range(3), key=lambda index: (probabilities[index], -index))
        return CLASS_NAMES[best], probabilities
    threshold = active_policy.directional_threshold_pct / 100.0
    return classify_return(float(output.predicted_return), threshold), None


__all__ = [
    "majority_label",
    "majority_predictions",
    "nm06_label",
    "persistence_label",
    "sma20_label",
]

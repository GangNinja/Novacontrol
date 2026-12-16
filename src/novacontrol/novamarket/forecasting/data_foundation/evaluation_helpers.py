"""Cluster-aware uncertainty, grouped results and the 90/90 implication.

The Phase 5 reconciled metrics module remains the single source of truth for
point metrics.  This module adds only resampling and reporting helpers so
same-day cross-sectional correlation and repeated instrument observations are
not treated as independent evidence.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from novacontrol.novamarket.forecasting.evaluation import (
    CLASSES,
    EvaluationResult,
)

_ACTUAL_CODES: dict[str, int] = {name: index for index, name in enumerate(CLASSES)}
_PREDICTED_CODES: dict[str, int] = {
    "up": 0,
    "down": 1,
    "sideways": 2,
    "abstain": 3,
}


def _metric_dict(actual: NDArray[np.int64], predicted: NDArray[np.int64]) -> dict[str, float]:
    """Vectorized metrics from actual (0..2) and predicted (0..3) codes."""
    matrix = np.bincount(actual * 4 + predicted, minlength=12).reshape(3, 4).astype(float)
    total = float(matrix.sum())
    if total <= 0.0:
        return {}
    correct = float(np.trace(matrix[:, :3]))
    abstentions = float(matrix[:, 3].sum())
    accuracy = correct / total
    coverage = (total - abstentions) / total
    recalls: list[float] = []
    precisions: list[float] = []
    f1s: list[float] = []
    metrics: dict[str, float] = {
        "accuracy": accuracy,
        "coverage": coverage,
        "abstention_rate": abstentions / total,
    }
    for index, name in enumerate(CLASSES):
        support = float(matrix[index, :].sum())
        predicted_count = float(matrix[:, index].sum())
        recall = float(matrix[index, index]) / support if support > 0.0 else 0.0
        precision = (
            float(matrix[index, index]) / predicted_count if predicted_count > 0.0 else 0.0
        )
        f1 = (
            2.0 * precision * recall / (precision + recall)
            if precision + recall > 0.0
            else 0.0
        )
        recalls.append(recall)
        precisions.append(precision)
        f1s.append(f1)
        metrics[f"recall_{name}"] = recall
        metrics[f"precision_{name}"] = precision
    metrics["balanced_accuracy"] = float(np.mean(recalls))
    metrics["macro_precision"] = float(np.mean(precisions))
    metrics["macro_f1"] = float(np.mean(f1s))
    tp = float(matrix[0, 0])
    tn = float(matrix[1, 1])
    fp = float(matrix[1, 0])
    fn = float(matrix[0, 1])
    directional_n = tp + tn + fp + fn
    metrics["directional_accuracy"] = (
        (tp + tn) / directional_n if directional_n > 0.0 else 0.0
    )
    metrics["directional_coverage"] = directional_n / total
    return metrics


def _encode(
    actual: Sequence[str],
    predicted: Sequence[str],
) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    if len(actual) != len(predicted):
        raise ValueError("actual and predicted must have the same length")
    if not actual:
        raise ValueError("cannot evaluate an empty population")
    try:
        actual_codes = np.asarray([_ACTUAL_CODES[value] for value in actual], dtype=np.int64)
        predicted_codes = np.asarray(
            [_PREDICTED_CODES[value] for value in predicted], dtype=np.int64
        )
    except KeyError as exc:
        raise ValueError(f"unknown label in evaluation population: {exc}") from exc
    return actual_codes, predicted_codes


def cluster_bootstrap_metrics(
    actual: Sequence[str],
    predicted: Sequence[str],
    clusters: Sequence[str | int],
    *,
    rounds: int = 300,
    seed: int = 20261215,
    confidence: float = 0.95,
) -> dict[str, dict[str, float]]:
    """Bootstrap whole clusters (dates or instruments), keeping all their rows."""
    actual_codes, predicted_codes = _encode(actual, predicted)
    if len(clusters) != len(actual_codes):
        raise ValueError("clusters must have the same length as the population")
    if rounds < 1:
        raise ValueError("rounds must be positive")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be within (0, 1)")
    cluster_values = np.asarray([str(value) for value in clusters], dtype=object)
    _unique, inverse = np.unique(cluster_values, return_inverse=True)
    group_count = int(inverse.max()) + 1
    point = _metric_dict(actual_codes, predicted_codes)
    names = list(point)
    samples: dict[str, list[float]] = {name: [] for name in names}
    generator = np.random.default_rng(seed)
    for _ in range(rounds):
        picked = generator.integers(0, group_count, size=group_count)
        multiplicities = np.bincount(picked, minlength=group_count).astype(np.int64)
        row_weights = multiplicities[inverse]
        matrix = np.zeros((3, 4), dtype=np.float64)
        np.add.at(matrix, (actual_codes, predicted_codes), row_weights.astype(np.float64))
        total = float(matrix.sum())
        if total <= 0.0:
            continue
        correct = float(np.trace(matrix[:, :3]))
        abstentions = float(matrix[:, 3].sum())
        values: dict[str, float] = {
            "accuracy": correct / total,
            "coverage": (total - abstentions) / total,
            "abstention_rate": abstentions / total,
        }
        recalls: list[float] = []
        precisions: list[float] = []
        f1s: list[float] = []
        for index, name in enumerate(CLASSES):
            support = float(matrix[index, :].sum())
            predicted_count = float(matrix[:, index].sum())
            recall = float(matrix[index, index]) / support if support > 0.0 else 0.0
            precision = (
                float(matrix[index, index]) / predicted_count
                if predicted_count > 0.0
                else 0.0
            )
            f1 = (
                2.0 * precision * recall / (precision + recall)
                if precision + recall > 0.0
                else 0.0
            )
            recalls.append(recall)
            precisions.append(precision)
            f1s.append(f1)
            values[f"recall_{name}"] = recall
            values[f"precision_{name}"] = precision
        values["balanced_accuracy"] = float(np.mean(recalls))
        values["macro_precision"] = float(np.mean(precisions))
        values["macro_f1"] = float(np.mean(f1s))
        tp = float(matrix[0, 0])
        tn = float(matrix[1, 1])
        fp = float(matrix[1, 0])
        fn = float(matrix[0, 1])
        directional_n = tp + tn + fp + fn
        values["directional_accuracy"] = (
            (tp + tn) / directional_n if directional_n > 0.0 else 0.0
        )
        values["directional_coverage"] = directional_n / total
        for name in names:
            samples[name].append(values[name])
    alpha = (1.0 - confidence) / 2.0 * 100.0
    result: dict[str, dict[str, float]] = {}
    for name in names:
        draws = samples[name]
        if not draws:
            continue
        result[name] = {
            "value": round(point[name], 6),
            "bootstrap_mean": round(float(np.mean(draws)), 6),
            "low": round(float(np.percentile(draws, alpha)), 6),
            "high": round(float(np.percentile(draws, 100.0 - alpha)), 6),
        }
    return result


def summarize_group_accuracy(
    actual: Sequence[str],
    predicted: Sequence[str],
    groups: Sequence[str],
    *,
    min_samples: int = 5,
) -> dict[str, float | int]:
    """Distribution of per-date or per-instrument accuracy (abstain = error)."""
    actual_codes, predicted_codes = _encode(actual, predicted)
    if len(groups) != len(actual_codes):
        raise ValueError("groups must have the same length as the population")
    grouped: dict[str, list[int]] = {}
    for index, group in enumerate(groups):
        grouped.setdefault(str(group), []).append(index)
    accuracies: list[float] = []
    directional_accuracies: list[float] = []
    for indices in grouped.values():
        if len(indices) < min_samples:
            continue
        y = actual_codes[indices]
        p = predicted_codes[indices]
        if np.any(p == 3):
            covered = p != 3
            if not np.any(covered):
                accuracies.append(0.0)
            else:
                accuracies.append(float(np.mean(y[covered] == p[covered]) * np.mean(covered)))
        else:
            accuracies.append(float(np.mean(y == p)))
        directional = np.isin(y, [0, 1]) & np.isin(p, [0, 1])
        if np.any(directional):
            directional_accuracies.append(float(np.mean(y[directional] == p[directional])))
    if not accuracies:
        return {
            "groups_total": len(grouped),
            "groups_evaluated": 0,
            "mean_accuracy": 0.0,
            "median_accuracy": 0.0,
            "p10_accuracy": 0.0,
            "p90_accuracy": 0.0,
            "min_accuracy": 0.0,
            "max_accuracy": 0.0,
            "mean_directional_accuracy": 0.0,
            "groups_with_directional": 0,
            "min_samples_per_group": min_samples,
        }
    return {
        "groups_total": len(grouped),
        "groups_evaluated": len(accuracies),
        "mean_accuracy": round(float(np.mean(accuracies)), 6),
        "median_accuracy": round(float(np.median(accuracies)), 6),
        "p10_accuracy": round(float(np.percentile(accuracies, 10)), 6),
        "p90_accuracy": round(float(np.percentile(accuracies, 90)), 6),
        "min_accuracy": round(float(np.min(accuracies)), 6),
        "max_accuracy": round(float(np.max(accuracies)), 6),
        "mean_directional_accuracy": (
            round(float(np.mean(directional_accuracies)), 6)
            if directional_accuracies
            else 0.0
        ),
        "groups_with_directional": len(directional_accuracies),
        "min_samples_per_group": min_samples,
    }


def ninety_ninety_summary(result: EvaluationResult) -> dict[str, object]:
    """Document the 90/90 precision/recall requirement and coverage effects."""
    per_class = result.per_class
    min_precision = min(value.precision for value in per_class.values())
    min_recall = min(value.recall for value in per_class.values())
    all_precision = all(value.precision >= 0.90 for value in per_class.values())
    all_recall = all(value.recall >= 0.90 for value in per_class.values())
    covered = result.samples - result.abstentions
    covered_accuracy = result.correct / covered if covered else None
    return {
        "samples": result.samples,
        "correct": result.correct,
        "abstentions": result.abstentions,
        "coverage": round(result.coverage, 6),
        "accuracy": round(result.accuracy, 6),
        "covered_accuracy": None if covered_accuracy is None else round(covered_accuracy, 6),
        "minimum_class_precision": round(min_precision, 6),
        "minimum_class_recall": round(min_recall, 6),
        "all_class_precision_at_least_90": all_precision,
        "all_class_recall_at_least_90": all_recall,
        "meets_strict_90_90": all_precision and all_recall,
        "meets_research_70_accuracy": result.accuracy >= 0.70,
        "accuracy_floor_if_all_class_recall_at_least_90": 0.90,
        "implication": (
            "Recall(c)=C[c,c]/support(c) counts abstentions as errors. Overall "
            "accuracy=sum_c(support(c)/N)*Recall(c), a support-weighted average of "
            "class recalls. Hence every class recall >= 0.90 implies accuracy >= 0.90 "
            "on the full evaluated population. With abstentions, covered accuracy can "
            "exceed full-population accuracy; both must be reported, and coverage of "
            "1.0 is needed to claim the target without an abstention penalty."
        ),
        "mathematical_check": (
            math.isclose(result.accuracy, result.micro_recall, abs_tol=1e-12)
            and result.samples
            == sum(
                result.confusion[name][pred]
                for name in CLASSES
                for pred in result.confusion[name]
            )
        ),
    }


__all__ = [
    "cluster_bootstrap_metrics",
    "ninety_ninety_summary",
    "summarize_group_accuracy",
]

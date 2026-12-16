"""Strict three-class forecast evaluation with explicit abstention handling.

This module exists because a directional metric and a three-class confusion
matrix must never be mixed silently. Every number below is a pure function of
the same evaluation rows.

Definitions
-----------
Evaluation population
    Every sample in the scored slice. A sample is never dropped because the
    model abstained.
Labels
    Actual: ``up``, ``down``, ``sideways``. Predicted: the same three plus
    ``abstain``.
Confusion matrix ``C[actual][predicted]``
    A 3 x 4 count matrix. ``sum(C) == N`` always.
Accuracy
    ``trace(C[up/down/sideways][up/down/sideways]) / N``. An abstention is
    incorrect and stays in the denominator.
Coverage
    ``(N - abstentions) / N``.
Recall(c)
    ``C[c][c] / sum_p C[c][p]``. Abstentions stay in the denominator and count
    as errors.
Precision(c)
    ``C[c][c] / sum_a C[a][c]``. Only actual, non-abstained predictions of
    ``c`` enter the denominator.
Micro precision / recall
    ``correct / (N - abstentions)`` and ``correct / N`` respectively, so the
    difference between them is exactly the abstention cost.
Directional population
    Rows where the actual label is ``up`` or ``down`` *and* the prediction is
    ``up`` or ``down``. ``TP`` (actual up / predicted up), ``TN`` (down/down),
    ``FP`` (down/up) and ``FN`` (up/down) are defined only inside this
    population; ``TP + TN + FP + FN == directional.n``. A sideways outcome
    predicted up or down is a three-class error, not a directional FP or FN.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

CLASSES: tuple[str, ...] = ("up", "down", "sideways")
ABSTAIN = "abstain"
PREDICTIONS: tuple[str, ...] = CLASSES + (ABSTAIN,)


@dataclass(frozen=True, slots=True)
class ClassMetrics:
    precision: float
    recall: float
    f1: float
    support: int
    predicted: int

    def to_dict(self) -> dict[str, float | int]:
        return {
            "precision": round(self.precision, 6),
            "recall": round(self.recall, 6),
            "f1": round(self.f1, 6),
            "support": self.support,
            "predicted": self.predicted,
        }


@dataclass(frozen=True, slots=True)
class DirectionalMetrics:
    n: int
    tp: int
    tn: int
    fp: int
    fn: int
    accuracy: float | None
    precision: float | None
    recall: float | None
    specificity: float | None
    coverage: float

    def to_dict(self) -> dict[str, float | int | None]:
        return {
            "n": self.n,
            "tp": self.tp,
            "tn": self.tn,
            "fp": self.fp,
            "fn": self.fn,
            "accuracy": None if self.accuracy is None else round(self.accuracy, 6),
            "precision": None if self.precision is None else round(self.precision, 6),
            "recall": None if self.recall is None else round(self.recall, 6),
            "specificity": None if self.specificity is None else round(self.specificity, 6),
            "coverage": round(self.coverage, 6),
        }


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    samples: int
    correct: int
    abstentions: int
    coverage: float
    accuracy: float
    balanced_accuracy: float
    confusion: dict[str, dict[str, int]]
    per_class: dict[str, ClassMetrics]
    macro_precision: float
    macro_recall: float
    macro_f1: float
    weighted_precision: float
    weighted_recall: float
    weighted_f1: float
    micro_precision: float
    micro_recall: float
    micro_f1: float
    directional: DirectionalMetrics
    brier: float | None
    log_loss: float | None
    ece: float | None
    mean_confidence: float | None
    reliability: tuple[dict[str, float | int], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "samples": self.samples,
            "correct": self.correct,
            "abstentions": self.abstentions,
            "coverage": round(self.coverage, 6),
            "accuracy": round(self.accuracy, 6),
            "balanced_accuracy": round(self.balanced_accuracy, 6),
            "confusion": self.confusion,
            "per_class": {name: value.to_dict() for name, value in self.per_class.items()},
            "macro_precision": round(self.macro_precision, 6),
            "macro_recall": round(self.macro_recall, 6),
            "macro_f1": round(self.macro_f1, 6),
            "weighted_precision": round(self.weighted_precision, 6),
            "weighted_recall": round(self.weighted_recall, 6),
            "weighted_f1": round(self.weighted_f1, 6),
            "micro_precision": round(self.micro_precision, 6),
            "micro_recall": round(self.micro_recall, 6),
            "micro_f1": round(self.micro_f1, 6),
            "directional": self.directional.to_dict(),
            "brier": None if self.brier is None else round(self.brier, 6),
            "log_loss": None if self.log_loss is None else round(self.log_loss, 6),
            "ece": None if self.ece is None else round(self.ece, 6),
            "mean_confidence": (
                None if self.mean_confidence is None else round(self.mean_confidence, 6)
            ),
            "reliability": list(self.reliability),
        }


def _harmonic(precision: float, recall: float) -> float:
    if precision + recall <= 0.0:
        return 0.0
    return 2.0 * precision * recall / (precision + recall)


def _safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate_predictions(
    actual: Sequence[str],
    predicted: Sequence[str],
    *,
    probabilities: NDArray[np.float64] | None = None,
    dates: Sequence[str] | None = None,
    bins: int = 10,
) -> EvaluationResult:
    """Score one prediction vector without dropping abstentions.

    ``probabilities``, when given, must be an ``(N, 3)`` array in class order
    (up, down, sideways) and is used for Brier, log loss and calibration.
    """
    actual = list(actual)
    predicted = list(predicted)
    if len(actual) != len(predicted):
        raise ValueError("actual and predicted must have the same length")
    if not actual:
        raise ValueError("cannot evaluate an empty population")
    if any(value not in CLASSES for value in actual):
        raise ValueError(f"actual labels must be one of {CLASSES}")
    if any(value not in PREDICTIONS for value in predicted):
        raise ValueError(f"predicted labels must be one of {PREDICTIONS}")
    if dates is not None and len(dates) != len(actual):
        raise ValueError("dates must have the same length as the population")

    if probabilities is not None:
        matrix_values = np.asarray(probabilities, dtype=float)
        if matrix_values.shape != (len(actual), len(CLASSES)):
            raise ValueError("probabilities must have shape (N, 3)")
        if not np.all(np.isfinite(matrix_values)):
            raise ValueError("probabilities contain a non-finite value")
        if np.any(matrix_values < -1e-9):
            raise ValueError("probabilities contain a negative value")
        row_sums = matrix_values.sum(axis=1)
        if not np.allclose(row_sums, 1.0, atol=1e-5):
            raise ValueError("probabilities must sum to 1 for every row")
    else:
        matrix_values = None

    index = {name: position for position, name in enumerate(CLASSES)}
    matrix = np.zeros((len(CLASSES), len(PREDICTIONS)), dtype=np.int64)
    for actual_label, predicted_label in zip(actual, predicted):
        matrix[index[actual_label], PREDICTIONS.index(predicted_label)] += 1

    samples = len(actual)
    correct = int(sum(matrix[i, i] for i in range(len(CLASSES))))
    abstentions = int(matrix[:, PREDICTIONS.index(ABSTAIN)].sum())
    covered = samples - abstentions
    coverage = covered / samples
    accuracy = correct / samples

    per_class: dict[str, ClassMetrics] = {}
    for name in CLASSES:
        row = index[name]
        column = PREDICTIONS.index(name)
        support = int(matrix[row, :].sum())
        predicted_count = int(matrix[:, column].sum())
        recall = _safe_div(int(matrix[row, column]), support)
        precision = _safe_div(int(matrix[row, column]), predicted_count)
        per_class[name] = ClassMetrics(
            precision=precision,
            recall=recall,
            f1=_harmonic(precision, recall),
            support=support,
            predicted=predicted_count,
        )

    macro_precision = float(np.mean([value.precision for value in per_class.values()]))
    macro_recall = float(np.mean([value.recall for value in per_class.values()]))
    macro_f1 = float(np.mean([value.f1 for value in per_class.values()]))
    support_total = sum(value.support for value in per_class.values())
    weighted_precision = _safe_div(
        sum(value.precision * value.support for value in per_class.values()), support_total
    )
    weighted_recall = _safe_div(
        sum(value.recall * value.support for value in per_class.values()), support_total
    )
    weighted_f1 = _safe_div(
        sum(value.f1 * value.support for value in per_class.values()), support_total
    )
    micro_precision = _safe_div(correct, covered)
    micro_recall = accuracy
    micro_f1 = _harmonic(micro_precision, micro_recall)

    up, down = index["up"], index["down"]
    up_pred, down_pred = PREDICTIONS.index("up"), PREDICTIONS.index("down")
    tp = int(matrix[up, up_pred])
    tn = int(matrix[down, down_pred])
    fp = int(matrix[down, up_pred])
    fn = int(matrix[up, down_pred])
    directional_n = tp + tn + fp + fn
    directional = DirectionalMetrics(
        n=directional_n,
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        accuracy=_safe_div(tp + tn, directional_n) if directional_n else None,
        precision=_safe_div(tp, tp + fp) if tp + fp else None,
        recall=_safe_div(tp, tp + fn) if tp + fn else None,
        specificity=_safe_div(tn, tn + fp) if tn + fp else None,
        coverage=directional_n / samples,
    )

    brier = None
    log_loss = None
    ece = None
    mean_confidence = None
    reliability: tuple[dict[str, float | int], ...] = ()
    if matrix_values is not None:
        actual_positions = np.array([index[value] for value in actual])
        one_hot = np.zeros_like(matrix_values)
        one_hot[np.arange(samples), actual_positions] = 1.0
        brier = float(np.mean(np.sum((matrix_values - one_hot) ** 2, axis=1)))
        chosen = matrix_values[np.arange(samples), actual_positions]
        log_loss = float(-np.mean(np.log(np.clip(chosen, 1e-12, 1.0))))

        confidence = matrix_values.max(axis=1)
        correct_vector = np.array([1.0 if a == p else 0.0 for a, p in zip(actual, predicted)])
        mean_confidence = float(np.mean(confidence))
        edges = np.linspace(0.0, 1.0, bins + 1)
        buckets: list[dict[str, float | int]] = []
        ece = 0.0
        for bucket in range(bins):
            low, high = edges[bucket], edges[bucket + 1]
            if bucket == bins - 1:
                mask = (confidence >= low) & (confidence <= high)
            else:
                mask = (confidence >= low) & (confidence < high)
            count = int(mask.sum())
            if not count:
                continue
            bucket_accuracy = float(correct_vector[mask].mean())
            bucket_confidence = float(confidence[mask].mean())
            ece += (count / samples) * abs(bucket_accuracy - bucket_confidence)
            buckets.append(
                {
                    "low": round(float(low), 4),
                    "high": round(float(high), 4),
                    "count": count,
                    "accuracy": round(bucket_accuracy, 6),
                    "confidence": round(bucket_confidence, 6),
                }
            )
        reliability = tuple(buckets)

    confusion = {
        actual_name: {
            predicted_name: int(matrix[index[actual_name], PREDICTIONS.index(predicted_name)])
            for predicted_name in PREDICTIONS
        }
        for actual_name in CLASSES
    }
    return EvaluationResult(
        samples=samples,
        correct=correct,
        abstentions=abstentions,
        coverage=coverage,
        accuracy=accuracy,
        balanced_accuracy=macro_recall,
        confusion=confusion,
        per_class=per_class,
        macro_precision=macro_precision,
        macro_recall=macro_recall,
        macro_f1=macro_f1,
        weighted_precision=weighted_precision,
        weighted_recall=weighted_recall,
        weighted_f1=weighted_f1,
        micro_precision=micro_precision,
        micro_recall=micro_recall,
        micro_f1=micro_f1,
        directional=directional,
        brier=brier,
        log_loss=log_loss,
        ece=ece,
        mean_confidence=mean_confidence,
        reliability=reliability,
    )


def consistency_checks(result: EvaluationResult) -> dict[str, bool | int | float]:
    """Reconstruct the headline numbers from the stored matrix."""
    matrix = np.zeros((len(CLASSES), len(PREDICTIONS)), dtype=np.int64)
    for actual_index, actual_name in enumerate(CLASSES):
        for predicted_index, predicted_name in enumerate(PREDICTIONS):
            matrix[actual_index, predicted_index] = result.confusion[actual_name][predicted_name]
    total = int(matrix.sum())
    reconstructed_accuracy = (
        float(sum(matrix[i, i] for i in range(len(CLASSES))) / total) if total else 0.0
    )
    abstentions = int(matrix[:, PREDICTIONS.index(ABSTAIN)].sum())
    directional_n = (
        int(matrix[0, 0])
        + int(matrix[1, 1])
        + int(matrix[1, 0])
        + int(matrix[0, 1])
    )
    return {
        "matrix_total": total,
        "matrix_total_equals_samples": total == result.samples,
        "accuracy_reconstructed": round(reconstructed_accuracy, 12),
        "accuracy_matches": math.isclose(
            reconstructed_accuracy, result.accuracy, rel_tol=0.0, abs_tol=1e-12
        ),
        "abstentions_match": abstentions == result.abstentions,
        "directional_n_matches": directional_n == result.directional.n,
        "tp_tn_fp_fn_sum": (
            result.directional.tp
            + result.directional.tn
            + result.directional.fp
            + result.directional.fn
        ),
        "coverage_matches": math.isclose(
            (result.samples - abstentions) / result.samples,
            result.coverage,
            rel_tol=0.0,
            abs_tol=1e-12,
        ),
    }


def _statistics(
    actual: list[str], predicted: list[str], indices: NDArray[np.int64]
) -> dict[str, float]:
    actual_subset = [actual[i] for i in indices]
    predicted_subset = [predicted[i] for i in indices]
    result = evaluate_predictions(actual_subset, predicted_subset)
    values = {
        "accuracy": result.accuracy,
        "balanced_accuracy": result.balanced_accuracy,
        "macro_f1": result.macro_f1,
        "directional_accuracy": (
            result.directional.accuracy if result.directional.accuracy is not None else 0.0
        ),
        "directional_coverage": result.directional.coverage,
    }
    for name in CLASSES:
        values[f"recall_{name}"] = result.per_class[name].recall
        values[f"precision_{name}"] = result.per_class[name].precision
    return values


def date_block_bootstrap(
    actual: Sequence[str],
    predicted: Sequence[str],
    dates: Sequence[str],
    *,
    rounds: int = 300,
    seed: int = 11,
    confidence: float = 0.95,
) -> dict[str, dict[str, float]]:
    """Resample whole dates, never individual rows.

    Same-date instruments are correlated; resampling rows would understate the
    uncertainty. Every round draws dates with replacement and keeps all rows of
    a drawn date together.
    """
    actual_list = list(actual)
    predicted_list = list(predicted)
    date_list = list(dates)
    if not (len(actual_list) == len(predicted_list) == len(date_list)):
        raise ValueError("actual, predicted and dates must have the same length")
    grouped: dict[str, list[int]] = {}
    for row, day in enumerate(date_list):
        grouped.setdefault(day, []).append(row)
    keys = list(grouped)
    if not keys:
        return {}
    rng = np.random.default_rng(seed)
    samples: dict[str, list[float]] = {}
    for _ in range(rounds):
        picked = rng.choice(len(keys), size=len(keys), replace=True)
        indices = np.array([row for key in picked for row in grouped[keys[int(key)]]])
        values = _statistics(actual_list, predicted_list, indices)
        for name, value in values.items():
            samples.setdefault(name, []).append(value)
    low = (1.0 - confidence) / 2.0 * 100.0
    high = (1.0 + confidence) / 2.0 * 100.0
    return {
        name: {
            "low": round(float(np.percentile(values, low)), 6),
            "high": round(float(np.percentile(values, high)), 6),
            "mean": round(float(np.mean(values)), 6),
        }
        for name, values in samples.items()
    }


def tune_class_weights(
    probabilities: NDArray[np.float64],
    actual: Sequence[str],
    *,
    candidates: Sequence[tuple[float, float, float]] | None = None,
) -> tuple[tuple[float, float, float], float]:
    """Pick class multipliers that maximise macro F1 on the given slice.

    The slice must be validation data. The holdout is never used here.
    """
    actual_list = list(actual)
    values = np.asarray(probabilities, dtype=float)
    if values.shape != (len(actual_list), len(CLASSES)):
        raise ValueError("probabilities must have shape (N, 3)")
    if candidates is None:
        grid = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)
        candidates = [(up, down, side) for up in grid for down in grid for side in grid]
    best = ((1.0, 1.0, 1.0), -1.0)
    for weights in candidates:
        adjusted = values * np.asarray(weights, dtype=float)
        predictions = [CLASSES[int(i)] for i in adjusted.argmax(axis=1)]
        result = evaluate_predictions(actual_list, predictions)
        if result.macro_f1 > best[1]:
            best = (weights, result.macro_f1)
    return best


__all__ = [
    "ABSTAIN",
    "CLASSES",
    "PREDICTIONS",
    "ClassMetrics",
    "DirectionalMetrics",
    "EvaluationResult",
    "consistency_checks",
    "date_block_bootstrap",
    "evaluate_predictions",
    "tune_class_weights",
]

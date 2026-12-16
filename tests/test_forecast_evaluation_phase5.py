"""Metric-consistency tests for the Phase 5 forecasting evaluation.

These tests pin the definitions in
``novacontrol.novamarket.forecasting.evaluation``. They fail if a confusion
matrix stops reconciling with accuracy, if an abstention is dropped from the
population, or if TP/TN/FP/FN stop sharing one directional population.
"""

from __future__ import annotations

import numpy as np
import pytest

from novacontrol.novamarket.forecasting.evaluation import (
    ABSTAIN,
    CLASSES,
    consistency_checks,
    date_block_bootstrap,
    evaluate_predictions,
    tune_class_weights,
)


def test_known_matrix_reconciles_exactly():
    actual = ["up"] * 10 + ["down"] * 10 + ["sideways"] * 10
    predicted = (
        ["up"] * 8 + ["down"] * 1 + ["sideways"] * 0 + [ABSTAIN] * 1
        + ["up"] * 1 + ["down"] * 7 + ["sideways"] * 1 + [ABSTAIN] * 1
        + ["up"] * 0 + ["down"] * 1 + ["sideways"] * 6 + [ABSTAIN] * 3
    )
    result = evaluate_predictions(actual, predicted)

    assert result.samples == 30
    assert result.correct == 21
    assert result.abstentions == 5
    assert result.coverage == pytest.approx(25 / 30)
    assert result.accuracy == pytest.approx(21 / 30)
    assert result.micro_precision == pytest.approx(21 / 25)
    assert result.micro_recall == pytest.approx(21 / 30)

    assert result.per_class["up"].precision == pytest.approx(8 / 9)
    assert result.per_class["up"].recall == pytest.approx(8 / 10)
    assert result.per_class["down"].precision == pytest.approx(7 / 9)
    assert result.per_class["down"].recall == pytest.approx(7 / 10)
    assert result.per_class["sideways"].precision == pytest.approx(6 / 7)
    assert result.per_class["sideways"].recall == pytest.approx(6 / 10)

    assert result.directional.n == 17
    assert result.directional.tp == 8
    assert result.directional.tn == 7
    assert result.directional.fp == 1
    assert result.directional.fn == 1
    assert result.directional.accuracy == pytest.approx(15 / 17)
    assert result.directional.tp + result.directional.tn + result.directional.fp + result.directional.fn == 17

    checks = consistency_checks(result)
    assert checks["matrix_total"] == 30
    assert checks["matrix_total_equals_samples"] is True
    assert checks["accuracy_matches"] is True
    assert checks["abstentions_match"] is True
    assert checks["directional_n_matches"] is True
    assert checks["tp_tn_fp_fn_sum"] == 17
    assert checks["coverage_matches"] is True


def test_abstention_is_an_error_and_stays_in_the_population():
    result = evaluate_predictions(["up"] * 10, [ABSTAIN] * 10)
    assert result.accuracy == 0.0
    assert result.coverage == 0.0
    assert result.abstentions == 10
    assert result.per_class["up"].recall == 0.0
    assert result.per_class["up"].precision == 0.0
    assert result.directional.n == 0
    assert result.directional.accuracy is None


def test_sideways_is_not_a_directional_false_positive():
    actual = ["sideways", "sideways", "up", "down"]
    predicted = ["up", "down", "up", "down"]
    result = evaluate_predictions(actual, predicted)
    assert result.directional.tp == 1
    assert result.directional.tn == 1
    assert result.directional.fp == 0
    assert result.directional.fn == 0
    assert result.directional.n == 2
    assert result.directional.coverage == pytest.approx(0.5)


def test_probability_metrics_are_exact_for_perfect_certainty():
    actual = ["up", "down", "sideways"]
    predicted = list(actual)
    probabilities = np.eye(3)
    result = evaluate_predictions(actual, predicted, probabilities=probabilities)
    assert result.accuracy == 1.0
    assert result.brier == pytest.approx(0.0)
    assert result.log_loss == pytest.approx(0.0)
    assert result.ece == pytest.approx(0.0)
    assert result.mean_confidence == pytest.approx(1.0)
    assert sum(bucket["count"] for bucket in result.reliability) == 3


def test_probabilities_must_be_normalised():
    with pytest.raises(ValueError):
        evaluate_predictions(
            ["up"], ["up"], probabilities=np.array([[0.5, 0.2, 0.2]])
        )


def test_random_population_invariants_hold():
    generator = np.random.default_rng(20261214)
    count = 500
    actual = generator.choice(CLASSES, size=count, p=[0.4, 0.35, 0.25]).tolist()
    predicted = generator.choice(
        CLASSES + (ABSTAIN,), size=count, p=[0.3, 0.3, 0.3, 0.1]
    ).tolist()
    raw = generator.dirichlet([1.0, 1.0, 1.0], size=count)
    result = evaluate_predictions(actual, predicted, probabilities=raw)

    matrix = result.confusion
    total = sum(matrix[a][p] for a in CLASSES for p in CLASSES + (ABSTAIN,))
    assert total == result.samples == count
    assert result.correct == sum(matrix[a][a] for a in CLASSES)
    assert result.accuracy == pytest.approx(result.correct / count)
    assert result.abstentions == sum(matrix[a][ABSTAIN] for a in CLASSES)
    assert result.coverage == pytest.approx((count - result.abstentions) / count)

    for name in CLASSES:
        support = sum(matrix[name][p] for p in CLASSES + (ABSTAIN,))
        predicted_count = sum(matrix[a][name] for a in CLASSES)
        assert result.per_class[name].support == support
        assert result.per_class[name].predicted == predicted_count
        assert 0.0 <= result.per_class[name].recall <= 1.0
        assert 0.0 <= result.per_class[name].precision <= 1.0

    direction = result.directional
    assert direction.n == direction.tp + direction.tn + direction.fp + direction.fn
    assert direction.n == result.samples * direction.coverage
    checks = consistency_checks(result)
    assert all(
        value is True
        for key, value in checks.items()
        if isinstance(value, bool)
    )


def test_date_block_bootstrap_groups_whole_dates():
    actual = ["up", "down", "up", "down", "up", "down"]
    predicted = ["up", "down", "down", "down", "up", "up"]
    dates = ["2026-01-01", "2026-01-01", "2026-01-02", "2026-01-02", "2026-01-03", "2026-01-03"]
    intervals = date_block_bootstrap(actual, predicted, dates, rounds=60, seed=3)
    assert "accuracy" in intervals
    assert "macro_f1" in intervals
    assert "recall_sideways" in intervals
    for interval in intervals.values():
        assert 0.0 <= interval["low"] <= 1.0
        assert 0.0 <= interval["high"] <= 1.0
        assert interval["low"] <= interval["high"]


def test_class_weight_tuning_returns_a_valid_multiplier():
    probabilities = np.array(
        [
            [0.6, 0.3, 0.1],
            [0.6, 0.3, 0.1],
            [0.1, 0.6, 0.3],
            [0.1, 0.6, 0.3],
            [0.2, 0.2, 0.6],
            [0.2, 0.2, 0.6],
        ]
    )
    actual = ["up", "down", "up", "down", "sideways", "up"]
    weights, score = tune_class_weights(
        probabilities,
        actual,
        candidates=[(1.0, 1.0, 1.0), (2.0, 2.0, 4.0)],
    )
    assert len(weights) == 3
    assert all(value > 0 for value in weights)
    assert 0.0 <= score <= 1.0

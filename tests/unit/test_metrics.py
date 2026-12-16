"""Unit tests for metric computations and direction normalization."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from releasegate.core.errors import ComputationError
from releasegate.core.loader import load_dataset
from releasegate.core.metrics import (
    accuracy_score,
    binary_confusion_counts,
    compute_delta,
    compute_overall_metrics,
    f1_score,
    is_higher_better,
    mae_score,
    make_metric_fn,
    paired_correctness_counts,
    precision_score,
    recall_score,
    rmse_score,
    roc_auc_score,
)
from releasegate.core.schema import load_policy_from_yaml


def test_direction_normalization_higher_and_lower_better() -> None:
    """Negative delta always means regression regardless of metric direction."""
    assert is_higher_better("f1") is True
    assert is_higher_better("rmse") is False
    assert is_higher_better("mae") is False

    # Higher-better: candidate 0.85 < baseline 0.90 -> -0.05
    assert compute_delta(0.90, 0.85, higher_is_better=True) == pytest.approx(-0.05)
    # Lower-better: candidate error 2.5 > baseline error 2.0 -> -0.5
    assert compute_delta(2.0, 2.5, higher_is_better=False) == pytest.approx(-0.5)
    # Lower-better: candidate error 1.5 < baseline error 2.0 -> +0.5
    assert compute_delta(2.0, 1.5, higher_is_better=False) == pytest.approx(0.5)


def test_classification_metrics_exact_hand_calculated() -> None:
    """Accuracy, precision, recall, F1, and confusion counts match hand calculations."""
    # TP=2, FP=1, FN=1, TN=2 -> acc=4/6, prec=2/3, rec=2/3, f1=2/3
    y_true = np.array([1, 1, 1, 0, 0, 0])
    y_pred = np.array([1, 1, 0, 1, 0, 0])

    assert accuracy_score(y_true, y_pred) == pytest.approx(4 / 6)
    assert precision_score(y_true, y_pred) == pytest.approx(2 / 3)
    assert recall_score(y_true, y_pred) == pytest.approx(2 / 3)
    assert f1_score(y_true, y_pred) == pytest.approx(2 / 3)
    assert binary_confusion_counts(y_true, y_pred) == {"tp": 2, "fp": 1, "tn": 2, "fn": 1}


def test_classification_string_positive_label_and_zero_division() -> None:
    """Non-numeric positive labels and zero-prediction edge cases work cleanly."""
    y_true = np.array(["fraud", "legit", "fraud", "legit"])
    y_pred = np.array(["legit", "legit", "legit", "legit"])

    assert precision_score(y_true, y_pred, positive_label="fraud") == 0.0
    assert recall_score(y_true, y_pred, positive_label="fraud") == 0.0
    assert f1_score(y_true, y_pred, positive_label="fraud") == 0.0


def test_macro_averaging_multiclass() -> None:
    """Macro precision/recall/F1 averages unweighted per-class scores."""
    y_true = np.array(["a", "a", "b", "b", "c", "c"])
    y_pred = np.array(["a", "a", "b", "c", "c", "a"])
    # Class a: tp=2, fp=1, fn=0 -> P=2/3, R=1.0, F1=4/5
    # Class b: tp=1, fp=0, fn=1 -> P=1.0, R=0.5, F1=2/3
    # Class c: tp=1, fp=1, fn=1 -> P=0.5, R=0.5, F1=0.5
    assert precision_score(y_true, y_pred, average="macro") == pytest.approx(
        (2 / 3 + 1.0 + 0.5) / 3
    )
    assert recall_score(y_true, y_pred, average="macro") == pytest.approx((1.0 + 0.5 + 0.5) / 3)
    assert f1_score(y_true, y_pred, average="macro") == pytest.approx((0.8 + 2 / 3 + 0.5) / 3)


def test_roc_auc_exact_and_ties_and_single_class_error() -> None:
    """ROC AUC handles perfect separation, tied scores, and rejects single-class arrays."""
    y_true = np.array([0, 0, 1, 1])
    assert roc_auc_score(y_true, np.array([0.1, 0.2, 0.8, 0.9])) == pytest.approx(1.0)
    assert roc_auc_score(y_true, np.array([0.9, 0.8, 0.2, 0.1])) == pytest.approx(0.0)
    # All ties -> AUC = 0.5
    assert roc_auc_score(y_true, np.array([0.5, 0.5, 0.5, 0.5])) == pytest.approx(0.5)
    # Partial tie: y=[0, 1, 0, 1], s=[0.2, 0.5, 0.5, 0.9] -> ranks=[1, 2.5, 2.5, 4]
    # pos rank sum = 6.5 -> (6.5 - 3) / 4 = 0.875
    assert roc_auc_score(np.array([0, 1, 0, 1]), np.array([0.2, 0.5, 0.5, 0.9])) == pytest.approx(
        0.875
    )

    with pytest.raises(ComputationError, match="only one class"):
        roc_auc_score(np.array([1, 1, 1]), np.array([0.2, 0.5, 0.8]))


def test_regression_metrics_rmse_and_mae() -> None:
    """RMSE and MAE match hand-calculated values."""
    y_true = np.array([1.0, 2.0, 3.0, 4.0])
    y_pred = np.array([1.0, 4.0, 3.0, 2.0])  # errors: 0, -2, 0, +2 -> MSE=2, MAE=1
    assert rmse_score(y_true, y_pred) == pytest.approx(np.sqrt(2.0))
    assert mae_score(y_true, y_pred) == pytest.approx(1.0)


def test_empty_and_mismatched_arrays_raise_computation_error() -> None:
    """Empty or mismatched arrays fail with ComputationError."""
    with pytest.raises(ComputationError, match="empty"):
        accuracy_score(np.array([]), np.array([]))
    with pytest.raises(ComputationError, match="mismatch"):
        mae_score(np.array([1.0, 2.0]), np.array([1.0]))


def test_paired_correctness_counts_and_make_metric_fn() -> None:
    """McNemar discordant counts (b, c) and factory function behave correctly."""
    y = np.array([1, 0, 1, 0, 1])
    b_pred = np.array([1, 0, 0, 1, 1])  # ok: T, T, F, F, T
    c_pred = np.array([0, 0, 1, 1, 1])  # ok: F, T, T, F, T
    b, c = paired_correctness_counts(y, b_pred, c_pred)
    assert (b, c) == (1, 1)

    for m in ("accuracy", "precision", "recall", "f1", "auc", "rmse", "mae"):
        fn = make_metric_fn(m)  # type: ignore[arg-type]
        val = fn(
            np.array([0, 1, 0, 1]),
            np.array([0.1, 0.9, 0.2, 0.8] if m in {"auc", "rmse", "mae"} else [0, 1, 0, 1]),
        )
        assert isinstance(val, float)


def test_compute_overall_metrics_modes() -> None:
    """Overall metrics compute binary, AUC, multiclass, regression, and no-label summaries."""
    df = pd.DataFrame(
        {
            "region": ["NA", "EU"] * 5,
            "label": [1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
            "baseline_pred": [1, 0, 1, 0, 0, 0, 1, 0, 1, 0],
            "candidate_pred": [1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
            "baseline_score": [0.9, 0.1, 0.8, 0.2, 0.4, 0.2, 0.7, 0.1, 0.9, 0.2],
            "candidate_score": [0.95, 0.05, 0.9, 0.1, 0.8, 0.1, 0.85, 0.1, 0.95, 0.1],
        }
    )

    pol_f1 = load_policy_from_yaml(
        "data:\n  min_rows: 10\nmetric: f1\n"
        "rules:\n  - id: r\n    type: overall_delta\n    min_delta: -0.1\n"
    )
    res_f1 = compute_overall_metrics(load_dataset(df, pol_f1), pol_f1)
    assert res_f1.candidate == pytest.approx(1.0)
    assert res_f1.delta is not None and res_f1.delta > 0
    assert res_f1.disagreement_rate == pytest.approx(0.1)
    assert res_f1.confusion_counts is not None

    pol_auc = load_policy_from_yaml(
        "data:\n  min_rows: 10\nmetric: auc\n"
        "rules:\n  - id: r\n    type: overall_delta\n    min_delta: -0.1\n"
    )
    res_auc = compute_overall_metrics(load_dataset(df, pol_auc), pol_auc)
    assert res_auc.candidate == pytest.approx(1.0)

    # No-label mode
    pol_nolabel = load_policy_from_yaml(
        "data:\n  min_rows: 10\nrules:\n  - id: r\n    type: disagreement_rate\n    max_rate: 0.5\n"
    )
    res_nolabel = compute_overall_metrics(
        load_dataset(df.drop(columns=["label"]), pol_nolabel), pol_nolabel
    )
    assert res_nolabel.baseline is None
    assert res_nolabel.delta is None
    assert res_nolabel.disagreement_rate == pytest.approx(0.1)

    # Multiclass mode
    pol_mc = load_policy_from_yaml(
        "data:\n  task: multiclass_classification\n  min_rows: 6\n"
        "metric: f1\naverage: macro\n"
        "rules:\n  - id: r\n    type: overall_delta\n    min_delta: -0.1\n"
    )
    df_mc = pd.DataFrame(
        {
            "region": ["NA", "EU"] * 3,
            "label": ["a", "b", "c", "a", "b", "c"],
            "baseline_pred": ["a", "b", "a", "a", "b", "c"],
            "candidate_pred": ["a", "b", "c", "a", "b", "c"],
        }
    )
    res_mc = compute_overall_metrics(load_dataset(df_mc, pol_mc), pol_mc)
    assert res_mc.candidate == pytest.approx(1.0)
    assert res_mc.confusion_counts == {"baseline_correct": 5, "candidate_correct": 6, "total": 6}

"""Metric implementations and direction normalization for ReleaseGate.

All metrics operate purely on NumPy arrays (no scikit-learn dependency) so
``core/`` remains fully Pyodide-compatible.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.stats import rankdata  # type: ignore[import-untyped]

from releasegate.core.errors import ComputationError
from releasegate.core.schema import AverageType, Dataset, MetricType, Policy

MetricFn = Callable[[NDArray[Any], NDArray[Any]], float]

# True -> higher value is better; False -> lower value is better.
METRIC_DIRECTIONS: dict[MetricType, bool] = {
    "accuracy": True,
    "precision": True,
    "recall": True,
    "f1": True,
    "auc": True,
    "rmse": False,
    "mae": False,
}


@dataclass(frozen=True)
class OverallMetricComparison:
    """Overall paired metric comparison prior to confidence-interval estimation."""

    metric: MetricType
    baseline: float | None
    candidate: float | None
    delta: float | None
    higher_is_better: bool
    n: int
    confusion_counts: dict[str, int] | None
    disagreement_rate: float


def is_higher_better(metric: MetricType) -> bool:
    """Return ``True`` if higher values of ``metric`` indicate better performance."""
    return METRIC_DIRECTIONS[metric]


def compute_delta(baseline: float, candidate: float, *, higher_is_better: bool) -> float:
    """Compute direction-normalized delta where negative always means regression.

    Args:
        baseline: Baseline model metric value.
        candidate: Candidate model metric value.
        higher_is_better: Whether larger metric values are better.

    Returns:
        ``candidate - baseline`` when ``higher_is_better`` is True, else
        ``baseline - candidate``.
    """
    if higher_is_better:
        return float(candidate - baseline)
    return float(baseline - candidate)


def _require_non_empty(y_true: NDArray[Any], y_pred: NDArray[Any]) -> None:
    if y_true.size == 0:
        raise ComputationError("Cannot compute metric on an empty array.")
    if y_true.shape[0] != y_pred.shape[0]:
        raise ComputationError(
            f"Array length mismatch: y_true has {y_true.shape[0]} rows, "
            f"predictions have {y_pred.shape[0]} rows."
        )


def accuracy_score(y_true: NDArray[Any], y_pred: NDArray[Any]) -> float:
    """Compute classification accuracy."""
    _require_non_empty(y_true, y_pred)
    return float(np.mean(y_true == y_pred))


def _binary_prf_counts(
    y_true: NDArray[Any], y_pred: NDArray[Any], positive_label: Any
) -> tuple[int, int, int]:
    yt = y_true == positive_label
    yp = y_pred == positive_label
    tp = int(np.sum(yt & yp))
    fp = int(np.sum((~yt) & yp))
    fn = int(np.sum(yt & (~yp)))
    return tp, fp, fn


def _safe_div(num: float, denom: float) -> float:
    return float(num / denom) if denom > 0 else 0.0


def precision_score(
    y_true: NDArray[Any],
    y_pred: NDArray[Any],
    *,
    average: AverageType = "binary",
    positive_label: int | str | bool = 1,
) -> float:
    """Compute binary or macro-averaged precision with ``zero_division=0.0``."""
    _require_non_empty(y_true, y_pred)
    if average == "binary":
        tp, fp, _ = _binary_prf_counts(y_true, y_pred, positive_label)
        return _safe_div(tp, tp + fp)

    classes = np.unique(np.concatenate([y_true, y_pred]))
    per_class = []
    for cls in classes:
        tp, fp, _ = _binary_prf_counts(y_true, y_pred, cls)
        per_class.append(_safe_div(tp, tp + fp))
    return float(np.mean(per_class))


def recall_score(
    y_true: NDArray[Any],
    y_pred: NDArray[Any],
    *,
    average: AverageType = "binary",
    positive_label: int | str | bool = 1,
) -> float:
    """Compute binary or macro-averaged recall with ``zero_division=0.0``."""
    _require_non_empty(y_true, y_pred)
    if average == "binary":
        tp, _, fn = _binary_prf_counts(y_true, y_pred, positive_label)
        return _safe_div(tp, tp + fn)

    classes = np.unique(np.concatenate([y_true, y_pred]))
    per_class = []
    for cls in classes:
        tp, _, fn = _binary_prf_counts(y_true, y_pred, cls)
        per_class.append(_safe_div(tp, tp + fn))
    return float(np.mean(per_class))


def f1_score(
    y_true: NDArray[Any],
    y_pred: NDArray[Any],
    *,
    average: AverageType = "binary",
    positive_label: int | str | bool = 1,
) -> float:
    """Compute binary or macro-averaged F1 score with ``zero_division=0.0``."""
    _require_non_empty(y_true, y_pred)
    if average == "binary":
        tp, fp, fn = _binary_prf_counts(y_true, y_pred, positive_label)
        return _safe_div(2.0 * tp, 2.0 * tp + fp + fn)

    classes = np.unique(np.concatenate([y_true, y_pred]))
    per_class = []
    for cls in classes:
        tp, fp, fn = _binary_prf_counts(y_true, y_pred, cls)
        per_class.append(_safe_div(2.0 * tp, 2.0 * tp + fp + fn))
    return float(np.mean(per_class))


def roc_auc_score(
    y_true: NDArray[Any],
    y_score: NDArray[Any],
    *,
    positive_label: int | str | bool = 1,
) -> float:
    """Compute ROC AUC via Mann-Whitney U / average-rank equivalence.

    Handles tied scores using average ranks, matching scikit-learn's
    ``roc_auc_score``. Raises :class:`ComputationError` if only one class is
    present in ``y_true``.
    """
    _require_non_empty(y_true, y_score)
    pos_mask = y_true == positive_label
    n_pos = int(np.sum(pos_mask))
    n_neg = int(y_true.shape[0] - n_pos)
    if n_pos == 0 or n_neg == 0:
        raise ComputationError(
            "ROC AUC is undefined when only one class is present in labels.",
            hint="Use a slice or dataset containing both positive and negative labels.",
        )
    scores = np.asarray(y_score, dtype=np.float64)
    ranks = np.asarray(rankdata(scores, method="average"), dtype=np.float64)
    pos_rank_sum = float(np.sum(ranks[pos_mask]))
    auc = (pos_rank_sum - (n_pos * (n_pos + 1)) / 2.0) / (n_pos * n_neg)
    return float(auc)


def rmse_score(y_true: NDArray[Any], y_pred: NDArray[Any]) -> float:
    """Compute Root Mean Squared Error (lower is better)."""
    _require_non_empty(y_true, y_pred)
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def mae_score(y_true: NDArray[Any], y_pred: NDArray[Any]) -> float:
    """Compute Mean Absolute Error (lower is better)."""
    _require_non_empty(y_true, y_pred)
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    return float(np.mean(np.abs(yt - yp)))


def make_metric_fn(
    metric: MetricType,
    *,
    average: AverageType = "binary",
    positive_label: int | str | bool = 1,
) -> MetricFn:
    """Return a vectorized callable ``(y_true, y_pred_or_score) -> float``."""
    if metric == "accuracy":
        return accuracy_score
    if metric == "precision":
        return lambda yt, yp: precision_score(
            yt, yp, average=average, positive_label=positive_label
        )
    if metric == "recall":
        return lambda yt, yp: recall_score(yt, yp, average=average, positive_label=positive_label)
    if metric == "f1":
        return lambda yt, yp: f1_score(yt, yp, average=average, positive_label=positive_label)
    if metric == "auc":
        return lambda yt, ys: roc_auc_score(yt, ys, positive_label=positive_label)
    if metric == "rmse":
        return rmse_score
    if metric == "mae":
        return mae_score
    raise ComputationError(f"Unsupported metric '{metric}'.")  # pragma: no cover


def binary_confusion_counts(
    y_true: NDArray[Any],
    y_pred: NDArray[Any],
    *,
    positive_label: int | str | bool = 1,
) -> dict[str, int]:
    """Compute binary confusion matrix counts ``{tp, fp, tn, fn}``."""
    _require_non_empty(y_true, y_pred)
    yt = y_true == positive_label
    yp = y_pred == positive_label
    return {
        "tp": int(np.sum(yt & yp)),
        "fp": int(np.sum((~yt) & yp)),
        "tn": int(np.sum((~yt) & (~yp))),
        "fn": int(np.sum(yt & (~yp))),
    }


def paired_correctness_counts(
    y_true: NDArray[Any],
    base_pred: NDArray[Any],
    cand_pred: NDArray[Any],
) -> tuple[int, int]:
    """Return McNemar discordant counts ``(b, c)``.

    ``b`` is the number of rows where baseline is correct and candidate is wrong;
    ``c`` is the number of rows where baseline is wrong and candidate is correct.
    """
    _require_non_empty(y_true, base_pred)
    _require_non_empty(y_true, cand_pred)
    base_ok = y_true == base_pred
    cand_ok = y_true == cand_pred
    b = int(np.sum(base_ok & (~cand_ok)))
    c = int(np.sum((~base_ok) & cand_ok))
    return b, c


def compute_overall_metrics(dataset: Dataset, policy: Policy) -> OverallMetricComparison:
    """Compute overall paired baseline/candidate metrics and disagreement rate."""
    resolved = dataset.meta.resolved_columns
    base_col = resolved["baseline_pred"]
    cand_col = resolved["candidate_pred"]
    assert base_col is not None and cand_col is not None

    df = dataset.df
    all_base_pred = df[base_col].to_numpy()
    all_cand_pred = df[cand_col].to_numpy()
    disagreement_rate = float(np.mean(all_base_pred != all_cand_pred))

    higher = is_higher_better(policy.metric)
    if not dataset.has_label:
        return OverallMetricComparison(
            metric=policy.metric,
            baseline=None,
            candidate=None,
            delta=None,
            higher_is_better=higher,
            n=len(df),
            confusion_counts=None,
            disagreement_rate=disagreement_rate,
        )

    label_col = resolved["label"]
    assert label_col is not None
    labeled_mask = df[label_col].notna().to_numpy()
    y_true = df.loc[labeled_mask, label_col].to_numpy()

    if policy.metric == "auc":
        b_score_col = resolved["baseline_score"]
        c_score_col = resolved["candidate_score"]
        assert b_score_col is not None and c_score_col is not None
        base_vals = df.loc[labeled_mask, b_score_col].to_numpy()
        cand_vals = df.loc[labeled_mask, c_score_col].to_numpy()
    else:
        base_vals = df.loc[labeled_mask, base_col].to_numpy()
        cand_vals = df.loc[labeled_mask, cand_col].to_numpy()

    fn = make_metric_fn(
        policy.metric,
        average=policy.average,
        positive_label=policy.data.positive_label,
    )
    base_metric = fn(y_true, base_vals)
    cand_metric = fn(y_true, cand_vals)
    delta = compute_delta(base_metric, cand_metric, higher_is_better=higher)

    confusion: dict[str, int] | None = None
    if policy.data.task == "binary_classification":
        base_cm = binary_confusion_counts(
            y_true,
            df.loc[labeled_mask, base_col].to_numpy(),
            positive_label=policy.data.positive_label,
        )
        cand_cm = binary_confusion_counts(
            y_true,
            df.loc[labeled_mask, cand_col].to_numpy(),
            positive_label=policy.data.positive_label,
        )
        confusion = {f"baseline_{k}": v for k, v in base_cm.items()} | {
            f"candidate_{k}": v for k, v in cand_cm.items()
        }
    elif policy.data.task == "multiclass_classification":
        base_p = df.loc[labeled_mask, base_col].to_numpy()
        cand_p = df.loc[labeled_mask, cand_col].to_numpy()
        confusion = {
            "baseline_correct": int(np.sum(y_true == base_p)),
            "candidate_correct": int(np.sum(y_true == cand_p)),
            "total": int(y_true.shape[0]),
        }

    return OverallMetricComparison(
        metric=policy.metric,
        baseline=base_metric,
        candidate=cand_metric,
        delta=delta,
        higher_is_better=higher,
        n=int(y_true.shape[0]),
        confusion_counts=confusion,
        disagreement_rate=disagreement_rate,
    )

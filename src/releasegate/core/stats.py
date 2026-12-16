# REVIEW-REQUIRED: owner to verify against docs/statistics.md
"""Statistical hypothesis tests, confidence intervals, and FDR control.

All functions in this module are pure NumPy/SciPy, deterministic when given
explicit ``numpy.random.Generator`` instances, and Pyodide-compatible.
"""

from __future__ import annotations

import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.stats import binomtest  # type: ignore[import-untyped]

from releasegate.core.errors import ComputationError
from releasegate.core.metrics import (
    accuracy_score,
    compute_delta,
    mae_score,
    rmse_score,
)


@dataclass(frozen=True)
class BootstrapResult:
    """Result of a paired bootstrap delta and confidence-interval estimate."""

    delta: float
    ci_low: float
    ci_high: float
    p_one_sided: float


@dataclass(frozen=True)
class LatencySummary:
    """Latency p95 summary with paired bootstrap 95% confidence intervals."""

    baseline_p95_ms: float
    candidate_p95_ms: float
    ratio: float
    baseline_ci95: tuple[float, float]
    candidate_ci95: tuple[float, float]
    ratio_ci95: tuple[float, float]


def derive_slice_seed(base_seed: int, slice_id: str) -> int:
    """Derive a deterministic, process-independent integer seed for a slice.

    Uses CRC32 over UTF-8 bytes of ``slice_id`` (never Python's ``hash()``)
    so per-slice bootstrap results do not depend on slice evaluation order.
    """
    stable_hash = zlib.crc32(slice_id.encode("utf-8"))
    return (int(base_seed) + int(stable_hash)) % (2**32)


def mcnemar_exact_one_sided(b: int, c: int) -> float:
    """Compute exact one-sided McNemar test p-value for accuracy regression.

    Tests ``H0: P(baseline right, cand wrong) <= P(baseline wrong, cand right)``
    against the one-sided alternative that candidate regresses more often than
    it improves.

    Args:
        b: Count of rows where baseline is correct and candidate is wrong.
        c: Count of rows where baseline is wrong and candidate is correct.

    Returns:
        Exact binomial one-sided p-value in ``[0, 1]``. Returns ``1.0`` when
        ``b + c == 0`` (models agree everywhere).

    Assumptions:
        Rows are independent conditional on pairing; discordant pairs follow
        ``Binomial(b + c, 0.5)`` under ``H0``.
    """
    if b < 0 or c < 0:
        raise ComputationError(
            f"Discordant counts must be non-negative, got b={b}, c={c}.",
        )
    n_disc = b + c
    if n_disc == 0:
        return 1.0
    result = binomtest(b, n_disc, p=0.5, alternative="greater")
    return float(result.pvalue)


def _vectorized_accuracy_deltas(
    y_true: NDArray[Any],
    base: NDArray[Any],
    cand: NDArray[Any],
    *,
    higher_is_better: bool,
    n_resamples: int,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    sign = 1.0 if higher_is_better else -1.0
    row_diff = sign * ((cand == y_true).astype(np.float64) - (base == y_true).astype(np.float64))
    return _bootstrap_row_means(row_diff, n_resamples=n_resamples, rng=rng)


def _vectorized_mae_deltas(
    y_true: NDArray[Any],
    base: NDArray[Any],
    cand: NDArray[Any],
    *,
    higher_is_better: bool,
    n_resamples: int,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    yt = np.asarray(y_true, dtype=np.float64)
    b_err = np.abs(yt - np.asarray(base, dtype=np.float64))
    c_err = np.abs(yt - np.asarray(cand, dtype=np.float64))
    raw_diff = (c_err - b_err) if higher_is_better else (b_err - c_err)
    return _bootstrap_row_means(raw_diff, n_resamples=n_resamples, rng=rng)


def _vectorized_rmse_deltas(
    y_true: NDArray[Any],
    base: NDArray[Any],
    cand: NDArray[Any],
    *,
    higher_is_better: bool,
    n_resamples: int,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    yt = np.asarray(y_true, dtype=np.float64)
    b_sq = (yt - np.asarray(base, dtype=np.float64)) ** 2
    c_sq = (yt - np.asarray(cand, dtype=np.float64)) ** 2
    n = yt.shape[0]
    batch_size = max(1, min(n_resamples, 2_000_000 // max(1, n)))
    out = np.empty(n_resamples, dtype=np.float64)
    pos = 0
    while pos < n_resamples:
        cur = min(batch_size, n_resamples - pos)
        idx = rng.integers(0, n, size=(cur, n), dtype=np.intp)
        b_rmse = np.sqrt(np.mean(b_sq[idx], axis=1))
        c_rmse = np.sqrt(np.mean(c_sq[idx], axis=1))
        out[pos : pos + cur] = (c_rmse - b_rmse) if higher_is_better else (b_rmse - c_rmse)
        pos += cur
    return out


def _bootstrap_row_means(
    row_diff: NDArray[np.float64],
    *,
    n_resamples: int,
    rng: np.random.Generator,
) -> NDArray[np.float64]:
    n = row_diff.shape[0]
    batch_size = max(1, min(n_resamples, 2_000_000 // max(1, n)))
    out = np.empty(n_resamples, dtype=np.float64)
    pos = 0
    while pos < n_resamples:
        cur = min(batch_size, n_resamples - pos)
        idx = rng.integers(0, n, size=(cur, n), dtype=np.intp)
        out[pos : pos + cur] = np.mean(row_diff[idx], axis=1)
        pos += cur
    return out


def paired_bootstrap_delta(
    y_true: NDArray[Any],
    base: NDArray[Any],
    cand: NDArray[Any],
    metric_fn: Callable[[NDArray[Any], NDArray[Any]], float],
    higher_is_better: bool,
    n_resamples: int,
    rng: np.random.Generator,
) -> BootstrapResult:
    """Estimate paired metric delta, 95% percentile CI, and one-sided p-value.

    Resamples paired row indices with replacement within the slice, computes
    direction-normalized ``delta*`` on each resample, and returns the 2.5/97.5
    percentile CI plus ``p_one_sided = (1 + #{delta* >= 0}) / (B_valid + 1)``.

    Args:
        y_true: Ground-truth array for the slice.
        base: Baseline predictions or scores aligned with ``y_true``.
        cand: Candidate predictions or scores aligned with ``y_true``.
        metric_fn: Metric callable ``(y_true, y_pred_or_score) -> float``.
        higher_is_better: Direction flag (negative delta always = regression).
        n_resamples: Number of bootstrap resamples ``B`` (must be >= 1).
        rng: Explicit ``numpy.random.Generator`` instance.

    Returns:
        :class:`BootstrapResult` with point ``delta``, ``ci_low``, ``ci_high``,
        and ``p_one_sided``.

    Assumptions:
        Rows are paired and approximately independent; ``p_one_sided`` is a
        smoothed bootstrap approximation whose minimum resolution is ``1/(B+1)``.
    """
    if n_resamples < 1:
        raise ComputationError("n_resamples must be >= 1.")
    n = y_true.shape[0]
    if n == 0 or base.shape[0] != n or cand.shape[0] != n:
        raise ComputationError("Inputs to paired_bootstrap_delta must be non-empty and aligned.")

    point_base = metric_fn(y_true, base)
    point_cand = metric_fn(y_true, cand)
    point_delta = compute_delta(point_base, point_cand, higher_is_better=higher_is_better)

    if metric_fn is accuracy_score:
        boot_deltas = _vectorized_accuracy_deltas(
            y_true,
            base,
            cand,
            higher_is_better=higher_is_better,
            n_resamples=n_resamples,
            rng=rng,
        )
    elif metric_fn is mae_score:
        boot_deltas = _vectorized_mae_deltas(
            y_true,
            base,
            cand,
            higher_is_better=higher_is_better,
            n_resamples=n_resamples,
            rng=rng,
        )
    elif metric_fn is rmse_score:
        boot_deltas = _vectorized_rmse_deltas(
            y_true,
            base,
            cand,
            higher_is_better=higher_is_better,
            n_resamples=n_resamples,
            rng=rng,
        )
    else:
        deltas_list: list[float] = []
        for _ in range(n_resamples):
            idx = rng.integers(0, n, size=n, dtype=np.intp)
            try:
                b_m = metric_fn(y_true[idx], base[idx])
                c_m = metric_fn(y_true[idx], cand[idx])
            except ComputationError:
                continue
            deltas_list.append(compute_delta(b_m, c_m, higher_is_better=higher_is_better))
        if not deltas_list:
            raise ComputationError(
                "No valid bootstrap resamples completed (e.g., single-class draws)."
            )
        boot_deltas = np.asarray(deltas_list, dtype=np.float64)

    ci_low, ci_high = np.percentile(boot_deltas, [2.5, 97.5])
    non_regression_count = int(np.sum(boot_deltas >= 0.0))
    p_one_sided = (1.0 + non_regression_count) / (float(boot_deltas.shape[0]) + 1.0)
    return BootstrapResult(
        delta=float(point_delta),
        ci_low=float(ci_low),
        ci_high=float(ci_high),
        p_one_sided=float(p_one_sided),
    )


def benjamini_hochberg(p_values: Sequence[float]) -> NDArray[np.float64]:
    """Compute Benjamini-Hochberg FDR-adjusted p-values.

    Args:
        p_values: Sequence of raw p-values in ``[0, 1]``.

    Returns:
        NumPy array of adjusted p-values in the original order, clipped to
        ``[0, 1]`` and monotonic with respect to raw p-value rank.

    Assumptions:
        Tested hypotheses are independent or positively regression-dependent
        (PRDS) across slices.
    """
    m = len(p_values)
    if m == 0:
        return np.empty(0, dtype=np.float64)

    raw = np.asarray(p_values, dtype=np.float64)
    if np.any(np.isnan(raw)) or np.any(raw < 0.0) or np.any(raw > 1.0):
        raise ComputationError("All p-values for Benjamini-Hochberg must lie within [0, 1].")

    order = np.argsort(raw, kind="mergesort")
    sorted_p = raw[order]
    ranks = np.arange(1, m + 1, dtype=np.float64)
    scaled = sorted_p * (float(m) / ranks)
    # Enforce monotonicity from largest to smallest rank via cumulative minimum.
    adjusted_sorted = np.minimum.accumulate(scaled[::-1])[::-1]
    adjusted_sorted = np.clip(adjusted_sorted, 0.0, 1.0)

    adjusted = np.empty(m, dtype=np.float64)
    adjusted[order] = adjusted_sorted
    return adjusted


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Compute the Wilson score confidence interval for a binomial proportion.

    Args:
        k: Number of positive/disagreeing events (``0 <= k <= n``).
        n: Total trials (``n >= 0``).
        z: Standard normal quantile (default ``1.96`` for ~95% CI).

    Returns:
        ``(low, high)`` bounds clipped to ``[0.0, 1.0]``. Returns ``(0.0, 0.0)``
        when ``n == 0``.

    Assumptions:
        Events are independent Bernoulli trials with constant probability.
    """
    if n < 0 or k < 0 or k > n:
        raise ComputationError(f"Invalid counts for Wilson interval: k={k}, n={n}.")
    if n == 0:
        return 0.0, 0.0

    p_hat = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p_hat + z2 / (2.0 * n)) / denom
    half_width = (z * float(np.sqrt((p_hat * (1.0 - p_hat) / n) + (z2 / (4.0 * n * n))))) / denom
    lo = 0.0 if k == 0 else max(0.0, center - half_width)
    hi = 1.0 if k == n else min(1.0, center + half_width)
    return lo, hi


def latency_p95_summary(
    base_lat: NDArray[np.float64],
    cand_lat: NDArray[np.float64],
    *,
    n_resamples: int,
    rng: np.random.Generator,
) -> LatencySummary:
    """Compute p95 latency and paired bootstrap 95% CIs for baseline, candidate, and ratio.

    Uses ``numpy.percentile(..., 95, method="higher")`` per PROJECT_DETAIL §8.3.
    """
    n = base_lat.shape[0]
    if n == 0 or cand_lat.shape[0] != n:
        raise ComputationError("Latency arrays must be non-empty and equal length.")

    base_p95 = float(np.percentile(base_lat, 95, method="higher"))
    cand_p95 = float(np.percentile(cand_lat, 95, method="higher"))
    ratio = cand_p95 / base_p95 if base_p95 > 0 else float("inf")

    b_samples = np.empty(n_resamples, dtype=np.float64)
    c_samples = np.empty(n_resamples, dtype=np.float64)
    r_samples = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        idx = rng.integers(0, n, size=n, dtype=np.intp)
        bp = float(np.percentile(base_lat[idx], 95, method="higher"))
        cp = float(np.percentile(cand_lat[idx], 95, method="higher"))
        b_samples[i] = bp
        c_samples[i] = cp
        r_samples[i] = cp / bp if bp > 0 else float("inf")

    b_lo, b_hi = np.percentile(b_samples, [2.5, 97.5])
    c_lo, c_hi = np.percentile(c_samples, [2.5, 97.5])
    r_lo, r_hi = np.percentile(r_samples, [2.5, 97.5])
    return LatencySummary(
        baseline_p95_ms=base_p95,
        candidate_p95_ms=cand_p95,
        ratio=ratio,
        baseline_ci95=(float(b_lo), float(b_hi)),
        candidate_ci95=(float(c_lo), float(c_hi)),
        ratio_ci95=(float(r_lo), float(r_hi)),
    )

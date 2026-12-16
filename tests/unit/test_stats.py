"""Test-first unit and reference tests for statistical procedures."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests

from releasegate.core.errors import ComputationError
from releasegate.core.metrics import accuracy_score, f1_score, mae_score, rmse_score
from releasegate.core.stats import (
    benjamini_hochberg,
    derive_slice_seed,
    latency_p95_summary,
    mcnemar_exact_one_sided,
    paired_bootstrap_delta,
    wilson_interval,
)


def test_mcnemar_exact_against_hand_tables_and_edge_cases() -> None:
    """McNemar matches scipy.stats.binomtest on 2x2 tables and handles b+c=0."""
    # Table: b=20 (base right, cand wrong), c=5 (base wrong, cand right)
    p = mcnemar_exact_one_sided(20, 5)
    expected = float(binomtest(20, 25, 0.5, alternative="greater").pvalue)
    assert p == pytest.approx(expected)
    assert p < 0.005

    # Equal discordant pairs -> p > 0.5
    assert mcnemar_exact_one_sided(10, 10) == pytest.approx(
        float(binomtest(10, 20, 0.5, alternative="greater").pvalue)
    )

    # Edge case: models agree everywhere (b + c == 0)
    assert mcnemar_exact_one_sided(0, 0) == 1.0

    # Invalid negative counts
    with pytest.raises(ComputationError):
        mcnemar_exact_one_sided(-1, 5)


def test_benjamini_hochberg_matches_statsmodels() -> None:
    """BH adjusted p-values match statsmodels multipletests(method='fdr_bh')."""
    raw = [0.0001, 0.012, 0.004, 0.45, 0.03, 0.03, 0.92, 0.0005]
    got = benjamini_hochberg(raw)
    _, expected, _, _ = multipletests(raw, method="fdr_bh")
    np.testing.assert_allclose(got, expected, atol=1e-12)


def test_benjamini_hochberg_edge_cases() -> None:
    """BH handles empty list, single item, and validates [0, 1] bounds."""
    assert len(benjamini_hochberg([])) == 0
    np.testing.assert_allclose(benjamini_hochberg([0.023]), np.array([0.023]))

    with pytest.raises(ComputationError):
        benjamini_hochberg([0.1, 1.2])
    with pytest.raises(ComputationError):
        benjamini_hochberg([-0.01, 0.5])


def test_wilson_interval_analytic_and_edges() -> None:
    """Wilson interval matches textbook formula and handles 0/n and n/n."""
    # k=50, n=100, z=1.96 -> approx (0.4038, 0.5962)
    lo, hi = wilson_interval(50, 100)
    assert lo == pytest.approx(0.4038315, abs=1e-5)
    assert hi == pytest.approx(0.5961685, abs=1e-5)

    lo0, hi0 = wilson_interval(0, 100)
    assert lo0 == 0.0 and 0.0 < hi0 < 0.05

    lo1, hi1 = wilson_interval(100, 100)
    assert 0.95 < lo1 < 1.0 and hi1 == 1.0

    assert wilson_interval(0, 0) == (0.0, 0.0)


def test_paired_bootstrap_accuracy_and_regression_ci_against_analytic() -> None:
    """Paired bootstrap CI on paired mean difference matches analytic normal CI for large n."""
    rng = np.random.default_rng(123)
    n = 2000
    y_true = np.ones(n, dtype=int)
    # Baseline 90% accurate, candidate 82% accurate -> delta = -0.08
    base = (rng.random(n) < 0.90).astype(int)
    cand = (rng.random(n) < 0.82).astype(int)

    res = paired_bootstrap_delta(
        y_true,
        base,
        cand,
        accuracy_score,
        higher_is_better=True,
        n_resamples=2000,
        rng=np.random.default_rng(42),
    )
    diffs = (cand == y_true).astype(float) - (base == y_true).astype(float)
    se = float(np.std(diffs, ddof=1) / np.sqrt(n))
    analytic_lo = float(np.mean(diffs)) - 1.96 * se
    analytic_hi = float(np.mean(diffs)) + 1.96 * se

    assert res.delta == pytest.approx(float(np.mean(diffs)))
    assert res.ci_low == pytest.approx(analytic_lo, abs=0.006)
    assert res.ci_high == pytest.approx(analytic_hi, abs=0.006)
    assert res.p_one_sided < 0.005


def test_paired_bootstrap_all_equal_and_lower_is_better() -> None:
    """All-equal predictions yield zero CI width; lower-is-better flips delta sign."""
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0] * 40)
    res_eq = paired_bootstrap_delta(
        y,
        y,
        y,
        mae_score,
        higher_is_better=False,
        n_resamples=500,
        rng=np.random.default_rng(7),
    )
    assert res_eq.delta == 0.0
    assert res_eq.ci_low == 0.0 and res_eq.ci_high == 0.0
    assert res_eq.p_one_sided == 1.0

    # Candidate has larger error -> negative normalized delta
    base = y + 0.1
    cand = y + 0.5
    res_rmse = paired_bootstrap_delta(
        y,
        base,
        cand,
        rmse_score,
        higher_is_better=False,
        n_resamples=500,
        rng=np.random.default_rng(7),
    )
    assert res_rmse.delta == pytest.approx(-0.4, abs=1e-9)
    assert res_rmse.p_one_sided < 0.01


def test_paired_bootstrap_f1_determinism_and_slice_seed() -> None:
    """Arbitrary metric_fn (F1) works and slice seed derivation is order-independent."""
    rng = np.random.default_rng(11)
    y = rng.integers(0, 2, size=400)
    base = y.copy()
    cand = y.copy()
    cand[:40] = 1 - cand[:40]

    s1 = derive_slice_seed(1234, "s_abc123")
    s2 = derive_slice_seed(1234, "s_abc123")
    s3 = derive_slice_seed(1234, "s_xyz999")
    assert s1 == s2 and s1 != s3

    r1 = paired_bootstrap_delta(
        y,
        base,
        cand,
        f1_score,
        higher_is_better=True,
        n_resamples=400,
        rng=np.random.default_rng(s1),
    )
    r2 = paired_bootstrap_delta(
        y,
        base,
        cand,
        f1_score,
        higher_is_better=True,
        n_resamples=400,
        rng=np.random.default_rng(s2),
    )
    assert r1 == r2
    assert r1.delta < 0


def test_latency_p95_summary() -> None:
    """Latency p95 uses percentile method='higher' and produces valid bootstrap CIs."""
    rng = np.random.default_rng(5)
    base_lat = rng.uniform(10.0, 50.0, size=500)
    cand_lat = base_lat * 1.25
    summary = latency_p95_summary(
        base_lat, cand_lat, n_resamples=400, rng=np.random.default_rng(99)
    )
    assert summary.baseline_p95_ms == pytest.approx(
        float(np.percentile(base_lat, 95, method="higher"))
    )
    assert summary.candidate_p95_ms == pytest.approx(
        float(np.percentile(cand_lat, 95, method="higher"))
    )
    assert summary.ratio == pytest.approx(1.25, abs=0.05)
    assert summary.ratio_ci95[0] <= summary.ratio <= summary.ratio_ci95[1]


def test_stats_error_paths_and_auc_single_class_bootstrap() -> None:
    """Invalid inputs raise ComputationError and AUC skips single-class draws safely."""
    from releasegate.core.metrics import roc_auc_score

    y = np.array([1, 0, 1, 0, 1, 0])
    with pytest.raises(ComputationError, match="n_resamples"):
        paired_bootstrap_delta(
            y,
            y,
            y,
            accuracy_score,
            higher_is_better=True,
            n_resamples=0,
            rng=np.random.default_rng(1),
        )
    with pytest.raises(ComputationError, match="non-empty and aligned"):
        paired_bootstrap_delta(
            y,
            y[:3],
            y,
            accuracy_score,
            higher_is_better=True,
            n_resamples=10,
            rng=np.random.default_rng(1),
        )
    with pytest.raises(ComputationError, match="Invalid counts"):
        wilson_interval(5, 3)

    # Highly imbalanced AUC (1 positive out of 20) triggers single-class draws skipped safely
    y_imb = np.array([1] + [0] * 19)
    b_sc = np.linspace(0.1, 0.9, 20)
    c_sc = np.linspace(0.2, 0.95, 20)
    res_auc = paired_bootstrap_delta(
        y_imb,
        b_sc,
        c_sc,
        roc_auc_score,
        higher_is_better=True,
        n_resamples=200,
        rng=np.random.default_rng(12),
    )
    assert -1.0 <= res_auc.delta <= 1.0

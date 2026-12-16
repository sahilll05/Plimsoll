"""Property-based tests for statistical invariants using Hypothesis."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from releasegate.core.metrics import f1_score
from releasegate.core.stats import (
    benjamini_hochberg,
    mcnemar_exact_one_sided,
    paired_bootstrap_delta,
)


@given(
    p_values=st.lists(
        st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=60,
    )
)
@settings(max_examples=80, deadline=None)
def test_bh_monotonicity_and_bounds(p_values: list[float]) -> None:
    """BH adjusted p-values satisfy p_raw <= p_adj <= 1 and preserve ordering."""
    adj = benjamini_hochberg(p_values)
    raw = np.asarray(p_values, dtype=np.float64)

    assert np.all(adj >= raw - 1e-15)
    assert np.all(adj <= 1.0 + 1e-15)

    order = np.argsort(raw, kind="mergesort")
    sorted_adj = adj[order]
    assert np.all(np.diff(sorted_adj) >= -1e-15)


@given(
    n=st.integers(min_value=30, max_value=120),
    seed=st.integers(min_value=0, max_value=10_000),
)
@settings(max_examples=30, deadline=None)
def test_swapping_models_flips_delta_and_permutation_invariance(n: int, seed: int) -> None:
    """Swapping baseline/candidate flips delta sign; row permutation preserves McNemar & delta."""
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, size=n)
    base = rng.integers(0, 2, size=n)
    cand = rng.integers(0, 2, size=n)

    res_ab = paired_bootstrap_delta(
        y,
        base,
        cand,
        f1_score,
        higher_is_better=True,
        n_resamples=150,
        rng=np.random.default_rng(seed),
    )
    res_ba = paired_bootstrap_delta(
        y,
        cand,
        base,
        f1_score,
        higher_is_better=True,
        n_resamples=150,
        rng=np.random.default_rng(seed),
    )
    assert res_ab.delta == pytest.approx(-res_ba.delta, abs=1e-12)
    assert res_ab.ci_low == pytest.approx(-res_ba.ci_high, abs=1e-12)
    assert res_ab.ci_high == pytest.approx(-res_ba.ci_low, abs=1e-12)

    perm = rng.permutation(n)
    res_perm = paired_bootstrap_delta(
        y[perm],
        base[perm],
        cand[perm],
        f1_score,
        higher_is_better=True,
        n_resamples=150,
        rng=np.random.default_rng(seed),
    )
    assert res_ab.delta == pytest.approx(res_perm.delta, abs=1e-12)

    b1 = int(np.sum((y == base) & (y != cand)))
    c1 = int(np.sum((y != base) & (y == cand)))
    b2 = int(np.sum((y[perm] == base[perm]) & (y[perm] != cand[perm])))
    c2 = int(np.sum((y[perm] != base[perm]) & (y[perm] == cand[perm])))
    assert mcnemar_exact_one_sided(b1, c1) == pytest.approx(mcnemar_exact_one_sided(b2, c2))

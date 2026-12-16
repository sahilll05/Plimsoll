"""Property-based tests for slice generation invariants."""

from __future__ import annotations

import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from releasegate.core.schema import SlicingConfig
from releasegate.core.slicing import generate_slices


@given(seed=st.integers(min_value=0, max_value=10_000))
@settings(max_examples=20, deadline=None)
def test_slice_ids_and_supports_invariant_to_row_permutation(seed: int) -> None:
    """Permuting dataset rows produces identical slice IDs, definitions, and supports."""
    rng = np.random.default_rng(seed)
    n = 300
    df = pd.DataFrame(
        {
            "region": rng.choice(["NA", "EU", "APAC"], size=n),
            "tier": rng.choice(["free", "pro"], size=n),
            "amount": rng.uniform(1.0, 500.0, size=n),
        }
    )
    cfg = SlicingConfig(max_depth=2, min_slice_support=40, numeric_bins=4)
    s1 = generate_slices(df, cfg, feature_columns=["region", "tier", "amount"])
    perm = rng.permutation(n)
    df_perm = df.iloc[perm].reset_index(drop=True)
    s2 = generate_slices(df_perm, cfg, feature_columns=["region", "tier", "amount"])

    assert [(s.id, s.definition, s.n, s.parents) for s in s1] == [
        (s.id, s.definition, s.n, s.parents) for s in s2
    ]

"""Unit tests for the synthetic prediction-log generator and example policies."""

from __future__ import annotations

import json
from pathlib import Path

from examples.generate_synthetic import (
    SyntheticConfig,
    generate_synthetic_data,
    write_synthetic_bundle,
)

from releasegate.core.loader import load_dataset
from releasegate.core.schema import load_policy


def test_generate_synthetic_is_deterministic_and_loads_cleanly(tmp_path: Path) -> None:
    """Synthetic generator produces deterministic output and valid truth.json."""
    cfg = SyntheticConfig(rows=1000, seed=77)
    df1, truth1 = generate_synthetic_data(cfg)
    df2, truth2 = generate_synthetic_data(cfg)
    assert df1.equals(df2)
    assert truth1 == truth2
    assert truth1["expected_verdict"] == "FAIL"
    assert len(truth1["injected_slices"]) == 1

    data_path, truth_path = write_synthetic_bundle(tmp_path, cfg)
    assert data_path.exists() and truth_path.exists()
    loaded_truth = json.loads(truth_path.read_text(encoding="utf-8"))
    assert loaded_truth == truth1

    # Generated dataset validates cleanly against bundled strict, lenient, and no_label policies.
    for policy_name in ("strict.yaml", "lenient.yaml", "no_label.yaml"):
        policy = load_policy(Path("examples/policies") / policy_name)
        ds = load_dataset(data_path, policy)
        assert ds.meta.rows == 1000
        if policy_name == "no_label.yaml":
            assert ds.has_label is False
        else:
            assert ds.has_label is True


def test_generate_synthetic_no_regression_mode() -> None:
    """Disabling default injection produces PASS expected_verdict."""
    cfg = SyntheticConfig(rows=600, seed=99, inject_default_regression=False)
    _, truth = generate_synthetic_data(cfg)
    assert truth["injected_slices"] == []
    assert truth["expected_verdict"] == "PASS"

"""Unit tests for dataset loader, §6.2 validation rules, and canonical hashing."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from releasegate.core.errors import DataValidationError
from releasegate.core.loader import load_dataset
from releasegate.core.schema import Policy, load_policy_from_yaml


def _make_df(n: int = 500, *, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "id": np.arange(n),
            "region": rng.choice(["NA", "EU", "APAC"], size=n),
            "amount": rng.uniform(10.0, 1000.0, size=n).round(2),
            "label": rng.integers(0, 2, size=n),
            "baseline_pred": rng.integers(0, 2, size=n),
            "candidate_pred": rng.integers(0, 2, size=n),
            "baseline_score": rng.uniform(0.0, 1.0, size=n).round(4),
            "candidate_score": rng.uniform(0.0, 1.0, size=n).round(4),
            "baseline_latency_ms": rng.uniform(10.0, 60.0, size=n).round(2),
            "candidate_latency_ms": rng.uniform(10.0, 60.0, size=n).round(2),
        }
    )


def _policy(extra: str = "") -> Policy:
    yaml_body = f"{extra}\nrules:\n  - id: overall\n    type: overall_delta\n    min_delta: -0.05\n"
    return load_policy_from_yaml(yaml_body)


def test_load_valid_dataframe_csv_bytes_and_parquet(tmp_path: Path) -> None:
    """Loader accepts DataFrame, CSV file, CSV bytes, and Parquet with identical data_hash."""
    df = _make_df(500)
    pol = _policy()

    ds_df = load_dataset(df, pol)
    csv_path = tmp_path / "preds.csv"
    df.to_csv(csv_path, index=False)
    ds_csv = load_dataset(csv_path, pol)
    ds_bytes = load_dataset(csv_path.read_bytes(), pol)

    pq_path = tmp_path / "preds.parquet"
    df.to_parquet(pq_path, index=False)
    ds_pq = load_dataset(pq_path, pol)

    assert ds_df.meta.rows == 500
    assert ds_df.feature_columns == ["region", "amount"]
    assert ds_df.has_label is True
    assert (
        ds_df.meta.data_hash
        == ds_csv.meta.data_hash
        == ds_bytes.meta.data_hash
        == ds_pq.meta.data_hash
    )
    # Reordered columns still yield identical hash
    ds_reordered = load_dataset(df[list(reversed(df.columns))], pol)
    assert ds_reordered.meta.data_hash == ds_df.meta.data_hash
    assert ds_pq.meta.rows == 500


def test_rejects_missing_and_unsupported_files(tmp_path: Path) -> None:
    """Missing file or unsupported extension raises DataValidationError."""
    pol = _policy()
    with pytest.raises(DataValidationError, match="not found"):
        load_dataset(tmp_path / "missing.csv", pol)

    bad_ext = tmp_path / "data.json"
    bad_ext.write_text("{}", encoding="utf-8")
    with pytest.raises(DataValidationError, match="Unsupported file extension"):
        load_dataset(bad_ext, pol)


def test_rejects_duplicate_column_names_including_csv_header() -> None:
    """Duplicate columns in DataFrame or raw CSV bytes fail fast."""
    pol = _policy("data:\n  min_rows: 2\n")
    csv_bytes = b"region,region,baseline_pred,candidate_pred\nNA,EU,1,1\nNA,EU,0,0\n"
    with pytest.raises(DataValidationError, match="Duplicate column names"):
        load_dataset(csv_bytes, pol)

    df = pd.DataFrame([[1, 2, 0, 0]], columns=["a", "a", "baseline_pred", "candidate_pred"])
    with pytest.raises(DataValidationError, match="Duplicate column names"):
        load_dataset(df, _policy("data:\n  min_rows: 1\n"))


def test_rejects_too_few_rows_and_zero_features() -> None:
    """Rejects datasets below min_rows or with zero feature columns."""
    df_small = _make_df(100)
    with pytest.raises(DataValidationError, match="below minimum required 500"):
        load_dataset(df_small, _policy())

    df_no_feats = _make_df(500).drop(columns=["region", "amount"])
    with pytest.raises(DataValidationError, match="0 feature columns"):
        load_dataset(df_no_feats, _policy())


def test_rejects_missing_required_and_explicit_columns() -> None:
    """Missing baseline_pred or explicitly mapped column fails fast."""
    df = _make_df(500).drop(columns=["baseline_pred"])
    with pytest.raises(DataValidationError, match="baseline_pred"):
        load_dataset(df, _policy())

    df_full = _make_df(500)
    pol_explicit = _policy("data:\n  columns:\n    id: missing_id\n")
    with pytest.raises(DataValidationError, match="missing_id"):
        load_dataset(df_full, pol_explicit)


def test_rejects_null_predictions_with_indices() -> None:
    """Null values in baseline_pred or candidate_pred report count and first 5 indices."""
    df = _make_df(500)
    df.loc[[1, 3, 5, 7, 9, 11], "candidate_pred"] = np.nan
    with pytest.raises(DataValidationError, match=r"6 null values.*\[1, 3, 5, 7, 9\]"):
        load_dataset(df, _policy())


def test_label_null_exclusion_warning_and_no_label_mode() -> None:
    """Null labels produce warning and exclusion count; missing label sets has_label=False."""
    df = _make_df(500)
    df.loc[:9, "label"] = np.nan
    ds = load_dataset(df, _policy())
    assert ds.has_label is True
    assert ds.meta.rows_with_label == 490
    assert ds.meta.excluded_null_labels == 10
    assert any("10 null values" in w for w in ds.meta.warnings)

    df_no_label = df.drop(columns=["label"])
    ds_no_label = load_dataset(df_no_label, _policy())
    assert ds_no_label.has_label is False
    assert ds_no_label.meta.rows_with_label == 0


def test_duplicate_ids_warn_or_fail_when_strict() -> None:
    """Duplicate IDs warn by default and raise DataValidationError when strict=True."""
    df = _make_df(500)
    df.loc[1, "id"] = df.loc[0, "id"]

    ds = load_dataset(df, _policy())
    assert any("duplicate row identifiers" in w for w in ds.meta.warnings)

    with pytest.raises(DataValidationError, match="duplicate row identifiers"):
        load_dataset(df, _policy("data:\n  strict: true\n"))


def test_rejects_unexpected_predicted_class_labels() -> None:
    """Predicted labels not present in ground-truth label values raise DataValidationError."""
    df = _make_df(500)
    df.loc[0, "candidate_pred"] = 99
    with pytest.raises(DataValidationError, match="not present in label column"):
        load_dataset(df, _policy())


def test_score_and_latency_validation() -> None:
    """Score columns must be in [0, 1] and latency columns >= 0 and finite."""
    df = _make_df(500)
    pol_auc = load_policy_from_yaml(
        """
        data:
          columns:
            baseline_score: baseline_score
            candidate_score: candidate_score
        metric: auc
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.05
        """
    )
    ds_ok = load_dataset(df, pol_auc)
    assert ds_ok.has_scores is True

    df_bad_score = df.copy()
    df_bad_score.loc[4, "baseline_score"] = 1.2
    with pytest.raises(DataValidationError, match=r"values > 1\.0"):
        load_dataset(df_bad_score, pol_auc)

    pol_lat = load_policy_from_yaml(
        """
        data:
          columns:
            baseline_latency_ms: baseline_latency_ms
            candidate_latency_ms: candidate_latency_ms
        rules:
          - id: lat
            type: latency_p95
            max_ms: 100
        """
    )
    df_bad_lat = df.copy()
    df_bad_lat.loc[2, "candidate_latency_ms"] = -5.0
    with pytest.raises(DataValidationError, match=r"values < 0\.0"):
        load_dataset(df_bad_lat, pol_lat)


def test_high_null_and_constant_feature_warnings_and_memory_guard() -> None:
    """High-null features warn, constant features are ignored, and max_cells guards memory."""
    df = _make_df(500)
    df["const_col"] = "same"
    df["sparse_col"] = np.nan
    df.loc[:100, "sparse_col"] = 1.0

    ds = load_dataset(df, _policy())
    assert "const_col" in ds.meta.ignored_constant_columns
    assert "const_col" not in ds.feature_columns
    assert any("Constant feature 'const_col'" in w for w in ds.meta.warnings)
    assert any("sparse_col" in w and "> 50% threshold" in w for w in ds.meta.warnings)

    with pytest.raises(DataValidationError, match="exceeds configured limit"):
        load_dataset(df, _policy(), max_cells=1000)


def test_regression_validation_and_unpaired_optional_columns() -> None:
    """Regression tasks require finite numeric preds; unpaired score/latency columns fail."""
    df_reg = pd.DataFrame(
        {
            "region": ["NA", "EU"] * 250,
            "label": np.linspace(0.0, 10.0, 500),
            "baseline_pred": np.linspace(0.0, 10.0, 500),
            "candidate_pred": np.linspace(0.1, 10.1, 500),
        }
    )
    pol_reg = load_policy_from_yaml(
        """
        data:
          task: regression
        metric: rmse
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.5
        """
    )
    ds = load_dataset(df_reg, pol_reg)
    assert ds.meta.rows == 500

    df_bad_reg = df_reg.copy()
    df_bad_reg.loc[0, "baseline_pred"] = np.inf
    with pytest.raises(DataValidationError, match="non-finite"):
        load_dataset(df_bad_reg, pol_reg)

    df_cls = _make_df(500).drop(columns=["candidate_score"])
    with pytest.raises(DataValidationError, match="provided together"):
        load_dataset(df_cls, _policy())

    df_bad_feat = _make_df(500)
    with pytest.raises(DataValidationError, match="slice_features not found"):
        load_dataset(df_bad_feat, _policy("data:\n  slice_features: [nonexistent]\n"))

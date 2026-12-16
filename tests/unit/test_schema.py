"""Unit tests for strict Pydantic policy and report schemas."""

from __future__ import annotations

from pathlib import Path

import pytest

from releasegate.core.errors import PolicyError
from releasegate.core.schema import (
    DataQualitySummary,
    OverallResult,
    Policy,
    Report,
    ReportMeta,
    RuleResult,
    compute_policy_hash,
    load_policy,
    load_policy_from_yaml,
)

FULL_POLICY_YAML = """
version: 1

data:
  task: binary_classification
  positive_label: 1
  columns:
    id: txn_id
    label: is_fraud
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
    baseline_score: baseline_proba
    candidate_score: candidate_proba
    baseline_latency_ms: base_lat
    candidate_latency_ms: cand_lat
  slice_features: auto
  exclude_features: [txn_id]

metric: f1
average: binary

slicing:
  max_depth: 2
  min_slice_support: 200
  numeric_bins: 5
  max_categories: 20
  discover_with_tree: false

statistics:
  alpha: 0.05
  bootstrap_resamples: 2000
  random_seed: 1234

rules:
  - id: overall-no-regression
    type: overall_delta
    min_delta: -0.005
  - id: slice-regression
    type: slice_delta
    max_regression: 0.02
    protected_slices:
      - where: "region == 'APAC'"
        max_regression: 0.01
  - id: latency-abs
    type: latency_p95
    max_ms: 80
  - id: latency-ratio
    type: latency_p95_ratio
    max_ratio: 1.15

on_insufficient_data: warn
"""


def test_load_full_policy_from_yaml() -> None:
    """Validates the full policy from PROJECT_DETAIL §7."""
    policy = load_policy_from_yaml(FULL_POLICY_YAML)
    assert isinstance(policy, Policy)
    assert policy.version == 1
    assert policy.data.columns.id == "txn_id"
    assert policy.metric == "f1"
    assert len(policy.rules) == 4
    assert policy.slicing.max_depth2_pairs == 5000


def test_minimal_policy_populates_defaults() -> None:
    """Minimal policy fills in all effective defaults."""
    policy = load_policy_from_yaml(
        """
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.01
        """
    )
    assert policy.version == 1
    assert policy.data.task == "binary_classification"
    assert policy.data.min_rows == 500
    assert policy.slicing.min_slice_support == 200
    assert policy.statistics.alpha == 0.05
    assert policy.on_insufficient_data == "warn"


@pytest.mark.parametrize(
    "bad_yaml",
    [
        "unknown_top_key: 123\nrules:\n  - id: r1\n    type: overall_delta\n    min_delta: 0\n",
        (
            "data:\n  unknown_nested: 1\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: 0\n"
        ),
        "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: 0\n    extra: 1\n",
        "rules: []\n",
        (
            "rules:\n"
            "  - id: dup\n    type: overall_delta\n    min_delta: 0\n"
            "  - id: dup\n    type: slice_delta\n    max_regression: 0.01\n"
        ),
        (
            "data:\n  task: regression\nmetric: accuracy\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.1\n"
        ),
        (
            "data:\n  task: binary_classification\nmetric: rmse\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.1\n"
        ),
        (
            "data:\n  task: multiclass_classification\nmetric: auc\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.1\n"
        ),
        (
            "data:\n  task: multiclass_classification\nmetric: f1\naverage: binary\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.1\n"
        ),
        (
            "data:\n  slice_features: []\n"
            "rules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.1\n"
        ),
    ],
)
def test_invalid_policies_raise_policy_error(bad_yaml: str) -> None:
    """Unknown keys and inconsistent policy configs fail fast with PolicyError."""
    with pytest.raises(PolicyError):
        load_policy_from_yaml(bad_yaml)


def test_invalid_yaml_syntax_and_non_mapping() -> None:
    """Malformed YAML or top-level scalar/list raises PolicyError."""
    with pytest.raises(PolicyError, match="Invalid YAML syntax"):
        load_policy_from_yaml("rules: [unclosed")

    with pytest.raises(PolicyError, match="mapping/object"):
        load_policy_from_yaml("- just\n- a\n- list\n")


def test_load_policy_from_file_and_missing_file(tmp_path: Path) -> None:
    """load_policy reads files from disk and errors cleanly when missing."""
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(FULL_POLICY_YAML, encoding="utf-8")
    loaded = load_policy(policy_file)
    assert loaded == load_policy_from_yaml(FULL_POLICY_YAML)

    with pytest.raises(PolicyError, match="Cannot read policy file"):
        load_policy(tmp_path / "missing.yaml")


def test_compute_policy_hash_is_deterministic() -> None:
    """Policy hash is identical regardless of YAML key ordering."""
    p1 = load_policy_from_yaml(
        "metric: accuracy\nrules:\n  - id: r1\n    type: overall_delta\n    min_delta: -0.01\n"
    )
    p2 = load_policy_from_yaml(
        "rules:\n  - type: overall_delta\n    min_delta: -0.01\n    id: r1\nmetric: accuracy\n"
    )
    h1 = compute_policy_hash(p1)
    h2 = compute_policy_hash(p2)
    assert h1.startswith("sha256:")
    assert h1 == h2


def test_report_model_to_json() -> None:
    """Report model validates and serializes cleanly to JSON."""
    policy = load_policy_from_yaml(FULL_POLICY_YAML)
    report = Report(
        verdict="PASS",
        summary="All rules passed.",
        overall=OverallResult(metric="f1", baseline=0.9, candidate=0.91, delta=0.01, n=1000),
        rules=[
            RuleResult(
                id="overall-no-regression", type="overall_delta", status="pass", message="OK"
            )
        ],
        slices=[],
        latency=None,
        data_quality=DataQualitySummary(rows=1000, rows_with_label=1000, excluded_null_labels=0),
        effective_policy=policy.model_dump(mode="json"),
        meta=ReportMeta(
            tool_version="0.1.0",
            data_hash="sha256:abc",
            policy_hash=compute_policy_hash(policy),
            random_seed=1234,
            slices_tested=0,
            slices_skipped_low_support=0,
            runtime_seconds=0.1,
            created_at="2026-01-01T00:00:00Z",
        ),
    )
    payload = report.to_json()
    assert '"report_version": 1' in payload
    assert '"verdict": "PASS"' in payload

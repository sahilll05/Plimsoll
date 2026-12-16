"""Unit and integration tests for end-to-end run_check pipeline and report renderers."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from examples.generate_synthetic import SyntheticConfig, generate_synthetic_data

from releasegate import load_policy_from_yaml, run_check
from releasegate.core.report import MAX_MARKDOWN_CHARS


def test_run_check_determinism_pass_and_callbacks() -> None:
    """Same inputs + seed yield byte-identical JSON/MD/HTML (excluding timestamps/runtime)."""
    df, _ = generate_synthetic_data(
        SyntheticConfig(rows=1200, seed=42, inject_default_regression=False)
    )
    policy = load_policy_from_yaml(
        """
        data:
          columns:
            id: txn_id
            label: label
            baseline_pred: baseline_pred
            candidate_pred: candidate_pred
          exclude_features: [txn_id]
        metric: f1
        slicing:
          min_slice_support: 150
        statistics:
          bootstrap_resamples: 200
          random_seed: 7
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.02
          - id: slices
            type: slice_delta
            max_regression: 0.05
        """
    )
    stages: list[tuple[str, int]] = []
    r1 = run_check(df, policy, progress_callback=lambda s, p: stages.append((s, p)))
    r2 = run_check(df, policy, seed=7)

    assert r1.verdict == "PASS"
    assert [s for s, _ in stages] == ["loading", "slicing", "testing", "reporting", "reporting"]
    assert stages[-1][1] == 100

    d1 = json.loads(r1.to_json())
    d2 = json.loads(r2.to_json())
    d1["meta"]["created_at"] = d2["meta"]["created_at"] = "FIXED"
    d1["meta"]["runtime_seconds"] = d2["meta"]["runtime_seconds"] = 0.0
    assert d1 == d2
    assert r1.effective_policy["metric"] == "f1"

    md1 = r1.to_markdown()
    assert md1.startswith("<!-- releasegate-report -->")
    assert len(md1) < 60_000
    html1 = r1.to_html()
    assert "<!DOCTYPE html>" in html1
    assert "<svg" in html1
    assert "http://" not in html1 and "https://" not in html1


def test_run_check_no_label_disagreement_mode() -> None:
    """No-label mode computes Wilson disagreement CIs and caps verdict at WARN."""
    df, _ = generate_synthetic_data(SyntheticConfig(rows=1000, seed=10))
    df_nolabel = df.drop(columns=["label"])
    policy = load_policy_from_yaml(
        """
        data:
          columns:
            id: txn_id
            label: null
            baseline_pred: baseline_pred
            candidate_pred: candidate_pred
          exclude_features: [txn_id]
        slicing:
          min_slice_support: 150
        rules:
          - id: disagree
            type: disagreement_rate
            max_rate: 0.01
        """
    )
    report = run_check(df_nolabel, policy)
    assert report.verdict == "WARN"
    assert "Weaker evidence: no ground truth." in report.summary
    assert report.overall.baseline is None
    assert report.overall.disagreement_rate is not None
    assert "Weaker evidence: no ground truth." in report.to_markdown()


def test_run_check_auc_regression_and_xss_escaping() -> None:
    """Covers AUC, regression RMSE, and strict HTML/Markdown escaping of user strings."""
    rng = np.random.default_rng(33)
    n = 600
    df = pd.DataFrame(
        {
            "region": rng.choice(["<script>alert(1)</script>", "EU|NA"], size=n),
            "label": rng.integers(0, 2, size=n),
            "baseline_pred": rng.integers(0, 2, size=n),
            "candidate_pred": rng.integers(0, 2, size=n),
            "baseline_score": rng.uniform(0.1, 0.9, size=n),
            "candidate_score": rng.uniform(0.1, 0.9, size=n),
        }
    )
    pol_auc = load_policy_from_yaml(
        """
        metric: auc
        slicing:
          min_slice_support: 150
        statistics:
          bootstrap_resamples: 150
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.5
        """
    )
    rep = run_check(df, pol_auc)
    md = rep.to_markdown()
    html_out = rep.to_html()

    assert "<script>alert(1)</script>" not in md
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in md
    assert "EU\\|NA" in md
    assert "<script>alert(1)</script>" not in html_out
    assert "\\u003cscript\\u003ealert(1)\\u003c/script\\u003e" in html_out

    # Regression RMSE run
    df_reg = pd.DataFrame(
        {
            "region": rng.choice(["NA", "EU"], size=n),
            "label": rng.normal(10.0, 2.0, size=n),
            "baseline_pred": rng.normal(10.0, 2.0, size=n),
            "candidate_pred": rng.normal(10.0, 3.0, size=n),
        }
    )
    pol_reg = load_policy_from_yaml(
        """
        data:
          task: regression
        metric: rmse
        slicing:
          min_slice_support: 150
        statistics:
          bootstrap_resamples: 150
        rules:
          - id: overall
            type: overall_delta
            min_delta: -5.0
        """
    )
    rep_reg = run_check(df_reg, pol_reg)
    assert rep_reg.overall.metric == "rmse"
    assert len(rep_reg.to_markdown()) <= MAX_MARKDOWN_CHARS

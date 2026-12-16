"""Golden report test on examples/fraud_demo."""

from __future__ import annotations

import json
from pathlib import Path

from releasegate import run_check


def test_fraud_demo_matches_golden_report() -> None:
    """Full run on examples/fraud_demo equals committed golden JSON minus volatile fields."""
    demo_dir = Path("examples/fraud_demo")
    report = run_check(demo_dir / "preds.csv", demo_dir / "policy.yaml")

    actual = json.loads(report.to_json())
    actual["meta"]["created_at"] = "GOLDEN"
    actual["meta"]["runtime_seconds"] = 0.0

    expected = json.loads((demo_dir / "expected_report.json").read_text(encoding="utf-8"))
    assert actual == expected
    assert report.verdict == "FAIL"

    md = report.to_markdown()
    html_out = report.to_html()
    assert "<!-- releasegate-report -->" in md
    assert "FAIL" in md
    assert "Verdict: FAIL" in html_out

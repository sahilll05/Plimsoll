"""Fast smoke tests verifying experiment scripts run cleanly without regressions."""

from __future__ import annotations

from pathlib import Path

from experiments.baseline_comparison import run_baseline_comparison
from experiments.detection_recall import run_detection_recall
from experiments.null_false_positive import run_null_false_positive


def test_experiments_smoke(tmp_path: Path) -> None:
    """Experiments execute end-to-end with tiny iteration counts into tmp_path."""
    recall_rows = run_detection_recall(trials=2, out_dir=tmp_path)
    assert len(recall_rows) == 16
    assert (tmp_path / "detection_recall.csv").exists()
    assert (tmp_path / "detection_recall.svg").exists()

    null_summary = run_null_false_positive(n_sims=20, tolerance=0.10, out_dir=tmp_path)
    assert null_summary["bh_false_fail_rate"] <= 0.15
    assert (tmp_path / "null_false_positive.json").exists()

    comp_summary = run_baseline_comparison(n_runs=2, out_dir=tmp_path)
    assert comp_summary["releasegate_bad_candidates_caught"] >= 1
    assert (tmp_path / "baseline_comparison.csv").exists()

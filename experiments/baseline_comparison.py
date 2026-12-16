"""Experiment 16.2(3): Naive overall-metric gate vs. ReleaseGate slice gate."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from examples.generate_synthetic import SyntheticConfig, generate_synthetic_data

from releasegate import load_policy_from_yaml, run_check


def run_baseline_comparison(
    *,
    n_runs: int = 10,
    rows: int = 8000,
    seed: int = 500,
    out_dir: Path = Path("experiments/results"),
) -> dict[str, Any]:
    """Compare naive overall-only gating against ReleaseGate with slice discovery."""
    policy = load_policy_from_yaml(
        """
        data:
          columns:
            id: txn_id
            label: label
            baseline_pred: baseline_pred
            candidate_pred: candidate_pred
          exclude_features: [txn_id]
        metric: accuracy
        slicing:
          max_depth: 2
          min_slice_support: 150
          numeric_bins: 4
        statistics:
          alpha: 0.05
          bootstrap_resamples: 300
          random_seed: 1234
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.005
          - id: slices
            type: slice_delta
            max_regression: 0.02
        """
    )

    records: list[dict[str, Any]] = []
    for scenario, inject in [("injected_regression", True), ("clean_candidate", False)]:
        for i in range(n_runs):
            s = seed + (0 if inject else 1000) + i
            df, _ = generate_synthetic_data(
                SyntheticConfig(rows=rows, seed=s, inject_default_regression=inject)
            )
            rep = run_check(df, policy, seed=s)
            naive_verdict = "PASS" if (rep.overall.delta or 0.0) >= -0.005 else "FAIL"
            records.append(
                {
                    "scenario": scenario,
                    "seed": s,
                    "overall_delta": round(rep.overall.delta or 0.0, 4),
                    "naive_overall_verdict": naive_verdict,
                    "releasegate_verdict": rep.verdict,
                }
            )

    bad_runs = [r for r in records if r["scenario"] == "injected_regression"]
    clean_runs = [r for r in records if r["scenario"] == "clean_candidate"]
    naive_caught = sum(1 for r in bad_runs if r["naive_overall_verdict"] == "FAIL")
    rg_caught = sum(1 for r in bad_runs if r["releasegate_verdict"] == "FAIL")
    clean_passed = sum(1 for r in clean_runs if r["releasegate_verdict"] == "PASS")

    summary = {
        "n_runs_per_scenario": n_runs,
        "naive_bad_candidates_caught": naive_caught,
        "releasegate_bad_candidates_caught": rg_caught,
        "releasegate_clean_candidates_passed": clean_passed,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "baseline_comparison.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "scenario",
                "seed",
                "overall_delta",
                "naive_overall_verdict",
                "releasegate_verdict",
            ],
        )
        writer.writeheader()
        writer.writerows(records)

    (out_dir / "baseline_comparison.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    assert rg_caught > naive_caught
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(run_baseline_comparison(n_runs=args.runs), indent=2))


if __name__ == "__main__":
    main()

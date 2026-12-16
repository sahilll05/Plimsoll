"""Run all validation experiments (PROJECT_DETAIL §16.2)."""

from __future__ import annotations

import argparse

from experiments.baseline_comparison import run_baseline_comparison
from experiments.detection_recall import run_detection_recall
from experiments.null_false_positive import run_null_false_positive


def main() -> None:
    """Execute detection recall, null false-positive, and baseline comparison suites."""
    parser = argparse.ArgumentParser(description="Run ReleaseGate validation experiments.")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Run reduced-iteration nightly CI variant.",
    )
    args = parser.parse_args()

    recall_trials = 6 if args.fast else 20
    null_sims = 100 if args.fast else 500
    comp_runs = 4 if args.fast else 10

    print("1/3 Running detection recall experiment...")
    run_detection_recall(trials=recall_trials)

    print("2/3 Running null false-positive experiment...")
    null_res = run_null_false_positive(n_sims=null_sims)
    print(
        f"   BH false-FAIL rate: {null_res['bh_false_fail_rate']:.4f} "
        f"(unadjusted: {null_res['unadjusted_false_fail_rate']:.4f})"
    )

    print("3/3 Running baseline comparison experiment...")
    comp_res = run_baseline_comparison(n_runs=comp_runs)
    print(
        f"   Caught bad candidates: naive={comp_res['naive_bad_candidates_caught']}/{comp_runs}, "
        f"ReleaseGate={comp_res['releasegate_bad_candidates_caught']}/{comp_runs}"
    )


if __name__ == "__main__":
    main()

"""Experiment 16.2(2): Null false-positive rate with vs. without BH-FDR."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from releasegate import load_policy_from_yaml
from releasegate.core.metrics import paired_correctness_counts
from releasegate.core.policy import classify_slice
from releasegate.core.slicing import generate_slices
from releasegate.core.stats import benjamini_hochberg, mcnemar_exact_one_sided


def run_null_false_positive(
    *,
    n_sims: int = 500,
    rows_per_sim: int = 4000,
    alpha: float = 0.05,
    max_regression: float = 0.02,
    tolerance: float = 0.03,
    seed: int = 777,
    out_dir: Path = Path("experiments/results"),
) -> dict[str, Any]:
    """Simulate identical models with symmetric noise; verify BH false-FAIL <= alpha + tol."""
    rng = np.random.default_rng(seed)
    policy = load_policy_from_yaml(
        f"""
        metric: accuracy
        slicing:
          max_depth: 2
          min_slice_support: 200
          numeric_bins: 4
        statistics:
          alpha: {alpha}
          bootstrap_resamples: 200
          random_seed: {seed}
        rules:
          - id: slice-regression
            type: slice_delta
            max_regression: {max_regression}
        """
    )

    # Fixed feature table so slicing structure mirrors production traffic across simulations.
    features = pd.DataFrame(
        {
            "region": rng.choice(["NA", "EU", "APAC", "LATAM"], size=rows_per_sim),
            "segment": rng.choice(["consumer", "smb", "enterprise"], size=rows_per_sim),
            "amount": rng.uniform(10.0, 1000.0, size=rows_per_sim),
        }
    )
    slices = generate_slices(
        features,
        policy.slicing,
        feature_columns=["region", "segment", "amount"],
    )

    bh_fails = 0
    unadjusted_fails = 0
    for _ in range(n_sims):
        y = rng.integers(0, 2, size=rows_per_sim)
        base_ok = rng.random(rows_per_sim) < 0.90
        # Identical marginal accuracy: symmetric independent swaps around baseline.
        cand_ok = base_ok.copy()
        flip = rng.random(rows_per_sim) < 0.08
        # Under H0, both models share the same 0.90 marginal accuracy so
        # P(base=1, cand=0) == P(base=0, cand=1) exactly.
        disagree_idx = np.flatnonzero(flip)
        cand_ok[disagree_idx] = rng.random(disagree_idx.shape[0]) < 0.90

        base_pred = np.where(base_ok, y, 1 - y)
        cand_pred = np.where(cand_ok, y, 1 - y)

        deltas = []
        raw_ps = []
        for slc in slices:
            ys = y[slc.mask]
            bs = base_pred[slc.mask]
            cs = cand_pred[slc.mask]
            b_cnt, c_cnt = paired_correctness_counts(ys, bs, cs)
            deltas.append(float(np.mean(cs == ys) - np.mean(bs == ys)))
            raw_ps.append(mcnemar_exact_one_sided(b_cnt, c_cnt))

        adj_ps = benjamini_hochberg(raw_ps)
        if any(
            classify_slice(
                deltas[i],
                float(adj_ps[i]),
                slices[i].n,
                max_regression=max_regression,
                min_slice_support=policy.slicing.min_slice_support,
                alpha=alpha,
            )
            == "regression"
            for i in range(len(slices))
        ):
            bh_fails += 1

        if any(deltas[i] <= -max_regression and raw_ps[i] < alpha for i in range(len(slices))):
            unadjusted_fails += 1

    bh_rate = bh_fails / n_sims
    unadj_rate = unadjusted_fails / n_sims
    summary = {
        "n_sims": n_sims,
        "rows_per_sim": rows_per_sim,
        "slices_tested_per_sim": len(slices),
        "alpha": alpha,
        "tolerance": tolerance,
        "bh_false_fail_count": bh_fails,
        "bh_false_fail_rate": round(bh_rate, 4),
        "unadjusted_false_fail_count": unadjusted_fails,
        "unadjusted_false_fail_rate": round(unadj_rate, 4),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "null_false_positive.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    with (out_dir / "null_false_positive.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["method", "n_sims", "false_fails", "false_fail_rate"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "method": "benjamini_hochberg",
                "n_sims": n_sims,
                "false_fails": bh_fails,
                "false_fail_rate": summary["bh_false_fail_rate"],
            }
        )
        writer.writerow(
            {
                "method": "unadjusted_raw_p",
                "n_sims": n_sims,
                "false_fails": unadjusted_fails,
                "false_fail_rate": summary["unadjusted_false_fail_rate"],
            }
        )

    assert (
        bh_rate <= alpha + tolerance
    ), f"BH false-FAIL rate {bh_rate:.4f} exceeded alpha+tol={alpha + tolerance:.4f}"
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sims", type=int, default=500)
    args = parser.parse_args()
    summary = run_null_false_positive(n_sims=args.sims)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

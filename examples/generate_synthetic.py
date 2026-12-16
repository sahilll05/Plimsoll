"""Deterministic synthetic prediction-log generator with failure-slice injection.

Generates paired baseline/candidate prediction logs (CSV) alongside a
``truth.json`` manifest recording exact injected slice definitions and effects.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class InjectedSlice:
    """Specification of a synthetic regression slice to inject."""

    definition: str
    effect: float
    mask_fn: Callable[[pd.DataFrame], pd.Series]


@dataclass(frozen=True)
class SyntheticConfig:
    """Parameters controlling synthetic prediction-log generation."""

    rows: int = 10_000
    base_accuracy: float = 0.91
    candidate_accuracy: float = 0.925
    positive_rate: float = 0.25
    latency_base_ms: float = 42.0
    latency_shift_ms: float = 5.0
    noise: float = 0.02
    seed: int = 1234
    inject_default_regression: bool = True


def default_fraud_regression_slice() -> InjectedSlice:
    """Default APAC high-amount regression slice matching PROJECT_DETAIL §2."""
    return InjectedSlice(
        definition="region == 'APAC' AND amount > 500",
        effect=-0.06,
        mask_fn=lambda df: (df["region"] == "APAC") & (df["amount"] > 500.0),
    )


def generate_synthetic_data(
    config: SyntheticConfig | None = None,
    *,
    injected_slices: list[InjectedSlice] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Generate a deterministic paired prediction log and ground-truth metadata.

    Args:
        config: Generation configuration. Uses sensible defaults when ``None``.
        injected_slices: Optional list of custom :class:`InjectedSlice` objects.
            If ``None`` and ``config.inject_default_regression`` is True, injects
            ``region == 'APAC' AND amount > 500`` with a -6 pp accuracy drop.

    Returns:
        Tuple of ``(dataframe, truth_dict)``.
    """
    cfg = config or SyntheticConfig()
    rng = np.random.default_rng(cfg.seed)

    regions = rng.choice(["NA", "EU", "APAC", "LATAM"], size=cfg.rows, p=[0.35, 0.30, 0.25, 0.10])
    segments = rng.choice(["consumer", "smb", "enterprise"], size=cfg.rows, p=[0.60, 0.25, 0.15])
    devices = rng.choice(["mobile", "desktop", "api"], size=cfg.rows, p=[0.50, 0.35, 0.15])
    amounts = np.round(np.exp(rng.normal(loc=5.4, scale=0.95, size=cfg.rows)), 2)
    account_age_days = rng.integers(1, 2000, size=cfg.rows)

    features_df = pd.DataFrame(
        {
            "txn_id": [f"tx_{i:06d}" for i in range(cfg.rows)],
            "region": regions,
            "segment": segments,
            "device": devices,
            "amount": amounts,
            "account_age_days": account_age_days,
        }
    )

    y_true = rng.binomial(1, cfg.positive_rate, size=cfg.rows)

    # Paired baseline and candidate correctness probabilities per row.
    base_correct = rng.random(cfg.rows) < cfg.base_accuracy
    cand_prob = np.full(cfg.rows, cfg.candidate_accuracy, dtype=np.float64)

    slices_to_apply: list[InjectedSlice]
    if injected_slices is not None:
        slices_to_apply = injected_slices
    elif cfg.inject_default_regression:
        slices_to_apply = [default_fraud_regression_slice()]
    else:
        slices_to_apply = []

    truth_slices: list[dict[str, Any]] = []
    for slc in slices_to_apply:
        mask = slc.mask_fn(features_df).to_numpy(dtype=bool)
        # Apply regression relative to baseline accuracy inside the slice.
        target_acc = float(np.clip(cfg.base_accuracy + slc.effect, 0.01, 0.99))
        cand_prob[mask] = target_acc
        truth_slices.append(
            {
                "definition": slc.definition,
                "injected_effect": slc.effect,
                "support": int(np.sum(mask)),
                "target_candidate_accuracy": target_acc,
            }
        )

    # Paired correlation: start from baseline correctness and apply targeted flips
    # so models share row-level difficulty rather than independent coin flips.
    cand_correct = base_correct.copy()
    improve_mask = cand_prob > cfg.base_accuracy
    if np.any(improve_mask):
        gain_prob = np.clip(
            (cand_prob[improve_mask] - cfg.base_accuracy) / max(1e-6, 1.0 - cfg.base_accuracy),
            0.0,
            1.0,
        )
        flip_to_right = (~base_correct[improve_mask]) & (
            rng.random(int(np.sum(improve_mask))) < gain_prob
        )
        idx_imp = np.flatnonzero(improve_mask)[flip_to_right]
        cand_correct[idx_imp] = True

    regress_mask = cand_prob < cfg.base_accuracy
    if np.any(regress_mask):
        drop_prob = np.clip(
            (cfg.base_accuracy - cand_prob[regress_mask]) / max(1e-6, cfg.base_accuracy),
            0.0,
            1.0,
        )
        flip_to_wrong = base_correct[regress_mask] & (
            rng.random(int(np.sum(regress_mask))) < drop_prob
        )
        idx_reg = np.flatnonzero(regress_mask)[flip_to_wrong]
        cand_correct[idx_reg] = False

    # Small symmetric paired disagreement noise
    noise_flip = rng.random(cfg.rows) < (cfg.noise * 0.25)
    cand_correct[noise_flip] = ~cand_correct[noise_flip]

    baseline_pred = np.where(base_correct, y_true, 1 - y_true)
    candidate_pred = np.where(cand_correct, y_true, 1 - y_true)

    # Generate calibrated scores consistent with predictions plus noise.
    base_raw_score = np.where(
        baseline_pred == 1,
        rng.uniform(0.60, 0.98, size=cfg.rows),
        rng.uniform(0.02, 0.40, size=cfg.rows),
    )
    cand_raw_score = np.where(
        candidate_pred == 1,
        rng.uniform(0.60, 0.98, size=cfg.rows),
        rng.uniform(0.02, 0.40, size=cfg.rows),
    )
    baseline_score = np.round(np.clip(base_raw_score + rng.normal(0, cfg.noise, cfg.rows), 0, 1), 4)
    candidate_score = np.round(
        np.clip(cand_raw_score + rng.normal(0, cfg.noise, cfg.rows), 0, 1), 4
    )

    base_latency = np.round(
        np.maximum(1.0, rng.lognormal(mean=np.log(cfg.latency_base_ms), sigma=0.35, size=cfg.rows)),
        2,
    )
    cand_latency = np.round(
        np.maximum(
            1.0,
            base_latency + cfg.latency_shift_ms + rng.normal(0.0, 2.0, size=cfg.rows),
        ),
        2,
    )

    df = features_df.copy()
    df["label"] = y_true
    df["baseline_pred"] = baseline_pred
    df["candidate_pred"] = candidate_pred
    df["baseline_score"] = baseline_score
    df["candidate_score"] = candidate_score
    df["baseline_latency_ms"] = base_latency
    df["candidate_latency_ms"] = cand_latency

    # Compute realized empirical slice deltas for truth.json.
    for idx, slc in enumerate(slices_to_apply):
        mask = slc.mask_fn(features_df).to_numpy(dtype=bool)
        if np.any(mask):
            b_acc = float(np.mean(baseline_pred[mask] == y_true[mask]))
            c_acc = float(np.mean(candidate_pred[mask] == y_true[mask]))
            truth_slices[idx]["realized_baseline_accuracy"] = round(b_acc, 4)
            truth_slices[idx]["realized_candidate_accuracy"] = round(c_acc, 4)
            truth_slices[idx]["realized_delta"] = round(c_acc - b_acc, 4)

    truth: dict[str, Any] = {
        "seed": cfg.seed,
        "rows": cfg.rows,
        "realized_overall_baseline_accuracy": round(float(np.mean(baseline_pred == y_true)), 4),
        "realized_overall_candidate_accuracy": round(float(np.mean(candidate_pred == y_true)), 4),
        "injected_slices": truth_slices,
        "expected_verdict": "FAIL" if any(s.effect <= -0.02 for s in slices_to_apply) else "PASS",
    }
    return df, truth


def write_synthetic_bundle(
    out_dir: str | Path,
    config: SyntheticConfig | None = None,
    *,
    injected_slices: list[InjectedSlice] | None = None,
) -> tuple[Path, Path]:
    """Write ``preds.csv`` and ``truth.json`` to ``out_dir``."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    df, truth = generate_synthetic_data(config, injected_slices=injected_slices)
    data_path = target / "preds.csv"
    truth_path = target / "truth.json"
    df.to_csv(data_path, index=False)
    truth_path.write_text(json.dumps(truth, indent=2) + "\n", encoding="utf-8")
    return data_path, truth_path


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate synthetic ReleaseGate prediction logs.")
    parser.add_argument("--rows", type=int, default=10_000)
    parser.add_argument("--base-accuracy", type=float, default=0.91)
    parser.add_argument("--candidate-accuracy", type=float, default=0.925)
    parser.add_argument("--latency-shift-ms", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--no-regression", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path("demo-data"))
    return parser


def main() -> None:
    """CLI entrypoint for standalone synthetic data generation."""
    args = _build_arg_parser().parse_args()
    cfg = SyntheticConfig(
        rows=args.rows,
        base_accuracy=args.base_accuracy,
        candidate_accuracy=args.candidate_accuracy,
        latency_shift_ms=args.latency_shift_ms,
        seed=args.seed,
        inject_default_regression=not args.no_regression,
    )
    data_path, truth_path = write_synthetic_bundle(args.out_dir, cfg)
    print(f"Wrote {data_path} and {truth_path}")


if __name__ == "__main__":
    main()

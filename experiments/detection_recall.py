"""Experiment 16.2(1): Detection recall across slice size and regression effect."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

import numpy as np
from examples.generate_synthetic import InjectedSlice, SyntheticConfig, generate_synthetic_data

from releasegate import load_policy_from_yaml, run_check


def run_detection_recall(
    *,
    trials: int = 20,
    seed: int = 2026,
    out_dir: Path = Path("experiments/results"),
) -> list[dict[str, Any]]:
    """Measure regression detection recall across (slice_size, effect) combinations."""
    sizes = [250, 500, 1000, 2000]
    effects = [-0.03, -0.05, -0.08, -0.12]
    total_rows = 8000

    rows: list[dict[str, Any]] = []
    for s_idx, target_size in enumerate(sizes):
        for e_idx, effect in enumerate(effects):
            detected = 0
            for t in range(trials):
                run_seed = seed + s_idx * 1000 + e_idx * 100 + t
                # Construct a deterministic feature column 'target_cohort' of exact target_size
                rng = np.random.default_rng(run_seed)
                cohort_mask = np.zeros(total_rows, dtype=bool)
                chosen = rng.choice(total_rows, size=target_size, replace=False)
                cohort_mask[chosen] = True

                cfg = SyntheticConfig(
                    rows=total_rows,
                    base_accuracy=0.91,
                    candidate_accuracy=0.925,
                    noise=0.01,
                    seed=run_seed,
                    inject_default_regression=False,
                )
                df, _ = generate_synthetic_data(cfg)
                df["cohort"] = np.where(cohort_mask, "target", "other")

                # Inject paired regression specifically on cohort == 'target'
                y = df["label"].to_numpy()
                base_ok = df["baseline_pred"].to_numpy() == y
                cand_ok = base_ok.copy()
                drop_prob = min(1.0, abs(effect) / cfg.base_accuracy)
                flip = cohort_mask & base_ok & (rng.random(total_rows) < drop_prob)
                cand_ok[flip] = False
                df["candidate_pred"] = np.where(cand_ok, y, 1 - y)

                # Dummy slice check via InjectedSlice spec name
                _ = InjectedSlice(
                    definition="cohort == 'target'",
                    effect=effect,
                    mask_fn=lambda frame: frame["cohort"] == "target",
                )
                policy = load_policy_from_yaml(
                    f"""
                    data:
                      columns:
                        id: txn_id
                        label: label
                        baseline_pred: baseline_pred
                        candidate_pred: candidate_pred
                      slice_features: [cohort, region, segment]
                    metric: accuracy
                    slicing:
                      max_depth: 1
                      min_slice_support: 200
                    statistics:
                      alpha: 0.05
                      bootstrap_resamples: 200
                      random_seed: {run_seed}
                    rules:
                      - id: slice-reg
                        type: slice_delta
                        max_regression: 0.02
                    """
                )
                report = run_check(df, policy)
                target_hit = any(
                    slc.definition == "cohort == 'target'" and slc.classification == "regression"
                    for slc in report.slices
                )
                if target_hit:
                    detected += 1

            recall = detected / trials
            rows.append(
                {
                    "slice_size": target_size,
                    "effect": effect,
                    "trials": trials,
                    "detected": detected,
                    "recall": round(recall, 4),
                }
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "detection_recall.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["slice_size", "effect", "trials", "detected", "recall"]
        )
        writer.writeheader()
        writer.writerows(rows)

    svg_path = out_dir / "detection_recall.svg"
    svg_path.write_text(_render_power_svg(rows, sizes, effects), encoding="utf-8")

    # Sanity assertion: strong signals on large slices must be reliably detected
    strong = [r for r in rows if r["slice_size"] >= 1000 and r["effect"] <= -0.08]
    assert all(r["recall"] >= 0.85 for r in strong), f"Power regression detected: {strong}"
    return rows


def _render_power_svg(rows: list[dict[str, Any]], sizes: list[int], effects: list[float]) -> str:
    w, h = 640, 360
    pad_l, pad_r, pad_t, pad_b = 60, 140, 35, 45
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    colors = ["#94a3b8", "#3b82f6", "#f59e0b", "#dc2626"]
    min_s, max_s = min(sizes), max(sizes)

    def x_pos(sz: int) -> float:
        return pad_l + ((sz - min_s) / max(1, max_s - min_s)) * pw

    def y_pos(rec: float) -> float:
        return pad_t + (1.0 - rec) * ph

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w / 2:.0f}" y="20" text-anchor="middle" font-family="sans-serif" '
        'font-size="14" font-weight="bold">ReleaseGate Detection Recall (Power Curve)</text>',
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{h - pad_b}" stroke="#334155"/>',
        f'<line x1="{pad_l}" y1="{h - pad_b}" x2="{w - pad_r}" y2="{h - pad_b}" stroke="#334155"/>',
    ]
    for tick in [0.0, 0.25, 0.5, 0.75, 1.0]:
        yt = y_pos(tick)
        parts.append(
            f'<text x="{pad_l - 8}" y="{yt + 4:.1f}" text-anchor="end" font-size="10" '
            f'font-family="sans-serif">{tick:.2f}</text>'
        )
    for sz in sizes:
        xt = x_pos(sz)
        parts.append(
            f'<text x="{xt:.1f}" y="{h - pad_b + 16}" text-anchor="middle" font-size="10" '
            f'font-family="sans-serif">n={sz}</text>'
        )

    for idx, eff in enumerate(effects):
        pts = [r for r in rows if r["effect"] == eff]
        pts.sort(key=lambda r: r["slice_size"])
        poly = " ".join(f"{x_pos(r['slice_size']):.1f},{y_pos(r['recall']):.1f}" for r in pts)
        col = colors[idx % len(colors)]
        parts.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.2" points="{poly}"/>')
        for r in pts:
            parts.append(
                f'<circle cx="{x_pos(r["slice_size"]):.1f}" cy="{y_pos(r["recall"]):.1f}" '
                f'r="3.5" fill="{col}"/>'
            )
        ly = pad_t + 16 + idx * 20
        parts.append(
            f'<line x1="{w - pad_r + 12}" y1="{ly}" x2="{w - pad_r + 30}" y2="{ly}" '
            f'stroke="{col}" stroke-width="2.5"/>'
            f'<text x="{w - pad_r + 36}" y="{ly + 4}" font-size="11" '
            f'font-family="sans-serif">{eff * 100:.0f} pp</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=20)
    args = parser.parse_args()
    rows = run_detection_recall(trials=args.trials)
    print(f"Completed detection recall experiment ({len(rows)} grid cells).")


if __name__ == "__main__":
    main()

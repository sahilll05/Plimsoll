"""End-to-end ReleaseGate evaluation pipeline and Markdown/HTML report renderers.

Renderers consume only the serialized :class:`Report` model and never
recompute metrics or statistics.
"""

from __future__ import annotations

import html
import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy.stats import binomtest  # type: ignore[import-untyped]

from releasegate.core.errors import ComputationError
from releasegate.core.loader import load_dataset
from releasegate.core.metrics import (
    accuracy_score,
    compute_overall_metrics,
    is_higher_better,
    make_metric_fn,
    paired_correctness_counts,
)
from releasegate.core.policy import (
    build_protected_limits_map,
    classify_slice,
    decide_verdict,
    evaluate_rules,
)
from releasegate.core.schema import (
    DataQualitySummary,
    Dataset,
    LatencyResult,
    OverallResult,
    Policy,
    Report,
    ReportMeta,
    RuleResult,
    SliceDeltaRule,
    SliceResult,
    compute_policy_hash,
    load_policy,
)
from releasegate.core.slicing import generate_slices_with_stats
from releasegate.core.stats import (
    benjamini_hochberg,
    derive_slice_seed,
    latency_p95_summary,
    mcnemar_exact_one_sided,
    paired_bootstrap_delta,
    wilson_interval,
)

if TYPE_CHECKING:
    import pandas as pd

TOOL_VERSION = "0.1.0"
MAX_MARKDOWN_CHARS = 58_000
ProgressCallback = Callable[[str, int], None]


def _notify(cb: ProgressCallback | None, stage: str, pct: int) -> None:
    if cb is not None:
        cb(stage, pct)


def _escape_md_cell(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\r\n", " ")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _build_summary(
    verdict: str,
    rule_results: list[RuleResult],
    *,
    has_label: bool,
) -> str:
    failed = [r for r in rule_results if r.status == "fail"]
    warned = [r for r in rule_results if r.status == "warn"]
    parts: list[str] = []
    if failed:
        names = ", ".join(r.id for r in failed)
        parts.append(f"{len(failed)} rule(s) failed ({names})")
    elif warned:
        names = ", ".join(r.id for r in warned)
        parts.append(f"{len(warned)} rule(s) warned ({names})")
    else:
        parts.append(f"All {len(rule_results)} rule(s) passed")

    if not has_label:
        parts.append("Weaker evidence: no ground truth.")

    return f"{verdict}: " + "; ".join(parts)


def _evaluate_labeled_slices(
    dataset: Dataset,
    eval_df: pd.DataFrame,
    policy: Policy,
    protected_wheres: list[str],
    protected_limits: dict[str, float],
) -> tuple[list[SliceResult], int]:
    resolved = dataset.meta.resolved_columns
    label_col = resolved["label"]
    base_col = resolved["baseline_pred"]
    cand_col = resolved["candidate_pred"]
    assert label_col is not None and base_col is not None and cand_col is not None

    y_all = eval_df[label_col].to_numpy()
    if policy.metric == "auc":
        b_score_col = resolved["baseline_score"]
        c_score_col = resolved["candidate_score"]
        assert b_score_col is not None and c_score_col is not None
        base_all = eval_df[b_score_col].to_numpy()
        cand_all = eval_df[c_score_col].to_numpy()
    else:
        base_all = eval_df[base_col].to_numpy()
        cand_all = eval_df[cand_col].to_numpy()

    higher = is_higher_better(policy.metric)
    metric_fn = make_metric_fn(
        policy.metric,
        average=policy.average,
        positive_label=policy.data.positive_label,
    )
    seed = policy.statistics.random_seed
    n_resamples = policy.statistics.bootstrap_resamples

    slice_gen = generate_slices_with_stats(
        eval_df,
        policy.slicing,
        feature_columns=dataset.feature_columns,
        protected_wheres=protected_wheres,
    )

    raw_rows: list[dict[str, Any]] = []
    for slc in slice_gen.slices:
        y_s = y_all[slc.mask]
        b_s = base_all[slc.mask]
        c_s = cand_all[slc.mask]
        slice_rng = np.random.default_rng(derive_slice_seed(seed, slc.id))

        b_cnt: int | None = None
        c_cnt: int | None = None
        baseline_val: float | None = None
        candidate_val: float | None = None
        delta_val: float | None = None
        ci95: tuple[float, float] | None = None
        p_raw = 1.0
        test_name = "paired_bootstrap"

        try:
            baseline_val = metric_fn(y_s, b_s)
            candidate_val = metric_fn(y_s, c_s)
            if policy.metric == "accuracy":
                b_cnt, c_cnt = paired_correctness_counts(y_s, b_s, c_s)
                p_raw = mcnemar_exact_one_sided(b_cnt, c_cnt)
                boot = paired_bootstrap_delta(
                    y_s,
                    b_s,
                    c_s,
                    accuracy_score,
                    higher_is_better=True,
                    n_resamples=n_resamples,
                    rng=slice_rng,
                )
                delta_val = boot.delta
                ci95 = (boot.ci_low, boot.ci_high)
                test_name = "mcnemar_exact"
            else:
                boot = paired_bootstrap_delta(
                    y_s,
                    b_s,
                    c_s,
                    metric_fn,
                    higher_is_better=higher,
                    n_resamples=n_resamples,
                    rng=slice_rng,
                )
                delta_val = boot.delta
                ci95 = (boot.ci_low, boot.ci_high)
                p_raw = boot.p_one_sided
        except ComputationError:
            test_name = "insufficient_classes"
            p_raw = 1.0

        raw_rows.append(
            {
                "slice": slc,
                "baseline": baseline_val,
                "candidate": candidate_val,
                "delta": delta_val,
                "ci95": ci95,
                "p_raw": p_raw,
                "test": test_name,
                "b": b_cnt,
                "c": c_cnt,
            }
        )

    p_adj = benjamini_hochberg([r["p_raw"] for r in raw_rows])
    default_max_reg = _default_max_regression(policy)
    results: list[SliceResult] = []
    for idx, row in enumerate(raw_rows):
        slc = row["slice"]
        adj_p = float(p_adj[idx])
        limit = protected_limits.get(slc.id, default_max_reg)
        classification = classify_slice(
            row["delta"],
            adj_p,
            slc.n,
            max_regression=limit,
            min_slice_support=policy.slicing.min_slice_support,
            alpha=policy.statistics.alpha,
        )
        results.append(
            SliceResult(
                id=slc.id,
                definition=slc.definition,
                predicates=slc.predicates,
                depth=slc.depth,
                parents=slc.parents,
                n=slc.n,
                baseline=row["baseline"],
                candidate=row["candidate"],
                delta=row["delta"],
                ci95=row["ci95"],
                p_raw=float(row["p_raw"]),
                p_adjusted=adj_p,
                test=row["test"],
                b=row["b"],
                c=row["c"],
                classification=classification,
                exploratory=False,
                protected=slc.protected,
            )
        )

    results.sort(key=lambda s: (s.delta if s.delta is not None else 999.0, s.p_adjusted, s.id))
    return results, slice_gen.skipped_low_support


def _evaluate_disagreement_slices(
    dataset: Dataset,
    policy: Policy,
    overall_disagree_rate: float,
    protected_wheres: list[str],
) -> tuple[list[SliceResult], int]:
    resolved = dataset.meta.resolved_columns
    base_col = resolved["baseline_pred"]
    cand_col = resolved["candidate_pred"]
    assert base_col is not None and cand_col is not None

    disagree_all = (dataset.df[base_col] != dataset.df[cand_col]).to_numpy(dtype=bool)
    slice_gen = generate_slices_with_stats(
        dataset.df,
        policy.slicing,
        feature_columns=dataset.feature_columns,
        protected_wheres=protected_wheres,
    )

    raw_rows: list[dict[str, Any]] = []
    for slc in slice_gen.slices:
        k = int(np.sum(disagree_all[slc.mask]))
        rate = k / slc.n
        lo, hi = wilson_interval(k, slc.n)
        if 0.0 < overall_disagree_rate < 1.0:
            p_raw = float(binomtest(k, slc.n, overall_disagree_rate, alternative="greater").pvalue)
        else:
            p_raw = 1.0
        raw_rows.append(
            {
                "slice": slc,
                "rate": rate,
                "ci95": (lo, hi),
                "p_raw": p_raw,
            }
        )

    p_adj = benjamini_hochberg([r["p_raw"] for r in raw_rows])
    results: list[SliceResult] = []
    for idx, row in enumerate(raw_rows):
        slc = row["slice"]
        adj_p = float(p_adj[idx])
        delta_vs_overall = overall_disagree_rate - float(row["rate"])
        classification = "suspected" if adj_p < policy.statistics.alpha else "ok"
        results.append(
            SliceResult(
                id=slc.id,
                definition=slc.definition,
                predicates=slc.predicates,
                depth=slc.depth,
                parents=slc.parents,
                n=slc.n,
                baseline=overall_disagree_rate,
                candidate=float(row["rate"]),
                delta=delta_vs_overall,
                ci95=row["ci95"],
                p_raw=float(row["p_raw"]),
                p_adjusted=adj_p,
                test="disagreement_binom",
                b=None,
                c=None,
                classification=classification,  # type: ignore[arg-type]
                exploratory=False,
                protected=slc.protected,
            )
        )
    results.sort(key=lambda s: (s.delta if s.delta is not None else 999.0, s.p_adjusted, s.id))
    return results, slice_gen.skipped_low_support


def _default_max_regression(policy: Policy) -> float:
    for rule in policy.rules:
        if isinstance(rule, SliceDeltaRule):
            return rule.max_regression
    return 0.02


def run_check(
    data: str | Path | bytes | pd.DataFrame,
    policy: Policy | str | Path,
    *,
    seed: int | None = None,
    max_cells: int | None = None,
    progress_callback: ProgressCallback | None = None,
) -> Report:
    """Run the full ReleaseGate evaluation pipeline and return a :class:`Report`.

    Args:
        data: Prediction log path (CSV/Parquet), CSV bytes, or DataFrame.
        policy: Validated :class:`Policy` or path to a YAML policy file.
        seed: Optional random seed override.
        max_cells: Optional memory guard cell limit (e.g. 2M in browser).
        progress_callback: Optional ``(stage, pct)`` progress listener.

    Returns:
        Deterministic :class:`Report` (only ``created_at`` and
        ``runtime_seconds`` vary across runs).
    """
    t0 = time.perf_counter()
    resolved_policy = load_policy(policy) if isinstance(policy, str | Path) else policy
    if seed is not None:
        resolved_policy = resolved_policy.model_copy(
            update={
                "statistics": resolved_policy.statistics.model_copy(update={"random_seed": seed})
            }
        )

    _notify(progress_callback, "loading", 10)
    dataset = load_dataset(data, resolved_policy, max_cells=max_cells)

    _notify(progress_callback, "slicing", 30)
    protected_wheres: list[str] = []
    protected_limits: dict[str, float] = {}
    for rule in resolved_policy.rules:
        if isinstance(rule, SliceDeltaRule):
            for ps in rule.protected_slices:
                protected_wheres.append(ps.where)
            for sid, lim in build_protected_limits_map(rule).items():
                protected_limits[sid] = (
                    min(protected_limits[sid], lim) if sid in protected_limits else lim
                )

    overall_summary = compute_overall_metrics(dataset, resolved_policy)
    eff_seed = resolved_policy.statistics.random_seed

    _notify(progress_callback, "testing", 60)
    if dataset.has_label:
        label_col = dataset.meta.resolved_columns["label"]
        assert label_col is not None
        eval_df = dataset.df.loc[dataset.df[label_col].notna()].reset_index(drop=True)
        resolved = dataset.meta.resolved_columns
        y_all = eval_df[label_col].to_numpy()
        if resolved_policy.metric == "auc":
            b_col = resolved["baseline_score"]
            c_col = resolved["candidate_score"]
        else:
            b_col = resolved["baseline_pred"]
            c_col = resolved["candidate_pred"]
        assert b_col is not None and c_col is not None
        overall_boot = paired_bootstrap_delta(
            y_all,
            eval_df[b_col].to_numpy(),
            eval_df[c_col].to_numpy(),
            make_metric_fn(
                resolved_policy.metric,
                average=resolved_policy.average,
                positive_label=resolved_policy.data.positive_label,
            ),
            higher_is_better=overall_summary.higher_is_better,
            n_resamples=resolved_policy.statistics.bootstrap_resamples,
            rng=np.random.default_rng(derive_slice_seed(eff_seed, "__overall__")),
        )
        overall_result = OverallResult(
            metric=overall_summary.metric,
            baseline=overall_summary.baseline,
            candidate=overall_summary.candidate,
            delta=overall_summary.delta,
            ci95=(overall_boot.ci_low, overall_boot.ci_high),
            n=overall_summary.n,
            confusion_counts=overall_summary.confusion_counts,
            disagreement_rate=overall_summary.disagreement_rate,
        )
        slice_results, skipped_low_support = _evaluate_labeled_slices(
            dataset, eval_df, resolved_policy, protected_wheres, protected_limits
        )
    else:
        dis_k = round(overall_summary.disagreement_rate * overall_summary.n)
        overall_result = OverallResult(
            metric=overall_summary.metric,
            baseline=None,
            candidate=None,
            delta=None,
            ci95=wilson_interval(dis_k, overall_summary.n),
            n=overall_summary.n,
            confusion_counts=None,
            disagreement_rate=overall_summary.disagreement_rate,
        )
        slice_results, skipped_low_support = _evaluate_disagreement_slices(
            dataset, resolved_policy, overall_summary.disagreement_rate, protected_wheres
        )

    latency_result: LatencyResult | None = None
    if dataset.has_latency:
        b_lat_col = dataset.meta.resolved_columns["baseline_latency_ms"]
        c_lat_col = dataset.meta.resolved_columns["candidate_latency_ms"]
        assert b_lat_col is not None and c_lat_col is not None
        lat_summary = latency_p95_summary(
            dataset.df[b_lat_col].to_numpy(dtype=np.float64),
            dataset.df[c_lat_col].to_numpy(dtype=np.float64),
            n_resamples=resolved_policy.statistics.bootstrap_resamples,
            rng=np.random.default_rng(derive_slice_seed(eff_seed, "__latency__")),
        )
        latency_result = LatencyResult(
            baseline_p95_ms=lat_summary.baseline_p95_ms,
            candidate_p95_ms=lat_summary.candidate_p95_ms,
            ratio=lat_summary.ratio,
            baseline_ci95=lat_summary.baseline_ci95,
            candidate_ci95=lat_summary.candidate_ci95,
            ratio_ci95=lat_summary.ratio_ci95,
        )

    _notify(progress_callback, "reporting", 90)
    rule_results = evaluate_rules(resolved_policy, overall_result, slice_results, latency_result)
    verdict = decide_verdict(
        rule_results,
        resolved_policy.on_insufficient_data,
        has_label=dataset.has_label,
    )
    summary = _build_summary(verdict, rule_results, has_label=dataset.has_label)
    runtime_sec = round(time.perf_counter() - t0, 4)

    report = Report(
        verdict=verdict,
        summary=summary,
        overall=overall_result,
        rules=rule_results,
        slices=slice_results,
        latency=latency_result,
        data_quality=DataQualitySummary(
            rows=dataset.meta.rows,
            rows_with_label=dataset.meta.rows_with_label,
            excluded_null_labels=dataset.meta.excluded_null_labels,
            warnings=dataset.meta.warnings,
        ),
        effective_policy=resolved_policy.model_dump(mode="json"),
        meta=ReportMeta(
            tool_version=TOOL_VERSION,
            data_hash=dataset.meta.data_hash,
            policy_hash=compute_policy_hash(resolved_policy),
            random_seed=eff_seed,
            slices_tested=len(slice_results),
            slices_skipped_low_support=skipped_low_support,
            runtime_seconds=runtime_sec,
            created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    )
    _notify(progress_callback, "reporting", 100)
    return report


def render_markdown(report: Report) -> str:
    """Render a compact PR-comment Markdown report strictly from ``Report`` fields."""
    badge_map = {"PASS": "✅ **PASS**", "WARN": "⚠️ **WARN**", "FAIL": "❌ **FAIL**"}
    status_icon = {"pass": "✅ pass", "warn": "⚠️ warn", "fail": "❌ fail"}
    lines: list[str] = [
        "<!-- releasegate-report -->",
        f"## ReleaseGate Verdict: {badge_map[report.verdict]}",
        "",
        _escape_md_cell(report.summary),
        "",
        "### Overall",
        "| Metric | Baseline | Candidate | Delta | CI95 | Rows |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    ov = report.overall
    if ov.baseline is not None and ov.candidate is not None and ov.delta is not None:
        ci_str = f"[{ov.ci95[0]:+.4f}, {ov.ci95[1]:+.4f}]" if ov.ci95 else "—"
        lines.append(
            f"| `{ov.metric}` | {ov.baseline:.4f} | {ov.candidate:.4f} | "
            f"{ov.delta:+.4f} | {ci_str} | {ov.n:,} |"
        )
    else:
        dis = f"{ov.disagreement_rate:.2%}" if ov.disagreement_rate is not None else "—"
        ci_str = f"[{ov.ci95[0]:.4f}, {ov.ci95[1]:.4f}]" if ov.ci95 else "—"
        lines.append(f"| disagreement (no labels) | — | {dis} | — | {ci_str} | {ov.n:,} |")

    lines.extend(["", "### Rules", "| Rule | Type | Status | Message |", "|---|---|---|---|"])
    for rule in report.rules:
        lines.append(
            f"| `{_escape_md_cell(rule.id)}` | `{_escape_md_cell(rule.type)}` | "
            f"{status_icon[rule.status]} | {_escape_md_cell(rule.message)} |"
        )

    top_slices = report.slices[:10]
    if top_slices:
        lines.extend(
            [
                "",
                "### Top 10 Worst Slices",
                "| Slice | n | Base | Cand | Delta | CI95 | p_adj | Status |",
                "|---|---:|---:|---:|---:|---:|---:|---|",
            ]
        )
        for slc in top_slices:
            b_s = f"{slc.baseline:.4f}" if slc.baseline is not None else "—"
            c_s = f"{slc.candidate:.4f}" if slc.candidate is not None else "—"
            d_s = f"{slc.delta:+.4f}" if slc.delta is not None else "—"
            ci_s = f"[{slc.ci95[0]:+.4f}, {slc.ci95[1]:+.4f}]" if slc.ci95 else "—"
            lines.append(
                f"| `{_escape_md_cell(slc.definition)}` | {slc.n:,} | {b_s} | {c_s} | "
                f"{d_s} | {ci_s} | {slc.p_adjusted:.4g} | {slc.classification} |"
            )

    if report.latency is not None:
        lat = report.latency
        lines.extend(
            [
                "",
                f"**Latency p95:** baseline `{lat.baseline_p95_ms:.2f} ms`, "
                f"candidate `{lat.candidate_p95_ms:.2f} ms` (ratio `{lat.ratio:.3f}x`)",
            ]
        )

    if report.data_quality.warnings:
        lines.extend(["", "### Warnings"])
        for warn in report.data_quality.warnings[:20]:
            lines.append(f"- {_escape_md_cell(warn)}")

    lines.extend(
        [
            "",
            "---",
            f"<sub>ReleaseGate v{report.meta.tool_version} · "
            f"data `{report.meta.data_hash[:19]}…` · "
            f"policy `{report.meta.policy_hash[:19]}…` · "
            f"seed `{report.meta.random_seed}` · "
            f"slices tested `{report.meta.slices_tested}`</sub>",
        ]
    )

    body = "\n".join(lines) + "\n"
    if len(body) > MAX_MARKDOWN_CHARS:
        suffix = "\n\n*(Report truncated to fit GitHub PR comment limit.)*\n"
        body = body[: MAX_MARKDOWN_CHARS - len(suffix)] + suffix
    return body


def _render_forest_svg(slices: list[SliceResult]) -> str:
    plotted = [s for s in slices if s.delta is not None and s.ci95 is not None][:15]
    if not plotted:
        return "<p class='muted'>No numeric slice deltas available to plot.</p>"

    width = 760
    row_h = 26
    pad_l = 270
    pad_r = 40
    pad_t = 28
    height = pad_t + row_h * len(plotted) + 28
    plot_w = width - pad_l - pad_r

    vals = [
        v
        for s in plotted
        if s.ci95 is not None and s.delta is not None
        for v in (s.ci95[0], s.ci95[1], s.delta, 0.0)
    ]
    min_v = min(vals)
    max_v = max(vals)
    span = max(max_v - min_v, 0.02)
    min_x = min_v - 0.1 * span
    max_x = max_v + 0.1 * span

    def x_pos(val: float) -> float:
        return pad_l + ((val - min_x) / (max_x - min_x)) * plot_w

    zero_x = x_pos(0.0)
    svg_parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        'aria-label="Slice delta forest plot">',
        f'<line x1="{zero_x:.1f}" y1="{pad_t - 8}" x2="{zero_x:.1f}" '
        f'y2="{height - 20}" stroke="#64748b" stroke-dasharray="4 3" stroke-width="1.2"/>',
    ]
    color_map = {
        "regression": "#dc2626",
        "suspected": "#d97706",
        "improvement": "#16a34a",
        "ok": "#2563eb",
    }
    for idx, slc in enumerate(plotted):
        assert slc.delta is not None and slc.ci95 is not None
        cy = pad_t + idx * row_h + row_h / 2
        x1 = x_pos(slc.ci95[0])
        x2 = x_pos(slc.ci95[1])
        xm = x_pos(slc.delta)
        col = color_map.get(slc.classification, "#2563eb")
        label_txt = html.escape(
            slc.definition if len(slc.definition) <= 34 else slc.definition[:31] + "..."
        )
        svg_parts.append(
            f'<text x="{pad_l - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="#1e293b">{label_txt}</text>'
        )
        svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{cy:.1f}" x2="{x2:.1f}" y2="{cy:.1f}" '
            f'stroke="{col}" stroke-width="2"/>'
        )
        svg_parts.append(f'<circle cx="{xm:.1f}" cy="{cy:.1f}" r="4" fill="{col}"/>')
    svg_parts.append(
        f'<text x="{zero_x:.1f}" y="{height - 5}" text-anchor="middle" '
        'font-size="11" fill="#475569">0.0 (no change)</text></svg>'
    )
    return "\n".join(svg_parts)


def render_html(report: Report) -> str:
    """Render a self-contained offline HTML report strictly from ``Report`` fields."""
    banner_colors = {
        "PASS": ("#ecfdf5", "#065f46", "#10b981"),
        "WARN": ("#fffbeb", "#92400e", "#f59e0b"),
        "FAIL": ("#fef2f2", "#991b1b", "#ef4444"),
    }
    bg, fg, border = banner_colors[report.verdict]

    rules_rows = "\n".join(
        f"<tr><td><code>{html.escape(r.id)}</code></td>"
        f"<td><code>{html.escape(r.type)}</code></td>"
        f"<td class='st-{html.escape(r.status)}'>{html.escape(r.status.upper())}</td>"
        f"<td>{html.escape(r.message)}</td></tr>"
        for r in report.rules
    )

    slices_payload = _safe_json_for_script(
        [
            {
                "id": s.id,
                "definition": s.definition,
                "depth": s.depth,
                "parents": s.parents,
                "n": s.n,
                "baseline": s.baseline,
                "candidate": s.candidate,
                "delta": s.delta,
                "ci95": list(s.ci95) if s.ci95 else None,
                "p_adjusted": s.p_adjusted,
                "classification": s.classification,
                "protected": s.protected,
            }
            for s in report.slices
        ]
    )
    forest_svg = _render_forest_svg(report.slices)
    policy_json = html.escape(json.dumps(report.effective_policy, indent=2))
    warnings_html = (
        "<ul>"
        + "".join(f"<li>{html.escape(w)}</li>" for w in report.data_quality.warnings)
        + "</ul>"
        if report.data_quality.warnings
        else "<p class='muted'>No data-quality warnings.</p>"
    )

    ov = report.overall
    ov_delta = f"{ov.delta:+.4f}" if ov.delta is not None else "—"
    ov_base = f"{ov.baseline:.4f}" if ov.baseline is not None else "—"
    ov_cand = f"{ov.candidate:.4f}" if ov.candidate is not None else "—"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ReleaseGate Report — {html.escape(report.verdict)}</title>
<style>
  body {{
    font-family: system-ui, -apple-system, sans-serif;
    margin: 2rem auto;
    max-width: 1080px;
    padding: 0 1rem;
    color: #0f172a;
    background: #f8fafc;
  }}
  .banner {{
    background: {bg};
    color: {fg};
    border-left: 6px solid {border};
    padding: 1rem 1.25rem;
    border-radius: 8px;
    margin-bottom: 1.5rem;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 0.75rem;
    margin-bottom: 1.5rem;
  }}
  .card {{
    background: #fff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 0.9rem;
  }}
  .card .k {{ font-size: 0.8rem; color: #64748b; }}
  .card .v {{ font-size: 1.3rem; font-weight: 700; margin-top: 0.25rem; }}
  section {{
    background: #fff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 1rem 1.25rem;
    margin-bottom: 1.25rem;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 0.5rem 0.6rem; border-bottom: 1px solid #e2e8f0; }}
  th.sortable {{ cursor: pointer; user-select: none; }}
  .st-fail {{ color: #dc2626; font-weight: 700; }}
  .st-warn {{ color: #d97706; font-weight: 700; }}
  .st-pass {{ color: #16a34a; font-weight: 700; }}
  .muted {{ color: #64748b; }}
  input[type="search"] {{
    padding: 0.4rem 0.6rem;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    margin-bottom: 0.75rem;
    width: 280px;
  }}
  pre {{
    background: #0f172a;
    color: #e2e8f0;
    padding: 1rem;
    border-radius: 6px;
    overflow-x: auto;
    font-size: 0.82rem;
  }}
  footer {{ font-size: 0.82rem; color: #475569; margin-top: 1.5rem; }}
</style>
</head>
<body>
  <div class="banner">
    <h1 style="margin:0 0 0.25rem 0;">Verdict: {html.escape(report.verdict)}</h1>
    <div>{html.escape(report.summary)}</div>
  </div>
  <div class="grid">
    <div class="card"><div class="k">Metric</div><div class="v">{html.escape(ov.metric)}</div></div>
    <div class="card"><div class="k">Baseline</div><div class="v">{ov_base}</div></div>
    <div class="card"><div class="k">Candidate</div><div class="v">{ov_cand}</div></div>
    <div class="card"><div class="k">Delta</div><div class="v">{ov_delta}</div></div>
    <div class="card"><div class="k">Rows Evaluated</div><div class="v">{ov.n:,}</div></div>
  </div>
  <section>
    <h2>Policy Rules</h2>
    <table><thead><tr><th>Rule</th><th>Type</th><th>Status</th><th>Message</th></tr></thead>
    <tbody>{rules_rows}</tbody></table>
  </section>
  <section>
    <h2>Forest Plot (Top 15 Slices)</h2>
    {forest_svg}
  </section>
  <section>
    <h2>Slices ({len(report.slices)})</h2>
    <input type="search" id="rg-search" placeholder="Filter slices by definition or status...">
    <table>
      <thead>
        <tr>
          <th class="sortable" data-key="definition">Slice</th>
          <th class="sortable" data-key="n">n</th>
          <th class="sortable" data-key="delta">Delta</th>
          <th class="sortable" data-key="p_adjusted">p_adj</th>
          <th class="sortable" data-key="classification">Status</th>
          <th>Parents</th>
        </tr>
      </thead>
      <tbody id="rg-slices-body"></tbody>
    </table>
  </section>
  <section>
    <h2>Data Quality</h2>
    {warnings_html}
  </section>
  <section>
    <details>
      <summary><strong>Effective Policy (JSON)</strong></summary>
      <pre>{policy_json}</pre>
    </details>
  </section>
  <footer>
    ReleaseGate v{html.escape(report.meta.tool_version)} &middot;
    data <code>{html.escape(report.meta.data_hash)}</code> &middot;
    policy <code>{html.escape(report.meta.policy_hash)}</code> &middot;
    seed <code>{report.meta.random_seed}</code>
  </footer>
  <script type="application/json" id="rg-slices-data">{slices_payload}</script>
  <script>
  (function() {{
    const slices = JSON.parse(document.getElementById("rg-slices-data").textContent);
    const tbody = document.getElementById("rg-slices-body");
    const search = document.getElementById("rg-search");
    let sortKey = "delta", asc = true;
    function render() {{
      const q = (search.value || "").toLowerCase();
      const rows = slices
        .filter(s => (
          !q ||
          s.definition.toLowerCase().includes(q) ||
          s.classification.toLowerCase().includes(q)
        ))
        .slice()
        .sort((a, b) => {{
          const av = a[sortKey], bv = b[sortKey];
          if (av === null && bv === null) return 0;
          if (av === null) return 1;
          if (bv === null) return -1;
          return (av < bv ? -1 : av > bv ? 1 : 0) * (asc ? 1 : -1);
        }});
      tbody.textContent = "";
      for (const s of rows) {{
        const tr = document.createElement("tr");
        const cells = [
          s.definition + (s.protected ? " [protected]" : ""),
          String(s.n),
          s.delta === null ? "—" : (s.delta >= 0 ? "+" : "") + s.delta.toFixed(4),
          s.p_adjusted.toExponential(2),
          s.classification,
          s.parents.length ? s.parents.join(", ") : "—"
        ];
        cells.forEach((txt, i) => {{
          const td = document.createElement("td");
          td.textContent = txt;
          if (i === 4 && (s.classification === "regression" || s.classification === "suspected")) {{
            td.className = s.classification === "regression" ? "st-fail" : "st-warn";
          }}
          tr.appendChild(td);
        }});
        tbody.appendChild(tr);
      }}
    }}
    document.querySelectorAll("th.sortable").forEach(th => {{
      th.addEventListener("click", () => {{
        const key = th.dataset.key;
        if (sortKey === key) asc = !asc; else {{ sortKey = key; asc = true; }}
        render();
      }});
    }});
    search.addEventListener("input", render);
    render();
  }})();
  </script>
</body>
</html>
"""

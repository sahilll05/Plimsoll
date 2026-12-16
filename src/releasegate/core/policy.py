# REVIEW-REQUIRED: owner to verify against docs/statistics.md
"""Policy rule evaluation, slice classification, and deterministic verdict engine."""

from __future__ import annotations

from releasegate.core.schema import (
    CalibrationDeltaRule,
    DisagreementRateRule,
    LatencyP95RatioRule,
    LatencyP95Rule,
    LatencyResult,
    OverallDeltaRule,
    OverallResult,
    Policy,
    RuleResult,
    RuleStatus,
    SliceClassification,
    SliceDeltaRule,
    SliceResult,
    Verdict,
)
from releasegate.core.slicing import format_predicate, parse_predicate_expression, stable_slice_id


def classify_slice(
    delta: float | None,
    p_adjusted: float,
    n: int,
    *,
    max_regression: float,
    min_slice_support: int,
    alpha: float,
) -> SliceClassification:
    """Classify a single slice as regression, suspected, improvement, or ok.

    Args:
        delta: Direction-normalized delta (negative = regression), or ``None``.
        p_adjusted: Benjamini-Hochberg adjusted p-value.
        n: Slice row support.
        max_regression: Maximum allowed regression magnitude (positive value).
        min_slice_support: Minimum required rows to confirm a slice result.
        alpha: FDR significance threshold.

    Returns:
        One of ``"regression"``, ``"suspected"``, ``"improvement"``, or ``"ok"``.
    """
    if delta is None or n < min_slice_support:
        return "suspected"
    if delta <= -max_regression:
        return "regression" if p_adjusted < alpha else "suspected"
    if delta >= max_regression and p_adjusted < alpha:
        return "improvement"
    return "ok"


def build_protected_limits_map(rule: SliceDeltaRule) -> dict[str, float]:
    """Map canonical protected slice IDs to their strictest ``max_regression`` limit."""
    limits: dict[str, float] = {}
    for ps in rule.protected_slices:
        canon_def = format_predicate(parse_predicate_expression(ps.where))
        sid = stable_slice_id(canon_def)
        if sid in limits:
            limits[sid] = min(limits[sid], ps.max_regression)
        else:
            limits[sid] = ps.max_regression
    return limits


def _insufficient_status(on_insufficient_data: str) -> RuleStatus:
    return "fail" if on_insufficient_data == "fail" else "warn"


def _eval_overall_delta(
    rule: OverallDeltaRule, overall: OverallResult, on_insufficient: str
) -> RuleResult:
    if overall.delta is None:
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(on_insufficient),
            message="Overall delta skipped: ground-truth labels absent.",
            observed=None,
            threshold=rule.min_delta,
        )
    passed = overall.delta >= rule.min_delta
    status: RuleStatus = "pass" if passed else "fail"
    msg = (
        f"Overall {overall.metric} delta {overall.delta:+.4f} >= {rule.min_delta:+.4f}."
        if passed
        else f"Overall {overall.metric} delta {overall.delta:+.4f} < minimum allowed "
        f"{rule.min_delta:+.4f}."
    )
    return RuleResult(
        id=rule.id,
        type=rule.type,
        status=status,
        message=msg,
        observed=overall.delta,
        threshold=rule.min_delta,
    )


def _eval_slice_delta(
    rule: SliceDeltaRule,
    policy: Policy,
    overall: OverallResult,
    slices: list[SliceResult],
) -> RuleResult:
    if overall.delta is None:
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(policy.on_insufficient_data),
            message="Slice regression check skipped: ground-truth labels absent.",
            observed=None,
            threshold=-rule.max_regression,
        )

    protected_limits = build_protected_limits_map(rule)
    min_support = policy.slicing.min_slice_support
    alpha = policy.statistics.alpha

    regressions: list[tuple[SliceResult, float]] = []
    suspected: list[tuple[SliceResult, float]] = []

    for slc in slices:
        if slc.exploratory:
            continue
        limit = protected_limits.get(slc.id, rule.max_regression)
        label = classify_slice(
            slc.delta,
            slc.p_adjusted,
            slc.n,
            max_regression=limit,
            min_slice_support=min_support,
            alpha=alpha,
        )
        if label == "regression":
            regressions.append((slc, limit))
        elif label == "suspected":
            suspected.append((slc, limit))

    if regressions:
        regressions.sort(
            key=lambda item: (item[0].delta if item[0].delta is not None else 0.0, item[0].id)
        )
        worst_slice, worst_limit = regressions[0]
        assert worst_slice.delta is not None
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status="fail",
            message=(
                f"Slice {worst_slice.definition} regressed by {-worst_slice.delta:.4f} "
                f"(limit {worst_limit:.4f}, adjusted p={worst_slice.p_adjusted:.4g}); "
                f"{len(regressions)} significant regressing slice(s)."
            ),
            evidence_slices=[s.id for s, _ in regressions],
            observed=worst_slice.delta,
            threshold=-worst_limit,
        )

    if suspected:
        suspected.sort(
            key=lambda item: (item[0].delta if item[0].delta is not None else 0.0, item[0].id)
        )
        worst_susp, susp_limit = suspected[0]
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(policy.on_insufficient_data),
            message=(
                f"{len(suspected)} slice(s) have insufficient evidence or suspected regression "
                f"(e.g. {worst_susp.definition}, n={worst_susp.n}, "
                f"adjusted p={worst_susp.p_adjusted:.4g})."
            ),
            evidence_slices=[s.id for s, _ in suspected],
            observed=worst_susp.delta,
            threshold=-susp_limit,
        )

    return RuleResult(
        id=rule.id,
        type=rule.type,
        status="pass",
        message=(
            f"No statistically significant slice regressions exceeding {rule.max_regression:.4f}."
        ),
        evidence_slices=[],
        observed=0.0,
        threshold=-rule.max_regression,
    )


def _eval_latency_p95(
    rule: LatencyP95Rule, latency: LatencyResult | None, on_insufficient: str
) -> RuleResult:
    if latency is None:
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(on_insufficient),
            message="Latency columns absent; cannot evaluate p95 latency.",
            observed=None,
            threshold=rule.max_ms,
        )
    passed = latency.candidate_p95_ms <= rule.max_ms
    return RuleResult(
        id=rule.id,
        type=rule.type,
        status="pass" if passed else "fail",
        message=(
            f"Candidate p95 latency {latency.candidate_p95_ms:.2f} ms <= {rule.max_ms:.2f} ms."
            if passed
            else f"Candidate p95 latency {latency.candidate_p95_ms:.2f} ms exceeds max "
            f"{rule.max_ms:.2f} ms."
        ),
        observed=latency.candidate_p95_ms,
        threshold=rule.max_ms,
    )


def _eval_latency_ratio(
    rule: LatencyP95RatioRule, latency: LatencyResult | None, on_insufficient: str
) -> RuleResult:
    if latency is None:
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(on_insufficient),
            message="Latency columns absent; cannot evaluate p95 latency ratio.",
            observed=None,
            threshold=rule.max_ratio,
        )
    passed = latency.ratio <= rule.max_ratio
    return RuleResult(
        id=rule.id,
        type=rule.type,
        status="pass" if passed else "fail",
        message=(
            f"Candidate/baseline p95 latency ratio {latency.ratio:.3f} <= {rule.max_ratio:.3f}."
            if passed
            else f"Candidate/baseline p95 latency ratio {latency.ratio:.3f} exceeds max "
            f"{rule.max_ratio:.3f}."
        ),
        observed=latency.ratio,
        threshold=rule.max_ratio,
    )


def _eval_disagreement_rate(
    rule: DisagreementRateRule, overall: OverallResult, on_insufficient: str
) -> RuleResult:
    if overall.disagreement_rate is None:
        return RuleResult(
            id=rule.id,
            type=rule.type,
            status=_insufficient_status(on_insufficient),
            message="Disagreement rate unavailable.",
            observed=None,
            threshold=rule.max_rate,
        )
    passed = overall.disagreement_rate <= rule.max_rate
    return RuleResult(
        id=rule.id,
        type=rule.type,
        status="pass" if passed else "fail",
        message=(
            f"Model disagreement rate {overall.disagreement_rate:.2%} <= {rule.max_rate:.2%}."
            if passed
            else f"Model disagreement rate {overall.disagreement_rate:.2%} exceeds max "
            f"{rule.max_rate:.2%}."
        ),
        observed=overall.disagreement_rate,
        threshold=rule.max_rate,
    )


def evaluate_rules(
    policy: Policy,
    overall: OverallResult,
    slices: list[SliceResult],
    latency: LatencyResult | None,
) -> list[RuleResult]:
    """Evaluate all configured policy rules deterministically.

    Args:
        policy: Validated ReleaseGate policy.
        overall: Overall metric/disagreement comparison result.
        slices: Per-slice statistical results (with BH-adjusted p-values).
        latency: Optional latency p95 summary.

    Returns:
        Ordered list of :class:`RuleResult` objects matching ``policy.rules``.
    """
    results: list[RuleResult] = []
    for rule in policy.rules:
        if isinstance(rule, OverallDeltaRule):
            results.append(_eval_overall_delta(rule, overall, policy.on_insufficient_data))
        elif isinstance(rule, SliceDeltaRule):
            results.append(_eval_slice_delta(rule, policy, overall, slices))
        elif isinstance(rule, LatencyP95Rule):
            results.append(_eval_latency_p95(rule, latency, policy.on_insufficient_data))
        elif isinstance(rule, LatencyP95RatioRule):
            results.append(_eval_latency_ratio(rule, latency, policy.on_insufficient_data))
        elif isinstance(rule, DisagreementRateRule):
            results.append(_eval_disagreement_rate(rule, overall, policy.on_insufficient_data))
        elif isinstance(rule, CalibrationDeltaRule):
            results.append(
                RuleResult(
                    id=rule.id,
                    type=rule.type,
                    status="warn",
                    message="Calibration delta evaluation is scheduled for v0.3.",
                    observed=None,
                    threshold=rule.max_ece_increase,
                )
            )
    return results


def decide_verdict(
    results: list[RuleResult],
    on_insufficient: str,
    *,
    has_label: bool = True,
) -> Verdict:
    """Compute final deterministic verdict from rule outcomes.

    Args:
        results: Evaluated rule results.
        on_insufficient: ``"warn"`` or ``"fail"``.
        has_label: Whether ground-truth labels are present. When ``False``,
            the verdict ceiling is ``"WARN"`` at most (PROJECT_DETAIL §9.9).

    Returns:
        ``"PASS"``, ``"WARN"``, or ``"FAIL"``.
    """
    verdict: Verdict
    if any(r.status == "fail" for r in results):
        verdict = "FAIL"
    elif any(r.status == "warn" for r in results):
        verdict = "FAIL" if on_insufficient == "fail" else "WARN"
    else:
        verdict = "PASS"

    if not has_label and verdict == "FAIL":
        return "WARN"
    return verdict

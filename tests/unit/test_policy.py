"""Test-first unit tests for policy rule evaluation, slice classification, and verdicts."""

from __future__ import annotations

import pytest

from releasegate.core.policy import classify_slice, decide_verdict, evaluate_rules
from releasegate.core.schema import (
    LatencyResult,
    OverallResult,
    PredicateSpec,
    RuleResult,
    SliceResult,
    load_policy_from_yaml,
)
from releasegate.core.slicing import format_predicate, parse_predicate_expression, stable_slice_id


def _make_slice(
    expr: str,
    *,
    n: int = 500,
    delta: float | None = 0.0,
    p_raw: float = 0.5,
    p_adjusted: float = 0.5,
    exploratory: bool = False,
    protected: bool = False,
) -> SliceResult:
    ast = parse_predicate_expression(expr)
    canon = format_predicate(ast)
    sid = stable_slice_id(canon)
    return SliceResult(
        id=sid,
        definition=expr,
        predicates=[PredicateSpec(feature="region", op="==", value="APAC")],
        depth=1,
        parents=[],
        n=n,
        baseline=0.90,
        candidate=0.90 + (delta or 0.0),
        delta=delta,
        ci95=(-0.05, 0.05) if delta is not None else None,
        p_raw=p_raw,
        p_adjusted=p_adjusted,
        test="mcnemar_exact",
        b=10,
        c=10,
        classification="ok",
        exploratory=exploratory,
        protected=protected,
    )


def test_classify_slice_covers_all_four_categories() -> None:
    """Slice classification distinguishes regression, suspected, improvement, and ok."""
    assert (
        classify_slice(-0.05, 0.001, 500, max_regression=0.02, min_slice_support=200, alpha=0.05)
        == "regression"
    )
    assert (
        classify_slice(-0.05, 0.12, 500, max_regression=0.02, min_slice_support=200, alpha=0.05)
        == "suspected"
    )
    assert (
        classify_slice(-0.05, 0.001, 100, max_regression=0.02, min_slice_support=200, alpha=0.05)
        == "suspected"
    )
    assert (
        classify_slice(0.05, 0.001, 500, max_regression=0.02, min_slice_support=200, alpha=0.05)
        == "improvement"
    )
    assert (
        classify_slice(-0.005, 0.001, 500, max_regression=0.02, min_slice_support=200, alpha=0.05)
        == "ok"
    )


def test_evaluate_rules_pass_fail_warn_and_protected_stricter_limit() -> None:
    """Protected slices apply stricter thresholds; exploratory slices never gate."""
    policy = load_policy_from_yaml(
        """
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.01
          - id: slices
            type: slice_delta
            max_regression: 0.05
            protected_slices:
              - where: "region == 'APAC'"
                max_regression: 0.015
          - id: lat-abs
            type: latency_p95
            max_ms: 80
          - id: lat-ratio
            type: latency_p95_ratio
            max_ratio: 1.2
        """
    )
    overall = OverallResult(metric="accuracy", baseline=0.91, candidate=0.92, delta=0.01, n=5000)
    latency = LatencyResult(baseline_p95_ms=50.0, candidate_p95_ms=65.0, ratio=1.30)

    # Protected slice regresses by 2.0 pp (> 1.5 pp protected limit, even though < 5 pp global)
    apac = _make_slice(
        "region == 'APAC'", n=400, delta=-0.02, p_raw=0.0001, p_adjusted=0.001, protected=True
    )
    # Exploratory slice with bad delta should NOT trigger fail
    expl = _make_slice(
        "region == 'EU'", n=400, delta=-0.10, p_raw=0.0001, p_adjusted=0.001, exploratory=True
    )

    results = evaluate_rules(policy, overall, [apac, expl], latency)
    by_id = {r.id: r for r in results}

    assert by_id["overall"].status == "pass"
    assert by_id["slices"].status == "fail"
    assert apac.id in by_id["slices"].evidence_slices
    assert by_id["lat-abs"].status == "pass"
    assert by_id["lat-ratio"].status == "fail"
    assert decide_verdict(results, policy.on_insufficient_data) == "FAIL"


def test_on_insufficient_data_warn_vs_fail_and_low_support_protected() -> None:
    """Insufficient evidence warns by default and fails when on_insufficient_data='fail'."""
    yaml_base = """
        slicing:
          min_slice_support: 200
        rules:
          - id: slices
            type: slice_delta
            max_regression: 0.02
            protected_slices:
              - where: "region == 'APAC'"
                max_regression: 0.01
        on_insufficient_data: {action}
    """
    pol_warn = load_policy_from_yaml(yaml_base.format(action="warn"))
    pol_fail = load_policy_from_yaml(yaml_base.format(action="fail"))
    overall = OverallResult(metric="accuracy", baseline=0.91, candidate=0.92, delta=0.01, n=1000)
    # Protected slice below min_slice_support -> insufficient evidence
    low_sup = _make_slice("region == 'APAC'", n=80, delta=-0.005, p_adjusted=0.4, protected=True)

    res_warn = evaluate_rules(pol_warn, overall, [low_sup], None)
    assert res_warn[0].status == "warn"
    assert decide_verdict(res_warn, "warn") == "WARN"

    res_fail = evaluate_rules(pol_fail, overall, [low_sup], None)
    assert res_fail[0].status == "fail"
    assert decide_verdict(res_fail, "fail") == "FAIL"


def test_no_label_mode_verdict_ceiling_is_warn() -> None:
    """Without ground truth labels, verdict cannot exceed WARN even on rule failure."""
    policy = load_policy_from_yaml(
        """
        rules:
          - id: disagree
            type: disagreement_rate
            max_rate: 0.10
        """
    )
    overall = OverallResult(metric="accuracy", n=1000, disagreement_rate=0.25)
    results = evaluate_rules(policy, overall, [], None)
    assert results[0].status == "fail"
    assert decide_verdict(results, policy.on_insufficient_data, has_label=False) == "WARN"


def test_overall_delta_fail_and_missing_latency_warn_and_all_pass() -> None:
    """Covers overall_delta fail, missing latency warn, calibration stub, and PASS."""
    policy = load_policy_from_yaml(
        """
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.005
          - id: lat
            type: latency_p95
            max_ms: 80
          - id: cal
            type: calibration_delta
            max_ece_increase: 0.02
        """
    )
    overall_ok = OverallResult(metric="f1", baseline=0.90, candidate=0.91, delta=0.01, n=1000)
    res_missing_lat = evaluate_rules(policy, overall_ok, [], None)
    assert res_missing_lat[0].status == "pass"
    assert res_missing_lat[1].status == "warn"
    assert res_missing_lat[2].status == "warn"
    assert decide_verdict(res_missing_lat, "warn") == "WARN"

    overall_bad = OverallResult(metric="f1", baseline=0.90, candidate=0.88, delta=-0.02, n=1000)
    res_bad = evaluate_rules(
        policy,
        overall_bad,
        [],
        LatencyResult(baseline_p95_ms=50.0, candidate_p95_ms=95.0, ratio=1.9),
    )
    assert res_bad[0].status == "fail"
    assert res_bad[1].status == "fail"
    assert decide_verdict(res_bad, "warn") == "FAIL"

    # Pure pass case
    pol_pass = load_policy_from_yaml(
        """
        rules:
          - id: overall
            type: overall_delta
            min_delta: -0.01
          - id: slices
            type: slice_delta
            max_regression: 0.02
        """
    )
    ok_slice = _make_slice("region == 'NA'", n=400, delta=0.01, p_adjusted=0.2)
    res_pass = evaluate_rules(pol_pass, overall_ok, [ok_slice], None)
    assert all(r.status == "pass" for r in res_pass)
    assert decide_verdict(res_pass, "warn") == "PASS"


@pytest.mark.parametrize(
    ("statuses", "on_insuff", "expected"),
    [
        (["pass", "pass"], "warn", "PASS"),
        (["pass", "warn"], "warn", "WARN"),
        (["pass", "warn"], "fail", "FAIL"),
        (["pass", "fail"], "warn", "FAIL"),
    ],
)
def test_decide_verdict_truth_table(statuses: list[str], on_insuff: str, expected: str) -> None:
    """Verdict logic matches deterministic truth table from PROJECT_DETAIL §7.3."""
    rules = [
        RuleResult(id=f"r{i}", type="overall_delta", status=s, message=s)  # type: ignore[arg-type]
        for i, s in enumerate(statuses)
    ]
    assert decide_verdict(rules, on_insuff) == expected

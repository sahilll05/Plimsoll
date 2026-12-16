"""Test-first unit and security tests for predicate parser and slice generation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from releasegate.core.errors import PolicyError
from releasegate.core.schema import SlicingConfig
from releasegate.core.slicing import (
    evaluate_predicate,
    generate_slices,
    generate_slices_with_stats,
    parse_predicate_expression,
)


def test_parse_and_evaluate_valid_predicates() -> None:
    """Restricted predicate parser supports comparisons, IN lists, AND/OR, and parens."""
    df = pd.DataFrame(
        {
            "region": ["APAC", "EU", "NA", "APAC"],
            "amount": [100.0, 600.0, 750.0, 800.0],
            "vip": [True, False, True, False],
        }
    )

    p1 = parse_predicate_expression("region == 'APAC' AND amount > 500")
    mask1 = evaluate_predicate(df, p1)
    assert mask1.tolist() == [False, False, False, True]

    p2 = parse_predicate_expression("(region in ['APAC', 'EU']) AND vip != true")
    mask2 = evaluate_predicate(df, p2)
    assert mask2.tolist() == [False, True, False, True]

    p3 = parse_predicate_expression("region == 'NA' OR amount <= 100")
    mask3 = evaluate_predicate(df, p3)
    assert mask3.tolist() == [True, False, True, False]


@pytest.mark.parametrize(
    "malicious_expr",
    [
        "__import__('os').system('echo pwned')",
        "region == 'APAC'; import os",
        "`region` == 'APAC'",
        "eval('1+1') == 2",
        "df.region == 'APAC'",
        "region == 'APAC' AND",
        "",
        "region === 'APAC'",
        "amount > foo()",
        "region in 'APAC'",
    ],
)
def test_predicate_parser_rejects_injection_and_invalid_syntax(malicious_expr: str) -> None:
    """Security: parser rejects code injection, attribute access, and malformed syntax."""
    with pytest.raises(PolicyError):
        parse_predicate_expression(malicious_expr)


def test_evaluate_predicate_missing_column_raises_policy_error() -> None:
    """Referencing a nonexistent column in protected slice raises PolicyError."""
    df = pd.DataFrame({"region": ["NA", "EU"]})
    pred = parse_predicate_expression("nonexistent == 'NA'")
    with pytest.raises(PolicyError, match="not in dataset"):
        evaluate_predicate(df, pred)


def test_generate_slices_depth_1_and_2_support_and_parents() -> None:
    """Generates depth 1 and 2 slices respecting min_slice_support and parent links."""
    rng = np.random.default_rng(1)
    n = 1000
    df = pd.DataFrame(
        {
            "region": rng.choice(["NA", "EU", "APAC"], size=n, p=[0.4, 0.4, 0.2]),
            "segment": rng.choice(["consumer", "smb"], size=n, p=[0.7, 0.3]),
            "amount": rng.uniform(10.0, 1000.0, size=n),
        }
    )
    cfg = SlicingConfig(max_depth=2, min_slice_support=150, numeric_bins=4)
    result = generate_slices_with_stats(df, cfg, feature_columns=["region", "segment", "amount"])

    assert result.skipped_low_support >= 0
    assert all(s.n >= 150 for s in result.slices)
    depth1 = [s for s in result.slices if s.depth == 1]
    depth2 = [s for s in result.slices if s.depth == 2]
    assert len(depth1) > 0
    assert len(depth2) > 0

    depth1_ids = {s.id for s in depth1}
    for s2 in depth2:
        assert len(s2.parents) == 2
        assert s2.parents[0] in depth1_ids and s2.parents[1] in depth1_ids
        assert int(s2.mask.sum()) == s2.n


def test_categorical_other_grouping_missing_and_numeric_ties() -> None:
    """Rare categories collapse to __other__, nulls to __missing__, and qcut handles ties."""
    df = pd.DataFrame(
        {
            "cat": ["a"] * 120 + ["b"] * 100 + ["c"] * 15 + ["d"] * 15 + [None] * 50,
            "tied_num": [1.0] * 250 + list(np.linspace(2.0, 10.0, 50)),
        }
    )
    cfg = SlicingConfig(max_depth=1, min_slice_support=20, numeric_bins=5, max_categories=2)
    slices = generate_slices(df, cfg, feature_columns=["cat", "tied_num"])
    defs = {s.definition for s in slices}
    assert "cat == 'a'" in defs
    assert "cat == 'b'" in defs
    assert "cat == '__other__'" in defs
    assert "cat == '__missing__'" in defs
    assert any(d.startswith("tied_num ") for d in defs)


def test_depth2_pair_cap_and_protected_slices() -> None:
    """Depth-2 pair cap bounds candidate combinations and protected slices are always kept."""
    rng = np.random.default_rng(2)
    df = pd.DataFrame(
        {
            "f1": rng.choice(["a", "b", "c"], size=300),
            "f2": rng.choice(["x", "y", "z"], size=300),
            "f3": rng.choice(["p", "q", "r"], size=300),
        }
    )
    cfg = SlicingConfig(max_depth=2, min_slice_support=20, max_depth2_pairs=4)
    res = generate_slices_with_stats(
        df,
        cfg,
        feature_columns=["f1", "f2", "f3"],
        protected_wheres=["f1 == 'a' AND f2 == 'x'", "f1 == 'c' AND f3 == 'r'"],
    )
    assert res.skipped_pair_cap > 0
    protected = [s for s in res.slices if s.protected]
    assert len(protected) == 2


def test_generate_slices_empty_dataframe() -> None:
    """Empty DataFrame yields empty slice list without crashing."""
    df = pd.DataFrame({"region": pd.Series([], dtype="object")})
    slices = generate_slices(df, SlicingConfig(min_slice_support=10))
    assert slices == []


def test_predicate_edge_cases_and_protected_merge() -> None:
    """Covers null comparisons, < and >= ops, numeric missing bin, and protected merge."""
    df = pd.DataFrame(
        {
            "region": ["NA", None, "EU", "APAC"] * 25,
            "score": [None] * 25 + list(np.linspace(1.0, 100.0, 75)),
        }
    )
    assert evaluate_predicate(df, parse_predicate_expression("region == null")).sum() == 25
    assert evaluate_predicate(df, parse_predicate_expression("region != null")).sum() == 75
    assert evaluate_predicate(df, parse_predicate_expression("region == '__missing__'")).sum() == 25
    assert (
        evaluate_predicate(df, parse_predicate_expression("score >= 1.0 AND score < 200.0")).sum()
        == 75
    )
    assert evaluate_predicate(df, parse_predicate_expression("region in []")).sum() == 0

    for bad in [
        "region == 'unterminated",
        "(region == 'NA'",
        "region in ['NA', 1",
        "region in ['NA' 'EU']",
        "region == 'NA' 'EU'",
        "region == 'NA' AND )",
        "region > 'APAC'",
    ]:
        with pytest.raises(PolicyError):
            parse_predicate_expression(bad) if bad != "region > 'APAC'" else evaluate_predicate(
                df, parse_predicate_expression(bad)
            )

    cfg = SlicingConfig(max_depth=1, min_slice_support=20, numeric_bins=3)
    res = generate_slices_with_stats(
        df,
        cfg,
        feature_columns=["region", "score"],
        protected_wheres=["region == 'NA'"],
    )
    na_slices = [s for s in res.slices if s.definition == "region == 'NA'"]
    assert len(na_slices) == 1 and na_slices[0].protected is True
    assert any(s.definition == "score == '__missing__'" for s in res.slices)

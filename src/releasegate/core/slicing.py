# REVIEW-REQUIRED: owner to verify against docs/statistics.md
"""Automatic slice generation and safe restricted predicate parser.

No ``eval``, ``exec``, or ``pandas.eval`` is ever used. Protected slice
expressions are tokenized and parsed with an explicit recursive-descent parser.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from releasegate.core.errors import PolicyError
from releasegate.core.schema import PredicateSpec, SlicingConfig

logger = logging.getLogger(__name__)

_ALLOWED_OPS: frozenset[str] = frozenset({"==", "!=", "<", "<=", ">", ">=", "in"})


@dataclass(frozen=True)
class ComparisonPredicate:
    """Atomic predicate comparing one column against a literal or literal list."""

    feature: str
    op: str
    value: Any

    def to_spec(self) -> PredicateSpec:
        """Convert to serializable :class:`PredicateSpec`."""
        return PredicateSpec(feature=self.feature, op=self.op, value=self.value)


@dataclass(frozen=True)
class CompoundPredicate:
    """Boolean combination (AND / OR) of two predicates."""

    op: Literal["AND", "OR"]
    left: Predicate
    right: Predicate


Predicate = ComparisonPredicate | CompoundPredicate


@dataclass(frozen=True)
class Slice:
    """Generated or protected data slice with cached boolean row mask."""

    id: str
    definition: str
    predicates: list[PredicateSpec]
    depth: int
    parents: list[str]
    mask: NDArray[np.bool_]
    n: int
    protected: bool = False


@dataclass(frozen=True)
class SliceGenerationResult:
    """All generated slices plus filtering/cap counters."""

    slices: list[Slice]
    skipped_low_support: int
    skipped_pair_cap: int


@dataclass(frozen=True)
class _Token:
    kind: Literal[
        "IDENT",
        "OP",
        "STRING",
        "NUMBER",
        "BOOL",
        "NULL",
        "LPAREN",
        "RPAREN",
        "LBRACK",
        "RBRACK",
        "COMMA",
        "AND",
        "OR",
        "IN",
    ]
    value: Any


def _tokenize_predicate(expr: str) -> list[_Token]:
    tokens: list[_Token] = []
    i = 0
    n = len(expr)

    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue

        if ch in {"(", ")", "[", "]", ","}:
            kind_map: dict[str, Literal["LPAREN", "RPAREN", "LBRACK", "RBRACK", "COMMA"]] = {
                "(": "LPAREN",
                ")": "RPAREN",
                "[": "LBRACK",
                "]": "RBRACK",
                ",": "COMMA",
            }
            tokens.append(_Token(kind_map[ch], ch))
            i += 1
            continue

        if expr.startswith(("==", "!=", "<=", ">="), i):
            tokens.append(_Token("OP", expr[i : i + 2]))
            i += 2
            continue

        if ch in {"<", ">"}:
            tokens.append(_Token("OP", ch))
            i += 1
            continue

        if ch in {"'", '"'}:
            quote = ch
            i += 1
            buf: list[str] = []
            closed = False
            while i < n:
                cur = expr[i]
                if cur == "\\" and i + 1 < n:
                    buf.append(expr[i + 1])
                    i += 2
                    continue
                if cur == quote:
                    closed = True
                    i += 1
                    break
                buf.append(cur)
                i += 1
            if not closed:
                raise PolicyError(f"Unterminated string literal in predicate: {expr!r}")
            tokens.append(_Token("STRING", "".join(buf)))
            continue

        if ch.isdigit() or (ch == "-" and i + 1 < n and expr[i + 1].isdigit()):
            start = i
            if ch == "-":
                i += 1
            has_dot = False
            while i < n and (expr[i].isdigit() or (expr[i] == "." and not has_dot)):
                if expr[i] == ".":
                    has_dot = True
                i += 1
            raw_num = expr[start:i]
            val: int | float = float(raw_num) if has_dot else int(raw_num)
            tokens.append(_Token("NUMBER", val))
            continue

        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (expr[i].isalnum() or expr[i] == "_"):
                i += 1
            word = expr[start:i]
            upper = word.upper()
            if upper == "AND":
                tokens.append(_Token("AND", "AND"))
            elif upper == "OR":
                tokens.append(_Token("OR", "OR"))
            elif upper == "IN":
                tokens.append(_Token("IN", "in"))
            elif word.lower() == "true":
                tokens.append(_Token("BOOL", True))
            elif word.lower() == "false":
                tokens.append(_Token("BOOL", False))
            elif word.lower() in {"null", "none"}:
                tokens.append(_Token("NULL", None))
            else:
                if word.startswith("__") and word.endswith("__"):
                    raise PolicyError(
                        f"Disallowed dunder identifier '{word}' in predicate: {expr!r}"
                    )
                tokens.append(_Token("IDENT", word))
            continue

        raise PolicyError(
            f"Unsupported character {ch!r} in predicate expression: {expr!r}",
            hint="Use restricted syntax: column <op> literal joined with AND / OR.",
        )

    return tokens


class _PredicateParser:
    def __init__(self, tokens: list[_Token], raw_expr: str) -> None:
        self._tokens = tokens
        self._pos = 0
        self._raw = raw_expr

    def _peek(self) -> _Token | None:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return None

    def _consume(self) -> _Token:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def parse(self) -> Predicate:
        if not self._tokens:
            raise PolicyError("Predicate expression cannot be empty.")
        node = self._parse_or()
        trailing = self._peek()
        if trailing is not None:
            raise PolicyError(
                f"Unexpected token {trailing.value!r} in predicate expression: {self._raw!r}"
            )
        return node

    def _parse_or(self) -> Predicate:
        left = self._parse_and()
        while (tok := self._peek()) is not None and tok.kind == "OR":
            self._consume()
            right = self._parse_and()
            left = CompoundPredicate(op="OR", left=left, right=right)
        return left

    def _parse_and(self) -> Predicate:
        left = self._parse_primary()
        while (tok := self._peek()) is not None and tok.kind == "AND":
            self._consume()
            right = self._parse_primary()
            left = CompoundPredicate(op="AND", left=left, right=right)
        return left

    def _parse_primary(self) -> Predicate:
        tok = self._peek()
        if tok is None:
            raise PolicyError(f"Unexpected end of predicate expression: {self._raw!r}")
        if tok.kind == "LPAREN":
            self._consume()
            inner = self._parse_or()
            closing = self._peek()
            if closing is None or closing.kind != "RPAREN":
                raise PolicyError(f"Missing closing ')' in predicate expression: {self._raw!r}")
            self._consume()
            return inner
        return self._parse_comparison()

    def _parse_literal(self) -> Any:
        tok = self._peek()
        if tok is None or tok.kind not in {"STRING", "NUMBER", "BOOL", "NULL"}:
            found = tok.value if tok is not None else "EOF"
            raise PolicyError(
                f"Expected literal value in predicate {self._raw!r}, found {found!r}."
            )
        self._consume()
        return tok.value

    def _parse_list(self) -> list[Any]:
        open_tok = self._consume()
        close_kind = "RBRACK" if open_tok.kind == "LBRACK" else "RPAREN"
        items: list[Any] = []
        if (tok := self._peek()) is not None and tok.kind == close_kind:
            self._consume()
            return items
        while True:
            items.append(self._parse_literal())
            nxt = self._peek()
            if nxt is None:
                raise PolicyError(f"Unterminated list literal in predicate: {self._raw!r}")
            if nxt.kind == "COMMA":
                self._consume()
                continue
            if nxt.kind == close_kind:
                self._consume()
                return items
            raise PolicyError(f"Unexpected token {nxt.value!r} in list literal: {self._raw!r}")

    def _parse_comparison(self) -> ComparisonPredicate:
        col_tok = self._peek()
        if col_tok is None or col_tok.kind != "IDENT":
            found = col_tok.value if col_tok is not None else "EOF"
            raise PolicyError(f"Expected column name in predicate {self._raw!r}, found {found!r}.")
        self._consume()

        op_tok = self._peek()
        if op_tok is None or op_tok.kind not in {"OP", "IN"}:
            found = op_tok.value if op_tok is not None else "EOF"
            raise PolicyError(
                f"Expected comparison operator in predicate {self._raw!r}, found {found!r}."
            )
        self._consume()
        op = str(op_tok.value)
        if op not in _ALLOWED_OPS:
            raise PolicyError(f"Operator {op!r} is not supported.")

        if op == "in":
            nxt = self._peek()
            if nxt is None or nxt.kind not in {"LBRACK", "LPAREN"}:
                raise PolicyError(
                    f"Operator 'in' requires a list literal like ['A', 'B'] in {self._raw!r}."
                )
            val: Any = self._parse_list()
        else:
            val = self._parse_literal()

        return ComparisonPredicate(feature=str(col_tok.value), op=op, value=val)


def parse_predicate_expression(expr: str) -> Predicate:
    """Parse a restricted slice predicate expression into a typed AST.

    Grammar: ``column op literal`` joined with ``AND`` / ``OR`` and optional
    parentheses. Supported operators: ``==``, ``!=``, ``<``, ``<=``, ``>``,
    ``>=``, ``in``. Never uses ``eval`` or ``pandas.eval``.
    """
    tokens = _tokenize_predicate(expr)
    return _PredicateParser(tokens, expr).parse()


def _format_literal(val: Any) -> str:
    if isinstance(val, str):
        escaped = val.replace("'", "\\'")
        return f"'{escaped}'"
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return "null"
    if isinstance(val, list):
        return "[" + ", ".join(_format_literal(v) for v in val) + "]"
    return str(val)


def format_predicate(pred: Predicate) -> str:
    """Render a :class:`Predicate` AST into a canonical definition string."""
    if isinstance(pred, ComparisonPredicate):
        return f"{pred.feature} {pred.op} {_format_literal(pred.value)}"
    return f"({format_predicate(pred.left)} {pred.op} {format_predicate(pred.right)})"


def extract_predicate_specs(pred: Predicate) -> list[PredicateSpec]:
    """Flatten a :class:`Predicate` AST into leaf :class:`PredicateSpec` items."""
    if isinstance(pred, ComparisonPredicate):
        return [pred.to_spec()]
    return extract_predicate_specs(pred.left) + extract_predicate_specs(pred.right)


def predicate_depth(pred: Predicate) -> int:
    """Count atomic comparison clauses in a predicate AST."""
    if isinstance(pred, ComparisonPredicate):
        return 1
    return predicate_depth(pred.left) + predicate_depth(pred.right)


def evaluate_predicate(df: pd.DataFrame, predicate: Predicate) -> NDArray[np.bool_]:
    """Evaluate a parsed :class:`Predicate` safely against ``df``."""
    if isinstance(predicate, CompoundPredicate):
        left_mask = evaluate_predicate(df, predicate.left)
        right_mask = evaluate_predicate(df, predicate.right)
        if predicate.op == "AND":
            return left_mask & right_mask
        return left_mask | right_mask

    col = predicate.feature
    if col not in df.columns:
        raise PolicyError(
            f"Slice predicate references column '{col}' which is not in dataset.",
            hint=f"Available columns: {sorted(df.columns.tolist())}",
        )

    series = df[col]
    op = predicate.op
    val = predicate.value

    if op == "in":
        return series.isin(val).fillna(False).to_numpy(dtype=bool)
    if op == "==":
        if val is None:
            return np.asarray(series.isna().to_numpy(), dtype=bool)
        if val == "__missing__":
            return np.asarray(series.isna().to_numpy(), dtype=bool)
        return np.asarray((series == val).fillna(False).to_numpy(), dtype=bool)
    if op == "!=":
        if val is None:
            return np.asarray(series.notna().to_numpy(), dtype=bool)
        return np.asarray((series != val).fillna(True).to_numpy(), dtype=bool)

    numeric = pd.to_numeric(series, errors="coerce")
    if not isinstance(val, int | float) or isinstance(val, bool):
        raise PolicyError(
            f"Ordering operator '{op}' on '{col}' requires a numeric literal, got {val!r}."
        )
    if op == "<":
        return np.asarray((numeric < val).fillna(False).to_numpy(), dtype=bool)
    if op == "<=":
        return np.asarray((numeric <= val).fillna(False).to_numpy(), dtype=bool)
    if op == ">":
        return np.asarray((numeric > val).fillna(False).to_numpy(), dtype=bool)
    if op == ">=":
        return np.asarray((numeric >= val).fillna(False).to_numpy(), dtype=bool)
    raise PolicyError(f"Unsupported operator '{op}'.")  # pragma: no cover


def stable_slice_id(definition: str) -> str:
    """Compute a deterministic short SHA-256 slice ID from a canonical definition."""
    digest = hashlib.sha256(definition.encode("utf-8")).hexdigest()[:12]
    return f"s_{digest}"


def _is_categorical_feature(series: pd.Series[Any], max_categories: int) -> bool:
    if pd.api.types.is_bool_dtype(series) or not pd.api.types.is_numeric_dtype(series):
        return True
    return int(series.nunique(dropna=True)) <= max_categories


def _generate_categorical_depth1(
    series: pd.Series[Any],
    feature: str,
    cfg: SlicingConfig,
) -> list[tuple[str, PredicateSpec, NDArray[np.bool_]]]:
    candidates: list[tuple[str, PredicateSpec, NDArray[np.bool_]]] = []
    na_mask = series.isna().to_numpy(dtype=bool)
    if np.any(na_mask):
        defn = f"{feature} == '__missing__'"
        candidates.append(
            (defn, PredicateSpec(feature=feature, op="==", value="__missing__"), na_mask)
        )

    non_null = series.loc[~na_mask]
    if non_null.empty:
        return candidates

    counts = non_null.value_counts(dropna=True)
    # Sort by descending count, then deterministic string representation.
    ordered_vals = sorted(
        counts.items(),
        key=lambda kv: (-int(kv[1]), str(kv[0])),
    )
    top_vals = [val for val, _ in ordered_vals[: cfg.max_categories]]
    has_other = len(ordered_vals) > cfg.max_categories

    for val in top_vals:
        mask = (~na_mask) & (series == val).fillna(False).to_numpy(dtype=bool)
        py_val = val.item() if hasattr(val, "item") else val
        defn = f"{feature} == {_format_literal(py_val)}"
        candidates.append((defn, PredicateSpec(feature=feature, op="==", value=py_val), mask))

    if has_other:
        other_mask = (~na_mask) & (~series.isin(top_vals)).fillna(False).to_numpy(dtype=bool)
        defn = f"{feature} == '__other__'"
        candidates.append(
            (defn, PredicateSpec(feature=feature, op="==", value="__other__"), other_mask)
        )

    return candidates


def _generate_numeric_depth1(
    series: pd.Series[Any],
    feature: str,
    cfg: SlicingConfig,
) -> list[tuple[str, PredicateSpec, NDArray[np.bool_]]]:
    candidates: list[tuple[str, PredicateSpec, NDArray[np.bool_]]] = []
    na_mask = series.isna().to_numpy(dtype=bool)
    if np.any(na_mask):
        defn = f"{feature} == '__missing__'"
        candidates.append(
            (defn, PredicateSpec(feature=feature, op="==", value="__missing__"), na_mask)
        )

    non_null = pd.to_numeric(series.loc[~na_mask], errors="coerce").dropna()
    if non_null.empty:
        return candidates

    binned = pd.qcut(non_null, q=cfg.numeric_bins, duplicates="drop")
    if isinstance(binned.dtype, pd.CategoricalDtype):
        intervals = list(binned.cat.categories)
        codes = binned.cat.codes.to_numpy()
        non_null_indices = non_null.index.to_numpy()
        for code_idx, interval in enumerate(intervals):
            mask = np.zeros(len(series), dtype=bool)
            selected = non_null_indices[codes == code_idx]
            mask[series.index.get_indexer(selected)] = True
            left_bracket = "[" if interval.closed_left else "("
            right_bracket = "]" if interval.closed_right else ")"
            left_val = round(float(interval.left), 6)
            right_val = round(float(interval.right), 6)
            interval_str = f"{left_bracket}{left_val:g}, {right_val:g}{right_bracket}"
            defn = f"{feature} in {interval_str}"
            spec = PredicateSpec(
                feature=feature,
                op="interval",
                value={
                    "left": float(interval.left),
                    "right": float(interval.right),
                    "closed": str(interval.closed),
                },
            )
            candidates.append((defn, spec, mask))
    return candidates


def generate_slices_with_stats(
    df: pd.DataFrame,
    cfg: SlicingConfig,
    *,
    feature_columns: Sequence[str] | None = None,
    protected_wheres: Sequence[str] = (),
) -> SliceGenerationResult:
    """Generate depth-1 and depth-2 slices plus protected slices with filtering stats."""
    if df.empty:
        return SliceGenerationResult(slices=[], skipped_low_support=0, skipped_pair_cap=0)

    cols = list(feature_columns) if feature_columns is not None else [str(c) for c in df.columns]
    cols = sorted(cols)

    depth1_by_feature: dict[str, list[Slice]] = {}
    depth1_slices: list[Slice] = []
    skipped_low_support = 0

    for feat in cols:
        series = df[feat]
        if _is_categorical_feature(series, cfg.max_categories):
            raw_candidates = _generate_categorical_depth1(series, feat, cfg)
        else:
            raw_candidates = _generate_numeric_depth1(series, feat, cfg)

        surviving: list[Slice] = []
        for defn, spec, mask in raw_candidates:
            support = int(np.sum(mask))
            if support < cfg.min_slice_support:
                skipped_low_support += 1
                continue
            slc = Slice(
                id=stable_slice_id(defn),
                definition=defn,
                predicates=[spec],
                depth=1,
                parents=[],
                mask=mask,
                n=support,
                protected=False,
            )
            surviving.append(slc)
            depth1_slices.append(slc)
        if surviving:
            depth1_by_feature[feat] = surviving

    depth2_slices: list[Slice] = []
    skipped_pair_cap = 0
    if cfg.max_depth == 2 and len(depth1_by_feature) >= 2:
        feat_names = sorted(depth1_by_feature.keys())
        pairs_checked = 0
        for idx_a, feat_a in enumerate(feat_names):
            for feat_b in feat_names[idx_a + 1 :]:
                for s_a in depth1_by_feature[feat_a]:
                    for s_b in depth1_by_feature[feat_b]:
                        if pairs_checked >= cfg.max_depth2_pairs:
                            skipped_pair_cap += 1
                            continue
                        pairs_checked += 1
                        combined_mask = s_a.mask & s_b.mask
                        support = int(np.sum(combined_mask))
                        if support < cfg.min_slice_support:
                            skipped_low_support += 1
                            continue
                        defn = f"{s_a.definition} AND {s_b.definition}"
                        depth2_slices.append(
                            Slice(
                                id=stable_slice_id(defn),
                                definition=defn,
                                predicates=s_a.predicates + s_b.predicates,
                                depth=2,
                                parents=[s_a.id, s_b.id],
                                mask=combined_mask,
                                n=support,
                                protected=False,
                            )
                        )

    if skipped_pair_cap > 0:
        logger.info(
            "Skipped %d depth-2 slice pairs due to max_depth2_pairs=%d cap.",
            skipped_pair_cap,
            cfg.max_depth2_pairs,
        )

    slices_by_id: dict[str, Slice] = {s.id: s for s in (depth1_slices + depth2_slices)}

    for where_expr in protected_wheres:
        ast = parse_predicate_expression(where_expr)
        mask = evaluate_predicate(df, ast)
        support = int(np.sum(mask))
        defn = where_expr.strip()
        canon_defn = format_predicate(ast)
        canon_id = stable_slice_id(canon_defn)
        if canon_id in slices_by_id:
            existing = slices_by_id[canon_id]
            slices_by_id[canon_id] = Slice(
                id=existing.id,
                definition=existing.definition,
                predicates=existing.predicates,
                depth=existing.depth,
                parents=existing.parents,
                mask=existing.mask,
                n=existing.n,
                protected=True,
            )
        else:
            slices_by_id[canon_id] = Slice(
                id=canon_id,
                definition=defn,
                predicates=extract_predicate_specs(ast),
                depth=predicate_depth(ast),
                parents=[],
                mask=mask,
                n=support,
                protected=True,
            )

    ordered = sorted(slices_by_id.values(), key=lambda s: (s.depth, s.definition, s.id))
    return SliceGenerationResult(
        slices=ordered,
        skipped_low_support=skipped_low_support,
        skipped_pair_cap=skipped_pair_cap,
    )


def generate_slices(
    df: pd.DataFrame,
    cfg: SlicingConfig,
    *,
    feature_columns: Sequence[str] | None = None,
    protected_wheres: Sequence[str] = (),
) -> list[Slice]:
    """Generate slices for ``df`` according to ``cfg``."""
    return generate_slices_with_stats(
        df,
        cfg,
        feature_columns=feature_columns,
        protected_wheres=protected_wheres,
    ).slices

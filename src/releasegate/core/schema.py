"""Strict Pydantic v2 schemas for ReleaseGate policies, datasets, and reports."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from releasegate.core.errors import PolicyError

if TYPE_CHECKING:
    import pandas as pd

TaskType = Literal["binary_classification", "multiclass_classification", "regression"]
MetricType = Literal["accuracy", "f1", "precision", "recall", "auc", "rmse", "mae"]
AverageType = Literal["binary", "macro"]
InsufficientDataAction = Literal["warn", "fail"]
Verdict = Literal["PASS", "WARN", "FAIL"]
RuleStatus = Literal["pass", "warn", "fail"]
SliceClassification = Literal["regression", "suspected", "improvement", "ok"]

_CLASSIFICATION_METRICS: frozenset[str] = frozenset(
    {"accuracy", "f1", "precision", "recall", "auc"}
)
_REGRESSION_METRICS: frozenset[str] = frozenset({"rmse", "mae"})
_AVERAGED_METRICS: frozenset[str] = frozenset({"f1", "precision", "recall"})


class _StrictModel(BaseModel):
    """Base model forbidding unknown fields and enforcing immutability."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ColumnMapping(_StrictModel):
    """Mapping from logical ReleaseGate roles to dataset column names."""

    id: str | None = "id"
    label: str | None = "label"
    baseline_pred: str = "baseline_pred"
    candidate_pred: str = "candidate_pred"
    baseline_score: str | None = "baseline_score"
    candidate_score: str | None = "candidate_score"
    baseline_latency_ms: str | None = "baseline_latency_ms"
    candidate_latency_ms: str | None = "candidate_latency_ms"
    timestamp: str | None = "timestamp"


class DataConfig(_StrictModel):
    """Dataset task, column mapping, and validation configuration."""

    task: TaskType = "binary_classification"
    positive_label: int | str | bool = 1
    columns: ColumnMapping = Field(default_factory=ColumnMapping)
    slice_features: Literal["auto"] | list[str] = "auto"
    exclude_features: list[str] = Field(default_factory=list)
    min_rows: int = Field(default=500, ge=1)
    strict: bool = False


class SlicingConfig(_StrictModel):
    """Automatic slice generation configuration."""

    max_depth: Literal[1, 2] = 2
    min_slice_support: int = Field(default=200, ge=1)
    numeric_bins: int = Field(default=5, ge=2, le=50)
    max_categories: int = Field(default=20, ge=2, le=200)
    max_depth2_pairs: int = Field(default=5000, ge=1)
    discover_with_tree: bool = False


class StatisticsConfig(_StrictModel):
    """Statistical testing and multiple-comparison control parameters."""

    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    bootstrap_resamples: int = Field(default=2000, ge=100, le=50000)
    random_seed: int = Field(default=1234, ge=0)


class ProtectedSliceRule(_StrictModel):
    """Stricter regression threshold for a named slice expression."""

    where: str = Field(min_length=1)
    max_regression: float = Field(ge=0.0)


class OverallDeltaRule(_StrictModel):
    """Gate on the overall normalized metric delta."""

    id: str = Field(min_length=1)
    type: Literal["overall_delta"]
    min_delta: float


class SliceDeltaRule(_StrictModel):
    """Gate on per-slice statistically significant regressions."""

    id: str = Field(min_length=1)
    type: Literal["slice_delta"]
    max_regression: float = Field(ge=0.0)
    protected_slices: list[ProtectedSliceRule] = Field(default_factory=list)


class LatencyP95Rule(_StrictModel):
    """Gate on candidate p95 latency in milliseconds."""

    id: str = Field(min_length=1)
    type: Literal["latency_p95"]
    max_ms: float = Field(gt=0.0)


class LatencyP95RatioRule(_StrictModel):
    """Gate on candidate-to-baseline p95 latency ratio."""

    id: str = Field(min_length=1)
    type: Literal["latency_p95_ratio"]
    max_ratio: float = Field(gt=0.0)


class CalibrationDeltaRule(_StrictModel):
    """Gate on Expected Calibration Error (ECE) increase."""

    id: str = Field(min_length=1)
    type: Literal["calibration_delta"]
    max_ece_increase: float = Field(ge=0.0)


class DisagreementRateRule(_StrictModel):
    """Gate on prediction disagreement rate (used in no-label mode)."""

    id: str = Field(min_length=1)
    type: Literal["disagreement_rate"]
    max_rate: float = Field(ge=0.0, le=1.0)


PolicyRule = Annotated[
    OverallDeltaRule
    | SliceDeltaRule
    | LatencyP95Rule
    | LatencyP95RatioRule
    | CalibrationDeltaRule
    | DisagreementRateRule,
    Field(discriminator="type"),
]


class Policy(_StrictModel):
    """Validated ReleaseGate YAML policy with effective defaults."""

    version: Literal[1] = 1
    data: DataConfig = Field(default_factory=DataConfig)
    metric: MetricType = "f1"
    average: AverageType = "binary"
    slicing: SlicingConfig = Field(default_factory=SlicingConfig)
    statistics: StatisticsConfig = Field(default_factory=StatisticsConfig)
    rules: list[PolicyRule] = Field(min_length=1)
    on_insufficient_data: InsufficientDataAction = "warn"

    @model_validator(mode="after")
    def _validate_consistency(self) -> Policy:
        rule_ids = [rule.id for rule in self.rules]
        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("Policy rule IDs must be unique.")

        task = self.data.task
        if task == "regression" and self.metric in _CLASSIFICATION_METRICS:
            raise ValueError(
                f"Metric '{self.metric}' is invalid for regression tasks; use 'rmse' or 'mae'."
            )
        if task != "regression" and self.metric in _REGRESSION_METRICS:
            raise ValueError(
                f"Metric '{self.metric}' is only valid for regression tasks, not '{task}'."
            )
        if task == "multiclass_classification":
            if self.metric == "auc":
                raise ValueError("Metric 'auc' is only supported for binary_classification.")
            if self.metric in _AVERAGED_METRICS and self.average == "binary":
                raise ValueError(
                    f"Metric '{self.metric}' requires average='macro' for multiclass tasks."
                )

        if isinstance(self.data.slice_features, list) and len(self.data.slice_features) == 0:
            raise ValueError("data.slice_features cannot be an empty list; use 'auto' or >= 1 col.")

        return self


class DatasetMeta(_StrictModel):
    """Metadata and data-quality summary produced during dataset loading."""

    rows: int = Field(ge=0)
    rows_with_label: int = Field(ge=0)
    excluded_null_labels: int = Field(ge=0)
    feature_columns: list[str]
    ignored_constant_columns: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    data_hash: str
    resolved_columns: dict[str, str | None]


@dataclass(frozen=True)
class Dataset:
    """Validated dataset wrapper returned by :func:`releasegate.core.loader.load_dataset`."""

    df: pd.DataFrame
    meta: DatasetMeta
    feature_columns: list[str]
    has_label: bool
    has_scores: bool
    has_latency: bool


class PredicateSpec(_StrictModel):
    """Serializable predicate condition within a slice definition."""

    feature: str
    op: str
    value: Any


class OverallResult(_StrictModel):
    """Overall paired comparison metrics across all labeled rows."""

    metric: str
    baseline: float | None = None
    candidate: float | None = None
    delta: float | None = None
    ci95: tuple[float, float] | None = None
    n: int = Field(ge=0)
    confusion_counts: dict[str, int] | None = None
    disagreement_rate: float | None = None


class SliceResult(_StrictModel):
    """Per-slice statistical comparison and classification result."""

    id: str
    definition: str
    predicates: list[PredicateSpec]
    depth: int = Field(ge=1)
    parents: list[str] = Field(default_factory=list)
    n: int = Field(ge=1)
    baseline: float | None = None
    candidate: float | None = None
    delta: float | None = None
    ci95: tuple[float, float] | None = None
    p_raw: float = Field(ge=0.0, le=1.0)
    p_adjusted: float = Field(ge=0.0, le=1.0)
    test: str
    b: int | None = None
    c: int | None = None
    classification: SliceClassification
    exploratory: bool = False
    protected: bool = False


class RuleResult(_StrictModel):
    """Evaluation outcome for a single policy rule."""

    id: str
    type: str
    status: RuleStatus
    message: str
    evidence_slices: list[str] = Field(default_factory=list)
    observed: float | None = None
    threshold: float | None = None


class LatencyResult(_StrictModel):
    """Latency summary metrics (p95 and ratio)."""

    baseline_p95_ms: float
    candidate_p95_ms: float
    ratio: float
    baseline_ci95: tuple[float, float] | None = None
    candidate_ci95: tuple[float, float] | None = None
    ratio_ci95: tuple[float, float] | None = None


class DataQualitySummary(_StrictModel):
    """Data-quality summary embedded in reports."""

    rows: int = Field(ge=0)
    rows_with_label: int = Field(ge=0)
    excluded_null_labels: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)


class ReportMeta(_StrictModel):
    """Reproducibility metadata embedded in reports."""

    tool_version: str
    report_version: Literal[1] = 1
    data_hash: str
    policy_hash: str
    random_seed: int
    slices_tested: int = Field(ge=0)
    slices_skipped_low_support: int = Field(ge=0)
    runtime_seconds: float = Field(ge=0.0)
    created_at: str


class Report(_StrictModel):
    """Canonical ReleaseGate JSON report schema (version 1)."""

    report_version: Literal[1] = 1
    verdict: Verdict
    summary: str
    overall: OverallResult
    rules: list[RuleResult]
    slices: list[SliceResult]
    latency: LatencyResult | None = None
    data_quality: DataQualitySummary
    effective_policy: dict[str, Any]
    meta: ReportMeta

    def to_json(self, *, indent: int = 2) -> str:
        """Serialize the report to canonical deterministic JSON."""
        return self.model_dump_json(indent=indent)

    def to_markdown(self) -> str:
        """Render the report as PR-comment Markdown."""
        from releasegate.core.report import render_markdown

        return render_markdown(self)

    def to_html(self) -> str:
        """Render the report as a standalone offline HTML document."""
        from releasegate.core.report import render_html

        return render_html(self)


def compute_policy_hash(policy: Policy) -> str:
    """Compute a deterministic SHA-256 hash of the effective policy."""
    canonical = json.dumps(policy.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def load_policy_from_yaml(yaml_text: str) -> Policy:
    """Parse and strictly validate a YAML policy string.

    Args:
        yaml_text: Raw YAML policy document.

    Returns:
        Validated :class:`Policy` instance with defaults materialized.

    Raises:
        PolicyError: If the YAML syntax or schema is invalid.
    """
    try:
        raw = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise PolicyError(
            f"Invalid YAML syntax in policy: {exc}",
            hint="Fix the YAML formatting and retry.",
        ) from exc

    if not isinstance(raw, dict):
        raise PolicyError(
            "Policy YAML must parse to a mapping/object at the top level.",
            hint="Ensure the policy file starts with key-value fields such as 'version: 1'.",
        )

    try:
        return Policy.model_validate(raw)
    except ValidationError as exc:
        raise PolicyError(
            f"Policy validation failed:\n{exc}",
            hint="Check field names and types against docs/policy-reference.md.",
        ) from exc


def load_policy(path: str | Path) -> Policy:
    """Load and strictly validate a policy YAML file from disk.

    Args:
        path: Path to the YAML policy file.

    Returns:
        Validated :class:`Policy` instance.

    Raises:
        PolicyError: If the file cannot be read or fails validation.
    """
    policy_path = Path(path)
    try:
        text = policy_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PolicyError(
            f"Cannot read policy file '{policy_path}': {exc}",
            hint="Verify that the policy path exists and is readable.",
        ) from exc
    return load_policy_from_yaml(text)

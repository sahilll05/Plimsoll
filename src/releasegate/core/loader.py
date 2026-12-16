"""Dataset loading, validation, and canonical hashing for ReleaseGate."""

from __future__ import annotations

import csv
import hashlib
import io
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from releasegate.core.errors import DataValidationError
from releasegate.core.schema import Dataset, DatasetMeta, Policy

logger = logging.getLogger(__name__)

# Standard missing-value tokens excluding literal "NA" (commonly North America).
_CSV_NA_VALUES: list[str] = [
    "",
    "#N/A",
    "#N/A N/A",
    "#NA",
    "-1.#IND",
    "-1.#QNAN",
    "-NaN",
    "-nan",
    "1.#IND",
    "1.#QNAN",
    "<NA>",
    "N/A",
    "NULL",
    "NaN",
    "None",
    "n/a",
    "nan",
    "null",
]


def _check_unique_columns(columns: list[str]) -> None:
    seen: set[str] = set()
    duplicates: list[str] = []
    for col in columns:
        if col in seen and col not in duplicates:
            duplicates.append(col)
        seen.add(col)
    if duplicates:
        raise DataValidationError(
            f"Duplicate column names found in dataset: {duplicates}.",
            hint="Ensure every column name in the input file is unique.",
        )


def _check_csv_header_unique(raw_bytes: bytes) -> None:
    first_line = raw_bytes.splitlines()[0].decode("utf-8", errors="replace") if raw_bytes else ""
    if not first_line:
        raise DataValidationError(
            "Input CSV file is empty.",
            hint="Provide a CSV file with a header row and prediction records.",
        )
    header = next(csv.reader([first_line]))
    _check_unique_columns(header)


def _read_dataframe(data: str | Path | bytes | pd.DataFrame) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        _check_unique_columns([str(c) for c in data.columns])
        return data.copy()

    if isinstance(data, bytes):
        _check_csv_header_unique(data)
        try:
            return pd.read_csv(
                io.BytesIO(data),
                keep_default_na=False,
                na_values=_CSV_NA_VALUES,
            )
        except Exception as exc:
            raise DataValidationError(
                f"Failed to parse CSV bytes: {exc}",
                hint="Verify the CSV encoding (UTF-8) and delimiter formatting.",
            ) from exc

    path = Path(data)
    if not path.exists() or not path.is_file():
        raise DataValidationError(
            f"Input data file not found: '{path}'.",
            hint="Verify the --data path points to an existing CSV or Parquet file.",
        )

    suffix = path.suffix.lower()
    if suffix == ".csv":
        try:
            raw_bytes = path.read_bytes()
        except OSError as exc:
            raise DataValidationError(
                f"Cannot read CSV file '{path}': {exc}",
                hint="Check file permissions and path.",
            ) from exc
        _check_csv_header_unique(raw_bytes)
        try:
            return pd.read_csv(
                io.BytesIO(raw_bytes),
                keep_default_na=False,
                na_values=_CSV_NA_VALUES,
            )
        except Exception as exc:
            raise DataValidationError(
                f"Failed to parse CSV file '{path}': {exc}",
                hint="Verify the CSV formatting and header row.",
            ) from exc

    if suffix in {".parquet", ".pq"}:
        try:
            df = pd.read_parquet(path)
        except ImportError as exc:
            raise DataValidationError(
                "Parquet support requires optional CLI dependencies (pyarrow).",
                hint="Install with 'pip install releasegate[cli]' or convert the file to CSV.",
            ) from exc
        except Exception as exc:
            raise DataValidationError(
                f"Failed to read Parquet file '{path}': {exc}",
                hint="Verify the Parquet file is valid and uncorrupted.",
            ) from exc
        _check_unique_columns([str(c) for c in df.columns])
        return df

    raise DataValidationError(
        f"Unsupported file extension '{suffix}' for '{path}'.",
        hint="Provide a '.csv' or '.parquet' file.",
    )


def _resolve_columns(df: pd.DataFrame, policy: Policy) -> dict[str, str | None]:
    available = set(df.columns)
    cols_cfg = policy.data.columns
    explicitly_set = cols_cfg.model_fields_set

    resolved: dict[str, str | None] = {}
    for role in ("baseline_pred", "candidate_pred"):
        name = getattr(cols_cfg, role)
        if name not in available:
            raise DataValidationError(
                f"Required column '{name}' (for '{role}') not found in dataset.",
                hint=f"Map '{role}' under data.columns in policy.yaml. "
                f"Available columns: {sorted(available)}",
            )
        resolved[role] = name

    optional_roles = (
        "id",
        "label",
        "baseline_score",
        "candidate_score",
        "baseline_latency_ms",
        "candidate_latency_ms",
        "timestamp",
    )
    for role in optional_roles:
        configured = getattr(cols_cfg, role)
        if role in explicitly_set:
            if configured is None:
                resolved[role] = None
            elif configured not in available:
                raise DataValidationError(
                    f"Mapped column '{configured}' (for '{role}') not found in dataset.",
                    hint=f"Update data.columns.{role} or add the column to your dataset.",
                )
            else:
                resolved[role] = configured
        else:
            resolved[role] = configured if (configured and configured in available) else None

    needs_scores = policy.metric == "auc" or any(
        r.type == "calibration_delta" for r in policy.rules
    )
    has_base_score = resolved["baseline_score"] is not None
    has_cand_score = resolved["candidate_score"] is not None
    if has_base_score != has_cand_score:
        raise DataValidationError(
            "Both 'baseline_score' and 'candidate_score' must be provided together.",
            hint="Map both score columns under data.columns or omit both.",
        )
    if needs_scores and not (has_base_score and has_cand_score):
        raise DataValidationError(
            f"Policy requires probability score columns for metric '{policy.metric}' "
            "or calibration rules, but they were not found.",
            hint="Configure data.columns.baseline_score and candidate_score.",
        )

    needs_latency = any(r.type in {"latency_p95", "latency_p95_ratio"} for r in policy.rules)
    has_base_lat = resolved["baseline_latency_ms"] is not None
    has_cand_lat = resolved["candidate_latency_ms"] is not None
    if has_base_lat != has_cand_lat:
        raise DataValidationError(
            "Both 'baseline_latency_ms' and 'candidate_latency_ms' must be provided together.",
            hint="Map both latency columns under data.columns or omit both.",
        )
    if needs_latency and not (has_base_lat and has_cand_lat):
        raise DataValidationError(
            "Policy contains latency rules, but latency columns were not found.",
            hint="Configure data.columns.baseline_latency_ms and candidate_latency_ms.",
        )

    return resolved


def _check_no_nulls(df: pd.DataFrame, col: str, role: str) -> None:
    null_mask = df[col].isna()
    null_count = int(null_mask.sum())
    if null_count > 0:
        bad_indices = df.index[null_mask].tolist()[:5]
        raise DataValidationError(
            f"Column '{col}' ({role}) contains {null_count} null values "
            f"(first 5 row indices: {bad_indices}).",
            hint="Drop or impute missing predictions before running ReleaseGate.",
        )


def _check_numeric_range(
    df: pd.DataFrame,
    col: str,
    role: str,
    *,
    min_val: float | None = None,
    max_val: float | None = None,
) -> None:
    _check_no_nulls(df, col, role)
    numeric = pd.to_numeric(df[col], errors="coerce")
    non_numeric_mask = numeric.isna()
    if non_numeric_mask.any():
        bad_indices = df.index[non_numeric_mask].tolist()[:5]
        count = int(non_numeric_mask.sum())
        raise DataValidationError(
            f"Column '{col}' ({role}) has {count} non-numeric values "
            f"(first 5 row indices: {bad_indices}).",
            hint=f"Ensure '{col}' contains finite numbers.",
        )
    arr = numeric.to_numpy(dtype=np.float64)
    non_finite = ~np.isfinite(arr)
    if non_finite.any():
        bad_indices = df.index[non_finite].tolist()[:5]
        raise DataValidationError(
            f"Column '{col}' ({role}) contains {int(non_finite.sum())} non-finite values "
            f"(first 5 row indices: {bad_indices}).",
            hint=f"Remove NaN/Inf values from '{col}'.",
        )
    if min_val is not None:
        below = arr < min_val
        if below.any():
            bad_indices = df.index[below].tolist()[:5]
            raise DataValidationError(
                f"Column '{col}' ({role}) has {int(below.sum())} values < {min_val} "
                f"(first 5 row indices: {bad_indices}).",
                hint=f"Ensure all values in '{col}' are >= {min_val}.",
            )
    if max_val is not None:
        above = arr > max_val
        if above.any():
            bad_indices = df.index[above].tolist()[:5]
            raise DataValidationError(
                f"Column '{col}' ({role}) has {int(above.sum())} values > {max_val} "
                f"(first 5 row indices: {bad_indices}).",
                hint=f"Ensure all values in '{col}' are <= {max_val}.",
            )


def _compute_data_hash(df: pd.DataFrame) -> str:
    sorted_cols = sorted(df.columns.tolist())
    csv_bytes = (
        df[sorted_cols]
        .to_csv(index=False, lineterminator="\n", float_format="%.12g")
        .encode("utf-8")
    )
    digest = hashlib.sha256(csv_bytes).hexdigest()
    return f"sha256:{digest}"


def load_dataset(
    data: str | Path | bytes | pd.DataFrame,
    policy: Policy,
    *,
    max_cells: int | None = None,
) -> Dataset:
    """Load, validate, and fingerprint a paired prediction log dataset.

    Args:
        data: Path to CSV/Parquet file, raw UTF-8 CSV bytes, or a DataFrame.
        policy: Validated ReleaseGate policy specifying column mappings and checks.
        max_cells: Optional row * column limit for memory protection (e.g. 2M in web).

    Returns:
        Validated :class:`Dataset` object ready for evaluation and slicing.

    Raises:
        DataValidationError: If any validation rule in PROJECT_DETAIL §6.2 fails.
    """
    df = _read_dataframe(data)
    df.columns = [str(c) for c in df.columns]

    n_rows, n_cols = df.shape
    if max_cells is not None and n_rows * n_cols > max_cells:
        raise DataValidationError(
            f"Dataset size ({n_rows:,} rows x {n_cols} cols = {n_rows * n_cols:,} cells) "
            f"exceeds configured limit of {max_cells:,} cells.",
            hint="Use the ReleaseGate CLI for large datasets or downsample your evaluation log.",
        )

    if n_rows < policy.data.min_rows:
        raise DataValidationError(
            f"Dataset has {n_rows} rows, which is below minimum required {policy.data.min_rows}.",
            hint="Provide at least min_rows records or adjust data.min_rows in policy.yaml.",
        )

    resolved = _resolve_columns(df, policy)
    warnings: list[str] = []

    base_col = resolved["baseline_pred"]
    cand_col = resolved["candidate_pred"]
    assert base_col is not None and cand_col is not None
    _check_no_nulls(df, base_col, "baseline_pred")
    _check_no_nulls(df, cand_col, "candidate_pred")

    id_col = resolved["id"]
    if id_col is not None:
        dup_mask = df[id_col].duplicated()
        dup_count = int(dup_mask.sum())
        if dup_count > 0:
            msg = f"Found {dup_count} duplicate row identifiers in column '{id_col}'."
            if policy.data.strict:
                raise DataValidationError(
                    msg,
                    hint="Deduplicate rows or set data.strict: false in policy.yaml.",
                )
            warnings.append(msg)

    label_col = resolved["label"]
    has_label = False
    rows_with_label = 0
    excluded_null_labels = 0
    if label_col is not None:
        null_label_count = int(df[label_col].isna().sum())
        excluded_null_labels = null_label_count
        rows_with_label = n_rows - null_label_count
        if null_label_count > 0:
            frac = null_label_count / n_rows
            warnings.append(
                f"Label column '{label_col}' has {null_label_count} null values "
                f"({frac:.2%}); those rows are excluded from label-based metrics."
            )
        has_label = rows_with_label > 0

    if policy.data.task == "regression":
        _check_numeric_range(df, base_col, "baseline_pred")
        _check_numeric_range(df, cand_col, "candidate_pred")
        if has_label and label_col is not None:
            labeled_df = df.loc[df[label_col].notna()]
            _check_numeric_range(labeled_df, label_col, "label")
    elif has_label and label_col is not None:
        valid_labels = set(df.loc[df[label_col].notna(), label_col].unique().tolist())
        base_vals = set(df[base_col].unique().tolist())
        cand_vals = set(df[cand_col].unique().tolist())
        unexpected = (base_vals | cand_vals) - valid_labels
        if unexpected:
            raise DataValidationError(
                f"Predicted class values {sorted(unexpected, key=str)} are not present in "
                f"label column '{label_col}' ({sorted(valid_labels, key=str)}).",
                hint="Ensure baseline_pred, candidate_pred, and label use identical class labels.",
            )

    has_scores = resolved["baseline_score"] is not None
    if has_scores:
        base_score_col = resolved["baseline_score"]
        cand_score_col = resolved["candidate_score"]
        assert base_score_col is not None and cand_score_col is not None
        _check_numeric_range(df, base_score_col, "baseline_score", min_val=0.0, max_val=1.0)
        _check_numeric_range(df, cand_score_col, "candidate_score", min_val=0.0, max_val=1.0)

    has_latency = resolved["baseline_latency_ms"] is not None
    if has_latency:
        base_lat_col = resolved["baseline_latency_ms"]
        cand_lat_col = resolved["candidate_latency_ms"]
        assert base_lat_col is not None and cand_lat_col is not None
        _check_numeric_range(df, base_lat_col, "baseline_latency_ms", min_val=0.0)
        _check_numeric_range(df, cand_lat_col, "candidate_latency_ms", min_val=0.0)

    system_cols = {c for c in resolved.values() if c is not None} | set(
        policy.data.exclude_features
    )
    if policy.data.slice_features == "auto":
        raw_features = [c for c in df.columns if c not in system_cols]
    else:
        raw_features = list(policy.data.slice_features)
        missing_feats = [c for c in raw_features if c not in df.columns]
        if missing_feats:
            raise DataValidationError(
                f"Configured slice_features not found in dataset: {missing_feats}.",
                hint="Check data.slice_features in policy.yaml against dataset column names.",
            )

    if len(raw_features) == 0:
        raise DataValidationError(
            "Dataset has 0 feature columns available for slicing.",
            hint="Include at least 1 feature column not excluded by data.exclude_features.",
        )

    active_features: list[str] = []
    ignored_constant: list[str] = []
    for feat in raw_features:
        null_frac = float(df[feat].isna().mean())
        if null_frac > 0.5:
            warnings.append(f"Feature '{feat}' has {null_frac:.1%} null values (> 50% threshold).")
        if int(df[feat].nunique(dropna=False)) <= 1:
            ignored_constant.append(feat)
            warnings.append(f"Constant feature '{feat}' ignored for slicing.")
        else:
            active_features.append(feat)

    data_hash = _compute_data_hash(df)
    logger.debug("Loaded dataset: rows=%d cols=%d hash=%s", n_rows, n_cols, data_hash)

    meta = DatasetMeta(
        rows=n_rows,
        rows_with_label=rows_with_label,
        excluded_null_labels=excluded_null_labels,
        feature_columns=active_features,
        ignored_constant_columns=ignored_constant,
        warnings=warnings,
        data_hash=data_hash,
        resolved_columns=resolved,
    )
    return Dataset(
        df=df,
        meta=meta,
        feature_columns=active_features,
        has_label=has_label,
        has_scores=has_scores,
        has_latency=has_latency,
    )

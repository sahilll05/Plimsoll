# ADR-0003: Canonical Data Hashing Scheme

## Context
Every ReleaseGate report must include a deterministic `data_hash` (`sha256:...`) so runs can be verified and reproduced regardless of whether the input log was loaded from CSV, Parquet, or an in-memory DataFrame, and regardless of input column ordering or OS line endings.

## Decision
Compute `data_hash` in `core/loader.py` as follows:
1. Select all columns of the loaded DataFrame in **lexicographically sorted column-name order**.
2. Serialize to UTF-8 CSV bytes using `df[sorted_cols].to_csv(index=False, lineterminator="\n", float_format="%.12g")` (no index column, Unix `\n` line endings, 12-significant-digit canonical floats).
3. Hash the resulting UTF-8 byte stream with SHA-256 and format as `sha256:<hexdigest>`.

## Alternatives Considered
- **Hash raw input file bytes:** Simpler, but breaks equivalence between identical CSV and Parquet inputs, and depends on column order or CRLF vs. LF line endings.
- **`pandas.util.hash_pandas_object`:** Fast, but pandas' internal hash algorithm is not guaranteed stable across major pandas/NumPy versions or between Python and Pyodide builds.
- **Canonical Parquet serialization:** Requires `pyarrow`, which is not available in Pyodide (`core/` must remain Pyodide-compatible).

## Consequences
- Identical tabular inputs produce identical `data_hash` values across CSV, Parquet, Windows, Linux, and Pyodide.
- Hashing operates on the validated dataset in row order; row-order permutation invariance applies to all statistical metrics and slice outputs, while `data_hash` fingerprints the exact tabular payload.

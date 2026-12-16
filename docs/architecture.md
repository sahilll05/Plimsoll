# Architecture

ReleaseGate separates pure evaluation logic from I/O wrappers so the exact same statistical engine runs in Python libraries, CLI pipelines, GitHub Actions, and client-side WebAssembly (Pyodide).

## Layering

1. **Pure Core (`src/releasegate/core/`):**
   - `schema.py`: Strict Pydantic v2 policy, dataset metadata, and versioned `Report` models.
   - `loader.py`: CSV/Parquet/bytes validation (§6.2) and canonical SHA-256 `data_hash` (ADR-0003).
   - `metrics.py`: Pure-NumPy/SciPy evaluators and direction normalization (negative delta = regression).
   - `slicing.py`: Depth <= 2 automatic slicing, mask caching, and injection-safe predicate parser.
   - `stats.py`: Exact McNemar, vectorized paired bootstrap, Benjamini-Hochberg FDR, Wilson intervals.
   - `policy.py`: Slice classification, rule evaluation, and deterministic verdict logic.
   - `report.py`: `run_check` orchestrator and read-only Markdown/HTML renderers.
   - *Constraint:* Zero network calls, zero disk writes, zero CLI/web imports.
2. **CLI & CI Integrations (`cli/`, `integrations/`, `action.yml`):**
   - Thin Typer/Rich wrapper mapping verdicts and typed exceptions to exit codes `0–4`.
   - Composite GitHub Action uploading report artifacts and idempotently upserting PR comments.
3. **Browser App (`web/`):**
   - Vite + React + TypeScript + Tailwind UI communicating with a Pyodide Web Worker via typed messages and transferable `ArrayBuffer` CSV bytes.

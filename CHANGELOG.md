# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **M5 — Website (Pyodide + Vite/React/Tailwind):**
  - `ADR-0004` documenting pinned Pyodide `v0.27.5` (SRI-verified `pyodide.mjs`), zero-PyPI wheel loading via same-origin `fetch` + `zipfile`, strict CSP, and browser cell/size limits.
  - Core documentation pages (`docs/architecture.md`, `docs/policy-reference.md`, `docs/limitations.md`) and `docs/learning/M5.md`.
  - Static web app (`web/`) using Vite + React + TypeScript + Tailwind CSS, Service Worker offline cache (`sw.js`), and Pyodide Web Worker (`pyodide.worker.ts`) running the identical `releasegate` wheel client-side.
  - Interactive Run Check view (drag-and-drop CSV, 50-row preview, column-mapping wizard, live-validated policy editor, presets, 100 MB / 2M cell guard), Report view (verdict banner, SVG forest plot, sortable/filterable slice table, slice detail drawer with parent drilldown, JSON/MD/HTML export + Copy PR Comment), Examples view, and Docs view.
  - Vitest unit tests, Playwright smoke/privacy e2e test (`smoke.spec.ts` asserting `Verdict: FAIL`, export, and zero data egress), `.github/workflows/pages.yml`, and `npm` Dependabot config.
- **M4 — CLI, Action & validation:**
  - Typer/Rich CLI (`cli/main.py`) with `check`, `validate-policy`, `inspect`, `demo`, and `--version`, mapping verdicts and errors to deterministic exit codes `0/1/2/3/4` (`tests/integration/test_cli.py`).
  - GitHub Action (`action.yml`, `# REVIEW-REQUIRED`), idempotent PR comment upsert helper (`integrations/github.py` + `tests/integration/test_github_upsert.py`), and `.github/workflows/action-test.yml` verifying PASS and FAIL flows via `uses: ./`.
  - Validation experiments (`experiments/detection_recall.py`, `experiments/null_false_positive.py`, `experiments/baseline_comparison.py`, `experiments/run_all.py`) with committed results under `experiments/results/`, nightly `.github/workflows/validation.yml`, and `docs/learning/M4.md`.
- **M3 — Policy & reports:**
  - `core/policy.py` (`# REVIEW-REQUIRED`): `classify_slice`, `evaluate_rules` (`overall_delta`, `slice_delta` with protected slices, `latency_p95`, `latency_p95_ratio`, `disagreement_rate`), `decide_verdict`, and no-label `WARN` ceiling (93% coverage).
  - `core/report.py` and public `releasegate.run_check`: end-to-end deterministic pipeline, PR-comment Markdown renderer (`<!-- releasegate-report -->`, < 60k chars, escaped), and self-contained offline HTML renderer with SVG forest plot, sortable slice table, and XSS-safe rendering (94% coverage).
  - `examples/fraud_demo/` synthetic fixture + `tests/golden/test_fraud_demo_golden.py` golden report verification and `docs/learning/M3.md`.
- **M2 — Stats & slicing:**
  - Statistical methodology specification (`docs/statistics.md`).
  - `core/stats.py` (`# REVIEW-REQUIRED`): exact one-sided McNemar test, vectorized paired bootstrap delta & CIs, deterministic per-slice seeding, Benjamini–Hochberg FDR, Wilson intervals, and latency p95 CIs (98% coverage; Hypothesis property tests & statsmodels reference tests).
  - `core/slicing.py` (`# REVIEW-REQUIRED`): automatic depth-1/depth-2 slice generation with categorical `__other__`/`__missing__` grouping, numeric quantile binning, pair-count capping, protected slice merging, and injection-safe recursive-descent predicate parser (94% coverage).
  - `docs/learning/M2.md`.
- **M1 — Data & metrics:**
  - Strict Pydantic v2 policy, dataset metadata, and canonical v1 report schemas (`core/schema.py`) + `ADR-0003` canonical data hashing.
  - Dataset loader (`core/loader.py`) supporting CSV, CSV bytes, DataFrames, and Parquet (with `cli` extra), enforcing all 10 validation rules from `PROJECT_DETAIL §6.2`.
  - Pure-NumPy/SciPy metric suite (`core/metrics.py`: `accuracy`, `precision`, `recall`, `f1`, `auc`, `rmse`, `mae`), direction-normalized deltas, confusion counts, and overall summary.
  - Deterministic synthetic failure-injection generator (`examples/generate_synthetic.py`) writing `preds.csv` + `truth.json`, plus `strict`, `lenient`, and `no_label` example policies.
  - `docs/learning/M1.md` and `pandas-stubs` dev typing dependency.
- **M0 — Scaffold:**
  - M0 project scaffold: `pyproject.toml`, `Makefile`, `.pre-commit-config.yaml`, Apache-2.0 `LICENSE`, `.gitignore`.
  - Package skeleton under `src/releasegate/` with `core/errors.py` typed exception hierarchy and unit tests.
  - GitHub Actions CI workflow (lint, strict mypy on `core/`, pytest with coverage on Python 3.10–3.12), Dependabot config, and PR/issue templates.
  - ADRs 0001 and 0002, community docs (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`), `PROGRESS.md`, and `docs/learning/M0.md`.

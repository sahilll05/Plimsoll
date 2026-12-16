# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **M2 — Stats & slicing (awaiting owner review):**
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

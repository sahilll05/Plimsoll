# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-17

### Added
- **M6 — Launch polish:**
  - Complete [README.md](README.md) with concrete `fraud_demo` walkthrough, CLI/Python/Action/Web quick starts, empirical validation numbers, tool comparison, and limitations links.
  - Operations & reproducibility runbook ([docs/runbook.md](docs/runbook.md)), `ADR-0005` (bootstrap p-value & OIDC release publishing), and [docs/learning/M6.md](docs/learning/M6.md).
  - Release workflow (`.github/workflows/release.yml`) building sdist + wheel with `twine check`, creating GitHub Releases, and publishing to PyPI via Trusted Publishing (OIDC).
  - Continuous dependency vulnerability scanning (`pip-audit`) in `.github/workflows/ci.yml`; widened `pyarrow` (`<26.0`) and `rich` (`<16.0`) bounds in `pyproject.toml`.
- **M5 — Website (Pyodide + Vite/React/Tailwind):**
  - `ADR-0004` documenting pinned Pyodide `v0.27.5` (SRI-verified `pyodide.mjs`), zero-PyPI wheel loading via same-origin `fetch` + `zipfile`, strict CSP, and browser cell/size limits.
  - Core documentation pages (`docs/architecture.md`, `docs/policy-reference.md`, `docs/limitations.md`) and `docs/learning/M5.md`.
  - Static web app (`web/`) using Vite + React + TypeScript + Tailwind CSS, Service Worker offline cache (`sw.js`), and Pyodide Web Worker (`pyodide.worker.ts`) running the identical `releasegate` wheel client-side.
  - Interactive Run Check, Report (SVG forest plot, sortable slice table, slice detail drawer, JSON/MD/HTML export + Copy PR Comment), Examples, and Docs views.
  - Vitest unit tests, Playwright smoke/privacy e2e test (`smoke.spec.ts`), `.github/workflows/pages.yml`, and `npm` Dependabot config.
- **M4 — CLI, Action & validation:**
  - Typer/Rich CLI (`cli/main.py`) with `check`, `validate-policy`, `inspect`, `demo`, and `--version`, mapping verdicts and errors to deterministic exit codes `0/1/2/3/4`.
  - GitHub Action (`action.yml`), idempotent PR comment upsert helper (`integrations/github.py`), and `.github/workflows/action-test.yml`.
  - Validation experiments (`experiments/`) with committed results (`0.002` BH null false-FAIL rate vs `0.088` unadjusted; `9/10` hidden regressions caught vs `0/10` naive overall gate) and nightly `.github/workflows/validation.yml`.
- **M3 — Policy & reports:**
  - `core/policy.py` (`classify_slice`, `evaluate_rules`, `decide_verdict`, no-label `WARN` ceiling).
  - `core/report.py` (`run_check`, PR-comment Markdown renderer, self-contained offline HTML renderer with SVG forest plot) and `examples/fraud_demo/` golden fixture.
- **M2 — Stats & slicing:**
  - `docs/statistics.md`, `core/stats.py` (exact one-sided McNemar, vectorized paired bootstrap, BH-FDR, Wilson interval, latency p95 CIs), and `core/slicing.py` (depth-2 slicing, injection-safe predicate parser).
- **M1 — Data & metrics:**
  - Strict Pydantic v2 schemas (`core/schema.py`), `ADR-0003` canonical hashing, `core/loader.py` (§6.2 checks), `core/metrics.py` (`accuracy`, `precision`, `recall`, `f1`, `auc`, `rmse`, `mae`), and `examples/generate_synthetic.py`.
- **M0 — Scaffold:**
  - `pyproject.toml`, `Makefile`, `.pre-commit-config.yaml`, Apache-2.0 `LICENSE`, `.gitignore`, typed `ReleaseGateError` hierarchy, CI workflow, and ADRs 0001–0002.

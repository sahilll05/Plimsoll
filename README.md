# ReleaseGate

**Statistical slice-level regression gating for ML model promotion.**

ReleaseGate decides whether a *candidate* ML model is safe to replace a *baseline* model. Given paired prediction logs from both models on the same rows and a declarative YAML policy, it discovers data slices where the candidate regressed, tests whether those regressions are statistically real using paired tests and Benjamini–Hochberg FDR control, and outputs a deterministic **PASS / WARN / FAIL** verdict with machine- and human-readable reports.

> **Status:** Early development (Milestone M0 — Scaffold). See [PROGRESS.md](PROGRESS.md) and [docs/PROJECT_DETAIL.md](docs/PROJECT_DETAIL.md).

## Planned Capabilities

- **Core Python library (`releasegate`):** Deterministic paired evaluation, depth <= 2 slice discovery, exact McNemar & paired bootstrap tests, BH-FDR correction, strict Pydantic v2 policy validation, and JSON/Markdown/HTML reporting.
- **CLI & GitHub Action:** Gate CI/CD pull requests with deterministic exit codes and idempotent PR comment reports.
- **In-browser Web App:** Runs the exact same Python wheel client-side via Pyodide in a Web Worker so evaluation data never leaves the user's machine.

## Quick Start (Development)

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[cli,dev]"
pytest
```

## Documentation

- [Project Specification](docs/PROJECT_DETAIL.md)
- [Engineering Rules](docs/RULES.md)
- [Architecture Decision Records](docs/decisions/)
- [Build Progress](PROGRESS.md)

## License

Apache License 2.0 — see [LICENSE](LICENSE).

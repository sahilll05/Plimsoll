# ADR-0002: CI Matrix, Quality Gates, and Code Standards

## Context
ReleaseGate performs statistical hypothesis testing and policy gating where silent bugs (e.g., wrong p-value direction, unseeded randomness, type mismatches, or non-deterministic ordering) can cause bad models to pass or good models to fail.

## Decision
1. **Supported Python Versions & CI Matrix:** Support Python **3.10, 3.11, and 3.12**, verified on every push/PR to `main` via `.github/workflows/ci.yml` with least-privilege `permissions` and SHA-pinned third-party actions.
2. **Formatting & Linting:** Use **Ruff** (`ruff format` and `ruff check`) with `line-length = 100` and rules `E, F, I, B, UP, N, W, RUF`, enforced locally via `.pre-commit-config.yaml` and in CI.
3. **Static Typing:** Enforce `mypy --strict` on `src/releasegate/core/` and require type annotations on all public functions.
4. **Testing & Coverage:** Use `pytest` with `pytest-cov` (`branch = true`), enforcing `>= 80%` overall coverage (and `>= 90%` on `stats.py`, `policy.py`, and `slicing.py` as they are implemented). Use `hypothesis` for property-based tests and `statsmodels` in dev-only reference tests.
5. **Docstring Style:** Use **Google-style docstrings** across the codebase. Every statistical function in `core/stats.py` must include an `Assumptions:` section documenting statistical assumptions and edge cases.
6. **Architecture Boundary:** Keep `src/releasegate/core/` pure Python with no network calls, no disk writes, no `print()`, and no CLI/web imports.

## Consequences
- Every commit must pass `ruff format --check`, `ruff check`, `mypy --strict src/releasegate/core`, and `pytest` before being pushed.
- Statistical functions are systematically cross-checked against reference implementations and property invariants rather than relying solely on unit examples.

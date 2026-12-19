# Contributing to Plimsoll

Thank you for your interest in contributing to Plimsoll.

## Development Setup

1. Fork and clone the repository.
2. Create a Python 3.10–3.12 virtual environment and install dev dependencies:
   ```bash
   python -m venv .venv
   pip install -e ".[cli,dev]"
   pre-commit install
   ```
3. Run all quality gates before opening a pull request:
   ```bash
   ruff format --check src tests
   ruff check src tests
   mypy --strict src/plimsoll/core
   pytest
   ```

## Standards

- Follow [Conventional Commits](https://www.conventionalcommits.org/).
- Keep `src/plimsoll/core/` pure Python/Pyodide-compatible (no network calls, disk writes, or CLI/web imports).
- All statistical and policy changes must include unit, edge-case, and reference/property tests.
- Never commit secrets, credentials, or real customer data.

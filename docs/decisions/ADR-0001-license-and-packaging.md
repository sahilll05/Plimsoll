# ADR-0001: License, Packaging Layout, and Dependency Strategy

## Context
ReleaseGate needs to ship as a Python library, a CLI, a GitHub Action, and a static website running the identical core library inside Pyodide in the user's browser. We also need a permissive open-source license, clean package isolation, and reproducible developer/CI environments.

## Decision
1. **License:** Adopt the **Apache License 2.0** (`LICENSE`), providing permissive use with explicit patent grant and contributor protection.
2. **Package Layout:** Use a `src/` layout (`src/releasegate/`) managed via `pyproject.toml` (`setuptools` build backend) with `py.typed` for PEP 561 typing support.
3. **Core vs. Optional Dependencies:**
   - Core (`dependencies`): `numpy`, `pandas`, `scipy`, `pydantic>=2`, `pyyaml`, `jinja2`. All six are verified available in Pyodide (0.26/0.27) and carry permissive licenses (BSD/MIT).
   - Extras (`[project.optional-dependencies]`): `cli` (`typer`, `rich`, `pyarrow`), `discovery` (`scikit-learn`), `mlflow` (`mlflow`), and `dev` (`pytest`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, `statsmodels`, `pre-commit`, `types-PyYAML`).
   - `pyarrow`, `typer`, `rich`, and `scikit-learn` are excluded from core runtime dependencies so the core wheel installs cleanly in Pyodide without native/unsupported dependencies.
4. **Lockfile Strategy:** Maintain a pinned `requirements-dev.txt` alongside `pyproject.toml` (generated from the dev environment) so CI and local setups resolve deterministic tool versions.

## Consequences
- `src/releasegate/core/` can only import stdlib and the 6 core packages; importing CLI or optional packages in `core/` is forbidden.
- Parquet reading lives behind the `cli` extra (`pyarrow`), while CSV works everywhere including Pyodide.
- Adding any new core dependency requires a new ADR documenting Pyodide compatibility, license, and bundle size.

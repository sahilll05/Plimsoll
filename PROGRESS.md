# Progress

## Current milestone: M0 — Scaffold
Status: done

## Done
- [x] Initialize repository, `.gitignore`, `LICENSE`, `docs/PROJECT_DETAIL.md`, `docs/RULES.md` — commit `57a3543`
- [x] Add `pyproject.toml`, `Makefile`, `.pre-commit-config.yaml`, `requirements-dev.txt` — commit `a10a1dc`
- [x] Add `README.md`, community docs, `docs/ideas.md`, and ADRs 0001–0002 — commit `a82832d`
- [x] Add `src/releasegate/` package skeleton, `core/errors.py`, and unit tests — commit `90e0b89`
- [x] Add GitHub Actions CI, Dependabot, and PR/issue templates — commit `7eada38`
- [x] Add `CHANGELOG.md`, `docs/learning/M0.md`, and M0 completion tag (`m0-scaffold`)

## In progress
- [ ] Ready for M1 — Data & metrics

## Awaiting owner review
- None in M0 (`core/stats.py`, `core/policy.py`, `core/slicing.py`, and `action.yml` will be added in M2–M4)

## Open questions / blockers
- Local Windows environment has Embarcadero `make.exe` on `PATH` instead of GNU Make; CI uses GNU Make/commands on Ubuntu and local verification runs the exact underlying commands directly via `.venv`.

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint

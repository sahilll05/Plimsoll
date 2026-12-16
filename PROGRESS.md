# Progress

## Current milestone: M4 — CLI, Action & validation
Status: awaiting review

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] M3 Policy & reports — tagged `m3-policy-reports` (`9122c86`)
- [x] Implement Typer/Rich CLI (`cli/main.py`) with exit codes `0/1/2/3/4` — commit `3e95594` (merged `6cd1c5a`)
- [x] Implement `action.yml` (`# REVIEW-REQUIRED`), `integrations/github.py`, and `action-test.yml` — commit `00f11cd` (merged `3e1b152`)
- [x] Implement validation experiments 16.2 (1–3), commit results, and add `validation.yml` — commit `52f5e6e`
- [x] Add `docs/learning/M4.md` and update `CHANGELOG.md`

## In progress
- [ ] Tag `m4-cli-action-validation` after owner confirms CI/Action green and reviews `action.yml`

## Awaiting owner review
- `action.yml` (since `00f11cd` — verify inputs, outputs, permissions, and exit-status logic against `PROJECT_DETAIL §13`)

## Open questions / blockers
- Awaiting owner confirmation of CI + `action-test.yml` green on GitHub and review/waiver of `action.yml` before tagging `m4-cli-action-validation` and starting **M5 — Website (Pyodide + Vite/React)**.

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

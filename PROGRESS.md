# Progress

## Current milestone: M5 — Website (Pyodide + Vite/React)
Status: in progress

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] M3 Policy & reports — tagged `m3-policy-reports` (`9122c86`)
- [x] M4 CLI, Action & validation — tagged `m4-cli-action-validation` (`action.yml` confirmed by owner; 92 tests passing; 500-sim BH null false-FAIL 0.002)

## In progress
- [ ] Write ADR-0004 (web stack & Pyodide) and missing `docs/` pages (`policy-reference.md`, `limitations.md`)
- [ ] Scaffold Vite + React + TypeScript + Tailwind app in `web/` with Pyodide Web Worker
- [ ] Implement Home/Run, Report, Examples, Docs, and Export views + CSP + accessibility
- [ ] Add unit tests (Vitest), Playwright smoke/privacy tests, and `.github/workflows/pages.yml`

## Awaiting owner review
- None from M4

## Open questions / blockers
- None

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

# Progress

## Current milestone: M3 — Policy & reports
Status: in progress

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (owner confirmed green CI and move to M3; `core/stats.py` and `core/slicing.py` verified)

## In progress
- [ ] Implement `core/policy.py` (`# REVIEW-REQUIRED`, test-first)
- [ ] Implement `core/report.py`, `run_check` pipeline, Markdown/HTML renderers, and golden test

## Awaiting owner review
- None from M2 (`core/policy.py` will be flagged when written in M3)

## Open questions / blockers
- None

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

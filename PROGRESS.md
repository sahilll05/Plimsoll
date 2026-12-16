# Progress

## Current milestone: M2 — Stats & slicing
Status: awaiting review

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] Write `docs/statistics.md` and test-first stats suite (`tests/unit/test_stats.py`, `tests/property/test_stats_properties.py`)
- [x] Implement `core/stats.py` (`# REVIEW-REQUIRED`) — commit `3f90d1b` (merged `3f554e3`)
- [x] Write test-first slicing, security, and property tests (`tests/unit/test_slicing.py`, `tests/property/test_slicing_properties.py`)
- [x] Implement `core/slicing.py` (`# REVIEW-REQUIRED`) — commit `4598eca` (merged `de1bf81`)
- [x] Add `docs/learning/M2.md` and update `CHANGELOG.md`

## In progress
- [ ] Tag `m2-stats-slicing` after owner confirms or waives review of `REVIEW-REQUIRED` files

## Awaiting owner review
- `src/releasegate/core/stats.py` (since `3f90d1b` — verify against `docs/statistics.md`)
- `src/releasegate/core/slicing.py` (since `4598eca` — verify against `docs/statistics.md` and `PROJECT_DETAIL §9.3`)

## Open questions / blockers
- Awaiting owner confirmation/waiver for M2 `REVIEW-REQUIRED` files before tagging `m2-stats-slicing` and starting M3 (per `RULES.md §9.3`).

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

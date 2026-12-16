# Progress

## Current milestone: M3 — Policy & reports
Status: awaiting review

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] Implement `core/policy.py` (`# REVIEW-REQUIRED`) and test-first suite — commit `ce1cdac` (merged `9718d24`)
- [x] Implement `core/report.py`, `run_check`, Markdown/HTML renderers, `examples/fraud_demo`, and golden tests — commits `7140ff8`, `8e14ef6` (merged `acb3d3b`)
- [x] Add `docs/learning/M3.md` and update `CHANGELOG.md`

## In progress
- [ ] Tag `m3-policy-reports` after owner confirms or waives review of `core/policy.py`

## Awaiting owner review
- `src/releasegate/core/policy.py` (since `ce1cdac` — verify against `docs/statistics.md` and `PROJECT_DETAIL §7.3, §9.6–9.9`)

## Open questions / blockers
- Awaiting owner confirmation/waiver for `core/policy.py` before tagging `m3-policy-reports` and starting M4 (`cli`, `action.yml`, validation experiments).

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

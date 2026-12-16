# Progress

## Current milestone: M4 — CLI, Action & validation
Status: in progress

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] M3 Policy & reports — tagged `m3-policy-reports` (`core/policy.py` confirmed by owner; golden report & 86 tests passing)

## In progress
- [ ] Implement Typer/Rich CLI (`cli/main.py`) with §7.4 exit codes and integration tests
- [ ] Implement GitHub PR comment upsert (`integrations/github.py`), `action.yml`, and `action-test.yml`
- [ ] Implement validation experiments 16.2 (1–3), commit small results, and add `validation.yml`

## Awaiting owner review
- None from M3 (`action.yml` will be flagged in M4 per `RULES.md §9.3`)

## Open questions / blockers
- None

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

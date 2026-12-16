# Progress

## Current milestone: M1 — Data & metrics
Status: done

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] Implement strict Pydantic schemas (`core/schema.py`) and ADR-0003 — commit `f1ee63b` (merged `7e166f4`)
- [x] Implement dataset loader & §6.2 validation rules (`core/loader.py`) — commit `572096a` (merged `bd9d594`)
- [x] Fix default optional column names in `ColumnMapping` — commit `faf728f`
- [x] Implement metrics & direction normalization (`core/metrics.py`) — commit `b5ead5d` (merged `7618602`)
- [x] Add synthetic failure-injection generator & example policies (`examples/`) — commit `71ff57f` (merged `4e54e25`)
- [x] Add `docs/learning/M1.md`, update `CHANGELOG.md`, and tag `m1-data-metrics`

## In progress
- [ ] Ready for M2 — Stats & slicing (`core/stats.py`, `core/slicing.py`, `docs/statistics.md`)

## Awaiting owner review
- None in M1 (`core/stats.py`, `core/policy.py`, `core/slicing.py`, and `action.yml` will be added in M2–M4)

## Open questions / blockers
- Local Windows environment has Embarcadero `make.exe` on `PATH` instead of GNU Make; CI uses GNU commands on Ubuntu and local verification runs the exact underlying commands directly via `.venv`.

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)

# Progress

## Current milestone: M6 — Launch polish
Status: done

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] M3 Policy & reports — tagged `m3-policy-reports` (`9122c86`)
- [x] M4 CLI, Action & validation — tagged `m4-cli-action-validation` (`f6588f1`)
- [x] M5 Website — tagged `m5-website` (`m5-website`)
- [x] Complete `README.md`, `docs/runbook.md`, `ADR-0005`, `docs/learning/M6.md`, and `CHANGELOG.md` (`0.1.0`)
- [x] Add `.github/workflows/release.yml` (OIDC PyPI publish) and `pip-audit` CI job
- [x] Upgrade `pyarrow` (`25.0.1`) & `setuptools` (`84.2.1`) for clean `pip-audit`, verify `build` + `twine check`, and tag `m6-launch-polish`

## In progress
- [ ] Phase 1 (`v0.1.0`) complete — ready for owner to enable GitHub Pages, set up PyPI OIDC Trusted Publisher, and push tag `v0.1.0` when ready to publish

## Awaiting owner review
- None

## Open questions / blockers
- None

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)
- ADR-0004: Web stack, Pyodide `v0.27.5` pinning + SRI, and zero-egress privacy enforcement
- ADR-0005: Smoothed paired bootstrap p-value approximation and PyPI OIDC release publishing

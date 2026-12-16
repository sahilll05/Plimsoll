# Progress

## Current milestone: M5 — Website (Pyodide + Vite/React)
Status: done

## Done
- [x] M0 Scaffold — tagged `m0-scaffold` (`c66b8ef`)
- [x] M1 Data & metrics — tagged `m1-data-metrics` (`14b338d`)
- [x] M2 Stats & slicing — tagged `m2-stats-slicing` (`4e5fbc0`)
- [x] M3 Policy & reports — tagged `m3-policy-reports` (`9122c86`)
- [x] M4 CLI, Action & validation — tagged `m4-cli-action-validation` (`f6588f1`)
- [x] Write `ADR-0004`, `docs/architecture.md`, `docs/policy-reference.md`, `docs/limitations.md`, and `docs/learning/M5.md`
- [x] Build Vite + React + TypeScript + Tailwind web app (`web/`), Pyodide v0.27.5 Web Worker, CSP, and Service Worker
- [x] Verify Vitest unit tests, ESLint, TypeScript, production build, and Playwright Pyodide smoke/privacy test
- [x] Configure `.github/workflows/pages.yml`, `Makefile` `build-web`, and `.github/dependabot.yml` `npm` ecosystem

## In progress
- [ ] Ready for M6 — Launch polish & PyPI v0.1.0 release

## Awaiting owner review
- None from M5

## Open questions / blockers
- None (enable GitHub Pages source = "GitHub Actions" in repository Settings -> Pages so `pages.yml` deploys live)

## Decisions log
- ADR-0001: License, packaging layout, and dependency lockfile strategy
- ADR-0002: CI matrix, code quality gates, and Pyodide compatibility constraint
- ADR-0003: Canonical data hashing scheme (`float_format="%.12g"`, column-sorted UTF-8 CSV SHA-256)
- ADR-0004: Web stack, Pyodide `v0.27.5` pinning + SRI, and zero-egress privacy enforcement

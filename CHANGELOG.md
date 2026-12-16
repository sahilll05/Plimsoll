# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- M0 project scaffold: `pyproject.toml`, `Makefile`, `.pre-commit-config.yaml`, Apache-2.0 `LICENSE`, `.gitignore`.
- Package skeleton under `src/releasegate/` with `core/errors.py` typed exception hierarchy and unit tests.
- GitHub Actions CI workflow (lint, strict mypy on `core/`, pytest with coverage on Python 3.10–3.12), Dependabot config, and PR/issue templates.
- ADRs 0001 and 0002, community docs (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`), `PROGRESS.md`, and `docs/learning/M0.md`.

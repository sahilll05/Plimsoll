# ADR-0005: Bootstrap p-Value Approximation and OIDC Release Publishing

## Context
1. Non-accuracy metrics (`f1`, `precision`, `recall`, `auc`, `rmse`, `mae`) do not admit a closed-form discordant-pair binomial test like accuracy's exact McNemar test, yet ReleaseGate requires a uniform one-sided p-value per slice to feed Benjamini–Hochberg FDR control.
2. Publishing packages to PyPI from GitHub Actions should avoid long-lived API tokens stored in repository secrets.

## Decision
1. **Smoothed Paired Bootstrap p-Value:**
   For metrics tested via `paired_bootstrap_delta`, compute the one-sided p-value for regression as:
   $$p = \frac{1 + \#\{\Delta^*_r \ge 0\}}{B_{\text{valid}} + 1}$$
   where $\Delta^*_r$ are direction-normalized paired bootstrap deltas and $+1$ Laplace smoothing ensures $p > 0$ and proper finite-sample calibration at resolution $1 / (B + 1)$. Exact McNemar remains the primary hypothesis test for `accuracy`, with bootstrap supplying the 95% CI.
2. **PyPI Trusted Publishing (OIDC):**
   Configure `.github/workflows/release.yml` to build `sdist` and `wheel` with `python -m build`, verify metadata via `twine check`, create a GitHub Release on `v*` tags, and publish via `pypa/gh-action-pypi-publish` using `id-token: write` inside a dedicated `pypi` environment.

## Consequences
- Minimum achievable bootstrap p-value is `1 / (B + 1)`; when testing hundreds of slices, `bootstrap_resamples` should be >= `1000` (default `2000` in CLI, `1000` in browser) so strong signals can survive BH-FDR adjustment.
- Zero PyPI credentials are stored in GitHub Secrets or local config files.

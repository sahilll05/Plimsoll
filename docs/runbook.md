# Operations & Reproducibility Runbook

## 1. Debugging a Surprising `FAIL`

1. **Check `data_quality` warnings first:** Open `report.json` -> `data_quality`. Verify `excluded_null_labels`, `warnings` (duplicate IDs, high-null features, ignored constant columns), and `rows_with_label`.
2. **Inspect the failing rule (`rules[]`):**
   - `overall_delta`: Check `overall.baseline`, `overall.candidate`, `overall.delta`, and `overall.ci95`. Remember negative delta always means regression (even for `rmse`/`mae`).
   - `slice_delta`: Look up the `evidence_slices` IDs inside `slices[]`.
3. **Verify effect size vs. significance:**
   - Check `delta` against `max_regression` (or the stricter protected-slice limit).
   - Check `p_raw` vs. `p_adjusted` (BH-FDR).
   - For `accuracy`, inspect discordant counts `b` (baseline right, candidate wrong) and `c` (baseline wrong, candidate right).
4. **Check for Simpson's paradox:** For depth-2 slices, inspect `parents[]` to see whether each depth-1 parent slice improved or regressed independently.
5. **Check insufficient-evidence upgrades:** If `on_insufficient_data: fail` is set, protected slices with `n < min_slice_support` or `suspected` slices upgrade from `WARN` to `FAIL`.

## 2. Reproducing Any Report from Hashes

Every `report.json` embeds the reproducibility fields needed to verify an identical re-run:
- `meta.tool_version`
- `meta.data_hash` (SHA-256 of column-sorted canonical CSV bytes per ADR-0003)
- `meta.policy_hash` (SHA-256 of canonical `effective_policy` JSON)
- `meta.random_seed`
- `effective_policy` (full YAML schema with defaults materialized)

To reproduce:
```bash
releasegate check \
  --data <prediction_log> \
  --policy <effective_policy.yaml> \
  --seed <meta.random_seed>
```
Compare `data_hash`, `policy_hash`, `overall`, `rules`, and `slices` (excluding `meta.created_at` and `meta.runtime_seconds`).

## 3. Repository Branch Protection (`main`)

Recommended GitHub **Settings -> Branches -> Branch protection rules** for `main`:
- Require a pull request before merging.
- Require status checks to pass before merging:
  - `Lint, Typecheck, Test (Python 3.10)`
  - `Lint, Typecheck, Test (Python 3.11)`
  - `Lint, Typecheck, Test (Python 3.12)`
  - `Security Audit (pip-audit)`
  - `Verify action.yml on PASS and FAIL demo cases`
  - `build-and-test` (from `pages.yml`)
- Disallow force pushes and branch deletions on `main`.

## 4. Publishing a Release (`vX.Y.Z`) via PyPI Trusted Publishing (OIDC)

ReleaseGate publishes to PyPI using OIDC without storing PyPI API tokens in GitHub Secrets.

### One-Time PyPI Setup
1. Create or log into your account on `https://pypi.org` (and optionally `https://test.pypi.org`).
2. Under **Your account -> Publishing -> Add a new pending publisher**:
   - **PyPI Project Name:** `releasegate`
   - **Owner:** `sahilll05`
   - **Repository name:** `ReleaseGate`
   - **Workflow name:** `release.yml`
   - **Environment name:** `pypi`
3. In GitHub **Settings -> Environments**, create an environment named `pypi` (optionally add required reviewers).

### Cutting a Release
1. Verify `pyproject.toml` version matches the tag and `CHANGELOG.md` has the version section.
2. Create and push an annotated tag:
   ```bash
   git tag -a v0.1.0 -m "ReleaseGate v0.1.0"
   git push origin v0.1.0
   ```
3. `.github/workflows/release.yml` automatically builds sdist + wheel, runs `twine check`, creates the GitHub Release with attached artifacts, and publishes to PyPI via OIDC.

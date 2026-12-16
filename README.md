# ReleaseGate

**Statistical slice-level regression gating for ML model promotion.**

ReleaseGate decides whether a *candidate* ML model is safe to replace a *baseline* model. Given paired prediction logs from both models on the same rows and a strict YAML policy, it discovers data slices (`depth <= 2`) where the candidate regressed, tests whether those regressions are statistically real using paired hypothesis tests and Benjamini–Hochberg FDR control, and outputs a deterministic **PASS / WARN / FAIL** verdict with JSON, Markdown PR comment, and offline HTML reports.

It ships as:
1. **Python library** (`releasegate.run_check`)
2. **CLI** (`releasegate check`, `validate-policy`, `inspect`, `demo`)
3. **GitHub Action** (`action.yml` with artifact upload + idempotent PR comment upsert)
4. **Static browser app** (`web/`) running the identical `releasegate` wheel client-side via Pyodide WebAssembly so evaluation data never leaves the user's machine.

---

## Why Overall Metrics Miss Regressions

Teams frequently approve a new model because **aggregate** accuracy or F1 improved—while a specific region, cohort, or value range silently broke.

In the bundled [fraud_demo](examples/fraud_demo/) benchmark (8,000 paired predictions, seed `1234`):
- **Overall accuracy improved:** baseline `0.9064` → candidate `0.9161` (`+0.97 pp`). A naive overall-delta gate approves this model.
- **ReleaseGate flags `FAIL`:** it surfaces `amount in (422.055, 6491.02] AND region == 'APAC'` (`n = 514`), delta `-3.89 pp`, BH-adjusted `p = 0.0130`, exceeding the `2.0 pp` policy limit.

---

## 60-Second Demo

### CLI
```bash
pip install "releasegate[cli]"
releasegate demo --out-dir ./demo-report
```

Or check your own prediction log against a policy:
```bash
releasegate check \
  --data examples/fraud_demo/preds.csv \
  --policy examples/fraud_demo/policy.yaml \
  --out-dir ./releasegate-report \
  --format json,md,html
```

Exit codes: `0` = PASS, `1` = FAIL (or WARN with `--fail-on-warn`), `2` = WARN, `3` = input/policy/usage error, `4` = internal error.

### Python API
```python
from releasegate import load_policy, run_check

policy = load_policy("examples/fraud_demo/policy.yaml")
report = run_check(data="examples/fraud_demo/preds.csv", policy=policy)

print(report.verdict)      # "PASS" | "WARN" | "FAIL"
print(report.summary)
report.to_markdown()       # PR-ready summary table
report.to_html()           # Standalone offline HTML with SVG forest plot
```

### GitHub Action
```yaml
name: model-gate
on: [pull_request]
permissions:
  contents: read
  pull-requests: write

jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
      - uses: sahilll05/ReleaseGate@v0.1.0
        with:
          data: eval/predictions.csv
          policy: policies/release.yaml
```

### Browser App (Zero Data Upload)
The static website under [web/](web/) runs the exact `releasegate` pure-Python wheel inside a Pyodide (`v0.27.5`) Web Worker, enforced by strict CSP (`connect-src 'self' https://cdn.jsdelivr.net`). When GitHub Pages is enabled on the public repository, it deploys to `https://sahilll05.github.io/ReleaseGate/`.

---

## Empirical Validation

All validation scripts live in [experiments/](experiments/) and are reproducible via `python -m experiments.run_all`:

- **Null False-Positive Control (`500` simulations, `4,000` rows each, `51` slices tested per run, `alpha = 0.05`):**
  - With Benjamini–Hochberg FDR: **`0.002`** (`1 / 500` false FAILs) — [null_false_positive.json](experiments/results/null_false_positive.json)
  - Without FDR adjustment (`p_raw < 0.05`): **`0.088`** (`44 / 500` false FAILs)
- **Baseline Comparison (`10` hidden-regression runs + `10` clean runs, `8,000` rows each):**
  - Naive overall-metric gate caught: **`0 / 10`** bad candidates
  - ReleaseGate caught: **`9 / 10`** bad candidates and passed **`10 / 10`** clean candidates — [baseline_comparison.json](experiments/results/baseline_comparison.json)
- **Detection Recall Power Curve:**
  - `1.00` (`20 / 20`) recall across `-3 pp` to `-12 pp` effects at slice size `n >= 1,000`; `0.95` (`19 / 20`) at `n = 250, -5 pp`; `0.90` (`18 / 20`) at `n = 500, -3 pp` — [detection_recall.csv](experiments/results/detection_recall.csv)

![ReleaseGate Detection Recall Power Curve](experiments/results/detection_recall.svg)

---

## Comparison with Existing Tools

| Capability | ReleaseGate | Evidently / Deepchecks |
|---|---|---|
| Primary focus | Paired candidate-vs-baseline promotion gating | Broad data/model monitoring & test suites |
| Automatic slice discovery + BH-FDR | Built-in (`depth <= 2` + BH correction) | Rarely paired with FDR-controlled gating |
| Policy-as-code with deterministic exit codes | Strict Pydantic v2 YAML (`extra="forbid"`) | Custom scripting typically needed |
| Client-side browser execution (no upload) | Pyodide Web Worker running identical wheel | Server/notebook execution |

---

## Documentation & Limitations

- [Architecture](docs/architecture.md)
- [Policy Reference](docs/policy-reference.md)
- [Statistical Methodology](docs/statistics.md)
- [Known Limitations](docs/limitations.md) (depth <= 2 search space, IID assumption, Simpson's paradox, no-label ceiling)
- [Operations Runbook](docs/runbook.md)
- [Architecture Decision Records](docs/decisions/)

---

## Development

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[cli,dev]"
ruff format --check src tests examples experiments
ruff check src tests examples experiments
mypy --strict src/releasegate/core
pytest
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).

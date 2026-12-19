<div align="center">

# Plimsoll

**Slice-level, statistically verified release gating for ML models.**

*Named after the Plimsoll line — the mark that stops a ship sailing overloaded — it draws a line your model must not cross.*

[![CI](https://github.com/sahilll05/Plimsoll/actions/workflows/ci.yml/badge.svg)](https://github.com/sahilll05/Plimsoll/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)
[![Typed: mypy strict](https://img.shields.io/badge/typing-mypy%20strict-informational.svg)](pyproject.toml)
[![Browser App: Pyodide](https://img.shields.io/badge/web%20app-Pyodide%20WASM-8A2BE2.svg)](https://sahilll05.github.io/Plimsoll/)

[Why Plimsoll](#why-the-name-plimsoll) · [Problem Statement](#problem-statement) · [How It Works](#how-it-works) · [Quick Start](#quick-start) · [Empirical Validation](#empirical-validation) · [Documentation](#documentation)

</div>

---

Plimsoll decides whether a **candidate** machine learning model is safe to replace a **baseline** model. Given paired prediction logs from both models on the same rows and a strict YAML policy, it discovers data slices (`depth <= 2`) where the candidate regressed, tests whether those regressions are statistically real using paired hypothesis tests and Benjamini–Hochberg FDR control, and returns a deterministic **PASS / WARN / FAIL** verdict with auditable JSON, Markdown PR comment, and standalone offline HTML reports.

It ships as four interfaces backed by the exact same core engine:

1. **Python library** — programmatic checks in notebooks, pipelines, and evaluation harnesses.
2. **CLI** — `check`, `validate-policy`, `inspect`, and `demo` commands with deterministic exit codes.
3. **GitHub Action** — drop-in CI promotion gate ([`action.yml`](action.yml)) with artifact uploads and idempotent PR comment upserts.
4. **Browser app** — static site ([`web/`](web/)) running the identical pure-Python wheel client-side via Pyodide WebAssembly, so evaluation data never leaves your machine.

> **Package identifier:** While the project and repository are named **Plimsoll** (`sahilll05/Plimsoll`), the Python package and CLI are currently distributed under `releasegate`. All installation snippets and imports below use that identifier so you can copy and run them directly.

---

## Why the Name "Plimsoll"?

| Name | Historical Basis | Why It Fits |
|---|---|---|
| **Plimsoll** | In the 1870s, British MP Samuel Plimsoll campaigned against overloaded "coffin ships" that sank with their crews. Parliament made a painted load line on ship hulls mandatory in 1876. **Below the line is safe, above it is not.** | The policy file is your load line. If a candidate crosses the limit on any slice, it doesn't ship. Like the original, it is a published, enforceable safety threshold that replaced *"the captain thinks it's fine"*. |

---

## Problem Statement

**Plimsoll: Slice-Level, Statistically Verified Release Gating for Machine Learning Models**

### Problem

When teams replace a production model with a retrained one, the usual approval check is a single aggregate metric such as overall accuracy or F1. A candidate model can improve on that number while getting significantly worse for a specific region, customer segment, or input range. These regressions go unnoticed until they cause business loss, unfair outcomes, or customer harm, and they are costly to roll back. Existing tools report metrics or detect data drift, but few combine automatic discovery of affected slices, statistical checks that separate real regressions from noise, and a machine-enforceable pass/fail policy that can run inside a CI/CD pipeline.

### Who Is Affected

ML engineers, data scientists, and ML platform teams who release models regularly, along with the downstream users and businesses that rely on those models.

### Proposed Solution

Plimsoll is an open-source tool that takes prediction logs from a baseline and a candidate model, together with a YAML policy, and does the following:

- **Automatically generates data slices** and compares both models on each one.
- **Applies paired statistical tests with multiple-comparison correction**, so small or noisy slices do not trigger false alarms.
- **Returns a reproducible `PASS`, `WARN`, or `FAIL` verdict** with named evidence for every reason.

It is available as a Python library, a CLI, a GitHub Action for CI gating, and a browser-based website that processes data locally so nothing is uploaded.

### Objectives

- Detect hidden slice-level regressions that aggregate metrics miss.
- Keep false alarms close to a stated statistical limit.
- Turn *"is this model good enough?"* into a versioned, reviewable policy file.
- Make every release decision auditable through data and policy hashes.
- Integrate with existing MLOps stacks (GitHub Actions, MLflow, Kubernetes canary rollouts) rather than replace them.

### Scope

Model validation and release gating for **tabular classification and regression**. Training, serving, feature stores, and live monitoring are out of scope.

### Success Criteria

- Detects injected slice regressions at a published recall level.
- Keeps null-case simulations within the configured false-discovery limit.
- A plain overall-metric check passes the regressed model while Plimsoll fails it.
- A public website and a working GitHub Action demonstrate the full flow end to end.

---

## Why Overall Metrics Miss Regressions

In the bundled [`examples/fraud_demo/`](examples/fraud_demo/) benchmark (8,000 paired predictions, seed `1234`):

- **Aggregate accuracy improves:** baseline `0.9064` → candidate `0.9161` (`+0.97 pp`). A naive overall-delta gate approves this model.
- **Plimsoll returns `FAIL`:** it surfaces slice `amount in (422.055, 6491.02] AND region == 'APAC'` (`n = 514`) with delta **`-3.89 pp`** and BH-adjusted **`p = 0.0130`**, exceeding the `2.0 pp` policy limit (and stricter `1.5 pp` limit on protected `APAC` slices).

---

## How It Works

```mermaid
flowchart LR
    A["Paired Prediction Log<br/>(CSV / Parquet)"] --> C["Schema & Quality<br/>Validation"]
    B["YAML Policy<br/>(Strict Pydantic v2)"] --> C
    C --> D["Automatic Slice<br/>Discovery (depth <= 2)"]
    D --> E["Paired Tests +<br/>BH-FDR Correction"]
    E --> F["Policy Evaluation<br/>& SHA-256 Hashing"]
    F --> G["Verdict:<br/>PASS / WARN / FAIL"]
    G --> H["JSON · Markdown PR<br/>Comment · Offline HTML"]
```

For `accuracy`, Plimsoll runs exact McNemar tests for paired p-values and paired bootstrap resampling for 95% confidence intervals. For other metrics, it uses paired bootstrap testing, and applies Benjamini–Hochberg FDR control across discovered slices so multiple testing does not inflate false FAILs. See [Statistical Methodology](docs/statistics.md) and [Architecture](docs/architecture.md) for full details.

---

## Quick Start

### 1. CLI

Install and run the bundled demo in under a minute:

```bash
pip install "releasegate[cli]"
releasegate demo --out-dir ./demo-report
```

Evaluate your own paired prediction log against a policy:

```bash
releasegate check \
  --data examples/fraud_demo/preds.csv \
  --policy examples/fraud_demo/policy.yaml \
  --out-dir ./releasegate-report \
  --format json,md,html
```

Other available commands:

| Command | Purpose |
|---|---|
| `releasegate check` | Run slice-level gating and emit JSON, Markdown, and/or HTML reports |
| `releasegate validate-policy` | Strictly validate a YAML policy file against the schema |
| `releasegate inspect` | Inspect prediction log columns, types, row counts, and data quality |
| `releasegate demo` | Generate and evaluate the bundled `fraud_demo` benchmark |

**Deterministic exit codes:**

| Code | Meaning |
|---|---|
| `0` | `PASS` |
| `1` | `FAIL` (or `WARN` when `--fail-on-warn` is set) |
| `2` | `WARN` |
| `3` | Input, policy, or usage error |
| `4` | Internal error |

Example policies are provided in [`examples/policies/`](examples/policies/) (`strict.yaml`, `lenient.yaml`, `no_label.yaml`).

### 2. Python API

```python
from releasegate import load_policy, run_check

policy = load_policy("examples/fraud_demo/policy.yaml")
report = run_check(data="examples/fraud_demo/preds.csv", policy=policy)

print(report.verdict)      # "PASS" | "WARN" | "FAIL"
print(report.summary)
report.to_markdown()       # PR-ready summary table
report.to_html()           # Standalone offline HTML with SVG forest plot
```

### 3. GitHub Action

Add Plimsoll to a pull-request workflow to block model promotions that cross your policy thresholds:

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
      - uses: sahilll05/Plimsoll@v0.1.0
        with:
          data: eval/predictions.csv
          policy: policies/release.yaml
```

The Action uploads all report artifacts and posts or updates a single idempotent PR comment with the verdict and slice evidence.

### 4. Browser App (Zero Data Upload)

The static site under [`web/`](web/) executes the exact `releasegate` pure-Python wheel inside a Pyodide (`v0.27.5`) Web Worker, enforced by a strict Content Security Policy (`connect-src 'self' https://cdn.jsdelivr.net`). When GitHub Pages is enabled, it deploys to:

**https://sahilll05.github.io/Plimsoll/**

---

## Empirical Validation

All benchmarks live in [`experiments/`](experiments/) and are reproducible via `python -m experiments.run_all`:

| Benchmark | Setup | Result | Artifact |
|---|---|---|---|
| **Null False-Positive Control** | `500` simulations, `4,000` rows, `51` slices/run, `alpha = 0.05` | BH-FDR: **`0.002`** (`1 / 500` false FAILs) vs. unadjusted: **`0.088`** (`44 / 500`) | [`null_false_positive.json`](experiments/results/null_false_positive.json) |
| **Baseline Comparison** | `10` hidden-regression runs + `10` clean runs (`8,000` rows each) | Naive aggregate gate caught **`0 / 10`** bad models; Plimsoll caught **`9 / 10`** bad models and passed **`10 / 10`** clean models | [`baseline_comparison.json`](experiments/results/baseline_comparison.json) |
| **Detection Recall Power Curve** | `20` trials per `(slice_size, effect)` cell | **`1.00`** (`20 / 20`) recall across `-3 pp` to `-12 pp` at `n >= 1,000`; **`0.95`** (`19 / 20`) at `n = 250, -5 pp`; **`0.90`** (`18 / 20`) at `n = 500, -3 pp` | [`detection_recall.csv`](experiments/results/detection_recall.csv) |

![Plimsoll Detection Recall Power Curve](experiments/results/detection_recall.svg)

---

## Auditability & Reproducibility

Every `report.json` embeds the fields required to audit and reproduce any release decision:

- `meta.tool_version` — exact Plimsoll (`releasegate`) version that produced the verdict.
- `meta.data_hash` — SHA-256 of the column-sorted canonical CSV bytes.
- `meta.policy_hash` — SHA-256 of the canonical `effective_policy` JSON.
- `meta.random_seed` — seed controlling bootstrap resampling.
- `effective_policy` — full resolved YAML policy with defaults materialized.

See the [Operations & Reproducibility Runbook](docs/runbook.md) for step-by-step replay instructions.

---

## Comparison with Existing Tools

| Capability | Plimsoll | Evidently / Deepchecks |
|---|---|---|
| Primary focus | Paired candidate-vs-baseline promotion gating | Broad data/model monitoring & test suites |
| Automatic slice discovery + BH-FDR | Built-in (`depth <= 2` + BH correction) | Rarely paired with FDR-controlled gating |
| Policy-as-code with deterministic exit codes | Strict Pydantic v2 YAML (`extra="forbid"`) | Custom scripting typically needed |
| Reproducible audit hashes | Built-in SHA-256 data & policy hashes | Custom setup typically needed |
| Client-side browser execution (no upload) | Pyodide Web Worker running identical wheel | Server/notebook execution |

---

## Documentation

- [Architecture](docs/architecture.md)
- [Policy Reference](docs/policy-reference.md)
- [Statistical Methodology](docs/statistics.md)
- [Known Limitations](docs/limitations.md) — `depth <= 2` search space, IID assumption, Simpson's paradox, no-label ceiling, browser cell limits
- [Operations & Reproducibility Runbook](docs/runbook.md)
- [Architecture Decision Records](docs/decisions/)
- [Changelog](CHANGELOG.md)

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

To build the wheel and static browser app locally:

```bash
make build-web
```

Please review [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md) before opening pull requests or reporting vulnerabilities.

---

## License

Apache License 2.0 — see [LICENSE](LICENSE).

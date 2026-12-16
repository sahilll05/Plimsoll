# ReleaseGate — Project Specification

> **Audience:** an AI coding agent (and the human owner) who will build this project from scratch.
> **Companion file:** `RULES.md` (mandatory rules the agent must follow, including Git/commit rules).
> **Status of this document:** the source of truth. If code and this document disagree, stop and ask the owner (see RULES.md §12).

---

## 1. One-paragraph summary

**ReleaseGate** is an open-source tool that decides whether a *candidate* ML model is safe to replace a *baseline* model. Given prediction logs from both models on the same rows, plus a YAML policy, it finds the data **slices** (e.g. `region == 'APAC' AND amount > 500`) where the candidate got meaningfully worse, tests whether those regressions are statistically real (not noise), and returns a **PASS / WARN / FAIL** verdict with evidence. It ships as (1) a Python library, (2) a CLI, (3) a GitHub Action that gates CI/CD, and (4) a static website that runs the same code **in the user's browser** (Pyodide), so data never leaves the user's machine.

## 2. The problem

Teams approve a new model because **overall** accuracy/F1 improved. But the candidate may be much worse for a specific region, customer segment, or input range. Aggregate metrics hide this. Existing tools (Evidently, Deepchecks, etc.) report metrics and drift but rarely provide **automated slice discovery + statistical significance control + policy-as-code gating** in one CI-friendly workflow.

**Example:** 50,000 rows from a fraud model. Overall accuracy: baseline 91.0%, candidate 92.0% → a naive check approves. ReleaseGate finds `region=APAC AND amount>500` (n=3,200): baseline 90%, candidate 84%, delta −6 pp, FDR-adjusted p < 0.001 → policy says max regression 2 pp → **FAIL**, slice named in report.

## 3. Goals and non-goals

### Goals (v0.1 → v1.0)
- G1. Paired comparison of two models on identical rows, overall and per slice.
- G2. Automatic slice generation (depth ≤ 2) with minimum-support filtering.
- G3. Correct statistics: paired tests, bootstrap CIs, multiple-comparison correction (Benjamini–Hochberg).
- G4. Policy-as-code (strictly validated YAML) → deterministic verdict + exit codes.
- G5. Reports in JSON (machine), Markdown (PR comment), HTML (human, standalone).
- G6. CLI + GitHub Action for CI gating.
- G7. Website running the identical core library in-browser (no server-side data handling).
- G8. Reproducibility: every report carries data hash, policy hash, tool version, random seed.
- G9. Self-validation: simulation experiments proving detection recall and false-positive control.
- G10. (Phase 2) MLflow integration. (Phase 3) Kubernetes/Argo Rollouts hook.

### Non-goals
- Not a training platform, feature store, serving layer, or monitoring dashboard.
- Not an AutoML tool. Does not generate or execute user code.
- Not a drift detector (may borrow ideas, but compares *two models' predictions*, not data over time).
- No user accounts, no server-side storage of uploaded data in v1.

## 4. Users and use cases

| User | Use case | Entry point |
|---|---|---|
| ML engineer | Check candidate before merging a retrain PR | GitHub Action / CLI |
| Data scientist | Explore where the new model is worse | Website / Python library |
| ML platform team | Automate promotion gating in MLflow/CI | CLI + MLflow integration |
| Reviewer/manager | Read a verdict and its reasons | HTML/Markdown report |

## 5. Key concepts (glossary)

- **Baseline:** current production model. **Candidate:** proposed replacement.
- **Paired data:** both models scored the *same rows*; comparisons use per-row pairing (much stronger statistically).
- **Slice:** a subset of rows defined by a conjunction of feature conditions (depth = number of conditions).
- **Support:** number of rows in a slice (`n`).
- **Delta:** `candidate_metric − baseline_metric` after **direction normalization** (see §8.2): **positive = candidate better, negative = regression**, for every metric.
- **FDR:** false discovery rate; we control it with Benjamini–Hochberg across all tested slices.
- **Verdict:** `PASS`, `WARN` (insufficient evidence or soft issue), `FAIL`.

---

## 6. Input specification

### 6.1 Prediction log file (CSV or Parquet)

One row per request. Both models must have scored every row. Parquet supported in CLI/library; **CSV is the guaranteed format in the browser** (Parquet in browser only if the Pyodide build supports it).

| Column (default name) | Required | Description |
|---|---|---|
| `id` | no | Row identifier (used for duplicate checks) |
| feature columns | yes (≥1) | Any columns used for slicing; numeric or categorical |
| `baseline_pred` | yes | Class label (classification) or value (regression) |
| `candidate_pred` | yes | Same type as baseline |
| `baseline_score` / `candidate_score` | only for AUC/logloss/calibration | Probability of positive class (binary) |
| `label` | optional | Ground truth. **Without it → disagreement-only mode (§9.9)** |
| `baseline_latency_ms` / `candidate_latency_ms` | only for latency rules | Per-request latency |
| `timestamp` | optional | Enables time-based slicing (v0.3+) |

Column names are remapped via the policy's `data.columns` section (§7).

### 6.2 Validation rules (loader must enforce; fail fast with actionable errors)

1. File readable, ≥ 1 feature column, ≥ `min_rows` (default 500) rows.
2. All mapped columns exist. Names unique.
3. `baseline_pred`/`candidate_pred`: no nulls (if null → error listing count and first 5 row indices).
4. `label`: if present, null fraction reported; rows with null label are excluded from label-based metrics only, and the exclusion count appears in the report.
5. Duplicate `id`s → warning (error if `strict: true`).
6. Class labels in preds must be a subset of label values (classification); otherwise error.
7. Score columns must be in [0, 1].
8. Latency values must be ≥ 0 and finite.
9. Feature columns with > 50% nulls → warning; constant columns → ignored for slicing with note.
10. Memory guard: if rows × columns exceeds configured limit (web: default 2M cells ≈ safe), refuse with a message suggesting the CLI or sampling.

### 6.3 Task types
`binary_classification`, `multiclass_classification`, `regression`. v0.1 priority: binary classification, then regression, then multiclass.

---

## 7. Policy specification (YAML)

Strictly validated with Pydantic v2 (`extra = "forbid"`). Unknown keys = error. The **effective policy** (with defaults filled in) is embedded in every report.

```yaml
version: 1

data:
  task: binary_classification        # binary_classification | multiclass_classification | regression
  positive_label: 1                  # binary only
  columns:
    id: txn_id
    label: is_fraud
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
    baseline_score: baseline_proba   # optional
    candidate_score: candidate_proba # optional
    baseline_latency_ms: base_lat    # optional
    candidate_latency_ms: cand_lat   # optional
  slice_features: auto               # auto | [region, amount, age_group]
  exclude_features: [txn_id]

metric: f1                           # accuracy | f1 | precision | recall | auc | rmse | mae
average: binary                      # for f1/precision/recall: binary | macro

slicing:
  max_depth: 2                       # 1 or 2 in v1
  min_slice_support: 200
  numeric_bins: 5                    # quantile bins
  max_categories: 20                 # rarer values grouped into "__other__"
  discover_with_tree: false          # exploratory only (§9.4)

statistics:
  alpha: 0.05                        # FDR level
  bootstrap_resamples: 2000
  random_seed: 1234

rules:
  - id: overall-no-regression
    type: overall_delta
    min_delta: -0.005                # delta must be >= -0.5 pp

  - id: slice-regression
    type: slice_delta
    max_regression: 0.02             # no significant slice may regress by more than 2 pp
    protected_slices:
      - where: "region == 'APAC'"
        max_regression: 0.01

  - id: latency-abs
    type: latency_p95
    max_ms: 80                       # candidate p95 must be <= 80 ms

  - id: latency-ratio
    type: latency_p95_ratio
    max_ratio: 1.15                  # candidate p95 <= 1.15 x baseline p95

on_insufficient_data: warn           # warn | fail
```

### 7.1 Rule types (v1)

| Type | Parameters | Passes when |
|---|---|---|
| `overall_delta` | `min_delta` | overall delta ≥ `min_delta` |
| `slice_delta` | `max_regression`, `protected_slices[]` | no slice meets the **regression condition** (§9.6) |
| `latency_p95` | `max_ms` | candidate p95 ≤ `max_ms` |
| `latency_p95_ratio` | `max_ratio` | cand p95 / base p95 ≤ `max_ratio` |
| `calibration_delta` (v0.3) | `max_ece_increase` | candidate ECE − baseline ECE ≤ limit |
| `disagreement_rate` (v0.2) | `max_rate` | share of rows where models disagree ≤ limit |

### 7.2 Protected slices
`where` is a restricted expression language: `column op literal` joined with `AND`/`OR`, ops `== != < <= > >= in`. **Never use `eval`.** Parse with a small hand-written parser or `pandas.DataFrame.query` restricted to a validated AST. Protected slices are always tested (even if below auto-generated support rules, they are still subject to `min_slice_support`; if below → WARN).

### 7.3 Verdict logic (deterministic)

```
for each rule -> status in {pass, warn, fail}
verdict = FAIL  if any rule == fail
        = WARN  elif any rule == warn
        = PASS  otherwise
```
`on_insufficient_data: fail` upgrades insufficient-evidence warnings to failures.

### 7.4 Exit codes (CLI / Action)

| Code | Meaning |
|---|---|
| 0 | PASS |
| 1 | FAIL |
| 2 | WARN (Action option `fail-on-warn` turns this into failure) |
| 3 | Input / policy / usage error |
| 4 | Internal error |

---

## 8. Core computation spec

### 8.1 Supported metrics

| Metric | Direction | Per-slice test |
|---|---|---|
| accuracy | higher better | exact McNemar (one-sided) + paired bootstrap CI |
| precision, recall, f1 | higher better | paired bootstrap |
| auc | higher better | paired bootstrap (needs scores & both classes in slice) |
| rmse, mae | lower better | paired bootstrap over per-row errors |

### 8.2 Direction normalization
Define `delta = m(candidate) − m(baseline)` for higher-better metrics and `delta = m(baseline) − m(candidate)` for lower-better metrics. **So negative delta always means regression.** The report also stores raw metric values.

### 8.3 Statistical procedures

**Exact McNemar (accuracy), one-sided for regression:**
- `b` = rows baseline correct & candidate wrong; `c` = baseline wrong & candidate correct.
- H0: candidate not worse. Test: `scipy.stats.binomtest(b, b + c, 0.5, alternative="greater")` → p-value that regression count exceeds chance. If `b + c == 0` → p = 1.0 and flag "models agree everywhere".
- Report `b`, `c`, `p`.

**Paired bootstrap (all other metrics, and CI for accuracy):**
- Resample **row indices with replacement within the slice**, recompute both metrics on the same resampled rows, record delta. `B = bootstrap_resamples` (default 2000).
- CI95 = percentile interval (2.5, 97.5).
- One-sided p for regression = `(1 + #{delta* >= 0}) / (B + 1)`, i.e. share of bootstrap deltas not showing regression (documented as an approximation).
- Seeded RNG (`numpy.random.default_rng(seed)`); per-slice seeds derived deterministically (`seed + stable_hash(slice_id)`) so results are order-independent.
- Vectorize: for accuracy-like metrics, work on per-row correctness arrays; avoid Python loops over resamples where possible.

**Multiple comparisons — Benjamini–Hochberg:**
- Collect p-values of **all tested slices** (after support filter, depth 1 and 2, plus protected slices). `m` = their count.
- Sort ascending, adjusted `p_(i) = min_{j>=i}( p_(j) * m / j )`, clip to 1. Implement in `stats.py`; unit-test against `statsmodels.stats.multitest.multipletests(method="fdr_bh")` (dev dependency only).
- A slice is **significant** if `p_adjusted < alpha`.

**Latency:** p95 via `numpy.percentile(..., 95, method="higher")`; bootstrap CI for p95 and the ratio. Latency rules use point estimate by default; CI is reported.

### 8.4 Calibration (v0.3)
Expected Calibration Error with 10 equal-width bins, overall and per slice; delta = ECE_candidate − ECE_baseline (positive = worse; normalize so negative = regression).

---

## 9. Pipeline (step by step)

### 9.1 Load & validate → `loader.py`
Read file, apply column mapping, run §6.2 checks, compute `data_hash` = SHA-256 of canonical bytes (sorted columns, `to_parquet`-independent: hash of CSV bytes or of a deterministic serialization; document choice in ADR-003). Return a typed `Dataset` object.

### 9.2 Overall metrics → `metrics.py`
Compute baseline/candidate/delta overall; for classification also confusion counts; record number of rows used.

### 9.3 Slice generation → `slicing.py`
1. Candidate features = `slice_features` (auto = all non-excluded, non-constant feature columns).
2. **Categorical** (object/category/bool or numeric with ≤ `max_categories` unique): one predicate per value; rarer values → `__other__`; nulls → `__missing__`.
3. **Numeric**: `numeric_bins` quantile bins (`pd.qcut` with `duplicates="drop"`); predicate = interval. Record bin edges in the slice definition.
4. **Depth 2**: pairwise conjunction of depth-1 predicates from *different* features.
5. Compute membership as boolean masks (bitmask-style, cache depth-1 masks and AND them). Drop slices with `n < min_slice_support`.
6. Guard against explosion: cap the number of depth-2 candidate pairs (default 5,000, configurable) by pre-filtering depth-1 slices (keep those with support ≥ min support); log how many were skipped.
7. Each slice gets a stable `id` (hash of its canonical definition) and a human-readable definition string.
8. Record **parent/child** relationships (depth-2 slice → its two depth-1 parents) for Simpson's-paradox display.

### 9.4 Optional tree-based discovery (exploratory)
When `discover_with_tree: true`: fit a shallow `DecisionTreeClassifier(max_depth=3, min_samples_leaf=min_support)` on target `candidate_wrong & baseline_right` (classification) or on error-delta sign (regression), extract leaf rules as slices. **These are data-dependent selections**, so they are flagged `exploratory: true`, excluded from the FDR family and from gating unless a held-out half is used for testing (split rows 50/50 with seed; discover on one half, test on the other). Requires scikit-learn → **optional dependency** (`releasegate[discovery]`), **not** available in the web build in v1.

### 9.5 Test each slice → `stats.py`
Compute baseline/candidate metric, delta, CI95, raw p (McNemar for accuracy, bootstrap otherwise), `n`, and for McNemar `b`, `c`.

### 9.6 Correct & classify → `stats.py` + `policy.py`
Apply BH across the family. A slice is classified:

- **REGRESSION (blocking):** `delta <= -max_regression` **and** `p_adjusted < alpha` **and** `n >= min_slice_support`.
- **SUSPECTED (insufficient evidence):** `delta <= -max_regression` but `p_adjusted >= alpha`. → rule status `warn` (or `fail` if `on_insufficient_data: fail`).
- **OK:** otherwise.
- For protected slices, use the stricter `max_regression` from the policy.
- Improvement slices (delta ≥ +max_regression and significant) are reported as **notable improvements** (informational).

### 9.7 Apply policy → `policy.py`
Evaluate each rule, produce `RuleResult(id, type, status, message, evidence_slice_ids, observed, threshold)`. Compute the verdict (§7.3).

### 9.8 Report → `report.py`
Build the JSON report (§10), then render Markdown and HTML from the JSON only (renderers never recompute).

### 9.9 No-label mode (disagreement analysis)
If `label` absent: skip accuracy/F1/etc. Compute overall disagreement rate and per-slice disagreement rate (candidate_pred ≠ baseline_pred), with Wilson CIs and BH-corrected comparison against overall rate. Verdict ceiling is **WARN** at most (cannot prove regression without labels); the report states clearly: *"Weaker evidence: no ground truth."* Rule type `disagreement_rate` applies.

---

## 10. Output specification

### 10.1 JSON report (canonical; schema versioned `report_version: 1`)

```json
{
  "report_version": 1,
  "verdict": "FAIL",
  "summary": "1 rule failed: slice-regression (1 significant regressing slice)",
  "overall": {
    "metric": "f1",
    "baseline": 0.910,
    "candidate": 0.920,
    "delta": 0.010,
    "ci95": [0.004, 0.016],
    "n": 50000
  },
  "rules": [
    {
      "id": "slice-regression",
      "type": "slice_delta",
      "status": "fail",
      "message": "Slice region == 'APAC' AND amount > 500 regressed by 6.0 pp (limit 2.0 pp, adjusted p=0.0004)",
      "evidence_slices": ["s_a1b2c3"],
      "observed": -0.060,
      "threshold": -0.020
    }
  ],
  "slices": [
    {
      "id": "s_a1b2c3",
      "definition": "region == 'APAC' AND amount > 500",
      "predicates": [
        {"feature": "region", "op": "==", "value": "APAC"},
        {"feature": "amount", "op": ">", "value": 500.0}
      ],
      "depth": 2,
      "parents": ["s_111", "s_222"],
      "n": 3200,
      "baseline": 0.900,
      "candidate": 0.840,
      "delta": -0.060,
      "ci95": [-0.081, -0.039],
      "p_raw": 0.00002,
      "p_adjusted": 0.0004,
      "test": "mcnemar_exact",
      "b": 310,
      "c": 118,
      "classification": "regression",
      "exploratory": false,
      "protected": false
    }
  ],
  "latency": {
    "baseline_p95_ms": 62.0,
    "candidate_p95_ms": 71.0,
    "ratio": 1.145
  },
  "data_quality": {
    "rows": 50000,
    "rows_with_label": 50000,
    "warnings": []
  },
  "effective_policy": { "...": "full policy with defaults" },
  "meta": {
    "tool_version": "0.1.0",
    "report_version": 1,
    "data_hash": "sha256:...",
    "policy_hash": "sha256:...",
    "random_seed": 1234,
    "slices_tested": 412,
    "slices_skipped_low_support": 97,
    "runtime_seconds": 8.4,
    "created_at": "2026-01-01T00:00:00Z"
  }
}
```

`created_at` is the only non-deterministic field; everything else must be **byte-identical** across runs with the same inputs and seed (tests enforce this by excluding `created_at` and `runtime_seconds`).

### 10.2 Markdown report (PR comment)
Starts with a hidden marker `<!-- releasegate-report -->` (for comment upsert), then: verdict badge line, overall table, rules table (status icon, message), top-10 worst slices table (definition, n, baseline, candidate, delta, CI, p_adj), warnings, footer with hashes and version. Keep under 60,000 characters (GitHub comment limit is 65,536).

### 10.3 HTML report
Single self-contained file (inline CSS/JS, no external requests): verdict banner, rules, sortable slice table, **forest plot** (delta ± CI per slice, SVG), parent/child drilldown, effective policy viewer, reproducibility footer. Must work offline.

---

## 11. Repository architecture

```
releasegate/
├── pyproject.toml                # package metadata, deps, tool config (ruff, mypy, pytest)
├── README.md
├── LICENSE                       # Apache-2.0 (see ADR-001)
├── CHANGELOG.md
├── PROGRESS.md                   # agent-maintained build log (see RULES.md)
├── PROJECT_DETAIL.md             # this file
├── RULES.md
├── Makefile                      # make setup | test | lint | typecheck | demo | build-web
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                # lint + typecheck + tests (py 3.10–3.12)
│   │   ├── validation.yml        # nightly simulation experiments
│   │   ├── pages.yml             # build + deploy website
│   │   └── release.yml           # tag -> PyPI + GitHub release
│   ├── ISSUE_TEMPLATE/
│   └── pull_request_template.md
├── action.yml                    # GitHub Action definition (composite)
├── src/releasegate/
│   ├── __init__.py               # public API, __version__
│   ├── core/
│   │   ├── loader.py             # read + validate + hash
│   │   ├── schema.py             # Pydantic models: Policy, Dataset meta, Report
│   │   ├── metrics.py            # metric functions + direction table
│   │   ├── slicing.py            # slice generation, predicate parser
│   │   ├── stats.py              # McNemar, bootstrap, BH-FDR, Wilson CI
│   │   ├── policy.py             # rule engine + verdict
│   │   ├── discovery.py          # optional tree-based discovery
│   │   └── report.py             # JSON builder + Markdown/HTML renderers
│   ├── cli/
│   │   └── main.py               # Typer app
│   ├── integrations/
│   │   ├── github.py             # PR comment upsert helper
│   │   └── mlflow.py             # phase 2
│   └── templates/                # Jinja2 / string templates for md & html
├── web/                          # static site (see §13)
├── examples/
│   ├── generate_synthetic.py     # failure-injection generator
│   ├── fraud_demo/               # data + policy + expected report
│   └── policies/                 # strict.yaml, lenient.yaml, no_label.yaml
├── experiments/
│   ├── detection_recall.py
│   ├── null_false_positive.py
│   ├── baseline_comparison.py
│   └── results/                  # committed small result tables + plots
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── property/                 # hypothesis tests
│   └── golden/                   # golden reports
└── docs/
    ├── architecture.md
    ├── policy-reference.md
    ├── statistics.md             # derivations, assumptions, references
    ├── limitations.md
    ├── runbook.md
    ├── decisions/                # ADR-0001-*.md ...
    └── mlflow-integration.md
```

**Core principle:** `src/releasegate/core` is pure Python, deterministic, with no network, no filesystem writes, and no CLI/web imports. CLI, Action, web worker, and integrations are thin wrappers.

### 11.1 Dependencies (pin ranges in pyproject; lock in CI)
- Runtime (core): `numpy`, `pandas`, `scipy`, `pydantic>=2`, `pyyaml`, `jinja2` (or plain string templates for Pyodide simplicity).
- CLI extra: `typer`, `rich`, `pyarrow`.
- Discovery extra: `scikit-learn`.
- MLflow extra: `mlflow`.
- Dev: `pytest`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, `statsmodels` (for reference tests only), `pre-commit`.
- **Pyodide constraint:** core must run in Pyodide. Before adding any core dependency, verify it is in the Pyodide package list for the pinned Pyodide version; otherwise isolate it behind an extra. Record in an ADR.

### 11.2 Python API (public surface, stable from v0.1)

```python
from releasegate import run_check, load_policy

policy = load_policy("policy.yaml")                 # -> Policy (validated)
report = run_check(data="preds.parquet", policy=policy)   # -> Report (pydantic)
report.verdict            # "PASS" | "WARN" | "FAIL"
report.to_json(); report.to_markdown(); report.to_html()
```

Internal function signatures (agent must implement with type hints and docstrings):

```python
# stats.py
def mcnemar_exact_one_sided(b: int, c: int) -> float: ...
def paired_bootstrap_delta(
    y_true: np.ndarray, base: np.ndarray, cand: np.ndarray,
    metric_fn: Callable[[np.ndarray, np.ndarray], float],
    higher_is_better: bool, n_resamples: int, rng: np.random.Generator,
) -> BootstrapResult: ...   # delta, ci_low, ci_high, p_one_sided
def benjamini_hochberg(p_values: Sequence[float]) -> np.ndarray: ...
def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]: ...

# slicing.py
def generate_slices(df: pd.DataFrame, cfg: SlicingConfig) -> list[Slice]: ...
def parse_predicate_expression(expr: str) -> Predicate: ...   # restricted grammar, no eval

# policy.py
def evaluate_rules(policy: Policy, overall: OverallResult,
                   slices: list[SliceResult], latency: LatencyResult | None) -> list[RuleResult]: ...
def decide_verdict(results: list[RuleResult], on_insufficient: str) -> Verdict: ...
```

---

## 12. CLI specification

```
releasegate check   --data preds.parquet --policy policy.yaml
                    [--out-dir reports/] [--format json,md,html]
                    [--fail-on-warn] [--seed 1234] [--quiet]
releasegate validate-policy policy.yaml        # strict schema check, prints effective policy
releasegate inspect --data preds.parquet --policy policy.yaml   # data-quality summary, no verdict
releasegate demo    [--out-dir ./demo]         # generates synthetic data + runs a FAIL example
releasegate mlflow  ...                        # phase 2
releasegate --version
```

Behavior: human-readable summary via `rich`; always writes JSON to `--out-dir` (default `./releasegate-report/`); exit codes per §7.4; never prints data rows beyond slice definitions and aggregate stats.

---

## 13. GitHub Action specification

`action.yml` (composite action):

| Input | Default | Description |
|---|---|---|
| `data` | required | Path to prediction log in the repo or workspace |
| `policy` | required | Path to policy YAML |
| `out-dir` | `releasegate-report` | Output directory |
| `comment-on-pr` | `true` | Post/update PR comment |
| `fail-on-warn` | `false` | Treat WARN as failure |
| `version` | pinned latest | releasegate version to install |

Steps: setup Python → `pip install releasegate==<version>` → run `releasegate check` → upload report as artifact → if PR and `comment-on-pr`: find existing comment containing `<!-- releasegate-report -->` and **update it** (else create) → set job outcome from exit code. Needs `permissions: pull-requests: write` (documented). Outputs: `verdict`, `report-path`. Pin third-party actions by SHA.

Example workflow (document in README):

```yaml
name: model-gate
on: [pull_request]
permissions: { contents: read, pull-requests: write }
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<sha>
      - uses: <owner>/releasegate@v0
        with:
          data: eval/predictions.parquet
          policy: policies/release.yaml
```

---

## 14. Website architecture

### 14.1 Principles
1. **Privacy by design:** user data is processed entirely in the browser. No upload endpoint exists. State this in the UI and enforce with a strict `Content-Security-Policy` (`connect-src 'self'` plus the Pyodide CDN/self-hosted path only).
2. **Same code as CLI:** the site runs the `releasegate` wheel inside Pyodide. No re-implementation in JavaScript.
3. **Free hosting:** static site on GitHub Pages (or Cloudflare Pages). No backend in v1.

### 14.2 Stack
- Vite + React + TypeScript + Tailwind CSS.
- Pyodide (pin an exact version; self-host or load from jsDelivr with SRI hashes) running inside a **Web Worker** so the UI stays responsive.
- `releasegate` pure-Python wheel built in CI, copied to `web/public/wheels/`, installed in the worker with `micropip.install` (with deps from Pyodide's bundled packages: numpy, pandas, scipy, pyyaml, pydantic).
- CSV parsing: pass file bytes into the worker (transferable `ArrayBuffer`) and parse with pandas in Pyodide; show a preview using the first 50 rows.
- Monaco editor (or CodeMirror) for the policy YAML, with schema validation messages from `validate_policy` run in the worker.
- Charts: hand-rolled SVG (forest plot) or Recharts.

### 14.3 Pages / views
1. **Home / Run:** drag-and-drop file, column-mapping wizard (auto-guess by names), policy editor with templates (strict / lenient / no-label), "Run check" button, progress bar (stages: loading, slicing, testing, reporting).
2. **Report:** verdict banner; rules table; slice table (sortable, filterable, search by feature); forest plot; slice detail drawer (definition, n, metrics, CI, b/c counts, parents); data-quality warnings; effective policy; reproducibility footer.
3. **Examples:** one-click load of bundled synthetic datasets (clear FAIL, clean PASS, WARN no-label).
4. **Docs:** policy reference, statistics explanation, limitations (rendered from `docs/` markdown at build time).
5. **Export:** download JSON, Markdown, HTML; "copy PR comment".

### 14.4 Data flow

```
Browser UI ──(file bytes + policy text)──► Web Worker (Pyodide)
                                              │ import releasegate
                                              │ run_check(...)
Browser UI ◄──(progress events, report JSON)──┘
     │ render report; user downloads files locally
```
Worker protocol (typed messages): `INIT` → `READY`; `RUN {csvBytes, policyYaml, options}` → `PROGRESS {stage, pct}` → `RESULT {reportJson}` | `ERROR {code, message}`; `CANCEL`.

### 14.5 Limits and UX safeguards
- Default max file size 100 MB / ~2M cells; show a clear message above that and link to the CLI.
- Pyodide first load is heavy (tens of MB): show loading state; cache via service worker; document it.
- Bootstrap resamples default lower in browser (e.g. 1000) with a visible setting.
- Accessible (keyboard navigable, color not the only signal for PASS/FAIL), responsive.
- No analytics that touch user data. If analytics are added, aggregate page-view only and documented in README.

### 14.6 Deployment
`pages.yml`: on push to `main` → build wheel → build Vite site → run Playwright smoke test (load example, run, assert verdict FAIL) → deploy to GitHub Pages. Version shown in footer; links to the exact commit.

### 14.7 Optional later: self-hosted server mode
A `docker compose up` FastAPI wrapper for teams that want server-side runs on big files. Out of scope until v1.0; requires ADR.

---

## 15. Integrations (later phases)

### 15.1 MLflow (Phase 2, v0.4)
- `releasegate mlflow --tracking-uri URI --baseline runs:/<id>/preds --candidate runs:/<id>/preds --eval-data eval.parquet --policy p.yaml`
- Loads prediction artifacts from two runs (or registered model versions via aliases) and joins them on `id`.
- Logs `report.json` and HTML as artifacts on the candidate run; sets tags `releasegate.verdict`, `releasegate.policy_hash`; logs `overall_delta`, `worst_slice_delta` as metrics.
- Optional `--promote-alias champion`: on PASS only, moves alias to the candidate version.
- Demo: docker-compose with MLflow + MinIO for local testing (kept in `examples/mlflow_demo/`).

### 15.2 Kubernetes / Argo Rollouts (Phase 3, v0.6)
- Traffic capture sidecar or gateway middleware writes request/response logs to object storage.
- Shadow replay job runs candidate on captured traffic → prediction log → `releasegate check`.
- Argo Rollouts `AnalysisTemplate` using a `Job`/web provider that runs the check and returns success/failure to gate canary promotion.
- Kind-based e2e demo documented in `docs/`.

---

## 16. Validation experiments ("prove it works")

All in `experiments/`, runnable with `make experiments`, seeded, results committed as small tables/plots and referenced in README.

### 16.1 Synthetic data generator (`examples/generate_synthetic.py`)
Parameters: rows, features (categorical + numeric), base accuracy, candidate accuracy, **injected regression slices** (definition, size, effect), latency shift, noise. Output: prediction log + ground-truth description of injected slices (`truth.json`).

### 16.2 Experiments
1. **Detection recall:** inject slices of varying size (200–5000) and effect (1–10 pp); measure the fraction detected as REGRESSION. Plot a power curve (recall vs. size × effect).
2. **Null false-positive rate:** both models statistically identical (candidate differs only by independent noise); run 500 simulations; assert FAIL rate for slice rule ≲ configured alpha (+ tolerance). Also show what happens **without** FDR correction (to demonstrate why it matters).
3. **Baseline comparison:** overall-metric check passes the bad candidate; ReleaseGate fails it.
4. **Real dataset demo:** train two models (e.g. logistic regression vs. gradient boosting) on a public tabular dataset (e.g. UCI Adult / German Credit — verify license), construct a candidate that wins overall but loses on a real subgroup; show detection.
5. **Runtime benchmark:** rows × features × depth vs. wall time and memory (CLI and Pyodide).

### 16.3 CI use
`validation.yml` runs a reduced version nightly; a regression in power or in false-positive rate fails the workflow.

---

## 17. Testing strategy

| Layer | What | Tools |
|---|---|---|
| Unit | metrics, BH, McNemar, Wilson, predicate parser, policy validation | pytest |
| Reference | BH vs. statsmodels; McNemar vs. hand-calculated tables; bootstrap vs. known analytic CI on simple cases | pytest |
| Property | BH monotonicity, adjusted p ≥ raw p, swapping baseline/candidate flips delta sign, permuting rows doesn't change results | hypothesis |
| Golden | full run on `examples/fraud_demo` equals committed golden report (minus volatile fields) | pytest |
| Integration | CLI end-to-end, exit codes, report files created, Action script logic (mock GitHub API) | pytest, subprocess |
| Web | Playwright smoke: load example → run → FAIL banner → export works | Playwright |
| Security | predicate parser rejects injection (`__import__`, `;`, backticks) | pytest |

Coverage target: ≥ 90% on `core/stats.py`, `core/policy.py`, `core/slicing.py`; ≥ 80% overall.

---

## 18. Security and privacy

- No `eval`/`exec` on user input anywhere. Predicate grammar is parsed explicitly.
- YAML loaded with `yaml.safe_load` only.
- Browser: strict CSP, no remote data egress, SRI on CDN assets, no `innerHTML` with report content (escape slice values; they come from user data).
- HTML report: escape all user-derived strings.
- CLI never uploads anything; no telemetry.
- GitHub Action: least-privilege permissions, third-party actions pinned by SHA, no secrets echoed.
- Dependency scanning: `pip-audit` in CI; Dependabot enabled.
- Release: PyPI trusted publishing (OIDC), signed tags if possible.

---

## 19. Documentation deliverables

- **README:** problem, 60-second demo (`pip install releasegate && releasegate demo`), screenshots/GIF, Action example, link to live site, honest comparison with Evidently/Deepchecks, limitations.
- **docs/statistics.md:** every test used, assumptions, references, why one-sided McNemar, why BH, bootstrap caveats.
- **docs/policy-reference.md:** every key, default, example.
- **docs/limitations.md:** see §21.
- **docs/decisions/ADR-*.md:** one per significant decision (license, hashing method, Pyodide constraints, bootstrap p-value approach, web framework, etc.).
- **docs/runbook.md:** how to debug a surprising FAIL, how to reproduce a report from hashes.
- **CONTRIBUTING.md**, **CODE_OF_CONDUCT.md**, **SECURITY.md**.

---

## 20. Roadmap with acceptance criteria

Each milestone ends with: all tests green, docs updated, `PROGRESS.md` updated, a git tag, and a short "what to try / how to break it" note for the owner (see RULES.md).

| Milestone | Scope | Acceptance criteria |
|---|---|---|
| **M0 — Scaffold** (day 1–2) | Repo, pyproject, ruff/mypy/pytest, CI, pre-commit, ADR-001/002, README skeleton | `make test lint typecheck` pass locally and in CI; first commit pushed |
| **M1 — Data & metrics** (week 1) | Schema models, loader + validation, metrics, synthetic generator | Loader rejects every invalid case in §6.2 with clear message; generator writes data + `truth.json`; unit tests for each metric |
| **M2 — Stats & slicing** (week 2) | `stats.py`, `slicing.py`, predicate parser | BH matches statsmodels; McNemar matches reference; slicing respects min support and caps; property tests pass |
| **M3 — Policy & reports** (week 3) | Policy engine, verdicts, JSON/MD/HTML reports | Golden-report test passes; effective policy embedded; deterministic output verified |
| **M4 — CLI, Action, validation** (week 4) | CLI, `action.yml`, PR comment upsert, experiments 16.2 (1–3) | Exit codes correct; Action demo repo shows PR comment; null false-positive rate within tolerance; results committed |
| **M5 — Website** (week 5) | Vite app, worker, pages, Playwright smoke, Pages deploy | Live URL works offline-after-load; example run FAIL banner; no network calls with user data (verified in test) |
| **M6 — Launch polish** (week 6) | Docs, ADRs, limitations, demo video/GIF, PyPI release v0.1.0 | `pip install releasegate` works from PyPI; README complete; release notes |
| **M7 — MLflow** (v0.4) | MLflow integration + demo | Docker demo logs verdict tags/artifacts; alias promotion only on PASS |
| **M8 — K8s hook** (v0.6) | Shadow replay + Argo analysis demo | Kind demo blocks a bad canary and allows a good one |
| **M9 — Extras** | Calibration, multiclass, time slices, no-label polish | Each with tests and docs |

---

## 21. Known pitfalls and limitations (must be documented)

- **Slice explosion / multiple testing:** mitigated by depth ≤ 2, min support, FDR. Still a heuristic search space; undiscovered slices (depth ≥ 3, unusual cuts) are not covered.
- **Simpson's paradox:** parent and child slices can disagree; report both and display relations.
- **Selection bias in discovered slices:** tree-based slices are exploratory unless tested on held-out rows.
- **Pairing assumption:** both models must score the same rows; the loader cannot detect if the log is not representative of production.
- **Label quality/delay:** verdicts are only as good as labels; no-label mode is weaker evidence.
- **Bootstrap p-value:** an approximation; for accuracy the exact McNemar is preferred.
- **Distribution shift:** the check says nothing about future data.
- **Non-IID data (time series, grouped users):** row-level bootstrap/McNemar assume independence; document and offer group-aware resampling later (`group_by` column).
- **Latency:** only meaningful if latencies were measured under comparable load/hardware.
- **Fairness:** not a fairness audit tool, though slices can include protected attributes.

---

## 22. Definition of done (project level, v0.1.0)

1. All M0–M6 acceptance criteria met.
2. Null-case experiment shows the slice-rule false-FAIL rate ≤ alpha + tolerance, documented.
3. Detection power curve published in README.
4. Live website deployed from `main` via CI.
5. Action tested in a public demo repo with a real PR comment screenshot.
6. Every significant design decision has an ADR; limitations documented.
7. Repository history is clean, conventional, and tells the story of the build (see RULES.md §3).

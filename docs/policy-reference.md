# Policy Reference (`version: 1`)

ReleaseGate policies are YAML files validated strictly by Pydantic v2 (`extra = "forbid"`). Any unknown key or inconsistent task/metric pairing fails immediately with `PolicyError`.

## Top-Level Keys

| Key | Type | Default | Description |
|---|---|---|---|
| `version` | `1` | `1` | Policy schema version. |
| `data` | object | see below | Task type, column mapping, slice features, and loader limits. |
| `metric` | string | `"f1"` | `accuracy`, `f1`, `precision`, `recall`, `auc`, `rmse`, or `mae`. |
| `average` | string | `"binary"` | `binary` or `macro` (for `f1`, `precision`, `recall`). |
| `slicing` | object | see below | Depth, minimum support, numeric bins, category cap. |
| `statistics` | object | see below | FDR `alpha`, `bootstrap_resamples`, and `random_seed`. |
| `rules` | list | required (>=1) | Gate rules evaluated deterministically. |
| `on_insufficient_data` | string | `"warn"` | `"warn"` or `"fail"` when protected slices lack support or evidence is inconclusive. |

## `data` Section

- `task`: `binary_classification` | `multiclass_classification` | `regression`
- `positive_label`: `1` (or string/bool for binary metrics)
- `columns`: maps logical roles (`id`, `label`, `baseline_pred`, `candidate_pred`, `baseline_score`, `candidate_score`, `baseline_latency_ms`, `candidate_latency_ms`, `timestamp`) to dataset column names. Set `label: null` for disagreement-only mode.
- `slice_features`: `"auto"` or explicit list of column names.
- `exclude_features`: list of columns to ignore during slicing (e.g. `[txn_id]`).
- `min_rows`: `500` minimum rows required by loader.
- `strict`: `false` (`true` turns duplicate `id` warnings into errors).

## `slicing` & `statistics`

- `slicing.max_depth`: `1` or `2` (default `2`).
- `slicing.min_slice_support`: minimum row count per slice (default `200`).
- `slicing.numeric_bins`: quantile bins for numeric columns (default `5`).
- `slicing.max_categories`: top categories kept before grouping rarer values into `__other__` (default `20`).
- `slicing.max_depth2_pairs`: cap on evaluated depth-2 pairs (default `5000`).
- `statistics.alpha`: Benjamini-Hochberg FDR level (default `0.05`).
- `statistics.bootstrap_resamples`: paired bootstrap iterations (default `2000`; `1000` default in browser).
- `statistics.random_seed`: deterministic RNG seed (default `1234`).

## Rule Types

| `type` | Parameters | Passes When |
|---|---|---|
| `overall_delta` | `min_delta` | Overall normalized delta >= `min_delta` |
| `slice_delta` | `max_regression`, `protected_slices[]` | No non-exploratory slice has `delta <= -limit` with `p_adjusted < alpha` and `n >= min_slice_support` |
| `latency_p95` | `max_ms` | Candidate p95 latency <= `max_ms` |
| `latency_p95_ratio` | `max_ratio` | Candidate p95 / Baseline p95 <= `max_ratio` |
| `disagreement_rate` | `max_rate` | Share of rows where models disagree <= `max_rate` |
| `calibration_delta` | `max_ece_increase` | Reserved for v0.3 calibration checks |

`protected_slices` entries accept `where` (restricted syntax `col op literal` with `AND`/`OR`, `== != < <= > >= in`) and a stricter `max_regression`.

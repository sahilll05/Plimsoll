# Known Limitations

ReleaseGate is designed to catch statistically meaningful subgroup regressions, not to replace end-to-end validation or fairness audits. Keep these limitations in mind when interpreting reports:

1. **Depth <= 2 Search Space:** Automatic slicing checks single features and pairwise feature conjunctions (`max_depth: 2`) meeting `min_slice_support`. Regressions hidden inside depth >= 3 interactions or below `min_slice_support` are not covered unless declared via `protected_slices`.
2. **Simpson's Paradox:** A depth-2 child slice can regress while its depth-1 parent improves (or vice versa). ReleaseGate reports both and records parent IDs so reviewers can inspect drilldowns.
3. **Row Independence (IID) Assumption:** Exact McNemar and row-level paired bootstrap treat rows as independent. Autocorrelated time series or repeated user sessions can underestimate standard errors and narrow confidence intervals.
4. **Bootstrap p-value Approximation:** Non-accuracy metrics use `(1 + #{delta* >= 0}) / (B + 1)` as an approximate one-sided bootstrap p-value, whose minimum resolution is `1 / (B + 1)`. For accuracy, exact McNemar is used for p-values and bootstrap is used for the 95% CI.
5. **No-Label Mode Ceiling:** Without ground-truth `label`, ReleaseGate measures prediction disagreement rather than correctness. Disagreement cannot prove which model is better, so verdicts never exceed `WARN`.
6. **Latency Comparability:** Latency p95 checks assume baseline and candidate latencies were measured under comparable load, hardware, and batching conditions.
7. **Not Distribution-Shift Monitoring:** Paired evaluation reflects the supplied log only and does not guarantee future performance under covariate or concept drift.
8. **Browser Resource Limits:** The browser app enforces a 2,000,000-cell / 100 MB guard to keep tabs responsive. Use the CLI (`releasegate check`) for large evaluation logs or Parquet files.

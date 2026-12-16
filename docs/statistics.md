# Statistical Methodology

This document describes the statistical tests, confidence intervals, multiple-comparison control, and assumptions implemented in `src/releasegate/core/stats.py`.

## 1. Paired Comparison Framework

Both models (`baseline` and `candidate`) are evaluated on the **exact same rows** within the dataset and within every slice. Because predictions are paired per row, variance caused by row-to-row difficulty cancels out, giving much higher statistical power than unpaired two-sample tests.

Every metric delta is direction-normalized (`core/metrics.py`):

$$
\Delta = \begin{cases}
m(\text{candidate}) - m(\text{baseline}) & \text{if higher is better (accuracy, precision, recall, f1, auc)} \\
m(\text{baseline}) - m(\text{candidate}) & \text{if lower is better (rmse, mae)}
\end{cases}
$$

Thus **$\Delta < 0$ always indicates a candidate regression**.

## 2. Exact One-Sided McNemar Test (Accuracy)

For accuracy within a slice of $n$ rows, define the discordant counts:
- $b$: rows where **baseline is correct** and **candidate is wrong** (regressions).
- $c$: rows where **baseline is wrong** and **candidate is correct** (improvements).

Under the null hypothesis $H_0$ that the candidate is no worse than the baseline ($P(\text{reg}) \le P(\text{imp})$), conditional on $b + c$ discordant pairs, $b \sim \text{Binomial}(b + c, 0.5)$.

We compute the exact one-sided p-value:

$$
p = P(X \ge b \mid X \sim \text{Binomial}(b + c, 0.5)) = \texttt{scipy.stats.binomtest}(b, b + c, 0.5, \text{alternative="greater"})
$$

- **Edge case ($b + c = 0$):** Both models agree on correctness for every row in the slice; $p = 1.0$ and the slice is flagged as agreeing everywhere.
- **Assumptions:** Rows within the slice are independent Bernoulli trials conditional on the pairing.

## 3. Paired Bootstrap (Non-Accuracy Metrics & CIs)

For precision, recall, F1, AUC, RMSE, MAE, and for confidence intervals on accuracy:
1. Draw $B = \texttt{bootstrap\_resamples}$ (default 2,000) paired index resamples of size $n$ with replacement from the slice.
2. Compute the direction-normalized $\Delta^*_r$ on each resample $r \in \{1, \dots, B\}$.
3. **95% Percentile Confidence Interval:** $[\text{percentile}_{2.5}(\Delta^*), \text{percentile}_{97.5}(\Delta^*)]$.
4. **One-Sided Bootstrap p-value for Regression (Approximation):**
   $$p = \frac{1 + \#\{\Delta^*_r \ge 0\}}{B + 1}$$
   This measures the share of bootstrap resamples that do *not* show a regression (with $+1$ Laplace smoothing so $p > 0$). It is documented as an approximation; for accuracy, the exact McNemar p-value is used for hypothesis testing while bootstrap provides the CI.
5. **Deterministic Per-Slice Seeding:** Each slice derives its RNG seed via `seed + stable_hash(slice_id)` (CRC32 over UTF-8 `slice_id`), making results invariant to slice ordering and reproducible across runs.
6. **Edge cases:** If a resample fails for AUC because a bootstrap draw happens to contain only one class, that resample is skipped (and if no valid resamples remain, the slice is marked as having insufficient evidence).

## 4. Multiple-Comparison Control (Benjamini–Hochberg FDR)

Testing hundreds of slices simultaneously inflates the false-positive rate if unadjusted p-values are compared to $\alpha$. ReleaseGate controls the **False Discovery Rate (FDR)** across the family of all $m$ tested slices (depth 1 + depth 2 after support filtering, plus protected slices):

1. Sort raw p-values ascending: $p_{(1)} \le p_{(2)} \le \dots \le p_{(m)}$.
2. Compute adjusted p-values (step-up monotonicity enforcement):
   $$p^{\text{adj}}_{(i)} = \min\left(1,\; \min_{j \ge i} \frac{m \cdot p_{(j)}}{j}\right)$$
3. Restore original slice order. A slice is statistically significant if $p^{\text{adj}} < \alpha$ (default $\alpha = 0.05$).

**Note on exploratory tree slices:** If `discover_with_tree: true` is enabled later, those data-dependent slices are excluded from the gating FDR family unless evaluated on a held-out split.

## 5. Wilson Score Interval & Disagreement Analysis (No-Label Mode)

When ground-truth `label` is absent, ReleaseGate computes the disagreement rate $\hat{p} = k / n$ where $k = \#\{\text{baseline\_pred} \ne \text{candidate\_pred}\}$. The Wilson 95% confidence interval is:

$$
\frac{\hat{p} + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \quad z = 1.96
$$

## 6. Latency p95 & Ratio

Per-model p95 latency uses `numpy.percentile(..., 95, method="higher")` so results match discrete order statistics. Paired bootstrap over rows estimates 95% CIs for baseline p95, candidate p95, and the ratio $\text{p95}_{\text{cand}} / \text{p95}_{\text{base}}$.

## 7. Key Assumptions and Caveats

- **Row independence (IID):** Both McNemar and row-level bootstrap assume rows are independent. Temporal autocorrelation or repeated-user logs violate this assumption and narrow CIs artificially.
- **Bootstrap p-value resolution:** Minimum achievable bootstrap p-value is $1 / (B + 1)$. With many tested slices $m$, $B$ should be large enough that $1/(B+1) < \alpha / m$ when strong signals exist.
- **Simpson's paradox:** A child slice can regress while its parent slice improves (or vice versa). ReleaseGate tests both depth-1 and depth-2 slices and records parent-child links.

## References

- McNemar, Q. (1947). *Note on the sampling error of the difference between correlated proportions or percentages*. Psychometrika.
- Benjamini, Y., & Hochberg, Y. (1995). *Controlling the false discovery rate: a practical and powerful approach to multiple testing*. JRSS-B.
- Wilson, E. B. (1927). *Probable inference, the law of succession, and statistical inference*. JASA.
- Efron, B., & Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall.

# S3 memo: characterizing the sample strategy's allocations

Task S3, written by the researcher on 2026-12-13. This memo is descriptive only and does not change S1, S2 or any approved portfolio (SPEC "S3: characterize the sample strategy's allocations", S3-a to S3-e).

Inputs: `project/SPEC.md` (S3-a to S3-e, plus the decision row "Sample allocation date, return interval, and missing-value convention"), `project/results/S1/NOTES.md` (date mapping, blank = flat, anomalies), `project/project.pdf` p. 4 (the sample is described as an "interesting" absolute-return strategy in f30 and SPY), and `project/project.data.xlsx` (read only). From the workbook I used sheet `project.sampleStrategy` columns `Date`, `SPY`, `SPY_ret`, `f30w_ret`, `SPY_alloc` and `f30_alloc`, plus the note in cell J254. From sheet `project.data` I used `Date`, `SPY`, `VIX`, `VVIX`, `f30`, `f60`, `f30w_ret` and, for one exploratory check, `F1`, `F2` and `F1x`.

> **Compliance statement.** No workbook row dated on or after 2019-01-01 was stored or used. The readers stop iterating at the first such date (dates are asserted to be ascending). The scripts assert `max(Date) < 2019-01-01` and log the last date loaded, 2018-12-31. The last allocation date used is 2018-12-14, so every return at t+1 to t+10 falls on or before 2018-12-31. I computed no P&L, Sharpe ratio or drawdown for any rule derived from these fits. The only return-based statistics are rank correlations, hit rates and AUCs between the sample's own allocations and returns, which is what S3-c and S3-e require. S1's NOTES.md, which I read as instructed, reports full-sample figures. None of them entered this analysis.

---

## 1. Rows, timing and feature definitions

**Timing (verified S1/S2).** The allocation on row t is set at the close of t and earns row t+1's close-to-close return: `port_ret[t+1] = SPY_alloc[t]·SPY_ret[t+1] + f30_alloc[t]·f30w_ret[t+1]`. Cell J254 reads: "allocations get applied at the end of the day and are held through the end of the next day". A blank allocation means flat.

**Rows (S3-a).**

| Item | Value |
| --- | --- |
| Rows loaded | 3,021 workbook rows, 2007-01-03 to 2018-12-31. 2007 is used only to warm up the features. |
| First allocation | 2008-01-03. Rows before it carry no allocation and are excluded. They are not counted as blanks. |
| Last allocation date t used | 2018-12-14. The last 10 pre-2019 rows are dropped so that t+10 ≤ 2018-12-31. |
| Design window | t from 2008-01-03 to 2016-12-30: 2,266 rows, 1,578 of them held. The fit set also purges the last 10 design rows (2,256 / 1,568), because their t+1..t+10 returns fall in 2017. |
| Validation window | t from 2017-01-03 to 2018-12-14: 493 rows, 389 held. |
| Missing feature values | None in the modelled rows. The one pre-2019 `f30w_ret` 'NA' (2007-01-03) lies outside them. |

**Ex-ante features, all observed at close t (S3-b).** These were fixed before any fit.

| Feature | Formula | Timestamp |
| --- | --- | --- |
| Curve slope | `f60_t / f30_t − 1` | close t |
| Basis | `f30_t − VIX_t` (vol points) | close t |
| VIX level | `VIX_t` | close t |
| VVIX level | `VVIX_t` | close t |
| SPY trend, long | `trend200_t = SPY_t / mean(SPY_{t−199..t}) − 1` | closes t−199..t |
| SPY trend, medium | `mom63_t = SPY_t / SPY_{t−63} − 1` | closes t−63..t |

**Ex-post features (S3-c).** `SPY_ret` and `f30w_ret` at rows t+1..t+5, which gives 10 features. Row t+k's return runs from close t+k−1 to close t+k.

**Placebos and diagnostics.** None of these is a strategy input.

| Set | Content | Purpose |
| --- | --- | --- |
| Placebo, past | `SPY_ret`, `f30w_ret` at rows t−4..t. These are known at close t. | Calibrates how much a return window next to t explains for a legitimate rule. |
| Placebo, far future | The same returns at t+6..t+10 | Future returns with no mechanical link to the position |
| ex-post t+1 only and t+2..t+5 | Splits of the ex-post set | Isolates the mechanical t+1 link |
| \|ex-post\|, \|past\|, \|far future\| | Absolute values of the same windows | Separates volatility-regime persistence from directional information |
| Ex-ante at t−1, ex-ante at t+1 (lead) | The six ex-ante features shifted by one row | Off-by-one test: a one-day look-ahead would make the t+1 version fit best |

---

## 2. Description of the allocations (rows ≤ 2018-12-14)

| Statistic | Design | Validation | Both |
| --- | --- | --- | --- |
| Share of blank (flat) rows | 0.30362 | 0.21095 | 0.28706 |
| `SPY_alloc` held: min / 5% / median / 95% / max | −2.11721 / −1.48627 / −0.58732 / 0.56353 / 2.60205 | −2.07727 / −1.63851 / −0.64129 / 0.48507 / 1.40343 | −2.11721 / −1.53879 / −0.59195 / 0.54657 / 2.60205 |
| `f30_alloc` held: min / 5% / median / 95% / max | −0.53908 / −0.37672 / −0.19739 / 0.21110 / 0.79903 | −0.46162 / −0.40551 / −0.22822 / 0.18521 / 0.54380 | −0.53908 / −0.38480 / −0.20422 / 0.20868 / 0.79903 |
| Share of held rows long (`SPY_alloc` > 0) | 0.16223 | 0.18766 | 0.16726 |
| Both legs with the same sign | 1.00000 | 0.99743 (1 exception, 2017-03-09) | 0.99949 |
| corr(`SPY_alloc`, `f30_alloc`) | 0.89057 | 0.88415 | 0.88820 |
| Ratio `f30_alloc/SPY_alloc`: 5% / median / 95% | 0.2222 / 0.3168 / 0.7588 | 0.2222 / 0.2839 / 0.8280 | 0.2222 / 0.3090 / 0.7780. The ratio is exactly 2/9 on 22.6% of held rows, which looks like a floor. |
| Consecutive held pairs where the allocation changed | 1.00000 (both legs) | 1.00000 | 1.00000 |
| Lag-1 autocorrelation on consecutive held pairs, SPY / f30 | 0.90915 / 0.92858 | 0.92178 / 0.92215 | 0.91241 / 0.92752 |
| Sign flips per consecutive held pair | 0.00429 | 0.01140 | 0.00571 |
| Median \|Δ`SPY_alloc`\| per day | 0.11862 | 0.14382 | 0.12171 |
| P(blank \| previous row held), P(blank \| previous row blank) | 0.11351, 0.73983 | 0.09536, 0.64423 | 0.10987, 0.72727 |
| Held spell length: mean / median / max (rows) | 8.77 / 6 / 65 | 10.24 / 4 / 65 | 9.06 / 6 / 65 |
| Blank spell length: mean / median / max (rows) | 3.84 / 2 / 45 | 2.81 / 2 / 15 | 3.67 / 2 / 45 |

Share of blank rows by year: 2008 0.345, 2009 0.310, 2010 0.254, 2011 0.444, 2012 0.404, 2013 0.365, 2014 0.206, 2015 0.198, 2016 0.206, 2017 0.167, 2018 0.256 (2018 runs to 12-14). By weekday the share ranges from 0.256 to 0.318, with no calendar pattern. The share of blank rows does not vary in any systematic way with days to F1 expiry (`F1x`): it lies between 0.25 and 0.38 across the buckets.

**Structure.** The workbook gives no rule; these patterns were found while exploring.

- **Sign.** On every held row in both windows, `sign(f30_alloc_t) = −sign(f30_t − VIX_t)` (1,578/1,578 and 389/389). The SPY leg has the same sign except on 2017-03-09. When the futures trade above spot the sample is short f30 and short SPY. When they trade below spot it is long both. For comparison, the curve slope `f60/f30` matches the sign on only about 95.5% of held rows.
- **Magnitude.** The Spearman correlation between \|`f30_alloc_t`\| and \|`f30_t − VIX_t`\| / `VIX_t` is 0.983 in design and 0.988 in validation. `f30_alloc·VIX/basis` has a mean of −0.114 and a standard deviation of 0.036.
- **Blanks.** Blanks cluster where the relative basis \|basis\|/VIX is small. By decile of that ratio, the share of blank rows is 0.754, 0.620 and 0.449 in the bottom three deciles (ratio < 0.062) and 0.10–0.20 above them (AUC 0.73). Blanks also follow large same-day moves in f30: AUC(held, −\|`f30w_ret_t`\|) is 0.61–0.66. About 15% of rows with a relative basis above 0.062 are still blank, and these features do not explain them.
- **Example, 2018-02-02.** The sample was flat from 2018-01-29 to 02-01, when the basis was between −0.77 and +0.03. At the close of 2018-02-02, spot VIX had jumped to 17.31 and f30 stood at 15.29, a basis of −2.02. The sign rule turned the book long (`SPY_alloc` 0.414, `f30_alloc` 0.201), and that position earned the +99.6% `f30w_ret` on 2018-02-05. Everything that triggered the position was observable at the close of 2018-02-02.

---

## 3. Fit results (S3-b to S3-d)

**Method.** Each target and each feature set is fitted with two model classes: OLS or logistic regression (C = 10⁴, close to unpenalized), and a shallow tree (depth 3, at least 50 rows per leaf). Features are clipped at the training set's 1st and 99th percentiles and then standardized on the training set, so the +99.6% `f30w_ret` on 2018-02-05 cannot dominate a fit.

- **Design TS-CV.** An expanding-window `TimeSeriesSplit` with 5 folds and a 10-row gap, within design only.
- **Validation.** Fit on design (purged), then evaluate on 2017–2018.

**Metrics.** For continuous targets, the out-of-sample R² is computed against the training mean, as in Campbell–Thompson: 1 − SSE / Σ(y − ȳ_train)². For class targets the metric is AUC, and validation accuracy is reported against the majority-class baseline.

**Targets.** `held` (1) vs blank (0). `SPY_alloc` and `f30_alloc` on held rows. `SPY_alloc` with blank = 0 on all rows. The signs of `SPY_alloc` and `f30_alloc` on held rows.

### 3.1 Compact table: design TS-CV mean → validation OOS, as linear / tree

| Target (metric) | Ex-ante (t) | Ex-post t+1..t+5 | Combined | Past t−4..t (placebo) | Future t+6..t+10 (placebo) | Ex-post t+1 only |
| --- | --- | --- | --- | --- | --- | --- |
| held vs blank (AUC) | 0.528 / 0.689 → **0.506 / 0.766** | 0.541 / 0.494 → 0.439 / 0.546 | 0.544 / 0.686 → 0.439 / 0.766 | 0.563 / 0.595 → 0.617 / 0.636 | 0.539 / 0.511 → 0.532 / 0.528 | 0.523 / 0.509 → 0.481 / 0.529 |
| `SPY_alloc`, held (R²) | 0.532 / 0.652 → **0.631 / 0.721** | 0.014 / 0.175 → −0.025 / 0.192 | 0.530 / 0.652 → 0.632 / 0.721 | 0.282 / 0.269 → 0.320 / 0.356 | −0.019 / 0.111 → 0.003 / 0.060 | 0.005 / 0.136 → −0.007 / 0.178 |
| `f30_alloc`, held (R²) | 0.797 / 0.793 → **0.846 / 0.902** | −0.089 / 0.218 → −0.047 / 0.186 | 0.793 / 0.793 → 0.843 / 0.902 | 0.307 / 0.329 → 0.393 / 0.464 | −0.115 / 0.144 → 0.008 / 0.088 | −0.036 / 0.171 → −0.011 / 0.160 |
| `SPY_alloc`, blank = 0 (R²) | 0.361 / 0.454 → **0.461 / 0.591** | 0.024 / 0.138 → −0.024 / 0.159 | 0.355 / 0.454 → 0.457 / 0.591 | 0.081 / 0.175 → 0.131 / 0.230 | −0.005 / 0.098 → −0.004 / 0.055 | 0.008 / 0.108 → −0.007 / 0.138 |
| sign `SPY_alloc` (AUC) | 1.000 / 1.000 → **0.994 / 0.993** | 0.525 / 0.665 → 0.493 / 0.603 | 0.998 / 1.000 → 0.994 / 0.993 | 0.882 / 0.757 → 0.777 / 0.726 | 0.464 / 0.584 → 0.519 / 0.526 | 0.533 / 0.643 → 0.518 / 0.639 |
| sign `f30_alloc` (AUC) | 1.000 / 1.000 → **1.000 / 1.000** | 0.525 / 0.665 → 0.498 / 0.604 | 0.998 / 1.000 → 1.000 / 1.000 | 0.882 / 0.757 → 0.783 / 0.729 | 0.464 / 0.584 → 0.516 / 0.527 | 0.533 / 0.643 → 0.520 / 0.641 |

Validation accuracy for the held-vs-blank target: ex-ante tree 0.789, against a majority-class baseline of 0.789. The ex-ante model ranks rows well (AUC 0.77), but at a 0.5 threshold it does not beat always predicting "held". For the signs, ex-ante accuracy is 0.997–1.000 against a baseline of 0.812–0.815.

### 3.2 Volatility-regime check (validation OOS, linear / tree)

| Target | \|ex-post\| t+1..t+5 | \|past\| t−4..t | \|future\| t+6..t+10 | Ex-ante + \|t+1..t+5\| vs ex-ante alone |
| --- | --- | --- | --- | --- |
| held vs blank (AUC) | 0.631 / 0.624 | 0.713 / 0.634 | 0.539 / 0.512 | 0.637 / 0.766 vs 0.506 / 0.766 |
| `SPY_alloc`, held (R²) | 0.310 / 0.291 | 0.384 / 0.351 | 0.229 / 0.135 | 0.628 / 0.721 vs 0.631 / 0.721 |
| `f30_alloc`, held (R²) | 0.399 / 0.252 | 0.540 / 0.438 | 0.289 / 0.021 | 0.861 / 0.902 vs 0.846 / 0.902 |
| sign `f30_alloc` (AUC) | 0.961 / 0.728 | 0.971 / 0.750 | 0.910 / 0.538 | 1.000 / 1.000 vs 1.000 / 1.000 |

Absolute future returns carry information because volatility persists. The long-both regime (f30 < VIX) is a high-volatility regime. The fits form a symmetric decay: \|past\| > \|t+1..t+5\| > \|t+6..t+10\|. Added to the ex-ante features, \|t+1..t+5\| adds at most 0.015 R² out of sample. For held vs blank, the linear gain (0.506 → 0.637) only stands in for the nonlinearity in \|basis\| that the tree already captures. The tree is unchanged at 0.766.

The full tables (design in-sample, CV mean, CV minimum and validation for all 13 feature sets × 6 targets × 2 models) are in the Appendix.

### 3.3 Timing alignment and correlation profile

**Off-by-one test.** These are held rows. The rank-correlation column measures \|`f30_alloc_t`\| against \|basis/VIX\| at t+j.

| j (feature at t+j) | Sign match with −sign(basis), design / validation | Rank correlation, design / validation |
| --- | --- | --- |
| −2 | 0.9689 / 0.9537 | 0.6405 / 0.6061 |
| −1 | 0.9873 / 0.9820 | 0.7682 / 0.7737 |
| **0** | **1.0000 / 1.0000** | **0.9828 / 0.9876** |
| +1 | 0.9563 / 0.9589 | 0.7849 / 0.7666 |
| +2 | 0.9309 / 0.9383 | 0.6743 / 0.6226 |

The fit peaks sharply at the decision time t. The ex-ante set fits worse at t+1 than at t in every target (§3.1 Appendix, for example `f30_alloc` validation 0.732 / 0.744 at t+1 against 0.846 / 0.902 at t).

**Correlation profile, held rows, both windows.**

| k | Spearman ρ(`f30_alloc_t`, `f30w_ret_{t+k}`) | ρ(`SPY_alloc_t`, `SPY_ret_{t+k}`) | Hit rate, sign(`f30_alloc`) = sign(`f30w_ret_{t+k}`) |
| --- | --- | --- | --- |
| −1 / 0 | 0.203 / 0.233 | −0.142 / −0.171 | 0.592 / 0.570 |
| **+1** | **0.009** | **0.040** | **0.575** |
| +2..+5 | −0.002 to 0.006 | 0.016 to 0.035 | 0.567–0.579 |
| +6..+10 | 0.020 to 0.029 | 0.015 to 0.032 | 0.551–0.563 |

The hit rate exceeds 0.5 mainly because f30 falls on most days and the sample is mostly short. The rate drifts down slowly from the past to the far future, with no spike at t+1. In validation, ρ at k = +1 is 0.006 for f30 and −0.001 for SPY.

**Blank-day check in the trade region** (\|basis\|/VIX > 0.062: 1,932 rows, 15.0% blank). AUC(held, would-be-direction `f30w_ret_{t+k}`) is 0.267 at k = 0, 0.541 at +1, 0.547 at +2, 0.545 at +3, 0.520–0.526 at +4 and +5, and 0.460–0.497 at +6..+10. AUC(held, −\|`f30w_ret_{t+k}`\|) is 0.628 at k = 0 and 0.476 at +1. Here the would-be direction is −sign(basis_t).

Blank days follow a large day-t move in the would-be direction. The next 1–3 days are then slightly less favourable to the would-be position. The naive standard error of the AUC is about 0.018 under independence. Blank spells understate that error, because blanks are serially dependent.

---

## 4. Look-ahead verdict (S3-e)

**Verdict: no evidence of look-ahead in the sample allocations. The evidence against it is strong for the held positions (sign and size). For the blank class the evidence is moderate: there is no detectable look-ahead, but only part of the class is explained.**

| Test | Result | Reading |
| --- | --- | --- |
| Ex-post (t+1..t+5) against ex-ante (S3-e criterion) | Ex-ante beats ex-post on every target, in both windows and both model classes. Validation R² for `f30_alloc` is 0.846 / 0.902 against −0.047 / 0.186. Sign AUC is 1.000 against 0.50 / 0.60. Held AUC is 0.766 against 0.546 (tree). | The ex-post fit does not exceed the ex-ante fit. |
| Increment from adding t+1..t+5 to ex-ante | Signed: none. Validation R² changes by −0.004 to +0.001, sign AUC is unchanged, and the held AUC is unchanged for the tree and falls for logistic (0.506 to 0.439). Absolute: at most +0.015 R² out of sample. | The future returns add no information beyond close-t signals. |
| Mechanical t+1 link (t+1 only against t+2..t+5 and t+6..t+10) | Comparable fits. Linear R² is about 0 in all three. The tree fits come from volatility regimes and decay symmetrically with \|past\| returns. | There is no t+1-specific information, which a strategy built on t+1 returns would show. |
| Off-by-one | The sign rule and the magnitude correlation peak exactly at t and are lower at both t−1 and t+1. | The allocation uses close-t data, not close-t+1 data. |
| Placebos | Past t−4..t, which is legitimately known, fits better than t+1..t+5. The far future t+6..t+10 fits about as well as t+1..t+5, or worse. | The ex-post fit is in line with what persistence produces with no look-ahead. |
| Blank days | Ex-ante explains them only partly (tree AUC 0.77; 15% of trade-region rows are blank without explanation). There is a weak tilt of 0.54 AUC over t+1..t+3, about 2 naive standard errors, which is not concentrated at t+1 and is consistent with reversal after a large day-t move. | This is not look-ahead evidence. It is the one place a small, targeted look-ahead could hide undetected (see caveats). |

**Interpretation.** The held allocations are a near-deterministic, monotone function of the close-t futures-to-spot basis. The rule is roughly short f30 and short SPY with size ∝ (f30 − VIX)/VIX in contango, and long both in backwardation, with a dead band near zero basis. This is ordinary VIX-futures carry with an SPY hedge, observable at decision time. The sample's returns therefore need no look-ahead to explain them, though this memo does not judge whether they are good.

---

## 5. Caveats

1. **Associational evidence.** These fits can show that future returns carry no detectable information beyond close-t signals. They cannot prove that whoever built the sample never used future data. A look-ahead confined to a few days (for example, blanks on a handful of spike days) would barely move a pooled AUC. The trade-region blank check is the most sensitive test here, and it shows only a weak, diffuse tilt.
2. **Mechanical overlap.** The allocation at t earns the row t+1 return, so any real skill or any look-ahead would both appear at k = +1. The tests are therefore relative: t+1 against t+2..t+5, t+6..t+10 and t−4..t, and ex-post against ex-ante. They are not absolute.
3. **Serial dependence.** Allocations are persistent (AR(1) ≈ 0.91–0.93) and blank spells cluster. The naive standard errors of AUC and correlations are understated, and the CV and validation metrics carry no formal standard errors. The 10-row purge and gap only reduce leakage from overlapping windows.
4. **Exploratory structure.** The S3-b features and the model classes were fixed first. The sign, magnitude and dead-band description in §2, and the \|basis\|/VIX, trade-region and timing-alignment checks, were added after seeing that the tree split on `basis`. They describe the sample and are not used to select or tune any strategy.
5. **The validation window is short.** It has 389 held rows and 104 blanks. Several validation metrics are higher than the design CV means. The design CV folds include the 2008–2012 period, when blanks were more frequent and the regimes harder to fit, but I did not test that as the cause.
6. **Data treatment.** `f30w_ret` is used as published, including the exact-zero days in S1 `anomalies.csv`. For the models, features are clipped at the training percentiles. The rank statistics are unaffected by the clipping.
7. **The scope ends at 2018.** Nothing here speaks to the allocations from 2019 to 2024 (S3-a).

---

## 6. Unresolved items for the coordinator

- **What drives the remaining blanks?** Ex-ante features explain only part of them: \|basis\|/VIX below about 0.06, and large same-day f30 moves. The blank share also tracks the relative basis at t−1 as strongly as at t (AUC 0.736 against 0.730), which hints at hysteresis or a confirmation rule. A tighter reverse-engineering is possible, but it is not needed for the S3 verdict.
- **The SPY-leg ratio floor of 2/9.** It looks like a hedge-ratio floor or cap in the sample's construction. It is descriptive only.
- **Overlap with the approved strategy.** The sample is essentially a basis-sign carry trade. E3 already compares P0–P2 against it. This memo does not propose a change to any approved rule.

---

## 7. Reproduction

- **Interpreter:** `$HOME/.venvs/sys-inv/bin/python`. The logged `sys.executable` was `/Users/lysanzh/.venvs/sys-inv/bin/python`, running pandas 3.0.6, numpy 2.5.4, scikit-learn 1.9.1 and scipy. **No packages were installed.**
- **Input:** `project/project.data.xlsx`, SHA-256 `0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e`, verified at run time and logged.
- **Scratch directory (outside the repository; it may be cleared on reboot):** `/private/tmp/claude-501/s/275076730498/scratchpad/S3.tms2zl/`.
- **Scripts:**

  | Script | What it does | SHA-256 |
  | --- | --- | --- |
  | `s3_analysis.py` | Descriptives, correlation profile, all fits | `6bed1670114375096c9c7ed45bfa271b7623b84bc98a80e6f7d0b99a04012b4c` |
  | `explore.py` | Sign, magnitude and blank structure | `a8732b0cbd4b24ceb82799b1f94192984958435da0ef1790c31d040f5d00585c` |
  | `blankcheck.py` | Trade-region blank check | `2e4c39663bb34bceecebd93ff6ad5705f35d526b1ecf90f2256cafccdbfa6020` |
  | `timing.py` | Off-by-one alignment | `9e70d7361ecdba4170b724ea0bea4cdf04611cb8fbc19cf5599d91c3683f8ec7` |
  | `mktable.py` | Builds the Appendix tables from `out/fit_table.csv` | `001aae616f2ae04b172734790f7f54f478323b471e6eef2344a1604d577b094f` |

- **Outputs:** `out/descriptive.json`, `out/xcorr_profile.csv`, `out/fit_table.csv`, `out/linear_coefs.csv`, and the logs `run_log.txt`, `explore_log.txt`, `blankcheck_log.txt` and `timing_log.txt`.
- **Run:** `cd <scratch>; $HOME/.venvs/sys-inv/bin/python s3_analysis.py <repo>/project/project.data.xlsx out`. Every other script takes the workbook path as its only argument. Random state is 0, and the run is deterministic and takes about 8 s.

---

## Appendix: full fit tables

All values are shown as linear / tree. "Design IS" is the in-sample fit on the purged design set. "TS-CV" is the 5-fold expanding fit within design, with a 10-row gap. "Validation OOS" means fit on design, evaluated on 2017-01-03 to 2018-12-14.

**held (1) vs blank (0)** (AUC; n design fit 2256, n validation 493)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) | Val acc (lin / tree; base) |
| --- | --- | --- | --- | --- | --- |
| ex-ante (t) | 0.590 / 0.777 | 0.528 / 0.689 | 0.456 / 0.604 | 0.506 / 0.766 | 0.789 / 0.789; 0.789 |
| ex-post t+1..t+5 | 0.583 / 0.568 | 0.541 / 0.494 | 0.445 / 0.430 | 0.439 / 0.546 | 0.789 / 0.781; 0.789 |
| ex-post t+1 only | 0.540 / 0.564 | 0.523 / 0.509 | 0.435 / 0.475 | 0.481 / 0.529 | 0.789 / 0.775; 0.789 |
| ex-post t+2..t+5 | 0.561 / 0.542 | 0.525 / 0.503 | 0.475 / 0.450 | 0.419 / 0.517 | 0.789 / 0.781; 0.789 |
| combined ex-ante + t+1..t+5 | 0.609 / 0.777 | 0.544 / 0.686 | 0.460 / 0.604 | 0.439 / 0.766 | 0.789 / 0.789; 0.789 |
| placebo past t-4..t | 0.603 / 0.652 | 0.563 / 0.595 | 0.458 / 0.496 | 0.617 / 0.636 | 0.789 / 0.787; 0.789 |
| placebo future t+6..t+10 | 0.545 / 0.554 | 0.539 / 0.511 | 0.484 / 0.452 | 0.532 / 0.528 | 0.789 / 0.789; 0.789 |
| \|ex-post\| t+1..t+5 | 0.560 / 0.586 | 0.529 / 0.514 | 0.428 / 0.448 | 0.631 / 0.624 | 0.791 / 0.783; 0.789 |
| combined ex-ante + \|t+1..t+5\| | 0.641 / 0.777 | 0.575 / 0.689 | 0.464 / 0.604 | 0.637 / 0.766 | 0.791 / 0.789; 0.789 |
| \|placebo past\| t-4..t | 0.649 / 0.659 | 0.609 / 0.607 | 0.330 / 0.556 | 0.713 / 0.634 | 0.781 / 0.751; 0.789 |
| \|placebo future\| t+6..t+10 | 0.537 / 0.550 | 0.524 / 0.492 | 0.457 / 0.437 | 0.539 / 0.512 | 0.789 / 0.789; 0.789 |
| ex-ante at t-1 | 0.593 / 0.774 | 0.556 / 0.680 | 0.442 / 0.608 | 0.553 / 0.725 | 0.789 / 0.767; 0.789 |
| ex-ante at t+1 (lead) | 0.582 / 0.706 | 0.550 / 0.593 | 0.452 / 0.497 | 0.559 / 0.664 | 0.789 / 0.724; 0.789 |

**SPY_alloc (held rows)** (R2; n design fit 1568, n validation 389)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) |
| --- | --- | --- | --- | --- |
| ex-ante (t) | 0.669 / 0.776 | 0.532 / 0.652 | 0.319 / 0.498 | 0.631 / 0.721 |
| ex-post t+1..t+5 | 0.026 / 0.224 | 0.014 / 0.175 | -0.071 / 0.149 | -0.025 / 0.192 |
| ex-post t+1 only | 0.012 / 0.193 | 0.005 / 0.136 | -0.051 / 0.074 | -0.007 / 0.178 |
| ex-post t+2..t+5 | 0.017 / 0.206 | 0.011 / 0.163 | -0.076 / 0.149 | -0.021 / 0.138 |
| combined ex-ante + t+1..t+5 | 0.675 / 0.776 | 0.530 / 0.652 | 0.315 / 0.498 | 0.632 / 0.721 |
| placebo past t-4..t | 0.321 / 0.352 | 0.282 / 0.269 | 0.077 / 0.166 | 0.320 / 0.356 |
| placebo future t+6..t+10 | 0.019 / 0.167 | -0.019 / 0.111 | -0.218 / 0.054 | 0.003 / 0.060 |
| \|ex-post\| t+1..t+5 | 0.377 / 0.331 | 0.350 / 0.275 | 0.231 / 0.212 | 0.310 / 0.291 |
| combined ex-ante + \|t+1..t+5\| | 0.677 / 0.776 | 0.521 / 0.652 | 0.310 / 0.498 | 0.628 / 0.721 |
| \|placebo past\| t-4..t | 0.421 / 0.392 | 0.377 / 0.350 | 0.321 / 0.307 | 0.384 / 0.351 |
| \|placebo future\| t+6..t+10 | 0.286 / 0.227 | 0.290 / 0.216 | 0.101 / 0.075 | 0.229 / 0.135 |
| ex-ante at t-1 | 0.569 / 0.675 | 0.443 / 0.548 | 0.181 / 0.315 | 0.519 / 0.610 |
| ex-ante at t+1 (lead) | 0.596 / 0.688 | 0.479 / 0.582 | 0.262 / 0.386 | 0.539 / 0.643 |

**f30_alloc (held rows)** (R2; n design fit 1568, n validation 389)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) |
| --- | --- | --- | --- | --- |
| ex-ante (t) | 0.895 / 0.893 | 0.797 / 0.793 | 0.598 / 0.514 | 0.846 / 0.902 |
| ex-post t+1..t+5 | 0.054 / 0.281 | -0.089 / 0.218 | -0.299 / 0.189 | -0.047 / 0.186 |
| ex-post t+1 only | 0.020 / 0.236 | -0.036 / 0.171 | -0.157 / 0.018 | -0.011 / 0.160 |
| ex-post t+2..t+5 | 0.038 / 0.262 | -0.065 / 0.212 | -0.210 / 0.141 | -0.043 / 0.183 |
| combined ex-ante + t+1..t+5 | 0.896 / 0.893 | 0.793 / 0.793 | 0.598 / 0.514 | 0.843 / 0.902 |
| placebo past t-4..t | 0.373 / 0.414 | 0.307 / 0.329 | -0.002 / 0.138 | 0.393 / 0.464 |
| placebo future t+6..t+10 | 0.033 / 0.205 | -0.115 / 0.144 | -0.460 / 0.022 | 0.008 / 0.088 |
| \|ex-post\| t+1..t+5 | 0.515 / 0.381 | 0.453 / 0.299 | 0.227 / 0.187 | 0.399 / 0.252 |
| combined ex-ante + \|t+1..t+5\| | 0.901 / 0.893 | 0.800 / 0.793 | 0.627 / 0.514 | 0.861 / 0.902 |
| \|placebo past\| t-4..t | 0.581 / 0.473 | 0.521 / 0.379 | 0.332 / 0.269 | 0.540 / 0.438 |
| \|placebo future\| t+6..t+10 | 0.417 / 0.306 | 0.324 / 0.228 | 0.089 / 0.024 | 0.289 / 0.021 |
| ex-ante at t-1 | 0.772 / 0.792 | 0.659 / 0.687 | 0.345 / 0.451 | 0.715 / 0.759 |
| ex-ante at t+1 (lead) | 0.798 / 0.795 | 0.698 / 0.713 | 0.494 / 0.493 | 0.732 / 0.744 |

**SPY_alloc, blank=0 (all rows)** (R2; n design fit 2256, n validation 493)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) |
| --- | --- | --- | --- | --- |
| ex-ante (t) | 0.449 / 0.578 | 0.361 / 0.454 | 0.189 / 0.276 | 0.461 / 0.591 |
| ex-post t+1..t+5 | 0.027 / 0.153 | 0.024 / 0.138 | -0.050 / 0.074 | -0.024 / 0.159 |
| ex-post t+1 only | 0.012 / 0.129 | 0.008 / 0.108 | -0.005 / 0.066 | -0.007 / 0.138 |
| ex-post t+2..t+5 | 0.016 / 0.139 | 0.015 / 0.110 | -0.049 / 0.057 | -0.018 / 0.139 |
| combined ex-ante + t+1..t+5 | 0.452 / 0.578 | 0.355 / 0.454 | 0.200 / 0.276 | 0.457 / 0.591 |
| placebo past t-4..t | 0.116 / 0.217 | 0.081 / 0.175 | -0.054 / 0.120 | 0.131 / 0.230 |
| placebo future t+6..t+10 | 0.009 / 0.102 | -0.005 / 0.098 | -0.083 / 0.049 | -0.004 / 0.055 |
| \|ex-post\| t+1..t+5 | 0.246 / 0.214 | 0.227 / 0.181 | 0.047 / 0.086 | 0.270 / 0.233 |
| combined ex-ante + \|t+1..t+5\| | 0.461 / 0.578 | 0.362 / 0.454 | 0.200 / 0.276 | 0.476 / 0.591 |
| \|placebo past\| t-4..t | 0.318 / 0.273 | 0.283 / 0.232 | 0.172 / 0.131 | 0.349 / 0.295 |
| \|placebo future\| t+6..t+10 | 0.177 / 0.142 | 0.185 / 0.126 | 0.046 / 0.040 | 0.182 / 0.063 |
| ex-ante at t-1 | 0.396 / 0.507 | 0.331 / 0.390 | 0.180 / 0.192 | 0.407 / 0.516 |
| ex-ante at t+1 (lead) | 0.401 / 0.484 | 0.333 / 0.367 | 0.161 / 0.199 | 0.410 / 0.505 |

**sign SPY_alloc>0 (held rows)** (AUC; n design fit 1568, n validation 389)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) | Val acc (lin / tree; base) |
| --- | --- | --- | --- | --- | --- |
| ex-ante (t) | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 0.994 / 0.993 | 0.997 / 0.997; 0.812 |
| ex-post t+1..t+5 | 0.615 / 0.734 | 0.525 / 0.665 | 0.435 / 0.536 | 0.493 / 0.603 | 0.812 / 0.851; 0.812 |
| ex-post t+1 only | 0.585 / 0.727 | 0.533 / 0.643 | 0.475 / 0.549 | 0.518 / 0.639 | 0.812 / 0.843; 0.812 |
| ex-post t+2..t+5 | 0.599 / 0.729 | 0.508 / 0.676 | 0.427 / 0.536 | 0.486 / 0.616 | 0.812 / 0.841; 0.812 |
| combined ex-ante + t+1..t+5 | 1.000 / 1.000 | 0.998 / 1.000 | 0.991 / 1.000 | 0.994 / 0.993 | 0.995 / 0.997; 0.812 |
| placebo past t-4..t | 0.832 / 0.779 | 0.882 / 0.757 | 0.808 / 0.702 | 0.777 / 0.726 | 0.871 / 0.897; 0.812 |
| placebo future t+6..t+10 | 0.548 / 0.682 | 0.464 / 0.584 | 0.261 / 0.464 | 0.519 / 0.526 | 0.812 / 0.810; 0.812 |
| \|ex-post\| t+1..t+5 | 0.928 / 0.828 | 0.823 / 0.667 | 0.653 / 0.565 | 0.958 / 0.725 | 0.841 / 0.853; 0.812 |
| combined ex-ante + \|t+1..t+5\| | 1.000 / 1.000 | 0.996 / 1.000 | 0.982 / 1.000 | 0.994 / 0.993 | 0.992 / 0.997; 0.812 |
| \|placebo past\| t-4..t | 0.951 / 0.863 | 0.913 / 0.737 | 0.790 / 0.623 | 0.959 / 0.747 | 0.866 / 0.853; 0.812 |
| \|placebo future\| t+6..t+10 | 0.824 / 0.724 | 0.719 / 0.609 | 0.491 / 0.484 | 0.907 / 0.538 | 0.807 / 0.810; 0.812 |
| ex-ante at t-1 | 0.996 / 0.996 | 0.957 / 0.970 | 0.817 / 0.878 | 0.984 / 0.975 | 0.977 / 0.969; 0.812 |
| ex-ante at t+1 (lead) | 0.992 / 0.989 | 0.960 / 0.948 | 0.870 / 0.846 | 0.981 / 0.983 | 0.959 / 0.954; 0.812 |

**sign f30_alloc>0 (held rows)** (AUC; n design fit 1568, n validation 389)

| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree) | Val acc (lin / tree; base) |
| --- | --- | --- | --- | --- | --- |
| ex-ante (t) | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000; 0.815 |
| ex-post t+1..t+5 | 0.615 / 0.734 | 0.525 / 0.665 | 0.435 / 0.536 | 0.498 / 0.604 | 0.815 / 0.853; 0.815 |
| ex-post t+1 only | 0.585 / 0.727 | 0.533 / 0.643 | 0.475 / 0.549 | 0.520 / 0.641 | 0.815 / 0.846; 0.815 |
| ex-post t+2..t+5 | 0.599 / 0.729 | 0.508 / 0.676 | 0.427 / 0.536 | 0.490 / 0.618 | 0.815 / 0.843; 0.815 |
| combined ex-ante + t+1..t+5 | 1.000 / 1.000 | 0.998 / 1.000 | 0.991 / 1.000 | 1.000 / 1.000 | 0.997 / 1.000; 0.815 |
| placebo past t-4..t | 0.832 / 0.779 | 0.882 / 0.757 | 0.808 / 0.702 | 0.783 / 0.729 | 0.874 / 0.900; 0.815 |
| placebo future t+6..t+10 | 0.548 / 0.682 | 0.464 / 0.584 | 0.261 / 0.464 | 0.516 / 0.527 | 0.815 / 0.812; 0.815 |
| \|ex-post\| t+1..t+5 | 0.928 / 0.828 | 0.823 / 0.667 | 0.653 / 0.565 | 0.961 / 0.728 | 0.843 / 0.856; 0.815 |
| combined ex-ante + \|t+1..t+5\| | 1.000 / 1.000 | 0.996 / 1.000 | 0.982 / 1.000 | 1.000 / 1.000 | 0.995 / 1.000; 0.815 |
| \|placebo past\| t-4..t | 0.951 / 0.863 | 0.913 / 0.737 | 0.790 / 0.623 | 0.971 / 0.750 | 0.869 / 0.856; 0.815 |
| \|placebo future\| t+6..t+10 | 0.824 / 0.724 | 0.719 / 0.609 | 0.491 / 0.484 | 0.910 / 0.538 | 0.810 / 0.812; 0.815 |
| ex-ante at t-1 | 0.996 / 0.996 | 0.957 / 0.970 | 0.817 / 0.878 | 0.993 / 0.982 | 0.979 / 0.972; 0.815 |
| ex-ante at t+1 (lead) | 0.992 / 0.989 | 0.960 / 0.948 | 0.870 / 0.846 | 0.992 / 0.990 | 0.961 / 0.956; 0.815 |

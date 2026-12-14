# R2 memo: walk-forward PDV stress gate (design fixed before any check)

Task R2, written by the researcher on 2026-12-13. Status: a design proposal for the coordinator. Research only (SPEC "R2: walk-forward PDV stress gate", R2-a to R2-e). The memo fixes the design that D2 implements as P4.

Inputs: `project/SPEC.md` ("Approved strategy (frozen 2026-12-13)" T1, T2, T4, E1–E4, X1; "Amendment D1b"; "R2"), `project/research/R1_memo.md` §0 and §3, `project/results/D1b/NOTES.md` (only the gate and refresh mechanics, no metrics were read), `project/reference/VOLATILITY IS (MOSTLY) PATH-DEPENDENT.pdf` (Guyon & Lekeufack 2023, SSRN 4174589, **GL** below), `project/reference/PATH-DEPENDENT VOLATILITY.pdf` (Guyon 2014, SSRN 2425048, background only), and `project/project.data.xlsx`, sheet `project.data`, columns `Date`, `SPY`, `VIX`, `f30` and `f60` (read only).

> **Compliance statement.** I computed no backtest and no strategy, signal or leg returns. I computed no P&L, Sharpe ratio or drawdown, and no correlation between any signal and future strategy or futures returns. No parameter was chosen with reference to returns. SPY daily returns are used only as GL model inputs and to build the forecast target, which is SPY realized volatility. Forecast-fit statistics of RVhat against realized SPY volatility were computed only for forecasts whose 21-day target window ends on or before 2016-12-30, the end of the design window. No forecast-accuracy statistic was computed on 2017 or later data. Sections 1–3 were written and their parameters fixed before the §4 signal values for 2018 and 2020 were computed. §4 shows signal levels only (VIX, RVhat, f30 and f60). The scratch scripts are in a temporary directory outside the repository.

---

## 0. Data facts used (descriptive)

| Fact | Evidence | Use |
| --- | --- | --- |
| 4,384 rows from 2007-01-03 to 2024-05-31. `SPY`, `VIX`, `f30` and `f60` have no missing values. | `project.data`: `Date`, `SPY`, `VIX`, `f30`, `f60` (R1 §0, re-verified) | No imputation is needed for the signal. D2 asserts this. |
| 14 rows have a SPY close equal to the previous row's close, which gives a zero return. Examples: 2012-10-31 (after the Sandy closure) and 2018-12-05 (market closed; `VIX` is also unchanged at 20.74). | `project.data`: `SPY`, `VIX` | Kept as they are, as zero returns (see §2.6). |
| `SPY` is dividend-adjusted. | R1 §0 (`SPY` = 101.54 on 2007-01-03) | Close-to-close returns include dividends, so there are no artificial ex-dividend drops in RV. |
| Last row of each calendar year, used as the refit dates: 2009-12-31, 2010-12-31, 2011-12-30, 2012-12-31, 2013-12-31, 2014-12-31, 2015-12-31, 2016-12-30, 2017-12-29, 2018-12-31, 2019-12-31, 2020-12-31, 2021-12-31, 2022-12-30, 2023-12-29. | `project.data`: `Date` | Refit schedule (§2.2). |
| With a 252-return kernel truncation, the first row with complete features is 2008-01-03 (row index 252). | `project.data`: `Date`, `SPY` | Burn-in (§2.4). |

---

## 1. Forecast target and units (fixed)

**Fixed choice.** The target is the annualized close-to-close realized **volatility** of SPY over the next 21 trading rows, in vol points (percent), uncentred, from log returns:

```
l_s        = ln(SPY_s / SPY_{s-1})                                  # project.data: SPY
RV21_t     = 100 * sqrt( (252/21) * sum_{j=1..21} l_{t+j}^2 )        # known at close of row t+21
RVhat_t    = 100 * ( b0 + b1 * R1_t + b2 * Sigma_t )                 # GL eq. 3.7, decimal model -> vol points
gap_t      = VIX_t - RVhat_t                                         # vol points; project.data: VIX
```

**Rationale.**

1. **Volatility, not variance.** GL model volatility, not variance (GL §3.2, eq. 3.7, p. 8: "the volatility—not its square, the variance—is simply an affine combination"; contrast with (M1)–(M3), p. 9). The features R1 and Σ = √R2 are homogeneous to a volatility (GL p. 9, item 3), so a volatility target keeps the model as published. Two design-window checks support this. Both use walk-forward forecasts from 2010-01-04 to 2016-12-01, with target windows ending by 2016-12-30 (n = 1,741, built from `SPY`):

   | Fit loss on the same GL model | Out-of-sample RMSE (vol) | Mean forecast − mean realized (vol) | Fit stability |
   | --- | --- | --- | --- |
   | Squared error in volatility (chosen) | 0.06301 | +0.02537 | β stable after 2010 (§2.3 table) |
   | Squared error in variance | 0.07936 | +0.05364 | β1 drifts from −0.127 to −0.221 |

   Variance loss is dominated by the 2008 observations in an expanding window, and it doubles the level bias. Volatility loss is the more robust of the two for a level-based gate.
2. **Comparability with VIX.** VIX is 100 × the square root of the risk-neutral expected variance over the next 30 *calendar* days, annualized on calendar time (Cboe VIX methodology). On average, 30 calendar days hold 30 × 252/365 = 20.7 ≈ 21 trading days. The total variance VIX implies over the window is VIX²·30/365, and the RV target's total variance is RV²·21/252. Annualizing realized variance with 252/21 puts both in annualized vol points. The leftover mismatch (30/365 = 0.08219 against 21/252 = 0.08333, a 1.4% ratio in variance) is about 0.7% of the vol level, or about 0.1 vol points at VIX = 15. It is **not adjusted**. Close-to-close returns include overnight and weekend moves, like the daily-close settlement convention of variance swaps that VIX replicates. A fixed 21 rows, rather than a calendar-matched count, avoids a window that varies with holidays.
3. **Jensen direction (why a zero threshold remains meaningful).** A forecast fitted by MSE on volatility estimates E[RV], and E[RV] ≤ √E[RV²]. VIX is on the √variance scale. So gap_t < 0 (VIX < E[RV]) implies VIX² < E[RV]² ≤ E[RV²]: the forecast variance premium is negative too. The vol-target zero crossing is therefore a *sufficient*, conservative condition for a negative variance premium.
4. **Returns in features vs target.** Features use simple returns r_s = SPY_s/SPY_{s−1} − 1, as GL eq. 3.2 (p. 7) does. The target uses log returns, following variance-swap convention. For daily SPY returns the difference is third order and does not matter. The target is uncentred, matching Σ (GL eq. 3.5–3.6) and VIX.
5. **Not VIX as target and not f30 − RVhat.** VIX as a target (GL §3.4) would make the gap a "fear residual" rather than a premium, and it needs the long-memory VIX kernel (α1 ≈ 1.06, GL Table 3, p. 10), which is hard to truncate (R1 §3). SPEC X1 excludes f30 − RVhat.

---

## 2. Walk-forward fit (fixed)

### 2.1 Model and kernels (GL §3.1–3.2, eqs. 3.1, 3.5, 3.6, 3.7, 3.9, 3.10, pp. 7–8)

```
Δt = 1/252;  lags i = 0..L-1 with L = 252;  τ_i = i·Δt  (years)
K_{α,δ}(τ_i) = (τ_i + δ)^(-α) / ( Σ_{k=0..L-1} (τ_k + δ)^(-α) · Δt )     # TSPL, discrete renormalization on the truncated grid
R1_t     = Σ_{i=0..L-1} K_{α1,δ1}(τ_i) · r_{t-i}                          # trend feature (eq. 3.1)
Sigma_t  = sqrt( Σ_{i=0..L-1} K_{α2,δ2}(τ_i) · r_{t-i}^2 )                # activity feature (eqs. 3.5–3.6), annualized
yhat_t   = b0 + b1·R1_t + b2·Sigma_t                                       # decimal annualized vol (eq. 3.7)
```

GL normalize the discrete kernel so that Σ K(iΔt)Δt = 1 over an untruncated grid (p. 8) and cut it at 1,000 business days (p. 10). We renormalize on the truncated 252-lag grid. The model is then the same at fit and forecast time, whatever mass a long-memory kernel would put past 1 year.

### 2.2 Parameters, estimator and schedule

| Item | Fixed value |
| --- | --- |
| Fitted at every refit | All seven: b0, b1, b2, α1, δ1, α2, δ2. No published parameter is used, neither as a value nor as a starting point (SPEC X1). |
| Bounds | α1 ∈ [0.5, 6.0]; α2 ∈ [1.05, 6.0]; δ1, δ2 ∈ [1/252, 0.25] years; b unconstrained. GL also leave β unconstrained (p. 11). With a truncated kernel, α1 ≤ 1 is admissible, and GL report α1 = 0.78 (Table 3). α2 > 1 keeps the activity kernel in GL's stable region (p. 9). |
| Estimator | Least squares on the vol target (§1). Variable projection: for given (α1, δ1, α2, δ2), b is solved by OLS with an intercept. The kernel parameters minimize the profiled sum of squared residuals with `scipy.optimize.least_squares(method="trf")` within the bounds above. GL also use the trust-region-reflective `least_squares` (p. 10). |
| Start point (deterministic) | Best point of a grid: α1 ∈ {0.8, 1.05, 1.2, 1.5, 2, 2.5, 3, 4}; α2 ∈ {1.2, 1.5, 2, 2.5, 3, 4}; δ1, δ2 ∈ {0.005, 0.01, 0.02, 0.04, 0.08, 0.16}. Of the 48 × 36 = 1,728 combinations, take the one with the lowest SSE after OLS for b. GL's lasso warm start (p. 10) is replaced by this grid, which is fully reproducible. Default `least_squares` tolerances. |
| Window | Expanding. The first training row is always 2008-01-03 (§2.4). |
| Refit dates d | Close of the last row of each calendar year, 2009-12-31 through 2023-12-29 (§0). |
| Parameter use | θ_Y, fitted at the close of the last row of year Y−1, produces RVhat_t for every row t in calendar year Y. The first forecast is at close **2010-01-04** and the last at 2024-05-31. |
| Purge + embargo | Training pairs (x_t, RV21_t) must have target window end t+21 ≤ i_d − 21, i.e. **t ≤ i_d − 42 rows**. The purge (t+21 ≤ i_d) makes every target fully observed at d. The extra 21-row embargo stops any training target from sharing an observation with the last 21 rows before d, which overlap the first forecasts. Example: the 2009-12-31 refit uses t from 2008-01-03 to 2009-10-30, with the last target ending on 2009-12-01 (462 pairs). |
| Logging | Each refit records θ, the training range, n, the `least_squares` status and whether any kernel parameter sits on a bound. Sitting on a bound is part of the estimator. It is logged, and no action is taken. |

*Disclosure.* A first pass on the design refits used α1 ≥ 1.05, and α1 sat on that bound from the 2010 refit onwards. The lower bound was then set to 0.5 because GL themselves report α1 < 1 (Table 3). This change used design-window fits of RV only, with no returns involved, and was made before §3 and §4.

### 2.3 Design-window fits (parameters only; for transparency, not for selection)

Walk-forward estimates from refits whose data end in the design window, from `SPY`. K1 and K2 mean lag = kernel-weighted mean lag in trading days.

| Refit d | n | α1 | δ1 | α2 | δ2 | b0 | b1 | b2 | K1 mean lag | K2 mean lag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2009-12-31 | 462 | 1.79173 | 0.04165 | 6.00000 | 0.11544 | 0.11624 | −0.07270 | 0.59607 | 29.6 | 6.7 |
| 2010-12-31 | 714 | 0.67431 | 0.00852 | 6.00000 | 0.09764 | 0.11486 | −0.14108 | 0.54101 | 75.1 | 5.5 |
| 2011-12-30 | 966 | 0.62595 | 0.00752 | 6.00000 | 0.10327 | 0.11759 | −0.14401 | 0.52741 | 78.6 | 5.9 |
| 2012-12-31 | 1216 | 0.63812 | 0.00797 | 6.00000 | 0.10640 | 0.10573 | −0.14340 | 0.54678 | 77.8 | 6.1 |
| 2013-12-31 | 1468 | 0.59229 | 0.00646 | 6.00000 | 0.11313 | 0.09862 | −0.14755 | 0.55908 | 80.8 | 6.5 |
| 2014-12-31 | 1720 | 0.55933 | 0.00519 | 6.00000 | 0.11827 | 0.09186 | −0.14666 | 0.57435 | 82.8 | 6.8 |
| 2015-12-31 | 1972 | 0.53715 | 0.00457 | 6.00000 | 0.12293 | 0.09128 | −0.14855 | 0.56570 | 84.3 | 7.1 |

Reading the table. Signs match GL (b0 > 0, b1 < 0, b2 ∈ (0, 1), eq. 3.7). α2 sits on its upper bound at every refit, with δ2 ≈ 0.1. That is the exponential limit of the TSPL kernel, where (1 + τ/δ)^(−α) ≈ e^(−ατ/δ): a mean lag of about 6 trading days, about 55% of the weight on the last 5 days. GL Remark 2 (p. 15) note that one exponential may suffice for RV, so this boundary is benign and the bound is not widened. α1 moves from 1.79 (2009, 462 pairs) to about 0.55–0.67 from 2010 on, a trend kernel with a mean lag of about 75–84 days. The first refit has the least data, which is the expected cost of the workbook start (R1 §3).

**Known level bias (design window, used only to set expectations).** Walk-forward RVhat over 2010–2016 averages 2.5 vol points above realized RV (16.525 against 13.988), because the expanding window contains 2008–2009. This lowers gap_t, so the gate closes more often than an unbiased forecast would make it. §3 takes this into account.

### 2.4 Burn-in, truncation and missing data

- **Truncation** L = 252 return lags (1 year). GL use 1,000 (p. 10), which would push the first features to 2010-12 and the first fit to the end of 2011. With the fitted shapes (K2 is effectively exponential with a mean lag of about 6 days, and K1 renormalized on the grid), a 1-year cut defines the model and is applied identically at fit and forecast time.
- **Burn-in.** Features first exist at close 2008-01-03 (252 returns from 2007-01-04). The first fit is 2009-12-31, with about 2 years of pairs that include the 2008 crisis. **RVhat and the P4 gate exist from close 2010-01-04 onwards.** Before that, P4 has no PDV gate (§5).
- **Missing values.** None in `SPY` or `VIX` (§0). D2 must assert that this holds. If a NaN ever appears, the run stops (fail loudly) and no rule is applied silently.
- **Zero-return rows.** The 14 rows with an unchanged SPY close (§0) stay in as zero returns, for both features and target. They are market-closure or stale rows, and the following row carries the full move. At most one such row falls in any 21-row window, so the effect is small. DT1 also keeps workbook values unchanged.

### 2.5 Pseudocode with timestamps

```
inputs: rows s = 0..N-1 of project.data (Date, SPY, VIX, f30, f60); i(d) = row index of date d
r_s = SPY_s/SPY_{s-1} - 1 ;  l_s = ln(SPY_s/SPY_{s-1})                         # s ≥ 1
for each row t ≥ 252:  R1_t(α1,δ1), Sigma_t(α2,δ2) from r_{t-251..t}            # SPY closes ≤ t only
for each row t ≤ N-22:  RV21_t from l_{t+1..t+21}                               # observable at close t+21

for Y in 2010..2024:
    d   = last row of calendar year Y-1                                         # refit at close d
    T_d = { t : 252 ≤ t ≤ i(d) - 42 }                                           # target end t+21 ≤ i(d)-21
    θ_Y = argmin_{α,δ in bounds} min_b Σ_{t∈T_d} ( RV21_t/100 - b0 - b1 R1_t - b2 Sigma_t )²
          (grid start, least_squares TRF, b by OLS)
    for each row t in calendar year Y:                                          # all t > d
        RVhat_t = 100·(b0 + b1 R1_t(α1,δ1) + b2 Sigma_t(α2,δ2))  with θ_Y       # SPY closes ≤ t
        gap_t   = VIX_t - RVhat_t                                               # row-t VIX
        gate_closed_t = (gap_t < c)                                             # c fixed in §3
assert: every training target index t+21 ≤ i(d)-21 < i(d) < every forecast row t' using θ_Y
```

---

## 3. Gate rule and threshold (fixed)

### 3.1 Design-window signal values (signal only)

Walk-forward gap_t on the 1,762 rows from 2010-01-04 to 2016-12-30, from `VIX` and RVhat (`SPY`):

| Statistic | Value (vol points unless stated) |
| --- | --- |
| Mean / standard deviation | 1.46334 / 2.38050 |
| Percentiles p1, p5, p10, p25, p50, p75, p95 | −4.12349, −2.10735, −1.08933, 0.14441, 1.28422, 2.64275, 5.60502 |
| Share of rows with gap < 0 | 0.22758, in 96 closed spells (median 2 rows, 31 single-row spells, longest 25) |
| Share with gap < 0, by year 2010–2016 | 0.16270, 0.10714, 0.20400, 0.19841, 0.25397, 0.40079, 0.26587 |
| Share with gap < p10 (−1.08933) | 0.10045, in 60 spells |
| Inversion `f60 < f30` on the same rows | 0.10045, in 28 spells (longest 61) |
| Overlap: both closed / PDV only / inversion only | 0.03519 / 0.19240 / 0.06527 |
| Share with gap < 0, by VIX tercile (low, mid, high) | 0.21186, 0.24957, 0.22147 |

### 3.2 Zero threshold against a design-window percentile threshold (rationale only)

| Criterion | Zero (c = 0) | Percentile (c = design p10 = −1.08933) |
| --- | --- | --- |
| Economic meaning | Direct. VIX is below the model's expected realized vol over the same horizon, so the expected volatility premium that short f30 harvests is negative in vol terms, and by §1.3 in variance terms as well (Carr & Wu 2009; Cheng 2019). This is the gate's investment premise. | Indirect. "The gap is in its lowest design-window decile." It is a frequency statement about 2010–2016 with no premium interpretation. |
| Free parameters | None. | One: the percentile, plus the window used to estimate it. The only principled anchor, matching the inversion gate's design frequency (10.045%), ties the threshold to another signal. |
| Robustness to forecast level bias (§2.3) | Exposed. The +2.5-point design-period bias raises closures, and the closed share varies from year to year (0.107 to 0.401). As the expanding window adds calm years, the bias should shrink, which moves the closed share. | Partly absorbs the 2010–2016 bias, but only for that window's bias, frozen as a constant. Once the bias changes later, the threshold carries no meaning. |
| Stability | Constant by construction. Does not depend on which years fall in the design window. | The yearly gap distribution moves a lot (by-year shares above), so p10 depends on the window chosen. |
| Regime dependence | Same economic condition in every regime. Closures are spread evenly across VIX terciles (0.21 to 0.25), so the gate is not merely a VIX-level filter. | Calibrated to one regime (post-GFC 2010–2016). |
| Comparability with P1 | Time-in-market differs from P1 (about 23% closed against 10% in the design rows), so P4 − P1 mixes timing with exposure. E3's matched-volatility diagnostic and the reported share of days invested (E2) make this visible. | Frequency-matched to P1 in the design rows, which isolates timing. |

**Chosen: zero threshold.** The gate's purpose (SPEC X1, R2-a) is an economic stress condition: expected realized vol above implied. Only c = 0 encodes that condition, it adds no parameter, and its meaning does not depend on the regime. The percentile's main advantage, frequency matching with P1, is a matter of comparison design and not a better stress definition. It is kept as robustness variant V1 (§5.4) so that the confound is measured rather than designed away.

### 3.3 Fixed gate rule and mechanics (D1b P1 semantics with the signal swapped)

```
PDV gate closed at close t  ⇔  gap_t < 0          (strict; open ⇔ gap_t ≥ 0, mirroring P1's f60_t ≥ f30_t)
```

- **Daily check** at every close t from 2010-01-04 on, including weekly-refresh and skipped-expiry days (SPEC T2 and D1b, `results/D1b/NOTES.md` T2 and interpretation 4).
- **Exit**: if closed at close t, all legs (f30 and SPY) are set to 0 for row t+1 (base timing), or for row t+2 under the T4 one-session delay.
- **Re-entry**: at the first close where gap_t ≥ 0, at the full current A1–A3 target, off the weekly schedule. Same precedence as P1: gate closed > not invested (entry/re-entry) > scheduled refresh > skipped/hold.
- **No hysteresis.** P4 must differ from P1 *only* in the gate signal, and P1 has none (T2). A band or a confirmation rule would add an unfixed parameter. A confirmation rule would also delay exits, which works against a stress gate. The whipsaw cost is measured rather than hidden: design rows show 96 closed spells with 31 single-row spells, so D2 reports gate transitions and synthetic-leg turnover (E4).
- **Signal units**: VIX (`project.data`: `VIX`) and RVhat are both in annualized vol points. The threshold is 0.00000 vol points.

---

## 4. Descriptive check (signal values only; computed after §§1–3 were fixed)

**Held-out disclosure.** 2020-02-24 lies in the **locked held-out window** (2019-01 to 2024-05-31, SPEC E1). The 2020 rows below use θ_2020, fitted at 2019-12-31 on SPY targets through 2019-11-29, which is SPY data from inside the held-out window. This is a look at signal values only (`VIX`, the SPY-based RVhat, `f30`, `f60`). No return, P&L or forecast-accuracy statistic was computed. **It does not change and did not change anything in §§1–3.** The write-up must disclose it (SPEC R2-c).

Parameters used (from the walk-forward of §2; listed for reproducibility, not evaluated):

| Refit d (used for year) | n | α1 | δ1 | α2 | δ2 | b0 | b1 | b2 | on bound |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2017-12-29 (2018) | 2475 | 0.84269 | 0.01011 | 2.22138 | 0.03585 | 0.05955 | −0.09401 | 0.67181 | no |
| 2019-12-31 (2020) | 2979 | 0.83511 | 0.00873 | 2.15614 | 0.03429 | 0.05888 | −0.08587 | 0.66466 | no |

**Timing.** The event return is the row dated 2018-02-05 or 2020-02-24 (close of the previous row to the event-date close). Base timing (T1) is flat over the event row only if the gate was closed at the **previous** close. One-session delay (T4) needs it closed **two** closes before. "Closed" means PDV: gap_t < 0; INV (P1 inversion gate): `f60_t < f30_t`. Vol points throughout. Sources: `project.data` `VIX`, `f30`, `f60`; RVhat from `SPY`.

### 4.1 Up to 2018-02-05 (validation window)

| Date t | VIX_t | RVhat_t | gap_t | f30_t | f60_t | PDV closed | INV closed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2018-01-22 | 11.03000 | 7.03911 | 3.99089 | 11.95500 | 12.52143 | no | no |
| 2018-01-23 | 11.10000 | 6.88290 | 4.21710 | 12.14643 | 12.79464 | no | no |
| 2018-01-24 | 11.47000 | 6.99535 | 4.47465 | 12.40500 | 13.01786 | no | no |
| 2018-01-25 | 11.58000 | 6.93361 | 4.64639 | 12.59643 | 13.15000 | no | no |
| 2018-01-26 | 11.08000 | 7.18163 | 3.89837 | 12.56071 | 13.21429 | no | no |
| 2018-01-29 | 13.84000 | 8.65561 | 5.18439 | 13.64500 | 13.96964 | no | no |
| 2018-01-30 | 14.79000 | 10.88153 | 3.90847 | 14.01786 | 14.21786 | no | no |
| 2018-01-31 | 13.54000 | 10.05860 | 3.48140 | 13.56643 | 13.87143 | no | no |
| 2018-02-01 | 13.47000 | 9.70433 | 3.76567 | 13.34786 | 13.63929 | no | no |
| 2018-02-02 | 17.31000 | 16.63716 | 0.67284 | 15.29071 | 15.02143 | no | **yes** |
| 2018-02-05 | 37.32000 | 29.90869 | 7.41131 | 30.07500 | 26.11786 | no | **yes** |

| Gate | Flat over row 2018-02-05, base (closed at 02-02) | Flat over row 2018-02-05, delay (closed at 02-01) |
| --- | --- | --- |
| PDV (gap < 0) | **No** (gap = +0.67284) | **No** (gap = +3.76567) |
| INV (f60 < f30) | **Yes** | **No** |

### 4.2 Up to 2020-02-24 (held-out window, signal-only look)

| Date t | VIX_t | RVhat_t | gap_t | f30_t | f60_t | PDV closed | INV closed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2020-02-07 | 15.47000 | 12.37028 | 3.09972 | 16.15357 | 16.58214 | no | no |
| 2020-02-10 | 15.04000 | 11.34376 | 3.69624 | 15.88750 | 16.38571 | no | no |
| 2020-02-11 | 15.18000 | 10.91750 | 4.26250 | 15.86071 | 16.39643 | no | no |
| 2020-02-12 | 13.74000 | 10.25830 | 3.48170 | 15.17321 | 16.03929 | no | no |
| 2020-02-13 | 14.15000 | 10.35065 | 3.79935 | 15.46786 | 16.27143 | no | no |
| 2020-02-14 | 13.68000 | 9.96894 | 3.71106 | 15.26636 | 16.10000 | no | no |
| 2020-02-18 | 14.83000 | 10.26327 | 4.56673 | 15.85000 | 16.53786 | no | no |
| 2020-02-19 | 14.38000 | 9.61913 | 4.76087 | 15.44286 | 16.34786 | no | no |
| 2020-02-20 | 15.56000 | 10.26179 | 5.29821 | 16.15536 | 16.82500 | no | no |
| 2020-02-21 | 17.08000 | 12.41916 | 4.66084 | 16.98214 | 17.29929 | no | no |
| 2020-02-24 | 25.03000 | 23.43004 | 1.59996 | 19.90000 | 19.13071 | no | **yes** |

| Gate | Flat over row 2020-02-24, base (closed at 02-21) | Flat over row 2020-02-24, delay (closed at 02-20) |
| --- | --- | --- |
| PDV (gap < 0) | **No** (gap = +4.66084) | **No** (gap = +5.29821) |
| INV (f60 < f30) | **No** | **No** |

**Reading.** The PDV gate stays open before both episodes, and also at the close of each event day (gap +7.41131 and +1.59996). VIX re-priced faster than the SPY-path forecast. The gate cannot react before the first large SPY return, as R1 §1 expected for close-to-close gates in calm-start spikes. The inversion gate closed one session before 2018-02-05 (base timing only) and did not close before 2020-02-24. This does not change §§1–3. It sets the expectation for D2: P4's possible value lies in the days *after* a spike begins, not in anticipating calm-start spikes.

---

## 5. D2 test design for P4

### 5.1 Definition

**P4 = P1 with the PDV gate (§3.3) in place of the inversion gate.** Everything else is unchanged: A1–A4 (126-day β hedge, 63-day volatility sizing at 10%, caps of 0.25 and 2×, 126-return warm-up), T1, D1b T3 (weekly all-leg refresh on the last row of the ISO week, skipped if 1–3 trading days before F1 expiry), D1b T2 mechanics (daily check, immediate exit, re-entry at full target off schedule, same precedence), T4, DT1–DT4 (reconstructed base, published sensitivity) and E2–E4. The RVhat pipeline is §2 exactly. Code should keep it in a separate module, with a unit check that no training target index is ≥ i(d) − 21 and that θ_Y is applied only to rows in year Y.

**Before 2010-01-04** RVhat does not exist (§2.4). P4 carries no gate there, so its positions equal P0's. Design-window P4 results are reported on the **PDV design sub-window** of return rows 2010-01-05 to 2016-12-30. P0 and P1 are re-reported on the same rows so the comparison is like for like. Their full-window D1b figures stay as they are.

### 5.2 Windows and data locks

| Window | Rows reported | Refits needed | Lock |
| --- | --- | --- | --- |
| PDV design sub-window | 2010-01-05 to 2016-12-30 | 2009-12-31 … 2015-12-31 | none |
| Validation | 2017-01-03 to 2018-12-31 | 2016-12-30, 2017-12-29 | input truncated at 2018-12-31, as in D1b. No 2019+ row is read. |
| Held-out | 2019-01-02 to 2024-05-31 | 2018-12-31 … 2023-12-29 | run **once**, in the single E1 held-out run together with P0–P2, after D1b is verified. No parameter changes afterwards. |

### 5.3 What is reported

1. **E2 metrics** for P4 base and P4 delay (T4) in every window: arithmetic and geometric annual return, volatility, Sharpe at 0% risk-free, maximum drawdown with dates, share of days invested, and turnover. At least 5 decimals.
2. **Comparisons (E3).** **P4 vs P1** (primary: does the PDV gate improve on the inversion gate under identical mechanics?), **P4 vs P0** (value of the PDV gate over the ungated position), and a **matched-volatility P0 vs P4** ex-post diagnostic, labelled as one. This matters because P4 is expected to be closed more often than P1 (§3.1). P4 is also compared with S1 and SPY. Every comparison is reported for both base and delay timing.
3. **E4 costs.** Net results at 0, 5 and 10 bp, labelled **"synthetic-leg turnover proxy (excludes basket rolls)"**.
4. **Gate diagnostics (signal-level)** per window: share of rows closed, number of closed spells, single-row spells, overlap with P1's closed rows (both closed / P4 only / P1 only), and the gap_t distribution (the percentiles of §3.1). Also RVhat-vs-RV21 forecast accuracy (RMSE and mean bias, vol points), reported as a descriptive output of the frozen pipeline. It cannot change anything.
5. **Refit log.** θ, n, training range, optimizer status and bound flags for every refit 2009-12-31 … 2023-12-29.
6. **Episode tables.** The D1b (ii) Feb-2018 table (return rows 2018-01-26 to 2018-02-28) extended with P4 base and P4 delay weights, daily return, cumulative return, gap_t and the gate state. In the held-out run, the same layout for return rows **2020-02-14 to 2020-03-31** for P0, P1 and P4 (base and delay). Both windows are fixed here.
7. **Attribution** as in D1b (i): per-leg calendar-year contributions for P4.

### 5.4 Pre-registered robustness variants (base timing, all three windows, reported beside P4; none replaces P4)

| ID | Variant | Question it answers |
| --- | --- | --- |
| V1 | Threshold c = **−1.08933** vol points, the design sub-window p10 of gap_t (§3.1), fixed now | Is P4 vs P1 driven by timing or by time-in-market? V1 matches P1's design closed share (0.10045). |
| V2 | Union gate: closed if gap_t < 0 **or** f60_t < f30_t | Does the PDV signal add to the inversion gate rather than replace it? |
| V3 | Frozen θ: the 2016-12-30 fit (θ_2017) is used for every row from 2017-01-03 on, with no later refits | How much do the annual refits matter? This is relevant because the 2017 fit moved the kernel shapes off their bounds (§4 table). |

### 5.5 Pre-commitments

- P4 and V1–V3 are **reported on the held-out window regardless of their validation results** (SPEC R2-e). No P4 parameter (target, L, bounds, grid, schedule, embargo, threshold, mechanics) changes after this memo is approved.
- P1 remains the approved strategy (frozen 2026-12-13). P4 is a pre-registered alternative reported beside it. No switch from P1 to P4, or to any variant, is made from validation or held-out results. Any change would need a dated SPEC amendment with disclosure.
- The §4 signal-only look at 2020-02 values must be disclosed in the write-up.

---

## 6. Sources

- Guyon, J., Lekeufack, J. (2023). *Volatility Is (Mostly) Path-Dependent*. SSRN 4174589 (`project/reference/VOLATILITY IS (MOSTLY) PATH-DEPENDENT.pdf`): train/test split, p. 7. Features eqs. 3.1–3.2 (p. 7) and 3.5–3.6 (p. 7). Model eq. 3.7 with sign restrictions and "volatility—not variance", p. 8. TSPL kernel eq. 3.9 and normalization ΣK(iΔt)Δt = 1, Δt = 1/252, eq. 3.10, p. 8. α2 > 1 for stability, pp. 8–9. Comparison with variance models (M1)–(M4), p. 9. Optimizer (`least_squares`, trust region reflective), lasso warm start and 1,000-day lookback, p. 10. Unconstrained β, p. 11. VIX parameters Table 3 (p. 10). RV target from Oxford-Man 5-minute data, §3.5, p. 14. RV parameters Table 5 (p. 14). n-day RV scores Table 6 (p. 15). Remark 2 (exponential kernel may suffice for RV), p. 15. Remark 3 (RV noise), p. 16. Published parameters were **not** used.
- Guyon, J. (2014). *Path-Dependent Volatility*. SSRN 2425048 (`project/reference/PATH-DEPENDENT VOLATILITY.pdf`): background on PDV only. No equation is used (R1 §3).
- Cboe, *VIX White Paper / Volatility Index Methodology*: VIX is the 30-calendar-day expected variance from SPX options, annualized in calendar time. It is used for the §1 horizon mapping.
- Carr, P., Wu, L. (2009). Variance Risk Premiums. *RFS* 22(3). Cheng, I.-H. (2019). The VIX Premium. *RFS* 32(1). Both support the economic meaning of the zero threshold (§3.2).
- Project: `project/SPEC.md` (Approved strategy T1, T2, T4, E1–E4, X1; Amendment D1b; R2-a to R2-e), `project/research/R1_memo.md` §0 and §3, `project/results/D1b/NOTES.md` (mechanics only). Data: `project/project.data.xlsx`, sheet `project.data`, columns `Date`, `SPY`, `VIX`, `f30`, `f60`.

## 7. Open decisions for the user or coordinator

1. **Threshold.** Zero is chosen on rationale (§3.2). If the user prefers a frequency-matched comparison with P1, the alternative is to promote V1 (c = −1.08933) to the main rule. That must be decided before D2 runs and recorded in SPEC.
2. **P4 before 2010.** The proposal is to report P4 on the 2010-01-05 to 2016-12-30 sub-window, with P0 and P1 re-reported on the same rows. The alternative, falling back to the inversion gate before 2010, is not recommended because it mixes two gates in one series.
3. **Held-out signal disclosure.** §4.2 and the θ_2020 refit used SPY data from 2019 and VIX, f30 and f60 levels from 2020-02, all inside the locked window. They are signal values only. The coordinator should log this in PROGRESS.md and the write-up (R2-c).
4. **α1 bound change** (§2.2 disclosure). It was based on fits of RV only and made before the threshold or the §4 check. The coordinator should confirm it is acceptable.

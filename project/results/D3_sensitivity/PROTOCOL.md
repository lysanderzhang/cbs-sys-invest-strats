# D3 P2 one-factor-at-a-time sensitivity: protocol

Written before any variant was computed. Descriptive parameter-dependence study; no recommendation and no adoption.
Design (return rows to 2016-12-31) and validation (2017-01-01..2018-12-31) only. Inputs are truncated at
2018-12-31 (`config.D1_DATA_END`) before anything is computed; the script asserts max date <= 2018-12-31.
Interpreter: `$HOME/.venvs/sys-inv/bin/python` (sys.executable verified and logged). Nothing installed.

## 1. Parameter-to-code mapping (verified against src/strategy/engine.py, config.py)

| Parameter | Baseline | Code | Perturbed via |
| --- | --- | --- | --- |
| beta/h window | 126 | `cfg.beta_window`; `estimate()` uses rows t-W+1..t for BOTH the h slope (f30 on f90) and the beta slope (unit on SPY) | `replace(ConfigD1b(), beta_window=W)` |
| sigma window | 63 | `cfg.vol_window`; sigma = std of the last `vol_window` hedged-unit returns inside the beta window (`V = slice(beta_window - vol_window, beta_window)`), requires vol_window <= beta_window (holds for all single-factor variants) | `replace(..., vol_window=V)` |
| f30 cap | 0.25 | `cfg.cap_f30` in `scale = min(1, cap_f30/k, cap_gross/(k*gross_unit))` | `replace(..., cap_f30=c)` |
| vol target | 0.10 | `cfg.vol_target`, `k = vol_target/sigma` | `replace(..., vol_target=v)` |
| refresh | weekly | NOT a config field (ConfigD1b.rebalance is the label 'weekly'; the schedule comes from the `refresh`/`skipped` boolean arrays passed to `engine.simulate_weekly`) | schedule arrays built in src/robustness/sensitivity.py and passed to the unmodified `simulate_weekly`; no edit to src/strategy needed |

Gross cap 2.0, band None, expiry_skip_tdays 3, warmup rule, tenors, DT1-DT4 treatment, T1 timing are frozen.
No perturbation needs a change to src/strategy. Config perturbations are asserted to change exactly the intended
fields of `ConfigD1b()`.

Coupled field (flagged): beta/h window 252 cannot run with `warmup_returns=126` (`estimate()` would slice
negative rows). A4 ("first weight once the estimation window of return days is available") is therefore applied
with `warmup_returns=252` for that one variant, so the assertion for it is: changed fields == {beta_window,
warmup_returns}. Window 63 keeps `warmup_returns=126` (A4 frozen; the first decision row is unchanged). All other
variants change exactly one field. The refresh variants change zero config fields (schedule only).

## 2. Refresh conventions (all use the same F1-expiry skip rule)

Skip rule: a day t is expiry-skipped if 1 <= tdte(t) <= 3 (`expiry_skip_tdays=3`), using the same full-calendar
`trading_days_to_f1` dates-only series as D1b.

- weekly (baseline, existing): scheduled refresh on the last trading day of each ISO week that is not
  expiry-skipped; skipped week-ends hold.
- daily: scheduled refresh on every trading day that is not expiry-skipped; days with 1 <= tdte <= 3 hold.
- biweekly: the sequence of calendar week-end rows strictly after the first decision row (row 126, the
  baseline A4 warm-up) is numbered 1, 2, 3, ...; odd-numbered week-ends are biweekly slots (anchor = first
  week-end after warm-up). Numbering counts every week-end, whether or not it is expiry-skipped, so the
  two-week parity never shifts. A slot that falls in the expiry-skip window is SKIPPED (the book holds),
  not moved to the next eligible week-end. This mirrors weekly, where a skipped week-end is skipped and not
  replaced, and keeps the schedule independent of the data.
- In all cases the first invested decision row is an off-schedule `entry` at full target, and the engine's
  hold-as-constant-NAV-fraction rule applies between refreshes (unchanged `simulate_weekly`).

## 3. Warm-up and windows

Warm-up is 126 return days (63/126-window variants, first decision row 126, first return row 127) and 252 (252
window, first decision row 252, first return row 253). All variants (incl. baseline) are evaluated on COMMON
DATES: return rows >= the latest first return row among variants (row 253) within each window (design
<= 2016-12-31, validation 2017-01-01..2018-12-31). The script asserts the date vector is identical across all 11
variants in each window. Because the 252 variant enters later, the path-dependent hold state at the start of the
common sample can differ across variants by construction; this is not removed. The baseline is also reported on
its NATIVE windows (design from its first return row 2007-07-06) as the D1b reproduction target, in
baseline_reproduction.csv only.

## 4. Metrics (definitions identical to src/strategy/metrics.py, `stats()`)

- ann_ret = mean(daily ret) x 252 (arithmetic); ann_vol = std(ddof=1) x sqrt(252); sharpe = ann_ret/ann_vol (rf 0);
  mdd = minimum of NAV/running peak - 1 on cumulative NAV, NAV starting at 1 before the first return of the window.
- turnover_ann = mean over window rows of the drift-adjusted synthetic-leg turnover proxy x 252 (D1b
  `turnover_proxy_drift_adj_annual`: sum|H[j] - H[j-1](1+R[j-1])/(1+rp[j-1])| over spy/f30/f90, excludes basket rolls).
  Zero costs; no net-of-cost series.
- Weights: T1 base timing (weights set at the close of row t earn row t+1), "recon" data (DT4 base).
- Cap binding, with the variant's own f30 cap and the unchanged gross cap 2.0, tolerance 1e-12:
  (a) cap_f30_days_share = share of invested window days (w_f30 != 0) with | |w_f30| - cap_f30 | <= 1e-12;
  (b) cap_f30_refresh_share = share of `refresh` decisions (decision row t with return row t+1 in the window,
  action == "refresh", entries excluded) whose target has cap_scale < 1 and | |target_f30| - cap_f30 | <= 1e-12;
  (c) cap_gross_refresh_share = share of the same decisions with cap_scale < 1 where the f30 cap does not
  bind (so the gross cap does; sum|target| = 2.0 asserted). n_refresh = number of those decisions.
  Ties are counted as f30-binding.

## 5. Gates and checks

1. Baseline reproduction (hard gate, nothing reported if it fails): in-memory P2/base/recon from the identical
   `pipeline.run` (expected exact), and the D1b CSV files `daily_returns_weights_{design,validation}.csv` (ret, w_spy,
   w_f30, w_f90; max abs diff <= 1e-12) and `metrics.csv` P2 base rows (<= 1e-9). The CSVs are written with 10 (daily)
   and 8 (metrics) decimals, so the CSV comparison is made after rounding the recomputed values to the file
   precision (the raw unrounded difference is also reported and is bounded by the print rounding).
2. Each variant differs from baseline in exactly the intended config field(s) (asserted).
3. Common dates identical across variants within each window (asserted).
4. Max date <= 2018-12-31 (asserted); input SHA-256 expected 0dab7531...109e.
5. Table complete: 11 rows per window.

Outputs (results/D3_sensitivity/ only): sensitivity_table.csv, baseline_reproduction.csv,
daily_returns_variants.csv, config.json, run_log.txt, NOTES.md. Run:
`$HOME/.venvs/sys-inv/bin/python project/src/robustness/sensitivity.py`

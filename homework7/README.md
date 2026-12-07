# Homework 7 — Risk Parity

Hanyu Zhang (hz3069) · FINCB9339 · Fall 2026

## Submission

- [Complete homework write-up](submission/HW7_Hanyu_Zhang_FINCB9339.pdf) with first-page answers, derivations of both weighting rules, a worked first rebalance, and figures.
- [Reproducible research archive](submission/research_project.zip) containing frozen inputs, analysis code, editable report source, results, and verification.
- [Submission contents](submission/CONTENTS.md) and [verification summary](submission/verification_summary.json).

## Setup and results

The primary risk-parity portfolios hold the eight risky ETF alternatives across the four Homework 5 sleeves. They rebalance monthly using 24 completed monthly simple total returns. Inverse vol sizes each ETF by the inverse of its sample volatility. Full risk parity solves for equal contributions using the entire sample covariance matrix. Both are long-only, fully invested, and unlevered. SHV is the same cash option for Homework 5 Dual Momentum and the same Sharpe benchmark. A separate sensitivity allows SHV to receive the same budget as every other asset.

| June 2009–June 2026 (205 months) | CAGR | Annualized volatility | Sharpe vs. SHV | Max. drawdown |
|---|---:|---:|---:|---:|
| Inverse vol | 7.65567% | 8.94036% | 0.72434 | -22.72730% |
| Full risk parity | 7.82110% | 8.67063% | 0.76387 | -22.85486% |
| Dual Momentum | 6.59610% | 8.37683% | 0.64616 | -14.05541% |

The first decision uses June 2007–May 2009 returns, earns June 2009 returns, and determines the common start. The final holding month is June 2026. The acute 2008 crisis enters the initial covariance estimates. The matched comparison begins in June 2009. Full risk parity is the write-up's choice for a diversified long-term core. Dual Momentum had the best drawdown and tail outcomes. All three paired bootstrap intervals for Sharpe differences include zero. The nine-asset sensitivity produces substantial concentration in SHV.

## Reproduce offline

Run from the `homework7` directory with the existing shared course Python. Package versions are documented in [requirements-lock.txt](requirements-lock.txt). Install only a missing dependency with `uv pip install --python "$HOME/.venvs/sys-inv/bin/python" PACKAGE`.

```sh
"$HOME/.venvs/sys-inv/bin/python" -c 'import sys; print(sys.executable)'
"$HOME/.venvs/sys-inv/bin/python" -m src.run
"$HOME/.venvs/sys-inv/bin/python" -m src.verify
"$HOME/.venvs/sys-inv/bin/python" -m src.report
tectonic report/main.tex
```

The data analysis and source generation use the local snapshots only. Tectonic can compile offline when its TeX resources are cached (`tectonic --only-cached report/main.tex`). After rendering and visually inspecting the rebuilt PDF, run `"$HOME/.venvs/sys-inv/bin/python" -m src.package --record-reviewed` to refresh the convenience PDF and archive.

## Files and conventions

| Location | Contents |
|---|---|
| `hw7.pdf` | Original handout |
| `data/` | Frozen Homework 5 month-end adjusted closes, archived Dual Momentum weights and returns, and SHA-256 provenance |
| `src/model.py` | Rolling models, risk contributions, return and turnover calculations |
| `src/run.py`, `src/figures.py` | Time series, summary tables, and vector charts |
| `src/verify.py` | Independent price-to-return reconstruction and damped Newton solver. Checks all 217 original Dual Momentum return months and 205 matched risk-parity months |
| `report/template.tex`, `report/main.tex` | Report narrative and generated canonical LaTeX source |
| `results/tables/` | Covariance stability, allocation and risk, performance, stress windows, costs, and bootstrap comparisons |
| `results/timeseries/` | Dated rolling windows, forecasts, holdings, risk contributions, weights, returns, and turnover |
| `results/verification/` | Independent reconstruction and final visual review records |

The time-series index labels the holding return's month-end. The weights and covariance estimates were known at the prior month-end. `window_audit.csv` explicitly records the two dates and estimation start. Weight and risk-share files use the same strategy order: 1 Inverse vol, 2 Full risk parity, 3 Dual Momentum, 4 Inverse vol + SHV, 5 Full risk parity + SHV. Returns, weights, risk shares, turnover, and monthly covariances are stored in decimal units. Report tables convert to percentages where labeled. Turnover counts both buys and sells and starts the common sample from SHV.

"""Build the tables, time series, and figures from the frozen Homework 5 inputs."""
from importlib.metadata import version
from itertools import combinations
import json
import sys

import numpy as np
import pandas as pd

from .model import (ASSETS, CASH, PRIMARY, RISKY, ROOT, WITH_CASH, backtest,
                    load_inputs, risk_shares, statistics, turnover, wealth_and_drawdown)

RESULTS = ROOT / "results"
STRATEGIES = (*PRIMARY, *WITH_CASH)
SEED = 9339
PERIODS = {
    "Full": (None, None),
    "Through 2011": (None, "2011-12"),
    "2012 onward": ("2012-01", None),
    "2020": ("2020-01", "2020-12"),
    "Feb-Mar 2020": ("2020-02", "2020-03"),
    "2022": ("2022-01", "2022-12"),
    "2026 H1": ("2026-01", "2026-06"),
}


def save(frame, path, index=True):
    filename = RESULTS / f"{path}.csv"
    filename.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(filename, index=index, float_format="%.17g", date_format="%Y-%m-%d")


def stability(matrices, dates):
    vols = np.sqrt(12 * np.diagonal(matrices, axis1=1, axis2=2)) * 100
    std = vols / (100 * np.sqrt(12))
    correlations = matrices / (std[:, :, None] * std[:, None, :])
    vol = pd.DataFrame(vols, index=dates, columns=ASSETS)
    vol_rows = []
    for asset in ASSETS:
        s = vol[asset]
        vol_rows.append({
            "asset": asset, "min_pct": s.min(), "median_pct": s.median(), "max_pct": s.max(),
            "cv": s.std(ddof=1) / s.mean(), "lag1_autocorr": s.autocorr(),
            "lag12_autocorr": s.autocorr(12),
            "median_abs_1m_change_pp": s.diff().abs().median(),
            "median_abs_12m_change_pp": s.diff(12).abs().median(),
        })
    cov_rows = []
    for i, j in combinations(range(len(ASSETS)), 2):
        corr = pd.Series(correlations[:, i, j], index=dates)
        cov = pd.Series(matrices[:, i, j] * 120000, index=dates)
        cov_rows.append({
            "asset_i": ASSETS[i], "asset_j": ASSETS[j],
            "corr_min": corr.min(), "corr_median": corr.median(), "corr_max": corr.max(),
            "corr_lag1": corr.autocorr(), "corr_lag12": corr.autocorr(12),
            "corr_median_abs_1m_change": corr.diff().abs().median(),
            "corr_median_abs_12m_change": corr.diff(12).abs().median(),
            "positive_windows_pct": 100 * (corr > 0).mean(),
            "annual_cov_min_pp2": cov.min(), "annual_cov_median_pp2": cov.median(),
            "annual_cov_max_pp2": cov.max(),
        })
    eight_cov = matrices[:, :-1, :-1]
    eight_corr = correlations[:, :-1, :-1]
    i, j = np.triu_indices(len(RISKY), k=1)
    norm = np.linalg.norm(eight_cov, axis=(1, 2))
    matrix = pd.DataFrame({
        "median_pair_correlation": np.median(eight_corr[:, i, j], axis=1),
        "negative_pairs": (eight_corr[:, i, j] < 0).sum(axis=1),
        "correlation_condition_number": np.linalg.cond(eight_corr),
        "relative_cov_change_1m": np.r_[np.nan, np.linalg.norm(np.diff(eight_cov, axis=0), axis=(1, 2)) / norm[:-1]],
        "relative_cov_change_12m": np.r_[np.full(12, np.nan), np.linalg.norm(eight_cov[12:] - eight_cov[:-12], axis=(1, 2)) / norm[:-12]],
    }, index=dates)
    covariance = pd.DataFrame(matrices.reshape(len(dates), -1), index=dates,
                              columns=[f"{a}_{b}" for a in ASSETS for b in ASSETS])
    corr = pd.DataFrame(correlations.reshape(len(dates), -1), index=dates,
                        columns=covariance.columns)
    save(vol, "timeseries/rolling_volatility")
    save(corr, "timeseries/rolling_correlation")
    save(covariance, "timeseries/rolling_covariance")
    save(matrix, "timeseries/rolling_covariance_diagnostics")
    save(pd.DataFrame(vol_rows), "tables/volatility_stability", index=False)
    save(pd.DataFrame(cov_rows), "tables/pair_stability", index=False)
    save(matrix.agg(["min", "median", "max"]), "tables/matrix_stability")
    return vol, corr, matrix


def holdings_outputs(weights, matrices):
    forecast = pd.DataFrame(index=next(iter(weights.values())).index)
    allocation_rows = []
    risk_rows = []
    concentration = []
    for name, w in weights.items():
        values = w.to_numpy()
        shares = np.array([risk_shares(row, cov) for row, cov in zip(values, matrices, strict=True)])
        forecast[name] = 100 * np.sqrt(12 * np.einsum("ti,tij,tj->t", values, matrices, values))
        save(w, f"timeseries/weights_{STRATEGIES.index(name) + 1}")
        save(pd.DataFrame(shares, index=w.index, columns=ASSETS),
             f"timeseries/full_risk_shares_{STRATEGIES.index(name) + 1}")
        for i, asset in enumerate(ASSETS):
            allocation_rows.append({"strategy": name, "asset": asset, "mean_pct": 100 * w[asset].mean(),
                                    "min_pct": 100 * w[asset].min(), "max_pct": 100 * w[asset].max()})
            risk_rows.append({"strategy": name, "asset": asset, "mean_pct": 100 * shares[:, i].mean(),
                              "min_pct": 100 * shares[:, i].min(), "max_pct": 100 * shares[:, i].max()})
        concentration.append({
            "strategy": name, "effective_holdings": (1 / (w ** 2).sum(axis=1)).mean(),
            "median_monthly_max_share_pct": 100 * np.median(np.max(shares, axis=1)),
            "max_risk_share_pct": 100 * np.max(shares),
            "mean_forecast_vol_pct": forecast[name].mean(),
            "months_negative_contribution": (shares.min(axis=1) < -1e-12).sum(),
            "mean_target_change_pct": 100 * w.diff().abs().sum(axis=1, min_count=1).mean(),
        })
    save(forecast, "timeseries/forecast_volatility")
    save(pd.DataFrame(allocation_rows), "tables/allocations", index=False)
    save(pd.DataFrame(risk_rows), "tables/risk_contributions", index=False)
    save(pd.DataFrame(concentration), "tables/concentration", index=False)


def comparisons(performance, cash, trades):
    rows = []
    for period, bounds in PERIODS.items():
        for name, returns in performance.loc[slice(*bounds)].items():
            rows.append({"period": period, "strategy": name, **statistics(returns, cash.loc[returns.index])})
    save(pd.DataFrame(rows), "tables/performance", index=False)
    costs = []
    for name, returns in performance.items():
        for bps in (0, 10, 25):
            net = (1 - bps / 10000 * trades[name]) * (1 + returns) - 1
            costs.append({
                "strategy": name, "cost_bps": bps, "annual_dollars_traded_pct": 1200 * trades[name].mean(),
                **statistics(net, cash),
            })
    save(pd.DataFrame(costs), "tables/costs", index=False)
    save(performance.loc[:, list(PRIMARY)].corr(), "tables/strategy_correlation")
    wealth, drawdown = wealth_and_drawdown(performance)
    episodes = []
    for name in PRIMARY:
        nav = pd.concat([pd.Series(1.0, index=[wealth.index[0] - pd.offsets.MonthEnd()]), wealth[name]])
        trough = drawdown[name].idxmin()
        peak = nav.loc[:trough].idxmax()
        recovery = nav.loc[trough:][nav.loc[trough:] >= nav.loc[peak]].index.min()
        episodes.append({
            "strategy": name, "peak": peak, "trough": trough, "recovery": recovery,
            "worst_month": performance[name].idxmin(),
        })
    save(pd.DataFrame(episodes), "tables/drawdown_episodes", index=False)
    save(wealth, "timeseries/wealth")
    save(drawdown, "timeseries/drawdown")


def paired_bootstrap(performance, cash):
    pairs = [(1, 0), (2, 0), (2, 1)]
    excess = performance.loc[:, list(PRIMARY)].sub(cash, axis=0).to_numpy()
    n = len(excess)
    block, repetitions = 12, 4000
    starts = np.random.default_rng(SEED).integers(n, size=(repetitions, (n + block - 1) // block))
    indices = ((starts[:, :, None] + np.arange(block)) % n).reshape(repetitions, -1)[:, :n]
    sampled = excess[indices]
    sharpes = np.sqrt(12) * sampled.mean(axis=1) / sampled.std(axis=1, ddof=1)
    full_sharpes = np.sqrt(12) * excess.mean(axis=0) / excess.std(axis=0, ddof=1)
    rows = []
    for first, second in pairs:
        lower, upper = np.quantile(sharpes[:, first] - sharpes[:, second], [.025, .975])
        rows.append({
            "first": PRIMARY[first], "second": PRIMARY[second],
            "observed_difference": full_sharpes[first] - full_sharpes[second],
            "lower95": lower, "upper95": upper, "block_months": block,
            "replications": repetitions, "seed": SEED,
        })
    save(pd.DataFrame(rows), "tables/bootstrap", index=False)


def main():
    from .figures import render

    prices, dual_weights, dual = load_inputs()
    returns, weights, performance, matrices, audit = backtest(prices, dual_weights, dual)
    earned = returns.loc[performance.index]
    trades = pd.DataFrame({name: turnover(w, earned) for name, w in weights.items()})
    for name, frame in (("asset_returns", returns), ("portfolio_returns", performance), ("turnover", trades)):
        save(frame, f"timeseries/{name}")
    save(audit, "timeseries/window_audit", index=False)
    vol, corr, matrix = stability(matrices, performance.index)
    holdings_outputs(weights, matrices)
    comparisons(performance, earned[CASH], trades)
    paired_bootstrap(performance, earned[CASH])
    render(vol, corr, matrix, performance, weights)
    versions = {name: version(name) for name in ("numpy", "pandas", "scipy", "matplotlib", "pypdf")}
    (ROOT / "requirements-lock.txt").write_text(
        "# Versions used in the shared course environment.\n" +
        "".join(f"{name}=={number}\n" for name, number in versions.items()))
    summary = {
        "first_level": str(prices.index[0].date()),
        "first_window_month": str(audit.iloc[0]["window_start"].date()),
        "first_decision_month": str(audit.iloc[0]["decision_month"].date()),
        "first_holding_month": str(performance.index[0].date()),
        "last_holding_month": str(performance.index[-1].date()),
        "months": len(performance),
        "max_erc_error_eight": audit.erc_error_eight.max(),
        "max_erc_error_nine": audit.erc_error_nine.max(),
        "max_sweeps_eight": int(audit.sweeps_eight.max()),
        "max_sweeps_nine": int(audit.sweeps_nine.max()),
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "dependencies": versions,
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(pd.read_csv(RESULTS / "tables/performance.csv").query("period == 'Full'").to_string(index=False))


if __name__ == "__main__":
    main()

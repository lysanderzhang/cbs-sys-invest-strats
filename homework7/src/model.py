"""Risk budgeting and monthly portfolio accounting."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (("VTI", "EFA"), ("HYG", "LQD"), ("VNQ", "REM"), ("GLD", "TLT"))
RISKY = tuple(asset for pair in PAIRS for asset in pair)
CASH = "SHV"
ASSETS = (*RISKY, CASH)
PRIMARY = ("Inverse vol", "Full risk parity", "Dual Momentum")
WITH_CASH = ("Inverse vol + SHV", "Full risk parity + SHV")
LOOKBACK = 24


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_inputs():
    manifest = json.loads((ROOT / "data/manifest.json").read_text())
    for relative, entry in manifest["files"].items():
        if sha256(ROOT / relative) != entry["sha256"]:
            raise ValueError(f"Frozen input changed: {relative}")

    def read(name):
        frame = pd.read_csv(ROOT / "data" / name, index_col=0, parse_dates=True,
                            float_precision="round_trip")
        expected = pd.date_range(frame.index[0], frame.index[-1], freq="ME")
        if not frame.index.equals(expected):
            raise ValueError(f"Missing or misordered monthly dates: {name}")
        frame.index.name = "month_end"
        return frame

    prices = read("monthly_adjusted_close.csv").loc[:, list(ASSETS)]
    weights = read("weights_dual.csv").loc[:, list(ASSETS)]
    dual = read("portfolio_returns.csv")["Dual"]
    if not np.isfinite(prices.to_numpy()).all() or (prices <= 0).any().any():
        raise ValueError("Monthly prices must be finite and positive")
    if not np.isfinite(weights.to_numpy()).all() or (weights < 0).any().any():
        raise ValueError("Invalid frozen Dual Momentum weights")
    np.testing.assert_allclose(weights.sum(axis=1), 1, atol=1e-14, rtol=0)
    return prices, weights, dual


def risk_shares(weights, covariance):
    marginal = covariance @ weights
    return weights * marginal / (weights @ marginal)


def inverse_vol(covariance):
    weights = 1 / np.sqrt(np.diag(covariance))
    return weights / weights.sum()


def equal_risk(covariance):
    """Solve x_i (C x)_i = b_i in correlation coordinates, then normalize x/vol."""
    volatility = np.sqrt(np.diag(covariance))
    correlation = covariance / np.outer(volatility, volatility)
    n = len(volatility)
    budget = 1 / n
    x = np.full(n, np.sqrt(budget))
    for sweep in range(1, 1001):
        for i in range(n):
            diagonal = correlation[i, i]
            cross = correlation[i] @ x - diagonal * x[i]
            root = np.hypot(cross, 2 * np.sqrt(diagonal * budget))
            # Choose the equivalent quadratic expression with no cancellation.
            x[i] = (2 * budget / (root + cross) if cross >= 0
                    else (root - cross) / (2 * diagonal))
        if np.max(np.abs(x * (correlation @ x) - budget)) < 1e-12:
            weights = x / volatility
            return weights / weights.sum(), sweep
    raise RuntimeError("Risk-budget coordinate solver did not converge")


def backtest(prices, dual_weights, dual_returns):
    returns = prices.pct_change(fill_method=None).iloc[1:]
    dates = returns.index[LOOKBACK:]
    weights = {name: pd.DataFrame(0.0, index=dates, columns=ASSETS)
               for name in (*PRIMARY, *WITH_CASH)}
    weights["Dual Momentum"] = dual_weights.loc[dates]
    audit = []
    matrices = []
    for i, date in enumerate(dates, LOOKBACK):
        window = returns.iloc[i - LOOKBACK:i]
        covariance = window.cov().to_numpy()
        matrices.append(covariance)
        eight = covariance[:-1, :-1]
        iv = inverse_vol(eight)
        rp, sweeps = equal_risk(eight)
        iv_cash = inverse_vol(covariance)
        rp_cash, cash_sweeps = equal_risk(covariance)
        weights["Inverse vol"].loc[date, list(RISKY)] = iv
        weights["Full risk parity"].loc[date, list(RISKY)] = rp
        weights[WITH_CASH[0]].loc[date] = iv_cash
        weights[WITH_CASH[1]].loc[date] = rp_cash
        audit.append({
            "return_month": date, "decision_month": window.index[-1],
            "window_start": window.index[0], "window_months": len(window),
            "sweeps_eight": sweeps, "sweeps_nine": cash_sweeps,
            "erc_error_eight": np.max(np.abs(risk_shares(rp, eight) - 1 / len(RISKY))),
            "erc_error_nine": np.max(np.abs(risk_shares(rp_cash, covariance) - 1 / len(ASSETS))),
        })
    earned = returns.loc[dates]
    performance = pd.DataFrame({name: (w * earned).sum(axis=1) for name, w in weights.items()})
    np.testing.assert_allclose(performance["Dual Momentum"], dual_returns.loc[dates], rtol=0, atol=1e-14)
    return returns, weights, performance, np.array(matrices), pd.DataFrame(audit)


def turnover(weights, returns):
    previous = weights.shift() * (1 + returns.shift())
    drift = previous.div(previous.sum(axis=1), axis=0)
    drift.iloc[0] = 0
    drift.iloc[0, drift.columns.get_loc(CASH)] = 1
    return (weights - drift).abs().sum(axis=1)


def wealth_and_drawdown(returns):
    wealth = (1 + returns).cumprod()
    return wealth, wealth / wealth.cummax().clip(lower=1) - 1


def statistics(returns, cash):
    excess = returns - cash
    wealth, drawdown = wealth_and_drawdown(returns)
    var5 = returns.quantile(.05)
    return {
        "months": len(returns),
        "total_pct": 100 * (wealth.iloc[-1] - 1),
        "arithmetic_pct": 1200 * returns.mean(),
        "cagr_pct": 100 * (wealth.iloc[-1] ** (12 / len(returns)) - 1),
        "volatility_pct": np.sqrt(12) * 100 * returns.std(ddof=1),
        "sharpe": np.sqrt(12) * excess.mean() / excess.std(ddof=1),
        "mdd_pct": 100 * drawdown.min(),
        "worst_pct": 100 * returns.min(),
        "es5_pct": 100 * returns[returns <= var5].mean(),
        "positive_pct": 100 * (returns > 0).mean(),
        "terminal_wealth": wealth.iloc[-1],
    }

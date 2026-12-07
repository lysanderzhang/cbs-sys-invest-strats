"""Independently reconstruct every month using the frozen prices and a separate solver."""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.linalg import solve

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TICKERS = ("VTI", "EFA", "HYG", "LQD", "VNQ", "REM", "GLD", "TLT", "SHV")
STRATEGIES = ("Inverse vol", "Full risk parity", "Dual Momentum",
              "Inverse vol + SHV", "Full risk parity + SHV")


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def keyed(path, key):
    return {row[key]: row for row in rows(path)}


def numeric(records, fields):
    return np.array([[float(row[field]) for field in fields] for row in records])


def alternate_erc(covariance):
    """Use a damped Newton solve on the convex objective in level coordinates."""
    vol = np.sqrt(covariance.diagonal())
    corr = covariance / vol[:, None] / vol
    x = np.ones(len(vol))

    def objective(y):
        return .5 * y @ corr @ y - np.log(y).sum()

    for _ in range(100):
        gradient = corr @ x - 1 / x
        if np.max(np.abs(x * gradient)) < 1e-12:
            w = x / vol
            return w / w.sum()
        hessian = corr + np.diag(1 / x**2)
        direction = solve(hessian, -gradient, assume_a="pos")
        current = objective(x)
        step = 1.0
        while step > 1e-12:
            candidate = x + step * direction
            if np.all(candidate > 0):
                residual = candidate * (corr @ candidate) - 1
                if (np.max(np.abs(residual)) < 1e-10 or
                        objective(candidate) <= current + 1e-4 * step * (gradient @ direction)):
                    x = candidate
                    break
            step *= .5
        else:
            raise AssertionError("Newton verification line search failed")
    raise AssertionError("Newton verification did not converge")


def main():
    source = rows(ROOT / "data/monthly_adjusted_close.csv")
    months = [r[""] for r in source]
    p = numeric(source, TICKERS)
    r = p[1:] / p[:-1] - 1
    expected_months = months[25:]
    snapshot = keyed(ROOT / "data/weights_dual.csv", "")
    original_dual = keyed(ROOT / "data/portfolio_returns.csv", "")
    actual = keyed(RESULTS / "timeseries/portfolio_returns.csv", "month_end")
    actual_covariance = keyed(RESULTS / "timeseries/rolling_covariance.csv", "month_end")
    trades = keyed(RESULTS / "timeseries/turnover.csv", "month_end")
    audit = keyed(RESULTS / "timeseries/window_audit.csv", "return_month")
    weight_records = [keyed(RESULTS / f"timeseries/weights_{i}.csv", "month_end") for i in range(1, 6)]
    risk_records = [keyed(RESULTS / f"timeseries/full_risk_shares_{i}.csv", "month_end") for i in range(1, 6)]
    table = {record["strategy"]: record for record in rows(RESULTS / "tables/performance.csv")
             if record["period"] == "Full"}
    assert list(actual) == list(audit) == expected_months
    assert all(list(records) == expected_months for records in [*weight_records, *risk_records])
    checks = {}

    def check(group, calculated, exported, atol=2e-11):
        np.testing.assert_allclose(calculated, exported, rtol=0, atol=atol)
        difference = np.abs(np.asarray(calculated) - np.asarray(exported))
        result = checks.setdefault(group, {"comparisons": 0, "max_absolute_error": 0.0})
        result["comparisons"] += difference.size
        result["max_absolute_error"] = max(result["max_absolute_error"], float(np.max(difference)))

    monthly = []
    for i in range(13, len(months)):
        end = months[i]
        score = p[i - 1] / p[i - 13] - 1
        dual = np.zeros(9)
        for first in (0, 2, 4, 6):
            second = first + 1
            winner = first if score[first] >= score[second] else second
            dual[winner if score[winner] > score[8] else 8] += .25
        check("HW5 benchmark weights", dual, numeric([snapshot[end]], TICKERS)[0])
        check("HW5 benchmark returns", dual @ r[i - 1], float(original_dual[end]["Dual"]))
        if i < 25:
            continue
        w = r[i - 25:i - 1]
        assert audit[end]["window_start"] == months[i - 24]
        assert audit[end]["decision_month"] == months[i - 1]
        assert int(audit[end]["window_months"]) == 24
        centered = w - w.mean(axis=0)
        sigma = centered.T @ centered / 23
        if np.linalg.eigvalsh(sigma)[0] <= 0:
            raise AssertionError(f"Sample covariance not positive definite for {end}")
        check("Trailing covariance entries", sigma.ravel(),
              numeric([actual_covariance[end]], [f"{a}_{b}" for a in TICKERS for b in TICKERS])[0])
        v = 1 / np.sqrt(sigma.diagonal())
        risk8 = alternate_erc(sigma[:8, :8])
        risk9 = alternate_erc(sigma)
        target = np.stack([np.r_[v[:8] / v[:8].sum(), 0], np.r_[risk8, 0],
                           dual, v / v.sum(), risk9])
        actual_target = np.vstack([numeric([record[end]], TICKERS)[0] for record in weight_records])
        assert np.all(actual_target >= 0)
        check("Fully invested weights", actual_target.sum(axis=1), np.ones(5))
        check("Backtest weights", target, actual_target)
        for j, x in enumerate(target):
            components = x * (sigma @ x)
            check("Full covariance risk shares", components / components.sum(),
                  numeric([risk_records[j][end]], TICKERS)[0])
        for x, matrix in ((actual_target[0, :8], np.diag(sigma.diagonal()[:8])),
                          (actual_target[1, :8], sigma[:8, :8]),
                          (actual_target[3], np.diag(sigma.diagonal())), (actual_target[4], sigma)):
            realized = x * (matrix @ x)
            check("Equal risk budgets under sizing model", realized / realized.sum(),
                  np.full(len(x), 1 / len(x)))
        earned = target @ r[i - 1]
        check("Strategy returns", earned, numeric([actual[end]], STRATEGIES)[0])
        monthly.append(earned)
        if i == 25:
            drift = np.zeros_like(target)
            drift[:, -1] = 1
        else:
            proceeds = prior * (1 + r[i - 2])
            drift = proceeds / proceeds.sum(axis=1, keepdims=True)
        check("Drift-adjusted turnover", abs(target - drift).sum(axis=1),
              numeric([trades[end]], STRATEGIES)[0])
        prior = target

    monthly = np.asarray(monthly)
    for j, label in enumerate(STRATEGIES):
        history = monthly[:, j]
        nav = np.r_[1, np.cumprod(1 + history)]
        cash = r[24:, 8]
        excess = history - cash
        tail_count = int(np.floor(.05 * (len(history) - 1))) + 1
        main_metrics = {
            "terminal_wealth": nav[-1],
            "cagr_pct": 100 * (nav[-1] ** (12 / len(history)) - 1),
            "arithmetic_pct": 1200 * history.mean(),
            "volatility_pct": 100 * np.sqrt(12) * history.std(ddof=1),
            "sharpe": np.sqrt(12) * excess.mean() / excess.std(ddof=1),
            "mdd_pct": 100 * np.min(nav / np.maximum.accumulate(nav) - 1),
            "worst_pct": 100 * history.min(),
            "es5_pct": 100 * np.sort(history)[:tail_count].mean(),
        }
        for field, value in main_metrics.items():
            check("Full-period reported statistics", value, float(table[label][field]))

    independent = {
        "all_checks_passed": True,
        "months": len(expected_months),
        "benchmark_months_reconstructed": len(original_dual),
        "dates_verified": {"first": expected_months[0], "last": expected_months[-1]},
        "method": "Direct adjusted-price ratios, centered cross-products, damped Newton solve with analytic Hessian, and independent performance accounting.",
        "scalar_comparisons": sum(group["comparisons"] for group in checks.values()),
        "groups": checks,
    }
    out = RESULTS / "verification"
    out.mkdir(exist_ok=True)
    (out / "independent.json").write_text(json.dumps(independent, indent=2) + "\n")
    print(f'Passed {independent["scalar_comparisons"]:,} independent comparisons over {len(expected_months)} holding months.')


if __name__ == "__main__":
    main()

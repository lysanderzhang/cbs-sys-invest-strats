"""Generate the canonical LaTeX report from the template and measured outputs."""
import json
from pathlib import Path
import re

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
PRIMARY = ("Inverse vol", "Full risk parity", "Dual Momentum")
ASSETS = ("VTI", "EFA", "HYG", "LQD", "VNQ", "REM", "GLD", "TLT", "SHV")
END_ROW = r" \\"


def read(table, index=None):
    return pd.read_csv(OUT / f"tables/{table}.csv", index_col=index)


def time_series(name):
    return pd.read_csv(OUT / f"timeseries/{name}.csv", index_col=0)


def five(value):
    return f"{value + 0.0:.5f}"


def row(label, values):
    return " & ".join([label, *(five(value) for value in values)]) + END_ROW


def main():
    output = ROOT / "report"
    template = (output / "template.tex").read_text()
    summary = json.loads((OUT / "summary.json").read_text())
    perf = read("performance", ["period", "strategy"])
    full = perf.loc["Full"]
    costs = read("costs", ["strategy", "cost_bps"])
    mat = read("matrix_stability", 0)
    vol = read("volatility_stability", "asset")
    cov = read("pair_stability", ["asset_i", "asset_j"])
    allocations = read("allocations", ["strategy", "asset"])
    risk = read("risk_contributions", ["strategy", "asset"])
    con = read("concentration", "strategy")
    episodes = read("drawdown_episodes", "strategy")
    earned = time_series("portfolio_returns")
    asset_returns = time_series("asset_returns")
    corr = time_series("rolling_correlation")
    strategy_corr = read("strategy_correlation", 0)
    vol_series = time_series("rolling_volatility")
    iv_risk = time_series("full_risk_shares_1")
    weights = [time_series(f"weights_{idx}") for idx in range(1, 4)]

    def p(strategy, measure, period="Full"):
        return perf.loc[(period, strategy), measure]

    def a(strategy, asset):
        return allocations.loc[(strategy, asset), "mean_pct"]

    first = summary["first_holding_month"]
    second = earned.index[1]
    pair8 = cov.drop(index="SHV", level="asset_j")
    first_cov = time_series("rolling_covariance").loc[first].to_numpy().reshape(9, 9)
    first_window = 100 * asset_returns.loc[:first].iloc[:-1]
    assert len(first_window) == 24
    first_window_centered = first_window - first_window.mean()
    w_inverse = weights[0].loc[first].to_numpy()
    w_full = weights[1].loc[first].to_numpy()
    full_series = earned[PRIMARY[1]]
    full_excess_pct = 100 * (full_series - asset_returns["SHV"].reindex(earned.index))
    full_nav = time_series("wealth")[PRIMARY[1]]
    peak = episodes.loc[PRIMARY[1], "peak"]
    trough = episodes.loc[PRIMARY[1], "trough"]
    july_turnover = time_series("turnover").loc[second, PRIMARY[1]]
    drift_tlt = weights[1].loc[first, "TLT"] * (1 + asset_returns.loc[first, "TLT"]) / (1 + full_series.loc[first])
    first_vol_pct = vol_series.loc[first, list(ASSETS[:-1])]
    feb, mar = full_series.loc[["2020-02-29", "2020-03-31"]]
    first_contrib = 100 * weights[1].loc[first] * asset_returns.loc[first]
    prices = pd.read_csv(ROOT / "data/monthly_adjusted_close.csv", index_col=0)
    example_scores = 100 * (prices.loc["2009-05-31"] / prices.loc["2008-05-31"] - 1)
    fields = {
        "Months": str(summary["months"]),
        "SummaryTable": "\n".join(row(s, full.loc[s, ["cagr_pct", "volatility_pct", "sharpe", "mdd_pct"]])
                                  for s in PRIMARY),
        "VtiMin": five(vol.loc["VTI", "min_pct"]),
        "VtiMax": five(vol.loc["VTI", "max_pct"]),
        "VtiTltMin": five(cov.loc[("VTI", "TLT"), "corr_min"]),
        "VtiTltMax": five(cov.loc[("VTI", "TLT"), "corr_max"]),
        "MatrixOne": five(mat.loc["median", "relative_cov_change_1m"] * 100),
        "MatrixTwelve": five(mat.loc["median", "relative_cov_change_12m"] * 100),
        "TurnFull": five(costs.loc[(PRIMARY[1], 0), "annual_dollars_traded_pct"]),
        "TurnDual": five(costs.loc[(PRIMARY[2], 0), "annual_dollars_traded_pct"]),
        "ExampleTable": "\n".join(row(asset, [
            vol_series.loc[first, asset],
            100 * asset_returns.loc[first, asset], *(100 * w.loc[first, asset] for w in weights)
        ]) for asset in ASSETS),
        "ExampleResults": row(r"\multicolumn{3}{l}{Portfolio return (\%)}", [100 * earned.loc[first, s] for s in PRIMARY]),
        "VolTltFirst": five(first_vol_pct["TLT"]),
        "CenteredTltSquare": five((first_window_centered["TLT"] ** 2).sum()),
        "CenteredVtiTltProduct": five((first_window_centered["VTI"] * first_window_centered["TLT"]).sum()),
        "CovTltFirst": five(10000 * first_cov[7, 7]),
        "CovVtiTltFirst": five(10000 * first_cov[0, 7]),
        "CorrVtiTltFirst": five(corr.loc[first, "VTI_TLT"]),
        "InverseVolSum": f"{(1 / first_vol_pct).sum():.8f}",
        "FirstTltWeightInverse": five(100 * w_inverse[7]),
        "FirstTltMarginalInverse": five(10000 * (first_cov @ w_inverse)[7]),
        "FirstTltMarginalFull": five(10000 * (first_cov @ w_full)[7]),
        "FirstVarInverse": five(10000 * (w_inverse @ first_cov @ w_inverse)),
        "FirstVarFull": five(10000 * (w_full @ first_cov @ w_full)),
        "FirstOtherContribution": five(first_contrib.drop(index="TLT").sum()),
        "FirstFullReturn": five(100 * full_series.loc[first]),
        "ScoreGld": five(example_scores["GLD"]),
        "ScoreTlt": five(example_scores["TLT"]),
        "ScoreShv": five(example_scores["SHV"]),
        "FirstDualReturn": five(100 * earned.loc[first, PRIMARY[2]]),
        "FirstGldReturn": five(100 * asset_returns.loc[first, "GLD"]),
        "FirstShvReturn": five(100 * asset_returns.loc[first, "SHV"]),
        "FirstTltRisk": five(100 * iv_risk.loc[first, "TLT"]),
        "FirstTltReturn": five(asset_returns.loc[first, "TLT"] * 100),
        "FirstTltWeight": five(100 * weights[1].loc[first, "TLT"]),
        "FirstTltContribution": five(100 * weights[1].loc[first, "TLT"] * asset_returns.loc[first, "TLT"]),
        "SolverSweeps": str(summary["max_sweeps_eight"]),
        "VolTable": "\n".join(row(asset, vol.loc[asset, ["min_pct", "median_pct", "max_pct", "cv",
                               "lag1_autocorr", "median_abs_12m_change_pp"]]) for asset in ASSETS),
        "VolLagLo": five(vol.loc[list(ASSETS[:-1]), "lag1_autocorr"].min()),
        "VolLagHi": five(vol.loc[list(ASSETS[:-1]), "lag1_autocorr"].max()),
        "VolYearMedianMin": five(vol.loc[list(ASSETS[:-1]), "median_abs_12m_change_pp"].min()),
        "VolYearMedianMax": five(vol.loc[list(ASSETS[:-1]), "median_abs_12m_change_pp"].max()),
        "HygCV": five(vol.loc["HYG", "cv"]),
        "TltCV": five(vol.loc["TLT", "cv"]),
        "CovTable": "\n".join(row(f"{i}/{j}", cov.loc[(i, j), [
            "annual_cov_min_pp2", "annual_cov_median_pp2", "annual_cov_max_pp2",
            "corr_min", "corr_max", "positive_windows_pct"
        ]]) for i, j in (("VTI", "EFA"), ("VTI", "TLT"), ("HYG", "LQD"), ("VNQ", "REM"), ("GLD", "TLT"))),
        "PairChangeOne": five(pair8.corr_median_abs_1m_change.median()),
        "PairChangeTwelve": five(pair8.corr_median_abs_12m_change.median()),
        "PairMedianLo": five(mat.loc["min", "median_pair_correlation"]),
        "PairMedianHi": five(mat.loc["max", "median_pair_correlation"]),
        "ConditionMedian": five(mat.loc["median", "correlation_condition_number"]),
        "ConditionMax": five(mat.loc["max", "correlation_condition_number"]),
        "PairJan22": five(corr.loc["2022-01-31", "VTI_TLT"]),
        "PairDec22": five(corr.loc["2022-12-31", "VTI_TLT"]),
        "PerformanceTable": "\n".join(row(s, full.loc[s, ["arithmetic_pct", "worst_pct", "es5_pct",
                                               "positive_pct", "terminal_wealth"]]) for s in PRIMARY),
        "RpCorr": five(strategy_corr.loc[PRIMARY[0], PRIMARY[1]]),
        "DualInverseCorr": five(strategy_corr.loc[PRIMARY[2], PRIMARY[0]]),
        "DualFullCorr": five(strategy_corr.loc[PRIMARY[2], PRIMARY[1]]),
        "FullWealth": f"{p(PRIMARY[1], 'terminal_wealth'):.8f}",
        "FullCagr": five(p(PRIMARY[1], "cagr_pct")),
        "FullMeanExcess": f"{full_excess_pct.mean():.8f}",
        "FullStdExcess": f"{full_excess_pct.std(ddof=1):.8f}",
        "FullSharpe": five(p(PRIMARY[1], "sharpe")),
        "FullPeak": f"{full_nav.loc[peak]:.8f}",
        "FullTrough": f"{full_nav.loc[trough]:.8f}",
        "AllocationTable": "\n".join(row(asset, [*(a(s, asset) for s in PRIMARY),
            risk.loc[(PRIMARY[0], asset), "mean_pct"], risk.loc[(PRIMARY[1], asset), "mean_pct"]])
            for asset in ASSETS),
        "EffectiveTable": row("Mean effective holdings", [con.loc[s, "effective_holdings"] for s in PRIMARY]),
        "RiskMaxTable": row(r"Median largest risk share (\%)", [con.loc[s, "median_monthly_max_share_pct"] for s in PRIMARY]),
        "ForecastTable": row(r"Mean forecast volatility (\%)", [con.loc[s, "mean_forecast_vol_pct"] for s in PRIMARY]),
        "InvNegative": str(int(con.loc[PRIMARY[0], "months_negative_contribution"])),
        "PeriodTable": "\n".join(row(label, [p(s, key, period) for s in PRIMARY]) for label, key, period in [
            (r"Through 2011 CAGR (\%)", "cagr_pct", "Through 2011"),
            (r"2012 onward CAGR (\%)", "cagr_pct", "2012 onward"),
            ("2012 onward Sharpe", "sharpe", "2012 onward"),
            (r"Feb.--Mar. 2020 total (\%)", "total_pct", "Feb-Mar 2020"),
            (r"Calendar 2020 total (\%)", "total_pct", "2020"),
            (r"Calendar 2022 total (\%)", "total_pct", "2022"),
            (r"2026 H1 total (\%)", "total_pct", "2026 H1"),
        ]),
        "FullFeb": f"{feb:.8f}",
        "FullMar": f"{mar:.8f}",
        "FullPandemic": five(p(PRIMARY[1], "total_pct", "Feb-Mar 2020")),
        "Tlt2022": five(100 * ((1 + asset_returns.loc["2022-01-31":"2022-12-31", "TLT"]).prod() - 1)),
        "DualCash2022": five(100 * weights[2].loc["2022-01-31":"2022-12-31", "SHV"].mean()),
        "JulyTltDrift": five(100 * drift_tlt),
        "JulyTltTarget": five(100 * weights[1].loc[second, "TLT"]),
        "JulyTurnover": f"{july_turnover:.8f}",
        "JulyGross": f"{full_series.loc[second]:.8f}",
        "JulyNet": five(100 * ((1 - .001 * july_turnover) * (1 + full_series.loc[second]) - 1)),
        "BootTable": "\n".join(row(f"{r.first} $-$ {r.second}", [
            r.observed_difference, r.lower95, r.upper95]) for r in read("bootstrap").itertuples()),
        "CostTable": "\n".join(row(s, [costs.loc[(s, 0), "annual_dollars_traded_pct"],
            *(costs.loc[(s, bps), "cagr_pct"] for bps in (0, 10, 25))]) for s in PRIMARY),
        "CashTable": "\n".join(row(s, [a(s, "SHV"), *full.loc[s, ["cagr_pct", "volatility_pct", "sharpe", "mdd_pct"]]])
                               for s in ("Inverse vol + SHV", "Full risk parity + SHV")),
        "MinCash": five(allocations.loc[("Full risk parity + SHV", "SHV"), "min_pct"]),
        "MaxCash": five(allocations.loc[("Full risk parity + SHV", "SHV"), "max_pct"]),
        "FullDrawdown": five(p(PRIMARY[1], "mdd_pct")),
        "FullDrawdownMagnitude": five(-p(PRIMARY[1], "mdd_pct")),
        "FullCagrEdge": five(p(PRIMARY[1], "cagr_pct") - p(PRIMARY[0], "cagr_pct")),
        "FullSharpeEdge": five(p(PRIMARY[1], "sharpe") - p(PRIMARY[0], "sharpe")),
        "DualDrawdownEdge": five(p(PRIMARY[2], "mdd_pct") - p(PRIMARY[1], "mdd_pct")),
        "Full2022": five(p(PRIMARY[1], "total_pct", "2022")),
        "Dual2022": five(p(PRIMARY[2], "total_pct", "2022")),
        "DualTurnoverMultiple": five(costs.loc[(PRIMARY[2], 0), "annual_dollars_traded_pct"] /
                                    costs.loc[(PRIMARY[1], 0), "annual_dollars_traded_pct"]),
        "FullCagrNet25": five(costs.loc[(PRIMARY[1], 25), "cagr_pct"]),
    }
    rendered = re.sub(r"@@(\w+)@@", lambda match: fields[match[1]], template)
    (output / "main.tex").write_text(rendered)
    print("Generated report/main.tex")


if __name__ == "__main__":
    main()

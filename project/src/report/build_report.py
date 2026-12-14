#!/usr/bin/env python
"""Fill project/report/template.tex from the result files into project/report/main.tex.

Usage (repository root):
    "$HOME/.venvs/sys-inv/bin/python" project/src/report/build_report.py
    (cd project/report && ~/.local/bin/tectonic main.tex)   # or: pdflatex main.tex (run twice)

Writes report/figures/*.pdf, report/main.tex and report/number_map.csv.
The build fails if any @@token@@ is left unfilled.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

END = r" \\"


def diagnostic_rows(R):
    """Register the documented pre-2019 grid and archived-return diagnostics."""
    sensitivity = "results/D3_sensitivity/sensitivity_table.csv"
    grid = pd.read_csv(C.RES / "D3_sensitivity/sensitivity_table.csv", dtype={"value": str})
    windows = grid.set_index(["parameter", "value", "window"])
    assert windows.index.is_unique and len(windows) == 22
    changes = [
        ("Baseline", "baseline", "base"),
        ("Hedge, 63 days", "beta_h_window", "63"),
        ("Hedge, 252 days", "beta_h_window", "252"),
        ("Risk, 21 days", "sigma_window", "21"),
        ("Risk, 126 days", "sigma_window", "126"),
        (r"Cap, 15\%", "cap_f30", "0.15"),
        (r"Cap, 35\%", "cap_f30", "0.35"),
        (r"Target, 8\%", "vol_target", "0.08"),
        (r"Target, 12\%", "vol_target", "0.12"),
        ("Daily", "refresh", "daily"),
        ("Biweekly", "refresh", "biweekly"),
    ]
    rows = []
    for label, parameter, value in changes:
        cells = [label]
        for window in ("design", "validation"):
            row = windows.loc[(parameter, value, window)]
            selector = f"parameter={parameter}; value={value}; window={window}"
            for col in ("ann_ret", "sharpe", "mdd", "cap_f30_days_share"):
                cells.append(R.cell("TableSensitivity", label, f"{window} {col}", row[col],
                                    C.f5, sensitivity, f"{selector}; col={col}"))
        rows.append(" & ".join(cells) + END)
    for name, window in (("Design", "design"), ("Validation", "validation")):
        base = windows.loc[("baseline", "base", window)]
        for suffix, col, fmt in (("N", "n_days", C.fint), ("Start", "start", C.fraw),
                                 ("Turn", "turnover_ann", C.f5)):
            R.add("Qa" + name + suffix, base[col], fmt, sensitivity,
                  f"parameter=baseline; window={window}; col={col}")

    root = C.RES / "D4_retro"
    metrics = pd.read_csv(root / "subperiod_metrics.csv").set_index("window")
    legs = pd.read_csv(root / "leg_attribution_subperiods.csv").set_index("window")
    assert metrics.index.is_unique and legs.index.is_unique
    stats_file = "results/D4_retro/subperiod_metrics.csv"
    legs_file = "results/D4_retro/leg_attribution_subperiods.csv"
    periods = [
        ("Full held-out", "full_heldout"), ("Excluding 2020", "ex_2020"), ("2020", "only_2020"),
        ("2019--2021", "2019_2021"), ("2019 and 2021", "2019_2021_ex_2020"),
        ("2022--May 2024", "2022-01_2024-05"),
    ]
    attribution = []
    for label, window in periods:
        cells = [label]
        for col in ("contrib_f30_ann", "contrib_f90_ann", "contrib_spy_ann"):
            cells.append(R.cell("TableAttribution", label, col, legs.loc[window, col], C.f5,
                                legs_file, f"window={window}; col={col}"))
        for col in ("ann_return_arith", "ann_vol", "sharpe_rf0"):
            cells.append(R.cell("TableAttribution", label, col, metrics.loc[window, col], C.f5,
                                stats_file, f"window={window}; col={col}"))
        attribution.append(" & ".join(cells) + END)
    for name, window in (("Ex", "ex_2020"), ("Late", "2022-01_2024-05")):
        R.add("Qa" + name + "Sharpe", metrics.loc[window, "sharpe_rf0"], C.f5,
              stats_file, f"window={window}; col=sharpe_rf0")
    share = metrics.loc["only_2020", "sum_daily_ret"] / metrics.loc["full_heldout", "sum_daily_ret"]
    R.add("QaShare", share, C.f5, stats_file, "sum_daily_ret: only_2020 / full_heldout")
    for name, col in (("Front", "contrib_f30_ann"), ("Back", "contrib_f90_ann"),
                      ("Equity", "contrib_spy_ann"), ("Total", "contrib_total_ann")):
        R.add("QaLate" + name, legs.loc["2022-01_2024-05", col], lambda v: C.f2(100 * v),
              legs_file, f"window=2022-01_2024-05; col={col}; percentage points")
    cap = pd.read_csv(root / "cap_binding.csv").set_index("window").loc["heldout"]
    for name, col, fmt in (
        ("CapDays", "share_invested_days_wf30_at_cap", C.f5),
        ("CapResets", "share_refresh_engine_wf30_at_cap", C.f5),
        ("ResetN", "n_refresh_entry_decisions", C.fint),
        ("RiskN", "n_derived", C.fint),
        ("RawGross", "share_refresh_gross_cap_exceeded_derived", C.f5),
    ):
        R.add("Qa" + name, cap[col], fmt, "results/D4_retro/cap_binding.csv",
              f"window=heldout; col={col}")
    resets = pd.read_csv(root / "refresh_level_derived.csv")
    for name, col in (("Scale", "k_unconstrained"), ("Risk", "exante_vol_at_refresh")):
        R.add("Qa" + name, resets[col].median(), C.f5, "results/D4_retro/refresh_level_derived.csv",
              f"window=heldout; median nonmissing {col}")
    pdv = json.loads((C.D2 / "config.json").read_text())["pdv_config"]
    R.add("QaActivityLow", pdv["a2_bounds"][0], C.f2, "results/D2/config.json", "pdv_config.a2_bounds[0]")
    R.add("QaShiftHigh", pdv["d_bounds"][1], C.f2, "results/D2/config.json", "pdv_config.d_bounds[1]")
    return {"TableSensitivity": "\n".join(rows), "TableAttribution": "\n".join(attribution)}


def table_rows(R, data):
    m, d, ann = data["m"], data["d"], data["ann"]
    ho = data["ho"]
    SM, DM, AM = "results/D2/metrics.csv", "results/D1b/metrics.csv", "results/D2/annual_returns.csv"
    out = diagnostic_rows(R)

    def mrow(table, label, ser, cols, win="heldout", frame=None, src=SM):
        fr = (ho if frame is None else frame)
        r = fr[fr.series == ser].iloc[0]
        cells = [label]
        for col, fmt in cols:
            v = r[col]
            if v != v:
                cells.append("--")
            else:
                cells.append(R.cell(table, label, col, v, fmt, src, f"series={ser}; window={win}; col={col}"))
        return " & ".join(cells) + END

    c6 = [("ann_return_arith", C.f5), ("ann_vol", C.f5), ("sharpe_rf0", C.f5), ("max_drawdown", C.f5)]
    out["SummaryTable"] = "\n".join(mrow("SummaryTable", lab, ser, c6) for lab, ser in (
        ("P2 base", "P2 base"), ("P2 one-session delay", "P2 delay1"),
        ("P2 net 5 bp (proxy)", "P2 base net 5bp (turnover proxy)"), ("P2 net 10 bp (proxy)", "P2 base net 10bp (turnover proxy)")))
    c8 = c6 + [("share_days_invested", C.f5), ("turnover_proxy_drift_adj_annual", C.f5)]
    out["TableMain"] = "\n".join(mrow("TableMain", lab, ser, c8) for lab, ser in (
        ("P2 (flagship)", "P2 base"), ("P1 (inversion gate)", "P1 base"), ("P0 (ungated)", "P0 base"),
        ("S1 sample (secondary)", "S1 sample (flat days = 0)"), ("SPY buy-and-hold", "SPY buy-and-hold")))
    # annual
    rows = []
    for y in ann.index:
        cells = [str(y)]
        for col in ("P0 base", "P1 base", "P2 base", "SPY", "S1 sample"):
            cells.append(R.cell("TableAnnual", str(y), col, float(ann.loc[y, col]), C.f5, AM, f"year={y}; col={col}"))
        rows.append(" & ".join(cells) + END)
    out["TableAnnual"] = "\n".join(rows)
    # windows
    c4 = [("ann_return_arith", C.f5), ("sharpe_rf0", C.f5), ("max_drawdown", C.f5), ("turnover_proxy_drift_adj_annual", C.f5)]
    rows = []
    for wlab, win, frame, src in (("Design (native dates)", "design", d, DM), ("Validation 2017--2018", "validation", d, DM)):
        fr = frame[frame.window == win]
        for ser in ("P2 base", "P1 base"):
            rows.append(mrow("TableWindows", f"{wlab} & {ser[:2]}", ser, c4, win, fr, src).replace(f"{wlab} & {ser[:2]} &", f"{wlab} & {ser[:2]} &"))
    for ser in ("P2 base", "P1 base"):
        rows.append(mrow("TableWindows", f"Held-out & {ser[:2]}", ser, c4))
    out["TableWindows"] = "\n".join(rows)
    # costs
    rows = []
    for variant, lab in (("base", "base"), ("delay1", "delay")):
        for ser, bp in ((f"P2 {variant}", "0 bp"), (f"P2 {variant} net 5bp (turnover proxy)", "5 bp"), (f"P2 {variant} net 10bp (turnover proxy)", "10 bp")):
            rows.append(mrow("TableCosts", f"{bp}, {lab} timing", ser, c4))
    out["TableCosts"] = "\n".join(rows)
    # forecast-based gate (P4) and its pre-registered variants, all windows
    c1, CM1 = data["c1"], "results/D1c/metrics.csv"
    rows = []
    for lab, ser in (("P1, inversion gate", "P1 base"), ("P4, forecast gate", "P4 base"),
                     ("V1, frequency-matched threshold", "V1 base"), ("V2, either gate closes", "V2 base"),
                     ("V3, 2016 fit frozen", "V3 base"), ("V4, trailing realized vol", "V4 base")):
        cells = [lab]
        for win in ("design_common", "validation"):
            r = c1[(c1.window == win) & (c1.series == ser)].iloc[0]
            cells.append(R.cell("TableGates", lab, f"{win} sharpe_rf0", r.sharpe_rf0, C.f5, CM1,
                                f"series={ser}; window={win}; col=sharpe_rf0"))
        r = ho[ho.series == ser].iloc[0]
        for col in ("sharpe_rf0", "ann_return_arith", "max_drawdown"):
            cells.append(R.cell("TableGates", lab, f"heldout {col}", r[col], C.f5, SM,
                                f"series={ser}; window=heldout; col={col}"))
        rows.append(" & ".join(cells) + END)
    out["TableGates"] = "\n".join(rows)
    out.update(d5_rows(R, data["d5"]))
    return out


def d5_rows(R, d5):
    """Tables for the D5 section (results/D5_context, retrospective and descriptive)."""
    out = {}
    BM = "results/D5_context/blends_monthly.csv"
    bm = d5["bm"]
    rows = []
    for wlab, win in (("Design", "design"), ("Validation", "validation"), ("Held-out", "heldout"), ("Full", "full")):
        for w, wl in ((0.0, r"0\%"), (0.2, r"20\%")):
            r = bm[(bm.window == win) & ((bm.w - w).abs() < 1e-12)].iloc[0]
            label = f"{wlab} & {wl}" if w == 0 else f" & {wl}"
            cells = [label]
            for col in ("ann_return_arith", "ann_vol", "sharpe_rf0", "max_drawdown", "worst_month",
                        "cvar5_daily", "downside_beta_monthly"):
                cells.append(R.cell("TableBlend", f"{win} w={w:.2f}", col, r[col], C.f5, BM,
                                    f"rebalance=monthly; window={win}; w={w:.2f}; col={col}"))
            rows.append(" & ".join(cells) + END + (r"\addlinespace[2pt]" if w > 0 and win != "full" else ""))
    out["TableBlend"] = "\n".join(rows)

    ES = "results/D5_context/stress_episodes.csv"
    rows = []
    for r in d5["ep"].itertuples():
        cells = [r.episode, R.cell("TableStress", r.episode, "first_date", r.first_date, C.fraw, ES, f"episode={r.episode}; col=first_date"),
                 R.cell("TableStress", r.episode, "last_date", r.last_date, C.fraw, ES, f"episode={r.episode}; col=last_date")]
        for col in ("p2_ret", "spy_ret", "blend20_ret", "p2_maxdd", "spy_maxdd", "blend20_maxdd"):
            cells.append(R.cell("TableStress", r.episode, col, getattr(r, col), C.f5, ES, f"episode={r.episode}; col={col}"))
        rows.append(" & ".join(cells) + END)
    out["TableStress"] = "\n".join(rows)

    CS = "results/D5_context/conditions.csv"
    cd = d5["cd"]
    rows = []
    for cond, bucket, lab in (("vix", "vix<15", r"VIX $<$ @@CutVixLo@@"), ("vix", "vix15-25", r"VIX @@CutVixLo@@--@@CutVixHi@@"),
                              ("vix", "vix>25", r"VIX $>$ @@CutVixHi@@"),
                              ("c2", "steep_contango", r"Slope $\geq$ @@CutSlope@@"), ("c2", "mild_contango", r"Slope 0 to @@CutSlope@@"),
                              ("c2", "backwardation", r"Slope $<$ 0 (inverted)"),
                              ("vvix", "below", "VVIX at or below median"), ("vvix", "above", "VVIX above median")):
        cells = [re.sub(r"@@(\w+)@@", lambda m: R.vals[m.group(1)], lab)]
        for win, cols in (("full", ("share_days", "ann_mean", "nw_t_5lag")), ("validation", ("ann_mean", "nw_t_5lag")),
                          ("heldout", ("ann_mean", "nw_t_5lag"))):
            r = cd[(cd.condition == cond) & (cd.bucket == bucket) & (cd.window == win)].iloc[0]
            for col in cols:
                fmt = C.f3 if col == "share_days" else (C.f2 if col == "nw_t_5lag" else C.f5)
                cells.append(R.cell("TableConditions", f"{cond} {bucket}", f"{win} {col}", r[col], fmt, CS,
                                    f"condition={cond}; bucket={bucket}; window={win}; col={col}"))
        rows.append(" & ".join(cells) + END + (r"\addlinespace[2pt]" if bucket in ("vix>25", "backwardation") else ""))
    out["TableConditions"] = "\n".join(rows)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=None, help="results directory to read (default: archived project/results)")
    args = ap.parse_args()
    if args.results_root:
        C.set_results_root(args.results_root)
    R, data = C.build_registry()
    fig_dir = C.REP / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    C.set_mono(True)  # the technical report is black and white
    C.fig_nav_dd(fig_dir / "fig_nav_dd.pdf")
    C.fig_annual_legs(fig_dir / "fig_annual_legs.pdf")
    C.fig_expiry(fig_dir / "fig_expiry.pdf")
    C.fig_forest(fig_dir / "fig_forest.pdf")
    C.fig_episodes(fig_dir / "fig_episodes.pdf")
    tables = table_rows(R, data)
    fields = dict(R.vals)
    fields.update(tables)
    template = (C.REP / "template.tex").read_text()
    used = set(re.findall(r"@@(\w+)@@", template))
    missing = sorted(used - set(fields))
    if missing:
        raise SystemExit(f"Unfilled tokens (not in registry): {missing}")
    text = re.sub(r"@@(\w+)@@", lambda mt: fields[mt.group(1)], template)
    if "@@" in text:
        raise SystemExit("Unfilled @@ token remains")
    (C.REP / "main.tex").write_text(text)
    usage = {t: "report" for t in used}
    for row in R.rows:
        if "[" in row["token"]:
            usage[row["token"]] = "report"
    pitch = C.REP / "pitch" / "Investor_Presentation.tex"
    if pitch.exists():
        for t in set(re.findall(r"\\([A-Za-z]+)", pitch.read_text())):
            if t in R.vals:
                usage[t] = (usage[t] + "+pitch") if t in usage else "pitch"
    R.write_map(C.REP / "number_map.csv", usage)
    unused = sorted(set(R.vals) - used)
    print(f"main.tex written: {len(used)} tokens used, {len(R.vals)} registered, {len(R.rows)} map rows; unused registry tokens: {len(unused)}")


if __name__ == "__main__":
    main()

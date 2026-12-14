#!/usr/bin/env python
"""Build figures, number macros and table fragments for the investor presentation.

Usage (repository root):
    "$HOME/.venvs/sys-inv/bin/python" project/src/report/build_pitch_assets.py
    (cd project/report/pitch && ~/.local/bin/tectonic Investor_Presentation.tex)

Writes report/pitch/generated/{macros.tex,tab_*.tex}, report/pitch/figures/*.pdf,
report/pitch/Presenter_Notes.md (filled from Presenter_Notes.template.md) and
report/number_map.csv. Fails if a macro used in the .tex or a @@token@@ in the
notes template is not in the registry.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from build_report import table_rows  # noqa: E402

PITCH = C.REP / "pitch"
END = r" \\"


def percent(value):
    return C.f2(100 * value) + r"\%"


def points(value):
    sign = "+" if value > 0 else ""
    return sign + C.f2(100 * value)


def diagnostic_rows(registry):
    """Use the verified retrospective windows and the pre-2019 sensitivity grid."""
    cap_file = "D4_retro/cap_binding.csv"
    cap = pd.read_csv(C.RES / cap_file).set_index("window").loc["heldout"]
    for key, column in (("PxCapDays", "share_invested_days_wf30_at_cap"),
                        ("PxCapResets", "share_refresh_engine_wf30_at_cap")):
        registry.add(key, cap[column], percent, f"results/{cap_file}", f"window=heldout; col={column}")

    grid_file = "D3_sensitivity/sensitivity_table.csv"
    grid = pd.read_csv(C.RES / grid_file)
    validation = grid.loc[grid.window == "validation", "sharpe"]
    for token, value, stat in (("PxWorst", validation.min(), "min"), ("PxBest", validation.max(), "max")):
        registry.add(token, value, C.f2, f"results/{grid_file}", f"window=validation; {stat}(sharpe)")
    baseline = grid.loc[grid.is_baseline, "cap_f30_days_share"]
    assert len(baseline) == 2 and (baseline == 1).all()
    assert (grid.loc[grid.window == "design", "sharpe"] > 0).all() and (validation < 0).all()
    registry.add("PxVariants", len(validation), C.fint, f"results/{grid_file}", "window=validation; count")

    leg_file = "D4_retro/leg_attribution_subperiods.csv"
    stat_file = "D4_retro/subperiod_metrics.csv"
    legs = pd.read_csv(C.RES / leg_file).set_index("window")
    stats = pd.read_csv(C.RES / stat_file).set_index("window")
    share = stats.at["only_2020", "sum_daily_ret"] / stats.at["full_heldout", "sum_daily_ret"]
    registry.add("PxShockShare", share, percent, f"results/{stat_file}",
                 "sum_daily_ret: only_2020 / full_heldout")
    for token, window in (("PxExShock", "ex_2020"), ("PxRecent", "2022-01_2024-05")):
        registry.add(token, stats.at[window, "sharpe_rf0"], C.f2, f"results/{stat_file}",
                     f"window={window}; col=sharpe_rf0")
    rows = []
    for window, label in (("full_heldout", "Full holdout"), ("only_2020", "2020"),
                          ("ex_2020", "Holdout ex 2020"), ("2019_2021_ex_2020", "2019 and 2021"),
                          ("2022-01_2024-05", "Jan 2022--May 2024")):
        cells = [label]
        for col in ("contrib_f30_ann", "contrib_f90_ann", "contrib_spy_ann"):
            cells.append(registry.cell("PitchAttribution", label, col, legs.at[window, col], points,
                                       f"results/{leg_file}", f"window={window}; col={col}; pp/year"))
        for col, fmt in (("ann_return_arith", percent), ("sharpe_rf0", C.f2)):
            cells.append(registry.cell("PitchAttribution", label, col, stats.at[window, col], fmt,
                                       f"results/{stat_file}", f"window={window}; col={col}"))
        if window == "2022-01_2024-05":
            cells = [r"\textbf{" + cell + "}" for cell in cells]
        rows.append(" & ".join(cells) + END)
    return "\n".join(rows)


def main():
    C.set_mono(True)  # pitch is black and white, matching the report
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default=None, help="results directory to read (default: archived project/results)")
    args = ap.parse_args()
    if args.results_root:
        C.set_results_root(args.results_root)
    R, data = C.build_registry()
    (PITCH / "generated").mkdir(parents=True, exist_ok=True)
    (PITCH / "figures").mkdir(parents=True, exist_ok=True)
    C.fig_nav_dd(PITCH / "figures/fig_nav_dd.pdf", figsize=(7.4, 2.9))
    C.fig_annual_legs(PITCH / "figures/fig_annual_legs.pdf", figsize=(7.4, 2.5))
    C.fig_expiry_grouped(PITCH / "figures/fig_expiry.pdf", figsize=(4.3, 2.6), fs=7.5)
    C.fig_forest(PITCH / "figures/fig_forest.pdf", figsize=(4.4, 2.8), fs=7.5, short=True)
    C.fig_episodes(PITCH / "figures/fig_episodes.pdf", figsize=(7.4, 2.5))
    C.fig_conditions(PITCH / "figures/fig_conditions.pdf", figsize=(4.6, 2.9), fs=7.5)
    tables = table_rows(R, data)
    # The pitch displays returns as percentages. The technical report retains decimals.
    ho = data["ho"]
    flagship = ho[ho.series == "P2 base"].iloc[0]
    for name, column in (("CoverReturn", "ann_return_arith"), ("CoverDrawdown", "max_drawdown")):
        R.add(name, flagship[column], percent,
              "results/D2/metrics.csv", f"series=P2 base; window=heldout; col={column}; percent")
    # Investor formats for the deck: same registry values, shown as percentages or two decimals.
    def derive(new, base, fmt):
        row = next(r for r in R.rows if r["token"] == base)
        R.add(new, float(row["raw"]), fmt, row["source"], row["selector"] + "; pitch format")
    for base in ("HoPtwoSh", "HoPoneSh", "HoSoneSh", "HoPzeroSh", "HoSpySh", "HoPfourSh", "HoPtwoBeta", "HoPtwoCorr",
                 "HoPtwoSkew", "RthPtwoTz", "RthVixT", "VsSoneD", "VsSoneLo", "VsSoneHi", "VsSpyD", "VsSpyLo",
                 "VsSpyHi", "HbOneD", "HbOneLo", "HbOneHi", "HbTwoD", "HbTwoLo", "HbTwoHi", "HoPtwoDSh", "HoPoneDSh",
                 "HfD", "HfLo", "HfHi", "HoPtwoTurnD", "HoPoneTurnD", "HoSoneTurnD", "HoPtwoTenSh", "VaPtwoSh"):
        derive("Px" + base, base, C.f2)
    derive("PxRthPtwoDr", "RthPtwoDr", C.f3)
    for base in ("AnPtwoTwenty", "AnPtwoTwentytwo", "AnSpyTwentytwo", "VaPtwoRet", "HoPtwoVol",
                 "VaPtwoMdd", "EpFebPtwoB", "EpFebPoneD", "EpMarPtwoPeak", "EpMarPtwoTrough",
                 "XHoPtwoZShare", "HoSpyRet", "HoPtwoTenRet", "VolTarget", "CapFthirty"):
        derive("Px" + base, base, percent)
    for base in ("LegFaTwenty", "LegFbTwenty", "XDePtwoZSum", "XHoPtwoZSum", "XHoPtwoTotal", "XVaPtwoZSum"):
        derive("Px" + base, base, points)
    # D5 portfolio context (retrospective, descriptive)
    for base in ("BsHoD", "BsHoLo", "BsHoHi", "BlVaZeroSh", "BlVaTwentySh", "BlHoZeroSh", "BlHoTwentySh",
                 "CdFuVixHiT", "CdFuSlBackT", "CdFuVvAboveT", "CdFuVixLoT"):
        derive("Px" + base, base, C.f2)
    for base in ("BlHoZeroMdd", "BlHoTwentyMdd", "StVolmPtwo", "StVolmSpy", "CdFuVixHiMean", "CdHoVixHiMean",
                 "CdFuSlBackMean", "CdFuVvAboveMean", "CdFuVixLoMean", "CdFuSlSteepMean", "CdFuVvBelowMean"):
        derive("Px" + base, base, percent)
    for base in ("McSeventeenFa", "McSeventeenFb", "McFebFa", "McFebFb", "McCovidFa", "McCovidFb"):
        row = next(r for r in R.rows if r["token"] == base)
        R.add("Px" + base, float(row["raw"]) / 100, points, row["source"], row["selector"] + "; pitch format")

    rows = []
    for lab, ser in (("Base, zero cost", "P2 base"), ("One-session delay", "P2 delay1"),
                     ("Net 5 bp (proxy)", "P2 base net 5bp (turnover proxy)"),
                     ("Net 10 bp (proxy)", "P2 base net 10bp (turnover proxy)")):
        r = ho[ho.series == ser].iloc[0]
        cells = [lab] + [R.cell("tab_summary", lab, col, r[col], fmt, "results/D2/metrics.csv",
                                f"series={ser}; window=heldout; col={col}")
                         for col, fmt in (("ann_return_arith", percent), ("sharpe_rf0", C.f2), ("max_drawdown", percent))]
        rows.append(" & ".join(cells) + END)
    benchmark_rows = []
    for label, series in (("P2 (calendar spread)", "P2 base"), ("P1 (inversion gate)", "P1 base"),
                          ("P0 (ungated)", "P0 base"), ("S1 benchmark strategy", "S1 sample (flat days = 0)"),
                          ("SPY buy-and-hold", "SPY buy-and-hold")):
        row = ho[ho.series == series].iloc[0]
        cells = [label]
        for col, fmt in (("ann_return_arith", percent), ("ann_vol", percent), ("sharpe_rf0", C.f2),
                         ("max_drawdown", percent), ("share_days_invested", percent),
                         ("turnover_proxy_drift_adj_annual", C.f2)):
            value = row[col]
            cells.append(R.cell("PitchBenchmarks", label, col, value, fmt, "results/D2/metrics.csv",
                                f"series={series}; window=heldout; col={col}") if value == value else "--")
        benchmark_rows.append(" & ".join(cells) + END)
    blend_rows = []
    bm, BMF = data["d5"]["bm"], "results/D5_context/blends_monthly.csv"
    for label, win in (("2007--2016", "design"), ("2017--2018", "validation"), ("2019--May 2024", "heldout"),
                       ("2007--May 2024", "full")):
        cells = [label]
        for col, fmt in (("sharpe_rf0", C.f2), ("max_drawdown", percent), ("worst_month", percent), ("cvar5_daily", percent)):
            for w in (0.0, 0.2):
                r = bm[(bm.window == win) & ((bm.w - w).abs() < 1e-12)].iloc[0]
                cells.append(R.cell("PitchBlend", f"{win} w={w:.2f}", col, r[col], fmt, BMF,
                                    f"rebalance=monthly; window={win}; w={w:.2f}; col={col}"))
        blend_rows.append(" & ".join(cells) + END)
    files = {"tab_summary.tex": "\n".join(rows), "tab_main.tex": "\n".join(benchmark_rows), "tab_blend.tex": "\n".join(blend_rows),
             "tab_attribution.tex": diagnostic_rows(R),
             "tab_windows.tex": tables["TableWindows"], "tab_costs.tex": tables["TableCosts"]}
    for name, body in files.items():
        (PITCH / "generated" / name).write_text(body + "\n")
    macros = "\n".join(f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in R.vals.items()) + "\n"
    (PITCH / "generated/macros.tex").write_text("% Generated by build_pitch_assets.py. Do not edit.\n" + macros)
    tex = (PITCH / "Investor_Presentation.tex").read_text()
    body = tex.split(r"\begin{document}")[1]
    used = {t for t in set(re.findall(r"\\([A-Za-z]+)", body)) if t in R.vals}
    # notes
    tpl = PITCH / "Presenter_Notes.template.md"
    if tpl.exists():
        txt = tpl.read_text()
        miss = sorted(set(re.findall(r"@@(\w+)@@", txt)) - set(R.vals))
        if miss:
            raise SystemExit(f"Notes tokens missing: {miss}")
        (PITCH / "Presenter_Notes.md").write_text(re.sub(r"@@(\w+)@@", lambda m: R.vals[m.group(1)].replace("$-$", "-").replace("\\ldots{}", "...").replace("{,}", ",").replace("\\%", "%"), txt))
        used |= set(re.findall(r"@@(\w+)@@", txt))
    # report usage for the combined number map
    rep_used = set(re.findall(r"@@(\w+)@@", (C.REP / "template.tex").read_text())) if (C.REP / "template.tex").exists() else set()
    usage = {}
    for row in R.rows:
        token = row["token"]
        if "[" in token:
            usage[token] = "pitch" if token.startswith(("Pitch", "tab_")) else "report"
    for t in R.vals:
        u = [n for n, s in (("report", rep_used), ("pitch", used)) if t in s]
        if u:
            usage[t] = "+".join(u)
    R.write_map(C.REP / "number_map.csv", usage)
    print(f"pitch assets written: {len(used)} macros used by the deck, {len(R.vals)} macros defined")


if __name__ == "__main__":
    main()

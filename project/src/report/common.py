"""Shared data access, number registry and figures for the P1 write-up and pitch.

Every number shown in either document is registered here with its source file
and row/column selector. The build scripts fill template tokens from this
registry and write project/report/number_map.csv. Nothing is typed by hand
except the PROGRESS-only constants below, which are asserted to appear
verbatim in PROGRESS.md.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PROJECT = Path(__file__).resolve().parents[2]
RES = PROJECT / "results"
D2 = RES / "D2"
D2X = RES / "D2x"
D1B = RES / "D1b"
REP = PROJECT / "report"


def set_results_root(root) -> None:
    """Read result files from `root` (default: the archived project/results) instead, e.g. a reproduced tree."""
    global RES, D2, D2X, D1B
    RES = Path(root).expanduser().resolve()
    D2, D2X, D1B = RES / "D2", RES / "D2x", RES / "D1b"
ACCENT = "#234F9D"  # matches the pitch accent
ALT = "#9DB4DC"  # light tint of the accent
MONO = False
_COLOUR = (ACCENT, ALT)


def set_mono(flag: bool = True):
    """Black-and-white figures for the technical report (the pitch keeps its colours)."""
    global ACCENT, ALT, MONO
    MONO = bool(flag)
    ACCENT, ALT = ("black", "0.55") if MONO else _COLOUR

# PROGRESS-only figures (no result file in the allowed list). Each entry is
# (value as it appears in PROGRESS.md, display string). Presence is asserted.
PROGRESS_CONSTANTS = {
    "SpellsShare": ("83%", "83"),         # D2 row: 18 one-day closed spells = 83% of base-delay gap
    "SpellsCount": ("18 one-day", "18"),
    "TopFiveShare": ("89%", "89"),
    "SvbCluster": ("−0.04435", "$-$0.04435"),
    "NextDayFa": ("averages \u22122.43%", "$-$2.43"),
    "FebMarTwenty": ("−0.00513", "$-$0.00513"),
    "ZeroDays": ("23/26 zero", "26"),   # S2 row: 23 of 26 zero f30w_ret days stale
    "StaleDays": ("23/26", "23"),
    "UnexplainedDays": ("3 (2018-02-13", "3"),
    "FlaggedHeldout": ("11 flagged held-out days", "11"),
    "ReviewRows": ("all 1,363 held-out rows", "1{,}363"),
}
# S3 memo values, asserted verbatim against research/S3_memo.md
S3_CONSTANTS = {
    "SthFaLin": ("0.846 / 0.902", "0.846"),
    "SthFaTree": ("0.846 / 0.902", "0.902"),
    "SthSpyLin": ("0.631 / 0.721", "0.631"),
    "SthSpyTree": ("0.631 / 0.721", "0.721"),
}


def tex_num(s: str) -> str:
    return s.replace("-", "$-$").replace("−", "$-$")


def f5(x):
    return tex_num(f"{float(x):.5f}")


def f4(x):
    return tex_num(f"{float(x):.4f}")


def f3(x):
    return tex_num(f"{float(x):.3f}")


def f2(x):
    return tex_num(f"{float(x):.2f}")


def f6(x):
    return tex_num(f"{float(x):.6f}")


def fint(x):
    return f"{int(round(float(x))):,}".replace(",", "{,}")


def fraw(x):
    return str(x)


def fsci(x):
    m, e = f"{float(x):.1e}".split("e")
    return f"${m}\\times10^{{{int(e)}}}$"


class Registry:
    def __init__(self):
        self.vals: dict[str, str] = {}
        self.rows: list[dict] = []

    def add(self, name, raw, fmt, source, selector):
        if name in self.vals:
            raise KeyError(f"duplicate token {name}")
        shown = fmt(raw) if fmt else str(raw)
        self.vals[name] = shown
        self.rows.append({"token": name, "shown": shown, "raw": raw, "source": source, "selector": selector})
        return shown

    def cell(self, table, row, col, raw, fmt, source, selector):
        """Register a table cell and return its LaTeX string (not a token)."""
        shown = fmt(raw) if fmt else str(raw)
        self.rows.append({"token": f"{table}[{row};{col}]", "shown": shown, "raw": raw,
                          "source": source, "selector": selector})
        return shown

    def write_map(self, path: Path, used: dict[str, str] | None = None):
        df = pd.DataFrame(self.rows)
        usage = used or {}
        df["used_in"] = df["token"].map(lambda token: usage.get(token, usage.get(token.partition("[")[0], "")))
        df.to_csv(path, index=False)


def rel(p: Path) -> str:
    return p.relative_to(PROJECT).as_posix()


def build_registry() -> tuple[Registry, dict]:
    """Return the registry and a dict of dataframes needed by tables/figures."""
    R = Registry()
    cfg = json.loads((D2 / "config.json").read_text())
    c, b = cfg["config"], cfg["bootstrap"]
    S = "results/D2/config.json"
    R.add("BetaWin", c["beta_window"], fint, S, "config.beta_window")
    R.add("VolWin", c["vol_window"], fint, S, "config.vol_window")
    R.add("VolTarget", c["vol_target"], lambda x: f"{x:.2f}", S, "config.vol_target")
    R.add("CapFthirty", c["cap_f30"], lambda x: f"{x:.2f}", S, "config.cap_f30")
    R.add("CapGross", c["cap_gross"], lambda x: f"{x:.0f}", S, "config.cap_gross")
    R.add("WarmUp", c["warmup_returns"], fint, S, "config.warmup_returns")
    R.add("ExpirySkip", c["expiry_skip_tdays"], fint, S, "config.expiry_skip_tdays")
    R.add("BootBlock", b["mean_block"], lambda x: f"{x:.0f}", S, "bootstrap.mean_block")
    R.add("BootN", b["n_resamples"], fint, S, "bootstrap.n_resamples")
    R.add("BootSeed", b["seed"], fraw, S, "bootstrap.seed")
    R.add("BootCI", b["ci"], lambda x: f"{100 * x:.0f}", S, "bootstrap.ci")
    R.add("SampleRef", c["sample_turnover_ref"], lambda x: f"{x:.1f}", S, "config.sample_turnover_ref")
    R.add("TenorA", c["tenors"]["f30"], fint, S, "config.tenors.f30")
    R.add("TenorB", c["tenors"]["f90"], fint, S, "config.tenors.f90")
    pdv = cfg["pdv_config"]
    R.add("AoneHi", pdv["a1_bounds"][1], lambda x: f"{x:.1f}", S, "pdv_config.a1_bounds[1]")
    R.add("AoneLo", pdv["a1_bounds"][0], lambda x: f"{x:.1f}", S, "pdv_config.a1_bounds[0]")
    R.add("AtwoHi", pdv["a2_bounds"][1], lambda x: f"{x:.1f}", S, "pdv_config.a2_bounds[1]")
    R.add("InputSha",
          re.search(r"input_sha256: (\w+)", (D2 / "run_log.txt").read_text()).group(1)[:8] + "\\ldots{}",
          fraw, "results/D2/run_log.txt", "line input_sha256 (first 8 hex)")

    # -------------------------------------------------- D2 metrics (held-out)
    m = pd.read_csv(D2 / "metrics.csv")
    ho = m[(m.window == "heldout")]
    SER = {"Pzero": "P0 base", "Pone": "P1 base", "PoneD": "P1 delay1", "Ptwo": "P2 base",
           "PtwoD": "P2 delay1", "Spy": "SPY buy-and-hold", "Sone": "S1 sample (flat days = 0)",
           "PtwoFive": "P2 base net 5bp (turnover proxy)", "PtwoTen": "P2 base net 10bp (turnover proxy)",
           "PtwoDFive": "P2 delay1 net 5bp (turnover proxy)", "PtwoDTen": "P2 delay1 net 10bp (turnover proxy)",
           "Pfour": "P4 base", "Pzm": "P0 base matched-vol to P1 base (ex-post diagnostic)"}
    COL = {"Ret": "ann_return_arith", "Geo": "ann_return_geom", "Vol": "ann_vol", "Sh": "sharpe_rf0",
           "Mdd": "max_drawdown", "Inv": "share_days_invested", "TurnD": "turnover_proxy_drift_adj_annual",
           "TurnT": "turnover_proxy_target_annual", "Skew": "skew", "Kurt": "excess_kurt",
           "Best": "best_day", "Worst": "worst_day", "Beta": "beta_spy", "Corr": "corr_spy", "Nav": "terminal_nav"}
    SM = "results/D2/metrics.csv"
    for k, ser in SER.items():
        row = ho[ho.series == ser]
        assert len(row) == 1, ser
        row = row.iloc[0]
        for ck, col in COL.items():
            v = row[col]
            if pd.isna(v):
                continue
            R.add(f"Ho{k}{ck}", v, f5, SM, f"series={ser}; window=heldout; col={col}")
        if k in ("Ptwo", "PtwoD"):
            for ck, col in (("Peak", "mdd_peak"), ("Trough", "mdd_trough"), ("Recov", "mdd_recovery")):
                R.add(f"Ho{k}{ck}", row[col], fraw, SM, f"series={ser}; window=heldout; col={col}")
    p2 = ho[ho.series == "P2 base"].iloc[0]
    R.add("HoStart", p2.start, fraw, SM, "series=P2 base; col=start")
    R.add("HoEnd", p2.end, fraw, SM, "series=P2 base; col=end")
    R.add("HoDays", p2.n_days, fint, SM, "series=P2 base; col=n_days")
    R.add("HoYears", p2.n_days / 252, f2, SM, "derived: n_days/252")
    R.add("HoTurnRatioPtwo", p2.turnover_proxy_drift_adj_annual / ho[ho.series == "S1 sample (flat days = 0)"].iloc[0].turnover_proxy_drift_adj_annual,
          f5, SM, "derived: P2 drift-adj turnover / S1 same-window drift-adj turnover")

    tc = pd.read_csv(D2 / "turnover_costs.csv")
    tcr = tc[(tc.portfolio == "P2") & (tc.variant == "base")].iloc[0]
    R.add("TcRatioPtwo", tcr["ratio_turnover_proxy_drift_adj_to_sample_66.8x"], f5, "results/D2/turnover_costs.csv",
          "portfolio=P2; variant=base; col=ratio_turnover_proxy_drift_adj_to_sample_66.8x")
    ep = pd.read_csv(D2 / "episode_feb_mar2020.csv")
    dts = list(ep.date)
    R.add("HoMddTdays", dts.index(p2.mdd_trough) - dts.index(p2.mdd_peak), fint, "results/D2/episode_feb_mar2020.csv",
          "derived: row-position difference between P2 mdd_trough and mdd_peak dates in the episode file")

    # ------------------------------------------------ D1b validation / design
    d = pd.read_csv(D1B / "metrics.csv")
    DM = "results/D1b/metrics.csv"
    VS = {"Ptwo": "P2 base", "PtwoD": "P2 delay1", "Pone": "P1 base", "PoneD": "P1 delay1", "Pzero": "P0 base",
          "Spy": "SPY buy-and-hold", "Sone": "S1 sample (flat days = 0)"}
    VC = {"Ret": "ann_return_arith", "Sh": "sharpe_rf0", "Mdd": "max_drawdown", "TurnD": "turnover_proxy_drift_adj_annual", "Vol": "ann_vol"}
    for k, ser in VS.items():
        row = d[(d.series == ser) & (d.window == "validation")].iloc[0]
        for ck, col in VC.items():
            if k == "Spy" and ck == "TurnD" and pd.isna(row[col]):
                continue  # The buy-and-hold benchmark has no synthetic-leg turnover.
            R.add(f"Va{k}{ck}", row[col], f5, DM, f"series={ser}; window=validation; col={col}")
    for k in ("Ptwo", "PtwoD", "Pone", "PoneD"):  # H-d flagship rationale only (G9)
        row = d[(d.series == VS[k]) & (d.window == "design")].iloc[0]
        for ck, col in VC.items():
            R.add(f"De{k}{ck}", row[col], f5, DM, f"series={VS[k]}; window=design; col={col} (H-d rationale only)")
    vr = d[(d.series == "P2 base") & (d.window == "validation")].iloc[0]
    R.add("VaStart", vr.start, fraw, DM, "series=P2 base; window=validation; col=start")
    R.add("VaEnd", vr.end, fraw, DM, "series=P2 base; window=validation; col=end")
    R.add("VaDays", vr.n_days, fint, DM, "series=P2 base; window=validation; col=n_days")
    R.add("VaPtwoMddPeak", vr.mdd_peak, fraw, DM, "series=P2 base; window=validation; col=mdd_peak")
    R.add("VaPtwoMddTrough", vr.mdd_trough, fraw, DM, "series=P2 base; window=validation; col=mdd_trough")
    R.add("DePtwoSharpeDelta", float(d[(d.series == "P2 delay1") & (d.window == "design")].iloc[0].sharpe_rf0
          - d[(d.series == "P2 base") & (d.window == "design")].iloc[0].sharpe_rf0), f5, DM, "derived: design Sharpe P2 delay1 - P2 base")
    R.add("DePoneSharpeDelta", float(d[(d.series == "P1 delay1") & (d.window == "design")].iloc[0].sharpe_rf0
          - d[(d.series == "P1 base") & (d.window == "design")].iloc[0].sharpe_rf0), f5, DM, "derived: design Sharpe P1 delay1 - P1 base")
    R.add("VaPtwoSharpeDelta", float(vr.sharpe_rf0 * 0 + d[(d.series == "P2 delay1") & (d.window == "validation")].iloc[0].sharpe_rf0 - vr.sharpe_rf0),
          f5, DM, "derived: validation Sharpe P2 delay1 - P2 base")
    R.add("VaPoneSharpeDelta", float(d[(d.series == "P1 delay1") & (d.window == "validation")].iloc[0].sharpe_rf0
          - d[(d.series == "P1 base") & (d.window == "validation")].iloc[0].sharpe_rf0), f5, DM, "derived: validation Sharpe P1 delay1 - P1 base")

    # ----------------------------------------------------------- comparisons
    cp = pd.read_csv(D2 / "comparisons.csv")
    CM = "results/D2/comparisons.csv"

    def comp(key, test, label):
        r = cp[test(cp)]
        assert len(r) >= 1, label
        r = r.iloc[0]
        sel = f"id={r.id}; comparison={r.comparison}"
        for ck, col in (("D", "diff_sharpe"), ("Lo", "sharpe_diff_ci_lo"), ("Hi", "sharpe_diff_ci_hi"),
                        ("MddD", "mdd_diff_point"), ("MddLo", "mdd_diff_ci_lo"), ("MddHi", "mdd_diff_ci_hi"),
                        ("PosShare", "sharpe_diff_share_resamples_gt0")):
            R.add(f"{key}{ck}", r[col], f5, CM, f"{sel}; col={col}")
        return r
    r1 = comp("HbOne", lambda x: x.id == "H-b(1)", "H-b(1)")
    R.add("HbOneFactor", re.search(r"x([\d.]+)", r1.comparison).group(1), fraw, CM, f"id=H-b(1); comparison label factor")
    R.add("HbOneArithA", r1.a_ann_arith, f5, CM, "id=H-b(1); col=a_ann_arith")
    R.add("HbOneArithB", r1.b_ann_arith, f5, CM, "id=H-b(1); col=b_ann_arith")
    R.add("HbOneShA", r1.a_sharpe, f5, CM, "id=H-b(1); col=a_sharpe")
    R.add("HbOneShB", r1.b_sharpe, f5, CM, "id=H-b(1); col=b_sharpe")
    R.add("HbOneVol", r1.a_vol, f5, CM, "id=H-b(1); col=a_vol")
    comp("HbTwo", lambda x: x.id == "H-b(2)", "H-b(2)")
    comp("HbTwoDel", lambda x: x.id == "H-b(2) delay", "H-b(2) delay")
    comp("VsSpy", lambda x: x.comparison == "P2 base vs SPY", "vs SPY")
    comp("VsSone", lambda x: x.comparison == "P2 base vs S1 sample", "vs S1")
    comp("VsPzero", lambda x: x.comparison == "P2 base vs P0 base", "vs P0")
    comp("HbOneDel", lambda x: x.id == "H-b(1) delay", "H-b(1) delay")
    dt = cp[cp.id == "DT4"]
    R.add("DtFourMaxAbs", float(dt.diff_sharpe.abs().max()), f5, CM, "id=DT4; max |diff_sharpe| over all DT4 rows")
    R.add("NComps", len(cp), fint, CM, "row count")

    # ------------------------------------------------------------------ H-f
    hf = pd.read_csv(D2 / "hf_pitch_test.csv").set_index("statistic")
    HM = "results/D2/hf_pitch_test.csv"
    for k, st in (("Hf", "sharpe_rf0"), ("HfC", "ann_return_arith")):
        for tk, col in (("D", "D_point"), ("Lo", "D_ci_lo"), ("Hi", "D_ci_hi"), ("Pos", "D_share_resamples_gt0")):
            R.add(f"{k}{tk}", hf.loc[st, col], f5, HM, f"statistic={st}; col={col}")
        R.add(f"{k}DeltaOne", hf.loc[st, "delta_P1_base_minus_delay"], f5, HM, f"statistic={st}; col=delta_P1_base_minus_delay")
        R.add(f"{k}DeltaTwo", hf.loc[st, "delta_P2_base_minus_delay"], f5, HM, f"statistic={st}; col=delta_P2_base_minus_delay")
    R.add("HfVerdict", hf.loc["sharpe_rf0", "verdict"], fraw, HM, "statistic=sharpe_rf0; col=verdict")

    # -------------------------------------------------- D2 annual / attribution
    ann = pd.read_csv(D2 / "annual_returns.csv").set_index("year")
    leg = pd.read_csv(D2 / "leg_attribution_annual.csv")
    lg = leg[(leg.portfolio == "P2") & (leg.variant == "base")].set_index("year")
    LM = "results/D2/leg_attribution_annual.csv"
    for ck in ("contrib_f30", "contrib_spy", "contrib_f90", "sum_legs"):
        R.add("LegTot" + {"contrib_f30": "Fa", "contrib_spy": "Spy", "contrib_f90": "Fb", "sum_legs": "Sum"}[ck],
              lg.loc["window_total", ck], f5, LM, f"portfolio=P2; variant=base; year=window_total; col={ck}")
    R.add("LegFbTwenty", lg.loc["2020", "contrib_f90"] if "2020" in lg.index else lg.loc[2020, "contrib_f90"], f5, LM,
          "portfolio=P2; variant=base; year=2020; col=contrib_f90")
    R.add("LegFaTwenty", lg.loc["2020", "contrib_f30"] if "2020" in lg.index else lg.loc[2020, "contrib_f30"], f5, LM,
          "portfolio=P2; variant=base; year=2020; col=contrib_f30")
    R.add("AnSpyTwentytwo", float(ann.loc[2022, "SPY"]), f5, "results/D2/annual_returns.csv", "year=2022; col=SPY")
    R.add("AnPtwoTwentytwo", float(ann.loc[2022, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2022; col=P2 base")
    R.add("AnPtwoTwentythree", float(ann.loc[2023, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2023; col=P2 base")
    R.add("AnPtwoTwentyfour", float(ann.loc[2024, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2024; col=P2 base")
    R.add("AnPtwoNineteen", float(ann.loc[2019, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2019; col=P2 base")
    R.add("AnPtwoTwenty", float(ann.loc[2020, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2020; col=P2 base")
    R.add("AnPtwoTwentyone", float(ann.loc[2021, "P2 base"]), f5, "results/D2/annual_returns.csv", "year=2021; col=P2 base")
    R.add("AnPoneTwentytwo", float(ann.loc[2022, "P1 base"]), f5, "results/D2/annual_returns.csv", "year=2022; col=P1 base")
    R.add("AnPzeroTwentytwo", float(ann.loc[2022, "P0 base"]), f5, "results/D2/annual_returns.csv", "year=2022; col=P0 base")
    R.add("AnSoneTwentytwo", float(ann.loc[2022, "S1 sample"]), f5, "results/D2/annual_returns.csv", "year=2022; col=S1 sample")

    # -------------------------------------------------------- episodes (D2)
    e18 = pd.read_csv(D2 / "episode_feb2018.csv").set_index("date")
    EM = "results/D2/episode_feb2018.csv"
    for k, col in (("PtwoB", "P2_base_ret"), ("PtwoD", "P2_delay1_ret"), ("PoneB", "P1_base_ret"), ("PoneD", "P1_delay1_ret"),
                   ("PzeroB", "P0_base_ret")):
        R.add(f"EpFeb{k}", e18.loc["2018-02-05", col], f5, EM, f"date=2018-02-05; col={col}")
    e20 = pd.read_csv(D2 / "episode_feb_mar2020.csv").set_index("date")
    EM2 = "results/D2/episode_feb_mar2020.csv"
    R.add("EpMarPtwoPeak", e20.loc["2020-03-20", "P2_base_cum_ret"], f5, EM2, "date=2020-03-20; col=P2_base_cum_ret")
    R.add("EpMarPtwoTrough", e20.loc["2020-03-24", "P2_base_cum_ret"], f5, EM2, "date=2020-03-24; col=P2_base_cum_ret")

    # ------------------------------------------------------------------ D2x
    ex = pd.read_csv(D2X / "expiry_by_bucket.csv")
    XM = "results/D2x/expiry_by_bucket.csv"
    ck = pd.read_csv(D2X / "checks.csv")

    def total(win, port):
        r = ck[(ck.check == "sum_by_bucket_equals_total") & (ck.window == win) & (ck.portfolio == port)].iloc[0]
        return float(re.search(r"total=([-\d.]+)", r.detail).group(1))
    WIN = {"De": "design", "Va": "validation", "Ho": "held-out (post-run, descriptive)"}
    for w, wn in WIN.items():
        R.add(f"X{w}PtwoTotal", total(wn, "P2"), f5, "results/D2x/checks.csv",
              f"check=sum_by_bucket_equals_total; window={wn}; portfolio=P2; detail total=")
        for bk, bn in (("Z", "0-2"), ("T", "3-5")):
            r = ex[(ex.window == wn) & (ex.portfolio == "P2") & (ex.bucket == bn)].iloc[0]
            R.add(f"X{w}Ptwo{bk}Sum", r.sum_ret, f5, XM, f"window={wn}; portfolio=P2; bucket={bn}; col=sum_ret")
            R.add(f"X{w}Ptwo{bk}N", r.n_days, fint, XM, f"window={wn}; portfolio=P2; bucket={bn}; col=n_days")
            if w != "Va":  # shares quoted only where the window total is far from zero (design, held-out)
                R.add(f"X{w}Ptwo{bk}Share", r.share_of_total, f5, XM, f"window={wn}; portfolio=P2; bucket={bn}; col=share_of_total")
    for w in ("De", "Ho"):
        R.add(f"X{w}PtwoFiveShare", float(R.rows[[x['token'] for x in R.rows].index(f"X{w}PtwoZShare")]["raw"]
                                         + R.rows[[x['token'] for x in R.rows].index(f"X{w}PtwoTShare")]["raw"]), f5, XM,
              f"derived: share_of_total(0-2)+share_of_total(3-5); window={WIN[w]}; portfolio=P2")
    R.add("XHoFiveDays", (ex[(ex.window == WIN['Ho']) & (ex.portfolio == 'P2') & ex.bucket.isin(['0-2', '3-5'])].n_days.sum()) / p2.n_days,
          f3, XM, "derived: (n_days 0-2 + 3-5, held-out P2) / held-out n_days")
    R.add("XPoneHoTotal", total(WIN["Ho"], "P1"), f5, "results/D2x/checks.csv",
          "check=sum_by_bucket_equals_total; window=held-out; portfolio=P1 (shows near-zero total)")
    sl = pd.read_csv(D2X / "slope_artefact.csv")
    SM2 = "results/D2x/slope_artefact.csv"
    for w, wn in WIN.items():
        r = sl[(sl.window == wn) & (sl.bucket == "ALL")].iloc[0]
        R.add(f"Sl{w}Corr", r.corr_s_int_s_con, f5, SM2, f"window={wn}; bucket=ALL; col=corr_s_int_s_con")
        R.add(f"Sl{w}Dis", r.share_disagree, f5, SM2, f"window={wn}; bucket=ALL; col=share_disagree")
        R.add(f"Sl{w}N", r.n_disagree, fint, SM2, f"window={wn}; bucket=ALL; col=n_disagree")
    tr = pd.read_csv(D2X / "trend_by_state.csv")
    TM = "results/D2x/trend_by_state.csv"
    for w, wn in WIN.items():
        for sk, sn in (("Up", "up"), ("Dn", "down")):
            r = tr[(tr.window == wn) & (tr.portfolio == "P2") & (tr.state == sn)]
            if len(r):
                R.add(f"Tr{w}Ptwo{sk}Sh", r.iloc[0].sharpe, f5, TM, f"window={wn}; portfolio=P2; state={sn}; col=sharpe")
                R.add(f"Tr{w}Ptwo{sk}N", r.iloc[0].n_days, fint, TM, f"window={wn}; portfolio=P2; state={sn}; col=n_days")
    for w in ("De", "Ho"):
        for sk, sn in (("Up", "up"), ("Dn", "down")):
            r = tr[(tr.window == WIN[w]) & (tr.portfolio == "P1") & (tr.state == sn)].iloc[0]
            R.add(f"Tr{w}Pone{sk}Closed", r.closed_share_of_days, f5, TM, f"window={WIN[w]}; portfolio=P1; state={sn}; col=closed_share_of_days")

    # ------------------------------------------------ D1b unit checks (D1 sample)
    uc = pd.read_csv(D1B / "unit_checks.csv")
    UM = "results/D1b/unit_checks.csv"

    def ucd(prefix):
        r = uc[uc.check.str.startswith(prefix)]
        assert len(r) >= 1, prefix
        return r.iloc[0].detail
    d_ = ucd("caps:")
    R.add("UcCapF", re.search(r"f30-cap binding (\d+)", d_).group(1), fint, UM, "check=caps:...; detail f30-cap binding")
    R.add("UcCapG", re.search(r"gross-cap binding (\d+)", d_).group(1), fint, UM, "check=caps:...; detail gross-cap binding")
    d_ = ucd("D1b schedule")
    for k, pat in (("Weeks", r"week-ends (\d+)"), ("Refresh", r"refresh days (\d+)"), ("Skip", r"skipped (\d+)")):
        R.add(f"UcSch{k}", re.search(pat, d_).group(1), fint, UM, f"check=D1b schedule...; detail {pat}")
    d_ = ucd("f-point level identity")
    for t, nm in (("f30", "Fa"), ("f60", "Fm"), ("f90", "Fb")):
        R.add(f"UcLvl{nm}", re.search(rf"{t}: max err ([\d.e-]+)", d_).group(1), fsci, UM,
              f"check=f-point level identity...; detail {t} max err")
    for t, nm in (("f30w_ret", "Fa"), ("f90w_ret", "Fb")):
        d_ = ucd(f"{t} return identity")
        R.add(f"UcRet{nm}Rows", re.search(r"rows (\d+)", d_).group(1), fint, UM, f"check={t} return identity...; detail rows")
        R.add(f"UcRet{nm}Err", re.search(r"max abs err ([\d.e-]+)", d_).group(1), fsci, UM, f"check={t} return identity...; detail max abs err")
    R.add("UcAllPass", int(uc.passed.astype(str).str.lower().eq("true").sum()), fint, UM, "count passed==True")
    R.add("UcAllN", len(uc), fint, UM, "row count")

    # ------------------------------------------------------------ refit log
    rf = pd.read_csv(D2 / "refit_log.csv")
    RM = "results/D2/refit_log.csv"
    hi = rf[rf.alpha1 > 5.99]
    assert list(hi.used_for_year) == [2021, 2024], list(hi.used_for_year)
    for i, (_, r) in enumerate(hi.iterrows()):
        k = "Aone" + ("A" if i == 0 else "B")
        R.add(f"{k}Date", r.refit_date, fraw, RM, f"alpha1>5.99; col=refit_date")
        R.add(f"{k}Val", r.alpha1, lambda x: f"{x:.8f}", RM, f"refit_date={r.refit_date}; col=alpha1")
        R.add(f"{k}Year", r.used_for_year, fraw, RM, f"refit_date={r.refit_date}; col=used_for_year")
    a2 = rf[rf.alpha2 > 5.99]
    R.add("AtwoFirst", a2.refit_date.iloc[0], fraw, RM, "alpha2>5.99; first refit_date")
    R.add("AtwoLast", a2.refit_date.iloc[-1], fraw, RM, "alpha2>5.99; last refit_date")
    R.add("NRefits", len(rf), fint, RM, "row count")

    spec = (PROJECT / "SPEC.md").read_text()
    assert "from 1.05 to 0.5" in spec
    R.add("AoneOldLo", "1.05", fraw, "SPEC.md", "R2 approved (e): lower bound changed from 1.05 to 0.5 (verbatim)")

    # ----------------------------------------------------------------- Rth
    j = json.loads((PROJECT / "research/R3_code/out/r3_results.json").read_text())
    RJ = "research/R3_code/out/r3_results.json"
    dz = j["windows"]["design"]
    R.add("RthCorrBasis", dz["corr_z_basis"], f5, RJ, "windows.design.corr_z_basis")
    R.add("RthCorrSlope", dz["corr_z_slope"], f5, RJ, "windows.design.corr_z_slope")
    R.add("RthVixB", dz["vix"]["b"], f5, RJ, "windows.design.vix.b")
    R.add("RthVixT", dz["vix"]["t"], f5, RJ, "windows.design.vix.t")
    R.add("RthVixR", dz["vix"]["r2"], f5, RJ, "windows.design.vix.r2")
    R.add("RthPtwoR", dz["p2"]["r2_base"], f5, RJ, "windows.design.p2.r2_base")
    R.add("RthPtwoRz", dz["p2"]["r2_z"], f5, RJ, "windows.design.p2.r2_z")
    R.add("RthPtwoDr", dz["p2"]["dr2"], f5, RJ, "windows.design.p2.dr2")
    R.add("RthPtwoBz", dz["p2"]["b_z"], f5, RJ, "windows.design.p2.b_z")
    R.add("RthPtwoTz", dz["p2"]["t_z"], f5, RJ, "windows.design.p2.t_z")
    R.add("RthN", dz["n_corr"], fint, RJ, "windows.design.n_corr")
    ee = j["design_ex_episodes"]
    R.add("RthExVixB", ee["vix_b"], f5, RJ, "design_ex_episodes.vix_b")
    R.add("RthExVixT", ee["vix_t"], f5, RJ, "design_ex_episodes.vix_t")
    R.add("RthExBz", ee["p2_bz"], f5, RJ, "design_ex_episodes.p2_bz")
    R.add("RthExTz", ee["p2_tz"], f5, RJ, "design_ex_episodes.p2_tz")
    R.add("RthExDr", ee["p2_dr2"], f5, RJ, "design_ex_episodes.p2_dr2")
    R.add("RthTopShare", j["design_p2_top5pct_share"], f5, RJ, "design_p2_top5pct_share")
    for tag, key in (("Va", "validation (descriptive)"), ("Ho", "reused holdout (descriptive)")):
        w = j["windows"][key]
        R.add(f"Rth{tag}CorrBasis", w["corr_z_basis"], f5, RJ, f"windows.{key}.corr_z_basis")
        R.add(f"Rth{tag}CorrSlope", w["corr_z_slope"], f5, RJ, f"windows.{key}.corr_z_slope")
        R.add(f"Rth{tag}Dr", w["p2"]["dr2"], f5, RJ, f"windows.{key}.p2.dr2")
        R.add(f"Rth{tag}Tz", w["p2"]["t_z"], f5, RJ, f"windows.{key}.p2.t_z")

    # ---------------------------------------------- PROGRESS / S3 constants
    prog = (PROJECT / "PROGRESS.md").read_text()
    for k, (needle, shown) in PROGRESS_CONSTANTS.items():
        assert needle in prog, f"PROGRESS.md no longer contains {needle!r}"
        R.add(k, shown, fraw, "PROGRESS.md", f"constant; verbatim text {needle!r}")
    s3 = (PROJECT / "research/S3_memo.md").read_text()
    for k, (needle, shown) in S3_CONSTANTS.items():
        assert needle in s3, f"S3_memo.md no longer contains {needle!r}"
        R.add(k, shown, fraw, "research/S3_memo.md", f"constant; verbatim text {needle!r}")

    # ------------------------------------------------ S1 replication (results/S1)
    S1D = RES / "S1"
    rc = pd.read_csv(S1D / "reconciliation.csv")
    RCM = "results/S1/reconciliation.csv"
    ad, rj = rc.iloc[0], rc.iloc[1]
    assert ad.convention.startswith("next-row") and rj.convention.startswith("same-row")
    R.add("SoneRecN", ad.n_compared, fint, RCM, "convention=next-row (adopted); col=n_compared")
    R.add("SoneRecMax", ad.max_abs_diff, fsci, RCM, "convention=next-row (adopted); col=max_abs_diff")
    R.add("SoneRecBad", ad["n_diff_gt_1e-10"], fint, RCM, "convention=next-row (adopted); col=n_diff_gt_1e-10")
    R.add("SoneRejN", rj.n_compared, fint, RCM, "convention=same-row (rejected); col=n_compared")
    R.add("SoneRejMax", rj.max_abs_diff, f5, RCM, "convention=same-row (rejected); col=max_abs_diff")
    R.add("SoneRejBad", rj["n_diff_gt_1e-10"], fint, RCM, "convention=same-row (rejected); col=n_diff_gt_1e-10")
    ps = pd.read_csv(S1D / "performance_summary.csv").set_index("series").loc["sample (flat days = 0)"]
    PSM = "results/S1/performance_summary.csv"
    for k, col, fmt in (("Ret", "ann_return_arith", f5), ("Vol", "ann_vol", f5), ("Sh", "sharpe_rf0", f5),
                        ("Mdd", "max_drawdown", f5), ("Turn", "turnover_target_annual", f5),
                        ("Held", "pct_days_held", f5), ("GrossMax", "gross_exposure_max", f5),
                        ("Days", "n_days", fint), ("Start", "start", fraw), ("End", "end", fraw)):
        R.add(f"SoneFull{k}", ps[col], fmt, PSM, f"series=sample (flat days = 0); col={col}")
    an = pd.read_csv(S1D / "anomalies.csv")
    ANM = "results/S1/anomalies.csv"
    fa = an[an.field == "f30w_ret"]
    R.add("SoneAnNa", int(fa.value.isna().sum()), fint, ANM, "field=f30w_ret; value=NA; count")
    R.add("SoneAnZero", int((pd.to_numeric(fa.value, errors="coerce") == 0).sum()), fint, ANM, "field=f30w_ret; value=0.0; count")
    R.add("SoneAnZeroHeld", int(((pd.to_numeric(fa.value, errors="coerce") == 0) & fa.held_by_sample).sum()), fint, ANM,
          "field=f30w_ret; value=0.0; held_by_sample=True; count")
    R.add("SoneAnRows", len(an), fint, ANM, "row count")
    blank = an[an.field == "SPY_alloc/f30_alloc"].iloc[0].value
    R.add("SoneBlankRows", re.search(r"(\d+) blank", blank).group(1), fint, ANM, "field=SPY_alloc/f30_alloc; value: blank rows after first allocation")

    # ------------------------------------- forecast-based gate (R2 / D1c / D2)
    pc = cfg["pdv_config"]
    R.add("PdvLags", pc["lags"], fint, S, "pdv_config.lags")
    R.add("PdvHorizon", pc["horizon"], fint, S, "pdv_config.horizon")
    R.add("PdvEmbargo", pc["embargo"], fint, S, "pdv_config.embargo")
    R.add("PdvFirstRefit", pc["first_refit_year"], fraw, S, "pdv_config.first_refit_year")
    R.add("PdvVthreeYear", pc["v3_freeze_refit_year"], fraw, S, "pdv_config.v3_freeze_refit_year")
    R.add("PdvRvWin", pc["rv_trailing_window"], fint, S, "pdv_config.rv_trailing_window")
    R.add("PdvThrFour", pc["threshold_p4"], f5, S, "pdv_config.threshold_p4")
    R.add("PdvThrVone", pc["threshold_v1"], f5, S, "pdv_config.threshold_v1")
    c1 = pd.read_csv(RES / "D1c" / "metrics.csv")
    dc = c1[(c1.window == "design_common") & (c1.series == "P1 base")].iloc[0]
    R.add("GateDeStart", dc.start, fraw, "results/D1c/metrics.csv", "window=design_common; series=P1 base; col=start")
    R.add("GateDeEnd", dc.end, fraw, "results/D1c/metrics.csv", "window=design_common; series=P1 base; col=end")

    d5 = register_d5(R)

    bad = [r["token"] for r in R.rows if "[" not in r["token"] and not r["token"].isalpha()]
    assert not bad, f"tokens must be letters only: {bad}"
    data = dict(m=m, ho=ho, cp=cp, ann=ann, lg=lg, ex=ex, e18=e18, e20=e20, d=d, WIN=WIN, c1=c1, d5=d5)
    return R, data


# ------------------------------------------------ D5 portfolio context (retrospective, descriptive)
D5_WIN = {"De": "design", "Va": "validation", "Ho": "heldout", "Fu": "full"}
D5_W = {"Zero": 0.0, "Ten": 0.1, "Twenty": 0.2, "Thirty": 0.3}
D5_BLEND = {"Ret": "ann_return_arith", "Vol": "ann_vol", "Sh": "sharpe_rf0", "Mdd": "max_drawdown",
            "Wm": "worst_month", "Cvar": "cvar5_daily", "Dbeta": "downside_beta_monthly",
            "Beta": "beta_spy_daily", "Corr": "corr_spy_daily"}
# (condition, bucket) -> token stem
D5_BUCKETS = {("vix", "vix<15"): "VixLo", ("vix", "vix15-25"): "VixMid", ("vix", "vix>25"): "VixHi",
              ("c2", "backwardation"): "SlBack", ("c2", "mild_contango"): "SlMild",
              ("c2", "steep_contango"): "SlSteep", ("c1", "backwardation"): "BaBack",
              ("c1", "mild_contango"): "BaMild", ("c1", "steep_contango"): "BaSteep",
              ("trend21", "up"): "TrUp", ("trend21", "down"): "TrDown",
              ("vvix", "above"): "VvAbove", ("vvix", "below"): "VvBelow", ("vvix", "unassigned"): "VvNone"}
D5_MECH = {"calendar 2017": "Seventeen", "Feb 2018": "Feb", "COVID": "Covid"}


def register_d5(R: Registry) -> dict:
    """Register the D5 portfolio-context numbers (results/D5_context, retrospective and descriptive)."""
    root = RES / "D5_context"
    src = lambda name: f"results/D5_context/{name}"  # noqa: E731
    bm = pd.read_csv(root / "blends_monthly.csv")
    assert (bm.rebalance == "monthly").all()
    for wk, win in D5_WIN.items():
        for wn, w in D5_W.items():
            r = bm[(bm.window == win) & ((bm.w - w).abs() < 1e-12)]
            assert len(r) == 1, (win, w)
            r = r.iloc[0]
            for mk, col in D5_BLEND.items():
                R.add(f"Bl{wk}{wn}{mk}", r[col], f5, src("blends_monthly.csv"),
                      f"rebalance=monthly; window={win}; w={w:.2f}; col={col}")
    bt = pd.read_csv(root / "bootstrap_blend20_vs_spy.csv").set_index("window")
    for wk, win in D5_WIN.items():
        for k, col in (("D", "sharpe_diff_point"), ("Lo", "ci_lo"), ("Hi", "ci_hi"), ("Pos", "share_gt0")):
            R.add(f"Bs{wk}{k}", bt.at[win, col], f5, src("bootstrap_blend20_vs_spy.csv"), f"window={win}; col={col}")
    R.add("BsSeed", bt["seed"].iloc[0], fraw, src("bootstrap_blend20_vs_spy.csv"), "col=seed")

    ep = pd.read_csv(root / "stress_episodes.csv")
    ES = src("stress_episodes.csv")
    R.add("StN", len(ep), fint, ES, "row count")
    R.add("StNLess", int((ep.p2_ret > ep.spy_ret).sum()), fint, ES, "count p2_ret > spy_ret")
    R.add("StNPos", int((ep.p2_ret > 0).sum()), fint, ES, "count p2_ret > 0")
    R.add("StNShallow", int((ep.blend20_maxdd > ep.spy_maxdd).sum()), fint, ES, "count blend20_maxdd > spy_maxdd")
    vm = ep[ep.episode == "Volmageddon"].iloc[0]
    for k, col in (("Ptwo", "p2_ret"), ("Spy", "spy_ret"), ("Blend", "blend20_ret")):
        R.add(f"StVolm{k}", vm[col], f5, ES, f"episode=Volmageddon; col={col}")
    cv = ep[ep.episode == "COVID"].iloc[0]
    for k, col in (("Ptwo", "p2_ret"), ("Spy", "spy_ret"), ("Blend", "blend20_ret")):
        R.add(f"StCovid{k}", cv[col], f5, ES, f"episode=COVID; col={col}")

    wd = pd.read_csv(root / "worst_decile_months.csv").set_index("window")
    for wk, win in D5_WIN.items():
        R.add(f"Wd{wk}Worst", wd.at[win, "p2_mean_worst"], f5, src("worst_decile_months.csv"), f"window={win}; col=p2_mean_worst")
        R.add(f"Wd{wk}Other", wd.at[win, "p2_mean_other"], f5, src("worst_decile_months.csv"), f"window={win}; col=p2_mean_other")
        R.add(f"Wd{wk}K", wd.at[win, "k_worst"], fint, src("worst_decile_months.csv"), f"window={win}; col=k_worst")

    cd = pd.read_csv(root / "conditions.csv")
    CS = src("conditions.csv")
    for (cond, bucket), stem in D5_BUCKETS.items():
        for wk, win in D5_WIN.items():
            r = cd[(cd.condition == cond) & (cd.bucket == bucket) & (cd.window == win)]
            assert len(r) == 1, (cond, bucket, win)
            r = r.iloc[0]
            if r.n_days == 0:
                continue
            sel = f"condition={cond}; bucket={bucket}; window={win}"
            R.add(f"Cd{wk}{stem}Mean", r.ann_mean, f5, CS, f"{sel}; col=ann_mean")
            R.add(f"Cd{wk}{stem}T", r.nw_t_5lag, f2, CS, f"{sel}; col=nw_t_5lag")
            R.add(f"Cd{wk}{stem}Share", r.share_days, f3, CS, f"{sel}; col=share_days")
            R.add(f"Cd{wk}{stem}N", r.n_days, fint, CS, f"{sel}; col=n_days")
            R.add(f"Cd{wk}{stem}Pp", r.sum_ret_pp, f2, CS, f"{sel}; col=sum_ret_pp")

    cut = json.loads((root / "conditions_cutoffs.json").read_text())
    CJ = src("conditions_cutoffs.json")
    R.add("CutVixLo", cut["vix"]["edges"][0], lambda x: f"{x:g}", CJ, "vix.edges[0]")
    R.add("CutVixHi", cut["vix"]["edges"][1], lambda x: f"{x:g}", CJ, "vix.edges[1]")
    R.add("CutSlope", cut["c2"]["edges"][1], f2, CJ, "c2.edges[1]")
    R.add("CutBasis", cut["c1"]["edges"][1], f2, CJ, "c1.edges[1]")
    R.add("CutVvixObs", cut["vvix"]["min_obs"], fint, CJ, "vvix.min_obs")
    R.add("CutNwLags", cut["nw_lags"], fint, CJ, "nw_lags")
    R.add("CutTrendDays", re.search(r"t-(\d+)", cut["trend21"]["def"]).group(1), fraw, CJ, "trend21.def lag")

    mc = pd.read_csv(root / "mechanism_legs.csv").set_index("period")
    MS = src("mechanism_legs.csv")
    for period, stem in D5_MECH.items():
        for k, col in (("Fa", "f30_leg_pp"), ("Fb", "f90_leg_pp"), ("Spy", "spy_leg_pp"), ("Net", "p2_sum_ret_pp")):
            R.add(f"Mc{stem}{k}", mc.at[period, col], f2, MS, f"period={period}; col={col} (percentage points)")
        R.add(f"Mc{stem}Vix", mc.at[period, "state_VIX"], f2, MS, f"period={period}; col=state_VIX")
        R.add(f"Mc{stem}FbW", mc.at[period, "mean_w_f90"], f3, MS, f"period={period}; col=mean_w_f90")
    return dict(bm=bm, bt=bt, ep=ep, wd=wd, cd=cd, mc=mc)


def fig_conditions(out: Path, figsize=(4.4, 2.8), fs=7.5):
    """P2 annualized mean return by market-condition bucket, full sample and 2019-2024 (descriptive)."""
    setup_mpl(fs)
    cd = pd.read_csv(RES / "D5_context" / "conditions.csv")
    rows = [("vix", "vix<15", "VIX < 15"), ("vix", "vix15-25", "VIX 15–25"), ("vix", "vix>25", "VIX > 25"),
            ("c2", "steep_contango", "Steep contango"), ("c2", "mild_contango", "Mild contango"),
            ("c2", "backwardation", "Inverted curve"),
            ("vvix", "below", "VVIX below median"), ("vvix", "above", "VVIX above median")]
    wins = [("full", "2007–May 2024", "0.6" if MONO else "0.62"), ("heldout", "2019–May 2024", ACCENT)]
    fig, ax = plt.subplots(figsize=figsize)
    y = np.arange(len(rows))[::-1].astype(float)
    for i, (win, lab, colr) in enumerate(wins):
        vals = [100 * cd[(cd.condition == c) & (cd.bucket == b) & (cd.window == win)].ann_mean.iloc[0] for c, b, _ in rows]
        ax.barh(y + (0.2 if i == 0 else -0.2), vals, 0.38, color=colr, label=lab)
    ax.set_yticks(y, [r[2] for r in rows])
    ax.axvline(0, color="k", lw=0.6)
    for yy in (2.5, 4.5):
        ax.axhline(y[0] - yy, color="0.8", lw=0.5)
    ax.set_xlabel("P2 annualized mean return (%), by state at the prior close")
    ax.grid(axis="x", alpha=0.25, lw=0.4)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


# ------------------------------------------------------------------ figures
def setup_mpl(base=None):
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["DejaVu Serif"], "mathtext.fontset": "cm",
        "pdf.fonttype": 42, "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8,
        "legend.fontsize": 7.5, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
        "lines.linewidth": 1.0, "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
    })
    if base:
        plt.rcParams.update({"font.size": base, "axes.titlesize": base, "axes.labelsize": base,
                             "legend.fontsize": base - 0.5, "xtick.labelsize": base, "ytick.labelsize": base})


def fig_nav_dd(out: Path, figsize=(6.9, 2.7)):
    """Held-out cumulative NAV and drawdown for P2, P1, P0, S1 sample, SPY."""
    setup_mpl()
    dp = pd.read_csv(D2 / "daily_paired_heldout.csv", parse_dates=["date"]).set_index("date")
    series = {"P2 base (flagship)": ("P2_base_ret", ACCENT, "-", 1.7), "P1 base": ("P1_base_ret", "0.35", "--", 1.0),
              "P0 base": ("P0_base_ret", "0.55", ":", 1.0), "S1 sample (secondary)": ("S1_sample_ret", ALT, "-." if MONO else "-", 0.9),
              "SPY": ("spy_ret", "0.75", "-", 0.9)}
    fig, (a1, a2) = plt.subplots(1, 2, figsize=figsize)
    for lab, (col, colr, ls, lw) in series.items():
        nav = (1 + dp[col]).cumprod()
        nav = pd.concat([pd.Series([1.0], index=[dp.index[0] - pd.Timedelta(days=1)]), nav])
        a1.plot(nav.index, nav.values, label=lab, color=colr, ls=ls, lw=lw)
        a2.plot(nav.index, 100 * (nav / nav.cummax() - 1), color=colr, ls=ls, lw=lw)
    a1.set_title("Cumulative NAV (start = 1)")
    a2.set_title("Drawdown (%)")
    a1.legend(frameon=False, loc="upper left", fontsize=6.8)
    for a in (a1, a2):
        a.grid(alpha=0.25, lw=0.4)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_annual_legs(out: Path, figsize=(6.9, 2.6)):
    setup_mpl()
    ann = pd.read_csv(D2 / "annual_returns.csv").set_index("year")
    leg = pd.read_csv(D2 / "leg_attribution_annual.csv")
    lg = leg[(leg.portfolio == "P2") & (leg.variant == "base") & (leg.year.astype(str) != "window_total")]
    lg = lg.assign(year=lg.year.astype(int)).set_index("year")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=figsize)
    cols = {"P2 base": ACCENT, "P1 base": "0.5" if MONO else "0.45", "SPY": "0.8" if MONO else "0.75"}
    x = np.arange(len(ann))
    w = 0.27
    for i, (c, colr) in enumerate(cols.items()):
        a1.bar(x + (i - 1) * w, 100 * ann[c], w, color=colr, label=c.replace(" base", ""))
    a1.set_xticks(x, [str(y) for y in ann.index])
    a1.set_title("Calendar-year return (%), held-out")
    a1.axhline(0, color="k", lw=0.5)
    a1.set_ylim(top=1.25 * 100 * ann[list(cols)].values.max())
    a1.legend(frameon=False, ncol=3, loc="upper right")
    bot_p = np.zeros(len(lg)); bot_n = np.zeros(len(lg))
    for col, lab, colr in (("contrib_f30", "short f30", ACCENT), ("contrib_f90", "long f90", ALT), ("contrib_spy", "SPY hedge", "0.85" if MONO else "0.6")):
        v = 100 * lg[col].values
        bot = np.where(v >= 0, bot_p, bot_n)
        a2.bar(np.arange(len(lg)), v, 0.6, bottom=bot, color=colr, label=lab)
        bot_p = bot_p + np.where(v >= 0, v, 0); bot_n = bot_n + np.where(v < 0, v, 0)
    a2.set_xticks(np.arange(len(lg)), [str(y) for y in lg.index])
    a2.axhline(0, color="k", lw=0.5)
    a2.set_title("P2 contributions (sum of daily returns, pp)")
    a2.set_ylim(top=1.3 * a2.get_ylim()[1])
    a2.legend(frameon=False, ncol=3, fontsize=6.8, loc="upper right")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_expiry(out: Path, figsize=(6.9, 2.4)):
    setup_mpl()
    ex = pd.read_csv(D2X / "expiry_by_bucket.csv")
    ex = ex[ex.portfolio == "P2"]
    wins = [("design", "Design"), ("validation", "Validation 2017-18"), ("held-out (post-run, descriptive)", "Held-out (post-run)")]
    fig, axs = plt.subplots(1, 3, figsize=figsize, sharey=True)
    for ax, (w, lab) in zip(axs, wins):
        r = ex[ex.window == w]
        colors = [ACCENT if v >= 0 else ALT for v in r.sum_ret]
        ax.bar(r.bucket, r.sum_ret, color=colors, edgecolor="black" if MONO else None, linewidth=0.4)
        ax.axhline(0, color="k", lw=0.5)
        ax.set_title(lab, fontsize=8)
        ax.set_xlabel("trading days to F1 expiry", fontsize=7)
        ax.tick_params(axis="x", labelsize=6)
    axs[0].set_ylabel("P2 sum of daily returns")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_forest(out: Path, figsize=(6.9, 2.5), fs=None, short=False):
    setup_mpl(fs)
    cp = pd.read_csv(D2 / "comparisons.csv")
    hf = pd.read_csv(D2 / "hf_pitch_test.csv").set_index("statistic")
    rows = []
    def g(f):
        r = cp[f].iloc[0]
        return r.diff_sharpe, r.sharpe_diff_ci_lo, r.sharpe_diff_ci_hi
    rows.append(("Gate vs matched ungated" if short else "Test 1: inversion gate vs matched ungated (primary)", *g(cp.id == "H-b(1)")))
    rows.append(("Spread vs gate" if short else "Test 2: calendar spread vs inversion gate (primary)", *g(cp.id == "H-b(2)")))
    rows.append(("Delay test" if short else "Delay test: $D=\\Delta_{P1}-\\Delta_{P2}$ (pre-registered)", hf.loc["sharpe_rf0", "D_point"], hf.loc["sharpe_rf0", "D_ci_lo"], hf.loc["sharpe_rf0", "D_ci_hi"]))
    rows.append(("Spread vs SPY" if short else "P2 vs SPY (secondary)", *g(cp.comparison == "P2 base vs SPY")))
    rows.append(("Spread vs sample" if short else "P2 vs supplied sample S1 (secondary)", *g(cp.comparison == "P2 base vs S1 sample")))
    fig, ax = plt.subplots(figsize=figsize)
    for i, (lab, d, lo, hi) in enumerate(rows[::-1]):
        ax.plot([lo, hi], [i, i], color=ACCENT, lw=1.6)
        ax.plot([d], [i], "o", color=ACCENT, ms=4)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]], fontsize=fs or 7.5)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlabel("Sharpe difference, point and 95% CI" if short else "Sharpe difference, point and 95% stationary-bootstrap CI (held-out)")
    ax.grid(axis="x", alpha=0.25, lw=0.4)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_episodes(out: Path, figsize=(6.9, 2.4)):
    setup_mpl()
    e18 = pd.read_csv(D2 / "episode_feb2018.csv", parse_dates=["date"]).set_index("date")
    e20 = pd.read_csv(D2 / "episode_feb_mar2020.csv", parse_dates=["date"]).set_index("date")
    fig, axs = plt.subplots(1, 2, figsize=figsize)
    for ax, e, ttl in ((axs[0], e18, "Feb 2018 (validation window)"), (axs[1], e20, "Feb-Mar 2020 (held-out)")):
        for lab, col, colr, ls in (("P2 base", "P2_base_cum_ret", ACCENT, "-"), ("P1 base", "P1_base_cum_ret", "0.35", "--"),
                                   ("P1 delay", "P1_delay1_cum_ret", ALT, "-."), ("P0 base", "P0_base_cum_ret", "0.6", ":")):
            ax.plot(e.index, 100 * e[col], label=lab, color=colr, ls=ls)
        ax.set_title(ttl)
        ax.axhline(0, color="k", lw=0.4)
        import matplotlib.dates as mdates
        loc = mdates.AutoDateLocator(minticks=3, maxticks=5)
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    axs[0].set_ylabel("cumulative return (%)")
    axs[0].legend(frameon=False, fontsize=6.8)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def fig_expiry_grouped(out: Path, figsize=(4.3, 2.7), fs=7.5):
    """Single panel: P2 sum of daily returns by expiry bucket, three windows side by side."""
    setup_mpl(fs)
    ex = pd.read_csv(D2X / "expiry_by_bucket.csv")
    ex = ex[ex.portfolio == "P2"]
    wins = [("design", "Design", "0.65"), ("validation", "Validation", ALT),
            ("held-out (post-run, descriptive)", "Held-out", ACCENT)]
    fig, ax = plt.subplots(figsize=figsize)
    buckets = list(ex[ex.window == "design"].bucket)
    x = np.arange(len(buckets))
    for i, (w, lab, colr) in enumerate(wins):
        r = ex[ex.window == w].set_index("bucket").loc[buckets]
        ax.bar(x + (i - 1) * 0.27, r.sum_ret.values, 0.27, color=colr, label=lab)
    ax.set_xticks(x, buckets)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("trading days to F1 expiry")
    ax.set_ylabel("P2 sum of daily returns")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25, lw=0.4)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)

"""D5 portfolio context (D5a) and market conditions (D5b) for the flagship P2. RETROSPECTIVE, DESCRIPTIVE.

SPEC.md section "D5 portfolio context and market conditions". No strategy is rerun: only archived daily P2 returns
(D1b design/validation, D2 held-out), archived reconstructed leg returns and the course workbook are read. Nothing
here selects, gates or filters P2. The held-out window is already spent.

Run from project/:  $HOME/.venvs/sys-inv/bin/python src/diagnostics/d5_context.py
Writes only results/D5_context/.

Conventions fixed in this script (written to NOTES.md and conditions_cutoffs.json):
- Timing: the state of row i is the workbook state at row i's decision_date (close t); it is paired with row i's
  `ret` (earned t -> t+1). decision_date is checked to be the previous workbook session for every row.
- Monthly blend: weights are reset to (1-w, w) at the start of the first trading day of each calendar month (so
  that day's return is earned at target) and drift with the two sleeves' NAVs inside the month. The first window
  day (2007-07-06) also starts at target. Daily blend: (1-w)*spy + w*p2 each day.
- Drawdowns: NAV = 1 before the window's (episode's) first return. Monthly returns compound daily returns inside a
  calendar month and inside the window (the design window's first month, July 2007, is partial).
- CVaR 5%: mean of the k = ceil(0.05*n) lowest daily returns. Worst-decile months: the k = ceil(0.10*N) months with
  the lowest SPY return in the window (ties broken by date order).
- Beta / correlation: daily, sample covariance (ddof 1). Downside beta: OLS slope (with intercept) of monthly blend
  on monthly SPY over months with SPY < 0.
- Newey-West t: bucket's daily returns in time order as one series, Bartlett weights 1 - l/6, l = 1..5,
  autocovariances divided by n, t = mean / sqrt(S/n).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # do not write __pycache__ into src/strategy (frozen tree)

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import platform  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "src"))
from strategy import bootstrap as bs  # noqa: E402  (read-only import; H-c implementation used by D2)

LABEL = "retrospective, descriptive"
OUT = PROJECT / "results" / "D5_context"
RES = PROJECT / "results"
ANN = 252
FMT = "%.10f"
WEIGHTS = [0.0, 0.10, 0.20, 0.30]

WINDOWS = {  # SPEC D5 "Windows"
    "design": ("2007-07-06", "2016-12-30"),
    "validation": ("2017-01-03", "2018-12-31"),
    "heldout": ("2019-01-02", "2024-05-31"),
    "full": ("2007-07-06", "2024-05-31"),
}
EPISODES = [  # SPEC D5 stress episodes (calendar dates fixed in the spec)
    ("GFC", "2008-09-01", "2008-11-28"),
    ("US downgrade", "2011-08-01", "2011-08-31"),
    ("China deval", "2015-08-10", "2015-08-31"),
    ("Volmageddon", "2018-01-29", "2018-02-28"),
    ("Q4 2018", "2018-10-01", "2018-12-24"),
    ("COVID", "2020-02-19", "2020-03-23"),
    ("2022 bear", "2022-01-03", "2022-10-12"),
]
MECH = [  # SPEC D5 mechanism periods
    ("calendar 2017", "2017-01-01", "2017-12-31"),
    ("Feb 2018", "2018-01-29", "2018-02-28"),
    ("COVID", "2020-02-19", "2020-03-31"),
]
CUTOFFS = {  # SPEC D5b, fixed before data inspection
    "vix": {"edges": [15, 25], "labels": ["vix<15", "vix15-25", "vix>25"],
            "rule": "<15 low; 15 <= VIX <= 25 mid; >25 high"},
    "c1": {"def": "f30/VIX - 1", "edges": [0.0, 0.10], "labels": ["backwardation", "mild_contango", "steep_contango"],
           "rule": "<0 backwardation; [0, 0.10) mild; >= 0.10 steep"},
    "c2": {"def": "f90/f30 - 1", "edges": [0.0, 0.05], "labels": ["backwardation", "mild_contango", "steep_contango"],
           "rule": "<0 backwardation; [0, 0.05) mild; >= 0.05 steep"},
    "trend21": {"def": "SPY_t / SPY_{t-21} - 1 (workbook rows)", "labels": ["down", "up"], "rule": "<0 down; >=0 up"},
    "vvix": {"def": "VVIX_t vs median of workbook VVIX on dates <= t", "min_obs": 252,
             "labels": ["below", "above", "unassigned"],
             "rule": "> median above; <= median below (tie below); fewer than 252 obs unassigned"},
    "nw_lags": 5, "cvar_q": 0.05, "worst_decile_q": 0.10,
    "bootstrap": bs.BootConfig().as_dict(),
}

checks = []


def chk(name, ok, detail):
    checks.append({"check": name, "result": "PASS" if bool(ok) else "FAIL", "detail": detail, "label": LABEL})


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------ inputs
F_DES = RES / "D1b" / "daily_returns_weights_design.csv"
F_VAL = RES / "D1b" / "daily_returns_weights_validation.csv"
F_HO = RES / "D2" / "daily_long_heldout.csv"
F_PAIR = RES / "D2" / "daily_paired_heldout.csv"
F_IDES = RES / "D1b" / "inputs_design.csv"
F_IVAL = RES / "D1b" / "inputs_validation.csv"
F_WB = PROJECT / "project.data.xlsx"
INPUTS = [F_DES, F_VAL, F_HO, F_PAIR, F_IDES, F_IVAL, F_WB, PROJECT / "SPEC.md",
          PROJECT / "src" / "strategy" / "bootstrap.py",
          PROJECT / "research" / "D5_review" / "frozen_hashes_before.txt"]
hash_before = {p: sha(p) for p in INPUTS}


def load_p2(path):
    d = pd.read_csv(path, parse_dates=["date", "decision_date"])
    return d[(d.portfolio == "P2") & (d.variant == "base") & (d.data == "recon")].reset_index(drop=True)


src = {"design": load_p2(F_DES), "validation": load_p2(F_VAL), "heldout": load_p2(F_HO)}
legs_des = pd.read_csv(F_IDES, parse_dates=["date"]).rename(
    columns={"spy_ret": "spy_ret_driver", "f30w_ret_base": "r_f30", "f90w_ret_base": "r_f90"})
legs_val = pd.read_csv(F_IVAL, parse_dates=["date"]).rename(
    columns={"spy_ret": "spy_ret_driver", "f30w_ret_base": "r_f30", "f90w_ret_base": "r_f90"})
pair = pd.read_csv(F_PAIR, parse_dates=["date"])
legs_ho = pair.rename(columns={"spy_ret": "spy_ret_driver", "f30w_ret_recon": "r_f30", "f90w_ret_recon": "r_f90"})
legcols = ["date", "spy_ret_driver", "r_f30", "r_f90"]
legs = pd.concat([legs_des[legcols], legs_val[legcols], legs_ho[legcols]], ignore_index=True)

wb = pd.read_excel(F_WB, sheet_name="project.data")
wb = wb[["Date", "SPY", "VIX", "VVIX", "f30", "f90"]].rename(columns={"Date": "date"})
wb = wb.sort_values("date").reset_index(drop=True)
assert wb.date.is_unique
wb["spy_ret_wb"] = wb.SPY.pct_change()

# ------------------------------------------------------------------ state variables (information <= t only)
wb["c1"] = wb.f30 / wb.VIX - 1.0
wb["c2"] = wb.f90 / wb.f30 - 1.0
wb["trend21"] = wb.SPY / wb.SPY.shift(21) - 1.0
wb["vvix_n_obs"] = np.arange(1, len(wb) + 1)
wb["vvix_exp_median"] = wb.VVIX.expanding(min_periods=1).median()  # dates <= t (row t included)
wb.loc[wb.vvix_n_obs < 252, "vvix_exp_median"] = np.nan


def lab_vix(v):
    return np.where(v < 15, "vix<15", np.where(v <= 25, "vix15-25", "vix>25"))


def lab_3(x, hi):
    return np.where(x < 0, "backwardation", np.where(x < hi, "mild_contango", "steep_contango"))


def lab_trend(x):
    return np.where(np.isnan(x), "unassigned", np.where(x < 0, "down", "up"))


def lab_vvix(v, med):
    return np.where(np.isnan(med), "unassigned", np.where(v > med, "above", "below"))


def add_labels(df):
    df = df.copy()
    df["b_vix"] = lab_vix(df.VIX.to_numpy())
    df["b_c1"] = lab_3(df.c1.to_numpy(), 0.10)
    df["b_c2"] = lab_3(df.c2.to_numpy(), 0.05)
    df["b_trend21"] = lab_trend(df.trend21.to_numpy())
    df["b_vvix"] = lab_vvix(df.VVIX.to_numpy(), df.vvix_exp_median.to_numpy())
    return df


wb = add_labels(wb)
STATE = ["VIX", "VVIX", "f30", "f90", "c1", "c2", "trend21", "vvix_exp_median", "vvix_n_obs"]
BUCK = ["b_vix", "b_c1", "b_c2", "b_trend21", "b_vvix"]

# ------------------------------------------------------------------ stitch
parts = []
for win, d in src.items():
    lo, hi = WINDOWS[win]
    inwin = (d.date >= lo) & (d.date <= hi)
    chk(f"stitch: every {win} source row lies in the {win} window ({lo}..{hi})", inwin.all(),
        f"{len(d)} rows, {d.date.min().date()}..{d.date.max().date()}")
    parts.append(d.assign(window=win))
S = pd.concat(parts, ignore_index=True)
S = S.merge(legs, on="date", how="left", validate="one_to_one")
S = S.merge(wb[["date", "spy_ret_wb"]], on="date", how="left", validate="one_to_one")
st = wb[["date"] + STATE + BUCK].rename(columns={"date": "decision_date"})
S = S.merge(st, on="decision_date", how="left", validate="many_to_one")
S = S.rename(columns={"ret": "p2_ret", "spy_ret_wb": "spy_ret"})
S["c_spy"] = S.w_spy * S.spy_ret_driver
S["c_f30"] = S.w_f30 * S.r_f30
S["c_f90"] = S.w_f90 * S.r_f90
S["leg_resid"] = S.c_spy + S.c_f30 + S.c_f90 - S.p2_ret
n = len(S)

# ---- stitch checks
for win, d in src.items():
    s = S[S.window == win].reset_index(drop=True)
    same = (len(s) == len(d) and (s.date.values == d.date.values).all()
            and (s.decision_date.values == d.decision_date.values).all()
            and all((s[c].to_numpy() == d[c].to_numpy()).all() for c in ["w_spy", "w_f30", "w_f90"])
            and (s.p2_ret.to_numpy() == d.ret.to_numpy()).all())
    chk(f"stitch: {win} P2 ret, weights, dates exactly equal the source CSV", same, f"{len(s)} rows")
chk("stitch: row counts 2391 / 503 / 1363 (total 4257)",
    [len(src[k]) for k in src] == [2391, 503, 1363] and n == 4257, f"{[len(src[k]) for k in src]}, total {n}")
chk("stitch: dates unique and strictly increasing", S.date.is_unique and S.date.is_monotonic_increasing,
    f"{S.date.min().date()}..{S.date.max().date()}")
wb_seg = wb.date[(wb.date >= WINDOWS["full"][0]) & (wb.date <= WINDOWS["full"][1])]
chk("stitch: no missing dates (stitched dates == workbook trading dates 2007-07-06..2024-05-31)",
    len(wb_seg) == n and (wb_seg.to_numpy() == S.date.to_numpy()).all(), f"workbook {len(wb_seg)}, stitched {n}")
chk("stitch: no NaN in P2 ret, weights, workbook SPY return or leg returns",
    S[["p2_ret", "w_spy", "w_f30", "w_f90", "spy_ret", "spy_ret_driver", "r_f30", "r_f90"]].notna().all().all(), "")

# ---- timing checks
chk("timing: decision_date < date on every row", (S.decision_date < S.date).all(), f"{n} rows")
pos_d = pd.Index(wb.date).get_indexer(S.date)
pos_t = pd.Index(wb.date).get_indexer(S.decision_date)
chk("timing: decision_date is the previous workbook session on every row (t+1 = next session)",
    (pos_t >= 0).all() and (pos_d - pos_t == 1).all(), f"min gap {(pos_d - pos_t).min()}, max {(pos_d - pos_t).max()}")
# independent recomputation of labels from raw workbook values at the decision date (dict lookup, not merge)
raw = wb.set_index("date")[["SPY", "VIX", "VVIX", "f30", "f90"]]
spy_arr, vv_arr = wb.SPY.to_numpy(), wb.VVIX.to_numpy()
mism = {b: 0 for b in BUCK}
for i, t in enumerate(S.decision_date):
    p = pos_t[i]
    vix, f30, f90 = raw.at[t, "VIX"], raw.at[t, "f30"], raw.at[t, "f90"]
    c1, c2 = f30 / vix - 1, f90 / f30 - 1
    tr = spy_arr[p] / spy_arr[p - 21] - 1 if p >= 21 else np.nan
    med = float(np.median(vv_arr[:p + 1])) if p + 1 >= 252 else np.nan   # brute force, dates <= t only
    exp = {"b_vix": "vix<15" if vix < 15 else ("vix15-25" if vix <= 25 else "vix>25"),
           "b_c1": "backwardation" if c1 < 0 else ("mild_contango" if c1 < 0.10 else "steep_contango"),
           "b_c2": "backwardation" if c2 < 0 else ("mild_contango" if c2 < 0.05 else "steep_contango"),
           "b_trend21": "unassigned" if np.isnan(tr) else ("down" if tr < 0 else "up"),
           "b_vvix": "unassigned" if np.isnan(med) else ("above" if raw.at[t, "VVIX"] > med else "below")}
    for b in BUCK:
        mism[b] += exp[b] != S.at[i, b]
chk("timing: every row's bucket labels equal labels recomputed by brute force from raw workbook values at its "
    "decision_date (VVIX median = np.median of VVIX on workbook rows <= t)", sum(mism.values()) == 0, json.dumps(mism))
# truncation test: rebuild state from a workbook truncated at t; labels at t must not change (no look-ahead)
trunc_bad = 0
for cut in ["2008-01-02", "2011-08-08", "2018-02-05", "2020-03-16", "2024-05-30"]:
    w2 = wb[wb.date <= cut][["date", "SPY", "VIX", "VVIX", "f30", "f90"]].copy()
    w2["c1"] = w2.f30 / w2.VIX - 1
    w2["c2"] = w2.f90 / w2.f30 - 1
    w2["trend21"] = w2.SPY / w2.SPY.shift(21) - 1
    w2["vvix_n_obs"] = np.arange(1, len(w2) + 1)
    w2["vvix_exp_median"] = w2.VVIX.expanding().median()
    w2.loc[w2.vvix_n_obs < 252, "vvix_exp_median"] = np.nan
    w2 = add_labels(w2)
    a, b = w2.set_index("date").loc[cut, BUCK], wb.set_index("date").loc[cut, BUCK]
    trunc_bad += int((a != b).sum())
chk("timing: labels at t computed from a workbook truncated at t equal the full-sample labels (5 test dates)",
    trunc_bad == 0, f"mismatches {trunc_bad}")
first_vvix = S.loc[S.b_vvix != "unassigned", "decision_date"].min()
chk("timing: VVIX bucket unassigned until the 252nd workbook observation",
    (wb.loc[wb.vvix_n_obs < 252, "b_vvix"] == "unassigned").all()
    and (wb.loc[wb.vvix_n_obs >= 252, "b_vvix"] != "unassigned").all(),
    f"first assigned decision_date {first_vvix.date()}; unassigned P2 rows {(S.b_vvix == 'unassigned').sum()}")

# ---- SPY and leg reconciliation
ho = S.window == "heldout"
pm = S[ho].merge(pair[["date", "spy_ret"]].rename(columns={"spy_ret": "spy_pair"}), on="date")
d_spy = (pm.spy_ret - pm.spy_pair).abs().max()
chk("SPY: workbook close-to-close pct change vs D2 daily_paired_heldout spy_ret (held-out; archive stored at 10 dp, "
    "tolerance 1e-10)", d_spy < 1e-10, f"max abs diff {d_spy:.3e} over {len(pm)} dates")
d_spy_all = (S.spy_ret - S.spy_ret_driver).abs().max()
chk("SPY: workbook pct change vs driver SPY return (D1b inputs + D2 paired), all windows (tolerance 1e-10)",
    d_spy_all < 1e-10, f"max abs diff {d_spy_all:.3e} over {n} dates")
for win in ["design", "validation", "heldout"]:
    r = S.loc[S.window == win, "leg_resid"].abs().max()
    chk(f"legs: w_spy*r_spy + w_f30*r_f30 + w_f90*r_f90 reproduces ret within 1e-10 ({win}; driver leg returns: "
        f"{'D1b inputs f*_ret_base' if win != 'heldout' else 'D2 paired f*_ret_recon'})", r < 1e-10,
        f"max abs residual {r:.3e}")


# ------------------------------------------------------------------ metric helpers
def mdd(x):
    nav = np.concatenate([[1.0], np.cumprod(1.0 + np.asarray(x, float))])
    return float((nav / np.maximum.accumulate(nav) - 1.0).min())


def comp(x):
    return float(np.prod(1.0 + np.asarray(x, float)) - 1.0)


def monthly(dates, x):
    s = pd.Series(np.asarray(x, float), index=pd.DatetimeIndex(dates))
    return s.groupby(s.index.to_period("M")).apply(lambda v: np.prod(1 + v) - 1)


def cvar(x, q=0.05):
    x = np.sort(np.asarray(x, float))
    return float(x[:math.ceil(q * len(x))].mean())


def beta(y, x):
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.cov(y, x, ddof=1)[0, 1] / np.var(x, ddof=1))


def nw_t(x, lags=5):
    x = np.asarray(x, float)
    m = len(x)
    if m < lags + 2:
        return np.nan
    e = x - x.mean()
    s = e @ e / m
    for l in range(1, lags + 1):
        s += 2 * (1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / m
    return float(x.mean() / np.sqrt(s / m))


# ------------------------------------------------------------------ D5a blends
def blend_monthly(dates, spy, p2, w):
    """Target (1-w, w) at the start of each calendar month's first trading day, sleeves drift inside the month."""
    per = pd.DatetimeIndex(dates).to_period("M").to_numpy()
    out = np.empty(len(spy))
    a, b = 1.0 - w, w
    for i in range(len(spy)):
        if i == 0 or per[i] != per[i - 1]:
            a, b = 1.0 - w, w                    # reset to target (NAV normalized to 1)
        v0 = a + b
        a, b = a * (1 + spy[i]), b * (1 + p2[i])
        out[i] = (a + b) / v0 - 1.0
    return out


spy, p2 = S.spy_ret.to_numpy(), S.p2_ret.to_numpy()
for w in WEIGHTS:
    S[f"blend{int(round(w * 100))}_m"] = blend_monthly(S.date, spy, p2, w)
    S[f"blend{int(round(w * 100))}_d"] = (1 - w) * spy + w * p2
d0 = float(np.abs(S.blend0_m - S.spy_ret).max())
chk("blend: w=0 daily blend equals SPY exactly; w=0 monthly blend equals SPY within 1e-15 (float ratio a*(1+r)/a)",
    (S.blend0_d == S.spy_ret).all() and d0 < 1e-15, f"monthly max abs diff {d0:.2e}")
# hand check: monthly blend over one month equals (1-w)*prod(1+spy) + w*prod(1+p2) - 1
mk = S.date.dt.to_period("M") == pd.Period("2020-03", "M")
hand = (0.8 * np.prod(1 + S.spy_ret[mk]) + 0.2 * np.prod(1 + S.p2_ret[mk])) - 1
chk("blend: hand check, 2020-03 compounded blend20 monthly return = 0.8*prod(1+spy) + 0.2*prod(1+p2) - 1",
    abs(comp(S.blend20_m[mk]) - hand) < 1e-13, f"{comp(S.blend20_m[mk]):.12f} vs {hand:.12f}")
WMASK = {k: ((S.date >= lo) & (S.date <= hi)).to_numpy() for k, (lo, hi) in WINDOWS.items()}


def blend_metrics(kind):
    rows = []
    for win, msk in WMASK.items():
        d = S[msk]
        sm = monthly(d.date, d.spy_ret)
        for w in WEIGHTS:
            x = d[f"blend{int(round(w * 100))}_{kind}"].to_numpy()
            mo = monthly(d.date, x)
            neg = sm < 0
            mu, sd = x.mean() * ANN, x.std(ddof=1) * np.sqrt(ANN)
            rows.append({"window": win, "rebalance": "monthly" if kind == "m" else "daily", "w": w, "n_days": len(x),
                         "n_months": len(mo), "ann_return_arith": mu, "ann_vol": sd, "sharpe_rf0": mu / sd,
                         "max_drawdown": mdd(x), "worst_month": float(mo.min()),
                         "worst_month_period": str(mo.idxmin()), "cvar5_daily": cvar(x),
                         "beta_spy_daily": beta(x, d.spy_ret), "corr_spy_daily": float(np.corrcoef(x, d.spy_ret)[0, 1]),
                         "downside_beta_monthly": beta(mo[neg], sm[neg]), "n_spy_neg_months": int(neg.sum())})
    df = pd.DataFrame(rows)
    for c in ["ann_return_arith", "ann_vol", "sharpe_rf0", "max_drawdown", "worst_month", "cvar5_daily",
              "beta_spy_daily", "corr_spy_daily", "downside_beta_monthly"]:
        base = df[df.w == 0].set_index("window")[c]
        df[f"d_{c}_vs_w0"] = df[c] - df.window.map(base)
    df["label"] = LABEL
    return df


BM, BD = blend_metrics("m"), blend_metrics("d")
chk("blend: w=0 rows are SPY (beta 1, corr 1, downside beta 1, deltas 0)",
    np.allclose(BM[BM.w == 0][["beta_spy_daily", "corr_spy_daily", "downside_beta_monthly"]], 1, atol=1e-12), "")

# ---- stress episodes
ep_rows = []
for name, lo, hi in EPISODES:
    msk = ((S.date >= lo) & (S.date <= hi)).to_numpy()
    d = S[msk]
    row = {"episode": name, "start": lo, "end": hi, "first_date": d.date.min().date(), "last_date": d.date.max().date(),
           "n_days": int(msk.sum())}
    for nm, col in [("p2", "p2_ret"), ("spy", "spy_ret"), ("blend20", "blend20_m")]:
        row[f"{nm}_ret"] = comp(d[col])
        row[f"{nm}_maxdd"] = mdd(d[col])
    row["label"] = LABEL
    ep_rows.append(row)
EP = pd.DataFrame(ep_rows)

# ---- worst-decile months
wd_rows = []
for win, msk in WMASK.items():
    d = S[msk]
    sm, pm2, bm = monthly(d.date, d.spy_ret), monthly(d.date, d.p2_ret), monthly(d.date, d.blend20_m)
    k = math.ceil(0.10 * len(sm))
    order = np.lexsort((np.arange(len(sm)), sm.to_numpy()))   # ascending SPY, ties by date
    worst = np.zeros(len(sm), bool)
    worst[order[:k]] = True
    wd_rows.append({"window": win, "n_months": len(sm), "k_worst": k,
                    "spy_cutoff_max_worst": float(sm.to_numpy()[worst].max()),
                    "spy_mean_worst": float(sm[worst].mean()), "spy_mean_other": float(sm[~worst].mean()),
                    "p2_mean_worst": float(pm2[worst].mean()), "p2_mean_other": float(pm2[~worst].mean()),
                    "p2_diff_worst_minus_other": float(pm2[worst].mean() - pm2[~worst].mean()),
                    "p2_share_pos_worst": float((pm2[worst] > 0).mean()),
                    "blend20_mean_worst": float(bm[worst].mean()),
                    "worst_months": ";".join(str(p) for p in sm.index[worst]), "label": LABEL})
WD = pd.DataFrame(wd_rows)

# ---- bootstrap Sharpe(blend20 monthly) - Sharpe(SPY), paired stationary (H-c settings, D2 seed)
bcfg = bs.BootConfig()
bt_rows = []
for win, msk in WMASK.items():
    a, b = S.blend20_m.to_numpy()[msk], S.spy_ret.to_numpy()[msk]
    idx = bs.stationary_indices(len(a), bcfg.mean_block, bcfg.n_resamples, bcfg.seed)
    r = bs.paired_ci(a, b, idx, bcfg.ci)
    bt_rows.append({"window": win, "n_days": len(a), "sharpe_blend20": bs.sharpe_rows(a[None])[0],
                    "sharpe_spy": bs.sharpe_rows(b[None])[0], "sharpe_diff_point": r["sharpe_diff_point"],
                    "ci_lo": r["sharpe_diff_ci_lo"], "ci_hi": r["sharpe_diff_ci_hi"],
                    "share_gt0": r["sharpe_diff_share_resamples_gt0"], "boot_mean": r["sharpe_diff_boot_mean"],
                    "n_undefined": r["sharpe_diff_n_undefined_resamples"],
                    "mdd_diff_point": r["mdd_diff_point"], "mdd_ci_lo": r["mdd_diff_ci_lo"],
                    "mdd_ci_hi": r["mdd_diff_ci_hi"], "seed": bcfg.seed, "B": bcfg.n_resamples,
                    "mean_block": bcfg.mean_block, "ci_level": bcfg.ci,
                    "method": "paired stationary bootstrap (src/strategy/bootstrap.py, H-c), indices per window length",
                    "label": LABEL})
    del idx
BT = pd.DataFrame(bt_rows)
chk("bootstrap: point Sharpe diff equals blend metrics (monthly w=0.2 minus w=0)", all(
    abs(BT.set_index("window").at[wn, "sharpe_diff_point"]
        - BM[(BM.window == wn) & (BM.w == 0.2)].sharpe_rf0.iloc[0] + BM[(BM.window == wn) & (BM.w == 0)].sharpe_rf0.iloc[0])
    < 1e-12 for wn in WINDOWS), "")

# ------------------------------------------------------------------ D5b conditions
COND = {"vix": ("b_vix", CUTOFFS["vix"]["labels"]), "c1": ("b_c1", CUTOFFS["c1"]["labels"]),
        "c2": ("b_c2", CUTOFFS["c2"]["labels"]), "trend21": ("b_trend21", ["down", "up"]),
        "vvix": ("b_vvix", ["below", "above", "unassigned"])}
cd_rows = []
for cname, (col, labels) in COND.items():
    for win, msk in WMASK.items():
        d = S[msk]
        tot = 0
        for b in labels:
            x = d.loc[d[col] == b, "p2_ret"].to_numpy()
            tot += len(x)
            nz = x[x != 0]
            sd = x.std(ddof=1) if len(x) > 1 else np.nan
            cd_rows.append({"condition": cname, "bucket": b, "window": win, "n_days": len(x),
                            "share_days": len(x) / len(d),
                            "ann_mean": x.mean() * ANN if len(x) else np.nan,
                            "ann_sharpe": x.mean() / sd * np.sqrt(ANN) if len(x) > 1 and sd > 0 else np.nan,
                            "hit_rate_nonzero": float((nz > 0).mean()) if len(nz) else np.nan,
                            "hit_rate_all": float((x > 0).mean()) if len(x) else np.nan,
                            "nw_t_5lag": nw_t(x, 5) if len(x) else np.nan,
                            "sum_ret_pp": 100 * x.sum(), "window_sum_ret_pp": 100 * d.p2_ret.sum(),
                            "label": LABEL})
        if cname != "vvix":
            assert (d[col] == "unassigned").sum() == 0 or cname == "trend21"
        chk(f"conditions: {cname} buckets partition the {win} window", tot == len(d), f"{tot} of {len(d)}")
CD = pd.DataFrame(cd_rows)
# NW cross-check against statsmodels HAC (Bartlett, 5 lags, no small-sample correction) on one bucket
try:
    import statsmodels.api as sm_
    x = S.loc[S.b_vix == "vix>25", "p2_ret"].to_numpy()
    fit = sm_.OLS(x, np.ones(len(x))).fit(cov_type="HAC", cov_kwds={"maxlags": 5, "use_correction": False})
    chk("conditions: own Newey-West t equals statsmodels HAC (Bartlett, 5 lags) on full vix>25 bucket",
        abs(fit.tvalues[0] - nw_t(x)) < 1e-8, f"{nw_t(x):.10f} vs {fit.tvalues[0]:.10f}")
except ImportError:
    chk("conditions: Newey-West cross-check (statsmodels missing)", False, "statsmodels not importable")

# ------------------------------------------------------------------ mechanism
mc_rows = []
for name, lo, hi in MECH:
    msk = ((S.date >= lo) & (S.date <= hi)).to_numpy()
    d = S[msk]
    s0 = d.iloc[0]
    mc_rows.append({"period": name, "start": lo, "end": hi, "first_date": d.date.min().date(),
                    "last_date": d.date.max().date(), "n_days": len(d),
                    "spy_leg_pp": 100 * d.c_spy.sum(), "f30_leg_pp": 100 * d.c_f30.sum(),
                    "f90_leg_pp": 100 * d.c_f90.sum(), "legs_total_pp": 100 * (d.c_spy + d.c_f30 + d.c_f90).sum(),
                    "p2_sum_ret_pp": 100 * d.p2_ret.sum(), "p2_compounded": comp(d.p2_ret),
                    "max_abs_daily_resid": float(d.leg_resid.abs().max()),
                    "mean_w_spy": d.w_spy.mean(), "mean_w_f30": d.w_f30.mean(), "mean_w_f90": d.w_f90.mean(),
                    "spy_leg_return_compounded": comp(d.spy_ret_driver), "f30_leg_return_compounded": comp(d.r_f30),
                    "f90_leg_return_compounded": comp(d.r_f90),
                    "state_decision_date": s0.decision_date.date(), "state_VIX": s0.VIX, "state_c1": s0.c1,
                    "state_c2": s0.c2, "state_b_vix": s0.b_vix, "state_b_c1": s0.b_c1, "state_b_c2": s0.b_c2,
                    "label": LABEL})
MC = pd.DataFrame(mc_rows)
chk("mechanism: leg sums equal summed P2 ret in every period (|diff| < n_days * 1e-10)",
    all(abs(r.legs_total_pp - r.p2_sum_ret_pp) / 100 < r.n_days * 1e-10 for r in MC.itertuples()),
    "; ".join(f"{r.period}: {r.legs_total_pp - r.p2_sum_ret_pp:.2e} pp" for r in MC.itertuples()))

# ------------------------------------------------------------------ frozen hashes
frozen = PROJECT / "research" / "D5_review" / "frozen_hashes_before.txt"
bad, cnt = [], 0
for line in frozen.read_text().splitlines():
    if not line.strip():
        continue
    h, rel = line.split(None, 1)
    cnt += 1
    p = PROJECT / rel.strip()
    if not p.exists() or sha(p) != h:
        bad.append(rel.strip())
chk("frozen: every file in research/D5_review/frozen_hashes_before.txt has an unchanged sha256",
    not bad, f"{cnt} files checked; changed/missing: {bad[:10]}"
    + (f"; SPEC.md mtime {datetime.fromtimestamp((PROJECT / 'SPEC.md').stat().st_mtime).isoformat(timespec='seconds')}"
       f" vs frozen list mtime {datetime.fromtimestamp(frozen.stat().st_mtime).isoformat(timespec='seconds')}"
       " (local time); this script only reads SPEC.md" if "SPEC.md" in bad else ""))
chk("frozen: every frozen file other than SPEC.md unchanged (results/S1..D4_retro, src/strategy, workbook, ...)",
    not [b for b in bad if b != "SPEC.md"], f"{cnt - 1} files checked")
chk("inputs: sha256 of every input unchanged between start and end of run",
    all(sha(p) == h for p, h in hash_before.items()), f"{len(hash_before)} inputs")

# ------------------------------------------------------------------ write
stitched_cols = (["date", "decision_date", "window", "p2_ret", "spy_ret", "spy_ret_driver", "w_spy", "w_f30", "w_f90",
                  "r_f30", "r_f90", "c_spy", "c_f30", "c_f90", "leg_resid", "decision_action"] + STATE + BUCK
                 + [f"blend{int(round(w * 100))}_{k}" for w in WEIGHTS[1:] for k in "md"])
CDm = CD.copy()
tables = {"blends_monthly.csv": BM, "blends_daily.csv": BD, "stress_episodes.csv": EP,
          "worst_decile_months.csv": WD, "bootstrap_blend20_vs_spy.csv": BT, "conditions.csv": CDm,
          "mechanism_legs.csv": MC}


def fmt_table(df):
    return df.to_csv(index=False, float_format=FMT, lineterminator="\n")


def headline():
    def g(win, w, c):
        return BM[(BM.window == win) & (BM.w == w)][c].iloc[0]
    lines = ["| window | w | Sharpe | max DD | worst month | CVaR 5% | downside beta | corr SPY |", "|---|---|---|---|---|---|---|---|"]
    for win in WINDOWS:
        for w in WEIGHTS:
            lines.append(f"| {win} | {w:.2f} | {g(win, w, 'sharpe_rf0'):.5f} | {g(win, w, 'max_drawdown'):.5f} | "
                         f"{g(win, w, 'worst_month'):.5f} | {g(win, w, 'cvar5_daily'):.5f} | "
                         f"{g(win, w, 'downside_beta_monthly'):.5f} | {g(win, w, 'corr_spy_daily'):.5f} |")
    return "\n".join(lines)


def md(df, cols, digits=5):
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df[cols].itertuples(index=False):
        out.append("| " + " | ".join(f"{v:.{digits}f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


def notes():
    def bm(win, w, c):
        return BM[(BM.window == win) & (BM.w == w)][c].iloc[0]

    def cd(cond, b, win, c):
        return CD[(CD.condition == cond) & (CD.bucket == b) & (CD.window == win)][c].iloc[0]

    def ep(name, c):
        return EP[EP.episode == name][c].iloc[0]

    def mc(p, c):
        return MC[MC.period == p][c].iloc[0]

    def wd(win, c):
        return WD[WD.window == win][c].iloc[0]

    def bt(win, c):
        return BT[BT.window == win][c].iloc[0]

    pct = lambda v: f"{100 * v:.2f}%"  # noqa: E731
    imp = ["| window | w | Sharpe up | max DD shallower | worst month better | CVaR better |", "|---|---|---|---|---|---|"]
    for win in WINDOWS:
        for w in WEIGHTS[1:]:
            yn = lambda c, s=1: "yes" if s * (bm(win, w, c) - bm(win, 0, c)) > 0 else "no"  # noqa: E731
            imp.append(f"| {win} | {w:.2f} | {yn('sharpe_rf0')} | {yn('max_drawdown')} | {yn('worst_month')} | "
                       f"{yn('cvar5_daily')} |")
    boot = md(BT.assign(B=BT.B.astype(str), seed=BT.seed.astype(str)),
              ["window", "sharpe_blend20", "sharpe_spy", "sharpe_diff_point", "ci_lo", "ci_hi", "share_gt0"])
    eps = md(EP, ["episode", "start", "end", "n_days", "p2_ret", "spy_ret", "blend20_ret", "p2_maxdd", "spy_maxdd",
                  "blend20_maxdd"])
    wdt = md(WD, ["window", "n_months", "k_worst", "spy_mean_worst", "p2_mean_worst", "p2_mean_other",
                  "p2_diff_worst_minus_other", "p2_share_pos_worst"])
    ct = CD[CD.window.isin(["heldout", "full"]) & (CD.n_days > 0)]
    cdt = md(ct, ["condition", "bucket", "window", "n_days", "share_days", "ann_mean", "ann_sharpe", "nw_t_5lag",
                  "sum_ret_pp"], 4)
    mct = md(MC, ["period", "n_days", "spy_leg_pp", "f30_leg_pp", "f90_leg_pp", "p2_sum_ret_pp", "mean_w_f30",
                  "mean_w_f90", "f30_leg_return_compounded", "f90_leg_return_compounded", "state_VIX", "state_c1",
                  "state_c2"], 4)
    n_pass = sum(c["result"] == "PASS" for c in checks)
    fails = [c["check"] for c in checks if c["result"] != "PASS"]
    worse_ep = [r.episode for r in EP.itertuples() if r.p2_ret < r.spy_ret]
    pos_ep = [r.episode for r in EP.itertuples() if r.p2_ret > 0]
    return f"""# D5 portfolio context and market conditions for P2 ({LABEL})

Everything here is **retrospective and descriptive**. The held-out window (2019-01-02..2024-05-31) was already
spent in D2; nothing below is confirmatory, and nothing here selects, gates or filters P2 (SPEC D5). P2 is
`portfolio=P2, variant=base, data=recon`, zero cost, stitched from D1b design/validation and D2 held-out. SPY is
the workbook close-to-close return. Rerun: `cd project && $HOME/.venvs/sys-inv/bin/python src/diagnostics/d5_context.py`.
Checks: {n_pass} of {len(checks)} PASS{'' if not fails else '; FAIL: ' + '; '.join(fails)} (see `checks.csv`).

## 1. Headline: does a 10/20/30% P2 sleeve improve an SPY portfolio? (monthly rebalanced, `blends_monthly.csv`)

{headline()}

Change against SPY (w = 0):

{chr(10).join(imp)}

- In design, held-out and full, every listed metric improves monotonically in w: at 20%, Sharpe
  {bm('design', 0, 'sharpe_rf0'):.3f} -> {bm('design', 0.2, 'sharpe_rf0'):.3f} (design),
  {bm('heldout', 0, 'sharpe_rf0'):.3f} -> {bm('heldout', 0.2, 'sharpe_rf0'):.3f} (held-out),
  {bm('full', 0, 'sharpe_rf0'):.3f} -> {bm('full', 0.2, 'sharpe_rf0'):.3f} (full); max drawdown
  {pct(bm('full', 0, 'max_drawdown'))} -> {pct(bm('full', 0.2, 'max_drawdown'))} (full).
- In **validation (2017-2018) the blend lowers Sharpe** ({bm('validation', 0, 'sharpe_rf0'):.3f} ->
  {bm('validation', 0.2, 'sharpe_rf0'):.3f} at 20%), while drawdown, worst month and CVaR still improve.
- The arithmetic return falls with w in every window (P2's mean is below SPY's). Part of the drawdown, CVaR and
  worst-month improvement is the lower volatility of the blend. Downside beta falls faster than daily beta in
  held-out ({bm('heldout', 0.2, 'downside_beta_monthly'):.3f} vs {bm('heldout', 0.2, 'beta_spy_daily'):.3f} at 20%),
  but not in design ({bm('design', 0.2, 'downside_beta_monthly'):.3f} vs {bm('design', 0.2, 'beta_spy_daily'):.3f}).
  Daily correlation with SPY stays at or above {BM[BM.w == 0.3].corr_spy_daily.min():.3f} even at 30%.
- The daily-rebalanced check blend (`blends_daily.csv`) gives the same signs.

Paired stationary bootstrap, Sharpe(20% monthly blend) - Sharpe(SPY), daily returns (H-c settings: mean block 21,
10,000 resamples, seed 20261213, same implementation as D2; `bootstrap_blend20_vs_spy.csv`). Secondary and
descriptive:

{boot}

The interval excludes zero on the positive side in held-out and full, includes zero in design, and excludes zero on
the negative side in validation.

## 2. Stress episodes (`stress_episodes.csv`; fixed calendar dates; compounded return and max drawdown inside the episode)

{eps}

P2 lost less than SPY in every episode except {', '.join(worse_ep) if worse_ep else 'none'}; it had a positive
return in {', '.join(pos_ep)}. The 20% blend had a shallower drawdown than SPY in all seven episodes. In
Volmageddon P2 ({pct(ep('Volmageddon', 'p2_ret'))}) lost about as much as SPY ({pct(ep('Volmageddon', 'spy_ret'))}),
so the blend gave no return protection there ({pct(ep('Volmageddon', 'blend20_ret'))}).

## 3. SPY worst-decile months (`worst_decile_months.csv`; contemporaneous co-movement, not a decision rule)

Worst decile = the ceil(0.10 N) lowest SPY calendar months within each window.

{wdt}

In held-out, P2 averaged {pct(wd('heldout', 'p2_mean_worst'))} per month in SPY's worst {wd('heldout', 'k_worst')}
months against {pct(wd('heldout', 'p2_mean_other'))} otherwise. In design the sign is reversed
({pct(wd('design', 'p2_mean_worst'))} vs {pct(wd('design', 'p2_mean_other'))}), and in validation P2 also lost in
SPY's worst months ({pct(wd('validation', 'p2_mean_worst'))}, only {wd('validation', 'k_worst')} months). The full-sample
gap ({pct(wd('full', 'p2_diff_worst_minus_other'))}) comes from held-out (March 2020 among the worst months).
P2 is not a consistent hedge of SPY's worst months across windows.

## 4. Conditions (`conditions.csv`, `conditions_cutoffs.json`)

The state is the workbook value at each row's decision_date (close t, the previous session), paired with that row's
P2 return (t -> t+1). Cutoffs are fixed in SPEC D5. No full-sample quantiles. VVIX is compared with its expanding
median over workbook dates <= t; the first 251 workbook days are unassigned (125 design rows). P2 has no zero-return
days, so the two hit rates coincide. The t-statistics are Newey-West (Bartlett, 5 lags) on the bucket's daily
returns in time order. There are 5 overlapping conditions x 2-3 buckets x 4 windows and no multiple-testing
adjustment, and the conditions are correlated with each other (high VIX, flat or inverted slope and high VVIX tend to
coincide). Held-out and full:

{cdt}

- **VIX level.** Full: VIX < 15 ann. mean {pct(cd('vix', 'vix<15', 'full', 'ann_mean'))} (t {cd('vix', 'vix<15', 'full', 'nw_t_5lag'):.2f}),
  15-25 {pct(cd('vix', 'vix15-25', 'full', 'ann_mean'))} (t {cd('vix', 'vix15-25', 'full', 'nw_t_5lag'):.2f}),
  > 25 {pct(cd('vix', 'vix>25', 'full', 'ann_mean'))} (t {cd('vix', 'vix>25', 'full', 'nw_t_5lag'):.2f}).
  Validation losses sit mostly in VIX < 15 ({cd('vix', 'vix<15', 'validation', 'sum_ret_pp'):.2f} pp of
  {cd('vix', 'vix<15', 'validation', 'window_sum_ret_pp'):.2f} pp, t {cd('vix', 'vix<15', 'validation', 'nw_t_5lag'):.2f}).
- **Slope c2 = f90/f30 - 1.** Full: steep contango (>= 0.05, {pct(cd('c2', 'steep_contango', 'full', 'share_days'))} of days)
  {pct(cd('c2', 'steep_contango', 'full', 'ann_mean'))} (t {cd('c2', 'steep_contango', 'full', 'nw_t_5lag'):.2f});
  mild {pct(cd('c2', 'mild_contango', 'full', 'ann_mean'))} (t {cd('c2', 'mild_contango', 'full', 'nw_t_5lag'):.2f});
  backwardation {pct(cd('c2', 'backwardation', 'full', 'ann_mean'))} (t {cd('c2', 'backwardation', 'full', 'nw_t_5lag'):.2f}).
  In validation steep contango carries {cd('c2', 'steep_contango', 'validation', 'sum_ret_pp'):.2f} pp
  (t {cd('c2', 'steep_contango', 'validation', 'nw_t_5lag'):.2f}).
- **Front basis c1 = f30/VIX - 1.** No monotone pattern: full-sample t-statistics are
  {cd('c1', 'backwardation', 'full', 'nw_t_5lag'):.2f} / {cd('c1', 'mild_contango', 'full', 'nw_t_5lag'):.2f} /
  {cd('c1', 'steep_contango', 'full', 'nw_t_5lag'):.2f} (backwardation / mild / steep).
- **SPY 21-day trend.** Little difference between up and down states (full ann. mean
  {pct(cd('trend21', 'up', 'full', 'ann_mean'))} up vs {pct(cd('trend21', 'down', 'full', 'ann_mean'))} down; t
  {cd('trend21', 'up', 'full', 'nw_t_5lag'):.2f} and {cd('trend21', 'down', 'full', 'nw_t_5lag'):.2f}).
- **VVIX vs expanding median.** Full: above {pct(cd('vvix', 'above', 'full', 'ann_mean'))} (t {cd('vvix', 'above', 'full', 'nw_t_5lag'):.2f}),
  below {pct(cd('vvix', 'below', 'full', 'ann_mean'))} (t {cd('vvix', 'below', 'full', 'nw_t_5lag'):.2f}). Held-out
  above-median days carry {cd('vvix', 'above', 'heldout', 'sum_ret_pp'):.2f} pp of the window's
  {cd('vvix', 'above', 'heldout', 'window_sum_ret_pp'):.2f} pp. In validation both VVIX buckets lose.

## 5. Mechanism (`mechanism_legs.csv`; summed daily leg contributions w_leg x r_leg in pp, driver leg returns)

{mct}

The legs sum to P2's summed return in each period (max daily residual below 1e-10).
- **2017:** the short front leg earned {mc('calendar 2017', 'f30_leg_pp'):.2f} pp, but the long f90 leg
  (mean weight {mc('calendar 2017', 'mean_w_f90'):.3f}) lost {mc('calendar 2017', 'f90_leg_pp'):.2f} pp as the 90-day
  futures index fell {pct(mc('calendar 2017', 'f90_leg_return_compounded'))} in a low-VIX, steep-contango year. The
  SPY hedge leg added {mc('calendar 2017', 'spy_leg_pp'):.2f} pp. Net {mc('calendar 2017', 'p2_sum_ret_pp'):.2f} pp.
- **Feb 2018:** the front index rose {pct(mc('Feb 2018', 'f30_leg_return_compounded'))}, so the short front leg
  lost {mc('Feb 2018', 'f30_leg_pp'):.2f} pp; the long f90 leg recovered {mc('Feb 2018', 'f90_leg_pp'):.2f} pp.
  Net {mc('Feb 2018', 'p2_sum_ret_pp'):.2f} pp. The episode started from VIX {mc('Feb 2018', 'state_VIX'):.2f} and steep contango.
- **COVID:** the long f90 leg earned {mc('COVID', 'f90_leg_pp'):.2f} pp against {mc('COVID', 'f30_leg_pp'):.2f} pp on
  the short front leg. Net {mc('COVID', 'p2_sum_ret_pp'):.2f} pp. The spike was larger and longer than in Feb
  2018, so the larger long-f90 weight outweighed the short front leg.

## 6. When P2 earns / when it bleeds (descriptive, these samples only)

P2 earned when the VIX was at or above 15, when the futures curve was flat or inverted (c2 < 0.05), when VVIX was
above its running median, and in prolonged volatility spikes such as COVID 2020. In those periods the long 90-day
leg gained more than the short front leg lost. P2 bled in calm markets: VIX below 15, a steep contango curve
(c2 >= 0.05) and VVIX below its median, as in 2017. There the long 90-day leg rolled down faster than the short front
leg earned. This calm-market loss is clear in the full sample and in 2017-2018. In held-out, calm days were still
slightly positive: VIX < 15 {pct(cd('vix', 'vix<15', 'heldout', 'ann_mean'))} (t {cd('vix', 'vix<15', 'heldout', 'nw_t_5lag'):.2f})
and steep contango {pct(cd('c2', 'steep_contango', 'heldout', 'ann_mean'))} (t {cd('c2', 'steep_contango', 'heldout', 'nw_t_5lag'):.2f}).
Most held-out return came on high-VIX, inverted-curve and above-median-VVIX days. P2 also lost in a sudden front-end spike from a calm start (Feb 2018), when the short front leg lost
more than the 90-day leg gained. As a 10-30% sleeve it raised SPY's Sharpe and cut drawdown, worst month and
CVaR in design, held-out and full. In 2017-2018 the sleeve cut risk but lowered Sharpe. These are associations in
one history. They do not show that the conditions cause the returns, and they are not a timing rule.

## Conventions

- Timing: state at decision_date t (the previous workbook session for every row, checked) paired with the row's `ret`.
- Monthly blend: target weights at the start of each month's first trading day, drift within the month. The first
  window day starts at target. Daily blend: fixed weights each day.
- Drawdown: NAV = 1 before the first return of the window or episode. Monthly returns compound inside the window
  (July 2007 is partial in design and full).
- CVaR 5%: mean of the ceil(0.05 n) lowest daily returns. Beta and correlation use daily data with ddof 1.
  Downside beta: OLS slope of the monthly blend on monthly SPY over SPY < 0 months.
- Leg reconciliation uses driver leg returns: D1b `inputs_*.csv` (`f*_ret_base`, `spy_ret`) and D2 paired
  (`f*_ret_recon`, `spy_ret`). Blends and conditions use the workbook SPY return. It matches the driver SPY return
  within the 10 dp storage rounding (`checks.csv`).
- `stitched_p2_spy.csv` holds every row: returns, weights, legs, state at the decision date, bucket labels and blend returns.
"""


cutoffs_out = {**CUTOFFS, "timing": "state at row decision_date (close t, previous workbook session) paired with the "
               "row's ret (t -> t+1)", "windows": WINDOWS, "episodes": EPISODES, "mechanism_periods": MECH,
               "weights": WEIGHTS, "label": LABEL}

ch = pd.DataFrame(checks)
files = {name: fmt_table(df) for name, df in tables.items()}
files["stitched_p2_spy.csv"] = S[stitched_cols].assign(
    date=S.date.dt.strftime("%Y-%m-%d"), decision_date=S.decision_date.dt.strftime("%Y-%m-%d")).to_csv(
    index=False, lineterminator="\n")
files["conditions_cutoffs.json"] = json.dumps(cutoffs_out, indent=2, default=str) + "\n"
files["checks.csv"] = ch.to_csv(index=False, lineterminator="\n")
files["inputs_sha256.csv"] = pd.DataFrame(
    [{"input": str(p.relative_to(PROJECT)), "sha256": h} for p, h in hash_before.items()]).to_csv(
    index=False, lineterminator="\n")
files["NOTES.md"] = notes()
files["run_log.txt"] = (f"command: cd project && $HOME/.venvs/sys-inv/bin/python src/diagnostics/d5_context.py\n"
                        f"interpreter: {sys.executable}\npython: {platform.python_version()}; numpy {np.__version__}; "
                        f"pandas {pd.__version__}\nutc_timestamp: {datetime.now(timezone.utc).isoformat()}\n"
                        f"script_sha256: {sha(Path(__file__))}\n"
                        f"checks: {(ch.result == 'PASS').sum()} PASS, {(ch.result != 'PASS').sum()} FAIL\n"
                        f"label: {LABEL}\n")

# write in a scratch dir first, then move into OneDrive with retries
tmp = Path(tempfile.mkdtemp(prefix="d5_context_"))
for name, txt in files.items():
    (tmp / name).write_text(txt)
OUT.mkdir(parents=True, exist_ok=True)
for name in files:
    for attempt in range(5):
        try:
            shutil.copyfile(tmp / name, OUT / name)
            break
        except OSError:
            time.sleep(2 * (attempt + 1))
    else:
        raise RuntimeError(f"could not write {OUT / name}")
shutil.rmtree(tmp, ignore_errors=True)
print(f"D5 ({LABEL}): {(ch.result == 'PASS').sum()} PASS, {(ch.result != 'PASS').sum()} FAIL -> {OUT}")
for r in ch[ch.result != "PASS"].itertuples():
    print("FAIL:", r.check, r.detail)
sys.exit(0 if (ch.result == "PASS").all() else 1)

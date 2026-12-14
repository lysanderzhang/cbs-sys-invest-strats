"""S3: characterize the sample strategy's allocations (descriptive only).

Run:  $HOME/.venvs/sys-inv/bin/python s3_analysis.py <path to project.data.xlsx> <out dir>

Rows on/after 2019-01-01 are never stored: the sheet iterators stop at the first
date >= 2019-01-01 (dates are asserted ascending).
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

CUTOFF = datetime(2019, 1, 1)
XLSX = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
print("python:", sys.executable)
print("sha256:", hashlib.sha256(XLSX.read_bytes()).hexdigest())


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else np.nan


def read_sheet(ws, cols):
    it = ws.iter_rows(values_only=True)
    header = list(next(it))
    idx = [header.index(c) for c in cols]
    rows, prev = [], None
    for r in it:
        d = r[0]
        if d is None:
            continue
        assert prev is None or d > prev, "dates not ascending"
        prev = d
        if d >= CUTOFF:  # truncate: never store 2019+ rows
            break
        rows.append([d] + [r[i] for i in idx])
    return pd.DataFrame(rows, columns=["Date"] + cols)


wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
dat = read_sheet(wb["project.data"], ["SPY", "VIX", "VVIX", "f30", "f60", "f30w_ret"])
smp = read_sheet(wb["project.sampleStrategy"], ["SPY", "SPY_ret", "f30w_ret", "SPY_alloc", "f30_alloc"])
wb.close()
assert dat["Date"].max() < CUTOFF and smp["Date"].max() < CUTOFF
assert (dat["Date"].values == smp["Date"].values).all()
print("rows loaded:", len(dat), dat["Date"].min().date(), "->", dat["Date"].max().date())

df = pd.DataFrame({"Date": dat["Date"]})
for c in ["SPY", "VIX", "VVIX", "f30", "f60"]:
    df[c] = dat[c].map(num)
df["SPY_ret"] = smp["SPY_ret"].map(num)
df["f30w_ret"] = dat["f30w_ret"].map(num)
assert np.allclose(df["f30w_ret"].fillna(9), smp["f30w_ret"].map(num).fillna(9))
assert np.allclose(df["SPY"], smp["SPY"].map(num))
df["SPY_alloc"] = smp["SPY_alloc"].map(num)
df["f30_alloc"] = smp["f30_alloc"].map(num)
df = df.set_index("Date")

# ---------- ex-ante features at close t ----------
df["slope"] = df["f60"] / df["f30"] - 1
df["basis"] = df["f30"] - df["VIX"]
df["trend200"] = df["SPY"] / df["SPY"].rolling(200, min_periods=200).mean() - 1
df["mom63"] = df["SPY"] / df["SPY"].shift(63) - 1
EA = ["slope", "basis", "VIX", "VVIX", "trend200", "mom63"]

# return lags/leads. r_{t+k} = row t+k return (close t+k-1 -> close t+k)
for k in range(-4, 11):
    for c in ["SPY_ret", "f30w_ret"]:
        df[f"{c}_{k:+d}"] = df[c].shift(-k)
        df[f"abs_{c}_{k:+d}"] = df[c].shift(-k).abs()
# ex-ante features measured one session late (t+1) and early (t-1): off-by-one diagnostic
for c in EA:
    df[f"{c}_L1"] = df[c].shift(-1)   # value at t+1 (lead)
    df[f"{c}_B1"] = df[c].shift(1)    # value at t-1

def rets(ks):
    return [f"{c}_{k:+d}" for k in ks for c in ["SPY_ret", "f30w_ret"]]

FS = {
    "ex-ante (t)": EA,
    "ex-post t+1..t+5": rets(range(1, 6)),
    "ex-post t+1 only": rets([1]),
    "ex-post t+2..t+5": rets(range(2, 6)),
    "combined ex-ante + t+1..t+5": EA + rets(range(1, 6)),
    "placebo past t-4..t": rets(range(-4, 1)),
    "placebo future t+6..t+10": rets(range(6, 11)),
    "|ex-post| t+1..t+5": ["abs_" + c for c in rets(range(1, 6))],
    "combined ex-ante + |t+1..t+5|": EA + ["abs_" + c for c in rets(range(1, 6))],
    "|placebo past| t-4..t": ["abs_" + c for c in rets(range(-4, 1))],
    "|placebo future| t+6..t+10": ["abs_" + c for c in rets(range(6, 11))],
    "ex-ante at t-1": [f"{c}_B1" for c in EA],
    "ex-ante at t+1 (lead)": [f"{c}_L1" for c in EA],
}

# ---------- rows ----------
first_alloc = df.index[df["SPY_alloc"].notna()].min()
pos = np.arange(len(df))
df["pos"] = pos
last_pos = len(df) - 1
df = df[(df.index >= first_alloc)]
# drop t whose t+10 would need a 2019 row (also t+1..t+5)
df = df[df["pos"] <= last_pos - 10]
df["held"] = df["SPY_alloc"].notna().astype(int)
assert (df["SPY_alloc"].notna() == df["f30_alloc"].notna()).all()
df["win"] = np.where(df.index <= datetime(2016, 12, 31), "design", "validation")
print("first alloc", first_alloc.date(), "last t used", df.index.max().date(), "n", len(df))
allf = sorted({f for v in FS.values() for f in v})
miss = df[allf].isna().sum()
print("missing features:", miss[miss > 0].to_dict())

# ---------- descriptive ----------
desc = {}
for w, g in list(df.groupby("win")) + [("design+validation", df)]:
    h = g[g.held == 1]
    d = {
        "n_rows": len(g), "share_blank": 1 - g.held.mean(),
        "SPY_alloc_q": h.SPY_alloc.quantile([0, .05, .25, .5, .75, .95, 1]).round(5).tolist(),
        "f30_alloc_q": h.f30_alloc.quantile([0, .05, .25, .5, .75, .95, 1]).round(5).tolist(),
        "share_SPY_pos": (h.SPY_alloc > 0).mean(), "share_f30_pos": (h.f30_alloc > 0).mean(),
        "share_same_sign": (np.sign(h.SPY_alloc) == np.sign(h.f30_alloc)).mean(),
        "corr_SPY_f30_alloc": h[["SPY_alloc", "f30_alloc"]].corr().iloc[0, 1],
        "ratio_f30_over_SPY_q": (h.f30_alloc / h.SPY_alloc).quantile([.05, .25, .5, .75, .95]).round(4).tolist(),
    }
    # persistence on consecutive held pairs
    gg = g.copy()
    prevheld = gg.held.shift(1) == 1
    pair = (gg.held == 1) & prevheld
    dS = (gg.SPY_alloc - gg.SPY_alloc.shift(1))[pair]
    df_ = (gg.f30_alloc - gg.f30_alloc.shift(1))[pair]
    d["n_consecutive_held_pairs"] = int(pair.sum())
    d["share_pairs_SPY_alloc_changed"] = float((dS.abs() > 1e-10).mean())
    d["share_pairs_f30_alloc_changed"] = float((df_.abs() > 1e-10).mean())
    d["ac1_SPY_alloc"] = float(np.corrcoef(gg.SPY_alloc[pair], gg.SPY_alloc.shift(1)[pair])[0, 1])
    d["ac1_f30_alloc"] = float(np.corrcoef(gg.f30_alloc[pair], gg.f30_alloc.shift(1)[pair])[0, 1])
    d["share_pairs_SPY_sign_flip"] = float((np.sign(gg.SPY_alloc[pair]) != np.sign(gg.SPY_alloc.shift(1)[pair])).mean())
    d["median_abs_dSPY_alloc"] = float(dS.abs().median())
    d["ac1_held_flag"] = float(np.corrcoef(gg.held[1:], gg.held.shift(1)[1:])[0, 1])
    d["P(blank|prev held)"] = float(1 - gg.held[prevheld].mean())
    d["P(blank|prev blank)"] = float(1 - gg.held[gg.held.shift(1) == 0].mean())
    runs = (gg.held != gg.held.shift()).cumsum()
    rl = gg.groupby(runs).agg(h=("held", "first"), n=("held", "size"))
    d["held_spell_len_mean_median_max"] = [rl[rl.h == 1].n.mean(), rl[rl.h == 1].n.median(), rl[rl.h == 1].n.max()]
    d["blank_spell_len_mean_median_max"] = [rl[rl.h == 0].n.mean(), rl[rl.h == 0].n.median(), rl[rl.h == 0].n.max()]
    desc[w] = d
# blanks by weekday and by year
df["wd"] = df.index.dayofweek
desc["share_blank_by_weekday"] = (1 - df.groupby("wd").held.mean()).round(4).to_dict()
desc["share_blank_by_year"] = (1 - df.groupby(df.index.year).held.mean()).round(4).to_dict()
json.dump(desc, open(OUT / "descriptive.json", "w"), indent=1, default=float)

# ---------- cross-correlation profile (held rows) ----------
prof = []
for w, g in list(df.groupby("win")) + [("all", df)]:
    h = g[g.held == 1]
    for k in range(-4, 11):
        row = {"win": w, "k": k}
        for a in ["SPY_alloc", "f30_alloc"]:
            for r in ["SPY_ret", "f30w_ret"]:
                row[f"rho({a},{r})"] = spearmanr(h[a], h[f"{r}_{k:+d}"]).statistic
        # sign hit rates
        row["hit sign(SPY_alloc)=sign(SPY_ret)"] = (np.sign(h.SPY_alloc) == np.sign(h[f"SPY_ret_{k:+d}"])).mean()
        row["hit sign(f30_alloc)=sign(f30w_ret)"] = (np.sign(h.f30_alloc) == np.sign(h[f"f30w_ret_{k:+d}"])).mean()
        # held vs blank: rank-biserial of |f30w_ret|
        row["AUC held vs |f30w_ret|"] = roc_auc_score(g.held, -g[f"f30w_ret_{k:+d}"].abs())
        row["AUC held vs SPY_ret"] = roc_auc_score(g.held, g[f"SPY_ret_{k:+d}"])
        prof.append(row)
prof = pd.DataFrame(prof)
prof.to_csv(OUT / "xcorr_profile.csv", index=False)

# ---------- models ----------
def prep(Xtr, Xte):
    lo, hi = Xtr.quantile(0.01), Xtr.quantile(0.99)
    Xtr, Xte = Xtr.clip(lo, hi, axis=1), Xte.clip(lo, hi, axis=1)
    mu, sd = Xtr.mean(), Xtr.std().replace(0, 1)
    return ((Xtr - mu) / sd).values, ((Xte - mu) / sd).values


def fit_eval(kind, model, Xtr, ytr, Xte, yte):
    A, B = prep(Xtr, Xte)
    if kind == "reg":
        m = (LinearRegression() if model == "linear" else
             DecisionTreeRegressor(max_depth=3, min_samples_leaf=50, random_state=0)).fit(A, ytr)
        p_tr, p_te = m.predict(A), m.predict(B)
        r2 = lambda y, p, ybar: 1 - ((y - p) ** 2).sum() / ((y - ybar) ** 2).sum()
        return {"IS": r2(ytr, p_tr, ytr.mean()), "OOS": r2(yte, p_te, ytr.mean())}
    m = (LogisticRegression(C=1e4, max_iter=5000) if model == "linear" else
         DecisionTreeClassifier(max_depth=3, min_samples_leaf=50, random_state=0)).fit(A, ytr)
    p_tr, p_te = m.predict_proba(A)[:, 1], m.predict_proba(B)[:, 1]
    auc = lambda y, p: roc_auc_score(y, p) if len(np.unique(y)) == 2 else np.nan
    maj = int(ytr.mean() >= 0.5)
    return {"IS": auc(ytr, p_tr), "OOS": auc(yte, p_te),
            "acc": accuracy_score(yte, (p_te >= 0.5).astype(int)), "base_acc": float((yte == maj).mean())}


TARGETS = {
    "held (1) vs blank (0)": ("cls", None, lambda g: g.held),
    "SPY_alloc (held rows)": ("reg", 1, lambda g: g.SPY_alloc),
    "f30_alloc (held rows)": ("reg", 1, lambda g: g.f30_alloc),
    "SPY_alloc, blank=0 (all rows)": ("reg", None, lambda g: g.SPY_alloc.fillna(0)),
    "sign SPY_alloc>0 (held rows)": ("cls", 1, lambda g: (g.SPY_alloc > 0).astype(int)),
    "sign f30_alloc>0 (held rows)": ("cls", 1, lambda g: (g.f30_alloc > 0).astype(int)),
}
PURGE = 10
des = df[df.win == "design"]
des_fit = des.iloc[:-PURGE]  # purge last 10 design rows (their t+1..t+10 fall in validation)
val = df[df.win == "validation"]
res = []
for tname, (kind, heldonly, yf) in TARGETS.items():
    for fsn, cols in FS.items():
        for model in ["linear", "tree"]:
            gtr = des_fit[des_fit.held == 1] if heldonly else des_fit
            gte = val[val.held == 1] if heldonly else val
            r = fit_eval(kind, model, gtr[cols], yf(gtr).values, gte[cols], yf(gte).values)
            # time-series CV within design (expanding, gap = 10 rows)
            gd = des[des.held == 1] if heldonly else des
            cv = []
            for tr, te in TimeSeriesSplit(n_splits=5, gap=PURGE).split(gd):
                cv.append(fit_eval(kind, model, gd.iloc[tr][cols], yf(gd.iloc[tr]).values,
                                   gd.iloc[te][cols], yf(gd.iloc[te]).values)["OOS"])
            res.append({"target": tname, "metric": "R2" if kind == "reg" else "AUC", "features": fsn,
                        "model": model, "design_IS": r["IS"], "designCV_mean": np.nanmean(cv),
                        "designCV_min": np.nanmin(cv), "validation_OOS": r["OOS"],
                        "val_acc": r.get("acc"), "val_base_acc": r.get("base_acc"),
                        "n_train": len(gtr), "n_val": len(gte)})
res = pd.DataFrame(res)
res.to_csv(OUT / "fit_table.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_columns", 30)
print(json.dumps(desc, indent=1, default=float))
print(prof.round(4).to_string())
print(res.round(4).to_string())

# linear coefficients for interpretation (design fit, standardized features)
coef = []
for tname in ["SPY_alloc (held rows)", "f30_alloc (held rows)"]:
    for fsn in ["ex-ante (t)", "ex-post t+1..t+5", "combined ex-ante + t+1..t+5"]:
        g = des_fit[des_fit.held == 1]
        A, _ = prep(g[FS[fsn]], g[FS[fsn]])
        m = LinearRegression().fit(A, TARGETS[tname][2](g).values)
        coef.append(pd.Series(m.coef_, index=FS[fsn], name=f"{tname} | {fsn}"))
coef = pd.concat(coef, axis=1)
coef.to_csv(OUT / "linear_coefs.csv")
print(coef.round(4).to_string())
g = des_fit
A, _ = prep(g[EA], g[EA])
m = LogisticRegression(C=1e4, max_iter=5000).fit(A, g.held)
print("held logistic coefs (design, ex-ante):", dict(zip(EA, m.coef_[0].round(4))))
print("max date in any frame used:", df.index.max().date(), "max t+10 date pos", df.pos.max() + 10, "last pre-2019 pos", last_pos)

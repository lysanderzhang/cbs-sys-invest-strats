"""R3-lite: VIX z-score descriptive regressions (SPEC 'Post-held-out descriptive stage').

z_t = (log VIX_t - mean) / sd, mean and sd over the 126 sessions t-126..t-1 (excludes t).
basis_t = f30_t - VIX_t; slope_t = f60_t / f30_t - 1 (both at close t).
Targets: dlv5_t = log VIX_{t+5} - log VIX_t; p2r5_t = log prod_{k=1..5}(1 + P2_base_ret[t+k]),
where P2 row t+k is earned on weights decided at close t+k-1 (T1), so all five use decisions at or after t.
Inference: OLS with Newey-West (HAC) SEs, lag 4. Design rows: t and t+5 both <= 2016-12-30.
Run: $HOME/.venvs/sys-inv/bin/python project/research/R3_code/r3.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

PROJ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJ / "src"))
from strategy.config import INPUT, SHEET  # noqa: E402
from strategy.data import sha256  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

raw = pd.read_excel(INPUT, sheet_name=SHEET, usecols=["Date", "VIX", "f30", "f60"])
raw["Date"] = pd.to_datetime(raw["Date"])
for c in ("VIX", "f30", "f60"):
    raw[c] = pd.to_numeric(raw[c], errors="coerce")
df = raw.set_index("Date")
lv = np.log(df["VIX"])
mu = lv.shift(1).rolling(126).mean()
sd = lv.shift(1).rolling(126).std()
df["z"] = (lv - mu) / sd
df["basis"] = df["f30"] - df["VIX"]
df["slope"] = df["f60"] / df["f30"] - 1
df["dlv5"] = lv.shift(-5) - lv
df["end5"] = pd.Series(df.index, index=df.index).shift(-5)

# P2 base daily returns, indexed by return row date
parts = []
for f in ("results/D1b/daily_returns_weights_design.csv", "results/D1b/daily_returns_weights_validation.csv",
          "results/D2/daily_long_heldout.csv"):
    d = pd.read_csv(PROJ / f, parse_dates=["date"])
    d = d[(d.portfolio == "P2") & (d.variant == "base") & (d.data == "recon")]
    parts.append(d.set_index("date")["ret"])
p2 = pd.concat(parts)
assert not p2.index.duplicated().any()
p2 = p2.reindex(df.index)
lg = np.log1p(p2)
df["p2r5"] = sum(lg.shift(-k) for k in range(1, 6))  # NaN if any of the 5 rows is missing

WIN = {
    "design": ("2007-01-01", "2016-12-30"),
    "validation (descriptive)": ("2017-01-01", "2018-12-31"),
    "reused holdout (descriptive)": ("2019-01-01", "2024-05-31"),
}


def sub(name):
    a, b = WIN[name]
    s = df[(df.index >= a) & (df.end5 <= pd.Timestamp(b))]
    return s


def ols(s, y, xs):
    d = s[[y] + xs].dropna()
    m = sm.OLS(d[y], sm.add_constant(d[xs])).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
    return m, d


res = {"input_sha256": sha256(INPUT), "windows": {}}
for w in WIN:
    s = sub(w)
    r = {}
    cc = s[["z", "basis", "slope"]].dropna()
    r["n_corr"] = len(cc)
    r["corr_z_basis"] = cc.z.corr(cc.basis)
    r["corr_z_slope"] = cc.z.corr(cc.slope)
    m, d = ols(s, "dlv5", ["z"])
    r["vix"] = dict(n=len(d), b=m.params.z, t=m.tvalues.z, r2=m.rsquared, a=m.params.const)
    m0, d0 = ols(s, "p2r5", ["basis", "slope"])
    m1, d1 = ols(s.loc[d0.index], "p2r5", ["basis", "slope", "z"])
    assert len(d0) == len(d1)
    r["p2"] = dict(n=len(d0), r2_base=m0.rsquared, r2_z=m1.rsquared, dr2=m1.rsquared - m0.rsquared,
                   b_z=m1.params.z, t_z=m1.tvalues.z,
                   b_basis0=m0.params.basis, t_basis0=m0.tvalues.basis, b_slope0=m0.params.slope, t_slope0=m0.tvalues.slope,
                   b_basis1=m1.params.basis, t_basis1=m1.tvalues.basis, b_slope1=m1.params.slope, t_slope1=m1.tvalues.slope,
                   start=str(d0.index.min().date()), end=str(d0.index.max().date()))
    res["windows"][w] = r

# Episode concentration (design only): leave-one-year-out, and excluding crisis episodes
s = sub("design")
loyo = []
for y in sorted(set(s.index.year)):
    t = s[s.index.year != y]
    mv, _ = ols(t, "dlv5", ["z"])
    m0, d0 = ols(t, "p2r5", ["basis", "slope"])
    m1, _ = ols(t.loc[d0.index], "p2r5", ["basis", "slope", "z"])
    loyo.append(dict(drop_year=y, vix_b=mv.params.z, vix_t=mv.tvalues.z,
                     p2_bz=m1.params.z, p2_tz=m1.tvalues.z, p2_dr2=m1.rsquared - m0.rsquared))
pd.DataFrame(loyo).to_csv(OUT / "loyo_design.csv", index=False)

EPIS = {"GFC 2008-09..2009-06": ("2008-09-01", "2009-06-30"), "Aug-Oct 2011": ("2011-08-01", "2011-10-31"),
        "Aug-Sep 2015": ("2015-08-15", "2015-09-30"), "Jan-Feb 2016": ("2016-01-01", "2016-02-29")}
mask = pd.Series(True, index=s.index)
for a, b in EPIS.values():
    mask &= ~((s.index >= a) & (s.index <= b))
t = s[mask]
mv, _ = ols(t, "dlv5", ["z"])
m0, d0 = ols(t, "p2r5", ["basis", "slope"])
m1, _ = ols(t.loc[d0.index], "p2r5", ["basis", "slope", "z"])
res["design_ex_episodes"] = dict(episodes=list(EPIS), n=len(d0), vix_b=mv.params.z, vix_t=mv.tvalues.z,
                                 p2_bz=m1.params.z, p2_tz=m1.tvalues.z, p2_dr2=m1.rsquared - m0.rsquared)

# Share of the design z-coefficient's covariance numerator from the top 5% |contribution| days (Frisch-Waugh)
m0, d0 = ols(s, "p2r5", ["basis", "slope"])
zr = sm.OLS(d0.join(s.z).z, sm.add_constant(d0[["basis", "slope"]])).fit().resid
yr = m0.resid
contrib = (zr * yr)
k = int(np.ceil(0.05 * len(contrib)))
top = contrib.abs().sort_values(ascending=False).index[:k]
res["design_p2_top5pct_share"] = float(contrib.loc[top].sum() / contrib.sum())
res["design_p2_top5pct_years"] = pd.Series(top.year).value_counts().to_dict()
vm, vd = ols(s, "dlv5", ["z"])
zc = vd.z - vd.z.mean()
c2 = zc * (vd.dlv5 - vd.dlv5.mean())
top2 = c2.abs().sort_values(ascending=False).index[: int(np.ceil(0.05 * len(c2)))]
res["design_vix_top5pct_share"] = float(c2.loc[top2].sum() / c2.sum())
res["design_vix_top5pct_years"] = pd.Series(top2.year).value_counts().to_dict()

with open(OUT / "r3_results.json", "w") as fh:
    json.dump(res, fh, indent=2, default=float)
print(json.dumps(res, indent=2, default=float))
print(pd.DataFrame(loyo).round(4).to_string())

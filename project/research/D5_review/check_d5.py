"""D5-R independent reviewer recompute of results/D5_context (retrospective, descriptive).

Written without importing or reading src/diagnostics/d5_context.py. Only src/strategy/bootstrap.py (frozen D2
implementation) is imported, for the bootstrap CI check. Reads raw inputs; writes nothing into the repo.
Run from project/:  $HOME/.venvs/sys-inv/bin/python -B research/D5_review/check_d5.py
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "strategy"))
import bootstrap as bs  # noqa: E402  frozen D2 implementation

OUT = ROOT / "results" / "D5_context"
TOL = 1e-9
WIN = {"design": ("2007-07-06", "2016-12-30"), "validation": ("2017-01-03", "2018-12-31"),
       "heldout": ("2019-01-02", "2024-05-31"), "full": ("2007-07-06", "2024-05-31")}
EPIS = [("GFC", "2008-09-01", "2008-11-28"), ("US downgrade", "2011-08-01", "2011-08-31"),
        ("China deval", "2015-08-10", "2015-08-31"), ("Volmageddon", "2018-01-29", "2018-02-28"),
        ("Q4 2018", "2018-10-01", "2018-12-24"), ("COVID", "2020-02-19", "2020-03-23"),
        ("2022 bear", "2022-01-03", "2022-10-12")]
MECH = [("calendar 2017", "2017-01-01", "2017-12-31"), ("Feb 2018", "2018-01-29", "2018-02-28"),
        ("COVID", "2020-02-19", "2020-03-31")]
report = []


def log(name, n, diff, extra=""):
    ok = (diff <= TOL) if np.isfinite(diff) else False
    report.append((name, n, diff, "OK" if ok else "MISMATCH", extra))
    print(f"{'OK ' if ok else 'BAD'} {name:55s} n={n:5d} maxabs={diff:.3e} {extra}")


# ---------------- raw inputs ----------------
wb = pd.read_excel(ROOT / "project.data.xlsx", sheet_name="project.data")[["Date", "SPY", "VIX", "VVIX", "f30", "f90"]]
wb["Date"] = pd.to_datetime(wb["Date"])
wb = wb.sort_values("Date").reset_index(drop=True)
wb["spy_r"] = wb["SPY"] / wb["SPY"].shift(1) - 1.0

parts = []
for f in ["results/D1b/daily_returns_weights_design.csv", "results/D1b/daily_returns_weights_validation.csv",
          "results/D2/daily_long_heldout.csv"]:
    d = pd.read_csv(ROOT / f)
    d = d[(d.portfolio == "P2") & (d.variant == "base") & (d.data == "recon")]
    parts.append(d[["date", "decision_date", "w_spy", "w_f30", "w_f90", "ret"]])
p2 = pd.concat(parts, ignore_index=True)
p2["date"] = pd.to_datetime(p2["date"]); p2["decision_date"] = pd.to_datetime(p2["decision_date"])
assert p2["date"].is_unique and p2["date"].is_monotonic_increasing
df = p2.merge(wb[["Date", "spy_r"]], left_on="date", right_on="Date", how="left").drop(columns="Date")
assert df["spy_r"].notna().all()
wbd = wb[(wb.Date >= "2007-07-06") & (wb.Date <= "2024-05-31")].Date
assert len(wbd) == len(df) and (wbd.values == df.date.values).all(), "stitch gaps"
print("stitched rows", len(df))

# ---------------- D5a blends ----------------
def blend_monthly(s, p, w, dates):
    out = np.empty(len(s)); m = dates.dt.to_period("M").values
    a = b = None; prev = None
    for i in range(len(s)):
        if m[i] != prev:
            a, b = 1.0 - w, w; prev = m[i]
        v0 = a + b
        a *= 1 + s[i]; b *= 1 + p[i]
        out[i] = (a + b) / v0 - 1
    return out


def mdd(r):
    nav = np.r_[1.0, np.cumprod(1 + r)]
    return (nav / np.maximum.accumulate(nav) - 1).min()


def monthly(r, dates):
    return pd.Series(1 + r, index=dates.values).groupby(dates.dt.to_period("M").values).prod() - 1


def metrics(r, s, dates):
    n = len(r); mu = r.mean(); sd = r.std(ddof=1)
    k = math.ceil(0.05 * n)
    mb, ms = monthly(r, dates), monthly(s, dates)
    neg = ms < 0
    x, y = ms[neg].values, mb[neg].values
    dbeta = np.cov(x, y, ddof=1)[0, 1] / np.var(x, ddof=1)
    return dict(n_days=n, n_months=len(mb), ann_return_arith=252 * mu, ann_vol=math.sqrt(252) * sd,
                sharpe_rf0=mu / sd * math.sqrt(252), max_drawdown=mdd(r), worst_month=mb.min(),
                cvar5_daily=np.sort(r)[:k].mean(), beta_spy_daily=np.cov(r, s, ddof=1)[0, 1] / np.var(s, ddof=1),
                corr_spy_daily=np.corrcoef(r, s)[0, 1], downside_beta_monthly=dbeta, n_spy_neg_months=int(neg.sum()))


def window(d, wname):
    a, b = WIN[wname]
    return d[(d.date >= a) & (d.date <= b)].reset_index(drop=True)


for reb, fname in [("monthly", "blends_monthly.csv"), ("daily", "blends_daily.csv")]:
    ref = pd.read_csv(OUT / fname)
    mx = 0.0; cnt = 0; mxd = 0.0
    for wname in WIN:
        d = window(df, wname); s = d.spy_r.values; p = d.ret.values
        base = None
        for w in [0.0, 0.1, 0.2, 0.3]:
            r = blend_monthly(s, p, w, d.date) if reb == "monthly" else (1 - w) * s + w * p
            m = metrics(r, s, d.date)
            if base is None: base = m
            row = ref[(ref.window == wname) & np.isclose(ref.w, w)].iloc[0]
            for k, v in m.items():
                mx = max(mx, abs(v - row[k])); cnt += 1
                if k not in ("n_days", "n_months", "n_spy_neg_months"):
                    mxd = max(mxd, abs((v - base[k]) - row[f"d_{k}_vs_w0"]))
    log(f"{fname} (all 16 rows x metrics)", cnt, mx); log(f"{fname} deltas vs w0", cnt, mxd)

# full-sample monthly blend series (month-start rebalance, continuous across windows)
full = window(df, "full")
for w in (0.1, 0.2, 0.3):
    full[f"b{int(w*100)}"] = blend_monthly(full.spy_r.values, full.ret.values, w, full.date)

# check per-window blend == full-run blend (month boundaries align with windows)
mxw = 0.0
for wname in ("design", "validation", "heldout"):
    d = window(df, wname)
    r = blend_monthly(d.spy_r.values, d.ret.values, 0.2, d.date)
    mxw = max(mxw, np.abs(r - window(full, wname).b20.values).max())
log("blend20 per-window vs full-run series", len(full), mxw)

# ---------------- stress episodes ----------------
ref = pd.read_csv(OUT / "stress_episodes.csv"); mx = 0.0; cnt = 0
for name, a, b in EPIS:
    e = full[(full.date >= a) & (full.date <= b)]
    row = ref[ref.episode == name].iloc[0]
    assert int(row.n_days) == len(e)
    vals = dict(p2_ret=np.prod(1 + e.ret) - 1, p2_maxdd=mdd(e.ret.values), spy_ret=np.prod(1 + e.spy_r) - 1,
                spy_maxdd=mdd(e.spy_r.values), blend20_ret=np.prod(1 + e.b20) - 1, blend20_maxdd=mdd(e.b20.values))
    for k, v in vals.items():
        mx = max(mx, abs(v - row[k])); cnt += 1
log("stress_episodes.csv (7 episodes x 6)", cnt, mx)

# ---------------- worst-decile months ----------------
ref = pd.read_csv(OUT / "worst_decile_months.csv"); mx = 0.0; cnt = 0; setok = True
for wname in WIN:
    d = window(full, wname)
    ms, mp, mb = monthly(d.spy_r.values, d.date), monthly(d.ret.values, d.date), monthly(d.b20.values, d.date)
    k = math.ceil(0.1 * len(ms)); worst = ms.sort_values().index[:k]; oth = ms.index.difference(worst)
    row = ref[ref.window == wname].iloc[0]
    vals = dict(n_months=len(ms), k_worst=k, spy_cutoff_max_worst=ms[worst].max(), spy_mean_worst=ms[worst].mean(),
                spy_mean_other=ms[oth].mean(), p2_mean_worst=mp[worst].mean(), p2_mean_other=mp[oth].mean(),
                p2_diff_worst_minus_other=mp[worst].mean() - mp[oth].mean(),
                p2_share_pos_worst=(mp[worst] > 0).mean(), blend20_mean_worst=mb[worst].mean())
    for kk, v in vals.items():
        mx = max(mx, abs(v - row[kk])); cnt += 1
    setok &= set(str(x) for x in worst) == set(row.worst_months.split(";"))
log("worst_decile_months.csv (4 windows x 10)", cnt, mx, f"month sets equal={setok}")

# ---------------- bootstrap ----------------
ref = pd.read_csv(OUT / "bootstrap_blend20_vs_spy.csv"); mx = 0.0; cnt = 0
for wname in WIN:
    d = window(full, wname)
    a = blend_monthly(d.spy_r.values, d.ret.values, 0.2, d.date)  # blend for this window
    b = d.spy_r.values
    idx = bs.stationary_indices(len(a), 21.0, 10_000, 20261213)
    res = bs.paired_ci(a, b, idx, 0.95)
    row = ref[ref.window == wname].iloc[0]
    my_pt = a.mean() / a.std(ddof=1) * math.sqrt(252) - b.mean() / b.std(ddof=1) * math.sqrt(252)
    pairs = [(my_pt, row.sharpe_diff_point), (res["sharpe_diff_point"], row.sharpe_diff_point),
             (res["sharpe_diff_ci_lo"], row.ci_lo), (res["sharpe_diff_ci_hi"], row.ci_hi),
             (res["sharpe_diff_share_resamples_gt0"], row.share_gt0), (res["sharpe_diff_boot_mean"], row.boot_mean),
             (res["mdd_diff_ci_lo"], row.mdd_ci_lo), (res["mdd_diff_ci_hi"], row.mdd_ci_hi)]
    for u, v in pairs:
        mx = max(mx, abs(u - v)); cnt += 1
    print(f"   boot {wname}: pt {my_pt:.6f} CI [{res['sharpe_diff_ci_lo']:.6f}, {res['sharpe_diff_ci_hi']:.6f}]")
log("bootstrap_blend20_vs_spy.csv (4 x 8)", cnt, mx)

# ---------------- D5b conditions ----------------
pos = {d: i for i, d in enumerate(wb.Date)}
assert (df.decision_date < df.date).all()
gap_ok = all(pos[dd] == pos[d] - 1 for d, dd in zip(df.date, df.decision_date))
print("decision_date is prior workbook session on every row:", gap_ok)


def state_at(wbt, t):
    """Labels at decision close t using ONLY workbook rows with Date <= t (truncated slice)."""
    h = wbt[wbt.Date <= t]
    last = h.iloc[-1]; assert last.Date == t
    vix = last.VIX
    bv = "vix<15" if vix < 15 else ("vix>25" if vix > 25 else "vix15-25")
    c1 = last.f30 / vix - 1; c2 = last.f90 / last.f30 - 1
    b1 = "backwardation" if c1 < 0 else ("mild_contango" if c1 < 0.10 else "steep_contango")
    b2 = "backwardation" if c2 < 0 else ("mild_contango" if c2 < 0.05 else "steep_contango")
    tr = last.SPY / h.SPY.iloc[-22] - 1 if len(h) >= 22 else np.nan
    bt = "down" if tr < 0 else "up"
    if len(h) < 252: bvv = "unassigned"
    else: bvv = "above" if last.VVIX > np.median(h.VVIX.values) else "below"
    return bv, b1, b2, bt, bvv


labs = [state_at(wb, t) for t in df.decision_date]
df[["vix", "c1", "c2", "trend21", "vvix"]] = pd.DataFrame(labs, index=df.index)

# cross-check labels vs stitched file (final cross-check only)
st = pd.read_csv(OUT / "stitched_p2_spy.csv", parse_dates=["date"])
lab_mis = {c: int((st[f"b_{c}"].values != df[c].values).sum()) for c in ["vix", "c1", "c2", "trend21", "vvix"]}
print("label mismatches vs stitched_p2_spy.csv:", lab_mis)
stitch_diff = max(np.abs(st.p2_ret.values - df.ret.values).max(), np.abs(st.spy_ret.values - df.spy_r.values).max(),
                  np.abs(st.blend20_m.values - full.b20.values).max())
log("stitched_p2_spy.csv ret/spy/blend20_m cross-check", len(st), stitch_diff)


def nw_t(x, L=5):
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    s = e @ e / n
    for l in range(1, L + 1):
        s += 2 * (1 - l / (L + 1)) * (e[l:] @ e[:-l]) / n
    return x.mean() / math.sqrt(s / n)


ref = pd.read_csv(OUT / "conditions.csv"); mx = 0.0; cnt = 0; nrow = 0
mykeys = set()
for wname in WIN:
    d = window(df, wname); N = len(d)
    for c in ["vix", "c1", "c2", "trend21", "vvix"]:
        for bkt, g in d.groupby(c, sort=False):
            r = g.ret.values; mykeys.add((c, bkt, wname))
            row = ref[(ref.condition == c) & (ref.bucket == bkt) & (ref.window == wname)]
            if row.empty:
                print("missing row", c, bkt, wname); mx = np.inf; continue
            row = row.iloc[0]; nrow += 1
            nz = r[r != 0]
            vals = dict(n_days=len(r), share_days=len(r) / N, ann_mean=252 * r.mean(),
                        ann_sharpe=r.mean() / r.std(ddof=1) * math.sqrt(252), hit_rate_nonzero=(nz > 0).mean(),
                        hit_rate_all=(r > 0).mean(), nw_t_5lag=nw_t(r), sum_ret_pp=100 * r.sum(),
                        window_sum_ret_pp=100 * d.ret.sum())
            for k, v in vals.items():
                mx = max(mx, abs(v - row[k])); cnt += 1
nz_ref = ref[ref.n_days > 0]  # reference also lists empty buckets (n_days = 0, stats NaN)
refkeys = set(zip(nz_ref.condition, nz_ref.bucket, nz_ref.window))
assert (ref[ref.n_days == 0].sum_ret_pp == 0).all()
log("conditions.csv (all rows x 9 stats)", cnt, mx, f"rows {nrow}/{len(ref)} (rest n_days=0), non-empty keysets equal={mykeys == refkeys}")

# truncation test: labels from a workbook physically truncated at t, and perturbing all data after t
rng = np.random.default_rng(1)
test_dates = list(df.decision_date.iloc[[0, 120, 124, 125, 126, 500, 2390, 2893, 3200, 4256]]) + \
             list(df.decision_date.sample(15, random_state=7))
trunc_mis = 0
for t in test_dates:
    wbt = wb[wb.Date <= t].copy()
    fut = wb.copy(); m = fut.Date > t
    for col in ["SPY", "VIX", "VVIX", "f30", "f90"]:
        fut.loc[m, col] = fut.loc[m, col] * rng.uniform(0.2, 5.0, m.sum())  # scramble the future
    full_lab = df.loc[df.decision_date == t, ["vix", "c1", "c2", "trend21", "vvix"]].iloc[0].tolist()
    if list(state_at(wbt, t)) != full_lab or list(state_at(fut, t)) != full_lab: trunc_mis += 1
print(f"truncation/future-scramble test: {len(test_dates)} dates, mismatches {trunc_mis}")
# full-sample-median counterfactual: would a full-sample VVIX median change labels? (shows the test has power)
fsm = np.median(wb.VVIX); alt = np.where(wb.set_index("Date").loc[df.decision_date, "VVIX"].values > fsm, "above", "below")
print("rows whose VVIX label would differ under a full-sample median:", int((alt != df.vvix.values).sum()))

# ---------------- mechanism ----------------
legs = []
for f in ["results/D1b/inputs_design.csv", "results/D1b/inputs_validation.csv"]:
    x = pd.read_csv(ROOT / f)[["date", "spy_ret", "f30w_ret_base", "f90w_ret_base"]]
    legs.append(x.rename(columns={"f30w_ret_base": "r30", "f90w_ret_base": "r90", "spy_ret": "rs"}))
x = pd.read_csv(ROOT / "results/D2/daily_paired_heldout.csv")[["date", "spy_ret", "f30w_ret_recon", "f90w_ret_recon"]]
legs.append(x.rename(columns={"f30w_ret_recon": "r30", "f90w_ret_recon": "r90", "spy_ret": "rs"}))
L = pd.concat(legs); L["date"] = pd.to_datetime(L.date)
m = df.merge(L, on="date", how="left"); assert m[["rs", "r30", "r90"]].notna().all().all() and len(m) == len(df)
m["cs"], m["c30"], m["c90"] = m.w_spy * m.rs, m.w_f30 * m.r30, m.w_f90 * m.r90
resid = (m.cs + m.c30 + m.c90 - m.ret).abs()
print(f"legs reconcile: max |resid| all {len(m)} rows = {resid.max():.3e} (<=1e-10: {resid.max() <= 1e-10})")
print(f"workbook SPY vs driver SPY max abs diff = {np.abs(m.rs - m.spy_r).max():.3e}")
ref = pd.read_csv(OUT / "mechanism_legs.csv"); mx = 0.0; cnt = 0
for name, a, b in MECH:
    e = m[(m.date >= a) & (m.date <= b)]; row = ref[ref.period == name].iloc[0]
    t0 = e.decision_date.iloc[0]; s0 = wb[wb.Date == t0].iloc[0]
    vals = dict(n_days=len(e), spy_leg_pp=100 * e.cs.sum(), f30_leg_pp=100 * e.c30.sum(), f90_leg_pp=100 * e.c90.sum(),
                legs_total_pp=100 * (e.cs + e.c30 + e.c90).sum(), p2_sum_ret_pp=100 * e.ret.sum(),
                p2_compounded=np.prod(1 + e.ret) - 1, mean_w_spy=e.w_spy.mean(), mean_w_f30=e.w_f30.mean(),
                mean_w_f90=e.w_f90.mean(), spy_leg_return_compounded=np.prod(1 + e.rs) - 1,
                f30_leg_return_compounded=np.prod(1 + e.r30) - 1, f90_leg_return_compounded=np.prod(1 + e.r90) - 1,
                state_VIX=s0.VIX, state_c1=s0.f30 / s0.VIX - 1, state_c2=s0.f90 / s0.f30 - 1)
    for k, v in vals.items():
        mx = max(mx, abs(v - row[k])); cnt += 1
    print(f"   {name}: legs {vals['spy_leg_pp']:.4f}/{vals['f30_leg_pp']:.4f}/{vals['f90_leg_pp']:.4f} "
          f"sum {vals['legs_total_pp']:.6f} vs ret {vals['p2_sum_ret_pp']:.6f}; max daily resid {(e.cs+e.c30+e.c90-e.ret).abs().max():.2e}")
log("mechanism_legs.csv (3 periods x 16)", cnt, mx)

print("\nSUMMARY")
bad = [r for r in report if r[3] != "OK"]
for r in report: print(f"{r[3]:8s} {r[0]:55s} n={r[1]} maxabs={r[2]:.3e} {r[4]}")
print("VERDICT:", "PASS" if not bad and trunc_mis == 0 and gap_ok and all(v == 0 for v in lab_mis.values()) else "BLOCKING")

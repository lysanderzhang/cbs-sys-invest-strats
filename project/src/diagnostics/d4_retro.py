"""D4 retrospective, DESCRIPTIVE diagnostics of P2 on the frozen held-out window (not confirmatory evidence).
Run: $HOME/.venvs/sys-inv/bin/python project/src/diagnostics/d4_retro.py
Only archived D2 files enter the calculations. No strategy engine is run."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
LABEL = "retrospective, descriptive"
OUT = PROJECT / "results" / "D4_retro"
D2 = PROJECT / "results" / "D2"
ANN, CAP, GCAP, TGT = 252, 0.25, 2.0, 0.10
OUT.mkdir(exist_ok=True)

# ------------------------------------------------------------------ inputs
long = pd.read_csv(D2 / "daily_long_heldout.csv", parse_dates=["date", "decision_date"])
long = long[(long.portfolio == "P2") & (long.variant == "base") & (long.data == "recon")].reset_index(drop=True)
pair = pd.read_csv(D2 / "daily_paired_heldout.csv", parse_dates=["date"])
met = pd.read_csv(D2 / "metrics.csv")
legann = pd.read_csv(D2 / "leg_attribution_annual.csv")
assert (long.date.values == pair.date.values).all() and len(long) == 1363
H = long.merge(pair[["date", "spy_ret", "f30w_ret_recon", "f90w_ret_recon", "P2_base_ret"]], on="date")
r = H.ret.values
checks = []


def chk(name, ok, detail):
    checks.append({"check": name, "pass": bool(ok), "detail": detail, "label": LABEL})


frames = {"heldout": H}


def ann_stats(x):
    x = np.asarray(x, float)
    mu, sd = x.mean() * ANN, x.std(ddof=1) * np.sqrt(ANN)
    return mu, sd, mu / sd


# The first 62 decision dates in D2 lack a full trailing risk window.
dates_idx = pd.DatetimeIndex(pair.date)
assert dates_idx.is_unique and dates_idx.is_monotonic_increasing
r30 = pair.f30w_ret_recon.to_numpy()
r90 = pair.f90w_ret_recon.to_numpy()
spy = pair.spy_ret.to_numpy()


def decisions(df):
    """One row per scheduled refresh/entry decision, with derived sigma and unconstrained scale (label: derived)."""
    d = df[df.decision_action.isin(["refresh", "entry"])].drop_duplicates("decision_date")
    rows = []
    for _, x in d.iterrows():
        t = dates_idx.get_indexer([x.decision_date])[0]
        beta, h = x.w_spy / x.w_f30, -x.w_f90 / x.w_f30        # unit_w = (-beta, -1, h); W = k*scale*unit_w
        sig = np.nan
        if t >= 62:
            sl = slice(t - 62, t + 1)
            u = -r30[sl] + h * r90[sl] - beta * spy[sl]
            sig = u.std(ddof=1) * np.sqrt(ANN)
        k = TGT / sig
        gross_unit = abs(beta) + 1 + abs(h)
        scale = min(1.0, CAP / k, GCAP / (k * gross_unit)) if t >= 62 else np.nan
        rows.append({"decision_date": x.decision_date, "action": x.decision_action, "beta": beta, "h": h,
                     "sigma_derived": sig, "k_unconstrained": k, "gross_unit": gross_unit,
                     "uncon_gross": k * gross_unit, "cap_scale_derived": scale,
                     "w_f30_engine": abs(x.w_f30), "w_f30_rederived": k * scale,
                     "gross_engine": abs(x.w_spy) + abs(x.w_f30) + abs(x.w_f90),
                     "f30_cap_binds": k > CAP + 1e-12, "gross_cap_binds": k * gross_unit > GCAP + 1e-12,
                     "binding_is_gross": GCAP / (k * gross_unit) < CAP / k - 1e-12 and scale < 1,
                     "exante_vol_at_refresh": abs(x.w_f30) * sig})
    result = pd.DataFrame(rows)
    for col in ("f30_cap_binds", "gross_cap_binds", "binding_is_gross"):
        result[col] = result[col].astype("boolean").mask(result.sigma_derived.isna())
    return result


DEC = {"heldout": decisions(H)}
for k, d in DEC.items():
    chk("complete D2 refresh windows", d.sigma_derived.notna().equals(
        d.decision_date >= dates_idx[62]), f"{d.sigma_derived.count()} of {len(d)}")
    unc = ~d.f30_cap_binds & ~d.gross_cap_binds
    err = (d.w_f30_engine - d.w_f30_rederived).abs()
    chk(f"derived sigma reproduces engine |w_f30| ({k}, eligible refresh decisions)", err.max() < 1e-8,
        f"max abs diff {err.max():.2e}; uncapped decisions n={int(unc.sum())} max {err[unc].max() if unc.any() else float('nan'):.2e}")

# D2 records daily targets AFTER both caps, including on non-refresh days.
# Equality to the front cap establishes that the raw scale was at least 25%
# up to storage precision. A strict inequality needs reconstructed estimates.
on_target_cap = (H.target_f30_at_decision.abs() - CAP).abs() < 1e-12
refresh = H.decision_action.isin(["refresh", "entry"])
chk("archived target applied on refresh dates",
    (H.loc[refresh, "target_f30_at_decision"] == H.loc[refresh, "w_f30"]).all(),
    f"{refresh.sum()} refreshes, {on_target_cap.sum()} of {len(H)} daily targets at cap")


# ------------------------------------------------------------------ windows
WIN = {
    "full_heldout": lambda d: np.ones(len(d), bool),
    "ex_2020": lambda d: d.date.dt.year != 2020,
    "only_2020": lambda d: d.date.dt.year == 2020,
    "2019_2021": lambda d: (d.date >= "2019-01-01") & (d.date <= "2021-12-31"),
    "2019_2021_ex_2020": lambda d: (d.date >= "2019-01-01") & (d.date <= "2021-12-31") & (d.date.dt.year != 2020),
    "2022-01_2024-05": lambda d: d.date >= "2022-01-01",
}
mask = {k: np.asarray(f(H), bool) for k, f in WIN.items()}

# ------------------------------------------------------------------ checks: metrics.csv reproduction
row = met[(met.series == "P2 base") & (met.window == "heldout")].iloc[0]
mu, sd, sh = ann_stats(r)
chk("P2 held-out metrics reproduce metrics.csv (ann_ret, vol, Sharpe) to 5e-9 (8-dp storage floor; actual max about 3e-9)",
    max(abs(mu - row.ann_return_arith), abs(sd - row.ann_vol), abs(sh - row.sharpe_rf0)) < 5e-9,
    f"diffs {mu - row.ann_return_arith:.2e}, {sd - row.ann_vol:.2e}, {sh - row.sharpe_rf0:.2e} (metrics.csv stored at 8 dp, so 5e-9 rounding is the floor)")
chk("long-file ret equals paired P2_base_ret (1e-12)", np.abs(H.ret - H.P2_base_ret).max() < 1e-12,
    f"max {np.abs(H.ret - H.P2_base_ret).max():.2e}")
C = pd.DataFrame({"f30": H.w_f30 * H.f30w_ret_recon, "f90": H.w_f90 * H.f90w_ret_recon, "spy": H.w_spy * H.spy_ret})
resid = (C.sum(axis=1) - H.ret).abs()
# run_d2.py exports each of three weights, three returns and the total
# to ten decimal places. Expand each product around its archived values.
q = 0.5e-10
weights = H[["w_f30", "w_f90", "w_spy"]].abs().sum(axis=1)
returns = H[["f30w_ret_recon", "f90w_ret_recon", "spy_ret"]].abs().sum(axis=1)
roundoff = 16 * np.finfo(float).eps * (1 + C.abs().sum(axis=1) + H.ret.abs())
bound = q * (1 + weights + returns) + 3 * q**2 + roundoff
chk("daily leg residual within per-row rounding bound", (resid <= bound).all(),
    f"max residual {resid.max():.6g}, max fraction of bound {(resid / bound).max():.6g}")


# ------------------------------------------------------------------ 1. claims
H["atcap"] = (H.w_f30.abs() - CAP).abs() < 1e-12
share_days = H.atcap.mean()
ex20 = ann_stats(r[mask["ex_2020"]])
post = ann_stats(r[mask["2022-01_2024-05"]])
claims = [
    ("(a) front-leg |w_f30|=25% cap, share of held-out trading days", 0.9501, share_days),
    ("(b) ex-2020 ann. return", 0.0471, ex20[0]), ("(b) ex-2020 ann. vol", 0.0407, ex20[1]),
    ("(b) ex-2020 Sharpe", 1.15783, ex20[2]),
    ("(c) 2022-01..2024-05 ann. return", 0.0081, post[0]), ("(c) 2022-01..2024-05 ann. vol", 0.0370, post[1]),
    ("(c) 2022-01..2024-05 Sharpe", 0.21923, post[2])]
tol = {0.9501: 5e-5, 0.0471: 5e-5, 0.0407: 5e-5, 1.15783: 5e-6, 0.0081: 5e-5, 0.0370: 5e-5, 0.21923: 5e-6}
pd.DataFrame([{"claim": c, "preliminary_value": p, "recomputed_value": v, "abs_diff": abs(v - p),
               "verdict": "confirmed" if abs(v - p) <= tol[p] else "NOT confirmed", "label": LABEL}
              for c, p, v in claims]).to_csv(OUT / "claims_check.csv", index=False)

# ------------------------------------------------------------------ 2. cap binding
def cap_rows(name, df, dec):
    inv = (df.w_f30.abs() > 0)
    atc = (df.w_f30.abs() - CAP).abs() < 1e-12
    gat = (df[["w_spy", "w_f30", "w_f90"]].abs().sum(axis=1) - GCAP).abs() < 1e-9
    return {"window": name, "n_return_days": len(df), "n_invested_days": int(inv.sum()),
            "share_days_wf30_at_cap": atc.mean(), "share_invested_days_wf30_at_cap": atc[inv].mean(),
            "share_days_gross_at_cap": gat.mean(), "min_abs_wf30": df.w_f30.abs().min(),
            "n_refresh_entry_decisions": len(dec), "n_derived": dec.sigma_derived.count(),
            "share_refresh_f30_cap_binds_derived": dec.f30_cap_binds.mean(),
            "share_refresh_gross_cap_exceeded_derived": dec.gross_cap_binds.mean(),
            "share_refresh_gross_is_binding_constraint_derived": dec.binding_is_gross.mean(),
            "share_refresh_engine_wf30_at_cap": ((dec.w_f30_engine - CAP).abs() < 1e-12).mean(),
            "share_refresh_engine_gross_at_cap": ((dec.gross_engine - GCAP).abs() < 1e-9).mean(),
            "label": LABEL}


cb = [cap_rows(k, frames[k], DEC[k]) for k in frames]
for k in ("2019_2021", "2022-01_2024-05", "only_2020"):
    sub = H[mask[k]]
    dd = DEC["heldout"]
    dsel = dd[dd.decision_date.isin(sub.decision_date)]
    cb.append(cap_rows("heldout " + k, sub, dsel))
cbdf = pd.DataFrame(cb)
cbdf.to_csv(OUT / "cap_binding.csv", index=False)
chk("share of days at cap = share via independent count", abs(share_days - (H.w_f30.abs().round(12) == CAP).mean()) < 1e-12,
    f"{share_days:.6f}")

# ------------------------------------------------------------------ vol target vs realized
vt = []
for k, df in frames.items():
    vol = df.ret.std(ddof=1) * np.sqrt(ANN)
    vt.append({"section": "realized_vol_full", "window": k, "n": len(df), "stat": "ann_vol", "value": vol,
               "target": TGT, "ratio_to_target": vol / TGT, "label": LABEL})
for y, g in H.groupby(H.date.dt.year):
    vol = g.ret.std(ddof=1) * np.sqrt(ANN)
    vt.append({"section": "realized_vol_calendar_year", "window": f"heldout {y}", "n": len(g), "stat": "ann_vol",
               "value": vol, "target": TGT, "ratio_to_target": vol / TGT, "label": LABEL})
for k, df in frames.items():
    rv = df.ret.rolling(63).std(ddof=1).dropna() * np.sqrt(ANN)
    for q in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 1):
        vt.append({"section": "rolling_63d_realized_vol", "window": k, "n": len(rv), "stat": f"p{int(q*100)}",
                   "value": rv.quantile(q), "target": TGT, "ratio_to_target": rv.quantile(q) / TGT, "label": LABEL})
    vt.append({"section": "rolling_63d_realized_vol", "window": k, "n": len(rv), "stat": "share_windows_vol>=10%",
                "value": (rv >= TGT).mean(), "target": TGT, "ratio_to_target": np.nan, "label": LABEL})
for k, d in DEC.items():
    for nm, ser, tg in (("sigma_derived (hedged unit, 63d, ann.)", d.sigma_derived, np.nan),
                        ("k_unconstrained = 0.10/sigma (derived)", d.k_unconstrained, CAP),
                        ("unconstrained |w_f30| / cap 0.25 (derived)", d.k_unconstrained / CAP, 1.0),
                        ("unconstrained gross = k*(1+|beta|+|h|) (derived)", d.uncon_gross, GCAP),
                        ("engine |w_f30| at refresh", d.w_f30_engine, CAP),
                        ("ex-ante vol at refresh = |w_f30|*sigma (derived)", d.exante_vol_at_refresh, TGT)):
        for q in (0.1, 0.5, 0.9):
            vt.append({"section": "refresh_decisions", "window": k, "n": ser.count(), "stat": f"{nm} p{int(q*100)}",
                       "value": ser.quantile(q), "target": tg,
                       "ratio_to_target": ser.quantile(q) / tg if tg == tg else np.nan, "label": LABEL})
pd.DataFrame(vt).to_csv(OUT / "vol_target_vs_realized.csv", index=False)
pd.concat({k: v for k, v in DEC.items()}, names=["window"]).reset_index(level=0).assign(label=LABEL).to_csv(
    OUT / "refresh_level_derived.csv", index=False)

# ------------------------------------------------------------------ 3. subperiod metrics
sp = []
for k, mk in mask.items():
    x = r[mk]
    mu, sd, sh = ann_stats(x)
    sp.append({"window": k, "start": H.date[mk].min().date(), "end": H.date[mk].max().date(), "n_days": len(x),
               "ann_return_arith": mu, "ann_vol": sd, "sharpe_rf0": sh, "total_compounded_return": np.prod(1 + x) - 1,
               "sum_daily_ret": x.sum(), "worst_day": x.min(), "best_day": x.max(),
               "share_days_wf30_at_cap": H.atcap[mk].mean(), "label": LABEL})
pd.DataFrame(sp).to_csv(OUT / "subperiod_metrics.csv", index=False)

# leg attribution
la = []
for k, mk in mask.items():
    n = int(mk.sum())
    s = C[mk].sum()
    la.append({"window": k, "n_days": n, **{f"contrib_{l}_sum": s[l] for l in ("f30", "f90", "spy")},
               "contrib_total_sum": s.sum(),
               **{f"contrib_{l}_ann": s[l] * ANN / n for l in ("f30", "f90", "spy")},
               "contrib_total_ann": s.sum() * ANN / n,
               "avg_w_f30": H.w_f30[mk].mean(), "avg_w_f90": H.w_f90[mk].mean(), "avg_w_spy": H.w_spy[mk].mean(),
               "avg_gross": (H.w_f30.abs() + H.w_f90.abs() + H.w_spy.abs())[mk].mean(),
               "f30w_ret_mean_ann": H.f30w_ret_recon[mk].mean() * ANN, "f90w_ret_mean_ann": H.f90w_ret_recon[mk].mean() * ANN,
               "spy_ret_mean_ann": H.spy_ret[mk].mean() * ANN,
               "f30w_ret_vol_ann": H.f30w_ret_recon[mk].std() * np.sqrt(ANN), "f90w_ret_vol_ann": H.f90w_ret_recon[mk].std() * np.sqrt(ANN),
               "label": LABEL})
pd.DataFrame(la).to_csv(OUT / "leg_attribution_subperiods.csv", index=False)
# reconcile with D2 annual file (sums of daily contributions by year)
a = legann[(legann.portfolio == "P2") & (legann.variant == "base") & (legann.window == "heldout") & (legann.year != "window_total")].copy()
a["year"] = a.year.astype(int)
mine = C.groupby(H.date.dt.year).sum()
dif = max(abs(mine.loc[a.year, "f30"].values - a.contrib_f30.values).max(), abs(mine.loc[a.year, "f90"].values - a.contrib_f90.values).max(),
          abs(mine.loc[a.year, "spy"].values - a.contrib_spy.values).max())
chk("leg contributions by year reconcile with leg_attribution_annual.csv (1e-9)", dif < 1e-9, f"max abs diff {dif:.2e}")
dif2 = abs(mine.loc[[2019, 2020, 2021]].sum().sum() - a[a.year <= 2021].sum_legs.sum())
chk("2019-2021 leg total reconciles with annual file", dif2 < 1e-9, f"{dif2:.2e}")

# concentration
cc = []
for nm, mk in (("full_heldout", mask["full_heldout"]), ("ex_2020", mask["ex_2020"])):
    x = pd.Series(r[mk], index=H.date[mk])
    tot = x.sum()
    for n in (5, 10):
        top = x.nlargest(n)
        ex = x.drop(top.index)
        mu0, sd0, sh0 = ann_stats(ex.values)
        cc.append({"window": nm, "top_n_days": n, "sum_top_n": top.sum(), "sum_all_days": tot,
                   "share_of_sum_daily_ret": top.sum() / tot,
                   "compounded_return_all": np.prod(1 + x.values) - 1,
                   "compounded_return_excl_top_n": np.prod(1 + ex.values) - 1,
                   "ann_return_excl_top_n_arith": mu0, "sharpe_excl_top_n_days_removed": sh0,
                   "n_top_days_in_2020": int((top.index.year == 2020).sum()),
                   "top_dates": ";".join(f"{d.date()}:{v:.4f}" for d, v in top.items()), "label": LABEL})
pd.DataFrame(cc).to_csv(OUT / "concentration.csv", index=False)

# ------------------------------------------------------------------ write checks, hashes
ch = pd.DataFrame(checks)
ch.to_csv(OUT / "checks.csv", index=False)
inputs = ["daily_long_heldout.csv", "daily_paired_heldout.csv", "metrics.csv", "leg_attribution_annual.csv"]
hashes = {f"results/D2/{name}": hashlib.sha256((D2 / name).read_bytes()).hexdigest() for name in inputs}
pd.DataFrame([{"input": k, "sha256": v} for k, v in hashes.items()]).to_csv(OUT / "inputs_sha256.csv", index=False)
print("python", sys.executable)
print(ch[["check", "pass"]].to_string())
if not ch["pass"].all():
    raise SystemExit("D4 reconciliation failed")

"""D2x descriptive trend / expiry / slope-artefact diagnostics (no rules, no tests).
Run: $HOME/.venvs/sys-inv/bin/python project/src/diagnostics/d2x.py
Reads existing P1/P2 base-recon daily returns; writes only results/D2x/*.csv."""
import sys
from pathlib import Path
import numpy as np, pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "src"))
from strategy.config import Config, INPUT, SHEET
from strategy.data import load_raw, trading_days_to_f1, Market, sha256

OUT = PROJECT / "results" / "D2x"; OUT.mkdir(parents=True, exist_ok=True)
R = PROJECT / "results"
FILES = [R/"D1b/daily_returns_weights_design.csv", R/"D1b/daily_returns_weights_validation.csv", R/"D2/daily_long_heldout.csv"]
WIN = {"design": ("2007-01-01", "2016-12-31"), "validation": ("2017-01-01", "2018-12-31"),
       "held-out (post-run, descriptive)": ("2019-01-01", "2024-05-31")}
BK = ["0-2", "3-5", "6-10", "11-15", "16+"]
def bucket(x): return np.select([x <= 2, x <= 5, x <= 10, x <= 15], BK[:4], BK[4])

raw = load_raw(INPUT, SHEET); cfg = Config()
n = len(raw); dates = raw["Date"].values.astype("datetime64[D]")
tdte = trading_days_to_f1(dates, raw["F1x"].values) if "F1x" in raw else None
m = Market(raw, tdte, cfg)
idx = pd.Series(np.arange(n), index=raw["Date"])
gate_open = (raw["f60"] >= raw["f30"]).values            # at row t: open iff f60 >= f30
spy = raw["SPY"].values
tsmom = np.full(n, np.nan); tsmom[252:] = np.sign(np.log(spy[252:] / spy[:-252]))
vixflag = np.zeros(n, bool)
for i in range(n):
    try:
        vixflag[i] = any(k == "VIX" and w > 0 for T in (30, 60) for k, w, _, _ in m.basket(i, T))
    except ValueError:
        vixflag[i] = False
F = m.F
s_int = (raw["f60"] / raw["f30"] - 1).values
s_con = np.where(tdte <= 2, F[:, 2] / F[:, 1] - 1, F[:, 1] / F[:, 0] - 1)

# ---- daily panel
frames = []
for f in FILES:
    d = pd.read_csv(f); d = d[(d.portfolio.isin(["P1", "P2"])) & (d.variant == "base") & (d.data == "recon")]
    d["file_gate"] = d["gate_open_at_decision"] if "gate_open_at_decision" in d else np.nan
    frames.append(d)
d = pd.concat(frames, ignore_index=True)
d["date"] = pd.to_datetime(d["date"]); d["decision_date"] = pd.to_datetime(d["decision_date"])
d["window"] = None
for w, (lo, hi) in WIN.items():
    d.loc[(d.date >= lo) & (d.date <= hi), "window"] = w
assert d.window.notna().all()
i = idx.reindex(d.decision_date).values.astype(int); d["i"] = i
assert (dates[i + 1] == d.date.values.astype("datetime64[D]")).all(), "date != next workbook row"
d["gate_open"] = gate_open[i]; d["gate_prev_open"] = gate_open[i - 1]
d["state"] = np.where(np.isnan(tsmom[i]), "n/a (<252 rows)", np.where(tsmom[i] > 0, "up", "down"))
d["tdte"] = tdte[i]; d["bucket"] = bucket(d.tdte.values)
d["vixnode"] = np.where(vixflag[i], "VIX-node", "no VIX node")
d["s_int"] = s_int[i]; d["s_con"] = s_con[i]
d["disagree"] = (d.s_int < 0) != (d.s_con < 0)
d["exit"] = d.gate_prev_open & ~d.gate_open
d["reentry"] = ~d.gate_prev_open & d.gate_open
d["closed"] = ~d.gate_open

def stats(g, tot):
    r = g["ret"]; nn = len(r)
    mu = r.mean() if nn else np.nan; sd = r.std(ddof=1) if nn > 1 else np.nan
    return {"n_days": nn, "mean_daily": mu, "ann_mean": mu * 252, "ann_vol": sd * np.sqrt(252),
            "sharpe": (mu * 252) / (sd * np.sqrt(252)) if sd and sd > 0 else np.nan,
            "sum_ret": r.sum(), "share_of_total": r.sum() / tot if tot else np.nan}
def gate_cols(g, P):
    if P != "P1": return {}
    return {"closed_days": int(g.closed.sum()), "closed_share_of_days": g.closed.mean() if len(g) else np.nan,
            "gate_exits": int(g.exit.sum()), "gate_reentries": int(g.reentry.sum())}

def table(col, order):
    rows = []
    for w in WIN:
        for P in ("P1", "P2"):
            sub = d[(d.window == w) & (d.portfolio == P)]; tot = sub.ret.sum()
            for k in order:
                g = sub[sub[col] == k]
                if len(g) == 0 and k not in ("up", "down") and col == "state": continue
                rows.append({"window": w, "portfolio": P, col: k, **stats(g, tot), **gate_cols(g, P)})
    return pd.DataFrame(rows)
tr = table("state", ["up", "down", "n/a (<252 rows)"]); tr.to_csv(OUT/"trend_by_state.csv", index=False, float_format="%.8g")
ex = table("bucket", BK); ex.to_csv(OUT/"expiry_by_bucket.csv", index=False, float_format="%.8g")
vx = table("vixnode", ["VIX-node", "no VIX node"]); vx.to_csv(OUT/"vixnode_split.csv", index=False, float_format="%.8g")
# VIX-node by bucket too
rows = []
for w in WIN:
    sub = d[(d.window == w)]
    for (b, v), g in sub[sub.portfolio == "P1"].groupby(["bucket", "vixnode"]):
        rows.append({"window": w, "bucket": b, "vixnode": v, "n_days_P1": len(g), "P1_sum_ret": g.ret.sum(),
                     "P1_closed_days": int(g.closed.sum()), "P1_exits": int(g.exit.sum())})
pd.DataFrame(rows).to_csv(OUT/"vixnode_by_bucket_P1.csv", index=False, float_format="%.8g")

# ---- slope artefact (P1 rows)
rows = []
p1 = d[d.portfolio == "P1"]
for w in WIN:
    sw = p1[p1.window == w]
    for b in BK + ["ALL"]:
        g = sw if b == "ALL" else sw[sw.bucket == b]
        ok = g[["s_int", "s_con"]].dropna()
        dis = g[g.disagree]; agr = g[~g.disagree]
        rows.append({"window": w, "bucket": b, "n_days": len(g), "n_disagree": len(dis),
                     "share_disagree": len(dis)/len(g) if len(g) else np.nan,
                     "disagree_int_closed_con_open": int(((g.s_int < 0) & ~(g.s_con < 0)).sum()),
                     "disagree_int_open_con_closed": int((~(g.s_int < 0) & (g.s_con < 0)).sum()),
                     "P1_mean_ret_disagree": dis.ret.mean() if len(dis) else np.nan,
                     "P1_sum_ret_disagree": dis.ret.sum(), "P1_mean_ret_agree": agr.ret.mean() if len(agr) else np.nan,
                     "corr_s_int_s_con": ok.s_int.corr(ok.s_con) if len(ok) > 2 else np.nan})
sa = pd.DataFrame(rows); sa.to_csv(OUT/"slope_artefact.csv", index=False, float_format="%.8g")

# ---- checks
ck = []
for w in WIN:
    for P in ("P1", "P2"):
        sub = d[(d.window == w) & (d.portfolio == P)]; tot = sub.ret.sum()
        for col in ("state", "bucket", "vixnode"):
            s = sub.groupby(col).ret.sum().sum()
            ck.append({"check": f"sum_by_{col}_equals_total", "window": w, "portfolio": P, "value": s - tot,
                       "detail": f"total={tot:.10f}", "pass": abs(s - tot) <= 1e-12})
ho = p1[p1.window.str.startswith("held-out")]
mt = (ho.gate_open == ho.file_gate.astype(bool)).mean()
ck.append({"check": "derived_gate_vs_gate_open_at_decision_heldout", "window": "held-out", "portfolio": "P1",
           "value": mt, "detail": f"n={len(ho)}", "pass": mt == 1.0})
for w in ("design", "validation"):
    sw = p1[p1.window == w]
    flat = sw.w_f30 == 0; mt = (flat == ~sw.gate_open).mean()
    mism = sw[flat != ~sw.gate_open]
    ck.append({"check": "derived_closed_iff_P1_w_f30_zero", "window": w, "portfolio": "P1", "value": mt,
               "detail": f"n={len(sw)}; mismatches={len(mism)} (gate closed & w!=0: {int(((~mism.gate_open)&(mism.w_f30!=0)).sum())}; open & w==0: {int((mism.gate_open&(mism.w_f30==0)).sum())})",
               "pass": mt == 1.0})
ck.append({"check": "P1_P2_same_rows", "window": "all", "portfolio": "", "value": int((d.portfolio=="P1").sum()-(d.portfolio=="P2").sum()), "detail": "", "pass": (d.portfolio=="P1").sum()==(d.portfolio=="P2").sum()})
ck.append({"check": "tsmom_na_rows", "window": "all", "portfolio": "P1", "value": int((p1.state.str.startswith("n/a")).sum()), "detail": "rows with <252 workbook rows history", "pass": True})
pd.DataFrame(ck).to_csv(OUT/"checks.csv", index=False, float_format="%.10g")
pd.DataFrame([{"file": str(p.relative_to(PROJECT)), "sha256": sha256(p)} for p in [INPUT] + FILES]).to_csv(OUT/"inputs_sha256.csv", index=False)
print(pd.DataFrame(ck).to_string())

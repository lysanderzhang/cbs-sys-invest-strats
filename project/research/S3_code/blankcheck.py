"""Blank-day look-ahead check: within rows where |f30-VIX|/VIX > 0.062 (basis rule would trade),
compare held vs blank on |f30w_ret| and on would-be-direction returns at k = -4..+10. AUC only, no P&L."""
import sys
from datetime import datetime

import numpy as np
import openpyxl
import pandas as pd
from sklearn.metrics import roc_auc_score

CUT = datetime(2019, 1, 1)
wb = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True)


def rd(ws, cols):
    it = ws.iter_rows(values_only=True)
    h = list(next(it))
    ix = [h.index(c) for c in cols]
    out = []
    for r in it:
        if r[0] is None:
            continue
        if r[0] >= CUT:
            break
        out.append([r[0]] + [r[i] for i in ix])
    return pd.DataFrame(out, columns=["Date"] + cols).set_index("Date")


d = rd(wb["project.data"], ["VIX", "f30", "f30w_ret"])
s = rd(wb["project.sampleStrategy"], ["SPY_ret", "SPY_alloc"])
num = lambda v: float(v) if isinstance(v, (int, float)) else np.nan
df = pd.concat([d, s], axis=1).apply(lambda c: c.map(num))
df["basis"] = df.f30 - df.VIX
df["rb"] = (df.basis / df.VIX).abs()
df["dir"] = -np.sign(df.basis)
for k in range(-4, 11):
    df[f"f{k}"] = df.f30w_ret.shift(-k)
    df[f"s{k}"] = df.SPY_ret.shift(-k)
df = df[df.index >= df.index[df.SPY_alloc.notna()].min()].iloc[:-10]
df["held"] = df.SPY_alloc.notna().astype(int)
for name, g in [("all", df[df.rb > 0.062]),
                ("design", df[(df.rb > 0.062) & (df.index <= datetime(2016, 12, 31))]),
                ("validation", df[(df.rb > 0.062) & (df.index > datetime(2016, 12, 31))])]:
    print(f"== {name}: n rows rb>0.062 {len(g)}, blank share {1 - g.held.mean():.4f}, last t {g.index.max().date()}")
    print("  k  AUC(held,-|f30w_ret|)  AUC(held,dir*f30w_ret)  AUC(held,dir*SPY_ret)")
    for k in range(-4, 11):
        print(f"{k:+3d}  {roc_auc_score(g.held, -g[f'f{k}'].abs()):.3f}  "
              f"{roc_auc_score(g.held, g.dir * g[f'f{k}']):.3f}  {roc_auc_score(g.held, g.dir * g[f's{k}']):.3f}")

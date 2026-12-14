"""Timing alignment: sign(alloc[t]) vs -sign(basis[t+j]) and rank corr |f30_alloc[t]| vs |basis/VIX|[t+j], j=-2..+2. Pre-2019 only."""
import sys
from datetime import datetime
import numpy as np, openpyxl, pandas as pd
from scipy.stats import spearmanr
CUT = datetime(2019, 1, 1)
wb = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True)
def rd(ws, cols):
    it = ws.iter_rows(values_only=True); h = list(next(it)); ix = [h.index(c) for c in cols]; out = []
    for r in it:
        if r[0] is None: continue
        if r[0] >= CUT: break
        out.append([r[0]] + [r[i] for i in ix])
    return pd.DataFrame(out, columns=["Date"] + cols).set_index("Date")
d = rd(wb["project.data"], ["VIX", "f30", "f60"]); s = rd(wb["project.sampleStrategy"], ["SPY_alloc", "f30_alloc"])
num = lambda v: float(v) if isinstance(v, (int, float)) else np.nan
df = pd.concat([d, s], axis=1).apply(lambda c: c.map(num))
df["basis"] = df.f30 - df.VIX; df["rb"] = (df.basis / df.VIX).abs(); df["slope"] = df.f60 / df.f30 - 1
for j in range(-2, 3):
    df[f"b{j}"] = df.basis.shift(-j); df[f"rb{j}"] = df.rb.shift(-j); df[f"sl{j}"] = df.slope.shift(-j)
df = df[df.index >= df.index[df.SPY_alloc.notna()].min()].iloc[:-10]
for w, g in [("design", df[df.index <= datetime(2016, 12, 31)]), ("validation", df[df.index > datetime(2016, 12, 31)])]:
    h = g[g.SPY_alloc.notna()]
    print(f"== {w} held n={len(h)}")
    for j in range(-2, 3):
        print(f"  j={j:+d}: sign match f30_alloc vs -sign(basis) {(np.sign(h.f30_alloc) == -np.sign(h[f'b{j}'])).mean():.4f}; "
              f"vs -sign(slope) {(np.sign(h.f30_alloc) == -np.sign(h[f'sl{j}'])).mean():.4f}; "
              f"rank corr |f30_alloc| vs rb {spearmanr(h.f30_alloc.abs(), h[f'rb{j}']).statistic:.4f}; "
              f"rank corr f30_alloc vs basis {spearmanr(h.f30_alloc, h[f'b{j}']).statistic:.4f}")

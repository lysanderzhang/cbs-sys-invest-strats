"""D1c end-to-end computation: D1b data treatment and engine, walk-forward PDV signals, gated portfolios.

Portfolios (all on the D1b engine `simulate_weekly_gated`, unit = short f30 + trailing-beta SPY hedge):
    P0  ungated                          (D1b P0)
    P1  inversion gate f60 >= f30         (D1b P1)
    P4  PDV gate: closed iff VIX - RVhat < 0                         (SPEC R2 approved (c))
    V1  PDV gate with threshold c = -1.08933
    V2  union: closed if the inversion gate OR the P4 PDV gate is closed
    V3  P4 with theta frozen at the 2016-12-30 fit from 2017 on
    V4  P4 with RVhat replaced by trailing 21-day realized vol (vol points, known at close t)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .data import Market, treat_leg
from .engine import held_weights, portfolio_returns, refresh_schedule, simulate_weekly_gated, turnover
from .pdv import PDVConfig, gates, walk_forward
from .pipeline import DATA_VARIANTS, VARIANTS

PORTFOLIOS_D1C = ("P0", "P1", "P4", "V1", "V2", "V3", "V4")
GATED = PORTFOLIOS_D1C[1:]


def run_d1c(raw: pd.DataFrame, tdte: np.ndarray, cfg, week_end: np.ndarray, pcfg: PDVConfig,
            gate_override: dict | None = None) -> dict:
    """gate_override: optional {portfolio: gate_open array} (used only by unit checks)."""
    m = Market(raw, tdte, cfg)
    refresh, skipped = refresh_schedule(np.asarray(week_end[: m.n]), m.tdte, cfg)
    r30b, r30p, log30, diag30 = treat_leg(m, "f30")
    r90b, r90p, log90, diag90 = treat_leg(m, "f90")
    R = {"recon": np.column_stack([m.spy_ret, r30b, r90b]),
         "pub": np.column_stack([m.spy_ret, r30p, r90p])}
    sig = walk_forward(m.dates, m.spy, m.vix, pcfg)
    G = gates(sig, m.level["f30"], m.level["f60"], pcfg)
    G["P0"] = None
    if gate_override:
        G.update(gate_override)
    sims = {}
    for dv in DATA_VARIANTS:
        for p in PORTFOLIOS_D1C:
            sims[(p, dv)] = simulate_weekly_gated(R[dv][:, 1], R[dv][:, 2], m.spy_ret, G[p], cfg, refresh, skipped)
    series = {}
    for p in PORTFOLIOS_D1C:
        for v, (dv, lag) in VARIANTS.items():
            H = held_weights(sims[(p, dv)]["W"], lag)
            rp = portfolio_returns(H, R[dv])
            tt, td = turnover(H, R[dv], rp)
            series[(p, v)] = {"H": H, "ret": rp, "to_tgt": tt, "to_dad": td, "lag": lag, "data": dv}
    return {"m": m, "R": R, "sims": sims, "series": series, "sig": sig, "gates": G,
            "treat_log": pd.concat([log30, log90], ignore_index=True), "treat_diag": [diag30, diag90]}

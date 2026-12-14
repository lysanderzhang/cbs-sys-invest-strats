"""End-to-end computation from a (truncated) raw frame: data treatment, then P0-P2 for both data variants."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import PORTFOLIOS, Config
from .data import Market, treat_leg
from .engine import held_weights, portfolio_returns, refresh_schedule, simulate, simulate_weekly, turnover

DATA_VARIANTS = ("recon", "pub")      # DT4 base (reconstructed) and sensitivity (published throughout)
# output variant -> (data variant, lag)
VARIANTS = {"base": ("recon", 1), "delay1": ("recon", 2), "published": ("pub", 1)}


def run(raw: pd.DataFrame, tdte: np.ndarray, cfg: Config, week_end: np.ndarray | None = None) -> dict:
    """week_end (full-calendar flags, D1b only) is required when cfg.rebalance == 'weekly'."""
    m = Market(raw, tdte, cfg)
    weekly = getattr(cfg, "rebalance", "band") == "weekly"
    if weekly:
        assert week_end is not None, "D1b weekly schedule needs full-calendar week_end flags"
        refresh, skipped = refresh_schedule(np.asarray(week_end[: m.n]), m.tdte, cfg)
    r30b, r30p, log30, diag30 = treat_leg(m, "f30")
    r90b, r90p, log90, diag90 = treat_leg(m, "f90")
    R = {"recon": np.column_stack([m.spy_ret, r30b, r90b]),
         "pub": np.column_stack([m.spy_ret, r30p, r90p])}
    sims = {}
    for dv in DATA_VARIANTS:
        for p in PORTFOLIOS:
            if weekly:
                sims[(p, dv)] = simulate_weekly(R[dv][:, 1], R[dv][:, 2], m.spy_ret, m.level["f30"], m.level["f60"],
                                                p, cfg, refresh, skipped)
            else:
                sims[(p, dv)] = simulate(R[dv][:, 1], R[dv][:, 2], m.spy_ret, m.level["f30"], m.level["f60"], p, cfg)
    series = {}
    for p in PORTFOLIOS:
        for v, (dv, lag) in VARIANTS.items():
            H = held_weights(sims[(p, dv)]["W"], lag)
            rp = portfolio_returns(H, R[dv])
            tt, td = turnover(H, R[dv], rp)
            series[(p, v)] = {"H": H, "ret": rp, "to_tgt": tt, "to_dad": td, "lag": lag, "data": dv}
    return {"m": m, "R": R, "sims": sims, "series": series,
            "treat_log": pd.concat([log30, log90], ignore_index=True), "treat_diag": [diag30, diag90]}

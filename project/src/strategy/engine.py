"""A1-A4 and T1-T4: hedge, sizing, caps, P1 gate, no-trade band, timing.

Index convention: row t is a workbook row (date d_t). Decision weights W[t] use only rows <= t and
are held over the interval (d_t, d_{t+1}], earning row t+1 returns (T1). The one-session delay
variant (T4) holds W[t] over row t+2.
"""

from __future__ import annotations

import numpy as np

from .config import Config

LEG_IDX = {"spy": 0, "f30": 1, "f90": 2}


def _slope(y: np.ndarray, x: np.ndarray) -> float:
    xc = x - x.mean()
    return float(np.dot(xc, y - y.mean()) / np.dot(xc, xc))


def estimate(r30: np.ndarray, r90: np.ndarray, spy_ret: np.ndarray, t: int, portfolio: str, cfg: Config) -> dict:
    """Estimates at close t from rows t-125..t (A1) and t-62..t (A2)."""
    W = slice(t - cfg.beta_window + 1, t + 1)
    s, a, b = spy_ret[W], r30[W], r90[W]
    assert np.isfinite(s).all() and np.isfinite(a).all() and np.isfinite(b).all()
    if portfolio == "P2":
        h = _slope(a, b)                 # Cov(f30w_ret, f90w_ret) / Var(f90w_ret)
        unit = -a + h * b                # unit spread: short 1 f30, long h f90
    else:
        h = 0.0
        unit = -a                        # unit short f30
    beta = _slope(unit, s)               # OLS slope of unit return on SPY_ret
    V = slice(cfg.beta_window - cfg.vol_window, cfg.beta_window)
    u = unit[V] - beta * s[V]            # hedged unit with current beta_t, h_t applied to past returns
    sigma = float(np.std(u, ddof=1) * np.sqrt(252))
    k = cfg.vol_target / sigma
    unit_w = np.array([-beta, -1.0, h])  # weights of the hedged unit (spy, f30, f90)
    gross_unit = np.abs(unit_w).sum()
    scale = min(1.0, cfg.cap_f30 / k, cfg.cap_gross / (k * gross_unit))
    target = k * scale * unit_w
    return {"beta": beta, "h": h, "sigma": sigma, "k": k, "cap_scale": scale, "target": target}


def simulate(r30: np.ndarray, r90: np.ndarray, spy_ret: np.ndarray, f30: np.ndarray, f60: np.ndarray,
             portfolio: str, cfg: Config) -> dict:
    n = len(r30)
    first = cfg.warmup_returns  # rows 1..126 are 126 return days -> first decision at row 126
    out = {k: np.full(n, np.nan) for k in ("beta", "h", "sigma", "k", "cap_scale")}
    target = np.zeros((n, 3))
    W = np.zeros((n, 3))
    action = np.array(["warmup"] * n, dtype=object)
    gate_open = f60 >= f30
    held = np.zeros(3)
    ever = False
    for t in range(first, n):
        e = estimate(r30, r90, spy_ret, t, portfolio, cfg)
        for key in out:
            out[key][t] = e[key]
        target[t] = e["target"]
        hf = held[1]
        if portfolio == "P1" and not gate_open[t]:
            new = np.zeros(3)
            act = "gate_exit" if hf != 0 else "gate_flat"
        elif hf == 0:
            new = e["target"].copy()
            act = "reentry" if ever else "entry"   # P1 only: re-entry at full target (T2), no band
        elif abs(e["target"][1] - hf) > cfg.band * abs(hf):
            new = e["target"].copy()
            act = "resize"
        else:
            new = held.copy()
            act = "band_hold"
        W[t] = new
        action[t] = act
        held = new
        ever = ever or bool(new[1] != 0)
    out.update({"target": target, "W": W, "action": action, "gate_open": gate_open, "first_decision": first})
    return out


def held_weights(W: np.ndarray, lag: int) -> np.ndarray:
    """Weights held over each return row: row j holds W[j - lag] (lag 1 base, 2 delay)."""
    H = np.zeros_like(W)
    H[lag:] = W[:-lag]
    return H


def portfolio_returns(H: np.ndarray, R: np.ndarray) -> np.ndarray:
    """R columns (spy, f30, f90) on each row; NaN inputs only occur on row 0 (never held)."""
    Rz = np.nan_to_num(R, nan=0.0)
    return (H * Rz).sum(axis=1)


def turnover(H: np.ndarray, R: np.ndarray, rp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per return row j: trade made at close j-1 to set H[j].
    target: sum|H[j] - H[j-1]|; drift-adjusted: sum|H[j] - H[j-1](1+R[j-1])/(1+rp[j-1])|."""
    Rz = np.nan_to_num(R, nan=0.0)
    tgt = np.zeros(len(H))
    dad = np.zeros(len(H))
    tgt[1:] = np.abs(H[1:] - H[:-1]).sum(axis=1)
    pre = H[:-1] * (1 + Rz[:-1]) / (1 + rp[:-1])[:, None]
    dad[1:] = np.abs(H[1:] - pre).sum(axis=1)
    tgt[0] = dad[0] = np.abs(H[0]).sum()
    return tgt, dad


def refresh_schedule(week_end: np.ndarray, tdte: np.ndarray, cfg) -> tuple[np.ndarray, np.ndarray]:
    """D1b T3 (amended). week_end: last trading day of each calendar week; tdte: trading days from
    row t to the F1 expiry on row t (rows in (t, F1x]). A week-end day is skipped when it lies in the
    `expiry_skip_tdays` trading days before an F1 expiry, i.e. 1 <= tdte <= 3 (the expiry day
    itself, tdte = 0, is not 'before' the expiry). Returns (scheduled refresh day, skipped week-end day)."""
    n = len(week_end)
    td = np.asarray(tdte[:n])
    skip = week_end & (td >= 1) & (td <= cfg.expiry_skip_tdays)
    return week_end & ~skip, skip


def simulate_weekly(r30: np.ndarray, r90: np.ndarray, spy_ret: np.ndarray, f30: np.ndarray, f60: np.ndarray,
                    portfolio: str, cfg, refresh: np.ndarray, skipped: np.ndarray) -> dict:
    """D1b: same estimates/targets as `simulate`; the f30 band is replaced by a weekly all-leg refresh.

    Actions at close t (in priority order):
      P1 gate closed        -> gate_exit (if invested) / gate_flat; W = 0            (T2, daily)
      not invested          -> entry (first) / reentry (P1); W = full target        (T2, off schedule)
      scheduled refresh day -> refresh; W = target on all legs                       (T3 amended)
      skipped week-end day  -> skip_expiry_hold; W = W[t-1]
      any other day         -> hold; W = W[t-1] (constant NAV fractions)
    """
    n = len(r30)
    first = cfg.warmup_returns
    out = {k: np.full(n, np.nan) for k in ("beta", "h", "sigma", "k", "cap_scale")}
    target = np.zeros((n, 3))
    W = np.zeros((n, 3))
    action = np.array(["warmup"] * n, dtype=object)
    gate_open = f60 >= f30
    held = np.zeros(3)
    ever = False
    for t in range(first, n):
        e = estimate(r30, r90, spy_ret, t, portfolio, cfg)
        for key in out:
            out[key][t] = e[key]
        target[t] = e["target"]
        hf = held[1]
        if portfolio == "P1" and not gate_open[t]:
            new = np.zeros(3)
            act = "gate_exit" if hf != 0 else "gate_flat"
        elif hf == 0:
            new = e["target"].copy()
            act = "reentry" if ever else "entry"
        elif refresh[t]:
            new = e["target"].copy()
            act = "refresh"
        elif skipped[t]:
            new = held.copy()
            act = "skip_expiry_hold"
        else:
            new = held.copy()
            act = "hold"
        W[t] = new
        action[t] = act
        held = new
        ever = ever or bool(new[1] != 0)
    out.update({"target": target, "W": W, "action": action, "gate_open": gate_open, "first_decision": first,
                "refresh_day": refresh.copy(), "skipped_day": skipped.copy()})
    return out


def simulate_weekly_gated(r30: np.ndarray, r90: np.ndarray, spy_ret: np.ndarray, gate_open: np.ndarray | None,
                          cfg, refresh: np.ndarray, skipped: np.ndarray, unit: str = "P0") -> dict:
    """D1c: the D1b mechanics of `simulate_weekly` with an arbitrary daily gate (SPEC "R2 approved", Mechanics).

    gate_open: boolean array known at close t (True = may be invested), or None for an ungated portfolio.
    unit: hedged unit used by `estimate` ("P0" = short f30 + beta hedge, as for P0/P1/P4/V1-V4).
    Precedence at close t is identical to `simulate_weekly`:
      gate closed -> gate_exit / gate_flat (W = 0); not invested -> entry / reentry (full target);
      scheduled refresh -> refresh; skipped week-end -> skip_expiry_hold; otherwise hold.
    With gate_open = (f60 >= f30) and unit "P0" this reproduces simulate_weekly(..., "P1", ...) exactly
    (unit check in run_d1c.py)."""
    n = len(r30)
    first = cfg.warmup_returns
    out = {k: np.full(n, np.nan) for k in ("beta", "h", "sigma", "k", "cap_scale")}
    target = np.zeros((n, 3))
    W = np.zeros((n, 3))
    action = np.array(["warmup"] * n, dtype=object)
    g = np.ones(n, bool) if gate_open is None else np.asarray(gate_open, bool)
    held = np.zeros(3)
    ever = False
    for t in range(first, n):
        e = estimate(r30, r90, spy_ret, t, unit, cfg)
        for key in out:
            out[key][t] = e[key]
        target[t] = e["target"]
        hf = held[1]
        if not g[t]:
            new = np.zeros(3)
            act = "gate_exit" if hf != 0 else "gate_flat"
        elif hf == 0:
            new = e["target"].copy()
            act = "reentry" if ever else "entry"
        elif refresh[t]:
            new = e["target"].copy()
            act = "refresh"
        elif skipped[t]:
            new = held.copy()
            act = "skip_expiry_hold"
        else:
            new = held.copy()
            act = "hold"
        W[t] = new
        action[t] = act
        held = new
        ever = ever or bool(new[1] != 0)
    out.update({"target": target, "W": W, "action": action, "gate_open": g.copy(), "first_decision": first,
                "refresh_day": refresh.copy(), "skipped_day": skipped.copy()})
    return out

"""E2-E4 statistics. All annualisation uses 252 days; Sharpe uses rf = 0."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ANN


def drawdown(r: np.ndarray, dates: np.ndarray, start_label: str):
    """NAV starts at 1 before the first return; the peak may be that start (labelled start_label)."""
    nav = np.r_[1.0, np.cumprod(1 + r)]
    lab = np.r_[np.array([start_label], dtype=object), dates.astype(str).astype(object)]
    peak = np.maximum.accumulate(nav)
    dd = nav / peak - 1
    tr = int(np.argmin(dd))
    pk = int(np.argmax(nav[: tr + 1]))
    rec = np.where(nav[tr:] >= nav[pk])[0]
    return float(dd.min()), lab[pk], lab[tr], (lab[tr + rec[0]] if len(rec) and dd.min() < 0 else "not recovered")


def stats(name: str, r: np.ndarray, dates: np.ndarray, start_label: str, spy: np.ndarray | None = None,
          invested: np.ndarray | None = None, to_tgt: np.ndarray | None = None,
          to_dad: np.ndarray | None = None, **extra) -> dict:
    r = np.asarray(r, float)
    n = len(r)
    mu = r.mean() * ANN
    vol = r.std(ddof=1) * np.sqrt(ANN)
    tot = np.prod(1 + r)
    mdd, pk, tr, rec = drawdown(r, dates, start_label)
    out = {"series": name, **extra, "start": str(dates[0]), "end": str(dates[-1]), "n_days": n,
           "ann_return_arith": mu, "ann_return_geom": tot ** (ANN / n) - 1 if tot > 0 else np.nan,
           "ann_vol": vol, "sharpe_rf0": mu / vol if vol > 0 else np.nan,
           "max_drawdown": mdd, "mdd_peak": pk, "mdd_trough": tr, "mdd_recovery": rec,
           "share_days_invested": float(np.mean(invested)) if invested is not None else np.nan,
           "turnover_target_annual": float(np.mean(to_tgt) * ANN) if to_tgt is not None else np.nan,
           "turnover_drift_adj_annual": float(np.mean(to_dad) * ANN) if to_dad is not None else np.nan,
           "skew": float(pd.Series(r).skew()), "excess_kurt": float(pd.Series(r).kurt()),
           "worst_day": float(r.min()), "best_day": float(r.max()), "terminal_nav": float(tot)}
    if spy is not None:
        c = np.cov(r, spy)
        out["beta_spy"] = c[0, 1] / c[1, 1]
        out["corr_spy"] = c[0, 1] / np.sqrt(c[0, 0] * c[1, 1])
    return out


def compare(name_a: str, a: np.ndarray, name_b: str, b: np.ndarray, window: str, label: str = "") -> dict:
    d = a - b
    c = np.cov(a, b)
    sa = a.mean() / a.std(ddof=1) * np.sqrt(ANN)
    sb = b.mean() / b.std(ddof=1) * np.sqrt(ANN)
    return {"window": window, "comparison": f"{name_a} vs {name_b}", "note": label, "n_days": len(a),
            "a_ann_arith": a.mean() * ANN, "b_ann_arith": b.mean() * ANN, "diff_ann_arith": d.mean() * ANN,
            "a_vol": a.std(ddof=1) * np.sqrt(ANN), "b_vol": b.std(ddof=1) * np.sqrt(ANN),
            "a_sharpe": sa, "b_sharpe": sb, "diff_sharpe": sa - sb,
            "corr": c[0, 1] / np.sqrt(c[0, 0] * c[1, 1]), "beta_a_on_b": c[0, 1] / c[1, 1],
            "tracking_error": d.std(ddof=1) * np.sqrt(ANN),
            "info_ratio": d.mean() / d.std(ddof=1) * np.sqrt(ANN) if d.std(ddof=1) > 0 else np.nan}

"""Workbook loading, f-point baskets and DT2-DT4 data treatment.

f-point construction (R1 memo section 0, re-verified here): fT_t is a linear interpolation in
calendar days to expiry between the nodes {spot VIX at day 0, F1, F2, ...} on row t. F1 is
dropped from the nodes when it has <= 2 trading days to expiry (0, 1 or 2). The market return is
    fTw_ret[t+1] = sum_k w_k(t) F_k(t+1) / sum_k w_k(t) F_k(t) - 1
with the interpolation weights fixed at t, the same contracts (matched by expiry date) on t+1.
When spot VIX carries positive weight (first live contract > T days out), the published return
instead is (F_front(t+1) - F_front(t)) / fT(t); such days are never reconstructed (DT3).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from .config import Config

NCONTRACTS = 9
REQUIRED = ["Date", "SPY", "VIX", "f30", "f60", "f90", "f30w_ret", "f90w_ret"] + \
    [f"F{k}" for k in range(1, NCONTRACTS + 1)] + [f"F{k}x" for k in range(1, NCONTRACTS + 1)]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_raw(path: Path, sheet: str) -> pd.DataFrame:
    """Read the sheet (read-only). Non-numeric cells ('NA') become NaN."""
    raw = pd.read_excel(path, sheet_name=sheet)
    missing = [c for c in REQUIRED if c not in raw.columns]
    assert not missing, f"missing columns {missing}"
    raw["Date"] = pd.to_datetime(raw["Date"])
    for c in raw.columns:
        if c != "Date" and not c.endswith("x"):
            raw[c] = pd.to_numeric(raw[c], errors="coerce")
    assert raw["Date"].is_monotonic_increasing and not raw["Date"].duplicated().any()
    return raw[REQUIRED].copy()


def trading_days_to_f1(dates: np.ndarray, f1x: np.ndarray) -> np.ndarray:
    """Rows in (t, F1x] on the workbook calendar. Dates only (no prices) are used, so the full
    calendar may be used for this. Expiries beyond the calendar fall back to business days."""
    dd = dates.astype("datetime64[D]")
    ex = f1x.astype("datetime64[D]")
    out = np.searchsorted(dd, ex, side="right") - 1 - np.arange(len(dd))
    beyond = ex > dd[-1]
    if beyond.any():
        one = np.timedelta64(1, "D")
        out[beyond] = np.busday_count(dd[beyond] + one, ex[beyond] + one)
    assert (out >= 0).all()
    return out


def truncate(raw: pd.DataFrame, end: str) -> pd.DataFrame:
    return raw.loc[raw["Date"] <= pd.Timestamp(end)].reset_index(drop=True)


class Market:
    """Arrays for one (possibly truncated) sample. tdte must come from the full calendar."""

    def __init__(self, raw: pd.DataFrame, tdte: np.ndarray, cfg: Config):
        self.cfg = cfg
        self.n = len(raw)
        self.dates = raw["Date"].values.astype("datetime64[D]")
        self.spy = raw["SPY"].values.astype(float)
        self.vix = raw["VIX"].values.astype(float)
        self.level = {c: raw[c].values.astype(float) for c in ("f30", "f60", "f90")}
        self.pub = {c: raw[f"{c}w_ret"].values.astype(float) for c in ("f30", "f90")}
        self.F = np.column_stack([raw[f"F{k}"].values for k in range(1, NCONTRACTS + 1)]).astype(float)
        self.Fx = np.column_stack([raw[f"F{k}x"].values for k in range(1, NCONTRACTS + 1)]).astype("datetime64[D]")
        self.dte = (self.Fx - self.dates[:, None]).astype(int)
        self.tdte = np.asarray(tdte[: self.n])
        self.spy_ret = np.r_[np.nan, self.spy[1:] / self.spy[:-1] - 1]

    def basket(self, i: int, T: int):
        """Interpolation nodes for tenor T on row i: list of (key, weight, price, dte); key is
        'VIX' or the contract expiry (datetime64[D])."""
        nodes = [("VIX", 0, self.vix[i])]
        for k in range(NCONTRACTS):
            if k == 0 and self.tdte[i] <= self.cfg.f1_drop_tdte:
                continue
            if np.isnan(self.F[i, k]):
                continue
            nodes.append((self.Fx[i, k], int(self.dte[i, k]), self.F[i, k]))
        for a, b in zip(nodes[:-1], nodes[1:]):
            if a[1] <= T <= b[1]:
                wb = (T - a[1]) / (b[1] - a[1])
                return [(a[0], 1 - wb, a[2], a[1]), (b[0], wb, b[2], b[1])]
        raise ValueError(f"tenor {T} not bracketed on row {i}")

    def price_by_expiry(self, i: int, expiry) -> float:
        k = np.where(self.Fx[i] == expiry)[0]
        return float(self.F[i, k[0]]) if len(k) else np.nan


def treat_leg(m: Market, leg: str) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, dict]:
    """DT2-DT4 for one leg. Returns (base series, published series with NA->0, flag log, diagnostics).

    Flag (DT2): published value is NA, or exactly 0. The third DT2 criterion (prior-day basket
    moved but published value did not) is a subset of the exact zeros and is recorded per row.
    Reconstruct (DT3): prior-day basket has no positive-weight spot-VIX node, every positive-weight
    contract is priced on both days, and at least one of them moved.
    """
    T = m.cfg.tenors[leg]
    pub = m.pub[leg]
    n = m.n
    recon = np.full(n, np.nan)            # identity reconstruction where computable (no VIX node)
    vixnode_formula = np.full(n, np.nan)  # memo formula on VIX-node days (diagnostic only)
    vix_w = np.zeros(n)
    priced_both = np.zeros(n, bool)
    moved = np.zeros(n, bool)
    basket_txt = [""] * n
    for j in range(1, n):
        b = m.basket(j - 1, T)
        basket_txt[j] = "; ".join(
            f"{'VIX' if k == 'VIX' else str(k)}:{w:.6f}@{p:.6g}" for k, w, p, _ in b)
        vw = sum(w for k, w, _, _ in b if k == "VIX")
        vix_w[j] = vw
        pos = [(k, w, p) for k, w, p, _ in b if k != "VIX" and w > 0]
        nxt = [m.price_by_expiry(j, k) for k, _, _ in pos]
        ok = all(np.isfinite(p) for _, _, p in pos) and all(np.isfinite(x) for x in nxt) and len(pos) > 0
        priced_both[j] = ok
        moved[j] = ok and any(x != p for (_, _, p), x in zip(pos, nxt))
        if not ok:
            continue
        if vw > 0:
            front = [(k, p) for k, w, p in pos][0]
            vixnode_formula[j] = (m.price_by_expiry(j, front[0]) - front[1]) / m.level[leg][j - 1]
        else:
            num = sum(w * x for (_, w, _), x in zip(pos, nxt))
            den = sum(w * p for _, w, p in pos)
            recon[j] = num / den - 1

    is_na = np.isnan(pub)
    is_zero = pub == m.cfg.tol_zero
    flagged = is_na | is_zero
    supports = (vix_w == 0) & priced_both & moved
    do_recon = flagged & supports & np.isfinite(recon)
    published0 = np.where(is_na, 0.0, pub)
    base = np.where(do_recon, recon, published0)

    rows = []
    for j in np.where(flagged)[0]:
        if j == 0:
            reason = "NA on first row (no prior day)"
        elif is_na[j]:
            reason = "NA"
        elif moved[j]:
            reason = "exact zero; prior-day basket moved (DT2 c)"
        else:
            reason = "exact zero; basket stale"
        if do_recon[j]:
            action = "reconstructed from F1-F9 (base); published kept in sensitivity"
        elif j == 0:
            action = "kept NA->0; row never earns a return or enters an estimator"
        else:
            why = []
            if vix_w[j] > 0:
                why.append("spot-VIX node in prior-day basket")
            if not priced_both[j]:
                why.append("basket contract not priced both days")
            elif not moved[j]:
                why.append("no basket contract moved")
            action = "kept published" + (" (NA->0)" if is_na[j] else "") + ": " + ", ".join(why)
        rows.append({
            "date": str(m.dates[j]), "leg": f"{leg}w_ret", "published": "NA" if is_na[j] else pub[j],
            "reconstructed": recon[j], "vixnode_formula_diag": vixnode_formula[j],
            "base_value_used": base[j], "sensitivity_value_used": published0[j],
            "flag_reason": reason, "action": action, "vix_weight_prior": vix_w[j],
            "priced_both_days": bool(priced_both[j]), "basket_moved": bool(moved[j]),
            "prior_day_basket": basket_txt[j]})
    log = pd.DataFrame(rows)

    ok_rows = ~flagged & np.isfinite(recon)
    ok_vix = ~flagged & np.isfinite(vixnode_formula)
    diag = {
        "leg": leg, "n_rows": n, "flagged": int(flagged.sum()), "flag_na": int(is_na.sum()),
        "flag_zero": int(is_zero.sum()), "zero_basket_moved": int((is_zero & moved).sum()),
        "reconstructed": int(do_recon.sum()), "kept": int(flagged.sum() - do_recon.sum()),
        "vixnode_days": int((vix_w > 0).sum()),
        "identity_rows_checked": int(ok_rows.sum()),
        "identity_max_abs_err": float(np.nanmax(np.abs(recon[ok_rows] - pub[ok_rows]))) if ok_rows.any() else np.nan,
        "identity_share_within_1e-6": float(np.mean(np.abs(recon[ok_rows] - pub[ok_rows]) < 1e-6)) if ok_rows.any() else np.nan,
        "vixnode_rows_checked": int(ok_vix.sum()),
        "vixnode_share_within_1e-6": float(np.mean(np.abs(vixnode_formula[ok_vix] - pub[ok_vix]) < 1e-6)) if ok_vix.any() else np.nan,
    }
    return base, published0, log, diag


def level_identity(m: Market) -> dict:
    """Max abs error of the f-point level identity (sanity check of the basket rule)."""
    out = {}
    for leg, T in m.cfg.tenors.items():
        err = np.array([abs(sum(w * p for _, w, p, _ in m.basket(i, T)) - m.level[leg][i]) for i in range(m.n)])
        out[leg] = (float(err.max()), int((err > 1e-6).sum()))
    return out


def last_trading_day_of_week(dates: np.ndarray) -> np.ndarray:
    """D1b T3: True on the last workbook row of each calendar (ISO, Mon-Sun) week. Uses the date
    column of the FULL calendar only (no prices), like trading_days_to_f1, so the last row of a
    truncated sample is classified by whether a later row falls in the same week."""
    d = pd.DatetimeIndex(dates)
    iso = d.isocalendar()
    key = (iso["year"].values.astype(int) * 100 + iso["week"].values.astype(int))
    out = np.ones(len(d), bool)
    out[:-1] = key[:-1] != key[1:]
    return out

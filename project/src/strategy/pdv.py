"""Walk-forward Guyon-Lekeufack (GL) path-dependent volatility forecast and stress-gate signals (D1c).

Specification: project/research/R2_memo.md sections 1-3 and SPEC "R2 approved (2026-12-13, user)".

Units and timing (row t = workbook row, close of date d_t; i(d) = row index of the refit date d):
    r_s      = SPY_s / SPY_{s-1} - 1                       simple return (features)
    l_s      = ln(SPY_s / SPY_{s-1})                        log return (target, trailing RV)
    K_{a,d}(tau_i) = (tau_i + d)^(-a) / sum_k (tau_k + d)^(-a) dt,  tau_i = i dt, dt = 1/252, i = 0..251
    R1_t     = sum_i K1(tau_i) r_{t-i}                      needs r_{t-251..t}: first complete at row 252
    Sigma_t  = sqrt( sum_i K2(tau_i) r_{t-i}^2 )
    RV21_t   = 100 sqrt( 252/21 sum_{j=1..21} l_{t+j}^2 )   forecast TARGET, known at close t+21 (ex post)
    RVhat_t  = 100 (b0 + b1 R1_t + b2 Sigma_t)              theta_Y fitted at the last row of year Y-1
    gap_t    = VIX_t - RVhat_t                              vol points; P4 gate closed iff gap_t < 0
    RVtr21_t = 100 sqrt( 252/21 sum_{j=0..20} l_{t-j}^2 )   V4 trailing realized vol, known at close t

Refit at row i_d uses training pairs t with 252 <= t and target end t + 21 <= i_d - 21 (SPEC decision (a):
excluded only if target_end > refit_row - 21), i.e. t <= i_d - 42.
"""

from __future__ import annotations

import itertools
from dataclasses import asdict, dataclass

import numpy as np
from scipy.optimize import least_squares

DT = 1.0 / 252


@dataclass(frozen=True)
class PDVConfig:
    lags: int = 252                              # kernel truncation L (return lags 0..251)
    horizon: int = 21                            # forecast horizon h (rows)
    embargo: int = 21                            # extra rows between last training target end and refit row
    a1_bounds: tuple = (0.5, 6.0)                # alpha1 (trend kernel), decision (e)
    a2_bounds: tuple = (1.05, 6.0)               # alpha2 (activity kernel)
    d_bounds: tuple = (1.0 / 252, 0.25)          # delta1, delta2 (years)
    grid_a1: tuple = (0.8, 1.05, 1.2, 1.5, 2.0, 2.5, 3.0, 4.0)
    grid_a2: tuple = (1.2, 1.5, 2.0, 2.5, 3.0, 4.0)
    grid_d: tuple = (0.005, 0.01, 0.02, 0.04, 0.08, 0.16)
    first_refit_year: int = 2009                 # refit at the last row of 2009 -> first forecast 2010-01-04
    threshold_p4: float = 0.0                    # P4: closed iff gap < 0
    threshold_v1: float = -1.08933               # V1: design sub-window p10 of gap (memo 3.1), fixed
    v3_freeze_refit_year: int = 2016             # V3: theta fitted at the last row of 2016 used from 2017 on
    rv_trailing_window: int = 21                 # V4: trailing realized vol window (rows)

    def as_dict(self) -> dict:
        d = asdict(self)
        return {k: (list(v) if isinstance(v, tuple) else v) for k, v in d.items()}


def kernel(alpha: float, delta: float, L: int) -> np.ndarray:
    tau = np.arange(L) * DT
    k = (tau + delta) ** (-alpha)
    return k / (k.sum() * DT)


def lag_matrix(x: np.ndarray, L: int) -> np.ndarray:
    """M[t, i] = x[t - i] for t >= L (rows t < L are NaN). x[0] (NaN return) is never used for t >= L."""
    n = len(x)
    M = np.full((n, L), np.nan)
    for i in range(L):
        M[L:, i] = x[L - i: n - i]
    return M


def rv_forward(logret: np.ndarray, h: int) -> np.ndarray:
    """RV21_t = 100 sqrt(252/h sum_{j=1..h} l_{t+j}^2); NaN where t + h is beyond the sample."""
    n = len(logret)
    sq = np.nan_to_num(logret, nan=0.0) ** 2
    c = np.r_[0.0, np.cumsum(sq)]
    out = np.full(n, np.nan)
    t = np.arange(n - h)
    out[t] = 100 * np.sqrt(252 / h * (c[t + h + 1] - c[t + 1]))
    return out


def rv_trailing(logret: np.ndarray, h: int) -> np.ndarray:
    """RVtr_t = 100 sqrt(252/h sum_{j=0..h-1} l_{t-j}^2); first defined at row h (returns 1..h)."""
    n = len(logret)
    sq = np.nan_to_num(logret, nan=0.0) ** 2
    c = np.r_[0.0, np.cumsum(sq)]
    out = np.full(n, np.nan)
    t = np.arange(h, n)
    out[t] = 100 * np.sqrt(252 / h * (c[t + 1] - c[t + 1 - h]))
    return out


class GLModel:
    def __init__(self, r: np.ndarray, cfg: PDVConfig):
        self.cfg = cfg
        self.M1 = lag_matrix(r, cfg.lags)
        self.M2 = self.M1 ** 2

    def features(self, th: np.ndarray, rows: np.ndarray) -> np.ndarray:
        a1, d1, a2, d2 = th
        R1 = self.M1[rows] @ kernel(a1, d1, self.cfg.lags)
        Sg = np.sqrt(self.M2[rows] @ kernel(a2, d2, self.cfg.lags))
        return np.column_stack([np.ones(len(rows)), R1, Sg])

    @staticmethod
    def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.linalg.lstsq(X, y, rcond=None)[0]

    def fit(self, rows: np.ndarray, y: np.ndarray) -> dict:
        """Variable projection: b by OLS; (a1, d1, a2, d2) by least_squares(trf) from the best grid point."""
        cfg = self.cfg
        L = cfg.lags
        R1g = {(a, d): self.M1[rows] @ kernel(a, d, L) for a in cfg.grid_a1 for d in cfg.grid_d}
        Sgg = {(a, d): np.sqrt(self.M2[rows] @ kernel(a, d, L)) for a in cfg.grid_a2 for d in cfg.grid_d}
        best, best_sse = None, np.inf
        one = np.ones(len(rows))
        for (k1, R1), (k2, Sg) in itertools.product(R1g.items(), Sgg.items()):
            X = np.column_stack([one, R1, Sg])
            e = y - X @ self.ols(X, y)
            sse = float(e @ e)
            if sse < best_sse:
                best, best_sse = (k1[0], k1[1], k2[0], k2[1]), sse
        lo = np.array([cfg.a1_bounds[0], cfg.d_bounds[0], cfg.a2_bounds[0], cfg.d_bounds[0]])
        hi = np.array([cfg.a1_bounds[1], cfg.d_bounds[1], cfg.a2_bounds[1], cfg.d_bounds[1]])

        def resid(th):
            X = self.features(th, rows)
            return y - X @ self.ols(X, y)

        sol = least_squares(resid, np.array(best, float), bounds=(lo, hi), method="trf")
        th = sol.x
        b = self.ols(self.features(th, rows), y)
        on_lo = np.isclose(th, lo, rtol=0, atol=1e-6)
        on_hi = np.isclose(th, hi, rtol=0, atol=1e-6)
        names = ("alpha1", "delta1", "alpha2", "delta2")
        bound_flags = [f"{nm}@{'lower' if l_ else 'upper'}" for nm, l_, h_ in zip(names, on_lo, on_hi) if l_ or h_]
        return {"theta": th, "b": b, "grid_start": best, "grid_sse": best_sse, "sse": float(2 * sol.cost),
                "status": int(sol.status), "message": str(sol.message), "nfev": int(sol.nfev),
                "bound_flags": ";".join(bound_flags) if bound_flags else "none"}

    def predict(self, fit: dict, rows: np.ndarray) -> np.ndarray:
        return 100 * (self.features(fit["theta"], rows) @ fit["b"])


def walk_forward(dates: np.ndarray, spy: np.ndarray, vix: np.ndarray, cfg: PDVConfig) -> dict:
    """Annual expanding-window refits at the last row of each calendar year Y-1 (Y-1 >= first_refit_year)
    that has a following row in the sample; theta_Y forecasts every row of calendar year Y.
    Uses only the arrays passed in (callers truncate the sample first)."""
    assert np.isfinite(spy).all() and np.isfinite(vix).all(), "NaN in SPY or VIX: stop (memo 2.4)"
    n = len(spy)
    r = np.r_[np.nan, spy[1:] / spy[:-1] - 1]
    lr = np.r_[np.nan, np.log(spy[1:] / spy[:-1])]
    target = rv_forward(lr, cfg.horizon)
    model = GLModel(r, cfg)
    years = np.asarray(dates.astype("datetime64[Y]").astype(int) + 1970)
    rvhat = np.full(n, np.nan)
    rvhat_v3 = np.full(n, np.nan)
    theta_year = np.zeros(n, int)            # refit year whose theta produced RVhat_t (0 = none)
    fits, log = {}, []
    for yprev in range(cfg.first_refit_year, int(years.max())):
        i_d = int(np.where(years == yprev)[0][-1])
        if i_d >= n - 1:
            break
        tr = np.arange(cfg.lags, i_d - cfg.horizon - cfg.embargo + 1)
        assert (tr + cfg.horizon <= i_d - cfg.embargo).all() and np.isfinite(target[tr]).all()
        f = model.fit(tr, target[tr] / 100)
        f.update({"refit_row": i_d, "train_rows": tr})
        fits[yprev] = f
        fc = np.where(years == yprev + 1)[0]
        rvhat[fc] = model.predict(f, fc)
        theta_year[fc] = yprev
        a1, d1, a2, d2 = f["theta"]
        lag = np.arange(cfg.lags)
        log.append({"refit_date": str(dates[i_d]), "refit_row": i_d, "used_for_year": yprev + 1,
                    "first_forecast_date": str(dates[fc[0]]), "last_forecast_date_in_sample": str(dates[fc[-1]]),
                    "n_train": len(tr), "train_first_feature_date": str(dates[tr[0]]),
                    "train_last_feature_date": str(dates[tr[-1]]),
                    "train_last_target_end_date": str(dates[tr[-1] + cfg.horizon]),
                    "max_target_end_row": int(tr[-1] + cfg.horizon), "cutoff_row_refit_minus_21": i_d - cfg.embargo,
                    "alpha1": a1, "delta1": d1, "alpha2": a2, "delta2": d2,
                    "b0": f["b"][0], "b1": f["b"][1], "b2": f["b"][2],
                    "K1_mean_lag_days": float(lag @ kernel(a1, d1, cfg.lags) * DT),
                    "K2_mean_lag_days": float(lag @ kernel(a2, d2, cfg.lags) * DT),
                    "grid_start": "/".join(f"{x:g}" for x in f["grid_start"]), "grid_sse": f["grid_sse"],
                    "sse": f["sse"], "rmse_in_sample_volpts": 100 * np.sqrt(f["sse"] / len(tr)),
                    "ls_status": f["status"], "ls_nfev": f["nfev"], "ls_message": f["message"],
                    "bound_flags": f["bound_flags"]})
    fz = cfg.v3_freeze_refit_year
    for y in np.unique(years):
        fc = np.where(years == y)[0]
        if y - 1 <= fz and (y - 1) in fits:
            rvhat_v3[fc] = rvhat[fc]
        elif y - 1 > fz and fz in fits:
            rvhat_v3[fc] = model.predict(fits[fz], fc)
    rvtr = rv_trailing(lr, cfg.rv_trailing_window)
    return {"rvhat": rvhat, "rvhat_v3": rvhat_v3, "gap": vix - rvhat, "gap_v3": vix - rvhat_v3,
            "rv_trailing": rvtr, "gap_v4": vix - rvtr, "target": target, "theta_year": theta_year,
            "fits": fits, "log": log, "simple_ret": r, "log_ret": lr}


def gates(sig: dict, f30: np.ndarray, f60: np.ndarray, cfg: PDVConfig) -> dict:
    """gate_open arrays (True = may be invested). PDV-type gates are open where the signal does not exist yet
    (before the first forecast, 2010-01-04), so positions there equal P0's (memo 5.1). V4 uses the same start."""
    has = np.isfinite(sig["rvhat"])
    inv_open = f60 >= f30

    def pdv(gap, c):
        return ~(has & (gap < c))      # NaN gap only where has is False
    p4 = pdv(sig["gap"], cfg.threshold_p4)
    out = {"P1": inv_open, "P4": p4, "V1": pdv(sig["gap"], cfg.threshold_v1), "V2": p4 & inv_open,
           "V3": pdv(sig["gap_v3"], cfg.threshold_p4), "V4": pdv(sig["gap_v4"], cfg.threshold_p4)}
    assert not np.isnan(sig["gap_v4"][has]).any() and not np.isnan(sig["gap_v3"][has]).any()
    return out

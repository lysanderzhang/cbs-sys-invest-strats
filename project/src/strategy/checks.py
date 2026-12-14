"""Unit checks run as part of run_d1.py. Each returns (name, passed, detail)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import HELDOUT_START, PORTFOLIOS, Config
from .data import level_identity
from .pipeline import DATA_VARIANTS, run

PERTURB_COLS = ["SPY", "VIX", "f30", "f60", "f90", "f30w_ret", "f90w_ret"] + [f"F{k}" for k in range(1, 10)]


def _perturb(raw: pd.DataFrame, rows: np.ndarray, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = raw.copy()
    for c in PERTURB_COLS:
        v = out[c].values.astype(float).copy()
        v[rows] = v[rows] * (1 + 0.5 * rng.standard_normal(len(rows))) + 0.01 * rng.standard_normal(len(rows))
        out[c] = v
    return out


def lookahead(raw: pd.DataFrame, tdte: np.ndarray, cfg: Config, res: dict, test_rows: list[int],
              week_end: np.ndarray | None = None,
              hold_actions: tuple = ("band_hold", "gate_flat", "gate_exit")) -> list:
    """Perturb every price/return/level input on rows > t, rerun the whole pipeline (data treatment
    included), and require all decisions on rows <= t to be bit-identical. Positive control: perturbing
    row t itself must change W[t]."""
    out = []
    keys = ("W", "target", "beta", "h", "sigma", "k")
    for i, t in enumerate(test_rows):
        res2 = run(_perturb(raw, np.arange(t + 1, len(raw)), 100 + i), tdte, cfg, week_end)
        same = all(np.array_equal(res["sims"][key][k][: t + 1], res2["sims"][key][k][: t + 1], equal_nan=True)
                   for key in res["sims"] for k in keys)
        changed_after = any(not np.array_equal(res["sims"][key]["W"][t + 1:], res2["sims"][key]["W"][t + 1:])
                            for key in res["sims"])
        out.append((f"lookahead: perturb rows > {res['m'].dates[t]} (row {t})", same and changed_after,
                    f"decisions/estimates on rows <= t identical for all P x data variants: {same}; "
                    f"later weights changed (perturbation effective): {changed_after}"))
    t = test_rows[0]
    res3 = run(_perturb(raw, np.array([t]), 999), tdte, cfg, week_end)
    ctrl = all(not np.array_equal(res["sims"][(p, "recon")]["W"][t], res3["sims"][(p, "recon")]["W"][t]) or
               res["sims"][(p, "recon")]["action"][t] in hold_actions
               for p in PORTFOLIOS)
    prior = all(np.array_equal(res["sims"][key]["W"][:t], res3["sims"][key]["W"][:t]) for key in res["sims"])
    out.append((f"lookahead positive control: perturb row {res['m'].dates[t]} only", ctrl and prior,
                f"W[t] changes where not {'band-held' if 'band_hold' in hold_actions else 'held'}/gated: {ctrl}; "
                f"W[<t] unchanged: {prior}"))
    return out


def caps_and_identities(res: dict, cfg: Config) -> list:
    out = []
    worst_f30 = worst_gross = 0.0
    bind_f30 = bind_gross = 0
    ident = 0.0
    for key, s in res["sims"].items():
        for M in (s["W"], s["target"]):
            worst_f30 = max(worst_f30, np.abs(M[:, 1]).max())
            worst_gross = max(worst_gross, np.abs(M).sum(axis=1).max())
        ok = s["action"] != "warmup"
        sc = s["cap_scale"][ok]
        kk = s["k"][ok]
        bind_f30 += int(np.sum(np.isclose(sc * kk, cfg.cap_f30) & (sc < 1)))
        bind_gross += int(np.sum((sc < 1) & ~np.isclose(sc * kk, cfg.cap_f30)))
        T = s["target"][ok]
        ident = max(ident, np.abs(T[:, 0] - s["beta"][ok] * T[:, 1]).max(),
                    np.abs(T[:, 2] + s["h"][ok] * T[:, 1]).max())
    out.append(("caps: |w_f30| <= 0.25 and gross <= 2 (held and target, all P x data)",
                worst_f30 <= cfg.cap_f30 + 1e-12 and worst_gross <= cfg.cap_gross + 1e-12,
                f"max |w_f30| {worst_f30:.10f}; max gross {worst_gross:.10f}; decision-days f30-cap binding {bind_f30}, "
                f"gross-cap binding {bind_gross} (summed over 6 runs)"))
    out.append(("hedge identity: target w_spy = beta*w_f30 (= -beta x unit weight), w_f90 = -h*w_f30",
                ident < 1e-14, f"max abs deviation {ident:.2e}"))
    return out


def gate_and_band(res: dict, cfg: Config) -> list:
    out = []
    for dv in DATA_VARIANTS:
        s = res["sims"][("P1", dv)]
        first = s["first_decision"]
        idx = np.arange(len(s["W"]))
        post = idx >= first
        closed = post & ~s["gate_open"]
        opened = post & s["gate_open"]
        z_closed = np.all(s["W"][closed] == 0)
        nz_open = np.all(s["W"][opened][:, 1] != 0)
        H = res["series"][("P1", "base" if dv == "recon" else "published")]["H"]
        nxt = np.where(closed)[0] + 1
        held_after = np.all(H[nxt[nxt < len(H)]] == 0)
        out.append((f"P1 gate ({dv}): weights exactly 0 on every row after f60<f30, nonzero otherwise",
                    bool(z_closed and nz_open and held_after),
                    f"closed decision days {int(closed.sum())}, all W==0: {z_closed}; held over t+1 ==0: {held_after}; "
                    f"open days {int(opened.sum())}, all w_f30!=0: {nz_open}"))
        act = s["action"]
        re_idx = np.where(act == "reentry")[0]
        ex_idx = np.where(act == "gate_exit")[0]
        re_ok = all(np.array_equal(s["W"][t], s["target"][t]) for t in re_idx)
        ex_ok = all(np.all(s["W"][t] == 0) for t in ex_idx)
        # Would the band have held at re-entry relative to the last weights held before the exit?
        would_hold = 0
        for t in re_idx:
            prev_ex = ex_idx[ex_idx < t]
            if len(prev_ex):
                hf = s["W"][prev_ex[-1] - 1][1]
                if hf != 0 and abs(s["target"][t][1] - hf) <= cfg.band * abs(hf):
                    would_hold += 1
        out.append((f"P1 gate transitions bypass band ({dv})", bool(re_ok and ex_ok),
                    f"exits {len(ex_idx)} all W=0: {ex_ok}; re-entries {len(re_idx)} all W==full target: {re_ok}; "
                    f"re-entries where the pre-exit weight was within the 10% band (band would have held): {would_hold}"))
    bad = 0
    n_hold = n_resize = 0
    for key, s in res["sims"].items():
        W, T, act = s["W"], s["target"], s["action"]
        for t in np.where(act == "band_hold")[0]:
            n_hold += 1
            hf = W[t - 1][1]
            if not (np.array_equal(W[t], W[t - 1]) and abs(T[t][1] - hf) <= cfg.band * abs(hf)):
                bad += 1
        for t in np.where(act == "resize")[0]:
            n_resize += 1
            hf = W[t - 1][1]
            if not (np.array_equal(W[t], T[t]) and abs(T[t][1] - hf) > cfg.band * abs(hf)):
                bad += 1
    out.append(("band: held days keep all legs, |target-held| <= 10%|held|; resize days > 10% and W==target",
                bad == 0, f"band_hold {n_hold}, resize {n_resize} decision-days over 6 runs; violations {bad}"))
    return out


def estimates_independent(res: dict, cfg: Config, rows: list[int]) -> list:
    """Recompute beta, h, sigma, k at given rows with np.polyfit / pandas (independent code path)."""
    worst = 0.0
    for dv in DATA_VARIANTS:
        R = res["R"][dv]
        for p in PORTFOLIOS:
            s = res["sims"][(p, dv)]
            for t in rows:
                w = pd.DataFrame(R[t - cfg.beta_window + 1: t + 1], columns=["spy", "a", "b"])
                h = np.polyfit(w["b"], w["a"], 1)[0] if p == "P2" else 0.0
                unit = -w["a"] + h * w["b"]
                beta = np.polyfit(w["spy"], unit, 1)[0]
                u = (unit - beta * w["spy"]).iloc[-cfg.vol_window:]
                sig = u.std() * np.sqrt(252)
                k = cfg.vol_target / sig
                for a, b in ((h, s["h"][t]), (beta, s["beta"][t]), (sig, s["sigma"][t]), (k, s["k"][t])):
                    worst = max(worst, abs(a - b) / max(1.0, abs(a)))
    return [("estimates: beta, h, sigma, k recomputed independently (np.polyfit/pandas) at slice rows",
             worst < 1e-9, f"max relative deviation {worst:.2e} over {len(rows)} rows x 3 P x 2 data")]


def pnl_independent(res: dict) -> list:
    worst = 0.0
    m = res["m"]
    for (p, v), s in res["series"].items():
        dv, lag = s["data"], s["lag"]
        W = pd.DataFrame(res["sims"][(p, dv)]["W"], columns=["spy", "f30", "f90"])
        R = pd.DataFrame(res["R"][dv], columns=["spy", "f30", "f90"]).fillna(0.0)
        ind = (W.shift(lag).fillna(0.0) * R).sum(axis=1).values
        worst = max(worst, np.abs(ind - s["ret"]).max())
    return [("P&L: portfolio return = W[t-lag] . R[t] recomputed via pandas shift (base lag 1, delay lag 2)",
             worst < 1e-15, f"max abs diff {worst:.2e} across 9 series; dates {m.dates[0]}..{m.dates[-1]}")]


def data_identities(res: dict) -> list:
    lv = level_identity(res["m"])
    ok_lv = all(v[1] == 0 for v in lv.values())
    out = [("f-point level identity (basket rule) on all rows of the D1 sample", ok_lv,
            "; ".join(f"{k}: max err {v[0]:.1e}, rows >1e-6: {v[1]}" for k, v in lv.items()))]
    for d in res["treat_diag"]:
        out.append((f"{d['leg']}w_ret return identity on unflagged non-VIX-node rows", d["identity_share_within_1e-6"] == 1.0,
                    f"rows {d['identity_rows_checked']}, share within 1e-6 {d['identity_share_within_1e-6']:.5f}, "
                    f"max abs err {d['identity_max_abs_err']:.1e}; VIX-node formula share {d['vixnode_share_within_1e-6']}"))
    return out




ROW_DATE_COLS = {"date", "decision_date", "return_date", "start", "end", "mdd_peak", "mdd_trough", "mdd_recovery",
                 "first_return_date", "last_return_date", "year"}


def no_heldout_dates(outdir: Path, label: str = "results/D1") -> tuple:
    """Every row-date column of every CSV must be before the held-out start. ISO strings elsewhere
    (contract expiry identifiers in the basket description) are counted and reported, not failed."""
    bad, other = [], 0
    files = sorted(outdir.glob("*.csv"))
    n_vals = 0
    for f in files:
        df = pd.read_csv(f, dtype=str)
        for c in df.columns:
            if c in ROW_DATE_COLS:
                v = df[c].dropna().str.slice(0, 10)
                if c == "year":
                    v = v + "-01-01"
                v = v[v.str.match(r"\d{4}-\d{2}-\d{2}")]
                n_vals += len(v)
                if (v >= HELDOUT_START).any():
                    bad.append(f"{f.name}:{c}")
            else:
                other += int(df[c].dropna().str.contains(r"\b20(?:19|2\d)-\d{2}-\d{2}\b", regex=True).sum())
    return (f"no row dated on or after the held-out start in any {label} CSV (all row-date columns)", not bad,
            f"scanned {len(files)} CSV files, {n_vals} row-date values; offending columns: {bad}; "
            f"cells with later contract-expiry identifiers only (e.g. Jan contract in a Dec basket): {other}")


# ----------------------------------------------------------------------------------------------
# D1b checks (SPEC "Amendment D1b"): weekly all-leg refresh replaces the f30 band.

D1B_MOVE_ACTIONS = ("entry", "reentry", "refresh", "gate_exit")


def gate_d1b(res: dict) -> list:
    """T2: P1 exactly flat after every f60<f30 close; exits immediate; re-entries at full current target."""
    out = []
    for dv in DATA_VARIANTS:
        s = res["sims"][("P1", dv)]
        first = s["first_decision"]
        idx = np.arange(len(s["W"]))
        post = idx >= first
        closed = post & ~s["gate_open"]
        opened = post & s["gate_open"]
        z_closed = np.all(s["W"][closed] == 0)
        nz_open = np.all(s["W"][opened][:, 1] != 0)
        H = res["series"][("P1", "base" if dv == "recon" else "published")]["H"]
        nxt = np.where(closed)[0] + 1
        held_after = np.all(H[nxt[nxt < len(H)]] == 0)
        act = s["action"]
        re_idx = np.where(act == "reentry")[0]
        ex_idx = np.where(act == "gate_exit")[0]
        re_ok = all(np.array_equal(s["W"][t], s["target"][t]) and s["gate_open"][t] and s["W"][t - 1][1] == 0
                    for t in re_idx)
        ex_ok = all(np.all(s["W"][t] == 0) and s["W"][t - 1][1] != 0 and not s["gate_open"][t] for t in ex_idx)
        # every open close that follows a closed close must be a re-entry (no waiting for the schedule)
        trans = np.where(opened[1:] & closed[:-1])[0] + 1
        trans_ok = bool(np.all(act[trans] == "reentry"))
        off_sched = int(np.sum(~s["refresh_day"][re_idx]))
        out.append((f"D1b P1 gate ({dv}): W exactly 0 after every f60<f30 close, nonzero otherwise; "
                    f"exit immediate; re-entry at first open close at full current target",
                    bool(z_closed and nz_open and held_after and re_ok and ex_ok and trans_ok),
                    f"closed decision days {int(closed.sum())}, all W==0: {z_closed}; held over t+1 ==0: {held_after}; "
                    f"open days {int(opened.sum())}, all w_f30!=0: {nz_open}; exits {len(ex_idx)} ok: {ex_ok}; "
                    f"re-entries {len(re_idx)} all W==target: {re_ok}; closed->open transitions {len(trans)} all re-entry: "
                    f"{trans_ok}; re-entries off the weekly schedule: {off_sched}"))
    return out


def schedule_d1b(res: dict, dates: np.ndarray, f1x_trunc: np.ndarray, full_dates: np.ndarray, cfg) -> list:
    """Weekly schedule, recomputed by an independent code path (pandas Period weeks; counting calendar
    rows in (t, F1x] with pandas) and compared with the engine's schedule and actions."""
    out = []
    n = len(dates)
    fd = pd.Series(pd.DatetimeIndex(full_dates))
    wk = fd.dt.to_period("W-SUN")
    we_full = (wk != wk.shift(-1)).to_numpy(copy=True)
    we_full[-1] = True
    we = we_full[:n]
    ex = pd.DatetimeIndex(f1x_trunc)
    full_idx = pd.DatetimeIndex(full_dates)
    td = np.array([int(((full_idx > d) & (full_idx <= e)).sum()) for d, e in zip(pd.DatetimeIndex(dates), ex)])
    skip_ind = we & (td >= 1) & (td <= cfg.expiry_skip_tdays)
    ref_ind = we & ~skip_ind
    s0 = res["sims"][("P0", "recon")]
    sched_ok = np.array_equal(ref_ind, s0["refresh_day"]) and np.array_equal(skip_ind, s0["skipped_day"])
    # weekday profile of the skipped days (expected: mostly Fridays before a Wednesday expiry)
    sk_days = pd.DatetimeIndex(dates[skip_ind])
    out.append(("D1b schedule: refresh days = last trading day of each calendar week; skipped weeks are exactly those "
                "whose last trading day is 1-3 trading days before an F1 expiry (independent recomputation)",
                bool(sched_ok),
                f"week-ends {int(we.sum())}, refresh days {int(ref_ind.sum())}, skipped {int(skip_ind.sum())} "
                f"(skipped tdte counts {dict(zip(*np.unique(td[skip_ind], return_counts=True)))}; "
                f"skipped weekdays {dict(zip(*np.unique(sk_days.day_name(), return_counts=True)))}); "
                f"identical to engine: {sched_ok}"))
    bad_move = bad_ref = bad_hold = bad_ident = 0
    n_ref = n_hold = n_skip = 0
    for key, s in res["sims"].items():
        W, T, act = s["W"], s["target"], s["action"]
        first = s["first_decision"]
        for t in range(first, n):
            a = act[t]
            changed = not np.array_equal(W[t], W[t - 1])
            if changed and a not in D1B_MOVE_ACTIONS:
                bad_move += 1
            if a == "refresh":
                n_ref += 1
                if not (s["refresh_day"][t] and np.array_equal(W[t], T[t])):
                    bad_ref += 1
            elif a in ("hold", "skip_expiry_hold"):
                n_hold += a == "hold"
                n_skip += a == "skip_expiry_hold"
                if not np.array_equal(W[t], W[t - 1]) or W[t][1] == 0 or s["refresh_day"][t] or \
                        (a == "skip_expiry_hold") != bool(s["skipped_day"][t]):
                    bad_hold += 1
            # every scheduled day while invested (and not a gate transition) must be a refresh
            if s["refresh_day"][t] and W[t][1] != 0 and W[t - 1][1] != 0 and a != "refresh":
                bad_ref += 1
            if a in ("entry", "reentry", "refresh"):
                b, h = s["beta"][t], s["h"][t]
                bad_ident += int(abs(W[t][0] - b * W[t][1]) > 1e-14 or abs(W[t][2] + h * W[t][1]) > 1e-14
                                 or not np.array_equal(W[t], T[t]))
    out.append(("D1b refresh: weights change only on refresh/entry/re-entry/gate-exit days; refresh days set ALL legs "
                "to target; every scheduled invested day is a refresh", bad_move == 0 and bad_ref == 0,
                f"refresh decision-days {n_ref} over 6 runs; changes on non-refresh/non-gate days: {bad_move}; "
                f"refresh violations: {bad_ref}"))
    out.append(("D1b hold: weights constant (all legs, NAV fractions) between refreshes, incl. skipped expiry weeks",
                bad_hold == 0, f"hold days {n_hold}, skip_expiry_hold days {n_skip} over 6 runs; violations {bad_hold}"))
    out.append(("D1b hedge identity on every refresh/entry/re-entry day: held w_spy = beta_t*w_f30, w_f90 = -h_t*w_f30",
                bad_ident == 0, f"violations {bad_ident} (tolerance 1e-14)"))
    return out

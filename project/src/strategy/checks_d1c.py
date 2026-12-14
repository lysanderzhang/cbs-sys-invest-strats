"""D1c unit checks (P4 and V1-V4). Each returns a list of (name, passed, detail)."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .config import HELDOUT_START
from .pdv import DT, PDVConfig, kernel
from .pipeline import DATA_VARIANTS
from .pipeline_d1c import GATED, PORTFOLIOS_D1C, run_d1c

LEVEL_COLS = ["SPY", "VIX", "f30", "f60", "f90"] + [f"F{k}" for k in range(1, 10)]
RET_COLS = ["f30w_ret", "f90w_ret"]
SIM_KEYS = ("W", "target", "beta", "h", "sigma", "k", "gate_open")
SIG_KEYS = ("rvhat", "gap", "rvhat_v3", "gap_v3", "rv_trailing", "gap_v4")

# Memo R2 section 2.3 / section 4 parameter tables (5 decimals): refit year -> (a1, d1, a2, d2, b0, b1, b2)
MEMO_THETA = {
    2009: (1.79173, 0.04165, 6.00000, 0.11544, 0.11624, -0.07270, 0.59607),
    2010: (0.67431, 0.00852, 6.00000, 0.09764, 0.11486, -0.14108, 0.54101),
    2011: (0.62595, 0.00752, 6.00000, 0.10327, 0.11759, -0.14401, 0.52741),
    2012: (0.63812, 0.00797, 6.00000, 0.10640, 0.10573, -0.14340, 0.54678),
    2013: (0.59229, 0.00646, 6.00000, 0.11313, 0.09862, -0.14755, 0.55908),
    2014: (0.55933, 0.00519, 6.00000, 0.11827, 0.09186, -0.14666, 0.57435),
    2015: (0.53715, 0.00457, 6.00000, 0.12293, 0.09128, -0.14855, 0.56570),
    2017: (0.84269, 0.01011, 2.22138, 0.03585, 0.05955, -0.09401, 0.67181),
}
MEMO_GAP = {"mean": 1.46334, "p1": -4.12349, "p5": -2.10735, "p10": -1.08933, "p25": 0.14441, "p50": 1.28422,
            "p75": 2.64275, "p95": 5.60502, "share_lt0": 0.22758, "spells_lt0": 96}
MEMO_FEB2018 = {"2018-01-30": 10.88153, "2018-01-31": 10.05860, "2018-02-01": 9.70433, "2018-02-02": 16.63716,
                "2018-02-05": 29.90869}


def _perturb_pos(raw: pd.DataFrame, rows: np.ndarray, seed: int) -> pd.DataFrame:
    """Positive multiplicative perturbation of every level/price (keeps SPY > 0 so log returns exist) and
    additive perturbation of published leg returns, on the given rows only."""
    rng = np.random.default_rng(seed)
    out = raw.copy()
    for c in LEVEL_COLS:
        v = out[c].values.astype(float).copy()
        v[rows] = v[rows] * np.exp(0.3 * rng.standard_normal(len(rows)))
        out[c] = v
    for c in RET_COLS:
        v = out[c].values.astype(float).copy()
        v[rows] = v[rows] + 0.02 * rng.standard_normal(len(rows))
        out[c] = v
    return out


def lookahead(raw, tdte, cfg, week_end, pcfg, res, test_rows: list[int]) -> list:
    """Perturb all inputs on rows > t, rerun the whole D1c pipeline (data treatment, every GL refit, gates,
    7 portfolios x 2 data variants). Signals, gates, estimates and weights on rows <= t must be bit-identical."""
    out = []
    d = res["m"].dates
    for i, t in enumerate(test_rows):
        r2 = run_d1c(_perturb_pos(raw, np.arange(t + 1, len(raw)), 200 + i), tdte, cfg, week_end, pcfg)
        same_sig = all(np.array_equal(res["sig"][k][: t + 1], r2["sig"][k][: t + 1], equal_nan=True) for k in SIG_KEYS)
        same_sim = all(np.array_equal(np.asarray(res["sims"][key][k])[: t + 1], np.asarray(r2["sims"][key][k])[: t + 1],
                                      equal_nan=True) for key in res["sims"] for k in SIM_KEYS)
        fits_t = [y for y, f in res["sig"]["fits"].items() if f["refit_row"] <= t]
        same_fit = all(np.array_equal(res["sig"]["fits"][y]["theta"], r2["sig"]["fits"][y]["theta"]) and
                       np.array_equal(res["sig"]["fits"][y]["b"], r2["sig"]["fits"][y]["b"]) for y in fits_t)
        chg = (not np.array_equal(res["sig"]["rvhat"][t + 1:], r2["sig"]["rvhat"][t + 1:], equal_nan=True)) and any(
            not np.array_equal(res["sims"][key]["W"][t + 1:], r2["sims"][key]["W"][t + 1:]) for key in res["sims"])
        refit_here = any(f["refit_row"] == t for f in res["sig"]["fits"].values())
        out.append((f"lookahead: perturb rows > {d[t]} (row {t}{', refit date' if refit_here else ''})",
                    bool(same_sig and same_sim and same_fit and chg),
                    f"RVhat/gap/V3/V4 signals rows<=t identical: {same_sig}; gates, W, targets, estimates rows<=t "
                    f"identical for 7 portfolios x 2 data: {same_sim}; theta of {len(fits_t)} refits at or before t "
                    f"identical: {same_fit}; later RVhat and weights changed (perturbation effective): {chg}"))
    t = test_rows[-1]
    r3 = run_d1c(_perturb_pos(raw, np.array([t]), 999), tdte, cfg, week_end, pcfg)
    prior = all(np.array_equal(res["sig"][k][:t], r3["sig"][k][:t], equal_nan=True) for k in SIG_KEYS) and all(
        np.array_equal(res["sims"][key]["W"][:t], r3["sims"][key]["W"][:t]) for key in res["sims"])
    ctrl = res["sig"]["rvhat"][t] != r3["sig"]["rvhat"][t] and res["sig"]["gap_v4"][t] != r3["sig"]["gap_v4"][t]
    out.append((f"lookahead positive control: perturb row {d[t]} only", bool(prior and ctrl),
                f"RVhat_t and V4 gap_t change: {ctrl}; all signals and W on rows < t unchanged: {prior}"))
    return out


def pdv_spec(res, pcfg: PDVConfig, data_end: str) -> list:
    sig = res["sig"]
    d = res["m"].dates
    n = len(d)
    out = []
    # kernels
    worst = 0.0
    lag = np.arange(pcfg.lags)
    for a, dl in ((0.5, 1 / 252), (1.79, 0.04), (6.0, 0.25), (2.2, 0.036)):
        k = kernel(a, dl, pcfg.lags)
        ind = np.array([(i / 252 + dl) ** (-a) for i in lag])
        ind = ind / (ind.sum() / 252)
        worst = max(worst, abs(k.sum() * DT - 1), np.abs(k - ind).max() / ind.max())
    out.append(("PDV kernels: TSPL (tau+delta)^-alpha on 252 lags tau_i=i/252, renormalised so sum K dt = 1",
                pcfg.lags == 252 and worst < 1e-12, f"L = {pcfg.lags}; max deviation from independent formula "
                f"(relative) / normalisation {worst:.1e}"))
    lo = np.array([pcfg.a1_bounds[0], pcfg.d_bounds[0], pcfg.a2_bounds[0], pcfg.d_bounds[0]])
    hi = np.array([pcfg.a1_bounds[1], pcfg.d_bounds[1], pcfg.a2_bounds[1], pcfg.d_bounds[1]])
    th = np.array([f["theta"] for f in sig["fits"].values()])
    spec_b = (pcfg.a1_bounds == (0.5, 6.0) and pcfg.a2_bounds == (1.05, 6.0) and pcfg.d_bounds == (1 / 252, 0.25))
    inb = bool(((th >= lo - 1e-12) & (th <= hi + 1e-12)).all())
    out.append(("PDV bounds as specified (alpha1 [0.5,6], alpha2 [1.05,6], delta [1/252,0.25]); all fits inside",
                bool(spec_b and inb and all(f["status"] > 0 for f in sig["fits"].values())),
                f"bounds match SPEC/memo: {spec_b}; {len(th)} fitted theta inside bounds: {inb}; least_squares "
                f"status codes {[f['status'] for f in sig['fits'].values()]} (> 0 = converged); bound flags "
                f"{[f['bound_flags'] for f in sig['fits'].values()]}"))
    # refit dates and training cutoff (a)
    years = d.astype("datetime64[Y]").astype(int) + 1970
    exp_years = list(range(pcfg.first_refit_year, int(years[-1])))
    exp_rows = [int(np.where(years == y)[0][-1]) for y in exp_years]
    got_rows = [f["refit_row"] for f in sig["fits"].values()]
    out.append(("PDV refit schedule: last workbook row of each year from 2009 (data truncated at "
                f"{data_end}: refits 2009-12-31..{d[exp_rows[-1]]})", got_rows == exp_rows,
                f"refit dates {[str(d[r]) for r in got_rows]}"))
    bad, detail = 0, []
    for y, f in sig["fits"].items():
        tr, i_d = f["train_rows"], f["refit_row"]
        end = tr + pcfg.horizon
        excl = end > i_d - 21                           # decision (a): excluded iff target_end > refit_row - 21
        all_cand = np.arange(pcfg.lags, i_d + 1)
        expected = all_cand[~(all_cand + pcfg.horizon > i_d - 21)]
        ok = (not excl.any()) and np.array_equal(tr, expected) and end.max() == i_d - 21 and tr[0] == pcfg.lags \
            and np.isfinite(sig["target"][tr]).all()
        bad += not ok
        detail.append(f"{d[i_d]}: n={len(tr)}, last target end row {end.max()} = refit row - 21 ({i_d - 21}): "
                      f"{end.max() == i_d - 21}")
    out.append(("PDV training cutoff (a), inclusive: pair used iff target_end <= refit_row - 21 (t <= i_d - 42); "
                "first pair at row 252 (2008-01-03); boundary pair target_end = i_d - 21 included",
                bad == 0, "; ".join(detail)))
    ty = sig["theta_year"]
    app_ok = all(np.all((years[ty == y] == y + 1)) for y in sig["fits"]) and \
        np.array_equal(np.isfinite(sig["rvhat"]), ty > 0) and \
        all(f["refit_row"] < np.where(ty == y)[0].min() for y, f in sig["fits"].items())
    first_fc = d[np.where(np.isfinite(sig["rvhat"]))[0][0]]
    out.append(("PDV theta_Y applied only to rows of calendar year Y, all after the refit row; first RVhat 2010-01-04",
                bool(app_ok and str(first_fc) == "2010-01-04"), f"first forecast {first_fc}; rows with RVhat "
                f"{int(np.isfinite(sig['rvhat']).sum())} of {n}"))
    return out


def pdv_independent(res, pcfg: PDVConfig, rows: list[int]) -> list:
    """Recompute R1, Sigma, RVhat (python loops), RV21 forward target and trailing RV (pandas rolling)."""
    m, sig = res["m"], res["sig"]
    spy = m.spy
    w1 = w2 = 0.0
    years = m.dates.astype("datetime64[Y]").astype(int) + 1970
    for t in rows:
        f = sig["fits"][int(years[t]) - 1]
        a1, d1, a2, d2 = f["theta"]
        num1 = [(i / 252 + d1) ** (-a1) for i in range(252)]
        num2 = [(i / 252 + d2) ** (-a2) for i in range(252)]
        s1, s2 = sum(num1) / 252, sum(num2) / 252
        R1 = sum(num1[i] / s1 * (spy[t - i] / spy[t - i - 1] - 1) for i in range(252))
        Sg = np.sqrt(sum(num2[i] / s2 * (spy[t - i] / spy[t - i - 1] - 1) ** 2 for i in range(252)))
        rv = 100 * (f["b"][0] + f["b"][1] * R1 + f["b"][2] * Sg)
        w1 = max(w1, abs(rv - sig["rvhat"][t]))
    lr = pd.Series(np.log(spy)).diff()
    tr = 100 * np.sqrt(252 / 21 * (lr ** 2).rolling(21).sum())
    fw = tr.shift(-21)
    ok = np.isfinite(sig["rv_trailing"])
    w2 = max(np.nanmax(np.abs(tr.values[ok] - sig["rv_trailing"][ok])),
             np.nanmax(np.abs(fw.values - sig["target"])))
    same_nan = np.array_equal(np.isnan(fw.values), np.isnan(sig["target"])) and \
        np.array_equal(np.isnan(tr.values), np.isnan(sig["rv_trailing"]))
    return [("PDV RVhat recomputed independently (python loops over 252 lags) at slice rows", w1 < 1e-9,
             f"max abs diff {w1:.2e} vol pts at {len(rows)} rows"),
            ("RV21 forward target and V4 trailing RV21 recomputed independently (pandas rolling); trailing RV at t "
             "uses returns t-20..t only; target at t uses t+1..t+21", bool(w2 < 1e-9 and same_nan),
             f"max abs diff {w2:.2e}; NaN pattern identical: {same_nan}")]


def memo_reproduction(res, pcfg: PDVConfig) -> list:
    sig, d = res["sig"], res["m"].dates
    worst = 0.0
    for y, ref in MEMO_THETA.items():
        f = sig["fits"][y]
        got = np.r_[f["theta"], f["b"]]
        worst = max(worst, np.abs(got - np.array(ref)).max())
    sel = (d >= np.datetime64("2010-01-04")) & (d <= np.datetime64("2016-12-30"))
    g = sig["gap"][sel]
    closed = g < 0
    spells = int(np.sum(closed[1:] & ~closed[:-1]) + closed[0])
    got = {"mean": g.mean(), **{f"p{q}": np.percentile(g, q) for q in (1, 5, 10, 25, 50, 75, 95)},
           "share_lt0": closed.mean()}
    wg = max(abs(got[k] - MEMO_GAP[k]) for k in got)
    wf = max(abs(sig["rvhat"][np.where(d == np.datetime64(k))[0][0]] - v) for k, v in MEMO_FEB2018.items())
    v1 = abs(round(got["p10"], 5) - pcfg.threshold_v1)
    return [("R2 memo reproduction: walk-forward theta for refits 2009-2015 and 2017 (memo 2.3, 4) to 5 dp",
             worst < 6e-6, f"max abs diff {worst:.1e} over {len(MEMO_THETA)} refits x 7 parameters"),
            ("R2 memo reproduction: design gap distribution (memo 3.1: mean, p1..p95, share<0, 96 spells) and Feb-2018 "
             "RVhat (memo 4.1); V1 threshold = design p10 rounded to 5 dp",
             bool(wg < 6e-6 and spells == MEMO_GAP["spells_lt0"] and wf < 6e-6 and v1 < 1e-12),
             f"gap stats max abs diff {wg:.1e} (n={sel.sum()}); spells {spells}; Feb-2018 RVhat max diff {wf:.1e}; "
             f"p10 {got['p10']:.6f} vs V1 c {pcfg.threshold_v1}")]


def gate_mechanics(res, lags=(1, 2)) -> list:
    """For every gated portfolio and data variant: W exactly 0 on every closed decision day (after warm-up) and the
    held weight over t+lag is 0; nonzero when open; exits immediate; every closed->open transition is a re-entry at
    the full current target; gate arrays equal an independent recomputation from the signals."""
    out = []
    sig, G, m = res["sig"], res["gates"], res["m"]
    has = np.isfinite(sig["rvhat"])
    inv = m.level["f60"] >= m.level["f30"]
    ind = {"P1": inv,
           "P4": np.where(has, sig["gap"] >= 0, True),
           "V1": np.where(has, sig["gap"] >= -1.08933, True),
           "V2": inv & np.where(has, sig["gap"] >= 0, True),
           "V3": np.where(has, sig["gap_v3"] >= 0, True),
           "V4": np.where(has, sig["gap_v4"] >= 0, True)}
    g_ok = all(np.array_equal(G[p], ind[p]) for p in GATED)
    out.append(("gate arrays recomputed: P1 f60>=f30; P4 gap>=0; V1 gap>=-1.08933; V2 = P1 and P4; V3 gap(theta 2016) "
                ">=0; V4 VIX-RVtr21>=0; PDV gates open before the first RVhat (2010-01-04)", g_ok,
                "closed decision days (all rows) " + ", ".join(f"{p}: {int((~G[p]).sum())}" for p in GATED)))
    bad, det = [], []
    for p in GATED:
        for dv in DATA_VARIANTS:
            s = res["sims"][(p, dv)]
            n = len(s["W"])
            post = np.arange(n) >= s["first_decision"]
            closed = post & ~s["gate_open"]
            opened = post & s["gate_open"]
            act = s["action"]
            ok = np.all(s["W"][closed] == 0) and np.all(s["W"][opened][:, 1] != 0)
            for lag in lags:
                H = res["series"][(p, "base" if lag == 1 else "delay1")]["H"] if dv == "recon" else \
                    res["series"][(p, "published")]["H"]
                if dv == "pub" and lag == 2:
                    continue
                nx = np.where(closed)[0] + lag
                ok = ok and np.all(H[nx[nx < n]] == 0)
            re_idx = np.where(act == "reentry")[0]
            ex_idx = np.where(act == "gate_exit")[0]
            ok = ok and all(np.array_equal(s["W"][t], s["target"][t]) and s["W"][t - 1][1] == 0 for t in re_idx)
            ok = ok and all(s["W"][t - 1][1] != 0 and not s["gate_open"][t] for t in ex_idx)
            trans = np.where(opened[1:] & closed[:-1])[0] + 1
            ok = ok and bool(np.all(act[trans] == "reentry"))
            exits_all = np.where(closed[1:] & opened[:-1])[0] + 1
            ok = ok and bool(np.all(act[exits_all] == "gate_exit"))
            if not ok:
                bad.append(f"{p}/{dv}")
            if dv == "recon":
                det.append(f"{p}: exits {len(ex_idx)}, re-entries {len(re_idx)} "
                           f"({int(np.sum(~s['refresh_day'][re_idx]))} off schedule)")
    out.append(("gate mechanics (D1b T2) for P1, P4, V1-V4 x recon/pub: W == 0 exactly on closed closes and held 0 "
                "over t+1 (base) / t+2 (delay); nonzero when open; open->closed always gate_exit; closed->open always "
                "re-entry at full current target", not bad, "; ".join(det) + f"; failures: {bad}"))
    return out


def structure(res, res_d1b, d1b_dir: Path, windows: dict) -> list:
    """D1b mechanics otherwise identical: P0/P1 equal D1b's engine bit for bit; forced-inversion P4 equals D1b P1;
    P4/V1/V3/V4 equal P0 and V2 equals P1 before the first RVhat; V3 equals P4 through 2016-12-30."""
    out = []
    d = res["m"].dates
    eq = lambda a, b: all(np.array_equal(np.asarray(a[k]), np.asarray(b[k])) for k in ("W", "target", "action"))  # noqa
    p0 = all(eq(res["sims"][("P0", dv)], res_d1b["sims"][("P0", dv)]) for dv in DATA_VARIANTS)
    p1 = all(eq(res["sims"][("P1", dv)], res_d1b["sims"][("P1", dv)]) for dv in DATA_VARIANTS)
    ser = all(np.array_equal(res["series"][(p, v)]["ret"], res_d1b["series"][(p, v)]["ret"])
              for p in ("P0", "P1") for v in ("base", "delay1", "published"))
    out.append(("P0 and P1 here = D1b engine (simulate_weekly) bit-identical: weights, targets, actions, returns",
                bool(p0 and p1 and ser), f"P0: {p0}; P1: {p1}; 6 return series identical: {ser}"))
    # read-only cross-check with the stored D1b daily file on the common rows
    worst, nrow = 0.0, 0
    for w, f in (("design", "daily_returns_weights_design.csv"), ("validation", "daily_returns_weights_validation.csv")):
        st = pd.read_csv(d1b_dir / f)
        st = st[st["portfolio"].isin(["P0", "P1"])]
        pos = pd.Series(np.arange(len(d)), index=pd.Index(d.astype(str)))
        for (p, v), g in st.groupby(["portfolio", "variant"]):
            j = pos.reindex(g["date"]).values
            if np.isnan(j).any():
                continue
            j = j.astype(int)
            s = res["series"][(p, v)]
            worst = max(worst, np.abs(s["ret"][j] - g["ret"].values).max(),
                        np.abs(s["H"][j] - g[["w_spy", "w_f30", "w_f90"]].values).max())
            nrow += len(j)
    out.append(("P0/P1 returns and held weights equal stored results/D1b daily files (read-only, 10-dp CSV rounding)",
                worst < 1e-9 and nrow > 0, f"rows compared {nrow}; max abs diff {worst:.1e}"))
    pre = np.where(d < np.datetime64("2010-01-04"))[0]
    pre_ok = all(np.array_equal(res["sims"][(p, dv)]["W"][pre], res["sims"][("P0", dv)]["W"][pre])
                 for p in ("P4", "V1", "V3", "V4") for dv in DATA_VARIANTS) and \
        all(np.array_equal(res["sims"][("V2", dv)]["W"][pre], res["sims"][("P1", dv)]["W"][pre]) for dv in DATA_VARIANTS)
    out.append(("before the first RVhat (decisions < 2010-01-04): P4, V1, V3, V4 weights = P0; V2 = P1", bool(pre_ok),
                f"decision rows checked {len(pre)} ({d[pre[0]]}..{d[pre[-1]]})"))
    k = np.where(d <= np.datetime64("2016-12-30"))[0]
    v3 = all(np.array_equal(res["sims"][("V3", dv)]["W"][k], res["sims"][("P4", dv)]["W"][k]) for dv in DATA_VARIANTS)
    k2 = d >= np.datetime64("2017-01-03")
    v3b = np.array_equal(res["sig"]["rvhat_v3"][k2],
                         100 * (_feat(res, res["sig"]["fits"][2016]["theta"], np.where(k2)[0]) @ res["sig"]["fits"][2016]["b"]))
    out.append(("V3 = P4 on every decision row <= 2016-12-30; from 2017-01-03 V3 RVhat uses theta fitted 2016-12-30",
                bool(v3 and v3b), f"identical through 2016: {v3}; frozen-theta RVhat reproduced: {v3b}; rows differing "
                f"in gate state 2017-2018: {int(np.sum(res['gates']['V3'][k2] != res['gates']['P4'][k2]))}"))
    return out


def _feat(res, th, rows):
    from .pdv import GLModel
    return GLModel(res["sig"]["simple_ret"], PDVConfig()).features(th, rows)


def forced_inversion(raw, tdte, cfg, week_end, pcfg, res_d1b) -> list:
    m_inv = res_d1b["m"].level["f60"] >= res_d1b["m"].level["f30"]
    r = run_d1c(raw, tdte, cfg, week_end, pcfg, gate_override={"P4": m_inv})
    ok = all(np.array_equal(np.asarray(r["sims"][("P4", dv)][k]), np.asarray(res_d1b["sims"][("P1", dv)][k]),
                            equal_nan=k != "action")
             for dv in DATA_VARIANTS for k in ("W", "target", "action", "beta", "sigma", "k", "cap_scale"))
    sr = all(np.array_equal(r["series"][("P4", v)]["ret"], res_d1b["series"][("P1", v)]["ret"])
             for v in ("base", "delay1", "published"))
    return [("P4 with its gate forced to the inversion gate reproduces D1b P1 exactly (all rows, both data variants, "
             "base/delay/published returns)", bool(ok and sr), f"sims identical: {ok}; return series identical: {sr}")]


def no_heldout_strict(outdir: Path) -> tuple:
    """No CSV cell anywhere (any column) contains a date on or after the held-out start."""
    pat = re.compile(r"\b20(?:19|[2-9]\d)-\d{2}-\d{2}\b")
    bad, n = [], 0
    files = sorted(outdir.glob("*.csv"))
    for f in files:
        df = pd.read_csv(f, dtype=str)
        for c in df.columns:
            v = df[c].dropna()
            n += len(v)
            if v.str.contains(pat).any():
                bad.append(f"{f.name}:{c}")
        if any(pat.search(str(c)) for c in df.columns):
            bad.append(f"{f.name}:header")
    years = []
    for f in files:
        df = pd.read_csv(f, dtype=str)
        for c in ("year", "used_for_year"):
            if c in df.columns:
                years += [int(x) for x in df[c].dropna() if re.fullmatch(r"\d{4}", x)]
    ok = not bad and (not years or max(years) < int(HELDOUT_START[:4]))
    return ("no strategy/signal row on or after 2019-01-01: strict scan of every cell of every results/D1c CSV "
            "(any ISO date >= 2019-01-01 fails) and year columns < 2019", ok,
            f"files {len(files)}, cells {n}; offending: {bad}; max year value {max(years) if years else 'n/a'}")

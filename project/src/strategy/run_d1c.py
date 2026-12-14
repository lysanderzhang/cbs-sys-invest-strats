"""D1c entry script: P4 (P1 with the walk-forward Guyon-Lekeufack PDV stress gate) and variants V1-V4.

SPEC "R2 approved (2026-12-13, user)" and research/R2_memo.md sections 1-5, on the verified D1b engine (weekly
all-leg refresh, daily gate check, immediate exit, re-entry at full target), base timing and one-session delay.
P0 and P1 are re-reported on the common rows. Windows: design common 2010-01-05..2016-12-30 (return rows) and
validation 2017-01-01..2018-12-31.

Run from the repository root (unattended):

    $HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1c.py

Writes every output to project/results/D1c/. Inputs are truncated at 2018-12-31 BEFORE any computation (GL refits
2009-12-31..2017-12-29 only), so no held-out strategy return, weight, signal or metric is computed. The held-out
mode needs --window heldout --unlock-heldout --outdir <dir outside results/D1, D1b, D1c>; without the unlock flag
the script refuses (exit code 2) before reading any data. results/D1 and results/D1b are never written.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # no __pycache__ inside OneDrive

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # project/src

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy  # noqa: E402

from strategy import checks, checks_d1c  # noqa: E402
from strategy.config import (ANN, D1_DATA_END, D1_OUT, D1B_OUT, EXPECTED_SHA256, FULL_DATA_END, INPUT,  # noqa: E402
                             PROJECT, SHEET, TURNOVER_LABEL, ConfigD1b)
from strategy.data import last_trading_day_of_week, load_raw, sha256, trading_days_to_f1, truncate  # noqa: E402
from strategy.metrics import compare, stats  # noqa: E402
from strategy.pdv import PDVConfig  # noqa: E402
from strategy.pipeline import VARIANTS, run  # noqa: E402
from strategy.pipeline_d1c import GATED, PORTFOLIOS_D1C, run_d1c  # noqa: E402
from strategy.run_d1 import _md, load_s1  # noqa: E402
from strategy.run_d1b import lab  # noqa: E402

D1C_OUT = PROJECT / "results" / "D1c"
RUN_CMD = "$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1c.py"
REFUSAL = ("REFUSED: the held-out window is locked (SPEC E1, H-a). It runs once, in the single held-out run, with "
           "--window heldout --unlock-heldout --outdir <dir outside results/D1, results/D1b and results/D1c>. "
           "Nothing was read or written.")
WINDOWS_D1C = {"design_common": ("2010-01-05", "2016-12-30"), "validation": ("2017-01-01", "2018-12-31")}
WINDOWS_HELDOUT_D1C = {"heldout": ("2019-01-01", "2024-05-31")}
# signal (decision) rows used for gate diagnostics; design follows memo 3.1 (2010-01-04..2016-12-30)
SIGNAL_WINDOWS = {"design_common": ("2010-01-04", "2016-12-30"), "validation": ("2017-01-01", "2018-12-31"),
                  "heldout": ("2019-01-01", "2024-05-31")}
EPISODES = {"d1c": ("feb2018_episode.csv", "2018-01-26", "2018-02-28"),
            "heldout": ("feb_mar2020_episode.csv", "2020-02-14", "2020-03-31")}
DESIGN_FC = ("2010-01-04", "2016-11-30", "2016-12-30")   # decision (b): forecast dates and last target end
LEGS3 = ("spy", "f30", "f90")
GATE_SIGNAL = {"P1": None, "P4": "gap", "V1": "gap", "V2": "gap", "V3": "gap_v3", "V4": "gap_v4"}
PROTECTED = (D1_OUT, D1B_OUT, D1C_OUT)


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--window", choices=["d1c", "heldout"], default="d1c",
                    help="d1c = design common + validation (default); heldout = locked single run")
    ap.add_argument("--unlock-heldout", action="store_true", help="required for --window heldout")
    ap.add_argument("--outdir", default=None, help="output directory (heldout: required, outside results/D1, D1b, D1c)")
    return ap.parse_args(argv)


def heldout_outdir_ok(outdir) -> bool:
    return outdir is not None and Path(outdir).resolve() not in [p.resolve() for p in PROTECTED]


def main(argv=None) -> int:
    args = parse(argv)
    if args.window == "heldout":
        if not args.unlock_heldout:
            print(REFUSAL, file=sys.stderr)
            return 2
        if not heldout_outdir_ok(args.outdir):
            print("REFUSED: held-out output must go to an explicit --outdir outside results/D1, D1b and D1c.",
                  file=sys.stderr)
            return 2
        return execute(FULL_DATA_END, WINDOWS_HELDOUT_D1C, Path(args.outdir).resolve(), mode="heldout")
    outdir = Path(args.outdir).resolve() if args.outdir else D1C_OUT
    if outdir in (D1_OUT.resolve(), D1B_OUT.resolve()):
        print("REFUSED: results/D1 and results/D1b are frozen records; D1c never writes there.", file=sys.stderr)
        return 2
    return execute(D1_DATA_END, WINDOWS_D1C, outdir, mode="d1c")


# ----------------------------------------------------------------------------------------------

def spells(closed: np.ndarray) -> np.ndarray:
    """Lengths of maximal runs of True."""
    if not closed.any():
        return np.array([], int)
    x = np.r_[False, closed, False].astype(int)
    st = np.where(np.diff(x) == 1)[0]
    en = np.where(np.diff(x) == -1)[0]
    return en - st


def execute(end: str, windows: dict, outdir: Path, mode: str) -> int:
    t0 = time.time()
    cfg = ConfigD1b()
    pcfg = PDVConfig()
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"run_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
           f"mode: {mode} (D1c: P4 + V1-V4 on the D1b engine); data truncated at {end} before computation",
           f"python: {sys.executable} ({platform.python_version()}); numpy {np.__version__}; pandas {pd.__version__}; "
           f"scipy {scipy.__version__}",
           f"command: {RUN_CMD}" + ("" if mode == "d1c" else " --window heldout --unlock-heldout --outdir ..."),
           f"input: {INPUT.relative_to(PROJECT.parent)} sheet {SHEET}"]
    h0 = sha256(INPUT)
    log.append(f"input_sha256: {h0} (expected {EXPECTED_SHA256}: {'MATCH' if h0 == EXPECTED_SHA256 else 'MISMATCH'})")
    if h0 != EXPECTED_SHA256:
        print("\n".join(log), file=sys.stderr)
        return 3
    log.append(f"config: {json.dumps(cfg.as_dict())}")
    log.append(f"pdv_config: {json.dumps(pcfg.as_dict())}")

    raw_full = load_raw(INPUT, SHEET)
    full_dates = raw_full["Date"].values                                           # dates only (calendar)
    tdte = trading_days_to_f1(full_dates, raw_full["F1x"].values)                  # dates only
    week_end = last_trading_day_of_week(full_dates)                                # dates only
    raw = truncate(raw_full, end)
    del raw_full
    assert raw["Date"].max() <= pd.Timestamp(end)
    log.append(f"rows used: {len(raw)} ({raw['Date'].iloc[0].date()}..{raw['Date'].iloc[-1].date()})")

    res = run_d1c(raw, tdte, cfg, week_end, pcfg)
    res_d1b = run(raw, tdte, cfg, week_end)                    # D1b engine, for the identity checks only
    m, sig, G = res["m"], res["sig"], res["gates"]
    dates, n = m.dates, m.n
    first_dec = cfg.warmup_returns
    first_ret = first_dec + 1
    for r in sig["log"]:
        log.append(f"refit {r['refit_date']} (year {r['used_for_year']}): n={r['n_train']}, "
                   f"a1={r['alpha1']:.5f} d1={r['delta1']:.5f} a2={r['alpha2']:.5f} d2={r['delta2']:.5f} "
                   f"b=({r['b0']:.5f},{r['b1']:.5f},{r['b2']:.5f}) status={r['ls_status']} bounds={r['bound_flags']}")

    s1 = load_s1(end, dates)
    spy = np.nan_to_num(m.spy_ret, nan=0.0)
    ser = res["series"]

    def widx(lo, hi):
        sel = (dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)) & (np.arange(n) >= first_ret)
        return np.where(sel)[0]

    metrics, comps, tc_rows, warm, attr_rows, gd_rows = [], [], [], [], [], []
    for wname, (lo, hi) in windows.items():
        idx = widx(lo, hi)
        d_w = dates[idx]
        start_label = f"{dates[idx[0] - 1]} (start)"
        warm.append({"window": wname, "spec_range_return_rows": f"{lo}..{hi}", "first_return_date": str(d_w[0]),
                     "last_return_date": str(d_w[-1]), "n_return_days": len(idx),
                     "first_base_decision_date": str(dates[idx[0] - 1]),
                     "first_delay_decision_date": str(dates[idx[0] - 2]),
                     "note": "warm-up ended 2007-07-05 (126 return days); trailing estimators and positions carried "
                             "in from before the window; PDV gates exist from decision 2010-01-04"})
        for p in PORTFOLIOS_D1C:
            for v in VARIANTS:
                s = ser[(p, v)]
                metrics.append(stats(f"{p} {v}", s["ret"][idx], d_w, start_label, spy[idx], s["H"][idx, 1] != 0,
                                     s["to_tgt"][idx], s["to_dad"][idx], window=wname, portfolio=p, variant=v,
                                     cost_bp=0.0))
            for v in ("base", "delay1"):
                s = ser[(p, v)]
                for bp in cfg.costs_bp[1:]:
                    r_net = s["ret"][idx] - bp / 1e4 * s["to_dad"][idx]
                    metrics.append(stats(f"{p} {v} net {bp:g}bp (turnover proxy)", r_net, d_w, start_label, spy[idx],
                                         s["H"][idx, 1] != 0, s["to_tgt"][idx], s["to_dad"][idx], window=wname,
                                         portfolio=p, variant=v, cost_bp=bp))
        mv = {}
        for v in ("base", "delay1"):
            p0, p4 = ser[("P0", v)], ser[("P4", v)]
            c = p4["ret"][idx].std(ddof=1) / p0["ret"][idx].std(ddof=1)
            mv[v] = (c, c * p0["ret"][idx])
            metrics.append(stats(f"P0 {v} matched-vol to P4 {v} (ex-post diagnostic)", mv[v][1], d_w, start_label,
                                 spy[idx], p0["H"][idx, 1] != 0, c * p0["to_tgt"][idx], c * p0["to_dad"][idx],
                                 window=wname, portfolio="P0", variant=f"{v} matched_vol_to_P4 x{c:.5f}", cost_bp=0.0))
        metrics.append(stats("SPY buy-and-hold", spy[idx], d_w, start_label, spy[idx], np.ones(len(idx), bool),
                             window=wname, portfolio="SPY", variant="benchmark", cost_bp=0.0))
        has_s1 = np.isfinite(s1["ret"][idx])
        if has_s1.any():
            j = idx[has_s1]
            metrics.append(stats("S1 sample (flat days = 0)", s1["ret"][j], dates[j], f"{dates[j[0] - 1]} (start)",
                                 spy[j], s1["held"][j] > 0, s1["to_tgt"][j], s1["to_dad"][j], window=wname,
                                 portfolio="S1", variant="benchmark" + ("" if has_s1.all() else " (partial window)"),
                                 cost_bp=0.0))
        for v in ("base", "delay1"):
            R_ = {p: ser[(p, v)]["ret"][idx] for p in PORTFOLIOS_D1C}
            tm = "base timing (T1)" if v == "base" else "one-session delay (T4)"
            comps.append(compare(f"P4 {v}", R_["P4"], f"P1 {v}", R_["P1"], wname, f"primary: PDV gate vs inversion gate; {tm}"))
            comps.append(compare(f"P4 {v}", R_["P4"], f"P0 {v}", R_["P0"], wname, f"PDV gate vs ungated; {tm}"))
            c, mvr = mv[v]
            comps.append(compare(f"P4 {v}", R_["P4"], f"P0 {v} matched-vol (x{c:.5f})", mvr, wname,
                                 f"EX-POST DIAGNOSTIC: P0 scaled by a constant to P4's realized vol in this window; {tm}"))
            for vv in ("V1", "V2", "V3", "V4"):
                comps.append(compare(f"{vv} {v}", R_[vv], f"P4 {v}", R_["P4"], wname, f"robustness variant vs P4; {tm}"))
            for vv in ("V1", "V2", "V3", "V4"):
                comps.append(compare(f"{vv} {v}", R_[vv], f"P1 {v}", R_["P1"], wname, f"secondary: variant vs P1; {tm}"))
            for p in PORTFOLIOS_D1C:
                comps.append(compare(f"{p} {v}", R_[p], "SPY", spy[idx], wname, f"buy-and-hold; {tm}"))
                if has_s1.all():
                    comps.append(compare(f"{p} {v}", R_[p], "S1 sample", s1["ret"][idx], wname, f"same dates; {tm}"))
        for p in PORTFOLIOS_D1C:
            b = ser[(p, "base")]["ret"][idx]
            comps.append(compare(f"{p} delay1", ser[(p, "delay1")]["ret"][idx], f"{p} base", b, wname,
                                 "T4 one-session delay vs base"))
            comps.append(compare(f"{p} published", ser[(p, "published")]["ret"][idx], f"{p} base", b, wname,
                                 "DT4 sensitivity: published f30w_ret/f90w_ret throughout"))
        s1_tt = np.nanmean(s1["to_tgt"][idx]) * ANN if has_s1.all() else np.nan
        s1_td = np.nanmean(s1["to_dad"][idx]) * ANN if has_s1.all() else np.nan
        for p in PORTFOLIOS_D1C:
            for v in VARIANTS:
                s = ser[(p, v)]
                row = {"window": wname, "portfolio": p, "variant": v,
                       "turnover_target_annual": s["to_tgt"][idx].mean() * ANN,
                       "turnover_drift_adj_annual": s["to_dad"][idx].mean() * ANN,
                       "ratio_drift_adj_to_sample_66.8x": s["to_dad"][idx].mean() * ANN / cfg.sample_turnover_ref,
                       "S1_turnover_target_same_window": s1_tt, "S1_turnover_drift_adj_same_window": s1_td}
                for bp in cfg.costs_bp:
                    for kind, to in (("dadj", s["to_dad"]), ("tgt", s["to_tgt"])):
                        rn = s["ret"][idx] - bp / 1e4 * to[idx]
                        row[f"ann_arith_{bp:g}bp_{kind}"] = rn.mean() * ANN
                        row[f"sharpe_{bp:g}bp_{kind}"] = rn.mean() / rn.std(ddof=1) * np.sqrt(ANN)
                tc_rows.append(row)
        # per-leg attribution by calendar year (D1b (i)), base and delay
        yrs = pd.DatetimeIndex(d_w).year
        Rb = np.nan_to_num(res["R"]["recon"], nan=0.0)
        for p in PORTFOLIOS_D1C:
            for v in ("base", "delay1"):
                s = ser[(p, v)]
                C = s["H"][idx] * Rb[idx]
                for y in list(np.unique(yrs)) + ["window_total"]:
                    sel = (yrs == y) if y != "window_total" else np.ones(len(idx), bool)
                    cs = C[sel].sum(axis=0)
                    pr = s["ret"][idx][sel]
                    attr_rows.append({"window": wname, "portfolio": p, "variant": v, "year": str(y),
                                      "n_days": int(sel.sum()), "contrib_f30": cs[1], "contrib_spy": cs[0],
                                      "contrib_f90": cs[2], "sum_legs": cs.sum(), "portfolio_sum_daily_ret": pr.sum(),
                                      "residual": pr.sum() - cs.sum(),
                                      "portfolio_compounded_ret": float(np.prod(1 + pr) - 1)})
        # gate diagnostics on signal (decision) rows
        slo, shi = SIGNAL_WINDOWS[wname]
        k = np.where((dates >= np.datetime64(slo)) & (dates <= np.datetime64(shi)))[0]
        inv_c = ~G["P1"][k]
        for p in GATED:
            cl = ~G[p][k]
            sp = spells(cl)
            act = res["sims"][(p, "recon")]["action"][k]
            row = {"window": wname, "gate": p, "signal_rows": f"{dates[k[0]]}..{dates[k[-1]]}", "n_rows": len(k),
                   "share_closed": cl.mean(), "n_closed_spells": len(sp), "single_row_spells": int((sp == 1).sum()),
                   "median_spell_rows": float(np.median(sp)) if len(sp) else np.nan,
                   "longest_spell_rows": int(sp.max()) if len(sp) else 0,
                   "n_gate_exits_recon": int((act == "gate_exit").sum()), "n_reentries_recon": int((act == "reentry").sum()),
                   "share_both_closed_with_inversion": float(np.mean(cl & inv_c)),
                   "share_this_only_closed": float(np.mean(cl & ~inv_c)),
                   "share_inversion_only_closed": float(np.mean(~cl & inv_c))}
            key = GATE_SIGNAL[p]
            if key:
                gv = sig[key][k]
                row.update({"signal": {"gap": "VIX-RVhat", "gap_v3": "VIX-RVhat(theta frozen 2016-12-30)",
                                       "gap_v4": "VIX-RVtrailing21"}[key],
                            "threshold": {"P4": 0.0, "V1": pcfg.threshold_v1, "V2": 0.0, "V3": 0.0, "V4": 0.0}[p],
                            "signal_mean": gv.mean(), "signal_std": gv.std(ddof=1),
                            **{f"signal_p{q}": np.percentile(gv, q) for q in (1, 5, 10, 25, 50, 75, 95)}})
            else:
                row.update({"signal": "f60-f30 (closed if < 0)", "threshold": 0.0})
            gd_rows.append(row)
        if mode == "d1c":
            write_daily(outdir, wname, idx, res)

    mt = pd.DataFrame(metrics)
    lab(mt).to_csv(outdir / "metrics.csv", index=False, float_format="%.8f")
    cp = pd.DataFrame(comps)
    cp.to_csv(outdir / "comparisons.csv", index=False, float_format="%.8f")
    tc = pd.DataFrame(tc_rows)
    lab(tc).to_csv(outdir / "turnover_costs.csv", index=False, float_format="%.8f")
    wu = pd.DataFrame(warm)
    wu.to_csv(outdir / "windows_warmup.csv", index=False)
    at = pd.DataFrame(attr_rows)
    at.to_csv(outdir / "leg_attribution_annual.csv", index=False, float_format="%.10f")
    gd = pd.DataFrame(gd_rows)
    gd.to_csv(outdir / "gate_diagnostics.csv", index=False, float_format="%.8f")
    rl = pd.DataFrame(sig["log"])
    rl.to_csv(outdir / "refit_log.csv", index=False, float_format="%.10f")

    yrs_all = pd.DatetimeIndex(dates).year
    lo0 = np.datetime64(list(windows.values())[0][0])
    rows_ = (np.arange(n) >= first_ret) & (dates >= lo0)
    ann = {f"{p} {v}": ser[(p, v)]["ret"] for p in PORTFOLIOS_D1C for v in VARIANTS}
    ann["SPY"] = spy
    ann["S1 sample"] = s1["ret"]
    ar = pd.DataFrame(ann)[rows_].groupby(yrs_all[rows_]).apply(lambda g: (1 + g).prod(min_count=1) - 1)
    ar.index.name = "year"
    ar.to_csv(outdir / "annual_returns.csv", float_format="%.8f")

    signals = signal_table(res, pcfg)
    signals.to_csv(outdir / "signals.csv", index=False, float_format="%.8f")
    fa, v4j = forecast_accuracy(res, mode)
    fa.to_csv(outdir / "forecast_accuracy.csv", index=False, float_format="%.8f")
    v4j.to_csv(outdir / "v4_justification.csv", index=False, float_format="%.8f")
    ep_name, ep_lo, ep_hi = EPISODES[mode]
    ep = episode(res, ep_lo, ep_hi)
    ep.to_csv(outdir / ep_name, index=False, float_format="%.10f")
    sl, hw = hand_slice(res, widx(*windows[list(windows)[0]]), pcfg)
    sl.to_csv(outdir / "hand_check_slice.csv", index=False, float_format="%.10f")
    hw.to_csv(outdir / "hand_check_rv_window.csv", index=False, float_format="%.10f")

    ck = []
    nsim = len(res["sims"])
    fix = lambda L: [(a, b, c.replace("6 runs", f"{nsim} runs").replace("9 series", f"{len(ser)} series"))  # noqa
                     for a, b, c in L]
    if mode == "d1c":
        ck.append(("D1c inputs truncated at 2018-12-31 before computation; GL refits end 2017-12-29",
                   str(dates[-1]) <= D1_DATA_END and rl["refit_date"].max() <= "2017-12-29",
                   f"last input row used {dates[-1]}; refits {rl['refit_date'].min()}..{rl['refit_date'].max()}"))
        ck += checks_d1c.pdv_spec(res, pcfg, end)
        yrows = [int(np.searchsorted(dates, np.datetime64(x))) for x in
                 ("2010-01-04", "2012-06-15", "2016-01-04", "2016-12-30", "2017-01-03", "2018-02-02", "2018-02-05")]
        ck += checks_d1c.pdv_independent(res, pcfg, yrows)
        ck += checks_d1c.memo_reproduction(res, pcfg)
        ck += checks_d1c.gate_mechanics(res)
        ck += checks_d1c.structure(res, res_d1b, D1B_OUT, windows)
        ck += checks_d1c.forced_inversion(raw, tdte, cfg, week_end, pcfg, res_d1b)
        ck += fix(checks.schedule_d1b(res, dates, m.Fx[:, 0], full_dates, cfg))
        ck += fix(checks.caps_and_identities(res, cfg))
        ck += fix(checks.pnl_independent(res))
        res_ok = float(np.abs(at["residual"]).max())
        ck.append(("per-leg attribution: f30 + SPY + f90 contributions sum to the summed daily return", res_ok < 1e-12,
                   f"max abs residual {res_ok:.2e} over {len(at)} rows"))
        sl_ok = float(np.abs(sl["port_ret_t1_engine"] - sl["port_ret_t1_by_hand"]).max()) < 1e-15 and \
            float(np.abs(sl["RVhat_by_hand"] - sl["RVhat_t"]).max()) < 1e-9 and \
            bool((sl["gate_open_by_hand"] == sl["gate_open_t"]).all())
        ck.append(("hand-check slice: RVhat = 100(b0+b1 R1+b2 Sigma), gate = (signal >= c), return = w . r", sl_ok,
                   f"{len(sl)} rows"))
        look = sorted(set([int(np.searchsorted(dates, np.datetime64(x))) for x in
                           ("2009-12-31", "2015-12-31", "2016-01-04", "2016-12-30", "2017-12-29", "2018-02-02")]
                          + [n - 40]))
        ck += checks_d1c.lookahead(raw, tdte, cfg, week_end, pcfg, res, look)
        jb = v4j.iloc[0]
        nxt = int(np.searchsorted(dates, np.datetime64(DESIGN_FC[1]))) + 1
        ck.append(("V4 justification rows: forecasts 2010-01-04..2016-11-30 (decision (b)); every target ends <= "
                   "2016-12-30; the next forecast's target would end after it; no return statistic",
                   bool(jb["last_forecast_date"] == DESIGN_FC[1] and jb["last_target_end_date"] <= DESIGN_FC[2]
                        and str(dates[nxt + pcfg.horizon]) > DESIGN_FC[2]),
                   f"n {int(jb['n'])}; last target end {jb['last_target_end_date']}; next forecast {dates[nxt]} target "
                   f"end {dates[nxt + pcfg.horizon]}"))
        before = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        prot = {str(d): {p.name: p.stat().st_mtime_ns for p in d.iterdir()} for d in (D1_OUT, D1B_OUT)}
        with tempfile.TemporaryDirectory() as td:
            rc = [main(["--window", "heldout"]), main(["--window", "heldout", "--outdir", td]),
                  main(["--outdir", str(D1_OUT)]), main(["--outdir", str(D1B_OUT)])]
            wrote = any(Path(td).iterdir())
        od_ok = [heldout_outdir_ok(x) for x in (None, D1_OUT, D1B_OUT, D1C_OUT)] == [False] * 4
        after = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        prot2 = {str(d): {p.name: p.stat().st_mtime_ns for p in d.iterdir()} for d in (D1_OUT, D1B_OUT)}
        ck.append(("held-out lock (unlock flag never passed): --window heldout refused with and without --outdir; "
                   "--outdir results/D1 or results/D1b refused; held-out outdir validator rejects none/D1/D1b/D1c",
                   rc == [2] * 4 and not wrote and before == after and prot == prot2 and od_ok,
                   f"exit codes {rc} (2 = refused); temp outdir written: {wrote}; results/D1c, D1, D1b unchanged: "
                   f"{before == after and prot == prot2}; validator: {od_ok}"))
        ck.append(reproduce_d1_d1b())
    h1 = sha256(INPUT)
    ck.append(("input workbook unchanged by the run", h1 == h0 == EXPECTED_SHA256, f"sha256 after run {h1}"))
    ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
    ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    if mode == "d1c":
        ck.append(checks_d1c.no_heldout_strict(outdir))
        ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
        ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    n_fail = int((~ckdf["passed"].astype(bool)).sum())
    log.append(f"unit checks: {len(ckdf) - n_fail}/{len(ckdf)} passed")
    for _, r in ckdf.iterrows():
        log.append(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['check']}: {r['detail']}")
    log.append(f"runtime_seconds: {time.time() - t0:.1f}")
    files = sorted(set([p.name for p in outdir.iterdir() if p.is_file()] + ["NOTES.md", "run_log.txt", "config.json"]))
    log.append("outputs: " + ", ".join(files))
    (outdir / "config.json").write_text(json.dumps({
        "config": cfg.as_dict(), "pdv_config": pcfg.as_dict(), "windows_return_rows": windows,
        "signal_windows": {k: SIGNAL_WINDOWS[k] for k in windows}, "data_end": end,
        "input": str(INPUT.relative_to(PROJECT.parent)), "sheet": SHEET, "input_sha256": h0, "command": RUN_CMD,
        "spec": "SPEC.md 'R2 approved (2026-12-13, user)'; research/R2_memo.md sections 1-5; Amendment D1b engine",
        "portfolios": list(PORTFOLIOS_D1C), "turnover_basis": TURNOVER_LABEL}, indent=2))
    (outdir / "run_log.txt").write_text("\n".join(log) + "\n")
    write_notes(outdir, cfg, pcfg, mt, cp, tc, gd, rl, fa, v4j, ep, ckdf, sl, files, h0, mode, at)
    print("\n".join(log))
    return 0 if n_fail == 0 else 1


def _hash_dir(d: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.iterdir()) if p.is_file()}


def reproduce_d1_d1b() -> tuple:
    """Rerun run_d1.py and run_d1b.py into a temporary directory outside OneDrive and compare every file's SHA-256
    with results/D1 and results/D1b (run_log.txt excluded: it holds the run timestamp and runtime)."""
    here = Path(__file__).resolve().parent
    det = []
    ok = True
    with tempfile.TemporaryDirectory() as td:
        for script, ref in (("run_d1.py", D1_OUT), ("run_d1b.py", D1B_OUT)):
            out = Path(td) / ref.name
            p = subprocess.run([sys.executable, "-B", str(here / script), "--outdir", str(out)],
                               capture_output=True, text=True, cwd=str(PROJECT.parent))
            a, b = _hash_dir(ref), _hash_dir(out)
            a.pop("run_log.txt", None)
            b.pop("run_log.txt", None)
            diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            ok = ok and p.returncode == 0 and not diff
            det.append(f"{script}: exit {p.returncode}, files compared {len(a)}, differing {diff}")
    return ("D1 and D1b reproduction: run_d1.py / run_d1b.py rerun into a temp dir; every output byte-identical to "
            "results/D1 and results/D1b except run_log.txt (timestamps)", ok, "; ".join(det))


def signal_table(res, pcfg) -> pd.DataFrame:
    m, sig, G = res["m"], res["sig"], res["gates"]
    ty = sig["theta_year"]
    refit_date = {y: str(m.dates[f["refit_row"]]) for y, f in sig["fits"].items()}
    df = pd.DataFrame({"date": m.dates.astype(str), "SPY": m.spy, "VIX": m.vix, "f30": m.level["f30"],
                       "f60": m.level["f60"], "spy_simple_ret": sig["simple_ret"], "spy_log_ret": sig["log_ret"],
                       "theta_refit_date": [refit_date.get(int(y), "") for y in ty],
                       "RVhat": sig["rvhat"], "gap": sig["gap"], "RVhat_V3_frozen2016": sig["rvhat_v3"],
                       "gap_V3": sig["gap_v3"], "RV_trailing21_V4": sig["rv_trailing"], "gap_V4": sig["gap_v4"]})
    for p in GATED:
        df[f"gate_open_{p}"] = G[p]
    df["RV21_forward_target_EXPOST_not_used_in_decisions"] = sig["target"]
    return df


def forecast_accuracy(res, mode) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Forecast accuracy of RVhat (P4), frozen-theta RVhat (V3) and trailing RV21 (V4) against the realized 21-row
    target RV21 (vol points). Signal/forecast statistics only: no return-based statistic."""
    m, sig = res["m"], res["sig"]
    d = m.dates
    H = 21
    win = {"design_common": DESIGN_FC, "validation": ("2017-01-03", None, "2018-12-31")}
    if mode == "heldout":
        win["heldout"] = ("2019-01-02", None, "2024-05-31")
    rows = []
    for w, (lo, hi, tend) in win.items():
        ok = (d >= np.datetime64(lo)) & np.isfinite(sig["target"]) & np.isfinite(sig["rvhat"])
        te = np.full(len(d), np.datetime64("NaT", "D"), dtype="datetime64[D]")
        te[: len(d) - H] = d[H:]
        ok &= te <= np.datetime64(tend)
        if hi:
            ok &= d <= np.datetime64(hi)
        j = np.where(ok)[0]
        y = sig["target"][j]
        for name, key in (("GL RVhat walk-forward (P4)", "rvhat"), ("GL RVhat theta frozen 2016-12-30 (V3)", "rvhat_v3"),
                          ("trailing 21-day RV (V4)", "rv_trailing")):
            f = sig[key][j]
            e = f - y
            rows.append({"window": w, "forecast": name, "first_forecast_date": str(d[j[0]]),
                         "last_forecast_date": str(d[j[-1]]), "last_target_end_date": str(d[j[-1] + H]), "n": len(j),
                         "rmse_volpts": float(np.sqrt(np.mean(e ** 2))), "bias_mean_forecast_minus_realized": float(e.mean()),
                         "mae_volpts": float(np.mean(np.abs(e))), "mean_forecast": float(f.mean()),
                         "mean_realized_RV21": float(y.mean())})
    fa = pd.DataFrame(rows)
    v4 = fa[(fa["window"] == "design_common") & fa["forecast"].str.contains("P4|V4")].reset_index(drop=True)
    gl, tr = v4.iloc[0], v4.iloc[1]
    v4 = pd.concat([v4, pd.DataFrame([{
        "window": "design_common", "forecast": "difference: trailing RV21 (V4) minus GL RVhat (P4)",
        "first_forecast_date": gl["first_forecast_date"], "last_forecast_date": gl["last_forecast_date"],
        "last_target_end_date": gl["last_target_end_date"], "n": gl["n"],
        "rmse_volpts": tr["rmse_volpts"] - gl["rmse_volpts"],
        "bias_mean_forecast_minus_realized": tr["bias_mean_forecast_minus_realized"] - gl["bias_mean_forecast_minus_realized"],
        "mae_volpts": tr["mae_volpts"] - gl["mae_volpts"], "mean_forecast": tr["mean_forecast"] - gl["mean_forecast"],
        "mean_realized_RV21": 0.0}])], ignore_index=True)
    v4["basis"] = "design-window forecast targets only (target end <= 2016-12-30); no return-based statistic"
    return fa, v4


def episode(res, lo, hi) -> pd.DataFrame:
    """Return rows lo..hi: P0 base and P1, P4, V1-V4 base and delay: decision, action, gate at decision, weights,
    daily and cumulative return; signals at each row's close."""
    m, sig, G = res["m"], res["sig"], res["gates"]
    dates = m.dates
    j = np.where((dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)))[0]
    R = res["R"]["recon"]
    df = pd.DataFrame({"date": dates[j].astype(str), "spy_ret": R[j, 0], "f30w_ret": R[j, 1],
                       "VIX_close": m.vix[j], "RVhat_close": sig["rvhat"][j], "gap_close": sig["gap"][j],
                       "RVtr21_close": sig["rv_trailing"][j], "gap_V4_close": sig["gap_v4"][j],
                       "f30_close": m.level["f30"][j], "f60_close": m.level["f60"][j]})
    for p in GATED:
        df[f"gate_open_{p}_at_close"] = G[p][j]
    for p, v in [("P0", "base")] + [(p, v) for p in GATED for v in ("base", "delay1")]:
        s = res["series"][(p, v)]
        sim = res["sims"][(p, "recon")]
        lag = s["lag"]
        pre = f"{p}_{v}_"
        df[pre + "decision_date"] = dates[j - lag].astype(str)
        df[pre + "decision_action"] = sim["action"][j - lag]
        df[pre + "gate_open_at_decision"] = G[p][j - lag] if p != "P0" else "n/a (ungated)"
        for k, leg in enumerate(LEGS3):
            df[pre + f"w_{leg}"] = s["H"][j, k]
        df[pre + "ret"] = s["ret"][j]
        df[pre + "cum_ret"] = np.cumprod(1 + s["ret"][j]) - 1
    return df


def write_daily(outdir: Path, wname: str, idx: np.ndarray, res: dict):
    m, sig, G = res["m"], res["sig"], res["gates"]
    dates = m.dates
    rows = []
    for p in PORTFOLIOS_D1C:
        for v, (dv, lag) in VARIANTS.items():
            s = res["series"][(p, v)]
            sim = res["sims"][(p, dv)]
            dec = idx - lag
            df = pd.DataFrame({"date": dates[idx].astype(str), "decision_date": dates[dec].astype(str),
                               "portfolio": p, "variant": v, "data": dv,
                               "gate_open_at_decision": G[p][dec] if p != "P0" else True,
                               "decision_action": sim["action"][dec],
                               "w_spy": s["H"][idx, 0], "w_f30": s["H"][idx, 1], "w_f90": s["H"][idx, 2],
                               "target_f30_at_decision": sim["target"][dec, 1],
                               "ret": s["ret"][idx], "turnover_target": s["to_tgt"][idx],
                               "turnover_drift_adj": s["to_dad"][idx]})
            for bp in (5.0, 10.0):
                df[f"ret_net_{bp:g}bp"] = df["ret"] - bp / 1e4 * df["turnover_drift_adj"]
            rows.append(df)
    lab(pd.concat(rows)).to_csv(outdir / f"daily_returns_weights_{wname}.csv", index=False, float_format="%.10f")


def hand_slice(res, idx, pcfg):
    """Hand-checkable decisions in the first window (reconstructed data, base timing)."""
    m, sig, G = res["m"], res["sig"], res["gates"]
    dates = m.dates
    lo, hi = idx[0] - 1, idx[-1] - 1
    from strategy.pdv import GLModel
    gm = GLModel(sig["simple_ret"], pcfg)
    years = dates.astype("datetime64[Y]").astype(int) + 1970

    def first(p, act, after=lo):
        a = res["sims"][(p, "recon")]["action"]
        c = np.where((a == act) & (np.arange(m.n) > after) & (np.arange(m.n) <= hi))[0]
        return int(c[0])

    t_ex = first("P4", "gate_exit")
    t_re = first("P4", "reentry", t_ex)
    t_ref = first("P4", "refresh", t_re)
    picks = [(t_ex, "P4", "PDV gate exit: VIX-RVhat < 0 at t -> all legs 0 for t+1 (off schedule)"),
             (t_ex + 1, "P4", "closed day after exit (gate_flat or re-entry)"),
             (t_re, "P4", "re-entry at full current target at first close with gap >= 0"),
             (t_ref, "P4", "weekly refresh while invested"),
             (first("V1", "gate_exit"), "V1", "V1 exit: gap < -1.08933"),
             (first("V2", "gate_exit"), "V2", "V2 exit: inversion or PDV closed"),
             (first("V4", "gate_exit"), "V4", "V4 exit: VIX - trailing RV21 < 0")]
    rows = []
    R = res["R"]["recon"]
    c_of = {"P4": 0.0, "V1": pcfg.threshold_v1, "V2": 0.0, "V3": 0.0, "V4": 0.0}
    for t, p, ev in picks:
        s = res["sims"][(p, "recon")]
        f = sig["fits"][int(years[t]) - 1]
        X = gm.features(f["theta"], np.array([t]))[0]
        r1 = R[t + 1]
        H = s["W"][t]
        sigkey = "gap_v4" if p == "V4" else "gap"
        if p == "V2":
            gh = bool(sig["gap"][t] >= 0 and m.level["f60"][t] >= m.level["f30"][t])
        else:
            gh = bool(sig[sigkey][t] >= c_of[p])
        rows.append({"decision_date": str(dates[t]), "return_date": str(dates[t + 1]), "portfolio": p, "event": ev,
                     "theta_refit_date": str(dates[f["refit_row"]]), "alpha1": f["theta"][0], "delta1": f["theta"][1],
                     "alpha2": f["theta"][2], "delta2": f["theta"][3], "b0": f["b"][0], "b1": f["b"][1], "b2": f["b"][2],
                     "R1_t": X[1], "Sigma_t": X[2], "RVhat_t": sig["rvhat"][t],
                     "RVhat_by_hand": 100 * (f["b"][0] + f["b"][1] * X[1] + f["b"][2] * X[2]),
                     "VIX_t": m.vix[t], "gap_t": sig["gap"][t], "RVtr21_t": sig["rv_trailing"][t],
                     "gap_V4_t": sig["gap_v4"][t], "f30_t": m.level["f30"][t], "f60_t": m.level["f60"][t],
                     "threshold": c_of[p], "gate_open_t": bool(G[p][t]), "gate_open_by_hand": gh,
                     "action": s["action"][t], "held_f30_before": s["W"][t - 1][1],
                     "target_spy": s["target"][t, 0], "target_f30": s["target"][t, 1],
                     "w_spy": H[0], "w_f30": H[1], "w_f90": H[2],
                     "spy_ret_t1": r1[0], "f30w_ret_used_t1": r1[1], "f90w_ret_used_t1": r1[2],
                     "port_ret_t1_engine": res["series"][(p, "base")]["ret"][t + 1],
                     "port_ret_t1_by_hand": H[0] * r1[0] + H[1] * r1[1] + H[2] * r1[2]})
    sl = pd.DataFrame(rows)
    t = picks[-1][0]
    w = np.arange(t - 21, t + 1)
    hw = pd.DataFrame({"date": dates[w].astype(str), "SPY_close": m.spy[w], "log_ret": sig["log_ret"][w],
                       "in_trailing_window_for": np.where(w > t - 21, f"RVtr21 at {dates[t]}", "prior close only")})
    hw["note"] = f"RVtr21 = 100*sqrt(252/21*sum(log_ret^2 over the 21 flagged rows)) = {sig['rv_trailing'][t]:.8f}"
    return sl, hw


def write_notes(outdir, cfg, pcfg, mt, cp, tc, gd, rl, fa, v4j, ep, ck, sl, files, h0, mode, at):
    key = mt[(mt["variant"].isin(["base", "delay1", "benchmark", "benchmark (partial window)"]) & (mt["cost_bp"] == 0))
             | mt["variant"].str.contains("matched")]
    head = key[["window", "series", "n_days", "ann_return_arith", "ann_return_geom", "ann_vol", "sharpe_rf0",
                "max_drawdown", "mdd_peak", "mdd_trough", "share_days_invested", "turnover_drift_adj_annual"]
               ].rename(columns={"turnover_drift_adj_annual": "turnover_proxy_drift_adj_annual"})
    pub = mt[(mt["variant"] == "published") | (mt["cost_bp"] > 0)][
        ["window", "series", "ann_return_arith", "ann_vol", "sharpe_rf0", "max_drawdown"]]
    cps = cp[~cp["note"].str.startswith(("buy-and-hold", "same dates", "secondary"))][
        ["window", "comparison", "note", "diff_ann_arith", "diff_sharpe", "corr", "tracking_error"]]
    tcs = lab(tc[tc["variant"].isin(["base", "delay1"])][
        ["window", "portfolio", "variant", "turnover_target_annual", "turnover_drift_adj_annual",
         "ratio_drift_adj_to_sample_66.8x", "sharpe_0bp_dadj", "sharpe_5bp_dadj", "sharpe_10bp_dadj"]]
              ).drop(columns="turnover_basis")
    gds = gd[["window", "gate", "signal", "threshold", "n_rows", "share_closed", "n_closed_spells", "single_row_spells",
              "longest_spell_rows", "n_gate_exits_recon", "share_both_closed_with_inversion", "share_this_only_closed",
              "share_inversion_only_closed"]]
    rls = rl[["refit_date", "used_for_year", "n_train", "train_first_feature_date", "train_last_target_end_date",
              "alpha1", "delta1", "alpha2", "delta2", "b0", "b1", "b2", "K1_mean_lag_days", "K2_mean_lag_days",
              "ls_status", "bound_flags"]]
    v4s = v4j[["forecast", "first_forecast_date", "last_forecast_date", "last_target_end_date", "n", "rmse_volpts",
               "bias_mean_forecast_minus_realized", "mae_volpts", "mean_forecast", "mean_realized_RV21"]]
    fas = fa[fa["window"] != "design_common"][["window", "forecast", "n", "rmse_volpts",
                                               "bias_mean_forecast_minus_realized", "mean_forecast", "mean_realized_RV21"]]
    epcols = ["date", "VIX_close", "RVhat_close", "gap_close", "gap_V4_close", "f30_close", "f60_close"] + \
        [f"{p}_{v}_cum_ret" for p, v in [("P0", "base")] + [(p, v) for p in GATED for v in ("base", "delay1")]]
    epc = ep[epcols].rename(columns=lambda c: c.replace("_cum_ret", "_cum"))
    gst = ep[["date"] + [f"gate_open_{p}_at_close" for p in GATED]].rename(columns=lambda c: c.replace("gate_open_", "").replace("_at_close", "_open"))
    att = at[(at["variant"] == "base") & (at["year"] == "window_total")][
        ["window", "portfolio", "contrib_f30", "contrib_spy", "portfolio_sum_daily_ret", "portfolio_compounded_ret"]]
    slv = sl
    txt = f"""# D1c implementation notes (P4 and V1-V4; SPEC "R2 approved (2026-12-13, user)")

Generated by `project/src/strategy/run_d1c.py` ({mode} mode). Do not edit by hand.

**Scope and lock.** P4 = P1 with the walk-forward Guyon-Lekeufack (GL) PDV stress gate in place of the inversion
gate, plus variants V1-V4, on the verified D1b engine (weekly all-leg refresh, daily gate check, immediate exit,
re-entry at full target). Base timing and the one-session delay. P0 and P1 are re-reported on the same rows. Inputs
are truncated at {D1_DATA_END} before anything is computed, and the GL refits are 2009-12-31..2017-12-29 only. No
held-out (2019-01-01..2024-05-31) strategy return, weight, signal or metric exists in this directory (strict scan in
`unit_checks.csv`). The held-out mode is implemented but has **not** been run, and the unlock flag was never passed.

## Rerun command

```
{RUN_CMD}
```

Run from the repository root with the shared course interpreter (scipy {scipy.__version__} is needed for
`least_squares`). It is unattended and takes no arguments. It regenerates every file in `project/results/D1c/` and
exits non-zero if any unit check fails. It also reruns `run_d1.py` and `run_d1b.py` into a temporary directory
outside OneDrive and byte-compares their outputs with `results/D1` and `results/D1b`. It never writes to those.

## Inputs and configuration
- Input: `project/project.data.xlsx`, sheet `project.data`, SHA-256 `{h0}`. Verified before the run and re-hashed
  after it. Columns used: Date, SPY, VIX, f30, f60, f90, f30w_ret, f90w_ret, F1-F9, F1x-F9x (as D1b).
- S1 comparison series: `project/results/S1/sample_returns.csv`, rows up to {D1_DATA_END} only.
- Engine parameters (`config.json` `config`, = D1b): `{json.dumps(cfg.as_dict())}`.
- PDV parameters (`config.json` `pdv_config`): `{json.dumps(pcfg.as_dict())}`.
- Code: `pdv.py` (GL kernels, features, variable-projection fit, walk-forward, trailing RV), `engine.py`
  `simulate_weekly_gated` (D1b mechanics with any daily gate), `pipeline_d1c.py`, `checks_d1c.py`, `run_d1c.py`.
  The D1 and D1b code paths are not changed. Only new functions and modules were added.

## Specification mapping
- **Signal (memo 1-2).** RVhat_t = 100(b0 + b1 R1_t + b2 Sigma_t), with TSPL kernels on 252 lags renormalised so
  that sum K dt = 1, simple returns in the features and the log-return RV21 target in vol points. All seven
  parameters are refitted at the last row of each year: variable projection (OLS b,
  `scipy.optimize.least_squares(method="trf")` on the kernel parameters from the best of the 1,728 grid points,
  default tolerances). Bounds: alpha1 [0.5, 6], alpha2 [1.05, 6], delta [1/252, 0.25]. theta_Y forecasts every
  row of year Y. First RVhat at 2010-01-04.
- **Training cutoff (decision (a)).** A pair (x_t, RV21_t) is used iff its target end t+21 <= refit row - 21
  (t <= i_d - 42), from row 252 (2008-01-03). The boundary pair is included (`refit_log.csv`
  `max_target_end_row` = `cutoff_row_refit_minus_21`).
- **Gates (decision (c), V4).** P4 is closed at close t iff VIX_t - RVhat_t < 0. V1 iff gap < -1.08933. V2 iff
  f60 < f30 or gap < 0. V3 iff VIX - RVhat(theta fitted 2016-12-30) < 0 from 2017-01-03 on. V4 iff
  VIX_t - RVtr21_t < 0, where RVtr21_t = 100 sqrt(252/21 sum_(j=0..20) l_(t-j)^2) (vol points, known at close t).
- **Mechanics.** As D1b P1 with the gate array swapped (`simulate_weekly_gated`). A unit check shows that with
  the gate forced to f60 >= f30 it reproduces D1b P1 bit for bit.

## Interpretations (flagged for the coordinator)
1. **Gates before 2010-01-04.** The PDV gates (P4, V1, V3, V4) are treated as open before the first RVhat, so
   positions equal P0's there (memo 5.1). V4's trailing RV exists from 2007-02, but V4 is gated from 2010-01-04
   only, so that it differs from P4 only in the RVhat replacement ("same basis"). V2 is the inversion gate alone
   before 2010-01-04. Pre-2010 rows matter only for positions carried into the window.
2. **Return rows vs signal rows.** The design-common window holds return rows 2010-01-05..2016-12-30, so base
   decisions run 2010-01-04..2016-12-29. Under the delay timing, the first design return row (2010-01-05) is earned
   by the 2009-12-31 decision, made before RVhat existed. Gate diagnostics use signal (decision) rows
   2010-01-04..2016-12-30 (memo 3.1 convention) and 2017-01-03..2018-12-31.
3. **V3 in the design window** is identical to P4 by construction (same theta through 2016, unit check). Only the
   validation rows (theta_2017 vs theta_2018 in 2018) separate them.
4. **V1 threshold** is the constant -1.08933 from SPEC (c). The recomputed design p10 matches it to 5 dp (unit check).
5. **Forecast accuracy.** `v4_justification.csv` is design-only (forecast dates 2010-01-04..2016-11-30, decision (b),
   every target end <= 2016-12-30), as instructed. `forecast_accuracy.csv` also reports validation-window
   accuracy (targets ending <= 2018-12-31), as the descriptive pipeline output named in memo 5.3 item 4. These are
   signal statistics only. They involve no return, they change nothing, and they were not used for any choice.
6. **Published-data sensitivity (DT4)** is reported for every portfolio. The gate signals use SPY/VIX/f30/f60 only,
   so they are identical across the data variants.
7. **Matched volatility.** P0 is scaled by a constant to P4's realized volatility in each window, separately for base
   and delay timing. This is an ex-post diagnostic and is labelled as one.
8. **Turnover and costs.** Every figure is a **{TURNOVER_LABEL}**. Costs are charged on drift-adjusted turnover, as
   in D1/D1b.
9. **No refit at the final truncated row.** The walk-forward refits only at year-ends that have a following row in
   the sample, so 2018-12-31 (theta_2019) is not fitted in this mode (dispatch note).
10. **D1/D1b interpretations remain in force** (weekly schedule, expiry skip, precedence, NAV-fraction holds).

## Unit checks

{_md(ck, "")}

## Refit log (walk-forward GL fits)

{_md(rls, ".5f")}

Full log, with SSE, grid start, optimizer message and cutoff rows: `refit_log.csv`.

## V4 justification (design-window forecast accuracy against realized RV21, vol points; no return statistic)

{_md(v4s, ".5f")}

Validation-window forecast accuracy (descriptive, memo 5.3 item 4):

{_md(fas, ".5f")}

## Gate diagnostics (signal rows)

{_md(gds, ".5f")}

Signal distribution percentiles: `gate_diagnostics.csv`. The daily series (RVhat, gap, V3, V4, every gate state, and
the ex-post RV21 target labelled as not used in decisions) are in `signals.csv`.

## Headline metrics (zero cost, reconstructed data)

{_md(head)}

Published-data and net-of-cost rows (net = {TURNOVER_LABEL}):

{_md(pub)}

Full table: `metrics.csv`.

## E3 comparisons

{_md(cps)}

Comparisons against SPY, the S1 sample and P1 (secondary) are in `comparisons.csv`.

## E4 turnover and costs: {TURNOVER_LABEL}

{_md(tcs)}

## Per-leg attribution (base, window totals)

{_md(att)}

By calendar year, with delay: `leg_attribution_annual.csv`.

## Feb-2018 episode (return rows {EPISODES['d1c'][1]}..{EPISODES['d1c'][2]}): signals at close and cumulative returns

{_md(epc, ".5f")}

Gate state at each close (True = open):

{_md(gst, "")}

Weights, actions, decision dates and daily returns: `feb2018_episode.csv`.

## Hand-checkable slice (reconstructed data, base timing)

Check `RVhat_by_hand = 100*(b0 + b1*R1_t + b2*Sigma_t)`, `gate_open_by_hand = (gap_t >= threshold)` (V4: gap_V4_t;
V2: also f60_t >= f30_t), and `port_ret_t1_by_hand = w . r_(t+1)`. `hand_check_rv_window.csv` lists the 21 SPY log
returns behind RVtr21 on the V4 exit date.

{_md(slv, ".6f")}

## Output files
{chr(10).join(f"- `{f}`" for f in files)}

`daily_returns_weights_<window>.csv` is long format (portfolio x variant). `date` is the return row, and
`decision_date` is the close at which the held weights were set. The gate state there is the one at the decision.
"""
    (outdir / "NOTES.md").write_text(txt)


if __name__ == "__main__":
    sys.exit(main())

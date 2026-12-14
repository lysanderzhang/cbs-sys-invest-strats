"""D1 entry script: frozen portfolios P0, P1, P2 on the design and validation windows.

Run from the repository root (unattended, ~1 minute):

    $HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1.py

Writes every output to project/results/D1/. Inputs are truncated at 2018-12-31 BEFORE any
computation, so no held-out (2019-01-01..2024-05-31) strategy number is computed.

The held-out run (D2 only, once, after D1 is verified) is behind two explicit flags and must
write elsewhere:

    ... run_d1.py --window heldout --unlock-heldout --outdir <dir outside results/D1>

Without --unlock-heldout the script refuses (exit code 2) before reading any data.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # no __pycache__ inside OneDrive

import argparse  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # project/src

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy import checks  # noqa: E402
from strategy.config import (ANN, COMMON_S1, D1_DATA_END, D1_OUT, EXPECTED_SHA256, FULL_DATA_END,  # noqa: E402
                             INPUT, PORTFOLIOS, PROJECT, S1_RETURNS, SHEET, WINDOWS_D1, WINDOWS_HELDOUT,
                             Config)
from strategy.data import load_raw, sha256, trading_days_to_f1, truncate  # noqa: E402
from strategy.engine import turnover  # noqa: E402
from strategy.metrics import compare, stats  # noqa: E402
from strategy.pipeline import VARIANTS, run  # noqa: E402

RUN_CMD = "$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1.py"
REFUSAL = ("REFUSED: the held-out window is locked (SPEC E1). It runs once in D2, after D1 is verified, "
           "with --window heldout --unlock-heldout --outdir <dir outside results/D1>. Nothing was read or written.")


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--window", choices=["d1", "heldout"], default="d1",
                    help="d1 = design + validation (default); heldout = locked D2 run")
    ap.add_argument("--unlock-heldout", action="store_true", help="required for --window heldout")
    ap.add_argument("--outdir", default=None, help="output directory (heldout: required, not results/D1)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse(argv)
    if args.window == "heldout":
        if not args.unlock_heldout:
            print(REFUSAL, file=sys.stderr)
            return 2
        if args.outdir is None or Path(args.outdir).resolve() == D1_OUT.resolve():
            print("REFUSED: held-out output must go to an explicit --outdir outside results/D1.", file=sys.stderr)
            return 2
        return execute(FULL_DATA_END, WINDOWS_HELDOUT, Path(args.outdir).resolve(), mode="heldout")
    outdir = Path(args.outdir).resolve() if args.outdir else D1_OUT
    return execute(D1_DATA_END, WINDOWS_D1, outdir, mode="d1")


# ----------------------------------------------------------------------------------------------

def _f(x, nd=5):
    return f"{x:.{nd}f}" if isinstance(x, (float, np.floating)) and np.isfinite(x) else str(x)


def _md(df: pd.DataFrame, fmt=".5f") -> str:
    try:
        return df.to_markdown(index=False, floatfmt=fmt)
    except ImportError:
        return "```\n" + df.to_string(index=False) + "\n```"


def load_s1(end: str, dates: np.ndarray) -> dict:
    s1 = pd.read_csv(S1_RETURNS, parse_dates=["date"])
    s1 = s1[s1["date"] <= pd.Timestamp(end)].reset_index(drop=True)  # never keep rows beyond the run end
    H = np.column_stack([s1["w_spy"], s1["w_f30"], np.zeros(len(s1))])
    R = np.column_stack([s1["spy_ret"], s1["f30w_ret"].fillna(0.0), np.zeros(len(s1))])
    rp = s1["port_ret"].values
    tt, td = turnover(H, R, rp)
    pos = pd.Series(np.arange(len(dates)), index=pd.DatetimeIndex(dates))
    idx = pos.reindex(s1["date"]).values
    assert not np.isnan(idx).any(), "S1 dates not on the workbook calendar"
    out = {k: np.full(len(dates), np.nan) for k in ("ret", "to_tgt", "to_dad", "held")}
    idx = idx.astype(int)
    out["ret"][idx], out["to_tgt"][idx], out["to_dad"][idx] = rp, tt, td
    out["held"][idx] = s1["held"].astype(float).values
    return out


def execute(end: str, windows: dict, outdir: Path, mode: str) -> int:
    t0 = time.time()
    cfg = Config()
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"run_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
           f"mode: {mode}; data truncated at {end} before computation",
           f"python: {sys.executable} ({platform.python_version()}); numpy {np.__version__}; pandas {pd.__version__}",
           f"command: {RUN_CMD}" + ("" if mode == "d1" else " --window heldout --unlock-heldout --outdir ..."),
           f"input: {INPUT.relative_to(PROJECT.parent)} sheet {SHEET}"]
    h0 = sha256(INPUT)
    log.append(f"input_sha256: {h0} (expected {EXPECTED_SHA256}: {'MATCH' if h0 == EXPECTED_SHA256 else 'MISMATCH'})")
    if h0 != EXPECTED_SHA256:
        print("\n".join(log), file=sys.stderr)
        return 3
    log.append(f"config: {json.dumps(cfg.as_dict())}")

    raw_full = load_raw(INPUT, SHEET)
    tdte = trading_days_to_f1(raw_full["Date"].values, raw_full["F1x"].values)  # dates only
    raw = truncate(raw_full, end)
    del raw_full
    assert raw["Date"].max() <= pd.Timestamp(end)
    log.append(f"rows used: {len(raw)} ({raw['Date'].iloc[0].date()}..{raw['Date'].iloc[-1].date()})")

    res = run(raw, tdte, cfg)
    m = res["m"]
    dates = m.dates
    n = m.n
    first_dec = cfg.warmup_returns
    first_ret = first_dec + 1
    log.append(f"warm-up: first decision row {first_dec} ({dates[first_dec]}), first return row {first_ret} "
               f"({dates[first_ret]}); delay variant first return {dates[first_ret + 1]}")
    for d in res["treat_diag"]:
        log.append(f"data treatment {d['leg']}: " + json.dumps(d))

    s1 = load_s1(end, dates)
    spy = np.nan_to_num(m.spy_ret, nan=0.0)

    def widx(lo, hi):
        sel = (dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)) & (np.arange(n) >= first_ret)
        return np.where(sel)[0]

    all_windows = dict(windows)
    if mode == "d1":
        all_windows[COMMON_S1[0]] = COMMON_S1[1]

    metrics, comps, tc_rows, warm, diag_rows = [], [], [], [], []
    for wname, (lo, hi) in all_windows.items():
        idx = widx(lo, hi)
        if len(idx) == 0:
            continue
        d_w = dates[idx]
        start_label = f"{dates[idx[0] - 1]} (start)"
        warm.append({"window": wname, "spec_range": f"{lo}..{hi}", "first_return_date": str(d_w[0]),
                     "last_return_date": str(d_w[-1]), "n_return_days": len(idx),
                     "warm_up": (f"decisions start {dates[first_dec]} after 126 return days "
                                 f"({dates[1]}..{dates[first_dec]}); rows before {dates[first_ret]} have no position"
                                 if idx[0] == first_ret else
                                 "none inside window: trailing estimators use pre-window data; positions/band state carried in")})
        ser = res["series"]
        for p in PORTFOLIOS:
            for v in VARIANTS:
                s = ser[(p, v)]
                metrics.append(stats(f"{p} {v}", s["ret"][idx], d_w, start_label, spy[idx], s["H"][idx, 1] != 0,
                                     s["to_tgt"][idx], s["to_dad"][idx], window=wname, portfolio=p, variant=v, cost_bp=0.0))
            s = ser[(p, "base")]
            for bp in cfg.costs_bp[1:]:
                r_net = s["ret"][idx] - bp / 1e4 * s["to_dad"][idx]
                metrics.append(stats(f"{p} base net {bp:g}bp", r_net, d_w, start_label, spy[idx], s["H"][idx, 1] != 0,
                                     s["to_tgt"][idx], s["to_dad"][idx], window=wname, portfolio=p, variant="base", cost_bp=bp))
        p0, p1, p2 = (ser[(p, "base")] for p in PORTFOLIOS)
        c = p1["ret"][idx].std(ddof=1) / p0["ret"][idx].std(ddof=1)
        mv = c * p0["ret"][idx]
        metrics.append(stats("P0 matched-vol to P1 (ex-post diagnostic)", mv, d_w, start_label, spy[idx],
                             p0["H"][idx, 1] != 0, c * p0["to_tgt"][idx], c * p0["to_dad"][idx], window=wname,
                             portfolio="P0", variant=f"matched_vol x{c:.5f}", cost_bp=0.0))
        metrics.append(stats("SPY buy-and-hold", spy[idx], d_w, start_label, spy[idx], np.ones(len(idx), bool),
                             window=wname, portfolio="SPY", variant="benchmark", cost_bp=0.0))
        has_s1 = np.isfinite(s1["ret"][idx])
        if has_s1.any():
            j = idx[has_s1]
            metrics.append(stats("S1 sample (flat days = 0)", s1["ret"][j], dates[j], f"{dates[j[0] - 1]} (start)",
                                 spy[j], s1["held"][j] > 0, s1["to_tgt"][j], s1["to_dad"][j], window=wname,
                                 portfolio="S1", variant="benchmark" + ("" if has_s1.all() else " (partial window)"),
                                 cost_bp=0.0))
        # E3 comparisons
        comps.append(compare("P1 base", p1["ret"][idx], "P0 base", p0["ret"][idx], wname, "base sizing"))
        comps.append(compare("P1 base", p1["ret"][idx], f"P0 matched-vol (x{c:.5f})", mv, wname,
                             "EX-POST DIAGNOSTIC: P0 scaled by a constant to P1's realized vol in this window"))
        comps.append(compare("P2 base", p2["ret"][idx], "P0 base", p0["ret"][idx], wname, "base sizing"))
        for p in PORTFOLIOS:
            b = ser[(p, "base")]["ret"][idx]
            comps.append(compare(f"{p} base", b, "SPY", spy[idx], wname, "buy-and-hold"))
            comps.append(compare(f"{p} delay1", ser[(p, "delay1")]["ret"][idx], f"{p} base", b, wname, "T4 one-session delay"))
            comps.append(compare(f"{p} published", ser[(p, "published")]["ret"][idx], f"{p} base", b, wname,
                                 "DT4 sensitivity: published f30w_ret/f90w_ret throughout"))
            if has_s1.all():
                comps.append(compare(f"{p} base", b, "S1 sample", s1["ret"][idx], wname, "same dates"))
        # E4 turnover and costs
        s1_tt = np.nanmean(s1["to_tgt"][idx]) * ANN if has_s1.all() else np.nan
        s1_td = np.nanmean(s1["to_dad"][idx]) * ANN if has_s1.all() else np.nan
        for p in PORTFOLIOS:
            for v in ("base", "delay1", "published"):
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

        # band / cap diagnostics on the decisions whose t+1 return lies in the window
        dec = idx - 1
        for p in PORTFOLIOS:
            s = res["sims"][(p, "recon")]
            act = s["action"][dec]
            inv = s["W"][dec, 1] != 0
            kk, sc = s["k"][dec], s["cap_scale"][dec]
            f30b = np.isclose(kk * sc, cfg.cap_f30) & (sc < 1)
            reset = np.isin(act, ["entry", "reentry", "resize"])
            spells, cur = [], 0
            for a in act:
                cur = cur + 1 if a == "band_hold" else 0
                spells.append(cur)
            all_reset = np.where(np.isin(s["action"], ["entry", "reentry", "resize"]) & (np.arange(n) <= dec[-1]))[0]
            dev = np.abs(s["W"][dec] - s["target"][dec])[inv]
            diag_rows.append({
                "window": wname, "portfolio": p, "decision_days": len(dec),
                "share_band_hold": float(np.mean(act == "band_hold")), "n_resets_entry_reentry_resize": int(reset.sum()),
                "share_f30_cap_binding": float(np.mean(f30b)),
                "share_gross_cap_binding": float(np.mean((sc < 1) & ~f30b)),
                "longest_band_hold_spell_days": int(max(spells)),
                "last_reset_decision_date_up_to_window_end": str(dates[all_reset[-1]]) if len(all_reset) else "",
                "mean_abs_held_minus_target_spy": float(dev[:, 0].mean()) if len(dev) else np.nan,
                "max_abs_held_minus_target_spy": float(dev[:, 0].max()) if len(dev) else np.nan,
                "mean_abs_held_minus_target_f90": float(dev[:, 2].mean()) if len(dev) else np.nan,
                "mean_beta_t": float(np.nanmean(s["beta"][dec])),
                "mean_held_implied_beta": float(np.mean(s["W"][dec, 0][inv] / s["W"][dec, 1][inv])) if inv.any() else np.nan})

        # daily outputs per reported window (not for the common sub-window)
        if wname in windows:
            write_daily(outdir, wname, idx, res, cfg)

    mt = pd.DataFrame(metrics)
    mt.to_csv(outdir / "metrics.csv", index=False, float_format="%.8f")
    pd.DataFrame(comps).to_csv(outdir / "comparisons.csv", index=False, float_format="%.8f")
    tc = pd.DataFrame(tc_rows)
    tc.to_csv(outdir / "turnover_costs.csv", index=False, float_format="%.8f")
    wu = pd.DataFrame(warm)
    wu.to_csv(outdir / "windows_warmup.csv", index=False)
    bd = pd.DataFrame(diag_rows)
    bd.to_csv(outdir / "band_cap_diagnostics.csv", index=False, float_format="%.8f")

    # annual returns (calendar years inside the run)
    yrs = pd.DatetimeIndex(dates).year
    rows_ = np.arange(n) >= first_ret
    ann = {}
    for p in PORTFOLIOS:
        for v in VARIANTS:
            ann[f"{p} {v}"] = res["series"][(p, v)]["ret"]
    ann["SPY"] = spy
    ann["S1 sample"] = s1["ret"]
    ar = pd.DataFrame(ann)[rows_].groupby(yrs[rows_]).apply(lambda g: (1 + g).prod(min_count=1) - 1)
    ar.index.name = "year"
    ar.to_csv(outdir / "annual_returns.csv", float_format="%.8f")

    # data treatment
    tl = res["treat_log"]
    tl.to_csv(outdir / "data_treatment_log.csv", index=False, float_format="%.10f")
    tdiag = pd.DataFrame(res["treat_diag"])
    tdiag.to_csv(outdir / "data_treatment_summary.csv", index=False, float_format="%.10g")

    # hand-check slice
    sl, hw = hand_slice(res, cfg, widx(*windows[list(windows)[0]]))
    sl.to_csv(outdir / "hand_check_slice.csv", index=False, float_format="%.10f")
    hw.to_csv(outdir / "hand_check_window.csv", index=False, float_format="%.10f")

    # unit checks
    ck = []
    if mode == "d1":
        dec_in = [int(x) for x in sl["_row"].unique()]
        look_rows = sorted(set([first_dec + 5, dec_in[0], dec_in[1], int(np.searchsorted(dates, np.datetime64("2016-12-30"))),
                                n - 40]))
        ck += checks.lookahead(raw, tdte, cfg, res, look_rows)
        ck += checks.caps_and_identities(res, cfg)
        ck += checks.gate_and_band(res, cfg)
        ck += checks.estimates_independent(res, cfg, dec_in)
        ck += checks.pnl_independent(res)
        ck += checks.data_identities(res)
        before = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        rc = [main(["--window", "heldout"]),
              main(["--window", "heldout", "--unlock-heldout"]),
              main(["--window", "heldout", "--unlock-heldout", "--outdir", str(D1_OUT)])]
        after = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        ck.append(("held-out lock: refuses without --unlock-heldout, and refuses results/D1 or missing --outdir",
                   rc == [2, 2, 2] and before == after,
                   f"exit codes {rc} (2 = refused); output dir unchanged: {before == after}"))
        ck.append(("D1 inputs truncated before computation", str(dates[-1]) <= D1_DATA_END,
                   f"last input row used {dates[-1]}; all returns/weights computed only on these rows"))
    h1 = sha256(INPUT)
    ck.append(("input workbook unchanged by the run", h1 == h0 == EXPECTED_SHA256, f"sha256 after run {h1}"))
    ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
    ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    if mode == "d1":
        nh = checks.no_heldout_dates(outdir)
        ck.append(nh)
        ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
        ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    n_fail = int((~ckdf["passed"].astype(bool)).sum())
    log.append(f"unit checks: {len(ckdf) - n_fail}/{len(ckdf)} passed")
    for _, r in ckdf.iterrows():
        log.append(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['check']}: {r['detail']}")
    log.append(f"runtime_seconds: {time.time() - t0:.1f}")
    files = sorted(p.name for p in outdir.iterdir() if p.is_file()) + ["NOTES.md", "run_log.txt", "config.json"]
    files = sorted(set(files))
    log.append("outputs: " + ", ".join(files))
    (outdir / "config.json").write_text(json.dumps({"config": cfg.as_dict(), "windows": all_windows,
                                                    "data_end": end, "input": str(INPUT.relative_to(PROJECT.parent)),
                                                    "sheet": SHEET, "input_sha256": h0, "command": RUN_CMD}, indent=2))
    (outdir / "run_log.txt").write_text("\n".join(log) + "\n")
    write_notes(outdir, log, cfg, mt, pd.DataFrame(comps), tc, wu, tdiag, tl, ckdf, sl, files, h0, mode, bd)
    print("\n".join(log))
    return 0 if n_fail == 0 else 1


def write_daily(outdir: Path, wname: str, idx: np.ndarray, res: dict, cfg: Config):
    m = res["m"]
    dates = m.dates
    rows = []
    for p in PORTFOLIOS:
        for v, (dv, lag) in VARIANTS.items():
            s = res["series"][(p, v)]
            act = res["sims"][(p, dv)]["action"]
            df = pd.DataFrame({"date": dates[idx].astype(str), "decision_date": dates[idx - lag].astype(str),
                               "portfolio": p, "variant": v, "data": dv,
                               "w_spy": s["H"][idx, 0], "w_f30": s["H"][idx, 1], "w_f90": s["H"][idx, 2],
                               "ret": s["ret"][idx], "turnover_target": s["to_tgt"][idx],
                               "turnover_drift_adj": s["to_dad"][idx], "decision_action": act[idx - lag]})
            for bp in cfg.costs_bp[1:]:
                df[f"ret_net_{bp:g}bp"] = df["ret"] - bp / 1e4 * df["turnover_drift_adj"]
            rows.append(df)
    pd.concat(rows).to_csv(outdir / f"daily_returns_weights_{wname}.csv", index=False, float_format="%.10f")
    # decisions dated inside the window (close t)
    dec = (dates >= dates[idx[0]]) & (dates <= dates[idx[-1]])
    dec_idx = np.where(dec)[0]
    if wname == "design":
        dec_idx = np.r_[np.arange(res["sims"][("P0", "recon")]["first_decision"], dec_idx[0]), dec_idx]
    out = []
    for (p, dv), s in res["sims"].items():
        out.append(pd.DataFrame({
            "decision_date": dates[dec_idx].astype(str), "portfolio": p, "data": dv,
            "f30": m.level["f30"][dec_idx], "f60": m.level["f60"][dec_idx], "gate_open": s["gate_open"][dec_idx],
            "beta": s["beta"][dec_idx], "h": s["h"][dec_idx], "sigma": s["sigma"][dec_idx], "k": s["k"][dec_idx],
            "cap_scale": s["cap_scale"][dec_idx], "target_spy": s["target"][dec_idx, 0],
            "target_f30": s["target"][dec_idx, 1], "target_f90": s["target"][dec_idx, 2],
            "w_spy": s["W"][dec_idx, 0], "w_f30": s["W"][dec_idx, 1], "w_f90": s["W"][dec_idx, 2],
            "action": s["action"][dec_idx]}))
    pd.concat(out).to_csv(outdir / f"decisions_{wname}.csv", index=False, float_format="%.10f")
    R = res["R"]
    pd.DataFrame({"date": dates[idx].astype(str), "spy_ret": m.spy_ret[idx],
                  "f30w_ret_published": m.pub["f30"][idx], "f30w_ret_base": R["recon"][idx, 1],
                  "f90w_ret_published": m.pub["f90"][idx], "f90w_ret_base": R["recon"][idx, 2],
                  "f30": m.level["f30"][idx], "f60": m.level["f60"][idx], "f90": m.level["f90"][idx]}
                 ).to_csv(outdir / f"inputs_{wname}.csv", index=False, float_format="%.10f")


def hand_slice(res: dict, cfg: Config, idx: np.ndarray):
    m = res["m"]
    dates = m.dates
    lo, hi = idx[0] - 1, idx[-1] - 1  # decision rows whose t+1 return is inside the window
    S = {p: res["sims"][(p, "recon")] for p in PORTFOLIOS}

    def first(p, act, after=lo):
        c = np.where((S[p]["action"] == act) & (np.arange(m.n) > after) & (np.arange(m.n) <= hi))[0]
        return int(c[0])

    t_exit = first("P1", "gate_exit")
    t_re = first("P1", "reentry", t_exit)
    t_hold = first("P0", "band_hold", t_re)
    t_res = first("P0", "resize", t_hold)
    recon_rows = res["treat_log"]
    rr = recon_rows[recon_rows["action"].str.startswith("reconstructed")]
    rec_j = [int(np.where(dates == np.datetime64(d))[0][0]) for d in rr["date"]]
    rec_j = [j for j in rec_j if lo < j - 1 <= hi and S["P0"]["W"][j - 1][1] != 0]
    picks = [(t_exit, "P1", "gate exit (f60<f30 at t; flat for t+1)"),
             (t_re, "P1", "re-entry at full target (band bypassed)"),
             (t_hold, "P0", "band-held day (|target-held| <= 10% |held|)"),
             (t_hold, "P2", "same date, spread portfolio"),
             (t_res, "P0", "resize day (> 10%)")]
    if rec_j:
        leg = rr.iloc[[i for i, d in enumerate(rr["date"]) if int(np.where(dates == np.datetime64(d))[0][0]) == rec_j[0]][0]]["leg"]
        picks.append((rec_j[0] - 1, "P0" if leg == "f30w_ret" else "P2", f"t+1 earns a reconstructed {leg}"))
    rows = []
    R = res["R"]["recon"]
    for t, p, ev in picks:
        s = S[p]
        prev = s["W"][t - 1]
        H = s["W"][t]
        r1 = R[t + 1]
        rows.append({"_row": t, "decision_date": str(dates[t]), "return_date": str(dates[t + 1]), "portfolio": p,
                     "event": ev, "f30_t": m.level["f30"][t], "f60_t": m.level["f60"][t], "gate_open_t": bool(s["gate_open"][t]),
                     "beta_t": s["beta"][t], "h_t": s["h"][t], "sigma_t": s["sigma"][t], "k_t": s["k"][t],
                     "cap_scale_t": s["cap_scale"][t], "target_spy": s["target"][t, 0], "target_f30": s["target"][t, 1],
                     "target_f90": s["target"][t, 2], "held_f30_before": prev[1],
                     "band_ratio": abs(s["target"][t, 1] - prev[1]) / abs(prev[1]) if prev[1] != 0 else np.nan,
                     "action": s["action"][t], "w_spy": H[0], "w_f30": H[1], "w_f90": H[2],
                     "spy_ret_t1": r1[0], "f30w_ret_published_t1": m.pub["f30"][t + 1], "f30w_ret_used_t1": r1[1],
                     "f90w_ret_published_t1": m.pub["f90"][t + 1], "f90w_ret_used_t1": r1[2],
                     "port_ret_t1_engine": res["series"][(p, "base")]["ret"][t + 1],
                     "port_ret_t1_by_hand": H[0] * r1[0] + H[1] * r1[1] + H[2] * r1[2]})
    sl = pd.DataFrame(rows)
    t = t_hold
    W = slice(t - cfg.beta_window + 1, t + 1)
    hw = pd.DataFrame({"date": dates[W].astype(str), "spy_ret": R[W, 0], "f30w_ret_used": R[W, 1],
                       "f90w_ret_used": R[W, 2],
                       "in_63d_vol_window": np.arange(cfg.beta_window) >= cfg.beta_window - cfg.vol_window})
    hw.attrs["decision_date"] = str(dates[t])
    return sl, hw


def write_notes(outdir, log, cfg, mt, cp, tc, wu, tdiag, tl, ck, sl, files, h0, mode, bd):
    key = mt[(mt["variant"].isin(["base", "benchmark", "benchmark (partial window)"]) & (mt["cost_bp"] == 0))
             | mt["variant"].str.startswith("matched")]
    head = key[["window", "series", "start", "n_days", "ann_return_arith", "ann_return_geom", "ann_vol", "sharpe_rf0",
                "max_drawdown", "mdd_peak", "mdd_trough", "share_days_invested", "turnover_drift_adj_annual", "beta_spy"]]
    var = mt[mt["variant"].isin(["delay1", "published"]) | (mt["cost_bp"] > 0)][
        ["window", "series", "ann_return_arith", "ann_vol", "sharpe_rf0", "max_drawdown"]]
    cps = cp[["window", "comparison", "note", "diff_ann_arith", "diff_sharpe", "corr", "tracking_error"]]
    tcs = tc[tc["variant"] == "base"][["window", "portfolio", "turnover_target_annual", "turnover_drift_adj_annual",
                                       "ratio_drift_adj_to_sample_66.8x", "S1_turnover_drift_adj_same_window",
                                       "sharpe_0bp_dadj", "sharpe_5bp_dadj", "sharpe_10bp_dadj"]]
    tcount = tl.groupby(["leg", "flag_reason", "action"]).size().reset_index(name="days")
    slv = sl.drop(columns=["_row"])
    txt = f"""# D1 strategy implementation notes (P0, P1, P2)

Generated by `project/src/strategy/run_d1.py` ({mode} mode). Do not edit by hand.

## Rerun command

```
{RUN_CMD}
```

Run from the repository root with the shared course interpreter. It is unattended and needs no arguments. All files
in `project/results/D1/` are regenerated, and the script exits non-zero if any unit check fails.

**Held-out lock.** Before computing anything, the inputs are truncated at {D1_DATA_END}, so no held-out strategy
return or metric is computed or saved. Running `--window heldout` without `--unlock-heldout` is refused with exit
code 2 before any data are read. When unlocked, the run must also be given `--outdir` outside `results/D1`. The
refusal is demonstrated in `unit_checks.csv`. That run is reserved for D2 and has not been executed.

## Inputs and configuration
- Input: `project/project.data.xlsx`, sheet `project.data`, SHA-256 `{h0}`. It is verified before the run and
  re-hashed after it. The workbook is not modified.
- S1 comparison series: `project/results/S1/sample_returns.csv` (verified S1), read for rows up to {D1_DATA_END} only.
- Frozen parameters (`config.json`): `{json.dumps(cfg.as_dict())}`.
- Code: `project/src/strategy/` contains `config.py`, `data.py`, `engine.py`, `pipeline.py`, `metrics.py`, `checks.py` and `run_d1.py`.

## Specification mapping
- **A1.** Unit return: `-f30w_ret` (P0/P1) or `-f30w_ret + h_t f90w_ret` (P2). `beta_t` is the OLS slope (with
  intercept) of the unit return on `SPY_ret` over rows t-125..t. `h_t` = Cov(f30w_ret, f90w_ret)/Var(f90w_ret) over
  the same rows. Target weights are `w_f30 = -k`, `w_f90 = +h k`, `w_SPY = -beta k`, where k is the scalar
  futures-unit weight.
- **A2.** `sigma_t` = sd(ddof=1) x sqrt(252) of `unit_s - beta_t SPY_ret_s` over s = t-62..t, using the current
  beta_t and h_t. `k_t = 0.10 / sigma_t`.
- **A3.** `scale = min(1, 0.25/k, 2/(k (1+|beta|+|h|)))` multiplies all legs.
- **A4.** The first decision is at row 126, after 126 return rows (rows 1..126), so the first return is at row 127.
- **T1/T4.** `W[t]` uses rows <= t. The base case earns row t+1 and the delay variant earns row t+2. The delay
  variant uses the same decisions shifted one more row.
- **T2.** P1 is flat (all legs 0) for t+1 whenever `f60_t < f30_t`. At the first open close it re-enters at full
  target. Gate transitions never pass through the band.
- **T3.** While invested (and for P1 only while the gate stays open), all legs are reset to target only when
  `|target_f30 - held_f30| > 0.10 |held_f30|`. Otherwise every leg is kept.
- **DT2-DT4.** See "Data treatment" below. Base = reconstructed. Sensitivity `published` = published values
  (NA->0) for both estimation and P&L.

## Interpretations (most literal reading; flagged for the coordinator)
1. **DT2 "basket moved but published value did not".** This is read as a published return of exactly 0 while a
   prior-day basket contract changed price. It is therefore a subset of the exact zeros, so the flagged set is
   {{NA}} plus {{exact 0}}. The per-row reason records which zeros had a moving basket.
2. **Spot-VIX node (DT3)** means spot VIX has *positive* prior-day interpolation weight. When the front contract
   is exactly 30 calendar days out, VIX is a bracketing node with weight 0, so the basket is 100% that contract and
   is treated like any other contract basket. In the full workbook, 400 rows have VIX weight > 0 (the R1 memo
   counted 402, with 2 rows on the boundary).
3. **"Priced on both days".** The positive-weight contracts are matched by expiry date on t+1 and must have
   non-missing prices. "Moved" means at least one of those prices differs between t and t+1.
4. **Band "held weight".** This is the weight vector set at the previous decision, kept as constant NAV
   fractions. Price drift is not used in the band test, but it is measured in drift-adjusted turnover. The test
   uses the f30 leg only. On a band-held day every leg is kept, including the stale beta and h hedge.
5. **Windows.** One continuous simulation runs from 2007-01-03 to {D1_DATA_END}. Each window reports rows whose
   *return date* falls inside it. Validation inherits estimators and band state from earlier data (allowed by E1).
   The design window starts at the first return after warm-up. The delay variant is flat on that first day.
6. **Trading days to F1 expiry** (for the F1-drop rule) come from the workbook's date column over the full
   calendar. That column holds dates only, with no prices. The R1 identity is re-verified on every D1 row.
7. **Costs (E4)** are charged on drift-adjusted turnover (the trade actually needed at close t), deducted from
   the return of the row the new weights first earn. Net figures based on target turnover are also given in
   `turnover_costs.csv`. Turnover includes the entry from flat.
8. **Matched-volatility P0** uses a constant `c = vol(P1 base)/vol(P0 base)` within each window. It is an ex-post
   diagnostic and is labelled as one.
9. **S1 comparisons** are run on `design_common_S1` ({COMMON_S1[1][0]}..2016-12-30, because S1 starts on
   2008-01-04) and on validation. The full design window also has an S1 row marked "partial window".

## Material observations for the coordinator (no parameter changed)
1. **The no-trade band, combined with the f30 cap, freezes the hedge legs.** The f30 cap (|w_f30| <= 0.25) binds
   on most decision days because k = 0.10/sigma is usually above 0.25. The target f30 weight therefore sits at
   -0.25 and, under the literal T3 rule (test on the f30 leg; otherwise keep *all* held weights), the band
   almost never triggers. The SPY hedge and P2's f90 leg then stay at the ratios set at the last reset.
   For P2 that is the 2007 entry, which is never reset in D1. The result is a large unintended residual SPY
   exposure (see `beta_spy` in the metrics). Treating hedge legs separately from the f30 band would need a dated
   SPEC amendment. D1 implements the literal rule.

{_md(bd[["window", "portfolio", "share_band_hold", "n_resets_entry_reentry_resize", "share_f30_cap_binding",
         "share_gross_cap_binding", "longest_band_hold_spell_days", "last_reset_decision_date_up_to_window_end",
         "mean_abs_held_minus_target_spy", "max_abs_held_minus_target_spy", "mean_abs_held_minus_target_f90",
         "mean_beta_t", "mean_held_implied_beta"]], ".5f")}

2. **The DT3 reconstruction changes nothing in the D1 sample.** Of the flagged exact zeros, only two have a
   prior-day basket that moved and supports reconstruction (f30w_ret on 2009-07-17 and 2017-03-07). On both
   days the two basket contracts moved by exactly offsetting weighted amounts, so the reconstruction is also
   0 and the published zero is genuine. Every other flagged day is a stale basket, or has a spot-VIX node with
   a stale front contract, and the published value is kept. The base and `published` sensitivity series are
   therefore identical in design and validation.
3. **The vol target rarely sets the size.** Because the f30 cap binds, k_t mostly determines only the
   *unscaled* target. Realized volatility of P0 is above the 10% target, and P2's is below it.

## Windows and warm-up

{_md(wu, "")}

## Data treatment (DT2-DT4)

{_md(tdiag[["leg", "flagged", "flag_na", "flag_zero", "zero_basket_moved", "reconstructed", "kept", "vixnode_days",
            "identity_rows_checked", "identity_share_within_1e-6", "vixnode_share_within_1e-6"]], ".5f")}

Counts per reason and action (full row-level log in `data_treatment_log.csv`, which gives the published value,
the reconstruction, both values used and the prior-day basket):

{_md(tcount, "")}

## Unit checks

{_md(ck, "")}

## Headline metrics (zero cost, base timing, reconstructed data)

{_md(head)}

Delay, published-data and net-of-cost variants:

{_md(var)}

Full table: `metrics.csv` (all E2 fields, including MDD recovery date, skew, kurtosis and terminal NAV).

## E3 comparisons

{_md(cps)}

## E4 turnover and costs (base)

{_md(tcs)}

## Hand-checkable slice

All rows use reconstructed data and base timing. Inputs are at close t (`decision_date`), and the return is
earned on `return_date` = t+1. Check that `port_ret_t1_by_hand = w_spy*spy_ret_t1 + w_f30*f30w_ret_used_t1 +
w_f90*f90w_ret_used_t1`. `hand_check_window.csv` lists the 126 rows (the last 63 are flagged) behind beta_t,
h_t and sigma_t on the band-held date {sl.loc[sl['action'] == 'band_hold', 'decision_date'].iloc[0]}.

{_md(slv, ".6f")}

## Output files
{chr(10).join(f"- `{f}`" for f in files)}

Daily file layout: `daily_returns_weights_<window>.csv` is in long format (portfolio x variant). `date` is the
return row, and `decision_date` is the close at which the held weights `w_*` were set. `decisions_<window>.csv`
holds estimates, targets and actions per decision date (the design file includes the warm-up-end decisions from
2007). `inputs_<window>.csv` holds the published and base return series.
"""
    (outdir / "NOTES.md").write_text(txt)


if __name__ == "__main__":
    sys.exit(main())

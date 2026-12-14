"""D1b entry script: P0, P1, P2 under SPEC "Amendment D1b (2026-12-13, user decision)".

T3 amended: the f30-only no-trade band is dropped. Every invested portfolio refreshes ALL legs (f30, SPY,
f90) to current A1-A3 targets at the close of the last trading day of each calendar week, skipping the
refresh when that day is 1-3 trading days before an F1 expiry. Weights are held as constant NAV fractions
between refreshes. The P1 gate (T2) is still checked daily: immediate exit, re-entry at full target at the
first open close (off schedule). Everything else (A1-A4, T1, T4, DT1-DT4, E1-E4) is unchanged from D1.

Run from the repository root (unattended):

    $HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1b.py

Writes every output to project/results/D1b/. Inputs are truncated at 2018-12-31 BEFORE any computation,
so no held-out (2019-01-01..2024-05-31) strategy number is computed. The held-out run is behind
--window heldout --unlock-heldout --outdir <dir outside results/D1 and results/D1b>; without the unlock
flag the script refuses (exit code 2) before reading any data. results/D1 is never written.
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
from strategy.config import (ANN, COMMON_S1, D1_DATA_END, D1_OUT, D1B_OUT, EXPECTED_SHA256, FULL_DATA_END,  # noqa: E402
                             INPUT, PORTFOLIOS, PROJECT, SHEET, TURNOVER_LABEL, WINDOWS_D1, WINDOWS_HELDOUT,
                             Config, ConfigD1b)
from strategy.data import last_trading_day_of_week, load_raw, sha256, trading_days_to_f1, truncate  # noqa: E402
from strategy.metrics import compare, stats  # noqa: E402
from strategy.pipeline import VARIANTS, run  # noqa: E402
from strategy.run_d1 import _md, load_s1  # noqa: E402

RUN_CMD = "$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d1b.py"
REFUSAL = ("REFUSED: the held-out window is locked (SPEC E1). It runs once in D2, after D1/D1b are verified, "
           "with --window heldout --unlock-heldout --outdir <dir outside results/D1 and results/D1b>. "
           "Nothing was read or written.")
LEGS3 = ("spy", "f30", "f90")
D1B_HOLD_ACTIONS = ("hold", "skip_expiry_hold", "gate_flat", "gate_exit")
EPISODE = ("2018-01-26", "2018-02-28")


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--window", choices=["d1", "heldout"], default="d1",
                    help="d1 = design + validation (default); heldout = locked D2 run")
    ap.add_argument("--unlock-heldout", action="store_true", help="required for --window heldout")
    ap.add_argument("--outdir", default=None, help="output directory (heldout: required, not results/D1 or D1b)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse(argv)
    if args.window == "heldout":
        if not args.unlock_heldout:
            print(REFUSAL, file=sys.stderr)
            return 2
        if args.outdir is None or Path(args.outdir).resolve() in (D1_OUT.resolve(), D1B_OUT.resolve()):
            print("REFUSED: held-out output must go to an explicit --outdir outside results/D1 and results/D1b.",
                  file=sys.stderr)
            return 2
        return execute(FULL_DATA_END, WINDOWS_HELDOUT, Path(args.outdir).resolve(), mode="heldout")
    outdir = Path(args.outdir).resolve() if args.outdir else D1B_OUT
    if outdir == D1_OUT.resolve():
        print("REFUSED: results/D1 is the frozen record of the original rule; D1b never writes there.", file=sys.stderr)
        return 2
    return execute(D1_DATA_END, WINDOWS_D1, outdir, mode="d1")


# ----------------------------------------------------------------------------------------------

def lab(df: pd.DataFrame) -> pd.DataFrame:
    """(iii) Label every turnover/cost column and add the basis column."""
    ren = {}
    for c in df.columns:
        if "turnover" in c:
            ren[c] = c.replace("turnover", "turnover_proxy")
        elif c.startswith(("ann_arith_", "sharpe_", "ret_net_")) and "bp" in c:
            ren[c] = c + "_proxy"
        elif c.startswith("ratio_drift_adj_to_sample"):
            ren[c] = "ratio_turnover_proxy_drift_adj_to_sample_66.8x"
    if not ren:
        return df
    out = df.rename(columns=ren)
    out.insert(len(out.columns), "turnover_basis", TURNOVER_LABEL)
    return out


def execute(end: str, windows: dict, outdir: Path, mode: str) -> int:
    t0 = time.time()
    cfg = ConfigD1b()
    outdir.mkdir(parents=True, exist_ok=True)
    log = [f"run_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
           f"mode: {mode} (D1b weekly all-leg refresh); data truncated at {end} before computation",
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
    full_dates = raw_full["Date"].values                                           # dates only (calendar)
    tdte = trading_days_to_f1(full_dates, raw_full["F1x"].values)                  # dates only
    week_end = last_trading_day_of_week(full_dates)                                # dates only
    raw = truncate(raw_full, end)
    del raw_full
    assert raw["Date"].max() <= pd.Timestamp(end)
    log.append(f"rows used: {len(raw)} ({raw['Date'].iloc[0].date()}..{raw['Date'].iloc[-1].date()})")

    res = run(raw, tdte, cfg, week_end)
    res_d1 = run(raw, tdte, Config())       # original D1 rule, recomputed for the D1-vs-D1b diagnostic only
    m = res["m"]
    dates = m.dates
    n = m.n
    first_dec = cfg.warmup_returns
    first_ret = first_dec + 1
    s0 = res["sims"][("P0", "recon")]
    log.append(f"warm-up: first decision row {first_dec} ({dates[first_dec]}), first return row {first_ret} "
               f"({dates[first_ret]}); delay variant first return {dates[first_ret + 1]}")
    log.append(f"schedule: {int(s0['refresh_day'].sum())} refresh days, {int(s0['skipped_day'].sum())} skipped "
               f"expiry week-ends on {n} rows")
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

    metrics, comps, tc_rows, warm, diag_rows, dvd_rows, attr_rows = [], [], [], [], [], [], []
    ser = res["series"]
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
                                 "none inside window: trailing estimators use pre-window data; positions carried in")})
        for p in PORTFOLIOS:
            for v in VARIANTS:
                s = ser[(p, v)]
                metrics.append(stats(f"{p} {v}", s["ret"][idx], d_w, start_label, spy[idx], s["H"][idx, 1] != 0,
                                     s["to_tgt"][idx], s["to_dad"][idx], window=wname, portfolio=p, variant=v, cost_bp=0.0))
            s = ser[(p, "base")]
            for bp in cfg.costs_bp[1:]:
                r_net = s["ret"][idx] - bp / 1e4 * s["to_dad"][idx]
                metrics.append(stats(f"{p} base net {bp:g}bp (turnover proxy)", r_net, d_w, start_label, spy[idx],
                                     s["H"][idx, 1] != 0, s["to_tgt"][idx], s["to_dad"][idx], window=wname,
                                     portfolio=p, variant="base", cost_bp=bp))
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
            comps.append(compare(f"{p} base (D1b)", b, f"{p} base (D1 band rule)", res_d1["series"][(p, "base")]["ret"][idx],
                                 wname, "amendment effect: weekly all-leg refresh vs original f30 band"))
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

        dec = idx - 1   # decisions whose t+1 return is in the window
        for rule, R_ in (("D1 band (original, frozen)", res_d1), ("D1b weekly all-leg refresh", res)):
            for p in PORTFOLIOS:
                s = R_["sims"][(p, "recon")]
                act = s["action"][dec]
                inv = s["W"][dec, 1] != 0
                resets = ("entry", "reentry", "resize", "refresh")
                all_reset = np.where(np.isin(s["action"], resets) & (np.arange(n) <= dec[-1]))[0]
                dev = np.abs(s["W"][dec] - s["target"][dec])[inv]
                rb = R_["series"][(p, "base")]["ret"][idx]
                cv = np.cov(rb, spy[idx])
                row = {"window": wname, "rule": rule, "portfolio": p, "decision_days": len(dec),
                       "n_refresh_or_resize": int(np.isin(act, ("resize", "refresh")).sum()),
                       "n_entry_reentry": int(np.isin(act, ("entry", "reentry")).sum()),
                       "n_gate_exit": int((act == "gate_exit").sum()),
                       "n_skipped_expiry_weeks": int((act == "skip_expiry_hold").sum()),
                       "share_hold_days": float(np.mean(np.isin(act, ("band_hold", "hold", "skip_expiry_hold")))),
                       "last_reset_decision_date_up_to_window_end": str(dates[all_reset[-1]]) if len(all_reset) else "",
                       "mean_abs_held_minus_target_spy": float(dev[:, 0].mean()) if len(dev) else np.nan,
                       "max_abs_held_minus_target_spy": float(dev[:, 0].max()) if len(dev) else np.nan,
                       "mean_abs_held_minus_target_f90": float(dev[:, 2].mean()) if len(dev) else np.nan,
                       "max_abs_held_minus_target_f90": float(dev[:, 2].max()) if len(dev) else np.nan,
                       "mean_abs_held_minus_target_f30": float(dev[:, 1].mean()) if len(dev) else np.nan,
                       "mean_beta_t": float(np.nanmean(s["beta"][dec])),
                       "mean_held_implied_beta": float(np.mean(s["W"][dec, 0][inv] / s["W"][dec, 1][inv])) if inv.any() else np.nan,
                       "mean_h_t": float(np.nanmean(s["h"][dec])),
                       "mean_held_implied_h": float(np.mean(-s["W"][dec, 2][inv] / s["W"][dec, 1][inv])) if inv.any() else np.nan,
                       "realized_beta_spy_base": cv[0, 1] / cv[1, 1]}
                dvd_rows.append(row)
                if rule.startswith("D1b"):
                    diag_rows.append({k: v for k, v in row.items() if k != "rule"} |
                                     {"share_f30_cap_binding": float(np.mean(np.isclose(s["k"][dec] * s["cap_scale"][dec], cfg.cap_f30)
                                                                             & (s["cap_scale"][dec] < 1))),
                                      "share_gross_cap_binding": float(np.mean((s["cap_scale"][dec] < 1) &
                                                                               ~np.isclose(s["k"][dec] * s["cap_scale"][dec], cfg.cap_f30)))})

        if wname in windows:
            # (i) per-leg attribution by calendar year
            yrs = pd.DatetimeIndex(d_w).year
            Rb = np.nan_to_num(res["R"]["recon"], nan=0.0)
            for p in PORTFOLIOS:
                for v in ("base", "delay1"):
                    s = ser[(p, v)]
                    C = s["H"][idx] * Rb[idx]
                    for y in list(np.unique(yrs)) + ["window_total"]:
                        sel = (yrs == y) if y != "window_total" else np.ones(len(idx), bool)
                        cs = C[sel].sum(axis=0)
                        pr = s["ret"][idx][sel]
                        attr_rows.append({"window": wname, "portfolio": p, "variant": v, "year": str(y),
                                          "n_days": int(sel.sum()),
                                          "contrib_f30": cs[1], "contrib_spy": cs[0], "contrib_f90": cs[2],
                                          "sum_legs": cs.sum(), "portfolio_sum_daily_ret": pr.sum(),
                                          "residual": pr.sum() - cs.sum(),
                                          "portfolio_compounded_ret": float(np.prod(1 + pr) - 1),
                                          "f30_plus_spy_hedge": cs[0] + cs[1]})
            write_daily(outdir, wname, idx, res, cfg)

    mt = pd.DataFrame(metrics)
    lab(mt).to_csv(outdir / "metrics.csv", index=False, float_format="%.8f")
    cp = pd.DataFrame(comps)
    cp.to_csv(outdir / "comparisons.csv", index=False, float_format="%.8f")
    tc = pd.DataFrame(tc_rows)
    lab(tc).to_csv(outdir / "turnover_costs.csv", index=False, float_format="%.8f")
    wu = pd.DataFrame(warm)
    wu.to_csv(outdir / "windows_warmup.csv", index=False)
    sd = pd.DataFrame(diag_rows)
    sd.to_csv(outdir / "schedule_diagnostics.csv", index=False, float_format="%.8f")
    dvd = pd.DataFrame(dvd_rows)
    dvd.to_csv(outdir / "d1_vs_d1b_diagnostic.csv", index=False, float_format="%.8f")
    at = pd.DataFrame(attr_rows)
    at.to_csv(outdir / "leg_attribution_annual.csv", index=False, float_format="%.10f")

    yrs = pd.DatetimeIndex(dates).year
    rows_ = np.arange(n) >= first_ret
    ann = {f"{p} {v}": ser[(p, v)]["ret"] for p in PORTFOLIOS for v in VARIANTS}
    ann["SPY"] = spy
    ann["S1 sample"] = s1["ret"]
    ar = pd.DataFrame(ann)[rows_].groupby(yrs[rows_]).apply(lambda g: (1 + g).prod(min_count=1) - 1)
    ar.index.name = "year"
    ar.to_csv(outdir / "annual_returns.csv", float_format="%.8f")

    tl = res["treat_log"]
    tl.to_csv(outdir / "data_treatment_log.csv", index=False, float_format="%.10f")
    tdiag = pd.DataFrame(res["treat_diag"])
    tdiag.to_csv(outdir / "data_treatment_summary.csv", index=False, float_format="%.10g")

    ep = episode(res, cfg) if mode == "d1" else pd.DataFrame()
    ep.to_csv(outdir / "feb2018_episode.csv", index=False, float_format="%.10f")

    sl, hw = hand_slice(res, cfg, widx(*windows[list(windows)[0]]))
    sl.to_csv(outdir / "hand_check_slice.csv", index=False, float_format="%.10f")
    hw.to_csv(outdir / "hand_check_window.csv", index=False, float_format="%.10f")

    ck = []
    if mode == "d1":
        dec_in = [int(x) for x in sl["_row"].unique()]
        look_rows = sorted(set([first_dec + 5, dec_in[0], dec_in[1], int(np.searchsorted(dates, np.datetime64("2016-12-30"))),
                                int(np.searchsorted(dates, np.datetime64("2018-02-02"))), n - 40]))
        ck += checks.lookahead(raw, tdte, cfg, res, look_rows, week_end=week_end, hold_actions=D1B_HOLD_ACTIONS)
        ck += checks.caps_and_identities(res, cfg)
        ck += checks.gate_d1b(res)
        ck += checks.schedule_d1b(res, dates, m.Fx[:, 0], full_dates, cfg)
        ck += checks.estimates_independent(res, cfg, dec_in)
        ck += checks.pnl_independent(res)
        ck += checks.data_identities(res)
        same_tgt = all(np.array_equal(res["sims"][k]["target"], res_d1["sims"][k]["target"]) for k in res["sims"])
        ck.append(("D1b targets (A1-A3) identical to the D1 rule's targets on every row (only T3 changed)", same_tgt,
                   f"target arrays bit-identical for all 6 P x data runs: {same_tgt}"))
        frozen = pd.read_csv(D1_OUT / "band_cap_diagnostics.csv")
        d1r = dvd[dvd["rule"].str.startswith("D1 band") & dvd["window"].isin(frozen["window"])]
        mg = frozen.merge(d1r, on=["window", "portfolio"], suffixes=("_frozen", "_recomp"))
        dev_ok = np.allclose(mg["mean_abs_held_minus_target_spy_frozen"], mg["mean_abs_held_minus_target_spy_recomp"],
                             atol=1e-8) and (mg["last_reset_decision_date_up_to_window_end_frozen"] ==
                                             mg["last_reset_decision_date_up_to_window_end_recomp"]).all()
        ck.append(("D1 comparison rows recomputed here match frozen results/D1/band_cap_diagnostics.csv (read-only)",
                   bool(dev_ok and len(mg) == len(frozen)), f"rows matched {len(mg)}/{len(frozen)}"))
        res_ok = float(np.abs(at["residual"]).max())
        ck.append(("(i) per-leg attribution: f30 + SPY + f90 contributions sum to the portfolio's summed daily return",
                   res_ok < 1e-12, f"max abs residual {res_ok:.2e} over {len(at)} rows"))
        ep_ok = len(ep) > 0 and ep["date"].min() >= EPISODE[0] and ep["date"].max() <= EPISODE[1]
        ck.append(("(ii) Feb-2018 episode table covers 2018-01-26..2018-02-28 return rows", bool(ep_ok),
                   f"rows {len(ep)} ({ep['date'].min()}..{ep['date'].max()})"))
        before = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        d1_before = {p.name: p.stat().st_mtime_ns for p in D1_OUT.iterdir()}
        rc = [main(["--window", "heldout"]),
              main(["--window", "heldout", "--unlock-heldout"]),
              main(["--window", "heldout", "--unlock-heldout", "--outdir", str(D1B_OUT)]),
              main(["--window", "heldout", "--unlock-heldout", "--outdir", str(D1_OUT)]),
              main(["--outdir", str(D1_OUT)])]
        after = {p.name: p.stat().st_mtime_ns for p in outdir.iterdir()}
        d1_after = {p.name: p.stat().st_mtime_ns for p in D1_OUT.iterdir()}
        ck.append(("held-out lock: refuses without --unlock-heldout, refuses results/D1b, results/D1 or missing --outdir; "
                   "refuses to write into results/D1", rc == [2] * 5 and before == after and d1_before == d1_after,
                   f"exit codes {rc} (2 = refused); output dir unchanged: {before == after}; results/D1 unchanged: "
                   f"{d1_before == d1_after}"))
        ck.append(("D1b inputs truncated before computation", str(dates[-1]) <= D1_DATA_END,
                   f"last input row used {dates[-1]}; all returns/weights computed only on these rows"))
    h1 = sha256(INPUT)
    ck.append(("input workbook unchanged by the run", h1 == h0 == EXPECTED_SHA256, f"sha256 after run {h1}"))
    ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
    ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    if mode == "d1":
        ck.append(checks.no_heldout_dates(outdir, label="results/D1b"))
        ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
        ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    n_fail = int((~ckdf["passed"].astype(bool)).sum())
    log.append(f"unit checks: {len(ckdf) - n_fail}/{len(ckdf)} passed")
    for _, r in ckdf.iterrows():
        log.append(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['check']}: {r['detail']}")
    log.append(f"runtime_seconds: {time.time() - t0:.1f}")
    files = sorted(set([p.name for p in outdir.iterdir() if p.is_file()] + ["NOTES.md", "run_log.txt", "config.json"]))
    log.append("outputs: " + ", ".join(files))
    (outdir / "config.json").write_text(json.dumps({"config": cfg.as_dict(), "windows": all_windows,
                                                    "data_end": end, "input": str(INPUT.relative_to(PROJECT.parent)),
                                                    "sheet": SHEET, "input_sha256": h0, "command": RUN_CMD,
                                                    "amendment": "SPEC.md Amendment D1b (2026-12-13)",
                                                    "turnover_basis": TURNOVER_LABEL}, indent=2))
    (outdir / "run_log.txt").write_text("\n".join(log) + "\n")
    write_notes(outdir, cfg, mt, cp, tc, wu, tdiag, tl, ckdf, sl, files, h0, mode, sd, dvd, at, ep, s0, dates)
    print("\n".join(log))
    return 0 if n_fail == 0 else 1


def write_daily(outdir: Path, wname: str, idx: np.ndarray, res: dict, cfg):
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
    lab(pd.concat(rows)).to_csv(outdir / f"daily_returns_weights_{wname}.csv", index=False, float_format="%.10f")
    dec = (dates >= dates[idx[0]]) & (dates <= dates[idx[-1]])
    dec_idx = np.where(dec)[0]
    if wname == "design":
        dec_idx = np.r_[np.arange(res["sims"][("P0", "recon")]["first_decision"], dec_idx[0]), dec_idx]
    out = []
    for (p, dv), s in res["sims"].items():
        out.append(pd.DataFrame({
            "decision_date": dates[dec_idx].astype(str), "portfolio": p, "data": dv,
            "f30": m.level["f30"][dec_idx], "f60": m.level["f60"][dec_idx], "gate_open": s["gate_open"][dec_idx],
            "week_end": s["refresh_day"][dec_idx] | s["skipped_day"][dec_idx],
            "trading_days_to_F1_expiry": m.tdte[dec_idx], "scheduled_refresh": s["refresh_day"][dec_idx],
            "skipped_expiry_week": s["skipped_day"][dec_idx],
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


def episode(res: dict, cfg) -> pd.DataFrame:
    """(ii) Feb-2018: return rows 2018-01-26..2018-02-28; P0 base, P1 base, P1 one-session delay."""
    m = res["m"]
    dates = m.dates
    j = np.where((dates >= np.datetime64(EPISODE[0])) & (dates <= np.datetime64(EPISODE[1])))[0]
    R = res["R"]["recon"]
    g = res["sims"][("P1", "recon")]["gate_open"]
    df = pd.DataFrame({"date": dates[j].astype(str), "spy_ret": R[j, 0], "f30w_ret": R[j, 1], "f90w_ret": R[j, 2],
                       "f30_close": m.level["f30"][j], "f60_close": m.level["f60"][j],
                       "gate_open_at_close": g[j]})
    for p, v in (("P0", "base"), ("P1", "base"), ("P1", "delay1")):
        s = res["series"][(p, v)]
        sim = res["sims"][(p, "recon")]
        lag = s["lag"]
        pre = f"{p}_{v}_"
        df[pre + "decision_date"] = dates[j - lag].astype(str)
        df[pre + "decision_action"] = sim["action"][j - lag]
        df[pre + "gate_open_at_decision"] = g[j - lag] if p == "P1" else "n/a (ungated)"
        for k, leg in enumerate(LEGS3):
            df[pre + f"w_{leg}"] = s["H"][j, k]
        df[pre + "ret"] = s["ret"][j]
        df[pre + "cum_ret"] = np.cumprod(1 + s["ret"][j]) - 1
    return df


def hand_slice(res: dict, cfg, idx: np.ndarray):
    m = res["m"]
    dates = m.dates
    lo, hi = idx[0] - 1, idx[-1] - 1
    S = {p: res["sims"][(p, "recon")] for p in PORTFOLIOS}

    def first(p, act, after=lo):
        c = np.where((S[p]["action"] == act) & (np.arange(m.n) > after) & (np.arange(m.n) <= hi))[0]
        return int(c[0])

    t_exit = first("P1", "gate_exit")
    t_re = first("P1", "reentry", t_exit)
    t_ref = first("P0", "refresh", t_re)
    t_hold = first("P0", "hold", t_ref)
    t_skip = first("P0", "skip_expiry_hold", t_ref)
    rr = res["treat_log"][res["treat_log"]["action"].str.startswith("reconstructed")]
    rec_j = [int(np.where(dates == np.datetime64(d))[0][0]) for d in rr["date"]]
    rec_j = [j for j in rec_j if lo < j - 1 <= hi and S["P0"]["W"][j - 1][1] != 0]
    picks = [(t_exit, "P1", "gate exit (f60<f30 at t; flat for t+1; off schedule)"),
             (t_re, "P1", "re-entry at full current target (off schedule)"),
             (t_ref, "P0", "scheduled weekly refresh (all legs to target)"),
             (t_ref, "P2", "same refresh date, spread portfolio (f90 leg refreshed too)"),
             (t_hold, "P0", "mid-week hold (all legs = previous weights)"),
             (t_skip, "P0", "week-end skipped: 1-3 trading days before F1 expiry (weights held)"),
             (t_skip, "P2", "same skipped week-end, spread portfolio")]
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
        rows.append({"_row": t, "decision_date": str(dates[t]), "weekday": str(pd.Timestamp(dates[t]).day_name()),
                     "return_date": str(dates[t + 1]), "portfolio": p, "event": ev,
                     "F1_expiry_t": str(m.Fx[t, 0]), "trading_days_to_F1_expiry_t": int(m.tdte[t]),
                     "scheduled_refresh_t": bool(s["refresh_day"][t]), "skipped_week_t": bool(s["skipped_day"][t]),
                     "f30_t": m.level["f30"][t], "f60_t": m.level["f60"][t], "gate_open_t": bool(s["gate_open"][t]),
                     "beta_t": s["beta"][t], "h_t": s["h"][t], "sigma_t": s["sigma"][t], "k_t": s["k"][t],
                     "cap_scale_t": s["cap_scale"][t], "target_spy": s["target"][t, 0], "target_f30": s["target"][t, 1],
                     "target_f90": s["target"][t, 2], "held_spy_before": prev[0], "held_f30_before": prev[1],
                     "held_f90_before": prev[2], "action": s["action"][t], "w_spy": H[0], "w_f30": H[1], "w_f90": H[2],
                     "spy_ret_t1": r1[0], "f30w_ret_published_t1": m.pub["f30"][t + 1], "f30w_ret_used_t1": r1[1],
                     "f90w_ret_published_t1": m.pub["f90"][t + 1], "f90w_ret_used_t1": r1[2],
                     "port_ret_t1_engine": res["series"][(p, "base")]["ret"][t + 1],
                     "port_ret_t1_by_hand": H[0] * r1[0] + H[1] * r1[1] + H[2] * r1[2]})
    sl = pd.DataFrame(rows)
    t = t_ref
    W = slice(t - cfg.beta_window + 1, t + 1)
    hw = pd.DataFrame({"date": dates[W].astype(str), "spy_ret": R[W, 0], "f30w_ret_used": R[W, 1],
                       "f90w_ret_used": R[W, 2],
                       "in_63d_vol_window": np.arange(cfg.beta_window) >= cfg.beta_window - cfg.vol_window})
    return sl, hw


def write_notes(outdir, cfg, mt, cp, tc, wu, tdiag, tl, ck, sl, files, h0, mode, sd, dvd, at, ep, s0, dates):
    key = mt[(mt["variant"].isin(["base", "benchmark", "benchmark (partial window)"]) & (mt["cost_bp"] == 0))
             | mt["variant"].str.startswith("matched")]
    head = key[["window", "series", "start", "n_days", "ann_return_arith", "ann_return_geom", "ann_vol", "sharpe_rf0",
                "max_drawdown", "mdd_peak", "mdd_trough", "share_days_invested", "turnover_drift_adj_annual", "beta_spy"]
               ].rename(columns={"turnover_drift_adj_annual": "turnover_proxy_drift_adj_annual"})
    var = mt[mt["variant"].isin(["delay1", "published"]) | (mt["cost_bp"] > 0)][
        ["window", "series", "ann_return_arith", "ann_vol", "sharpe_rf0", "max_drawdown"]]
    cps = cp[["window", "comparison", "note", "diff_ann_arith", "diff_sharpe", "corr", "tracking_error"]]
    tcs = lab(tc[tc["variant"] == "base"][["window", "portfolio", "turnover_target_annual", "turnover_drift_adj_annual",
                                           "ratio_drift_adj_to_sample_66.8x", "S1_turnover_drift_adj_same_window",
                                           "sharpe_0bp_dadj", "sharpe_5bp_dadj", "sharpe_10bp_dadj"]]
              ).drop(columns="turnover_basis")
    tcount = tl.groupby(["leg", "flag_reason", "action"]).size().reset_index(name="days")
    dv = dvd[dvd["window"].isin(["design", "validation"])][
        ["window", "rule", "portfolio", "n_refresh_or_resize", "n_entry_reentry", "n_skipped_expiry_weeks",
         "last_reset_decision_date_up_to_window_end", "mean_abs_held_minus_target_spy", "max_abs_held_minus_target_spy",
         "mean_abs_held_minus_target_f90", "mean_beta_t", "mean_held_implied_beta", "realized_beta_spy_base"]]
    atb = at[at["variant"] == "base"][["window", "portfolio", "year", "contrib_f30", "contrib_spy", "contrib_f90",
                                       "portfolio_sum_daily_ret", "residual", "portfolio_compounded_ret"]]
    epc = ep[["date", "gate_open_at_close", "P0_base_w_f30", "P0_base_ret", "P0_base_cum_ret",
              "P1_base_decision_action", "P1_base_w_f30", "P1_base_ret", "P1_base_cum_ret",
              "P1_delay1_decision_action", "P1_delay1_w_f30", "P1_delay1_ret", "P1_delay1_cum_ret"]]
    slv = sl.drop(columns=["_row"])
    nref, nskip = int(s0["refresh_day"].sum()), int(s0["skipped_day"].sum())
    txt = f"""# D1b strategy implementation notes (P0, P1, P2; SPEC Amendment D1b)

Generated by `project/src/strategy/run_d1b.py` ({mode} mode). Do not edit by hand.

**Disclosure.** Amendment D1b (2026-12-13, user decision) was adopted after the design and validation results of
the original frozen rule (`results/D1`) had been seen, and before any held-out computation. Its stated
justification is intent, not results: under the original f30-only band the SPY and f90 hedge legs were almost
never refreshed. `results/D1` is unchanged and remains the record of the original rule.

## Rerun command

```
{RUN_CMD}
```

Run from the repository root with the shared course interpreter. It is unattended and needs no arguments. Every
file in `project/results/D1b/` is regenerated, and the script exits non-zero if any unit check fails. The script
never writes to `results/D1` (it refuses that `--outdir`).

**Held-out lock.** Inputs are truncated at {D1_DATA_END} before anything is computed, so no held-out strategy
return or metric exists in this directory. `--window heldout` without `--unlock-heldout` is refused with exit code 2
before any data are read. With the flag, `--outdir` must be outside `results/D1` and `results/D1b`. The refusals
are demonstrated in `unit_checks.csv`. The held-out run has not been executed.

## Inputs and configuration
- Input: `project/project.data.xlsx`, sheet `project.data`, SHA-256 `{h0}`. It is verified before the run and
  re-hashed after it. The workbook is not modified.
- S1 comparison series: `project/results/S1/sample_returns.csv`, read for rows up to {D1_DATA_END} only.
- Parameters (`config.json`): `{json.dumps(cfg.as_dict())}`. `band` is null because the f30 band is dropped.
- Code: `project/src/strategy/` (`config.py` `ConfigD1b`, `data.py` `last_trading_day_of_week`, `engine.py`
  `refresh_schedule` / `simulate_weekly`, `pipeline.py`, `checks.py` D1b checks, `run_d1b.py`). The D1 code path
  (`Config`, `simulate`, `run_d1.py`) is unchanged in behaviour and still regenerates `results/D1`.

## Specification mapping (changes from D1 only)
- **T3 (amended).** At the close of every scheduled day, all legs of every invested portfolio are set to the
  current A1-A3 target (`action = refresh`), however small the drift. Scheduled day = last workbook row of each
  calendar week, unless 1-3 trading days before the F1 expiry (`skip_expiry_hold`). On all other days, all legs
  keep the previous decision's NAV fractions (`hold`). On rows up to {D1_DATA_END}: {nref} scheduled
  refresh days and {nskip} skipped expiry week-ends.
- **T2.** P1 is checked every close. `f60_t < f30_t` gives `gate_exit` (all legs 0 for t+1) on any day, including
  refresh days. The first open close after a closed one is a `reentry` at the full current target, on any weekday,
  including skipped week-ends. The first entry after warm-up (`entry`) is the first eligible close, at full target.
- **A1-A4, T1, T4, DT1-DT4, E1-E4.** Unchanged. The A1-A3 target arrays are bit-identical to D1's (unit check).

## Interpretations (flagged for the coordinator)
1. **"Last trading day of each calendar week"** is the last workbook row in each ISO week (Monday-Sunday). It is
   read from the workbook's full date column. That column has dates only, with no prices, as for the F1-drop rule
   in D1. This matters only for the final truncated row (2018-12-31, a Monday, which is not a week-end because
   2019-01-02..04 are in the same week). An exchange calendar would be known in advance.
2. **"Within the 3 trading days before an F1 expiry"** means `1 <= tdte <= 3`, where tdte = the number of
   workbook rows in (t, F1 expiry on row t]. The expiry day itself (tdte = 0) is not "before" the expiry and is
   not skipped. With Wednesday expiries, the usual skipped day is the Friday before expiry week (tdte = 3).
   A holiday-shortened week can move the week-end to Thursday (tdte = 4, not skipped).
3. **Skipped week.** There is no make-up refresh. Weights are held until the next scheduled refresh, normally
   the following week-end. They can also change earlier through a P1 gate transition.
4. **Precedence at close t:** gate closed > not invested (entry/re-entry) > scheduled refresh > skipped/hold.
5. **Constant NAV fractions between refreshes** are kept as in D1. The drift-adjusted turnover proxy therefore
   includes the small daily trades needed to restore those fractions.
6. **Turnover and costs (iii).** All turnover and cost figures are a **{TURNOVER_LABEL}**. They count weight changes
   in the constant-maturity f30/f90 legs and SPY only. The roll trading inside the f30/f90 baskets is not counted.
   Every turnover or cost column is suffixed or prefixed `proxy` and carries a `turnover_basis` column. Costs are
   charged on drift-adjusted turnover, as in D1 interpretation 7.
7. **Attribution (i).** contrib_leg = sum over return days of `w_leg[t-1] * r_leg[t]`, the held weights times the
   base (reconstructed) leg returns. These sum exactly to the portfolio's *summed* daily return (the residual is
   reported). The compounded calendar-year return is shown alongside and differs from the sum by compounding.
8. **Feb-2018 episode (ii).** Rows are *return* dates 2018-01-26..2018-02-28. Weights are those held over each row,
   and the decision date and action behind them are shown. Cumulative return compounds from the first table row.
   `gate_open_at_close` is the P1 signal at that row's close, and `gate_open_at_decision` is the signal behind the
   held weights.
9. **D1 interpretations 1-3 and 5-9 remain in force.** Interpretation 4 (band held weight) is superseded.
   `results/D1` is not used as an input except for a read-only cross-check of the D1 diagnostic rows.

## D1 vs D1b diagnostic: is the hedge freeze resolved?

Decisions whose t+1 return lies in the window (reconstructed data). `n_refresh_or_resize` counts D1 band resizes
or D1b weekly refreshes. `mean_held_implied_beta` = mean of held w_spy / w_f30, to compare with `mean_beta_t`.

{_md(dv, ".5f")}

Full table, including f30 and f90 maximum deviations and h: `d1_vs_d1b_diagnostic.csv`. D1b-only schedule and cap
statistics: `schedule_diagnostics.csv`.

## Windows and warm-up

{_md(wu, "")}

## Data treatment (DT2-DT4, unchanged from D1)

{_md(tdiag[["leg", "flagged", "flag_na", "flag_zero", "zero_basket_moved", "reconstructed", "kept", "vixnode_days",
            "identity_rows_checked", "identity_share_within_1e-6", "vixnode_share_within_1e-6"]], ".5f")}

{_md(tcount, "")}

## Unit checks

{_md(ck, "")}

## Headline metrics (zero cost, base timing, reconstructed data)

{_md(head)}

Delay, published-data and net-of-cost variants (net = {TURNOVER_LABEL}):

{_md(var)}

Full table: `metrics.csv`.

## E3 comparisons

{_md(cps)}

## E4 turnover and costs (base): {TURNOVER_LABEL}

{_md(tcs)}

## (i) Per-leg P&L attribution by calendar year (base)

{_md(atb)}

Delay variant included in `leg_attribution_annual.csv`.

## (ii) Feb-2018 episode (return rows {EPISODE[0]}..{EPISODE[1]})

{_md(epc, ".5f")}

All legs, gate state at decision and inputs: `feb2018_episode.csv`.

## Hand-checkable slice

Reconstructed data, base timing. Check `port_ret_t1_by_hand = w_spy*spy_ret_t1 + w_f30*f30w_ret_used_t1 +
w_f90*f90w_ret_used_t1`. On refresh rows, check `w_* = target_*`. On hold and skipped rows, check `w_* =
held_*_before`. `hand_check_window.csv` lists the 126 rows (the last 63 are flagged) behind beta_t, h_t and
sigma_t on the refresh date {sl.loc[sl['action'] == 'refresh', 'decision_date'].iloc[0]}.

{_md(slv, ".6f")}

## Output files
{chr(10).join(f"- `{f}`" for f in files)}

`daily_returns_weights_<window>.csv` is in long format (portfolio x variant). `date` is the return row, and
`decision_date` is the close at which the held weights were set. `decisions_<window>.csv` adds the schedule flags
(`week_end`, `trading_days_to_F1_expiry`, `scheduled_refresh`, `skipped_expiry_week`) to D1's decision columns.
"""
    (outdir / "NOTES.md").write_text(txt)


if __name__ == "__main__":
    sys.exit(main())

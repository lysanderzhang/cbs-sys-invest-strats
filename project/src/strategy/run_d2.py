"""D2a entry script: the single held-out driver (SPEC "Held-out analysis plan", H-a to H-f).

One process computes P0, P1, P2, P4 and V1-V4 (base timing T1, one-session delay T4 and the DT4 published-data
sensitivity), the S1 sample and SPY for one window, with the D1b/D1c configuration unchanged. New settings are only
the H-c bootstrap (`bootstrap.BootConfig`) and the H-d flagship (read from SPEC.md).

Run from the repository root with the shared course interpreter.

Validation smoke test (inputs truncated at 2018-12-31 before parsing; GL refits through 2017-12-29):

    $HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d2.py --window validation \\
        --outdir project/results/D2a_smoke --reproduce-d1

Held-out run (ONCE; inputs to 2024-05-31; refits through 2023-12-29; V3 frozen at the 2016-12-30 fit):

    $HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d2.py --window heldout --unlock-heldout \\
        --flagship P2 --outdir project/results/D2

Refusals (exit code, nothing read or written): 2 held-out without --unlock-heldout; 4 --outdir missing (held-out) or
at/under results/D1*, results/S1 or results/ itself; 5 --flagship missing or not equal to SPEC H-d (or H-d PENDING);
6 held-out --outdir already exists and is not empty (single run, H-a); 7 --unlock-heldout or --reproduce-d1 used with
the wrong window.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # no __pycache__ inside OneDrive

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # project/src

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy  # noqa: E402

from strategy import bootstrap as bs  # noqa: E402
from strategy.config import (ANN, D1_DATA_END, D1B_OUT, EXPECTED_SHA256, FULL_DATA_END, INPUT, PROJECT,  # noqa: E402
                             SHEET, TURNOVER_LABEL, ConfigD1b)
from strategy.data import sha256  # noqa: E402
from strategy.metrics import compare, stats  # noqa: E402
from strategy.pdv import PDVConfig  # noqa: E402
from strategy.pipeline import VARIANTS  # noqa: E402
from strategy.pipeline_d2 import (PORTFOLIOS_D2, RESULTS, SPEC, load_raw_upto, load_s1_upto,  # noqa: E402
                                  protected_outdir, read_hd, run_all)
from strategy.run_d1 import _md  # noqa: E402
from strategy.run_d1b import lab  # noqa: E402

D1C_OUT = RESULTS / "D1c"
SHARED_PY = Path.home() / ".venvs" / "sys-inv" / "bin" / "python"
RUN_CMD = "$HOME/.venvs/sys-inv/bin/python project/src/strategy/run_d2.py"
WINDOWS = {"validation": {"validation": ("2017-01-01", "2018-12-31")},
           "heldout": {"heldout": ("2019-01-01", "2024-05-31")}}
DATA_END = {"validation": D1_DATA_END, "heldout": FULL_DATA_END}
LAST_REFIT = {"validation": "2017-12-29", "heldout": "2023-12-29"}
EPISODES = {"validation": [("episode_feb2018.csv", "2018-01-26", "2018-02-28")],
            "heldout": [("episode_feb2018.csv", "2018-01-26", "2018-02-28"),
                        ("episode_feb_mar2020.csv", "2020-02-14", "2020-03-31")]}
LEGS3 = ("spy", "f30", "f90")
HF_LABEL = "pre-registered pitch test (H-f)"
HELDOUT_START = "2019-01-01"


# ---------------------------------------------------------------------------------------------- CLI and guards

def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--window", choices=["validation", "heldout"], default="validation")
    ap.add_argument("--unlock-heldout", action="store_true", help="required for --window heldout")
    ap.add_argument("--flagship", choices=["P1", "P2"], default=None, help="must equal SPEC H-d (held-out: required)")
    ap.add_argument("--outdir", default=None, help="validation default results/D2a_smoke; held-out required")
    ap.add_argument("--reproduce-d1", action="store_true",
                    help="validation only: rerun run_d1c.py (which reruns run_d1.py/run_d1b.py) into a temp dir and "
                         "byte-compare with results/D1c (and D1, D1b)")
    return ap.parse_args(argv)


def validate(args, spec_text: str) -> tuple[int, str, Path | None]:
    """All refusals, before any data is read or anything is written. Order: lock, outdir, flagship, emptiness."""
    held = args.window == "heldout"
    if held and not args.unlock_heldout:
        return 2, ("REFUSED: the held-out window is locked (SPEC E1, H-a). It runs once, with --window heldout "
                   "--unlock-heldout --flagship <H-d> --outdir <new dir outside results/D1*>. Nothing was read or "
                   "written."), None
    if not held and (args.unlock_heldout):
        return 7, "REFUSED: --unlock-heldout is only valid with --window heldout.", None
    if held and args.reproduce_d1:
        return 7, "REFUSED: --reproduce-d1 is only valid with --window validation.", None
    if args.outdir is None and held:
        return 4, "REFUSED: the held-out run needs an explicit --outdir.", None
    outdir = Path(args.outdir).expanduser().resolve() if args.outdir else (RESULTS / "D2a_smoke").resolve()
    if protected_outdir(outdir):
        return 4, (f"REFUSED: --outdir {outdir} is at or under results/D1*, results/S1 or results/ itself "
                   "(frozen records)."), None
    hd, line = read_hd(spec_text)
    if held:
        if hd is None:
            return 5, f"REFUSED: SPEC H-d does not fix a flagship (P1 or P2): {line!r}", None
        if args.flagship != hd:
            return 5, f"REFUSED: --flagship {args.flagship} does not equal SPEC H-d flagship {hd}.", None
        if outdir.exists() and any(outdir.iterdir()):
            return 6, f"REFUSED: held-out --outdir {outdir} exists and is not empty (H-a: single run).", None
    elif args.flagship is not None and args.flagship != hd:
        return 5, f"REFUSED: --flagship {args.flagship} does not equal SPEC H-d ({hd}).", None
    return 0, "", outdir


def main(argv=None) -> int:
    args = parse(argv)
    code, msg, outdir = validate(args, SPEC.read_text())
    if code:
        print(msg, file=sys.stderr)
        return code
    hd, line = read_hd(SPEC.read_text())
    return execute(args.window, outdir, hd, line, args.reproduce_d1)


# ---------------------------------------------------------------------------------------------- execute

def execute(mode: str, outdir: Path, flagship: str | None, hd_line: str, reproduce: bool) -> int:
    t0 = time.time()
    cfg, pcfg, bcfg = ConfigD1b(), PDVConfig(), bs.BootConfig()
    windows, end = WINDOWS[mode], DATA_END[mode]
    log = [f"run_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
           f"mode: {mode}; data end {end} (rows after it are never parsed)",
           f"python: {sys.executable} ({platform.python_version()}); numpy {np.__version__}; pandas {pd.__version__}; "
           f"scipy {scipy.__version__}",
           f"input: {INPUT.relative_to(PROJECT.parent)} sheet {SHEET}"]
    h0 = sha256(INPUT)
    log.append(f"input_sha256: {h0} ({'MATCH' if h0 == EXPECTED_SHA256 else 'MISMATCH'})")
    if h0 != EXPECTED_SHA256:
        print("\n".join(log), file=sys.stderr)
        return 3
    spec_sha = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    log += [f"config: {json.dumps(cfg.as_dict())}", f"pdv_config: {json.dumps(pcfg.as_dict())}",
            f"bootstrap: {json.dumps(bcfg.as_dict())}", f"flagship (SPEC H-d): {flagship}", f"SPEC.md sha256: {spec_sha}"]

    raw, rinfo = load_raw_upto(INPUT, SHEET, end)
    assert raw["Date"].max() <= pd.Timestamp(end)
    log.append(f"rows parsed: {rinfo['rows_parsed']} ({raw['Date'].iloc[0].date()}..{rinfo['max_date_parsed']}); "
               f"date cells inspected {rinfo['date_cells_inspected']} (stop row inspected: {rinfo['stop_row_inspected']})")
    outdir.mkdir(parents=True, exist_ok=True)

    res = run_all(raw, cfg, pcfg)
    m, ser, sims, G, sig = res["m"], res["series"], res["sims"], res["gates"], res["sig"]
    dates, n = m.dates, m.n
    first_ret = cfg.warmup_returns + 1
    s1 = load_s1_upto(end, dates)
    spy = np.nan_to_num(m.spy_ret, nan=0.0)
    Rb = np.nan_to_num(res["R"]["recon"], nan=0.0)
    for r in sig["log"]:
        log.append(f"refit {r['refit_date']} (year {r['used_for_year']}): n={r['n_train']} status={r['ls_status']} "
                   f"bounds={r['bound_flags']}")

    def widx(lo, hi):
        return np.where((dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)) & (np.arange(n) >= first_ret))[0]

    idx_cache = {}

    def boot_idx(nn):
        if nn not in idx_cache:
            idx_cache[nn] = bs.stationary_indices(nn, bcfg.mean_block, bcfg.n_resamples, bcfg.seed)
        return idx_cache[nn]

    metrics, comps, tc_rows, warm, attr_rows, hf_rows, mvc = [], [], [], [], [], [], {}
    for wname, (lo, hi) in windows.items():
        idx = widx(lo, hi)
        d_w = dates[idx]
        sl_ = f"{dates[idx[0] - 1]} (start)"
        warm.append({"window": wname, "spec_range_return_rows": f"{lo}..{hi}", "first_return_date": str(d_w[0]),
                     "last_return_date": str(d_w[-1]), "n_return_days": len(idx),
                     "first_base_decision_date": str(dates[idx[0] - 1]),
                     "first_delay_decision_date": str(dates[idx[0] - 2]),
                     "note": "warm-up ended 2007-07-05 (126 return days); positions and trailing estimators carried in"})
        # ---- E2 metrics
        for p in PORTFOLIOS_D2:
            for v in VARIANTS:
                s = ser[(p, v)]
                metrics.append(stats(f"{p} {v}", s["ret"][idx], d_w, sl_, spy[idx], s["H"][idx, 1] != 0,
                                     s["to_tgt"][idx], s["to_dad"][idx], window=wname, portfolio=p, variant=v,
                                     cost_bp=0.0))
            for v in ("base", "delay1"):
                s = ser[(p, v)]
                for bp in cfg.costs_bp[1:]:
                    metrics.append(stats(f"{p} {v} net {bp:g}bp (turnover proxy)", s["ret"][idx] - bp / 1e4 * s["to_dad"][idx],
                                         d_w, sl_, spy[idx], s["H"][idx, 1] != 0, s["to_tgt"][idx], s["to_dad"][idx],
                                         window=wname, portfolio=p, variant=v, cost_bp=bp))
        for v in ("base", "delay1"):
            p0, p1 = ser[("P0", v)], ser[("P1", v)]
            c = p1["ret"][idx].std(ddof=1) / p0["ret"][idx].std(ddof=1)
            mvc[(wname, v)] = c
            metrics.append(stats(f"P0 {v} matched-vol to P1 {v} (ex-post diagnostic)", c * p0["ret"][idx], d_w, sl_,
                                 spy[idx], p0["H"][idx, 1] != 0, c * p0["to_tgt"][idx], c * p0["to_dad"][idx],
                                 window=wname, portfolio="P0", variant=f"{v} matched_vol_to_P1 x{c:.5f}", cost_bp=0.0))
        metrics.append(stats("SPY buy-and-hold", spy[idx], d_w, sl_, spy[idx], np.ones(len(idx), bool), window=wname,
                             portfolio="SPY", variant="benchmark", cost_bp=0.0))
        has_s1 = np.isfinite(s1["ret"][idx])
        if has_s1.any():
            j = idx[has_s1]
            metrics.append(stats("S1 sample (flat days = 0)", s1["ret"][j], dates[j], f"{dates[j[0] - 1]} (start)",
                                 spy[j], s1["held"][j] > 0, s1["to_tgt"][j], s1["to_dad"][j], window=wname,
                                 portfolio="S1", variant="benchmark" + ("" if has_s1.all() else " (partial window)"),
                                 cost_bp=0.0))
        # ---- comparisons (H-b primary; everything else secondary) with H-c bootstrap CIs
        Rw = {(p, v): ser[(p, v)]["ret"][idx] for p in PORTFOLIOS_D2 for v in VARIANTS}
        specs = []   # (tier, id, name_a, a, name_b, b, note, mask)
        tm = {"base": "base timing (T1)", "delay1": "one-session delay (T4)"}
        for v in ("base", "delay1"):
            tier = "primary" if v == "base" else "secondary"
            c = mvc[(wname, v)]
            specs.append((tier, "H-b(1)" if v == "base" else "H-b(1) delay", f"P1 {v}", Rw[("P1", v)],
                          f"P0 {v} matched-vol (x{c:.5f})", c * Rw[("P0", v)],
                          f"EX-POST: P0 rescaled by a constant to P1's realized vol in this window; {tm[v]}", None))
            specs.append((tier, "H-b(2)" if v == "base" else "H-b(2) delay", f"P2 {v}", Rw[("P2", v)], f"P1 {v}",
                          Rw[("P1", v)], f"calendar spread vs inversion-gated short f30; {tm[v]}", None))
        for bp in cfg.costs_bp[1:]:
            net = {p: ser[(p, "base")]["ret"][idx] - bp / 1e4 * ser[(p, "base")]["to_dad"][idx] for p in ("P0", "P1", "P2")}
            c = net["P1"].std(ddof=1) / net["P0"].std(ddof=1)
            specs.append(("secondary", f"H-b(1) net {bp:g}bp", f"P1 base net {bp:g}bp", net["P1"],
                          f"P0 base net {bp:g}bp matched-vol (x{c:.5f})", c * net["P0"],
                          f"H-e cost sensitivity of H-b(1), {TURNOVER_LABEL}; EX-POST matched vol", None))
            specs.append(("secondary", f"H-b(2) net {bp:g}bp", f"P2 base net {bp:g}bp", net["P2"], f"P1 base net {bp:g}bp",
                          net["P1"], f"H-e cost sensitivity of H-b(2), {TURNOVER_LABEL}", None))
        for v in ("base", "delay1"):
            specs.append(("secondary", "E3", f"P1 {v}", Rw[("P1", v)], f"P0 {v}", Rw[("P0", v)],
                          f"inversion gate vs ungated, base sizing; {tm[v]}", None))
            specs.append(("secondary", "E3", f"P2 {v}", Rw[("P2", v)], f"P0 {v}", Rw[("P0", v)],
                          f"calendar spread vs short f30; {tm[v]}", None))
            specs.append(("secondary", "R2", f"P4 {v}", Rw[("P4", v)], f"P1 {v}", Rw[("P1", v)],
                          f"PDV gate vs inversion gate; {tm[v]}", None))
            specs.append(("secondary", "R2", f"P4 {v}", Rw[("P4", v)], f"P0 {v}", Rw[("P0", v)],
                          f"PDV gate vs ungated; {tm[v]}", None))
            for vv in ("V1", "V2", "V3", "V4"):
                specs.append(("secondary", "R2 variant", f"{vv} {v}", Rw[(vv, v)], f"P1 {v}", Rw[("P1", v)],
                              f"variant vs P1; {tm[v]}", None))
                specs.append(("secondary", "R2 variant", f"{vv} {v}", Rw[(vv, v)], f"P4 {v}", Rw[("P4", v)],
                              f"variant vs P4; {tm[v]}", None))
            for p in PORTFOLIOS_D2:
                specs.append(("secondary", "benchmark", f"{p} {v}", Rw[(p, v)], "SPY", spy[idx],
                              f"SPY buy-and-hold; {tm[v]}", None))
                if has_s1.any():
                    specs.append(("secondary", "benchmark", f"{p} {v}", Rw[(p, v)], "S1 sample",
                                  np.nan_to_num(s1["ret"][idx]), f"S1 sample on common dates; {tm[v]}", has_s1))
        for p in PORTFOLIOS_D2:
            specs.append(("secondary", "T4", f"{p} delay1", Rw[(p, "delay1")], f"{p} base", Rw[(p, "base")],
                          "one-session delay vs base", None))
            specs.append(("secondary", "DT4", f"{p} published", Rw[(p, "published")], f"{p} base", Rw[(p, "base")],
                          "published f30w_ret/f90w_ret throughout vs reconstructed", None))
        for tier, cid, na, a, nb, b, note, mask in specs:
            if mask is not None:
                a, b = a[mask], b[mask]
            row = compare(na, a, nb, b, wname, note)
            ci = bs.paired_ci(a, b, boot_idx(len(a)), bcfg.ci)
            comps.append({"tier": tier, "id": cid, **row, **{k: float(x) if isinstance(x, (float, np.floating)) else x
                                                              for k, x in ci.items()},
                          "boot_n_days": len(a), "boot_mean_block": bcfg.mean_block,
                          "boot_resamples": bcfg.n_resamples, "boot_seed": bcfg.seed})
        # ---- H-f pre-registered pitch test
        hf_rows += hf_test(Rw, boot_idx(len(idx)), wname, bcfg)
        # ---- E4 turnover and costs
        s1_tt = np.nanmean(s1["to_tgt"][idx]) * ANN if has_s1.all() else np.nan
        s1_td = np.nanmean(s1["to_dad"][idx]) * ANN if has_s1.all() else np.nan
        for p in PORTFOLIOS_D2:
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
        # ---- per-leg attribution
        yrs = pd.DatetimeIndex(d_w).year
        for p in PORTFOLIOS_D2:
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
        write_daily(outdir, wname, idx, res, s1, mvc)

    mt = lab(pd.DataFrame(metrics))
    mt.to_csv(outdir / "metrics.csv", index=False, float_format="%.8f")
    cp = pd.DataFrame(comps)
    cp.to_csv(outdir / "comparisons.csv", index=False, float_format="%.8f")
    hf = pd.DataFrame(hf_rows)
    hf.to_csv(outdir / "hf_pitch_test.csv", index=False, float_format="%.8f")
    tc = lab(pd.DataFrame(tc_rows))
    tc.to_csv(outdir / "turnover_costs.csv", index=False, float_format="%.8f")
    pd.DataFrame(warm).to_csv(outdir / "windows_warmup.csv", index=False)
    at = pd.DataFrame(attr_rows)
    at.to_csv(outdir / "leg_attribution_annual.csv", index=False, float_format="%.10f")
    rl = pd.DataFrame(sig["log"])
    rl.to_csv(outdir / "refit_log.csv", index=False, float_format="%.10f")
    wlo, whi = list(windows.values())[0]
    rows_ = widx(wlo, whi)
    ann = {f"{p} {v}": ser[(p, v)]["ret"][rows_] for p in PORTFOLIOS_D2 for v in VARIANTS}
    ann["SPY"], ann["S1 sample"] = spy[rows_], s1["ret"][rows_]
    ar = pd.DataFrame(ann).groupby(pd.DatetimeIndex(dates[rows_]).year).apply(lambda g: (1 + g).prod(min_count=1) - 1)
    ar.index.name = "year"
    ar.to_csv(outdir / "annual_returns.csv", float_format="%.8f")
    eps = {}
    for fname, lo, hi in EPISODES[mode]:
        eps[fname] = episode(res, lo, hi)
        eps[fname].to_csv(outdir / fname, index=False, float_format="%.10f")
    fl = flagship_table(flagship, mt, cp, hf, tc)
    fl.to_csv(outdir / "flagship.csv", index=False, float_format="%.8f")
    sl = hand_slice(res, widx(wlo, whi))
    sl.to_csv(outdir / "hand_check_slice.csv", index=False, float_format="%.10f")
    bsl = boot_slice(res, widx(wlo, whi), boot_idx(len(widx(wlo, whi))))
    bsl.to_csv(outdir / "bootstrap_hand_slice.csv", index=False, float_format="%.10f")

    # ---------------------------------------------------------------- checks
    from strategy import checks_d2
    ck = []
    ck.append(("interpreter is the shared course interpreter", Path(sys.executable) == SHARED_PY or
               Path(sys.executable).resolve() == SHARED_PY.resolve(), sys.executable))
    ck += checks_d2.truncation(rinfo, end, dates, rl, LAST_REFIT[mode], s1)
    ck += checks_d2.v3_frozen(res, pcfg)
    ck += checks_d2.internal(res, cfg)
    ck += bs.self_tests(bcfg)
    ck += checks_d2.outputs(cp, mt, mvc, at, sl, bsl, hf, flagship, bcfg)
    eq = None
    if mode == "validation":
        eq, eck = checks_d2.equality_vs_d1(outdir, mt, hf)
        eq.to_csv(outdir / "equality_vs_d1.csv", index=False)
        ck += eck
        ck += checks_d2.refusals(sys.modules[__name__])
        if reproduce:
            ck.append(reproduce_d1c())
    h1 = sha256(INPUT)
    ck.append(("input workbook unchanged by the run", h1 == h0 == EXPECTED_SHA256, f"sha256 after run {h1}"))
    if mode == "validation":   # write the other checks first so the scan sees this run's unit_checks.csv
        pd.DataFrame(ck, columns=["check", "passed", "detail"]).to_csv(outdir / "unit_checks.csv", index=False)
        ck.append(checks_d2.no_heldout_cells(outdir))
    ckdf = pd.DataFrame(ck, columns=["check", "passed", "detail"])
    ckdf.to_csv(outdir / "unit_checks.csv", index=False)
    n_fail = int((~ckdf["passed"].astype(bool)).sum())
    log.append(f"unit checks: {len(ckdf) - n_fail}/{len(ckdf)} passed")
    for _, r in ckdf.iterrows():
        log.append(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['check']}: {r['detail']}")
    log.append(f"runtime_seconds: {time.time() - t0:.1f}")
    files = sorted(set([p.name for p in outdir.iterdir() if p.is_file()] + ["NOTES.md", "run_log.txt", "config.json"]))
    log.append("outputs: " + ", ".join(files))
    cmd = RUN_CMD + (" --window validation --outdir project/results/D2a_smoke" + (" --reproduce-d1" if reproduce else "")
                     if mode == "validation" else f" --window heldout --unlock-heldout --flagship {flagship} --outdir <dir>")
    (outdir / "config.json").write_text(json.dumps({
        "mode": mode, "command": cmd, "config": cfg.as_dict(), "pdv_config": pcfg.as_dict(),
        "bootstrap": {**bcfg.as_dict(), "method": "Politis-Romano stationary bootstrap, geometric blocks, wrap-around, "
                      "paired indices on common dates; percentile CI"},
        "flagship_H_d": flagship, "H_d_line": hd_line, "spec_sha256": spec_sha,
        "windows_return_rows": windows, "data_end": end, "rows_parsed": rinfo["rows_parsed"],
        "last_refit_expected": LAST_REFIT[mode], "v3_freeze_refit_year": pcfg.v3_freeze_refit_year,
        "input": str(INPUT.relative_to(PROJECT.parent)), "sheet": SHEET, "input_sha256": h0,
        "s1_series": "project/results/S1/sample_returns.csv", "portfolios": list(PORTFOLIOS_D2),
        "turnover_basis": TURNOVER_LABEL, "primary_comparisons": ["H-b(1) P1 base vs P0 base matched-vol to P1",
                                                                  "H-b(2) P2 base vs P1 base"]}, indent=2))
    (outdir / "run_log.txt").write_text("\n".join(log) + "\n")
    write_notes(outdir, mode, cfg, pcfg, bcfg, flagship, hd_line, mt, cp, hf, tc, at, fl, eps, ckdf, sl, eq, files,
                h0, cmd)
    print("\n".join(log))
    return 0 if n_fail == 0 else 1


# ---------------------------------------------------------------------------------------------- pieces

def hf_test(Rw: dict, ix: np.ndarray, wname: str, bcfg) -> list:
    """H-f: D = (S(P1 base) - S(P1 delay)) - (S(P2 base) - S(P2 delay)); one index matrix for all four series.
    Companion: same statistic on the annualized arithmetic return (does not change the verdict)."""
    four = [Rw[("P1", "base")], Rw[("P1", "delay1")], Rw[("P2", "base")], Rw[("P2", "delay1")]]
    lo_q, hi_q = 100 * (1 - bcfg.ci) / 2, 100 * (1 + bcfg.ci) / 2
    out = []
    for stat, f in (("sharpe_rf0", bs.sharpe_rows), ("ann_return_arith", lambda X: X.mean(axis=1) * ANN)):
        pt = [float(f(x[None, :])[0]) for x in four]
        Dpt = (pt[0] - pt[1]) - (pt[2] - pt[3])
        Db = np.empty(len(ix))
        for c0 in range(0, len(ix), 2000):
            k = ix[c0:c0 + 2000]
            S = [f(x[k]) for x in four]               # same resampled indices for all four series
            Db[c0:c0 + 2000] = (S[0] - S[1]) - (S[2] - S[3])
        ok = np.isfinite(Db)
        lo, hi = float(np.percentile(Db[ok], lo_q)), float(np.percentile(Db[ok], hi_q))
        if stat == "sharpe_rf0":
            verdict = ("supported" if Dpt > 0 and lo > 0 else
                       "directionally consistent, not significant" if Dpt > 0 else "not supported")
            role = "test statistic (verdict)"
        else:
            verdict = "n/a (companion; does not change the verdict)"
            role = "companion statistic"
        out.append({"label": HF_LABEL, "window": wname, "statistic": stat, "role": role,
                    "P1_base": pt[0], "P1_delay1": pt[1], "P2_base": pt[2], "P2_delay1": pt[3],
                    "delta_P1_base_minus_delay": pt[0] - pt[1], "delta_P2_base_minus_delay": pt[2] - pt[3],
                    "D_point": Dpt, "D_ci_lo": lo, "D_ci_hi": hi, "D_boot_mean": float(Db[ok].mean()),
                    "D_share_resamples_gt0": float(np.mean(Db[ok] > 0)), "n_undefined_resamples": int((~ok).sum()),
                    "verdict": verdict, "n_days": len(four[0]), "boot_mean_block": bcfg.mean_block,
                    "boot_resamples": bcfg.n_resamples, "boot_seed": bcfg.seed, "ci_level": bcfg.ci})
    return out


def flagship_table(flagship, mt, cp, hf, tc) -> pd.DataFrame:
    """H-d flagship section: metrics, turnover/costs, every comparison involving it, and the H-f result."""
    if flagship is None:
        return pd.DataFrame([{"section": "flagship", "item": "H-d not set", "value": "PENDING"}])
    rows = []
    for _, r in mt[mt["portfolio"] == flagship].iterrows():
        rows.append({"section": "metrics", "item": r["series"], "window": r["window"],
                     "ann_return_arith": r["ann_return_arith"], "ann_vol": r["ann_vol"], "sharpe_rf0": r["sharpe_rf0"],
                     "max_drawdown": r["max_drawdown"], "turnover_proxy_drift_adj_annual": r["turnover_proxy_drift_adj_annual"]})
    for _, r in tc[(tc["portfolio"] == flagship)].iterrows():
        rows.append({"section": "turnover_costs", "item": f"{flagship} {r['variant']}", "window": r["window"],
                     "sharpe_0bp": r["sharpe_0bp_dadj_proxy"], "sharpe_5bp": r["sharpe_5bp_dadj_proxy"],
                     "sharpe_10bp": r["sharpe_10bp_dadj_proxy"],
                     "turnover_proxy_drift_adj_annual": r["turnover_proxy_drift_adj_annual"]})
    sel = cp["comparison"].str.contains(rf"\b{flagship}\b")
    for _, r in cp[sel].iterrows():
        rows.append({"section": f"comparison ({r['tier']})", "item": r["comparison"], "window": r["window"],
                     "diff_sharpe": r["diff_sharpe"], "sharpe_diff_ci_lo": r["sharpe_diff_ci_lo"],
                     "sharpe_diff_ci_hi": r["sharpe_diff_ci_hi"], "mdd_diff_point": r["mdd_diff_point"],
                     "mdd_diff_ci_lo": r["mdd_diff_ci_lo"], "mdd_diff_ci_hi": r["mdd_diff_ci_hi"]})
    for _, r in hf.iterrows():
        rows.append({"section": HF_LABEL, "item": r["statistic"], "window": r["window"], "D_point": r["D_point"],
                     "D_ci_lo": r["D_ci_lo"], "D_ci_hi": r["D_ci_hi"], "verdict": r["verdict"]})
    df = pd.DataFrame(rows)
    df.insert(0, "flagship_H_d", flagship)
    df["turnover_basis"] = TURNOVER_LABEL
    return df


def write_daily(outdir: Path, wname: str, idx: np.ndarray, res: dict, s1: dict, mvc: dict):
    """Long file (D1c layout plus P2) and one wide paired file on the window's common dates."""
    m, ser, sims, G = res["m"], res["series"], res["sims"], res["gates"]
    dates = m.dates
    rows = []
    for p in PORTFOLIOS_D2:
        for v, (dv, lag) in VARIANTS.items():
            s, sim = ser[(p, v)], sims[(p, dv)]
            dec = idx - lag
            df = pd.DataFrame({"date": dates[idx].astype(str), "decision_date": dates[dec].astype(str),
                               "portfolio": p, "variant": v, "data": dv,
                               "gate_open_at_decision": G[p][dec] if G[p] is not None else True,
                               "decision_action": sim["action"][dec],
                               "w_spy": s["H"][idx, 0], "w_f30": s["H"][idx, 1], "w_f90": s["H"][idx, 2],
                               "target_f30_at_decision": sim["target"][dec, 1],
                               "ret": s["ret"][idx], "turnover_target": s["to_tgt"][idx],
                               "turnover_drift_adj": s["to_dad"][idx]})
            for bp in (5.0, 10.0):
                df[f"ret_net_{bp:g}bp"] = df["ret"] - bp / 1e4 * df["turnover_drift_adj"]
            rows.append(df)
    lab(pd.concat(rows)).to_csv(outdir / f"daily_long_{wname}.csv", index=False, float_format="%.10f")
    R = res["R"]
    w = {"date": dates[idx].astype(str), "spy_ret": R["recon"][idx, 0], "f30w_ret_recon": R["recon"][idx, 1],
         "f90w_ret_recon": R["recon"][idx, 2], "f30w_ret_published": R["pub"][idx, 1],
         "f90w_ret_published": R["pub"][idx, 2], "S1_sample_ret": s1["ret"][idx]}
    for p in PORTFOLIOS_D2:
        for v in VARIANTS:
            s = ser[(p, v)]
            w[f"{p}_{v}_ret"] = s["ret"][idx]
            for k, leg in enumerate(LEGS3):
                w[f"{p}_{v}_w_{leg}"] = s["H"][idx, k]
            w[f"{p}_{v}_turnover_proxy_drift_adj"] = s["to_dad"][idx]
    for v in ("base", "delay1"):
        w[f"P0_{v}_matched_vol_to_P1_ret_EXPOST"] = mvc[(wname, v)] * ser[("P0", v)]["ret"][idx]
    pd.DataFrame(w).to_csv(outdir / f"daily_paired_{wname}.csv", index=False, float_format="%.10f")


def episode(res, lo, hi) -> pd.DataFrame:
    m, sig, G, ser, sims = res["m"], res["sig"], res["gates"], res["series"], res["sims"]
    dates = m.dates
    j = np.where((dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)))[0]
    R = res["R"]["recon"]
    df = pd.DataFrame({"date": dates[j].astype(str), "spy_ret": R[j, 0], "f30w_ret": R[j, 1], "f90w_ret": R[j, 2],
                       "VIX_close": m.vix[j], "RVhat_close": sig["rvhat"][j], "gap_close": sig["gap"][j],
                       "gap_V4_close": sig["gap_v4"][j], "f30_close": m.level["f30"][j], "f60_close": m.level["f60"][j]})
    for p in PORTFOLIOS_D2:
        if G[p] is not None and p != "P0":
            df[f"gate_open_{p}_at_close"] = G[p][j]
    for p in PORTFOLIOS_D2:
        for v in ("base", "delay1"):
            s, sim = ser[(p, v)], sims[(p, "recon")]
            lag = s["lag"]
            pre = f"{p}_{v}_"
            df[pre + "decision_date"] = dates[j - lag].astype(str)
            df[pre + "decision_action"] = sim["action"][j - lag]
            for k, leg in enumerate(LEGS3):
                df[pre + f"w_{leg}"] = s["H"][j, k]
            df[pre + "ret"] = s["ret"][j]
            df[pre + "cum_ret"] = np.cumprod(1 + s["ret"][j]) - 1
    return df


def hand_slice(res, idx) -> pd.DataFrame:
    """Hand-checkable rows (reconstructed data): for P1 and P2, base and delay, the first gate exit / re-entry /
    refresh in the window and the first window row: weights held, leg returns, w . r by hand."""
    m, ser, sims = res["m"], res["series"], res["sims"]
    dates = m.dates
    R = np.nan_to_num(res["R"]["recon"], nan=0.0)
    picks = [(idx[0], "first window return row")]
    for p, act in (("P1", "gate_exit"), ("P1", "reentry"), ("P2", "refresh"), ("P1", "refresh")):
        a = sims[(p, "recon")]["action"]
        c = [t for t in idx - 1 if a[t] == act]
        if c:
            picks.append((c[0] + 1, f"{p} first '{act}' decision in window, base return row"))
    rows = []
    for j, ev in picks:
        for p in ("P1", "P2"):
            for v in ("base", "delay1"):
                s = ser[(p, v)]
                H = s["H"][j]
                rows.append({"return_date": str(dates[j]), "decision_date": str(dates[j - s["lag"]]), "event": ev,
                             "portfolio": p, "variant": v, "decision_action": sims[(p, "recon")]["action"][j - s["lag"]],
                             "w_spy": H[0], "w_f30": H[1], "w_f90": H[2], "spy_ret": R[j, 0], "f30w_ret_used": R[j, 1],
                             "f90w_ret_used": R[j, 2], "ret_engine": s["ret"][j],
                             "ret_by_hand": H[0] * R[j, 0] + H[1] * R[j, 1] + H[2] * R[j, 2]})
    return pd.DataFrame(rows)


def boot_slice(res, idx, ix) -> pd.DataFrame:
    """First 30 positions of bootstrap resample 0: index, the resampled date, and P1/P2 base/delay returns."""
    ser = res["series"]
    dates = res["m"].dates[idx]
    k = ix[0, :30]
    df = pd.DataFrame({"position": np.arange(30), "index_into_window": k, "resampled_return_date": dates[k].astype(str),
                       "new_block": np.r_[True, k[1:] != (k[:-1] + 1) % len(idx)]})
    for p in ("P1", "P2"):
        for v in ("base", "delay1"):
            df[f"{p}_{v}_ret"] = ser[(p, v)]["ret"][idx][k]
    return df


def _hash_dir(d: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.iterdir()) if p.is_file()}


def reproduce_d1c() -> tuple:
    """Rerun run_d1c.py into a temp dir; it reruns run_d1.py and run_d1b.py and byte-compares them with results/D1 and
    results/D1b itself (a unit check in its unit_checks.csv). Compare every D1c file except run_log.txt."""
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "D1c"
        p = subprocess.run([sys.executable, "-B", str(here / "run_d1c.py"), "--outdir", str(out)],
                           capture_output=True, text=True, cwd=str(PROJECT.parent))
        a, b = _hash_dir(D1C_OUT), _hash_dir(out) if out.exists() else {}
        a.pop("run_log.txt", None)
        b.pop("run_log.txt", None)
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        uc = pd.read_csv(out / "unit_checks.csv") if (out / "unit_checks.csv").exists() else pd.DataFrame()
        r = uc[uc["check"].str.startswith("D1 and D1b reproduction")] if len(uc) else uc
        d1_ok = bool(len(r) == 1 and str(r["passed"].iloc[0]) == "True")
        det = r["detail"].iloc[0] if len(r) else "n/a"
    ok = p.returncode == 0 and not diff and d1_ok
    return ("D1/D1b/D1c reproduction: run_d1c.py rerun into a temp dir (exit 0), every results/D1c file byte-identical "
            "except run_log.txt; its own check reruns run_d1.py/run_d1b.py and finds results/D1, D1b byte-identical",
            ok, f"run_d1c exit {p.returncode}; D1c files compared {len(a)}, differing {diff}; D1/D1b: {det}")


def write_notes(outdir, mode, cfg, pcfg, bcfg, flagship, hd_line, mt, cp, hf, tc, at, fl, eps, ck, sl, eq, files, h0,
                cmd):
    key = mt[(mt["cost_bp"] == 0) & (mt["variant"].isin(["base", "delay1", "benchmark", "benchmark (partial window)"])
                                     | mt["variant"].str.contains("matched"))][
        ["window", "series", "n_days", "ann_return_arith", "ann_return_geom", "ann_vol", "sharpe_rf0", "max_drawdown",
         "mdd_peak", "mdd_trough", "share_days_invested", "turnover_proxy_drift_adj_annual"]]
    pri = cp[cp["tier"] == "primary"][["window", "id", "comparison", "diff_sharpe", "sharpe_diff_ci_lo",
                                        "sharpe_diff_ci_hi", "mdd_diff_point", "mdd_diff_ci_lo", "mdd_diff_ci_hi",
                                        "diff_ann_arith", "note"]]
    sec = cp[(cp["tier"] == "secondary") & cp["id"].isin(["H-b(1) delay", "H-b(2) delay", "E3", "R2", "T4",
                                                          "H-b(1) net 5bp", "H-b(1) net 10bp", "H-b(2) net 5bp",
                                                          "H-b(2) net 10bp"])][
        ["window", "id", "comparison", "diff_sharpe", "sharpe_diff_ci_lo", "sharpe_diff_ci_hi", "mdd_diff_point",
         "mdd_diff_ci_lo", "mdd_diff_ci_hi"]]
    hfs = hf[["window", "statistic", "role", "P1_base", "P1_delay1", "P2_base", "P2_delay1", "delta_P1_base_minus_delay",
              "delta_P2_base_minus_delay", "D_point", "D_ci_lo", "D_ci_hi", "verdict"]]
    tcs = tc[tc["variant"].isin(["base", "delay1"])][["window", "portfolio", "variant", "turnover_proxy_target_annual",
                                                      "turnover_proxy_drift_adj_annual", "sharpe_0bp_dadj_proxy",
                                                      "sharpe_5bp_dadj_proxy", "sharpe_10bp_dadj_proxy"]]
    att = at[(at["variant"] == "base") & (at["year"] == "window_total")][
        ["window", "portfolio", "contrib_f30", "contrib_spy", "contrib_f90", "portfolio_compounded_ret"]]
    epx = []
    for fname, df in eps.items():
        cols = ["date", "VIX_close", "f30_close", "f60_close"] + [f"{p}_{v}_cum_ret" for p in ("P0", "P1", "P2", "P4")
                                                                  for v in ("base", "delay1")]
        epx.append(f"### `{fname}` (cumulative returns)\n\n" + _md(df[cols].rename(
            columns=lambda c: c.replace("_cum_ret", "_cum")), ".5f"))
    eqs = "" if eq is None else ("## Equality with results/D1c and results/D1b (validation)\n\n" + _md(eq, ".3e") + "\n")
    lock = ("**Validation smoke test.** Inputs are cut at 2018-12-31 before parsing; no held-out row is read, and "
            "the held-out mode was not run." if mode == "validation" else
            "**HELD-OUT RUN (H-a single run).** No parameter, rule or code change may follow it.")
    txt = f"""# D2a held-out driver output ({mode} mode)

Generated by `project/src/strategy/run_d2.py`. Do not edit by hand. {lock}

## Rerun command

```
{cmd}
```

The held-out command (run once, not run here) is
`{RUN_CMD} --window heldout --unlock-heldout --flagship {flagship} --outdir project/results/D2`.

## Inputs and configuration
- Input `project/project.data.xlsx` (sheet `project.data`), SHA-256 `{h0}`, re-hashed after the run.
- Engine (D1b/D1c, unchanged): `{json.dumps(cfg.as_dict())}`.
- PDV (D1c, unchanged): `{json.dumps(pcfg.as_dict())}`.
- H-c bootstrap: `{json.dumps(bcfg.as_dict())}`. Politis-Romano stationary bootstrap: geometric block lengths with
  mean {bcfg.mean_block:g}, wrap-around, and one index matrix shared by both series of a comparison (paired), on
  common dates. 95% percentile CIs.
- H-d flagship from SPEC: **{flagship}**. SPEC line: `{hd_line.strip()}`.

## Interpretations (flagged)
1. **Matched volatility (H-b(1)).** P0 is scaled by a constant c = sd(P1)/sd(P0) on the window's return rows, for
   base and delay timing separately. This is ex-post. c is held fixed across bootstrap resamples, so the Sharpe
   difference CI is the same as for unscaled P0 (Sharpe is scale-invariant). Only the drawdown CI depends on c.
2. **Primary vs secondary.** Only H-b(1) and H-b(2) at base timing and 0 bp are labelled `primary`. Their delay
   and 5/10 bp versions, and every other comparison, are `secondary`.
3. **MDD difference** = MDD(a) - MDD(b), with MDD negative, so a positive value means a has the shallower drawdown.
4. **Costs (H-e)** are charged on drift-adjusted turnover, as in D1b/D1c: {TURNOVER_LABEL}.
5. **Calendar.** The F1-expiry count and week-end flags use the truncated calendar, so no date after the data end
   is read. In validation mode this changes only the 2018-12-31 week-end flag, which affects the weight decided at
   2018-12-31 and earned in 2019. That weight is never reported. Equality with D1c/D1b is checked below.
6. **S1 comparisons** use common dates where the S1 series exists.
7. **H-f** uses the window's index matrix (same seed) for all four series. The arithmetic-return statistic is a
   companion only.

## Pre-registered pitch test (H-f), separate from the H-b primary comparisons

{_md(hfs, ".5f")}

## H-b primary comparisons (bootstrap 95% CIs)

{_md(pri, ".5f")}

## Selected secondary comparisons

{_md(sec, ".5f")}

All comparisons, including V1-V4, SPY, S1 and DT4, are in `comparisons.csv` (column `tier`).

## Headline metrics (zero cost, reconstructed data)

{_md(key, ".5f")}

## Turnover and costs: {TURNOVER_LABEL}

{_md(tcs, ".5f")}

## Per-leg attribution (base, window totals)

{_md(att, ".6f")}

## Flagship (H-d: {flagship})

See `flagship.csv`: metrics, costs, every comparison involving {flagship} with CIs, and the H-f result.

## Episodes

{chr(10).join(epx)}

## Hand-check slice

`ret_by_hand = w_spy*spy_ret + w_f30*f30w_ret_used + w_f90*f90w_ret_used`. `bootstrap_hand_slice.csv` shows the
first 30 positions of resample 0.

{_md(sl, ".8f")}

{eqs}
## Unit checks

{_md(ck, "")}

## Output files
{chr(10).join(f"- `{f}`" for f in files)}
"""
    (outdir / "NOTES.md").write_text(txt)


if __name__ == "__main__":
    sys.exit(main())

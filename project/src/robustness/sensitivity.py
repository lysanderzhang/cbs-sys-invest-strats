"""D3: one-factor-at-a-time sensitivity of P2 (D1b engine), design + validation only. See
results/D3_sensitivity/PROTOCOL.md. Descriptive; no recommendation.

    $HOME/.venvs/sys-inv/bin/python project/src/robustness/sensitivity.py
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import platform  # noqa: E402
from dataclasses import fields, replace  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # project/src

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy.config import (ANN, D1_DATA_END, EXPECTED_SHA256, INPUT, PROJECT, SHEET, WINDOWS_D1,  # noqa: E402
                             ConfigD1b)
from strategy.data import (REQUIRED, last_trading_day_of_week, sha256, trading_days_to_f1,  # noqa: E402
                           treat_leg, Market)
from strategy.engine import (held_weights, portfolio_returns, refresh_schedule, simulate_weekly,  # noqa: E402
                             turnover)
from strategy.metrics import stats  # noqa: E402
from strategy.pipeline import run as pipeline_run  # noqa: E402

OUT = PROJECT / "results" / "D3_sensitivity"
D1B = PROJECT / "results" / "D1b"
CMD = "$HOME/.venvs/sys-inv/bin/python project/src/robustness/sensitivity.py"
TOL = 1e-12

# (parameter, value, config overrides, schedule)
VARIANTS = [
    ("baseline", "base", {}, "weekly"),
    ("beta_h_window", 63, {"beta_window": 63}, "weekly"),
    ("beta_h_window", 252, {"beta_window": 252, "warmup_returns": 252}, "weekly"),
    ("sigma_window", 21, {"vol_window": 21}, "weekly"),
    ("sigma_window", 126, {"vol_window": 126}, "weekly"),
    ("cap_f30", 0.15, {"cap_f30": 0.15}, "weekly"),
    ("cap_f30", 0.35, {"cap_f30": 0.35}, "weekly"),
    ("vol_target", 0.08, {"vol_target": 0.08}, "weekly"),
    ("vol_target", 0.12, {"vol_target": 0.12}, "weekly"),
    ("refresh", "daily", {}, "daily"),
    ("refresh", "biweekly", {}, "biweekly"),
]


def vname(p, v):
    return "baseline" if p == "baseline" else f"{p}={v}"


def schedule(kind, week_end, tdte, cfg, anchor_row):
    n = len(week_end)
    td = np.asarray(tdte[:n])
    skip_zone = (td >= 1) & (td <= cfg.expiry_skip_tdays)
    if kind == "weekly":
        return refresh_schedule(week_end, tdte, cfg)
    if kind == "daily":
        base = np.ones(n, bool)
    elif kind == "biweekly":
        base = np.zeros(n, bool)
        we = np.where(week_end & (np.arange(n) > anchor_row))[0]
        base[we[::2]] = True          # slots 1,3,5,... counted over all week-ends after warm-up
    else:
        raise ValueError(kind)
    skipped = base & skip_zone
    return base & ~skipped, skipped


def run_p2(m, R, cfg, refresh, skipped):
    s = simulate_weekly(R[:, 1], R[:, 2], m.spy_ret, m.level["f30"], m.level["f60"], "P2", cfg, refresh, skipped)
    H = held_weights(s["W"], 1)
    rp = portfolio_returns(H, R)
    tt, td = turnover(H, R, rp)
    return {"sim": s, "H": H, "ret": rp, "to_dad": td, "first_ret": cfg.warmup_returns + 1}


def window_rows(dates, lo, hi, first_ret):
    sel = (dates >= np.datetime64(lo)) & (dates <= np.datetime64(hi)) & (np.arange(len(dates)) >= first_ret)
    return np.where(sel)[0]


def caps(r, cfg, idx):
    H, s = r["H"], r["sim"]
    inv = H[idx, 1] != 0
    days = float(np.mean(np.abs(np.abs(H[idx[inv], 1]) - cfg.cap_f30) <= TOL)) if inv.any() else np.nan
    dec = idx - 1
    d = dec[s["action"][dec] == "refresh"]
    n = len(d)
    if n == 0:
        return days, np.nan, np.nan, 0
    scl = s["cap_scale"][d] < 1
    f30b = scl & (np.abs(np.abs(s["target"][d, 1]) - cfg.cap_f30) <= TOL)
    grb = scl & ~f30b
    assert np.allclose(np.abs(s["target"][d[grb]]).sum(axis=1), cfg.cap_gross, atol=1e-9)
    return days, float(f30b.mean()), float(grb.mean()), n


def main() -> int:
    log = [f"run_start_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
           f"command: {CMD}", f"python: {sys.executable} ({platform.python_version()}); numpy {np.__version__}; pandas {pd.__version__}"]
    assert (OUT / "PROTOCOL.md").exists()
    h = sha256(INPUT)
    log.append(f"input: project/project.data.xlsx sheet {SHEET}; sha256 {h} ({'MATCH' if h == EXPECTED_SHA256 else 'MISMATCH'})")
    assert h == EXPECTED_SHA256
    # The verified workbook has 3,021 observations through the validation cutoff.
    # Stream only that prefix. No subsequent calendar rows enter the schedule.
    from itertools import islice
    from openpyxl import load_workbook

    book = load_workbook(INPUT, read_only=True, data_only=True)
    try:
        rows = book[SHEET].values
        columns = next(rows)
        raw = pd.DataFrame(islice(rows, 3021), columns=columns)[REQUIRED].copy()
    finally:
        book.close()
    raw["Date"] = pd.to_datetime(raw["Date"])
    assert raw.Date.is_monotonic_increasing and raw.Date.is_unique
    assert len(raw) == 3021 and raw.Date.iloc[-1] == pd.Timestamp(D1_DATA_END)
    for col in REQUIRED:
        if col != "Date" and not col.endswith("x"):
            raw[col] = pd.to_numeric(raw[col], errors="coerce")
    tdte = trading_days_to_f1(raw.Date.values, raw.F1x.values)
    week_end = last_trading_day_of_week(raw.Date.values)
    week_end[-1] = False  # Monday cutoff, with no eligible next return.
    log.append(f"data truncated at {D1_DATA_END}: {len(raw)} rows {raw['Date'].iloc[0].date()}..{raw['Date'].iloc[-1].date()}; max date asserted <= {D1_DATA_END}")

    base_cfg = ConfigD1b()
    m = Market(raw, tdte, base_cfg)
    n, dates = m.n, m.dates
    r30b, _, _, _ = treat_leg(m, "f30")
    r90b, _, _, _ = treat_leg(m, "f90")
    R = np.column_stack([m.spy_ret, r30b, r90b])
    anchor = base_cfg.warmup_returns

    runs, cfgs = {}, {}
    names = [vname(p, v) for p, v, _, _ in VARIANTS]
    for (p, v, ov, kind), nm in zip(VARIANTS, names):
        cfg = replace(base_cfg, **ov)
        changed = {f.name for f in fields(cfg) if getattr(cfg, f.name) != getattr(base_cfg, f.name)}
        assert changed == set(ov), (nm, changed)
        assert nm == "baseline" or len(changed) == 1 or nm == "beta_h_window=252" or kind != "weekly", nm
        assert (len(changed) == 0) == (nm == "baseline" or kind != "weekly")
        ref, skp = schedule(kind, week_end, m.tdte, cfg, anchor)
        runs[nm] = run_p2(m, R, cfg, ref, skp)
        cfgs[nm] = (cfg, kind, ref, skp, changed)
        log.append(f"{nm}: changed config fields {sorted(changed)}; schedule {kind}: {int(ref.sum())} refresh, {int(skp.sum())} skipped; first return row {cfg.warmup_returns + 1} ({dates[cfg.warmup_returns + 1]})")
    # schedule sanity: weekly == baseline arrays; biweekly subset of weekly week-ends
    assert (cfgs["refresh=biweekly"][2] & ~week_end).sum() == 0 and cfgs["refresh=daily"][2].sum() > cfgs["baseline"][2].sum()

    # ---- baseline reproduction gate
    ref_res = pipeline_run(raw, tdte, base_cfg, week_end)
    ps = ref_res["series"][("P2", "base")]
    b = runs["baseline"]
    exact = {"ret": float(np.abs(ps["ret"] - b["ret"]).max()), "H": float(np.abs(ps["H"] - b["H"]).max()),
             "to_dad": float(np.abs(ps["to_dad"] - b["to_dad"]).max())}
    log.append(f"in-memory pipeline.run P2/base/recon vs script baseline max abs diff: {exact}")
    assert max(exact.values()) == 0.0, exact
    mt = pd.read_csv(D1B / "metrics.csv")
    rep_rows, gate_ok = [], True
    first_ret = base_cfg.warmup_returns + 1
    for w, (lo, hi) in WINDOWS_D1.items():
        idx = window_rows(dates, lo, hi, first_ret)
        d = pd.read_csv(D1B / f"daily_returns_weights_{w}.csv")
        d = d[(d.portfolio == "P2") & (d.variant == "base") & (d.data == "recon")].reset_index(drop=True)
        assert len(d) == len(idx) and (d["date"].values == dates[idx].astype(str)).all()
        mine = {"ret": b["ret"][idx], "w_spy": b["H"][idx, 0], "w_f30": b["H"][idx, 1], "w_f90": b["H"][idx, 2]}
        for c, x in mine.items():
            raw_diff = float(np.abs(d[c].values - x).max())
            rnd_diff = float(np.abs(d[c].values - np.round(x, 10)).max())
            ok = rnd_diff <= TOL
            gate_ok &= ok
            rep_rows.append({"window": w, "check": f"daily {c} (CSV 10dp)", "max_abs_diff_raw": raw_diff,
                             "max_abs_diff_at_file_precision": rnd_diff, "threshold": TOL, "pass": ok})
        st = stats("x", b["ret"][idx], dates[idx], "s", None, None, None, b["to_dad"][idx])
        row = mt[(mt.series == "P2 base") & (mt.window == w)].iloc[0]
        for c, k in [("ann_return_arith", "ann_return_arith"), ("ann_vol", "ann_vol"), ("sharpe_rf0", "sharpe_rf0"),
                     ("max_drawdown", "max_drawdown"), ("turnover_proxy_drift_adj_annual", "turnover_drift_adj_annual"),
                     ("n_days", "n_days")]:
            raw_diff = abs(float(row[c]) - float(st[k]))
            rnd_diff = abs(float(row[c]) - round(float(st[k]), 8))
            ok = rnd_diff <= 1e-9
            gate_ok &= ok
            rep_rows.append({"window": w, "check": f"metrics {c} (CSV 8dp)", "max_abs_diff_raw": raw_diff,
                             "max_abs_diff_at_file_precision": rnd_diff, "threshold": 1e-9, "pass": ok,
                             "native_value": float(st[k])})
        rep_rows.append({"window": w, "check": "native window", "native_start": str(dates[idx[0]]), "native_end": str(dates[idx[-1]]),
                         "native_n_days": len(idx), "pass": True})
    rep_rows.append({"window": "all", "check": "in-memory pipeline.run exact (ret, H, turnover)",
                     "max_abs_diff_raw": max(exact.values()), "max_abs_diff_at_file_precision": max(exact.values()),
                     "threshold": 0.0, "pass": True})
    pd.DataFrame(rep_rows).to_csv(OUT / "baseline_reproduction.csv", index=False, float_format="%.6g")
    log.append(f"baseline reproduction gate: {'PASS' if gate_ok else 'FAIL'}")
    if not gate_ok:
        (OUT / "run_log.txt").write_text("\n".join(log) + "\n")
        print("BASELINE REPRODUCTION FAILED", file=sys.stderr)
        return 1

    # ---- common dates and table
    common_first = max(c[0].warmup_returns for c in cfgs.values()) + 1
    log.append(f"common first return row {common_first} ({dates[common_first]})")
    rows, daily = [], []
    for w, (lo, hi) in WINDOWS_D1.items():
        idxs = {nm: window_rows(dates, lo, hi, common_first) for nm in names}
        ref_idx = idxs["baseline"]
        assert all(np.array_equal(i, ref_idx) for i in idxs.values())
        assert all(np.array_equal(dates[ref_idx], dates[i]) for i in idxs.values())
        assert dates[ref_idx].max() <= np.datetime64(D1_DATA_END)
        log.append(f"common dates {w}: {dates[ref_idx[0]]}..{dates[ref_idx[-1]]}, n={len(ref_idx)} (identical across {len(names)} variants)")
        idx = ref_idx
        for (p, v, ov, kind), nm in zip(VARIANTS, names):
            r, (cfg, *_ ) = runs[nm], cfgs[nm]
            st = stats(nm, r["ret"][idx], dates[idx], "start", None, None, None, r["to_dad"][idx])
            cd, cr, cg, nref = caps(r, cfg, idx)
            rows.append({"parameter": p, "value": v, "is_baseline": nm == "baseline", "window": w, "n_days": st["n_days"],
                         "start": st["start"], "end": st["end"], "ann_ret": st["ann_return_arith"], "ann_vol": st["ann_vol"],
                         "sharpe": st["sharpe_rf0"], "mdd": st["max_drawdown"], "turnover_ann": st["turnover_drift_adj_annual"],
                         "cap_f30_days_share": cd, "cap_f30_refresh_share": cr, "cap_gross_refresh_share": cg,
                         "n_refresh": nref})
            daily.append(pd.DataFrame({"date": dates[idx].astype(str), "window": w, "variant": nm, "ret": r["ret"][idx],
                                       "w_f30": r["H"][idx, 1], "w_f90": r["H"][idx, 2], "w_spy": r["H"][idx, 0]}))
    tab = pd.DataFrame(rows)
    assert (tab.groupby("window").size() == 11).all()
    pd.concat(daily).to_csv(OUT / "daily_returns_variants.csv", index=False, float_format="%.12f")
    tab.to_csv(OUT / "sensitivity_table.csv", index=False, float_format="%.10g")
    cj = {"command": CMD, "input_sha256": h, "data_end": D1_DATA_END, "windows": WINDOWS_D1, "base_config": base_cfg.as_dict(),
          "common_first_return_row": int(common_first), "biweekly_anchor_row": int(anchor),
          "variants": {nm: {"parameter": p, "value": v, "config_overrides": ov, "schedule": kind,
                            "changed_fields": sorted(cfgs[nm][4])}
                       for (p, v, ov, kind), nm in zip(VARIANTS, names)}}
    (OUT / "config.json").write_text(json.dumps(cj, indent=2, default=str))
    log.append("table rows: " + str(len(tab)) + " (11 per window)")
    log.append(f"run_end_utc: {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    (OUT / "run_log.txt").write_text("\n".join(log) + "\n")
    print("\n".join(log))
    return 0


if __name__ == "__main__":
    sys.exit(main())

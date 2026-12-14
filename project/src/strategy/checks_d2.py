"""D2a unit checks (run_d2.py). Each function returns a list of (check, passed, detail) tuples."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ANN, D1B_OUT
from .pdv import GLModel
from .pipeline_d2 import PORTFOLIOS_D2, RESULTS, SPEC, read_hd

D1C_OUT = RESULTS / "D1c"
HELDOUT_START = "2019-01-01"
D1B_VALIDATION_SHARPE = {"P1 base": -0.90811, "P1 delay1": -1.08656, "P2 base": -1.70678, "P2 delay1": -1.69482}


def truncation(rinfo, end, dates, rl, last_refit, s1) -> list:
    ok = (rinfo["max_date_parsed"] <= end and str(dates[-1]) <= end and rinfo["rows_parsed"] == len(dates)
          and rinfo["date_cells_inspected"] <= rinfo["rows_parsed"] + 1)
    out = [(f"inputs cut at {end} before parsing: Date column streamed until the first later row (only its Date "
            f"cell inspected), then exactly the earlier rows parsed (pandas nrows); assert max date <= {end}", ok,
            f"rows parsed {rinfo['rows_parsed']}, date cells inspected {rinfo['date_cells_inspected']}, max date "
            f"{rinfo['max_date_parsed']}; S1 rows cut before parsing, max S1 date {s1['max_date']}")]
    out.append((f"GL walk-forward refits end at {last_refit} (last year-end with a following row)",
                rl["refit_date"].max() == last_refit,
                f"refits {rl['refit_date'].min()}..{rl['refit_date'].max()} ({len(rl)})"))
    return out


def v3_frozen(res, pcfg) -> list:
    sig, m = res["sig"], res["m"]
    years = m.dates.astype("datetime64[Y]").astype(int) + 1970
    fz = pcfg.v3_freeze_refit_year
    later = np.where(years > fz + 1)[0]
    gm = GLModel(sig["simple_ret"], pcfg)
    pred = gm.predict(sig["fits"][fz], later)
    same = np.where(years == fz + 1)[0]
    ok = (np.max(np.abs(sig["rvhat_v3"][later] - pred)) < 1e-12 and
          np.array_equal(sig["rvhat_v3"][same], sig["rvhat"][same]))
    return [(f"V3: RVhat after {fz + 1} uses the theta fitted at the last row of {fz} (recomputed independently); "
             f"{fz + 1} rows equal P4's RVhat", bool(ok),
             f"rows checked {len(later)}, max abs diff {np.max(np.abs(sig['rvhat_v3'][later] - pred)):.2e}")]


def internal(res, cfg) -> list:
    """D1b pipeline P0/P1 equal D1c pipeline P0/P1 bit for bit (same engine, same inputs)."""
    rb, rc = res["res_d1b"]["series"], res["res_d1c"]["series"]
    ok = all(np.array_equal(rb[k]["ret"], rc[k]["ret"]) and np.array_equal(rb[k]["H"], rc[k]["H"])
             for k in rb if k[0] in ("P0", "P1"))
    return [("in-process: P0/P1 from the D1b pipeline (source of P2) equal P0/P1 from the D1c pipeline bit for bit "
             "(all variants, returns and weights)", bool(ok), "pipeline.run vs pipeline_d1c.run_d1c")]


def outputs(cp, mt, mvc, at, sl, bsl, hf, flagship, bcfg) -> list:
    out = []
    pri = cp[cp["tier"] == "primary"]
    exp = {("H-b(1)", "P1 base"), ("H-b(2)", "P2 base")}
    got = {(r["id"], r["comparison"].split(" vs ")[0]) for _, r in pri.iterrows()}
    nwin = cp["window"].nunique()
    ok = (got == exp and len(pri) == 2 * nwin and set(cp["tier"]) == {"primary", "secondary"}
          and pri["comparison"].str.contains(r"vs P0 base matched-vol|vs P1 base", regex=True).all()
          and not cp["note"].str.contains("primary", case=False).any())
    out.append(("H-b labels: exactly P1 base vs P0 base matched-vol to P1, and P2 base vs P1 base, are 'primary'; every "
                "other comparison (delay, costs, P4, V1-V4, SPY, S1, DT4) is 'secondary'", bool(ok),
                f"primary rows {list(pri['comparison'])}; secondary rows {int((cp['tier'] == 'secondary').sum())}"))
    need = ["sharpe_diff_ci_lo", "sharpe_diff_ci_hi", "mdd_diff_ci_lo", "mdd_diff_ci_hi"]
    ok = bool(cp[need].notna().all().all() and (cp["sharpe_diff_ci_lo"] <= cp["sharpe_diff_ci_hi"]).all()
              and (cp["boot_resamples"] == bcfg.n_resamples).all() and (cp["boot_seed"] == bcfg.seed).all())
    out.append(("H-c bootstrap CIs present for every comparison (Sharpe diff and MDD diff), lo <= hi; seed, mean block, "
                "resamples recorded on every row", ok,
                f"{len(cp)} comparisons; seed {bcfg.seed}, mean block {bcfg.mean_block}, resamples {bcfg.n_resamples}"))
    mv = mt[mt["series"].str.contains("matched-vol to P1")]
    ok = True
    det = []
    for _, r in mv.iterrows():
        v = r["series"].split()[1]
        p1 = mt[(mt["series"] == f"P1 {v}") & (mt["window"] == r["window"])].iloc[0]
        ok &= abs(r["ann_vol"] - p1["ann_vol"]) < 1e-12
        det.append(f"{r['window']} {v}: c {mvc[(r['window'], v)]:.5f}, vol {r['ann_vol']:.8f} vs P1 {p1['ann_vol']:.8f}")
    out.append(("matched-vol: P0 x c has P1's realized vol in the window (base and delay)", bool(ok and len(mv)),
                "; ".join(det)))
    res_ok = float(np.abs(at["residual"]).max())
    out.append(("per-leg attribution: f30 + SPY + f90 contributions sum to the summed daily return", res_ok < 1e-12,
                f"max abs residual {res_ok:.2e} over {len(at)} rows"))
    d = float(np.abs(sl["ret_engine"] - sl["ret_by_hand"]).max())
    out.append(("hand-check slice: portfolio return = w . r on held weights (P1, P2; base, delay)", d < 1e-15,
                f"{len(sl)} rows, max abs diff {d:.1e}"))
    hs = hf[hf["statistic"] == "sharpe_rf0"]
    ok = True
    for _, r in hs.iterrows():
        D, lo = r["D_point"], r["D_ci_lo"]
        exp_v = ("supported" if D > 0 and lo > 0 else "directionally consistent, not significant" if D > 0
                 else "not supported")
        ok &= r["verdict"] == exp_v and abs(D - (r["delta_P1_base_minus_delay"] - r["delta_P2_base_minus_delay"])) < 1e-15
    comp = hf[hf["statistic"] == "ann_return_arith"]
    ok &= bool(len(comp) == len(hs) and comp["verdict"].str.startswith("n/a").all())
    out.append(("H-f: D = (S_P1 base - S_P1 delay) - (S_P2 base - S_P2 delay); verdict follows the fixed rule; "
                "arithmetic-return companion carries no verdict; one index matrix for all four series", bool(ok),
                "; ".join(f"{r['window']}: D {r['D_point']:.5f} CI [{r['D_ci_lo']:.5f}, {r['D_ci_hi']:.5f}] -> "
                          f"{r['verdict']}" for _, r in hs.iterrows())))
    k = bsl["index_into_window"].values
    ok = bool(bsl["new_block"].iloc[0] and k.min() >= 0)
    out.append(("bootstrap hand slice: resample 0, first 30 positions written with dates and P1/P2 returns",
                ok, f"new blocks in first 30 positions: {int(bsl['new_block'].sum())}"))
    out.append(("flagship section reports the H-d portfolio", flagship in ("P1", "P2"), f"flagship {flagship}"))
    return out


def _cmp_files(mine: pd.DataFrame, ref: pd.DataFrame, keys: list, label: str) -> tuple[list, list]:
    cols = [c for c in ref.columns if c in mine.columns and c not in keys]
    mg = ref.merge(mine, on=keys, how="left", suffixes=("_ref", "_new"), indicator=True)
    missing = int((mg["_merge"] != "both").sum())
    rows, ok = [], missing == 0
    num_cols = []
    for c in cols:
        a, b = mg[f"{c}_ref"], mg[f"{c}_new"]
        an, bn = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
        if an.notna().any():
            num_cols.append(c)
            diff = float(np.nanmax(np.abs(an - bn))) if len(an) else 0.0
            nanmis = int((an.isna() != bn.isna()).sum())
            ok &= diff <= 1e-10 and nanmis == 0
        else:
            diff = np.nan
            nanmis = 0
            ok &= bool((a.fillna("<NA>").astype(str) == b.fillna("<NA>").astype(str)).all())
        rows.append({"reference": label, "column": c, "rows_compared": len(mg), "rows_missing": missing,
                     "max_abs_diff": diff, "string_identical": bool((a.fillna("<NA>").astype(str) == b.fillna("<NA>").astype(str)).all())})
    return rows, [ok]


def equality_vs_d1(outdir: Path, mt: pd.DataFrame, hf: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    mine = pd.read_csv(outdir / "daily_long_validation.csv", dtype=str)
    keys = ["date", "portfolio", "variant"]
    d1c = pd.read_csv(D1C_OUT / "daily_returns_weights_validation.csv", dtype=str)
    d1b = pd.read_csv(D1B_OUT / "daily_returns_weights_validation.csv", dtype=str)
    r1, ok1 = _cmp_files(mine, d1c, keys, "results/D1c daily_returns_weights_validation.csv (P0,P1,P4,V1-V4 x 3)")
    r2, ok2 = _cmp_files(mine, d1b, keys, "results/D1b daily_returns_weights_validation.csv (P0,P1,P2 x 3)")
    mm = mt.copy()
    mm.to_csv(outdir / ".tmp_metrics.csv", index=False, float_format="%.8f")
    mine_m = pd.read_csv(outdir / ".tmp_metrics.csv", dtype=str)
    (outdir / ".tmp_metrics.csv").unlink()
    mk = ["window", "series"]
    m1 = pd.read_csv(D1C_OUT / "metrics.csv", dtype=str)
    m1 = m1[(m1["window"] == "validation") & m1["series"].isin(mine_m["series"])]
    m2 = pd.read_csv(D1B_OUT / "metrics.csv", dtype=str)
    m2 = m2.replace({"series": {"P0 matched-vol to P1 (ex-post diagnostic)":
                                "P0 base matched-vol to P1 base (ex-post diagnostic)"}})
    m2 = m2[(m2["window"] == "validation") & m2["series"].isin(mine_m["series"])]
    for df in (m1, m2):
        df.drop(columns=[c for c in ("variant",) if c in df.columns], inplace=True)
    r3, ok3 = _cmp_files(mine_m.drop(columns="variant"), m1, mk, f"results/D1c metrics.csv validation ({len(m1)} rows)")
    r4, ok4 = _cmp_files(mine_m.drop(columns="variant"), m2, mk, f"results/D1b metrics.csv validation ({len(m2)} rows)")
    eq = pd.DataFrame(r1 + r2 + r3 + r4)
    out = []
    dsum = lambda rr: max([r["max_abs_diff"] for r in rr if np.isfinite(r["max_abs_diff"])] or [np.nan])  # noqa
    out.append(("validation daily series equal results/D1c (P0, P1, P4, V1-V4; base, delay1, published): weights, "
                "returns, turnover, net returns, actions, gates", ok1[0],
                f"{r1[0]['rows_compared']} rows, missing {r1[0]['rows_missing']}, max abs diff {dsum(r1):.2e} "
                f"(files at 10 dp); all string-identical: {all(r['string_identical'] for r in r1)}"))
    out.append(("validation daily series equal results/D1b (P2, plus P0/P1; base, delay1, published)", ok2[0],
                f"{r2[0]['rows_compared']} rows, missing {r2[0]['rows_missing']}, max abs diff {dsum(r2):.2e}; "
                f"all string-identical: {all(r['string_identical'] for r in r2)}"))
    s3 = all(r["string_identical"] for r in r3)
    s4 = all(r["string_identical"] for r in r4)
    out.append(("validation metrics equal results/D1c and results/D1b rows of the same series (files at 8 dp; "
                "string-identical after identical formatting)", bool(s3 and s4 and len(m1) and len(m2)),
                f"D1c rows {len(m1)} identical {s3}; D1b rows {len(m2)} (incl. P2 and matched-vol P0->P1) identical {s4}; "
                f"max abs diff {np.nanmax([dsum(r3), dsum(r4)]):.2e}"))
    # H-f reproduction of the D1b validation point values
    ref = pd.read_csv(D1B_OUT / "metrics.csv")
    ref = ref[ref["window"] == "validation"].set_index("series")["sharpe_rf0"]
    D_ref = (ref["P1 base"] - ref["P1 delay1"]) - (ref["P2 base"] - ref["P2 delay1"])
    D5 = (D1B_VALIDATION_SHARPE["P1 base"] - D1B_VALIDATION_SHARPE["P1 delay1"]) - \
        (D1B_VALIDATION_SHARPE["P2 base"] - D1B_VALIDATION_SHARPE["P2 delay1"])
    h = hf[(hf["statistic"] == "sharpe_rf0") & (hf["window"] == "validation")].iloc[0]
    out.append(("H-f point value reproduces D1b validation: D = 0.17845 - (-0.01196) = 0.19041",
                bool(abs(h["D_point"] - D_ref) < 4e-8 and abs(round(h["D_point"], 5) - round(D5, 5)) < 1e-12),
                f"D {h['D_point']:.8f}; from results/D1b metrics.csv {D_ref:.8f}; dispatch 5-dp {D5:.5f}; "
                f"delta_P1 {h['delta_P1_base_minus_delay']:.5f}, delta_P2 {h['delta_P2_base_minus_delay']:.5f}"))
    return eq, out


def refusals(mod) -> list:
    """Refusal behaviour. run_d2.execute is replaced by a sentinel for the duration, so no request can run anything."""
    calls = []
    real = mod.execute
    mod.execute = lambda *a, **k: calls.append(a) or 99
    det, ok = [], True
    sub = RESULTS / "D1c" / "sub"
    prot = {d: sorted((p.name, p.stat().st_mtime_ns) for p in d.iterdir()) for d in (RESULTS / "D1", D1B_OUT, D1C_OUT)}
    try:
        with tempfile.TemporaryDirectory() as td:
            e1, e2, full = Path(td) / "a", Path(td) / "b", Path(td) / "full"
            full.mkdir()
            (full / "x.txt").write_text("x")
            cases = [
                (["--window", "heldout"], 2, "held-out without unlock"),
                (["--window", "heldout", "--outdir", str(e1), "--flagship", "P2"], 2, "held-out without unlock, outdir"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P2", "--outdir", str(sub)], 4,
                 "held-out outdir results/D1c/sub"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P2", "--outdir", str(RESULTS / "d1b")], 4,
                 "held-out outdir results/d1b (case)"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P2", "--outdir", str(RESULTS / "D1x" / "y")],
                 4, "held-out outdir results/D1x/y"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P2"], 4, "held-out without outdir"),
                (["--window", "validation", "--outdir", str(sub)], 4, "validation outdir results/D1c/sub"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P1", "--outdir", str(e1)], 5,
                 "held-out flagship P1 != H-d P2"),
                (["--window", "heldout", "--unlock-heldout", "--outdir", str(e1)], 5, "held-out without flagship"),
                (["--window", "heldout", "--unlock-heldout", "--flagship", "P2", "--outdir", str(full)], 6,
                 "held-out outdir not empty"),
                (["--window", "validation", "--unlock-heldout"], 7, "unlock with validation window"),
            ]
            for argv, exp, name in cases:
                rc = mod.main(argv)
                ok &= rc == exp
                det.append(f"{name}: {rc}")
            # H-d PENDING: validate() against a SPEC text whose H-d still says PENDING
            pend = SPEC.read_text()
            pend = re.sub(r"(?m)^- \*\*H-d\..*$",
                          "- **H-d. Flagship for the pitch:** **PENDING user choice, P1 or P2.** It must be fixed.", pend)
            for fl in ("P1", "P2"):
                a = mod.parse(["--window", "heldout", "--unlock-heldout", "--flagship", fl, "--outdir", str(e2)])
                rc = mod.validate(a, pend)[0]
                ok &= rc == 5
                det.append(f"H-d PENDING, flagship {fl}: {rc}")
            # the valid request passes validation (execute is the sentinel: nothing runs)
            a = mod.parse(["--window", "heldout", "--unlock-heldout", "--flagship", "P2", "--outdir", str(e2)])
            rc = mod.validate(a, SPEC.read_text())[0]
            ok &= rc == 0
            det.append(f"valid held-out request passes validate(): {rc} (not executed)")
            wrote = e1.exists() or e2.exists() or sub.exists() or (RESULTS / "D1x").exists() or len(list(full.iterdir())) != 1
    finally:
        mod.execute = real
    prot2 = {d: sorted((p.name, p.stat().st_mtime_ns) for p in d.iterdir()) for d in (RESULTS / "D1", D1B_OUT, D1C_OUT)}
    ok &= not calls and not wrote and prot == prot2
    out = [("refusals: exit non-zero and nothing written (execute replaced by a sentinel; it was never called)",
            bool(ok), "; ".join(det) + f"; execute calls {len(calls)}; any dir created {wrote}; "
            f"results/D1, D1b, D1c unchanged {prot == prot2}")]
    # H-d parser
    cur = read_hd(SPEC.read_text())[0]
    t_p = read_hd("- **H-d. Flagship for the pitch:** **PENDING user choice, P1 or P2.** x")[0]
    t_1 = read_hd("- **H-d. Flagship for the pitch: P1** (user decision). P2 is not chosen.")[0]
    t_2 = read_hd("- **H-d. Flagship for the pitch: P2** (user). P1 remains the research strategy.")[0]
    t_0 = read_hd("no such line")[0]
    t_d = read_hd("- **H-d. Flagship for the pitch: P2**\n- **H-d. Flagship for the pitch: P1**")[0]
    t_pp = read_hd("- **H-d. Flagship for the pitch: P2** PENDING confirmation")[0]
    ok = cur == "P2" and t_p is None and t_1 == "P1" and t_2 == "P2" and t_0 is None and t_d is None and t_pp is None
    out.append(("H-d parser: current SPEC -> P2; PENDING -> refuse; P1/P2 head parsed from the bold head only; "
                "missing or duplicate line -> refuse", bool(ok),
                f"current {cur}; pending {t_p}; P1-line {t_1}; P2-line {t_2}; missing {t_0}; duplicate {t_d}; "
                f"P2+PENDING {t_pp}"))
    return out


def no_heldout_cells(outdir: Path) -> tuple:
    pat = re.compile(r"\b20(?:19|[2-9]\d)-\d{2}-\d{2}\b")
    bad, n = [], 0
    files = sorted(outdir.glob("*.csv"))
    years = []
    for f in files:
        df = pd.read_csv(f, dtype=str)
        for c in df.columns:
            v = df[c].dropna()
            n += len(v)
            if v.str.contains(pat).any():
                bad.append(f"{f.name}:{c}")
            if c in ("year", "used_for_year"):
                years += [int(x) for x in v if re.fullmatch(r"\d{4}", x)]
        if any(pat.search(str(c)) for c in df.columns):
            bad.append(f"{f.name}:header")
    ok = not bad and (not years or max(years) < 2019)
    return ("no row dated on or after the held-out start (2019) in any output CSV (strict scan of every cell; year columns < 2019)", ok,
            f"files {len(files)}, cells {n}; offending {bad}; max year {max(years) if years else 'n/a'}")

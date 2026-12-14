"""D2a: single-process computation of every pre-registered portfolio (SPEC "Held-out analysis plan", H-a).

Portfolios: P0, P1, P4, V1-V4 from the D1c pipeline (`pipeline_d1c.run_d1c`, unchanged) and P2 from the D1b pipeline
(`pipeline.run`, unchanged), all on the D1b engine with the D1b/D1c configuration. Each with base timing (T1), the
one-session delay (T4) and the DT4 published-data sensitivity. Plus SPY and the S1 sample.

Data access (dispatch D2a): the workbook is never parsed past the run's data end. `load_raw_upto` counts the rows
with Date <= end by streaming the Date column only, stops at the first row with Date > end (only that row's Date cell
is inspected, nothing of it is kept), and then parses exactly those rows with pandas (`nrows`, which stops reading the
sheet after them). The trading calendar used for the F1-expiry count and the week-end flags is the truncated one.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

from .config import PROJECT, S1_RETURNS
from .data import REQUIRED, last_trading_day_of_week, trading_days_to_f1
from .engine import turnover
from .pipeline import run as run_d1b
from .pipeline_d1c import PORTFOLIOS_D1C, run_d1c

PORTFOLIOS_D2 = ("P0", "P1", "P2", "P4", "V1", "V2", "V3", "V4")
RESULTS = PROJECT / "results"
SPEC = PROJECT / "SPEC.md"


# ---------------------------------------------------------------------------------------------- guards

def protected_outdir(outdir) -> bool:
    """True if the resolved path is at or under results/D1* (D1, D1b, D1c or any other D1-prefixed directory) or
    results/S1, or is results/ itself or an ancestor of it. Case-insensitive (APFS default)."""
    if outdir is None:
        return True
    p = Path(outdir).expanduser().resolve()
    res = RESULTS.resolve()
    pc, rc = [x.casefold() for x in p.parts], [x.casefold() for x in res.parts]
    if len(pc) <= len(rc) and rc[:len(pc)] == pc:
        return True                                 # results/ itself or an ancestor (project/, repo, /)
    if pc[:len(rc)] == rc:
        first = pc[len(rc)]
        return first.startswith("d1") or first == "s1"
    return False


def read_hd(spec_text: str) -> tuple[str | None, str]:
    """Parse the H-d bullet of SPEC "Held-out analysis plan". Returns (flagship or None, line). The flagship is the
    single portfolio named in the bold head "**H-d. Flagship for the pitch: P<k>**". None (refuse) if the bullet is
    missing or duplicated, says PENDING anywhere, or the bold head does not name exactly one of P1 / P2."""
    lines = [ln for ln in spec_text.splitlines() if re.match(r"^\s*-\s*\*\*H-d\.", ln)]
    if len(lines) != 1:
        return None, f"H-d line not found exactly once ({len(lines)} matches)"
    ln = lines[0]
    if "PENDING" in ln.upper():
        return None, ln
    mm = re.match(r"^\s*-\s*\*\*H-d\.\s*Flagship for the pitch:\s*(P[12])\s*\*\*", ln)
    return (mm.group(1) if mm else None), ln


# ---------------------------------------------------------------------------------------------- inputs

def count_rows_upto(path: Path, sheet: str, end: str) -> tuple[int, int]:
    """Number of data rows with Date <= end, streaming the Date column only and stopping at the first later row.
    Returns (n_rows, n_date_cells_inspected)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[sheet]
        it = ws.iter_rows(min_col=1, max_col=1, values_only=True)
        assert next(it)[0] == "Date"
        cut = pd.Timestamp(end)
        n, seen, prev = 0, 0, None
        for (v,) in it:
            seen += 1
            d = pd.Timestamp(v)
            assert prev is None or d > prev, "Date column not strictly increasing"
            if d > cut:
                break
            n, prev = n + 1, d
        return n, seen
    finally:
        wb.close()


def load_raw_upto(path: Path, sheet: str, end: str) -> tuple[pd.DataFrame, dict]:
    """Same frame as data.load_raw(...) followed by data.truncate(..., end), but rows after `end` are never parsed.
    Post-processing is copied verbatim from data.load_raw."""
    n, seen = count_rows_upto(path, sheet, end)
    raw = pd.read_excel(path, sheet_name=sheet, nrows=n)
    missing = [c for c in REQUIRED if c not in raw.columns]
    assert not missing, f"missing columns {missing}"
    raw["Date"] = pd.to_datetime(raw["Date"])
    for c in raw.columns:
        if c != "Date" and not c.endswith("x"):
            raw[c] = pd.to_numeric(raw[c], errors="coerce")
    assert raw["Date"].is_monotonic_increasing and not raw["Date"].duplicated().any()
    raw = raw[REQUIRED].copy()
    assert len(raw) == n and raw["Date"].max() <= pd.Timestamp(end), "row read beyond the data end"
    return raw, {"rows_parsed": n, "date_cells_inspected": seen, "stop_row_inspected": seen > n,
                 "max_date_parsed": str(raw["Date"].max().date())}


def load_s1_upto(end: str, dates: np.ndarray) -> dict:
    """run_d1.load_s1 with the CSV streamed and cut at `end` before parsing (S1 file is date-sorted)."""
    lines = []
    with open(S1_RETURNS) as fh:
        lines.append(fh.readline())
        for ln in fh:
            if ln[:10] > end:
                break
            lines.append(ln)
    from io import StringIO
    s1 = pd.read_csv(StringIO("".join(lines)), parse_dates=["date"])
    assert s1["date"].is_monotonic_increasing and s1["date"].max() <= pd.Timestamp(end)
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
    out["max_date"] = str(s1["date"].max().date())
    return out


# ---------------------------------------------------------------------------------------------- compute

def run_all(raw: pd.DataFrame, cfg, pcfg) -> dict:
    """Calendar from the truncated frame; D1c pipeline (P0, P1, P4, V1-V4) and D1b pipeline (P0, P1, P2)."""
    dates = raw["Date"].values
    tdte = trading_days_to_f1(dates, raw["F1x"].values)
    week_end = last_trading_day_of_week(dates)
    rc = run_d1c(raw, tdte, cfg, week_end, pcfg)
    rb = run_d1b(raw, tdte, cfg, week_end)
    series = {k: v for k, v in rc["series"].items()}
    sims = {k: v for k, v in rc["sims"].items()}
    for v in ("base", "delay1", "published"):
        series[("P2", v)] = rb["series"][("P2", v)]
    for dv in ("recon", "pub"):
        sims[("P2", dv)] = rb["sims"][("P2", dv)]
    gates = dict(rc["gates"])
    gates["P2"] = None
    assert set(p for p, _ in series) == set(PORTFOLIOS_D2) and set(PORTFOLIOS_D1C) < set(PORTFOLIOS_D2)
    return {"m": rc["m"], "R": rc["R"], "R_d1b": rb["R"], "series": series, "sims": sims, "gates": gates,
            "sig": rc["sig"], "res_d1c": rc, "res_d1b": rb, "tdte": tdte, "week_end": week_end}

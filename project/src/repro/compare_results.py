#!/usr/bin/env python
"""Compare a reproduced results directory with the archived one, CSV file by CSV file.

Usage:
    python project/src/repro/compare_results.py --repro <reproduced dir> --archive <archived dir> [--tol 1e-10]
        [--files a.csv b.csv] [--ignore-course-interpreter-check]

Rules (per common CSV file): same columns and row count; numeric columns pass if the max absolute
difference is <= tol and NaN positions agree; text and date columns must be exactly equal. Files present
in only one directory are reported (MISSING_IN_REPRO / EXTRA_IN_REPRO) and MISSING_IN_REPRO fails.
config.json is compared without top-level run metadata; run_log.txt is compared line by line without
run metadata. Exit code 0 means at least one archived result was compared and all comparisons passed.
Exit code 1 means a comparison failed. Exit code 2 means the comparison could not be performed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RUN_METADATA_KEYS = {"spec_sha256", "run_utc", "run_start_utc", "run_end_utc", "runtime_seconds", "command"}
RUN_METADATA_LINE = re.compile(
    r"^\s*(SPEC\.md sha256|run_utc|run_start_utc|run_end_utc|runtime_seconds|python|pandas|command):",
    re.I,
)
COURSE_CHECK = "interpreter is the shared course interpreter"
COURSE_CHECK_LINE = re.compile(rf"^\[(PASS|FAIL)\] {COURSE_CHECK}: .+$")
CHECK_COUNT_LINE = re.compile(r"^unit checks: (\d+)/(\d+) passed$")


def read(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def d2_check_status(directory: Path) -> tuple[int, str]:
    """Read D2's check count and verify the interpreter entry agrees with the run log."""
    checks = read(directory / "unit_checks.csv")
    if not {"check", "passed", "detail"} <= set(checks.columns):
        raise ValueError(f"{directory}: invalid D2 unit check columns")
    course_rows = checks[checks["check"] == COURSE_CHECK]
    if len(course_rows) != 1 or not checks["passed"].isin(["True", "False"]).all():
        raise ValueError(f"{directory}: invalid D2 unit check statuses")

    course_row = course_rows.iloc[0]
    course_passed = course_row["passed"] == "True"
    log_lines = (directory / "run_log.txt").read_text(encoding="utf-8").splitlines()
    counts = [m for line in log_lines if (m := CHECK_COUNT_LINE.fullmatch(line.strip()))]
    env_lines = [line.strip() for line in log_lines if COURSE_CHECK_LINE.fullmatch(line.strip())]
    n_passed = int((checks["passed"] == "True").sum())
    expected_env = f"[{'PASS' if course_passed else 'FAIL'}] {COURSE_CHECK}: {course_row['detail']}"
    if (len(counts) != 1 or (int(counts[0][1]), int(counts[0][2])) != (n_passed, len(checks))
            or env_lines != [expected_env]):
        raise ValueError(f"{directory}: D2 check CSV and log disagree")
    return len(checks) - n_passed, course_row["passed"]


def cmp_csv(a: Path, b: Path, ignore_course_interpreter_check: bool = False):
    """Return (ok, max_abs_diff, note) comparing reproduced a with archived b."""
    x, y = read(a), read(b)
    if list(x.columns) != list(y.columns):
        return False, np.nan, f"columns differ: {list(x.columns)[:6]} vs {list(y.columns)[:6]}"
    if len(x) != len(y):
        return False, np.nan, f"rows {len(x)} vs {len(y)}"
    if ignore_course_interpreter_check and a.name == "unit_checks.csv" and {"check", "passed", "detail"} <= set(x.columns):
        course_x, course_y = x["check"] == COURSE_CHECK, y["check"] == COURSE_CHECK
        if course_x.sum() == course_y.sum() == 1 and course_x.equals(course_y):
            for frame, course_row in ((x, course_x), (y, course_y)):
                frame.loc[course_row, ["passed", "detail"]] = ""
    mx, bad = 0.0, []
    for c in x.columns:
        u, v = x[c], y[c]
        if (u == v).all():
            continue
        un, vn = pd.to_numeric(u.replace("", np.nan), errors="coerce"), pd.to_numeric(v.replace("", np.nan), errors="coerce")
        numeric = (un.notna() | (u == "")).all() and (vn.notna() | (v == "")).all()
        if numeric:
            if (un.isna() != vn.isna()).any():
                bad.append(f"{c}: empty/NaN pattern differs")
                continue
            uf, vf = un.to_numpy(float), vn.to_numpy(float)
            if not (np.array_equal(np.isposinf(uf), np.isposinf(vf)) and
                    np.array_equal(np.isneginf(uf), np.isneginf(vf))):
                bad.append(f"{c}: infinity locations or signs differ")
                continue
            finite = np.isfinite(uf)
            if finite.any():
                mx = max(mx, float(np.max(np.abs(uf[finite] - vf[finite]))))
        else:
            bad.append(f"{c}: text differs in {(u != v).sum()} rows (first row {int((u != v).idxmax())})")
    return (not bad), mx, "; ".join(bad)


def cmp_json(a: Path, b: Path):
    def keep(p: Path):
        obj = json.loads(p.read_text(encoding="utf-8"))
        return {k: v for k, v in obj.items() if k not in RUN_METADATA_KEYS} if isinstance(obj, dict) else obj

    ok = keep(a) == keep(b)
    return ok, np.nan, "" if ok else "config differs after removing run-time keys"


def cmp_log(a: Path, b: Path, ignore_course_interpreter_check: bool = False):
    def keep(p: Path):
        lines = [line.strip() for line in p.read_text(encoding="utf-8").splitlines()
                 if line.strip() and not RUN_METADATA_LINE.match(line)]
        if not ignore_course_interpreter_check:
            return lines
        checks = [(i, m) for i, line in enumerate(lines) if (m := COURSE_CHECK_LINE.fullmatch(line))]
        counts = [(i, m) for i, line in enumerate(lines) if (m := CHECK_COUNT_LINE.fullmatch(line))]
        if len(checks) == len(counts) == 1:
            i, check = checks[0]
            j, count = counts[0]
            lines[i] = f"[environment] {COURSE_CHECK}"
            lines[j] = f"unit checks: {int(count[1]) - (check[1] == 'PASS')}/{int(count[2]) - 1} passed"
        return lines

    la, lb = keep(a), keep(b)
    for i, (u, v) in enumerate(zip(la, lb), 1):
        if u != v:
            return False, np.nan, f"filtered line {i} differs: {u[:80]!r} vs {v[:80]!r}"
    ok = len(la) == len(lb)
    return ok, np.nan, "" if ok else f"filtered line counts differ: {len(la)} vs {len(lb)}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repro", required=True, type=Path)
    ap.add_argument("--archive", required=True, type=Path)
    ap.add_argument("--tol", type=float, default=1e-10)
    ap.add_argument("--files", nargs="+", help="restrict to these archived comparison files")
    ap.add_argument("--ignore-course-interpreter-check", action="store_true",
                    help="exclude only D2's course-interpreter check and its contribution to the log summary")
    args = ap.parse_args(argv)
    if not np.isfinite(args.tol) or args.tol < 0:
        ap.error("--tol must be finite and nonnegative")
    rd, ad = args.repro.resolve(), args.archive.resolve()
    if rd == ad:
        print("REFUSED: --repro and --archive are the same directory", file=sys.stderr)
        return 2
    if not rd.is_dir() or not ad.is_dir():
        print("both directories must exist", file=sys.stderr)
        return 2
    def comparable(d: Path):
        return {p.name for p in d.iterdir() if p.is_file()
                and (p.suffix in {".csv", ".json"} or p.name == "run_log.txt")}

    archive_names, repro_names = comparable(ad), comparable(rd)
    names = sorted(archive_names | repro_names)
    if args.files:
        unknown = sorted(set(args.files) - archive_names)
        if unknown:
            ap.error(f"files absent from archive: {', '.join(unknown)}")
        names = sorted(set(args.files))
    if not archive_names:
        ap.error("archive contains no CSV, JSON or run_log.txt comparison files")
    if args.ignore_course_interpreter_check:
        if args.files:
            ap.error("--ignore-course-interpreter-check requires a full D2 comparison")
        try:
            archive_status = d2_check_status(ad)
            repro_status = d2_check_status(rd)
        except (OSError, ValueError) as exc:
            ap.error(str(exc))
        if archive_status != (0, "True") or repro_status != (1, "False"):
            print("Environment exclusion requires a passing archive and exactly one reproduced failure, "
                  "the course-interpreter check.", file=sys.stderr)
            return 1
        print(f"Environment exception verified in D2 CSV and log: {COURSE_CHECK}")
    rows = []
    for n in names:
        a, b = rd / n, ad / n
        if n not in repro_names:
            rows.append((n, "FAIL", np.nan, "MISSING_IN_REPRO"))
            continue
        if n not in archive_names:
            rows.append((n, "INFO", np.nan, "EXTRA_IN_REPRO (not in archive)"))
            continue
        try:
            if n.endswith(".csv"):
                ok, d, note = cmp_csv(a, b, args.ignore_course_interpreter_check)
                ok = ok and (d <= args.tol or np.isnan(d))
                if not ok and not note:
                    note = f"max abs diff above tol {args.tol:g}"
            elif n.endswith(".json"):
                ok, d, note = cmp_json(a, b)
            else:
                ok, d, note = cmp_log(a, b, args.ignore_course_interpreter_check)
        except (OSError, ValueError) as exc:
            ap.error(f"cannot read {n}: {exc}")
        rows.append((n, "PASS" if ok else "FAIL", d, note))
    w = max([len(r[0]) for r in rows] + [4])
    print(f"repro   : {rd}\narchive : {ad}\ntol     : {args.tol:g}\n")
    print(f"{'file':<{w}}  status  {'max_abs_diff':>13}  note")
    for n, s, d, note in rows:
        print(f"{n:<{w}}  {s:<6}  {'' if np.isnan(d) else format(d, '13.3e'):>13}  {note}")
    fails = [r for r in rows if r[1] == "FAIL"]
    npass, nextra = sum(r[1] == "PASS" for r in rows), sum(r[1] == "INFO" for r in rows)
    mx = max([r[2] for r in rows if not np.isnan(r[2])] or [0.0])
    print(f"\n{npass} PASS, {len(fails)} FAIL, {nextra} extra in repro (not compared); "
          f"max abs diff over numeric columns {mx:.3e}; OVERALL {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

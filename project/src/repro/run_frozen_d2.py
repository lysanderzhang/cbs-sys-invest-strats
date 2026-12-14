#!/usr/bin/env python
"""Run the frozen D2 driver in a fresh work tree and compare with the archived D2 results."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from compare_results import main as compare

PROJECT = Path(__file__).resolve().parents[2]
D2_REQUIRED = ("config.json", "metrics.csv", "daily_paired_heldout.csv", "unit_checks.csv", "run_log.txt")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="read-only reference D2 directory outside this work tree")
    parser.add_argument("--unlock-heldout", required=True, action="store_true")
    args = parser.parse_args(argv)

    archive = args.archive.resolve()
    results = PROJECT / "results"
    output = results / "D2"
    if archive.is_relative_to(PROJECT):
        parser.error("run from a fresh copy of the source tree, separate from the archived D2 directory")
    if not all((archive / name).is_file() for name in D2_REQUIRED):
        parser.error(f"archived D2 results are incomplete: {archive}")
    if results.is_symlink() or output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        parser.error(f"D2 needs a fresh destination: {output}")
    if not (results / "S1" / "sample_returns.csv").is_file():
        parser.error("run sample_replication.py in the work tree first")

    command = [
        sys.executable, str(PROJECT / "src" / "strategy" / "run_d2.py"), "--window", "heldout",
        "--unlock-heldout", "--flagship", "P2", "--outdir", str(output),
    ]
    status = subprocess.run(command, cwd=PROJECT.parent, check=False).returncode
    if status not in (0, 1):
        print(f"Frozen D2 driver returned {status}. See its diagnostic above.", file=sys.stderr)
        return status if status > 0 else 128 - status

    compare_args = ["--repro", str(output), "--archive", str(archive)]
    if status == 1:
        print("Frozen D2 driver returned 1. Checking whether the course-interpreter identity is the sole failure.")
        compare_args.append("--ignore-course-interpreter-check")
    comparison_status = compare(compare_args)
    if comparison_status == 0:
        print("Frozen D2 outputs match the archive.")
    return comparison_status


if __name__ == "__main__":
    sys.exit(main())

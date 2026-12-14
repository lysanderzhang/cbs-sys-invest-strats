# FINCB9339 final project reproduction

Extract into an empty directory outside cloud-synced storage. Begin from the extraction root, where
`project/SPEC.md` exists. The commands below use a POSIX shell.

- Open `project/submission/Project_Hanyu_Zhang_FINCB9339.pdf` for the technical report and
  `project/submission/Project_Pitch_Hanyu_Zhang_FINCB9339.pdf` for the pitch.
- Input workbook `project/project.data.xlsx`, SHA-256 `0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e` is included in this archive.
  The frozen strategy drivers verify this hash before computation.
- Archived results include `project/results/S1/`, `project/results/D1/`, `project/results/D1b/`, `project/results/D1c/`, `project/results/D2/`, `project/results/D2x/`, `project/results/D3_sensitivity/`, `project/results/D4_retro/`, `project/results/D5_context/`.

## Setup

Choose one setup below. The first uses the existing shared course interpreter. External readers can start
with the second block. Keep the shell open for the remaining commands.

```sh
ARCHIVE="$(pwd -P)"
PY="$HOME/.venvs/sys-inv/bin/python"
"$PY" -c 'import sys; print(sys.executable)'
```

External readers can use Python 3.12. The archived environment used 3.12.14. With Python 3.12 available as
`python3.12`, the following creates an external environment in scratch storage. Installation requires access
to the package index or equivalent wheels.

```sh
ARCHIVE="$(pwd -P)"
RUN_ENV="$(mktemp -d "${TMPDIR:-/tmp}/finc9339-env.XXXXXXXX")"
python3.12 -m venv "$RUN_ENV"
PY="$RUN_ENV/bin/python"
"$PY" -m pip install -r "$ARCHIVE/project/requirements.txt"
```

## A. Rebuild the report and pitch from the archived results

The Python builders read the archived results and regenerate document assets. The PDF builds require Tectonic
(which may download LaTeX packages on first use) or another LaTeX engine.

```sh
(
  set -e
  cd "$ARCHIVE"
  "$PY" project/src/report/build_report.py
  (cd project/report && tectonic main.tex)
  "$PY" project/src/report/build_pitch_assets.py
  (cd project/report/pitch && tectonic Investor_Presentation.tex)
)
```

The report builder writes `project/report/main.tex`, `figures/*.pdf` and `number_map.csv`. The pitch builder
writes `project/report/pitch/generated/`, `figures/`, `Presenter_Notes.md` and the combined number map.
The PDF files can vary with LaTeX packages, fonts and embedded metadata. Packaging is a separate authoring
step with additional visual and numerical checks.

## B. Reproduce the design and validation results in a fresh working tree

Use a new scratch directory with the code and workbook. S1 provides the supplied sample series. D1b reads
a D1 diagnostic, and D1c checks its results against D1 and D1b. Run the drivers in the order shown.

```sh
fresh_work() {
  WORK="$(mktemp -d "${TMPDIR:-/tmp}/finc9339-work.XXXXXXXX")" &&
    mkdir -p "$WORK/project" &&
    cp -R "$ARCHIVE/project/src" "$ARCHIVE/project/SPEC.md" "$ARCHIVE/project/project.data.xlsx" "$WORK/project/" &&
    cd "$WORK"
}
fresh_work && (
  set -e
  "$PY" project/src/sample_replication.py
  "$PY" project/src/strategy/run_d1.py
  "$PY" project/src/strategy/run_d1b.py
  "$PY" project/src/strategy/run_d1c.py
)
```

S1 replicates the supplied workbook strategy. The D1, D1b and D1c runs use design and validation observations
through 2018-12-31. Compare from either location using absolute paths.

```sh
compare() {
  result="$1"
  shift
  "$PY" "$ARCHIVE/project/src/repro/compare_results.py" \
    --repro "$WORK/project/results/$result" --archive "$ARCHIVE/project/results/$result" "$@"
}
(
  set -e
  for result in S1 D1 D1b D1c; do compare "$result"; done
)
```

The comparator requires the same columns and row order in each CSV, identical text and dates, matching
missing values, and a maximum absolute numeric difference at or below `--tol` (default `1e-10`).
It compares JSON and run logs after excluding run metadata such as timestamps, interpreter-version log
headers, and the historical SPEC hash. Exit 0 means the archived files were compared and passed,
1 means a difference was found, and 2 indicates invalid comparison inputs or options. Dependencies
and numerical libraries can affect reproducibility across platforms.

## C. Rebuild the sensitivity and retrospective diagnostics from archived inputs

Create a fresh working tree with the helper from B. Stage the original D1b and D2 outputs so that the analyses
use the exact historical inputs. D3 uses the design and validation windows. D2x, D4 and D5 are descriptive
analyses of existing returns, including the archived held-out returns. These commands do not run D2.

```sh
fresh_work && (
  set -e
  mkdir -p project/results/D3_sensitivity
  cp -R "$ARCHIVE/project/results/D1b" "$ARCHIVE/project/results/D2" project/results/
  cp "$ARCHIVE/project/results/D3_sensitivity/PROTOCOL.md" project/results/D3_sensitivity/
  "$PY" project/src/robustness/sensitivity.py
  "$PY" project/src/diagnostics/d2x.py
  "$PY" project/src/diagnostics/d4_retro.py
  for result in D3_sensitivity D2x D4_retro; do compare "$result"; done
  mkdir -p project/research
  cp -R "$ARCHIVE/project/research/D5_review" project/research/
  "$PY" project/src/diagnostics/d5_context.py || echo "d5_context.py exit $? (frozen-file check; see below)"
  compare D5_context --files blends_monthly.csv blends_daily.csv stress_episodes.csv worst_decile_months.csv \
    bootstrap_blend20_vs_spy.csv conditions.csv mechanism_legs.csv stitched_p2_spy.csv
)
```

D4 records input hashes in `results/D4_retro/inputs_sha256.csv`. D5 (portfolio context and market
conditions) reads the D1b and D2 daily outputs and the workbook and writes `results/D5_context/`. Its
frozen-file check compares the archive against the pre-D5 snapshot in
`research/D5_review/frozen_hashes_before.txt`. It passes in the full archive. In this partial work tree,
the frozen S1, D1, D1c, D2x, D3 and D4 results are not staged, so that one check fails and the script
exits 1 after writing every output. The comparison above therefore covers the data files. `checks.csv`,
`NOTES.md`, `run_log.txt` and `inputs_sha256.csv` record that check and the run metadata.

## D. Frozen held-out experiment command for independent reproduction

The project’s held-out window is spent (SPEC H-a). For independent reproduction only, create a
separate working tree and run S1 there first. The entry point below runs the frozen P2 driver into
`project/results/D2` inside the fresh tree, then compares its results against the archive.

```sh
fresh_work && (
  set -e
  "$PY" project/src/sample_replication.py
  "$PY" project/src/repro/run_frozen_d2.py --unlock-heldout --archive "$ARCHIVE/project/results/D2"
)
```

The entry point returns 0 when the full comparison passes, 1 for a failed result or scientific check,
and 2 for invalid inputs. Other driver refusal codes are shown as printed by the frozen driver.
On an external interpreter, the frozen driver itself may return 1 after writing outputs because it
checks the shared course interpreter's identity. The entry point accepts only that exact exception.
It verifies that `unit_checks.csv` and `run_log.txt` agree, that the archive passed all checks, and that
the reproduced directory failed only the interpreter check. The comparator subtracts that single
check from the log summary and compares every other scientific check and archived result. The
two original check files remain in the reproduced result directory.

## E. Rebuild document assets from a different results tree

Both builders accept `--results-root`. The source tree still supplies `SPEC.md`, `PROGRESS.md`, the
research memos, the R3 regression output and the document templates. The alternate results root must
contain S1, D1b, D1c, D2, D2x, D3_sensitivity, D4_retro and D5_context. Use a work tree from B, C or D.
This example fills missing directories with archived evidence and prints which ones it copies.
Existing directories retain their own results. D2x can also be regenerated from D1b and D2.

```sh
(
  set -e
  cd "${WORK:?Choose the working tree from B, C or D}"
  mkdir -p project/results
  for result in S1 D1b D1c D2 D2x D3_sensitivity D4_retro D5_context; do
    if [ ! -d "project/results/$result" ]; then
      echo "Using archived $result"
      cp -R "$ARCHIVE/project/results/$result" project/results/
    fi
  done
  cp -R "$ARCHIVE/project/report" "$ARCHIVE/project/research" "$ARCHIVE/project/PROGRESS.md" project/
  "$PY" project/src/report/build_report.py --results-root "$WORK/project/results"
  "$PY" project/src/report/build_pitch_assets.py --results-root "$WORK/project/results"
)
```

The R3 regression is descriptive. To rebuild its output, run
`"$PY" project/research/R3_code/r3.py` in the work tree with the D1b daily outputs and D2 present.

# SPEC.md in the D5 frozen-hash check

The snapshot `frozen_hashes_before_with_spec.txt` (166 files) was taken at 01:06:54 EST. The coordinator appended the "D5 portfolio context and market conditions" section to SPEC.md 26 seconds later, by design. SPEC.md is therefore dropped from `frozen_hashes_before.txt` (165 files). The frozen rules are verified separately. The pre-D5 copy `_archive/pre_D5_2026-12-14/SPEC.md` (sha256 c8c1423505df…, same as the snapshot) is an exact byte prefix of the current SPEC.md. Check with:
`n=$(wc -c < _archive/pre_D5_2026-12-14/SPEC.md); head -c $n SPEC.md | cmp - _archive/pre_D5_2026-12-14/SPEC.md`

## Document builders

The five `src/report/` files (README_RUN.template.md, build_pitch_assets.py, build_report.py, common.py, package.py) are document builders, not frozen strategy code. The D5 write-up (D5-W) was authorized to edit them. They are dropped from `frozen_hashes_before.txt`, which then held 160 files: results S1–D4_retro, src/strategy, src/diagnostics, src/robustness, src/repro, the workbook and requirements.txt. `frozen_hashes_before_with_spec.txt` keeps the original 166-line snapshot.

## Smoke-test results

`results/D2a_smoke/` (19 files) is a pre-run smoke test that is kept in the working tree but not packaged. It is not on the D5 frozen list (S1, D1, D1b, D1c, D2, D2x, D3_sensitivity, D4_retro), so it is dropped. That makes the check reproducible from the archive. `frozen_hashes_before.txt` now holds 141 files, and every one of them is in research_project.zip.

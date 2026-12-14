# D5-R independent review of D5 (portfolio context and market conditions)

Verdict: **PASS**. The review is retrospective and descriptive, and the held-out window was already spent in D2.

Independent code: `research/D5_review/check_d5.py`. It reads the raw D1b/D2 CSVs and `project.data.xlsx`. It does not import or copy `src/diagnostics/d5_context.py`, and it imports only the frozen `src/strategy/bootstrap.py`. Run it with `$HOME/.venvs/sys-inv/bin/python -B research/D5_review/check_d5.py` from `project/`. It writes nothing.

## Recompute vs results/D5_context (tolerance 1e-9; outputs are stored at 10 dp)

| file | values compared | max abs diff |
|---|---|---|
| blends_monthly.csv (16 rows, 12 metrics) and deltas vs w=0 | 192 + 192 | 4.95e-11 / 4.99e-11 |
| blends_daily.csv (16 rows) and deltas | 192 + 192 | 4.95e-11 / 4.95e-11 |
| stress_episodes.csv (7 episodes x 6) | 42 | 4.98e-11 |
| worst_decile_months.csv (4 x 10, month sets identical) | 40 | 4.99e-11 |
| bootstrap_blend20_vs_spy.csv (point, CI, share>0, boot mean, MDD CI; 4 windows) | 32 | 4.62e-11 |
| conditions.csv (54 non-empty rows x 9 stats; 2 more rows are empty `vvix unassigned` buckets with n=0) | 486 | 4.97e-11 |
| mechanism_legs.csv (3 periods x 16) | 48 | 4.78e-11 |
| stitched_p2_spy.csv cross-check (p2_ret, spy_ret, blend20_m; all 5 bucket labels) | 4257 rows | 1.0e-16; 0 label mismatches |

## Timing and look-ahead
- decision_date < date on all 4,257 rows, and it is the immediately prior workbook session on every row.
- My labels are computed from a slice of the workbook truncated at t (VVIX: np.median of rows <= t, at least 252 obs). I also ran a test on 25 decision dates, including the 252-obs VVIX boundary and the window edges. It compared labels from the truncated workbook with labels from a copy whose SPY/VIX/VVIX/f30/f90 after t were randomly rescaled by 0.2-5x. There were 0 mismatches. A full-sample VVIX median would change 712 labels, so the test can detect leakage.
- Legs reconcile to `ret` on every row: max residual 5.9e-11 (< 1e-10). Workbook SPY matches driver SPY within 5.0e-11.

## Frozen files
- `shasum -a 256 -c research/D5_review/frozen_hashes_before.txt`: 165/165 OK.
- `_archive/pre_D5_2026-12-14/SPEC.md` is an exact byte prefix of the current SPEC.md (cmp OK). Its sha256 equals the SPEC.md entry in `frozen_hashes_before_with_spec.txt`.
- Under results/, nothing outside D5_context is newer than 2026-12-14 01:06. The only exception is the `results/` directory entry itself, which was touched when D5_context was created.

## Judgment calls (consistent with SPEC and disclosed)
CVaR uses ceil(0.05n). Worst decile uses ceil(0.1N). Downside beta is an OLS slope with intercept. VIX of exactly 25 counts as mid. The NW t is computed on the bucket's days in time order. Hit rates coincide because there are no zero days. The stress-episode blend20 is the continuous month-start-rebalanced series, not reset at the episode start. That last choice is implicit, and NOTES could state it in one line.

## NOTES.md
Each numeric claim I checked matches the CSVs: monotonic improvement in design/held-out/full, the validation Sharpe drop, the downside-vs-daily beta comparison, corr >= 0.982, the daily-blend signs, episode statements and condition t-stats. The notes are labelled retrospective and descriptive, and they flag the held-out window as spent. They also include a non-causal disclaimer. One minor point: §6 generalises the leg mechanism ("long 90-day leg gained more than the short front leg lost") to all high-VIX periods, but it was decomposed only for COVID. This is not material.

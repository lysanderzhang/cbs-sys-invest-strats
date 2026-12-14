# FINCB9339 final project specification

[Assignment](project.pdf) · [Provided workbook](project.data.xlsx) · [Progress](PROGRESS.md) · [Shared agent workflow](../WORKFLOW.md)

The assignment PDF is authoritative. Record methodological decisions here before evaluating the affected strategy. The coordinator owns this file.

## Sample replication pilot

For a pilot, delegate S1 to the developer and then S2 to the reviewer. Record the verified run and review evidence in `PROGRESS.md`. The pilot ends at S2. If the requested scope is the full project, R1 may proceed alongside S1 when the research is independent of sample results.

## Acceptance criteria

| ID | Assignment | Evidence required |
| --- | --- | --- |
| S1 | Analyze the supplied `project.sampleStrategy` first (p. 4). | Reproducible SPY/f30 sample return series, performance summary, and documented allocation dates, missing-value treatment, and anomalies. |
| S2 | Establish the sample replication as a reliable starting point (p. 4). | Independent workbook-based reconciliation over a small dated slice. Explain and resolve differences in returns, weight timing, and f30 return construction. |
| R1 | Specify an original, actionable strategy and explain its investment rationale (pp. 3–6). | Ranked hypotheses and an approved rule with feature formulas, decision and execution times, tradeable instruments, sizing, and conditions under which it may fail. |
| D1 | Supply unattended runnable code and trade at least two of the supplied tradable assets (pp. 4–6). | Run command, configuration, input identifiers, strategy outputs, and independent checks of timing, instruments, and P&L. |
| D2 | Analyze results, compare with an appropriate benchmark, and discuss robustness and turnover (pp. 5–6). | Performance and benchmark tables, chosen robustness checks, turnover, and interpretation of the market conditions behind the results. State assumptions for any supplemental cost analysis. |
| P1 | Deliver the technical write-up and capital-raising pitch book (pp. 1, 6). | Answer summary, main formulas and reproducibility instructions, analyses, and pitch. Use at least five digits after the decimal where appropriate and show row and column headings on any spreadsheet printouts. |

## Data and timing constraints

- Provided data include SPY, VIX, VVIX, listed VIX futures, standardized term-structure levels, and corresponding market returns. Use VIX and VVIX as signals only. Use the workbook's market-return columns for standardized futures exposures. Changes in interpolated levels include changes in interpolation weights.
- Use information available at each decision time. Document how dates on the sample allocations map to the holding-period returns. The assignment allows the supplied inputs to be treated as synchronized. Address timing explicitly for any additional data.
- Base-case transaction costs are zero under the assignment assumptions. Discuss practical turnover and the implications for costs. Log anomalies, actions taken, and missing-value treatment.

## R1 candidate hypotheses

Source: [IDEAS.md](IDEAS.md) (user brief, 2026-12-13). These are candidates, not approved rules.

| ID | Candidate | Tradable expression | Signal inputs | Expected failure |
| --- | --- | --- | --- | --- |
| H1 | Term-structure carry with a regime gate (core idea) | Short f30 (or F1/F2), hedged with SPY and/or a longer tenor | Curve slope/basis (f30 vs VIX, f60/f30); gate on inversion, VVIX level/change, forecast realized vol (Guyon & Lekeufack path-dependent model in `reference/`) | Spikes from calm regimes (Feb 2018, Mar 2020) where the gate lags |
| H2 | Calendar spread on the VIX futures curve | Short f30, long f90/f120; hedge ratio estimated from past data only | Curve slope; beta- or volatility-weighted leg ratio | Parallel whole-curve shifts; prolonged backwardation |
| H3 | Momentum / trend overlay (filter or tilt, not standalone) | Scales H1/H2 exposure | SPY time-series momentum or curve-slope momentum | Sharp reversals; whipsaw |
| H4 | VIX futures roll/expiry timing (timing refinement of H1/H2) | Same as H1/H2 | Expiry calendar `F1x`–`F5x` | Effect small vs noise; interpolation artefacts in f-points around expiries |

### R1 stage rules

- **R1-a.** Rank candidates on investment rationale, information timing (what is known at decision time), and tradability only. **No backtests, performance statistics, or return-based screening of candidates** before the coordinator approves a rule. Descriptive inspection of data availability, fields, and calendars is allowed.
- **R1-b.** Options are not in the data; implied-vs-realized premium must be expressed through VIX futures. VIX and VVIX are signals only. Tradables: SPY, F1–F9, f30–f240 (via `f*w_ret`). Strategy must trade ≥2 supplied assets.
- **R1-c.** External data (e.g. WRDS) only if an approved rule needs it, with documented source, timestamps, cleaning, and tradability.
- **R1-d.** Output is a ranked memo; the user reviews it before the coordinator approves a rule. No rule is approved in this stage.
- **R1-e.** (R1 stage only) Stage model constraint (user, 2026-12-13): specialists run on `opus` at `medium` effort; no Fable and no high-effort runs, including escalations.

## Approved strategy (frozen 2026-12-13)

Approved by the user on 2026-12-13 from [R1_memo.md](research/R1_memo.md) with the user's changes. Frozen before any candidate result was computed. Any change after this point needs a dated amendment here and reopens the affected verified tasks. Items marked *(coordinator default)* fill gaps in the user's instruction. They are frozen too, and the user can override them.

### Portfolios

All three use the same base sizing and the same trailing SPY beta hedge. Weights are fractions of NAV. Cash and leverage financing earn 0%.

| ID | Futures position | Role |
| --- | --- | --- |
| P0 | Short f30 (`f30w_ret`), ungated | Primary benchmark for P1 |
| P1 | P0 plus the inversion gate: flat at close t when `f60_t < f30_t` | Strategy |
| P2 | Short f30, long h_t·f90 (`f90w_ret`), with the minimum-variance hedge h_t = Cov(f30w_ret, f90w_ret) / Var(f90w_ret) | Calendar-spread variant. Ungated, like P0, so it measures the spread's own spike protection |

- **A1 Hedge.** β_t is the OLS slope of the futures leg's daily return (unit short f30 for P0/P1; unit spread for P2) on `SPY_ret`, over the trailing 126 trading days ending at t *(window from the R1 memo)*. SPY weight = −β_t × futures-unit weight. h_t uses the same 126-day window.
- **A2 Sizing.** The hedged unit portfolio is u_t = futures unit + β-hedge. Its trailing volatility σ_t is the annualized (√252) standard deviation of u's daily returns over 63 trading days ending at t *(coordinator default)*, computed with the current β_t and h_t applied to past returns. The scale is k_t = 0.10 / σ_t. **No zero floor and no slope scaling.** In P0 and P2, the base sizing never cuts exposure to zero. Only the P1 gate does.
- **A3 Caps.** Short-f30 notional is capped at 0.25 of NAV (|w_f30| ≤ 0.25). Gross exposure (sum of |weights|, including SPY and f90) is capped at 2×. If a cap binds, all legs scale down together, so the hedge ratios are preserved.
- **A4 Warm-up.** The first weight is set once 126 return days of history are available. Every window reports its warm-up period.

### Timing and execution

- **T1.** Every input is observed at close t. Weights decided at close t earn the row t+1 returns, the same convention as S1.
- **T2.** The P1 gate is checked daily at close t. Exit is immediate (w = 0 for t+1). Re-entry happens at the first close where `f60_t ≥ f30_t`, at the full target weight. The no-trade band does not apply to gate transitions.
- **T3 No-trade band.** While invested, weights are resized only when the target short-f30 weight differs from the held weight by more than 10% of the held weight *(coordinator default)*. Otherwise the held weights are kept.
- **T4 Delay sensitivity.** A one-session delay variant: weights decided at close t earn row t+2 returns. Reported alongside the base case.

### Data treatment

- **DT1.** S1 keeps the workbook values as they are. That is already verified and not reopened.
- **DT2.** For P0–P2, flag suspect `f30w_ret` and `f90w_ret` values: exact zeros, `NA`, and days where the leg's prior-day F-contract basket moved but the published value did not.
- **DT3.** Reconstruct a flagged return from F1–F9 only if the prior-day interpolation basket supports it. That means every contract with positive prior-day weight is priced on both days, at least one of them moved, and the basket has no spot-VIX node. Otherwise keep the published value (`NA` becomes 0) and flag it.
- **DT4.** Base case: reconstructed returns where DT3 allows. Sensitivity: published values throughout. Log every flagged day, the action taken, and both values.

### Evaluation

- **E1 Windows.** Design: 2007-01 to 2016-12. Validation: 2017-01 to 2018-12. Held-out: 2019-01 to 2024-05-31, **locked**. D1 reports design and validation only. The held-out window is run once in D2, after D1 is verified, with no parameter changes afterwards. Trailing estimators may use data from before a window starts.
- **E2 Metrics.** Arithmetic and geometric annual return, volatility, Sharpe with a 0% risk-free rate, maximum drawdown with its dates, share of days invested, and turnover. Use at least 5 decimals.
- **E3 Comparisons.** P1 against P0 at base sizing, plus a **matched-volatility** P0 against P1 comparison: P0 is rescaled by a constant so its realized volatility equals P1's within each reported window. This is an ex-post diagnostic and is labelled as one. Also compare P2 against P0, and every portfolio against the S1 sample strategy and SPY.
- **E4 Turnover and costs.** Turnover per year (sum of |Δw|, both target-weight and drift-adjusted) against the sample's 66.8×. Net returns at costs of 0, 5 and 10 bp per unit of turnover.

### Pre-registered D2 extensions (not part of D1)

- **X1 PDV stress signal.** Spread = VIX_t − RVhat_t, where RVhat is a horizon-matched forecast (30 calendar days ≈ 21 trading days) of annualized SPY close-to-close realized volatility. It comes from the Guyon & Lekeufack path-dependent volatility model, refitted walk-forward (expanding window, annual refit, purge of h days, no published parameters). Do not use f30 − RVhat. The signal will be evaluated as a P1 gate alternative. Detailed in R2 below.
- **X2 Diagnostics only.** SPY trend and curve-slope momentum, and the VIX-futures expiry and roll windows (`F1x`–`F5x`). These are descriptive conditioning of P0–P2 results. They are not trading rules and must not change P0–P2.

### Amendment D1b (2026-12-13, user decision)

**Justification: intent, not results.** The frozen T3 band tested only the f30 leg. The 0.25 f30 cap pins that target on 63–100% of days, so the SPY and f90 hedge legs were almost never refreshed: P2's hedge was never reset after 2007-07-05 (`results/D1/band_cap_diagnostics.csv`). That defeats the intent of A1, a hedge that tracks trailing β and h. The amendment was decided after the design and validation results of the original rule had been seen, and before any held-out computation. The write-up must disclose this. `results/D1` is kept unchanged as the record of the original frozen rule.

- **T3 (amended).** The f30-only no-trade band is dropped. Every invested portfolio refreshes all legs (f30, SPY, f90) to their current targets under A1–A3 on one fixed weekly schedule. The refresh happens at the close of the last trading day of each calendar week *(coordinator default)*. If that day falls in the 3 trading days before an F1 expiry, that week's refresh is skipped. The refresh happens regardless of how far f30 has drifted. Between refreshes, weights are held as constant fractions of NAV, the same as in D1.
- **T2 (unchanged).** P1 checks the gate daily: exit is immediate, and re-entry happens at the first close where `f60_t ≥ f30_t`, at the full current target, off the weekly schedule. The first entry after warm-up also happens at the first eligible close, at full target.
- **Unchanged.** A1–A4, T1, T4 (one-session delay), DT1–DT4, E1–E4 and the locked held-out window.
- **Added D1b outputs.**
  - (i) Per-leg P&L attribution by calendar year: f30, SPY and f90 contributions, Σ w_{t−1}·r_t per leg.
  - (ii) A Feb-2018 episode table. Daily rows from 2018-01-26 to 2018-02-28 *(coordinator default)* show P0, P1 base and P1 with the one-session delay side by side: weights, daily return, cumulative return, and gate state.
  - (iii) Every cost result is labelled **"synthetic-leg turnover proxy (excludes basket rolls)"**. Turnover counts weight changes in the constant-maturity f-legs and SPY only. The roll trading inside the f30/f90 baskets is not counted.
- **P3 (P1 without the SPY hedge): rejected 2026-12-13.** Unhedged short f30 trades only one supplied asset, so it fails the ≥2-asset requirement. It would also be declared after validation results were seen, and reported only on held-out, with no design or validation evidence to support choosing it. The f30-leg attribution in (i) already shows what the hedge contributes.

### R2: walk-forward PDV stress gate (added 2026-12-13, user)

R2 refines X1 and is research only. No backtests, no strategy or signal returns, no P&L, and no return-based selection. The researcher writes only to `project/research/`. The core strategy, D1/D1b and the held-out window are untouched. Implementation starts only after D1b is verified.

- **R2-a. Signal.** gap_t = VIX_t − RVhat_t. RVhat_t is a SPY-only Guyon–Lekeufack forecast of SPY realized volatility over the next 21 trading days, using information up to close t.
- **R2-b. Choices the memo must fix, in this order, before any check is run:**
  - the forecast target and its units (volatility or variance), with the reason;
  - the walk-forward fit: expanding window, refit schedule, purge or embargo, and burn-in;
  - the gate rule and its threshold, set from design-window signal values only. Zero and percentile thresholds are compared on rationale, not on returns.
- **R2-c. Descriptive check.** After R2-b is fixed, report signal values only: would each gate have been closed before 2018-02-05 and before 2020-02-24, under base and one-session-delay timing? Compare against the inversion gate (f60 < f30). **2020-02-24 falls in the locked held-out window.** This check looks at signals only (VIX, SPY-based forecasts, f30/f60 levels) and does not change R2-b. It must be disclosed in the write-up.
- **R2-d. D2 test design.** P4 = P1 with the R2 gate in place of the inversion gate, using the same D1b mechanics.
- **R2-e. Pre-commitment.** P4 is reported on the held-out window regardless of its validation results.

### S3: characterize the sample strategy's allocations (added 2026-12-13, user)

Researcher, descriptive only. S3 does not change the S1 replication or any approved portfolio.

- **S3-a. Rows.** Only allocation dates in design and validation (2007-01 to 2018-12-31). No allocation or return row from 2019 or later is used.
- **S3-b. Ex-ante fit.** Regress or classify `SPY_alloc[t]` and `f30_alloc[t]` from `project.sampleStrategy` on signals known at close t:
  - curve slope (f60/f30 − 1);
  - basis (f30 − VIX);
  - VIX level;
  - VVIX level;
  - SPY trend.

  The memo states each feature's formula and timestamp.
- **S3-c. Ex-post fit.** Separately, regress or classify the same allocations on the returns at t+1 to t+5 (`SPY_ret` and `f30w_ret`). The S1 timing applies: the allocation at t earns the return at t+1.
- **S3-d.** Treat blank allocations as their own class, or model them explicitly. Report the fit for each specification: R² or out-of-sample accuracy, using a time-split or cross-validation that respects time order within design and validation only.
- **S3-e. Look-ahead flag.** Flag evidence of look-ahead, meaning the ex-post fit materially exceeds the ex-ante fit, with how strong that evidence is and its caveats. Mechanical overlap is one caveat: an allocation at t is judged against the return it then earns at t+1.

### R2 approved (2026-12-13, user)

P4 is defined by [R2_memo.md](research/R2_memo.md) §§1–5, with these decisions:

- **(a) Refit cutoff, inclusive.** A training pair is excluded only if target_end > refit_row − 21, that is, the 21-row target window must end at least 21 rows before the refit row. This is equivalent to the memo's t ≤ i(d) − 42.
- **(b) Design forecast boundary.** The last design forecast date is 2016-11-30. Its 21-row target window ends inside the design window.
- **(c) Threshold.** P4 uses the zero threshold: closed at close t if VIX_t − RVhat_t < 0. Retained variants:
  - V1: threshold c = −1.08933;
  - V2: closed if either the inversion gate or the PDV gate is closed;
  - V3: parameters frozen at the 2016-12-30 fit.
- **(d) Design comparison.** Uses the common window 2010-01-05 to 2016-12-30 for P4, V1–V4, P0 and P1.
- **(e) α1 bound.** The change of the α1 lower bound from 1.05 to 0.5 is accepted as disclosed in the memo.
- **(f) Held-out signal look.** The θ_2020 fit uses SPY data from 2019, and memo §4.2 shows Feb-2020 signal levels. This is logged in PROGRESS and must be disclosed in the write-up.
- **V4.** P4 with RVhat replaced by trailing 21-day annualized close-to-close SPY realized volatility, in vol points, known at close t. Its inclusion is justified by forecast RMSE and bias on design-window targets, not by returns. It is reported on the same basis as V1–V3.
- **Mechanics.** P4 and V1–V4 use the D1b engine (weekly all-leg refresh, daily gate checks, immediate exit, re-entry at full target), with the base timing and the one-session-delay variant. Design and validation windows only, until the held-out run.

### Held-out analysis plan (frozen before any held-out run; added 2026-12-13, user)

- **H-a. Single run.** One held-out run, in one process (the D2a driver), (2019-01-01 to 2024-05-31) covers every pre-registered portfolio: P0, P1, P2, P4 and V1–V4, each with base and one-session-delay timing, plus the S1 sample and SPY. No parameter, rule or code change follows it. Any defect found afterwards is fixed and reported as a disclosed correction alongside the original output.
- **H-b. Primary comparisons:**
  1. P1 against P0 at matched volatility, where P0 is rescaled by a constant to P1's realized held-out volatility (ex-post scaling, disclosed);
  2. P2 against P1.

  Every other comparison is secondary and labelled as such, including P4 against P1, V1–V4, the delay variants, the sample and SPY.
- **H-c. Inference.** Stationary block bootstrap (Politis–Romano), with paired resampling of the two daily return series on common dates. It gives 95% percentile confidence intervals for the Sharpe difference and the max-drawdown difference. Settings *(coordinator default)*: mean block length 21 trading days, 10,000 resamples, fixed seed recorded. The same procedure applies to secondary comparisons and to H-f.
- **H-d. Flagship for the pitch: P2** (user decision 2026-12-13, recorded before any held-out run). Chosen on design and validation evidence from `results/D1b/metrics.csv`. P1 remains the approved research strategy.
  - **Rationale:**
    - Lower turnover proxy: 4.35× against 15.40× in design, 4.26× against 21.03× in validation.
    - Stronger design Sharpe: 0.73213 against 0.61648.
    - Much smaller loss of Sharpe under the one-session delay:
      - P2: design −0.00919, validation +0.01196 (0.73213→0.72294; −1.70678→−1.69482);
      - P1: design −0.01540, validation −0.17845 (0.61648→0.60108; −0.90811→−1.08656).
  - **Must be disclosed:**
    - P2's weaker base-timing validation: arithmetic return −0.09823 against P1's −0.07025, Sharpe −1.70678 against −0.90811.
    - P2's loss on 2018-02-05: −0.02748 base and −0.03541 delay. Base P1 was flat that day (0); delayed P1 lost −0.19177.
- **H-f. Pre-registered pitch test** (held-out, reported separately from the H-b primary research comparisons). The claim is that P2 loses less from a one-session delay than P1 does.
  - **Definitions:** Δ_X = Sharpe(X, base) − Sharpe(X, delay), on held-out daily returns with rf = 0. The test statistic is D = Δ_P1 − Δ_P2.
  - **Inference:** the H-c stationary bootstrap, with the same resampled indices applied to all four series (P1 base, P1 delay, P2 base, P2 delay) on common dates, gives a 95% percentile CI for D.
  - **Verdict, fixed now:**
    - "supported" if D > 0 and the CI lies entirely above 0;
    - "directionally consistent, not significant" if D > 0 and the CI includes 0;
    - "not supported" if D ≤ 0.
  - **Companion statistic:** the same test on the arithmetic annual return, reported alongside the Sharpe test without changing the verdict.
- **H-e. Costs.** Net results at 0, 5 and 10 bp per unit of the synthetic-leg turnover proxy (excludes basket rolls), as in E4.

### Post-held-out descriptive stage (added 2026-12-13, user; no rule changes)

Neither task changes P0–P2/P4, the D2 outputs or any decision above (H-a). Neither one tests significance on strategy returns for selection.

- **D2x (X2 detail).** The developer runs a time-boxed, optional task that writes only to `project/results/D2x/` and `project/src/diagnostics/`.
  - **D2x-a Trend.** The SPY 12-month TSMOM state is the sign of log(SPY_t/SPY_{t−252}) at decision close t. Report P1 and P2 base daily returns (mean, vol, Sharpe, day count, contribution) and P1 gate-closed days by state, for each window.
  - **D2x-b Expiry.** Report P1 and P2 returns and gate events (exits, re-entries, closed days), bucketed by trading days to F1 expiry at decision close t. Flag days whose f30 or f60 basket has a positive-weight spot-VIX node.
  - **D2x-c Slope artefacts.** Compare the interpolated slope (f60/f30 − 1) with a contract slope (F2/F1 − 1, and F3/F2 − 1 when F1 has ≤ 2 trading days left). Report how often the gate state disagrees, by expiry bucket.
  - **Review.** The reviewer runs a light spot-check of the numbers against the files.
- **R3-lite (VIX z-score, further research only).** The coordinator does this one.
  - **Signal.** z_t is the 126-day z-score of log VIX, computed from the 126 sessions before t (the window excludes t).
  - **Inference window.** Design only, ending 2016-12-30. 2017–2018 is reported as descriptive, and 2019 to 2024-05 is reported as descriptive and labelled "reused holdout".
  - **Report:**
    1. corr(z, basis) and corr(z, slope), where basis = f30 − VIX and slope = f60/f30 − 1;
    2. regression of the 5-day log change in spot VIX on z;
    3. regression of the 5-day forward P2 base return on basis + slope, with and without z, giving the incremental R² and the z coefficient.

    Use Newey-West SEs with lag 4, and include an episode-concentration check.
  - **Output.** One page at `project/research/R3_note.md`.

### P1: write-up and pitch (added 2026-12-13, user)

The reporter (sonnet) writes both documents in `project/report/`. The process runs in two gates: an outline (`report/OUTLINE.md`) goes to the user for review, then the drafts follow. The reviewer checks every number against its source and checks the drafts against the rubric (`project.pdf` pp. 1 and 6).

- **P1-a Sources.**
  - Every number comes from the verified D2 outputs (`results/D2/`) or from the PROGRESS.md disclosure log, and each is traceable to a file and a row.
  - Named supporting files are allowed only for the items that require them:
    - `results/D2x/` (descriptive attribution);
    - `research/R3_note.md` with `research/R3_code/out/` (further research);
    - `research/S3_memo.md` (sample characterization);
    - `results/D1b/unit_checks.csv` (f-point level and return identity checks, D1 sample);
    - `results/D1b/metrics.csv` (2017–2018 validation figures).
  - Use 5 or more decimals where precision matters.
- **P1-b Technical write-up.**
  - It leads with the research question and the two H-b primaries:
    - H-b(1) is not supported. The whipsaw diagnosis explains it, but it is not a tested fix.
    - H-b(2) is supported: the CI excludes 0.
  - It then gives a reproducible P2 specification covering the f30/f90 spread, minimum-variance h, the SPY hedge, sizing and caps, the weekly refresh, the timing convention and data treatment.
  - It includes P2's weaker 2017–2018 validation, and states that the H-f delay test was not supported.
- **P1-c Pitch.**
  - It leads with P2 held-out base results: arithmetic return 0.08756, Sharpe 1.45826, MDD −0.03683, from `results/D2/metrics.csv`. It states that the flagship was fixed before the holdout (H-d).
  - The S1 sample is shown on common dates and labelled secondary. It is described as a legitimate SPY-hedged carry trade per S3 ("no evidence of look-ahead found"; S3 was not independently reviewed).
- **P1-d Both documents** cover:
  - P2's expiry concentration, in its own paragraph. It gives the front-contract convergence reading and the identity and contract-slope checks against interpolation artefacts. It places the synthetic-leg cost proxy, which excludes basket rolls where P2 earns, next to P2's headline numbers.
  - Disclosures: the cost proxy, the R2 signal-only held-out look, the PDV refit bound hits, and the wording error in D2 NOTES.md.
  - D2x as descriptive attribution, with no "share of total" figures from windows whose totals are near zero.
  - R3-lite in further research, with reused-holdout figures labelled descriptive, and R4 as the next step.
- **P1-e Format (user, 2026-12-13).**
  - **Technical report.** It follows `homework7/report`: `template.tex` with `@@Placeholder@@` tokens is filled by a script from the result files into `main.tex`, using the same preamble, title block and "Summary of answers" opening. It is packaged like `homework7/submission`: PDF, .tex, `CONTENTS.md`, `research_manifest.json` and `verification_summary.json`. Files are written under `project/report/` and `project/submission/`.
  - **Pitch.** It follows `homework2/report/presentation/Investor_Presentation.tex`: Beamer 16:9 with the same theme and structure, script-generated figures and `Presenter_Notes.md`.
  - **Numbers.** Every number in either document comes from placeholders or scripts. None is typed by hand.
  - **Visual check.** Both PDFs are rendered and checked for figures, captions, overflow and page breaks.
- **P1-f Outline defaults adopted (2026-12-13).** The user answered format only, so the defaults in the outline's §0 apply:
  - Q1: the author line follows the HW7 title block;
  - Q2: the terms slide is a placeholder;
  - Q3: H-b(1) reads "not supported; point estimate negative, CI includes 0";
  - Q4: S1 is shown on held-out and validation only;
  - Q5: tectonic;
  - Q6: the no-grid limitation is stated;
  - G9: D1b design rows may be used only for the pre-registered H-d rationale.

  The user can override any of these at draft review.
- **R4 (next step, proposal only; coordinator definition).** A pre-registered test of whether the VIX z-score adds futures P&L beyond the curve.
  - Target: f30w_ret, or the P1/P2 return.
  - Signal: z orthogonalised to basis and slope.
  - Rule: a gate fixed in advance and judged by its incremental effect on P1/P2.
  - Data: a fresh sample (data after 2024-05, or another market).
  - Not run in this project.

## Pre-submission QA stage (added 2026-12-13, user)

### Constraints

These apply to every task in this stage. They add to H-a.

- P2 remains the flagship.
- Frozen specifications and the primary held-out results stay unchanged.
- No parameter is selected on held-out data.
- D1, D1b, D1c, D2 and D2x outputs are never overwritten.
- The original held-out experiment is not reopened. Frozen held-out daily outputs may be used for diagnostics labelled "retrospective, descriptive"; these are not confirmatory evidence.
- Negative results and limitations are preserved.
- Use the shared interpreter only.
- Builds run in scratch outside OneDrive, and their outputs are copied back.
- Nothing is committed, pushed or submitted.

### Tasks

- **R5 Economic rationale (researcher).** Memo at `research/R5_rationale.md`.
  - Topics: maturity dependence of VRP; front end versus back end; the decomposition E_t[R_{t+1}] = k_t(−μ30 + h_t μ90 − β_t μSPY); minimum variance ≠ positive mean; conditions for the front premium to exceed the hedge cost; curve shape, shocks, relative repricing and convergence; regime dependence; whether the evidence supports the mechanism or is only consistent with it.
  - Every citation is verified (authors, title, journal, year, claim), and the existing report citations are audited.
  - Includes a concise P4 math specification (features, objective, timing).
- **D3 P2 sensitivity (developer).** Design and validation only, with data truncated at 2018-12-31. One factor at a time:
  - Parameters: β/h window 63 or 252 (base 126); σ window 21 or 126 (base 63); f30 cap 0.15 or 0.35 (base 0.25); vol target 0.08 or 0.12 (base 0.10); refresh daily or biweekly (base weekly).
  - Protocol documented first. Comparisons on common dates. The baseline must reproduce `results/D1b` exactly.
  - Report arithmetic return, vol, Sharpe, MDD, turnover and cap-binding frequency by window.
  - No recommendation and no adoption. Output to `results/D3_sensitivity/`.
- **D4 Retrospective held-out diagnostics (developer).** From frozen D2 outputs only. Output to `results/D4_retro/`.
  - Independently check three preliminary figures: about 95.01% of days at the cap; ex-2020 return 4.71%, vol 4.07%, Sharpe 1.15783; Jan-2022 to May-2024 return 0.81%, vol 3.70%, Sharpe 0.21923.
  - Cap binding: share of invested days versus share of refresh decisions.
  - Unconstrained versus realized vol-target scale.
  - Leg attribution before 2022 and after 2021.
- **Q5/Q6 Report and pitch revisions (reporter).** These revise the user's current versions; they are not rebuilt. They follow §5–§6 of the user's brief of 2026-12-13.
- **Q7 Reproducibility and packaging (developer).**
  - (A) Reproduction instructions that use a fresh outdir. Archived results are never modified.
  - (B) The whole package is regenerated last.
  - (C) A portable dependency file, tested from a clean extraction.
- **Q8 Final adversarial review (reviewer).** Findings are classed critical, major or minor. Critical and major findings go back to the owner and are re-verified.
- **Checkpoint.** After D3 and D4 are verified, stop and report to the user before Q5/Q6. The user decides the framing if a result materially weakens the P2 case.
- **Outside-assistance disclosure.** The user decides it. The coordinator flags it and drafts options only.

## Decisions to record as work proceeds

| Decision | Status |
| --- | --- |
| Sample allocation date, return interval, and missing-value convention | Verified (S1, S2 PASS 2026-12-13): weights set at close of row t earn row t+1 return; blank allocation = flat, 0 return; cash earns 0%; `f30w_ret` used as reported, including 26 exact-zero days (kept to match workbook `sample_ret`). Headline metrics count flat days as 0; held-days-only reported alongside. |
| Zero `f30w_ret` days in strategy work (26 days; 23 stale F-contract quotes, 3 unexplained near F1 expiry) | Decided 2026-12-13: see DT1–DT4. |
| Original hypothesis, feature timestamps, rebalance rule, sizing, and benchmark | Frozen 2026-12-13: see Approved strategy (P0–P2, A1–A4, T1–T4). T3 amended 2026-12-13 (D1b). P3 rejected. |
| Evaluation windows, metrics, robustness grid, and any cost sensitivity | Frozen 2026-12-13: see E1–E4, X1–X2. |

## D5 portfolio context and market conditions (added 2026-12-14, user; descriptive only)

**Purpose.** Substantiate why P2 is interesting (diversification and convexity in a standard portfolio, project.pdf p. 6) and when it earns or loses. Retrospective and descriptive. The held-out window is spent.

**Constraints.** P2 rules, parameters, flagship status and every frozen spec stay unchanged. No selection, gate or filter is built from D5. S1, D1, D1b, D1c, D2, D2x, D3_sensitivity and D4_retro are never written. Outputs go only to `results/D5_context/`. No strategy is rerun. Shared interpreter only. If the blend improves nothing, say so and lead with conditions. Do not search over configurations beyond those listed here.

**Inputs and stitching.**
- P2 is `portfolio=P2, variant=base, data=recon`, column `ret` (zero cost), from `results/D1b/daily_returns_weights_{design,validation}.csv` and `results/D2/daily_long_heldout.csv`.
- SPY daily return is SPY close-to-close from `project.data.xlsx` (sheet `project.data`). Verify it against `results/D2/daily_paired_heldout.csv:spy_ret` on held-out dates.
- The stitched P2 series must equal the source CSVs exactly, with no gaps or duplicates.

**Windows.**
- Design: 2007-07-06 to 2016-12-30 (P2's first return date).
- Validation: 2017-01-03 to 2018-12-31.
- Held-out: 2019-01-02 to 2024-05-31.
- Full: 2007-07-06 to 2024-05-31.

**D5a blends.**
- Blend NAV is (1−w)·SPY + w·P2 for w ∈ {0, 0.10, 0.20, 0.30}, with no costs.
- Primary blend: rebalanced to target at the first trading day of each calendar month, drifting within the month. Check blend: daily-rebalanced.
- Metrics per window, to 5 decimals:
  - annualized arithmetic return (252 × daily mean), volatility (√252 × sd) and Sharpe (rf = 0)
  - max drawdown and worst calendar month
  - daily 5% CVaR (mean of the worst 5% of daily returns)
  - beta and correlation to SPY (daily)
  - downside beta: monthly blend on monthly SPY over SPY-negative months
  - the change of each metric against w = 0
- **Stress episodes (calendar dates fixed here):**
  - GFC 2008-09-01–2008-11-28
  - US downgrade 2011-08-01–2011-08-31
  - China deval 2015-08-10–2015-08-31
  - Volmageddon 2018-01-29–2018-02-28
  - Q4 2018 2018-10-01–2018-12-24
  - COVID 2020-02-19–2020-03-23
  - 2022 bear 2022-01-03–2022-10-12
- For each episode, compounded return and max drawdown for P2, SPY and the 20% monthly blend.
- **Worst-decile months:** P2's mean monthly return in SPY's worst-decile calendar months against the other months, per window and full. This is a contemporaneous co-movement description, not a decision rule; deciles are within each window.
- **Bootstrap:** the paired stationary bootstrap as in H-c (mean block 21, 10,000 resamples, seed 20261213) on daily returns, for Sharpe(20% monthly blend) − Sharpe(SPY), per window. Secondary and descriptive.

**D5b conditions.** The state is observed at decision close t and applied to P2's return earned on t+1. This is the next row's `ret`, where that row's `decision_date` is t or the prior session. Cutoffs are fixed before any data inspection:
- VIX level at t: <15, 15–25, >25.
- Front basis c1 = f30/VIX − 1: backwardation <0, mild contango [0, 0.10), steep contango ≥0.10.
- Slope c2 = f90/f30 − 1: backwardation <0, mild contango [0, 0.05), steep contango ≥0.05.
- SPY 21-day trend: sign of SPY_t / SPY_{t−21} − 1, split up or down. Zero counts as up.
- VVIX above or below its expanding median over workbook dates ≤ t, with a minimum of 252 observations. Earlier days stay unassigned. A tie counts as below.
- Statistics for each bucket in each window:
  - share of days
  - annualized mean
  - annualized Sharpe
  - hit rate (ret > 0 among non-zero days, and all days)
  - Newey–West t of the mean daily return (Bartlett, 5 lags)
  - contribution as summed daily return in pp (no share of total when the window total is near zero)
- **Mechanism:** daily leg contributions w_spy·r_spy, w_f30·r_f30, w_f90·r_f90, using the reconstructed leg returns the drivers used. They must sum to `ret` within 1e-10. Decompose them over:
  - calendar 2017
  - Feb 2018 (2018-01-29–2018-02-28)
  - COVID (2020-02-19–2020-03-31)
- The memo ends with a plain statement of when P2 earns and when it loses.

**Acceptance.**
- The script `src/diagnostics/d5_context.py` writes CSVs, `NOTES.md`, `checks.csv` and `inputs_sha256.csv` to `results/D5_context/`.
- Every frozen file hash is unchanged against `research/D5_review/frozen_hashes_before.txt`.
- An independent reviewer recomputes the headline numbers with separate code; any mismatch above 1e-9 blocks.
- **Write-up:** a new report section "Why P2 is interesting: portfolio context and conditions", with
  - one blend table
  - one stress table
  - one conditions table or figure
  - a "when it works / when it fails" paragraph
- The page-1 summary leads the interest argument with D5 and keeps the existing caveats. The report stays at 17 pages or fewer, in black and white, with numbers through the registry.
- The pitch changes at most two slides in the investment case, and the notes are updated.
- package.py checks are updated, the documents are rebuilt in scratch, and the changed pages are inspected. The run ends with `--record-reviewed` and a passing zip test.

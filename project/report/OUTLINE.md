# P1 gate 1: outline for the technical write-up and the investor pitch

Task P1, gate 1 (outline only, no drafting). Author: reporter. Sources: `SPEC.md` (P1-a to P1-d and the sections it cites), `PROGRESS.md` disclosure log, `project.pdf` pp. 1 and 6, and the files named in the number ledger (§4). Every ledger value was read from the named file in this session. Nothing in this file is a draft sentence for the documents.

Paths below are relative to `project/` unless stated.

---

## 0. Decisions needed from the user (read this first)

| # | Question | Default if no answer |
| --- | --- | --- |
| Q1 | Authors and group list for the title block, and whether any outside help must be disclosed (project.pdf p. 1 and p. 5). No source names them. | Placeholder, left blank. |
| Q2 | Pitch audience, the "ask" (AUM or working capital), fee terms, capacity. No source gives these, and no number may be invented. | The pitch states the strategy and evidence only, with a clearly marked "Terms: to be supplied by the sponsor" slide. |
| Q3 | H-b(1) wording. The point estimate is negative (ΔSharpe −0.14610) but the 95% CI [−0.59496, 0.31294] includes 0. "Not supported" is correct. "Under-performed" is true only of the point estimate. | "Not supported: the gate did not beat matched-volatility P0; the point estimate is negative, the CI includes 0". |
| Q4 | Include S1 design-window figures (D1b `design_common_S1` rows)? P1-a allows D1b metrics only for the 2017-2018 validation figures. | Use S1 on held-out (D2) and validation (D1b) only. |
| Q5 | Confirm the build tool. `tectonic` is on this machine (`~/.local/bin/tectonic`). `pdflatex`, `xelatex` and `latexmk` are not. | LaTeX built with tectonic. |
| Q6 | Whether the report may carry a short "limitations of robustness" statement that no parameter grid was run for P2 (the specification was frozen and the holdout is spent). See §6, gap G3. | Yes, included. |

---

## 1. Format, length and file paths (proposal)

Basis: project.pdf p. 6 asks for (1) a methodology explanation, (2) runnable code, (3) a results analysis with robustness and market-conditions discussion, (4) a capital-raising pitch book. p. 1 asks for a first-page summary of answers, at least 5 decimals, main formulas shown and explained, and clean structure. HW7 used `report/main.tex` -> `report/main.pdf` (9 pages, first-page summary, `booktabs` tables, vector PDF figures) with a `submission/` folder holding the PDF and `CONTENTS.md`. HW2 used a LaTeX presentation (`Investor_Presentation.tex`, 16:9, 21 slides) beside an 11-page report. I propose the same layout.

| Item | Proposal |
| --- | --- |
| Technical write-up | LaTeX, `article`, 11 pt, letter, 0.82 in margins (the HW7 preamble). Target 11 to 13 pages including tables and 6 figures, plus a 1-page appendix for reproduction. Hard cap 14 pages. |
| Pitch | LaTeX `beamer`, 16:9, 14 to 16 slides, speaker notes in a separate `Presenter_Notes.md` (HW2 pattern). The numbers on slides are only those in the ledger. |
| Source paths for the drafts | `report/writeup/main.tex`, `report/pitch/pitch.tex`, `report/pitch/Presenter_Notes.md`. |
| Figures | `report/figures/*.pdf`, generated later by `src/report/make_figures.py` from `results/` files only (no recomputation of strategy returns). |
| Built outputs | `report/writeup/main.pdf`, `report/pitch/pitch.pdf`. |
| Submission folder | `submission/` with the two PDFs under course-style names, `CONTENTS.md`, and the run commands. This folder is the last step, after review. |
| Table convention | Every table has row and column headings (`booktabs`, header row, first column labelled). The assignment's spreadsheet-printout rule is met by not pasting spreadsheet screenshots (see gap G6). |
| Decimals | 5 or more decimals for every return, Sharpe, drawdown and CI endpoint. Percent form is allowed only in prose beside the 5-decimal decimal-fraction value. |
| Figure and table captions | Each caption names its source file and window. Every held-out figure carries the label "held-out, spent, single run (H-a)". |

---

## 2. Technical write-up: section-by-section outline

Target pages in brackets. Tags in `[L#]` point to the number ledger in §4.

### W0. First-page summary of answers [1 page]
Required by p. 1. A boxed list answering each deliverable question in one or two lines:
- Strategy in one sentence (short f30 vs long h·f90 VIX-futures spread, SPY beta hedge, volatility-targeted).
- The two pre-registered primaries and their verdicts: H-b(1) not supported [L10-L12], H-b(2) supported [L13-L15].
- H-f not supported [L20-L22].
- P2 held-out base metrics [L1-L5], validation figures [L30-L35].
- Cost, expiry and attribution caveats in one line each.
- Where the code is and the one command that reproduces D2.

### W1. Research question and pre-registered primaries [1 page]
- Question: does a hedged short-volatility carry trade on the VIX futures curve have a better risk profile when (a) gated on curve inversion (P1 vs P0) or (b) built as a calendar spread (P2 vs P1)?
- Two primaries, fixed before the held-out run (H-b), one run (H-a), bootstrap rules (H-c).
- **H-b(1) NOT supported.** P1 vs P0 rescaled to P1's realized volatility (constant 0.80456; ex-post, disclosed). ΔSharpe = −0.14610, CI [−0.59496, 0.31294] [L10-L12]. P1's maximum drawdown is deeper than matched P0's by 0.00879 [L12]. Say plainly that the CI includes 0 (see Q3).
- Whipsaw diagnosis: gate flicker. 18 one-day closed spells carry 83% of the gap between base and delayed P1, the top 5 spells 89%, and the SVB-March-2023 cluster is −0.04435 (PROGRESS D2 row, review C5). Label as an explanation observed after the fact, **not a tested fix**. The P4 PDV gate (a candidate fix) did not rescue it either (secondary, [L67b]).
- **H-b(2) supported.** P2 vs P1 ΔSharpe = 1.43826, CI [0.33960, 2.43125] [L13-L15]. MDD difference +0.16301, CI [0.03947, 0.31835] [L15]. Caveat in one sentence: P2 has the weaker validation result (W6).
- State which comparisons are secondary (P4, V1-V4, delay, SPY, S1) and that the tier labels come from `comparisons.csv` column `tier`.

### W2. Strategy and rationale [1 page]
- Economic rationale: VIX futures term structure usually slopes upward in calm markets, so a short f30 position earns roll-down as the basket converges to spot VIX. The sample strategy (S1/S3) is a basis-carry trade of the same type. Risk: spikes (Feb 2018, Mar 2020).
- Why a spread: P2 is short f30 and long h·f90, which should dampen parallel shifts and spikes (R1 H2). This is a rationale, not a result.
- Instruments (tradable only): f30 and f90 (via `f30w_ret`, `f90w_ret`) and SPY. VIX and VVIX are signals only and P2 uses none of them for trading decisions (the gate belongs to P1). Meets constraint (a) at least two tradable assets and (b) no look-ahead.
- Implementation process in the market (p. 6 item 1): decision at close t using data stamped 4:00 pm (SPY) and 4:15 pm (futures), treated as synchronized per the assignment; weights earn row t+1 returns; one weekly refresh schedule; the f-point positions are synthetic, so a real implementation trades the F-contract baskets (this is the cost-proxy caveat, W7).

### W3. Reproducible P2 specification [2 pages]
Formulas typeset and explained, each with its SPEC label (p. 1 requires main formulas shown and explained):
1. Legs and unit portfolio. Short one unit of f30, long h_t of f90; r_spread,t+1 = h_t·r_f90 − r_f30 (sign convention to be stated exactly as in `src/strategy/engine.py`; the drafter checks the code, not memory).
2. Minimum-variance hedge: h_t = Cov(f30w_ret, f90w_ret) / Var(f90w_ret), 126-trading-day trailing window ending at t (A1).
3. SPY beta hedge: β_t = OLS slope of the unit spread's daily return on `SPY_ret`, 126 days ending at t; SPY weight = −β_t × futures unit weight (A1).
4. Sizing: u_t = unit spread + β-hedge; σ_t = √252 × stdev of u's daily returns over 63 days with current β_t, h_t applied to past returns; k_t = 0.10/σ_t; no floor, no slope scaling (A2).
5. Caps: |w_f30| ≤ 0.25 of NAV; gross exposure ≤ 2×; if a cap binds all legs scale together (A3). Cap-binding counts for context from `results/D1b/unit_checks.csv` (decision-days f30-cap binding 13078, gross-cap binding 124 over 6 runs, D1 sample) [L50].
6. Warm-up: first weight after 126 return days (A4). The held-out window carries estimators in from before 2019 (windows_warmup.csv: first base decision 2018-12-31).
7. Weekly refresh (amendment D1b): all legs reset to targets at the close of each calendar week's last trading day; skipped if that day is 1-3 trading days before an F1 expiry; weights held as NAV fractions between refreshes. Schedule numbers in the design/validation sample: 626 week-ends, 482 refreshes, 144 skips [L51]. Disclose the amendment reason: the original f30-only band plus the 0.25 cap froze the hedge legs (P2's hedge never reset after 2007-07-05), decided after seeing design and validation results of the original rule and before any held-out computation. `results/D1` is kept as the record of the original rule.
8. Timing (T1): inputs observed at close t, weights earn row t+1. Delay variant T4: weights earn row t+2.
9. Gate: P2 is ungated (the gate belongs to P1: flat at close t if f60_t < f30_t; T2).
10. Data treatment DT1-DT4: flagged `f30w_ret`/`f90w_ret` values, reconstruction only if the prior-day basket supports it; base = reconstructed, sensitivity = published; the DT4 sensitivity equals the base case in every held-out row (comparison row id DT4: all differences 0.00000), because both reconstructed days rebuild to exactly 0 and the "basket moved" flag was a false positive (PROGRESS D1b note 1). Held-out: 11 flagged days, all kept as published (PROGRESS D2 row). Sample facts for the anomalies list: 26 exact-zero `f30w_ret` days, 23 stale F-quotes, 3 unexplained near F1 expiry (2018-02-13, 2019-04-17, 2020-06-17) (PROGRESS S2 row). Also `NA` handling and SPY_ret = 0 on 2012-10-31 (PROGRESS S1 row). This covers the p. 3 request to report anomalies and missing-value treatment.
11. Windows (E1): design 2007-01 to 2016-12, validation 2017-01 to 2018-12, held-out 2019-01-02 to 2024-05-31 (1363 days) [L5].
12. Reproduction (appendix A): interpreter check (`$HOME/.venvs/sys-inv/bin/python`), commands `project/src/strategy/run_d1b.py`, `run_d2.py --window heldout --unlock-heldout --flagship P2 --outdir project/results/D2`, `project/src/diagnostics/d2x.py`, `project/research/R3_code/r3.py`, input SHA-256 `0dab7531…109e` (PROGRESS S1/D2 rows; full hash in `results/D2/NOTES.md`), bootstrap settings (block 21, 10,000 resamples, seed 20261213) from `results/D2/config.json`/NOTES. State that the held-out command was run once; the NOTES line 11 wording issue is in W9.

### W4. Evaluation design and inference [0.5 page]
- Metrics (E2): arithmetic and geometric annual return, vol, Sharpe (rf 0), max drawdown with dates, days invested, turnover. Define each. The geometric figure for P2 (0.08954558) exceeds the arithmetic (0.08756003) because the arithmetic figure is the daily mean × 252 and the geometric one is the compounded annualised NAV growth; define both exactly (G7).
- Comparisons (E3), matched-volatility P0 (ex-post diagnostic, labelled), stationary bootstrap (H-c), paired, 95% percentile CIs, same seed.
- Primary vs secondary tiers; no multiplicity adjustment is made for the 80 comparison rows, so secondary CIs are descriptive.

### W5. Held-out results, P2 and benchmarks [2 pages]
- Table T1: P0, P1, P2, S1 sample, SPY on the common 1363 held-out days: return, vol, Sharpe, MDD, days invested, turnover [L1-L9, L60-L69].
- P2 vs benchmark facts, stated even when unflattering: P2's arithmetic return 0.08756 is below SPY's 0.17470; ΔSharpe vs SPY +0.60205 with CI [−0.66512, 1.66712] includes 0; vs S1 sample +0.87776, CI [0.01369, 2.01984] (secondary) [L16-L18].
- Calendar-year table T2 (P0, P1, P2 base, SPY, S1) from `annual_returns.csv`: P2 is 0.10902 (2019), 0.29715 (2020), 0.08585 (2021), 0.03200 (2022), 0.01048 (2023), −0.02379 (2024, 5 months) [L70-L75]. The held-out result is concentrated in 2019-2021 and fades after.
- Per-leg attribution table T3 from `leg_attribution_annual.csv` (P2 base): f30 +0.70335, SPY −0.04590, f90 −0.18386 over the window, sum 0.47359 [L76-L79]. Reading: the f30 leg earns and f90 is a cost except in 2020 (+0.44240). Attribution is a sum of daily returns, not compounded.
- Distribution: skew 3.72508, excess kurtosis 70.84376, best day 0.06370732, worst day −0.02667672 [L6-L9]. Positive skew from the spread's spike protection (2020), not from a low-risk carry stream.
- Tail: the held-out maximum drawdown −0.03683 is a five-day event (2020-03-20 to 2020-03-24; recovery 2020-05-11). Place it beside the validation and design drawdowns (−0.19768, −0.18599) so the reader sees the held-out figure is the mildest of the three windows [L33, L36].

### W6. P2's weaker 2017-2018 validation and the delay test [1 page]
- Validation (D1b `metrics.csv`, 503 days): P2 base arithmetic return −0.09823, Sharpe −1.70678, MDD −0.19768; P1 base −0.07025, −0.90811, −0.18708. SPY +0.08339 / 0.64389; S1 +0.14724 / 0.94166 [L30-L39]. Design: P2 0.03609 / 0.73213, P1 0.04753 / 0.61648 [L36-L37].
- P2 lost 0.02748 on 2018-02-05 under base timing (−0.03541 under delay); base P1 was flat that day, delayed P1 lost 0.19177 [L40]. Feb-2018 episode table T4 from `episode_feb2018.csv`.
- The flagship was fixed before the holdout on design and validation evidence (H-d): lower turnover proxy (4.35316 vs 15.40134 design; 4.25595 vs 21.02550 validation), higher design Sharpe, smaller delay loss. Fixed by the user decision on 2026-12-13, recorded before any held-out run.
- **H-f not supported.** D = −0.40160, 95% CI [−0.72248, −0.07340]: P1 improved under the one-session delay (Δ_P1 = −0.29720) while P2 lost a little (Δ_P2 = +0.10441). Companion statistic on arithmetic return: D = −0.02938, CI [−0.05702, −0.00500] [L20-L23]. The pitch claim "P2 loses less from a delay than P1" is therefore refuted on held-out, which is the pre-registered verdict. Explain with the gate-flicker diagnosis (W1).
- P2 delay1 held-out: 0.08356, Sharpe 1.35385, MDD −0.05951 [L24-L26] (the delay hurts P2 a little).

### W7. Costs, turnover and expiry concentration [1.5 pages]
- Turnover and costs (E4, H-e): P2 drift-adjusted turnover proxy 4.36202 per year vs sample 55.72176 (ratio 0.06530); P1 18.83091; P0 4.96100 [L8, L80-L84]. Net at 5 bp: 0.08538 / 1.42197; at 10 bp: 0.08320 / 1.38568 [L27-L29].
- Label on every cost number: **"synthetic-leg turnover proxy (excludes basket rolls)"**. It counts weight changes in the constant-maturity f-legs and SPY only. The roll trading inside the f30 and f90 baskets is not counted. Place the sentence immediately under the P2 headline numbers in both documents, and say the omitted trading is concentrated where P2 earns (next paragraph). The cost sensitivity is therefore a lower bound on real trading costs, not an estimate.
- **P2 expiry concentration (its own paragraph).** Content:
  - Descriptive result (D2x `expiry_by_bucket.csv`, P2): P2 earns in the days closest to F1 expiry. Design: bucket 0-2 days holds 0.27523 of the 0.34243 window total (share 0.80374), 0-5 days 0.86363; held-out: 0-2 holds 0.23393 of 0.47359 (0.49395), 0-5 days 0.81894. The two buckets are 27.8% of held-out days (187 + 192 of 1363) [L90-L97].
  - Not stable in sign: in validation P2 loses in the 0-2 and 3-5 buckets (sum_ret −0.03417, −0.08040) [L98-L99], so expiry proximity is where the P&L is made or lost, not a reliable source of profit.
  - Reading offered, explicitly interpretive: near expiry the front contract converges to spot VIX and the f30 basket's weights roll onto the next contract, so the short-f30 / long-f90 spread captures the convergence of the front end relative to the back end. This reading is not tested by a separate experiment.
  - Why it is not an interpolation artefact: (i) the f30, f60, f90 level identity holds on every row of the D1 sample (max error 5.3e-09, 4.8e-09, 4.8e-09; rows above 1e-6: 0) and the f30w_ret / f90w_ret return identities hold on unflagged non-VIX-node rows (share within 1e-6 = 1.00000; max abs error 3.6e-08, 4.7e-08) (`results/D1b/unit_checks.csv`, rows 17-19; D1 sample, pre-2019 only) [L52-L55]; (ii) D2x slope-artefact check: interpolated slope (f60/f30 − 1) and contract slope (F2/F1 − 1, F3/F2 − 1 when F1 has 2 or fewer days) correlate 0.94372 (design), 0.94459 (validation), 0.91529 (held-out), and disagree on the gate sign on 3.01%, 2.19%, 3.38% of days (`slope_artefact.csv`, ALL rows) [L56-L61]. State limits: these checks cover the f30/f60/f90 construction and the P1 gate, not an independent test of P2's roll-window P&L, and the identity checks are on the pre-2019 sample only.
  - Costs link: because P2 earns where the basket rolls trade, the proxy that omits basket rolls is the weakest at exactly those days. Say so in this paragraph.
- Do not cite "share of total" for any cell whose window total is near zero (held-out P1 total 0.00928; validation P1 and design/validation P2 totals are not near zero but the sign pattern is unstable). Only P2 design and held-out shares are quoted, with their totals beside them.

### W8. Market conditions: when the strategy works and when it does not [1 page]
Required by p. 6 item 3. All descriptive, none a tested rule.
- Where P2 earned: front-end expiry windows, 2020 spike (+0.29715; per-leg f90 contribution +0.44240), steady carry years 2019 and 2021. Where it did not: the 2017-2018 validation window (Sharpe −1.70678) which contained the Feb-2018 spike; 2022-2024 near zero or negative.
- Trend state (D2x `trend_by_state.csv`): held-out P2 Sharpe 1.64620 in up-trend vs 1.26630 down-trend, positive in both; design 0.23010 up vs 1.81500 down; validation negative (up-only, 10 down days). Label as a descriptive conditioning from D2x, no trading rule. P1's gate: closed on 49% of down-trend days vs 8% of up-trend (design), 27% vs 11% (held-out) (PROGRESS D2x row) [L100-L104].
- Episodes: Feb-Mar 2020 (T5, `episode_feb_mar2020.csv`): P2 cumulative +0.17704 at 2020-03-20 then +0.13370 at 03-24 (the drawdown); Feb-2018 (T4).
- D2x is descriptive attribution only. State that no D2x number tests a hypothesis and that "share of total" is shown only where the window total is far from 0.

### W9. Disclosures [1 page]
One bulleted list, each with its source:
1. **Cost proxy**: excludes basket rolls (W7; amendment D1b item iii).
2. **R2 held-out signal-only look**: the θ_2020 PDV fit used 2019 SPY data and the R2 memo §4.2 displays Feb-2020 levels of VIX, RVhat, f30, f60 (signals only, no returns), which is a look into the locked window before the held-out run (PROGRESS R2 row; SPEC R2-c, R2 approved (f)). It does not touch P2 or P1 rules.
3. **PDV refit bound hits** (affect P4/V1/V2 only, not P2): α1 at its upper bound 6.0 in the 2020-12-31 refit (5.99999995, used for 2021) and the 2023-12-29 refit (5.99999999, used for 2024); α2 at its bound 6 in the 2009-12-31 to 2015-12-31 refits (`refit_log.csv`, column alpha1/alpha2) [L110-L113]. The α1 lower bound was changed from 1.05 to 0.5 (SPEC R2 approved (e)).
4. **`results/D2/NOTES.md` line 11** carries a smoke-run template wording ("run once, not run here"): the held-out command was in fact run once, to produce this directory. The file was left unedited under H-a; the log is in PROGRESS D2 row.
5. **Amendment D1b** after seeing the design and validation results of the original rule (W3 item 7); `results/D1` preserved.
6. **D1 had no independent reviewer pass** (user decision); D1b, D1c, D2a, D2 and D2x were reviewed (PROGRESS). S3 and R3-lite were not independently reviewed.
7. **Held-out spent**: single run; no parameter, rule or code change followed (H-a). Reused-holdout figures in R3 are descriptive.
8. **Ex-post matched-volatility diagnostic** (E3, H-b(1)).
9. **Dual use of validation**: validation informed the P2 flagship choice (H-d).
10. **P3 (P1 without the SPY hedge) rejected** on the ≥2-asset rule and the held-out-only evidence problem.
11. **Unexplained S1 features** (blank rule, 2/9 SPY/f30 ratio floor) from S3.
12. Absence of a parameter-sensitivity grid for P2 (G3).

### W10. Further research [1 page]
- R3-lite (research/R3_note.md): z_t = (log VIX_t − mean)/sd over the 126 sessions before t. Findings: corr(z, basis) −0.70, corr(z, slope) −0.72 in design (z largely restates the curve) [L120-L121]; spot VIX mean-reverts on z (−0.0236, t = −5.19; robust in leave-one-year-out) [L122]; for P2's 5-day forward return, ΔR² = +0.0039, z coefficient −0.00054 (t = −1.33) in design [L123-L124]. The increment is weak and GFC-driven: dropping 2008 flips the coefficient's sign (+0.0004, t = +1.14). 2017-2018 and 2019-2024 columns are labelled "descriptive; reused holdout" and carry no inference. No independent review.
- R4 (next step, per SPEC, proposal only, not run): a pre-registered test of whether the VIX z-score adds futures P&L beyond the curve. Target f30w_ret or the P1/P2 return; signal z orthogonalised to basis and slope; a gate fixed in advance and judged by its incremental effect on P1/P2; fresh data (after 2024-05 or another market).
- Other limits to list as further work: P2 parameter-robustness grid, basket-level cost model, other markets.

### W11. Conclusion and limitations [0.5 page]
- H-b(1) not supported, H-b(2) supported, H-f not supported. Why the strategy is "interesting" (p. 5 constraint c): low SPY correlation (−0.16866) and beta (−0.04963) on held-out, positive skew; but state that the 2017-2018 validation loss and the 2019-2021 concentration are the main risks.

### Appendix A. Reproduction and file map [1 page]
Run commands, environment policy (shared interpreter, no local venv), input hash, output directories, list of every source file in the ledger, and the statement that code runs unattended with these commands.

---

## 3. Investor pitch: slide-by-slide outline

Target 14 to 16 slides, 16:9. The pitch uses the same figures, regenerated at slide size.

| # | Slide | Content (claims) | Ledger |
| --- | --- | --- | --- |
| 1 | Title | Strategy name placeholder, authors (Q1), date; "backtest, not a track record". | |
| 2 | Headline, P2 held-out | 0.08756 arithmetic return, 1.45826 Sharpe, −0.03683 max drawdown, vol 0.06004, 1363 days 2019-01-02 to 2024-05-31. State directly below: the flagship was fixed before the holdout (H-d), the held-out window was run once. | L1-L5 |
| 3 | Placing the headline | Same slide or next: cost-proxy label under the numbers ("synthetic-leg turnover proxy (excludes basket rolls)"): net 0.08538 / 1.42197 at 5 bp, 0.08320 / 1.38568 at 10 bp. Plus: validation was negative. | L27-L29, L30-L35 |
| 4 | What it is | Short f30, long h·f90, SPY beta-hedged, vol-targeted to 10%, caps, weekly refresh. One formula line each (h, β, k). | W3 |
| 5 | Why it should work | Term-structure carry and front-end convergence; spread dampens spikes; honest rationale vs. evidence. | W2 |
| 6 | Research discipline | Pre-registration, locked holdout run once, bootstrap rules, independent re-implementation by reviewer (D2-R PASS: matches all 1363 rows within 5e-11). | PROGRESS D2 |
| 7 | Primary results | H-b(1) not supported (ΔSharpe −0.14610, CI [−0.59496, 0.31294]); H-b(2) supported (1.43826, CI [0.33960, 2.43125]). | L10-L15 |
| 8 | Performance vs benchmarks | Equity curve plus table: P2, P1, P0, S1 sample, SPY on common dates. S1 is labelled secondary. | L1-L9, L60-L69 |
| 9 | The S1 sample, secondary | On common dates (held-out 1363 days): 0.05832 arithmetic, 0.58049 Sharpe, −0.14940 MDD, 0.65444 days invested, turnover 55.72176. Described as a legitimate SPY-hedged VIX basis-carry trade; S3: "no evidence of look-ahead found" (design and validation rows only; S3 not independently reviewed). Validation: 0.14724 / 0.94166. | L60-L66, L38-L39 |
| 10 | When it makes money | Calendar-year bars (2019 to 2024) and per-leg attribution. Admit the fade after 2021. | L70-L79 |
| 11 | Expiry concentration | The paragraph of W7 in slide form: front-contract convergence reading, identity and slope checks, cost proxy excluding basket rolls where P2 earns. | L52-L61, L90-L97 |
| 12 | Risks and the 2017-2018 loss | Validation −0.09823 / −1.70678; 2018-02-05 loss −0.02748; H-f not supported (D −0.40160, CI [−0.72248, −0.07340]); delay P2 1.35385. | L20-L26, L30-L40 |
| 13 | Costs and capacity | Turnover proxy 4.36202 vs sample 55.72176; basket rolls excluded; no capacity numbers are available in the sources (G5). | L80-L84 |
| 14 | Disclosures | Compact list from W9 (cost proxy, R2 signal look, PDV bound hits, NOTES line-11 wording, D1b amendment, spent holdout). | W9 |
| 15 | Further research | R3-lite findings (VIX reversion real; z restates the curve; weak, GFC-driven increment; reused-holdout descriptive) and R4. D2x shown as descriptive attribution only. | L120-L124 |
| 16 | Terms and next steps | Placeholder (Q2). | |

Optional appendix slides (not counted): H-d flagship rationale table; bootstrap settings; reproduction command.

Pitch rules: no number outside the ledger; every slide with held-out numbers shows the "held-out, run once" tag; no claim that P2 beats SPY on return (it does not); no "share of total" where totals are near 0.

---

## 4. Number ledger

Values were read from the named files in this session. "Row" is the row selector in the CSV; "col" is the column name. Values are shown to the file's stored precision (rounded to 8 decimals at most). Window = held-out (2019-01-02 to 2024-05-31, n = 1363) unless stated.

### 4.1 P2 held-out headline (`results/D2/metrics.csv`, window heldout, cost_bp 0)

| ID | Quantity | Value | Row (series) | Col |
| --- | --- | --- | --- | --- |
| L1 | P2 arithmetic annual return | 0.08756003 | P2 base | ann_return_arith |
| L2 | P2 Sharpe, rf 0 | 1.45825670 | P2 base | sharpe_rf0 |
| L3 | P2 max drawdown | −0.03682910 | P2 base | max_drawdown |
| L4 | P2 annualised vol | 0.06004432 | P2 base | ann_vol |
| L5 | n_days; start; end | 1363; 2019-01-02; 2024-05-31 | P2 base | n_days, start, end |
| L5b | MDD peak, trough, recovery | 2020-03-20; 2020-03-24; 2020-05-11 | P2 base | mdd_peak, mdd_trough, mdd_recovery |
| L5c | P2 geometric annual return | 0.08954558 | P2 base | ann_return_geom |
| L6 | skew | 3.72508224 (file shows 3.72508) | P2 base | skew |
| L7 | excess kurtosis | 70.84375780 | P2 base | excess_kurt |
| L8 | turnover proxy, drift-adjusted / target | 4.36202394 / 0.44079316 | P2 base | turnover_proxy_drift_adj_annual / turnover_proxy_target_annual |
| L9 | best / worst day | 0.06370732 / −0.02667672 | P2 base | best_day / worst_day |
| L9b | beta_spy / corr_spy | −0.04963383 / −0.16866236 | P2 base | beta_spy / corr_spy |
| L24 | P2 delay1 arithmetic return | 0.08356354 | P2 delay1 | ann_return_arith |
| L25 | P2 delay1 Sharpe | 1.35385159 | P2 delay1 | sharpe_rf0 |
| L26 | P2 delay1 MDD | −0.05951076 | P2 delay1 | max_drawdown |
| L27 | P2 net 5 bp arithmetic / Sharpe | 0.08537902 / 1.42197464 | P2 base net 5bp (turnover proxy) | ann_return_arith / sharpe_rf0 |
| L28 | P2 net 10 bp arithmetic / Sharpe | 0.08319801 / 1.38568302 | P2 base net 10bp (turnover proxy) | ann_return_arith / sharpe_rf0 |
| L29 | P2 net 5 / 10 bp MDD | −0.03695715 / −0.03708519 | same two rows | max_drawdown |

Headline triple verified: 0.08756003, 1.45825670, −0.03682910 match the dispatch and SPEC P1-c. The same triple also appears in `results/D2/flagship.csv` (section metrics, item "P2 base": 0.08756, 1.45826, −0.03683 at 5 decimals).

### 4.2 Primary and secondary comparisons (`results/D2/comparisons.csv`; ΔSharpe and CI columns `diff_sharpe`, `sharpe_diff_ci_lo`, `sharpe_diff_ci_hi`; MDD columns `mdd_diff_point`, `mdd_diff_ci_lo`, `mdd_diff_ci_hi`)

| ID | Quantity | Value | Row (id / comparison) |
| --- | --- | --- | --- |
| L10 | H-b(1) P1 vs matched-vol P0, ΔSharpe | −0.14610142 | tier primary, id H-b(1), "P1 base vs P0 base matched-vol (x0.80456)" |
| L11 | H-b(1) CI | [−0.59495860, 0.31293598] | same |
| L12 | H-b(1) MDD diff; CI | −0.00878650; [−0.15278210, 0.08218353] | same |
| L12b | P1 / matched P0 arithmetic return; Sharpe | 0.00171562 / 0.01424730; 0.02000166 / 0.16610309 | same; cols a_ann_arith, b_ann_arith, a_sharpe, b_sharpe |
| L13 | H-b(2) P2 vs P1, ΔSharpe | 1.43825504 | tier primary, id H-b(2), "P2 base vs P1 base" |
| L14 | H-b(2) CI | [0.33959516, 2.43124743] | same |
| L15 | H-b(2) MDD diff; CI | 0.16300680; [0.03947250, 0.31834580] | same |
| L16 | P2 vs SPY (secondary), ΔSharpe; CI | 0.60204824; [−0.66512427, 1.66712477] | id benchmark, "P2 base vs SPY" |
| L17 | P2 vs S1 sample, ΔSharpe; CI | 0.87776225; [0.01369095, 2.01984238] | id benchmark, "P2 base vs S1 sample" |
| L18 | P2 vs P0 base, ΔSharpe; CI | 1.29215361; [0.17200315, 2.30227474] | id E3, "P2 base vs P0 base" |
| L19 | DT4 published vs reconstructed | 0.00000 for every DT4 row | id DT4 (all differences 0.00000000) |

### 4.3 H-f (`results/D2/hf_pitch_test.csv`)

| ID | Quantity | Value | Row (statistic) | Col |
| --- | --- | --- | --- | --- |
| L20 | D = Δ_P1 − Δ_P2 (Sharpe) | −0.40160323 | sharpe_rf0 | D_point |
| L21 | 95% CI for D | [−0.72248361, −0.073399] | sharpe_rf0 | D_ci_lo, D_ci_hi (hi read as −0.073399; verify the 8-decimal value at build) |
| L22 | Verdict | not supported | sharpe_rf0 | verdict |
| L22b | Δ_P1; Δ_P2 | −0.29719812; 0.10440511 | sharpe_rf0 | delta_P1_base_minus_delay; delta_P2_base_minus_delay |
| L23 | companion D; CI (arith return) | −0.02937955; [−0.05701924, −0.00500] | ann_return_arith | D_point; D_ci_lo, D_ci_hi (hi read as −0.005; verify) |

### 4.4 P1, P0, SPY, S1 (held-out; `results/D2/metrics.csv`, cost_bp 0)

| ID | Quantity | Value | Row | Col |
| --- | --- | --- | --- | --- |
| L60 | P1 base arithmetic / Sharpe / MDD | 0.00171562 / 0.02000166 / −0.19983589 | P1 base | ann_return_arith / sharpe_rf0 / max_drawdown |
| L60b | P1 delay1 arithmetic / Sharpe / MDD | 0.02709868 / 0.31719978 / −0.17226797 | P1 delay1 | same |
| L61 | P1 base turnover drift-adj; days invested | 18.83091486; 0.84959648 | P1 base | turnover_proxy_drift_adj_annual; share_days_invested |
| L62 | P0 base arithmetic / Sharpe / MDD | 0.01770808 / 0.16610309 / −0.23444263 | P0 base | same |
| L63 | P0 base turnover drift-adj | 4.96099551 | P0 base | turnover_proxy_drift_adj_annual |
| L64 | SPY arithmetic / vol / Sharpe / MDD | 0.17469955 / 0.20403858 / 0.85620846 / −0.33717244 | SPY buy-and-hold | same |
| L65 | S1 sample arithmetic / vol / Sharpe / MDD | 0.05831646 / 0.10045997 / 0.58049445 / −0.14939505 | S1 sample (flat days = 0) | same |
| L66 | S1 days invested; turnover target / drift-adj | 0.65443874; 55.53828110 / 55.72176189 | S1 sample (flat days = 0) | share_days_invested; turnover_proxy_target_annual / _drift_adj_annual |
| L67 | P4 base (secondary) arithmetic / Sharpe | 0.00813 / 0.08507 (5 dp from the print; read exact at build) | P4 base | same |
| L67b | P4 vs P1 and V1-V4 (secondary) | not ledgered here; read from `comparisons.csv` rows tier secondary, id R2 / R2 variant at build | | |

### 4.5 Calendar years and attribution (held-out, base)

| ID | Quantity | Value | File, row, col |
| --- | --- | --- | --- |
| L70-L75 | P2 base calendar-year return 2019, 2020, 2021, 2022, 2023, 2024 | 0.10902, 0.29715, 0.08585, 0.03200, 0.01048, −0.02379 (5 dp from the print; read 8 dp at build) | `results/D2/annual_returns.csv`, year rows, col "P2 base" |
| L70b | SPY and S1 sample 2022 | −0.18175 and 0.08155 (5 dp) | same file, year 2022, cols SPY, S1 sample |
| L76 | P2 f30 contribution, window_total | 0.70335 | `results/D2/leg_attribution_annual.csv`, portfolio P2, variant base, year window_total, col contrib_f30 |
| L77 | P2 SPY contribution, window_total | −0.04590 | same, col contrib_spy |
| L78 | P2 f90 contribution, window_total | −0.18386 | same, col contrib_f90 |
| L79 | P2 sum_legs window_total; 2020 f90 contribution | 0.47359; 0.44240 | same, cols sum_legs, contrib_f90 (year 2020) |

### 4.6 Validation and design (`results/D1b/metrics.csv`, cost_bp 0)

| ID | Quantity | Value | Row (series, window) |
| --- | --- | --- | --- |
| L30 | P2 base validation arithmetic return | −0.09823412 | P2 base, validation |
| L31 | P2 base validation Sharpe | −1.70678104 | P2 base, validation |
| L32 | P2 delay1 validation arithmetic / Sharpe | −0.10137631 / −1.69482331 | P2 delay1, validation |
| L33 | P2 base validation MDD | −0.19767669 | P2 base, validation |
| L34 | P1 base validation arithmetic / Sharpe / MDD | −0.07024603 / −0.90810654 / −0.18708005 | P1 base, validation |
| L35 | P1 delay1 validation arithmetic / Sharpe | −0.16919534 / −1.08655599 | P1 delay1, validation |
| L36 | P2 base design MDD | −0.18598650 | P2 base, design |
| L37 | P2 / P1 base design Sharpe | 0.73213029 / 0.61647525 | P2 base / P1 base, design |
| L37b | P2 / P1 base design arithmetic return | 0.03609041 / 0.04752699 | same |
| L37c | Turnover proxy drift-adj, design P2 / P1; validation P2 / P1 | 4.35316107 / 15.40133878; 4.25595 / 21.02550 (5 dp from the print; read 8 dp at build) | same, col turnover_proxy_drift_adj_annual |
| L37d | P2 delay1 design Sharpe | 0.72294144 | P2 delay1, design |
| L38 | SPY validation arithmetic / Sharpe | 0.08339047 / 0.64388571 | SPY buy-and-hold, validation |
| L39 | S1 validation arithmetic / Sharpe | 0.14723659 / 0.94166407 | S1 sample (flat days = 0), validation |
| L40 | P2 loss on 2018-02-05, base / delay | −0.0274842347 / −0.0354109569 | `results/D2/episode_feb2018.csv`, date 2018-02-05, cols P2_base_ret / P2_delay1_ret |
| L40b | P1 on 2018-02-05, base / delay | 0.0000000000 / −0.191765614 | same, cols P1_base_ret / P1_delay1_ret |

### 4.7 Turnover and cost proxy (`results/D2/turnover_costs.csv`, window heldout)

| ID | Quantity | Value | Row | Col |
| --- | --- | --- | --- | --- |
| L80 | P2 base turnover drift-adj / ratio to sample 66.8× | 4.36202 / 0.06530 (5 dp print) | portfolio P2, variant base | turnover_proxy_drift_adj_annual / ratio_turnover_proxy_drift_adj_to_sample_66.8x |
| L81 | S1 turnover drift-adj, same window | 55.72176 | any row | S1_turnover_proxy_drift_adj_same_window |
| L82 | P1 base turnover drift-adj / ratio | 18.83091 / 0.28190 | P1 base | same |
| L83 | P2 net Sharpe 5 bp / 10 bp (drift-adj proxy) | 1.42197 / 1.38568 | P2 base | sharpe_5bp_dadj_proxy / sharpe_10bp_dadj_proxy |
| L84 | Cost label | "synthetic-leg turnover proxy (excludes basket rolls)" | all rows | turnover_basis |

Ratio column compares to the 66.8× full-sample reference; the same-window sample figure is 55.72176 (held-out), so the drafts must say which reference they use (G8).

### 4.7b Unit checks (`results/D1b/unit_checks.csv`, D1 sample only, pre-2019)

| ID | Quantity | Value | Row (check) |
| --- | --- | --- | --- |
| L50 | Cap binding, decision-days f30-cap / gross-cap | 13078 / 124 (6 runs) | "caps: |w_f30| <= 0.25 and gross <= 2 ..." detail |
| L51 | Weekly schedule: week-ends / refresh / skipped | 626 / 482 / 144 | "D1b schedule: refresh days = ..." detail |
| L52 | f-point level identity, max err f30 / f60 / f90 | 5.3e-09 / 4.8e-09 / 4.8e-09; rows over 1e-6: 0 | "f-point level identity (basket rule) on all rows of the D1 sample" |
| L53 | f30w_ret return identity, rows; share within 1e-6; max abs err | 2735; 1.00000; 3.6e-08 | "f30w_ret return identity on unflagged non-VIX-node rows" |
| L54 | f90w_ret return identity, rows; share; max abs err | 2979; 1.00000; 4.7e-08 | "f90w_ret return identity on unflagged non-VIX-node rows" |

### 4.8 D2x (`results/D2x/`; descriptive only)

| ID | Quantity | Value | File, row, col |
| --- | --- | --- | --- |
| L56 | Slope correlation, design / validation / held-out | 0.94372 / 0.94459 / 0.91529 | `slope_artefact.csv`, bucket ALL, col corr_s_int_s_con |
| L57 | Gate-sign disagreement share, design / validation / held-out | 0.03011 / 0.02187 / 0.03375 | same, col share_disagree |
| L58 | Disagreement count, design / validation / held-out | 72 / 11 / 46 | same, col n_disagree |
| L90 | P2 design 0-2 bucket: n_days, sum_ret, share | 342, 0.27523, 0.80374 | `expiry_by_bucket.csv`, design, P2, 0-2 |
| L91 | P2 design 3-5 bucket sum_ret, share | 0.02051, 0.05989 | same, 3-5 |
| L92 | P2 design window total | 0.3424292530 | `checks.csv`, sum_by_bucket_equals_total, design, P2, detail |
| L93 | P2 held-out 0-2: n_days, sum_ret, share | 187, 0.23393, 0.49395 | `expiry_by_bucket.csv`, "held-out (post-run, descriptive)", P2, 0-2 |
| L94 | P2 held-out 3-5: n_days, sum_ret, share | 192, 0.15391, 0.32499 | same, 3-5 |
| L95 | P2 held-out window total | 0.4735885807 | `checks.csv`, held-out, P2 |
| L98 | P2 validation 0-2 sum_ret | −0.03417 | same file, validation, P2, 0-2 |
| L99 | P2 validation 3-5 sum_ret | −0.08040 | same, 3-5 |
| L99b | P2 validation window total | −0.1960784292 | `checks.csv`, validation, P2 |
| L100 | P2 Sharpe by trend state, held-out up / down | 1.6462 / 1.2663 (4 dp print; read 8 dp at build) | `trend_by_state.csv`, held-out, P2, cols sharpe |
| L101 | P2 Sharpe by trend state, design up / down | 0.2301 / 1.8150 | same, design |
| L104 | P1 gate-closed share on down vs up trend days | 49% vs 8% design; 27% vs 11% held-out | PROGRESS D2x row (verify in `trend_by_state.csv` col closed_share_of_days at build) |
| L105 | Held-out P1 window total (do not quote shares) | 0.0092793244 | `checks.csv`, held-out, P1 |

Derived: design 0-5 share = 0.80374 + 0.05989 = 0.86363; held-out 0-5 share = 0.49395 + 0.32499 = 0.81894 (sum of two file values, to be recomputed at build and tagged "derived").

### 4.9 PDV refits (`results/D2/refit_log.csv`)

| ID | Quantity | Value | Row (refit_date), col |
| --- | --- | --- | --- |
| L110 | α1 at upper bound 6.0 | 5.9999999525 (2020-12-31, used_for_year 2021); 5.9999999890 (2023-12-29, used_for_year 2024) | alpha1 |
| L111 | α2 at bound (6.0) | 6.0000000000 (2009-12-31 to 2012-12-31, 2015-12-31 refits); 5.9999999 on 2013-12-31 and 2014-12-31 | alpha2 |
| L112 | Bounds | a1 [0.5, 6.0], a2 [1.05, 6.0] | `results/D2/NOTES.md`, "Inputs and configuration" PDV line |
| L113 | Refit count | 15 (2009-12-31 to 2023-12-29) | `unit_checks.csv`, "GL walk-forward refits end at 2023-12-29" |

### 4.10 R3-lite (`research/R3_note.md`, Results table; no independent review)

| ID | Quantity | Value | Table row / column |
| --- | --- | --- | --- |
| L120 | corr(z, basis) / corr(z, slope), design | −0.70 / −0.72 | row (1), Design |
| L121 | same, 2017-2018 / 2019-2024-05 (descriptive, reused holdout) | −0.90 / −0.83; −0.73 / −0.79 | row (1) |
| L122 | ΔlogVIX₅ on z, design: slope (t), R² | −0.0236 (−5.19), 0.045 | row (2), Design |
| L123 | P2₅ ΔR² from adding z, design | +0.0039 (R² 0.0303 to 0.0343) | rows (3) |
| L124 | z coefficient (t), design | −0.00054 (−1.33) | row (3) z coefficient |
| L125 | Sign flip without 2008 | +0.0004 (t = +1.14) | "Reading" item 4 |

R3 values stay at the note's own precision (2 to 5 decimals). Where the 5-decimal rule matters, `research/R3_code/out/r3_results.json` is the higher-precision source (to be read at build; not read in this gate).

### 4.11 S3 (`research/S3_memo.md`, descriptive, not independently reviewed)

| ID | Quantity | Value | Location |
| --- | --- | --- | --- |
| L130 | Verdict | "no evidence of look-ahead in the sample allocations"; strong for held positions (sign and size), moderate for blank days | memo line 151 |
| L131 | Ex-ante validation R², f30_alloc held, linear / tree | 0.846 / 0.902 | memo table, line 98 |
| L132 | Ex-ante validation R², SPY_alloc held, linear / tree | 0.631 / 0.721 | memo table, line 97 |
| L133 | sign(f30_alloc) = −sign(f30 − VIX) on 100% of held rows | 100% | PROGRESS S3 row |

### 4.12 PROGRESS-only items (disclosure log; no result file read)

H-b(1) whipsaw diagnosis figures (18 one-day closed spells = 83% of the base-delay gap; top 5 spells = 89%; SVB cluster −0.04435; Feb-Mar 2020 contributes only −0.00513); reviewer verdicts (D2-R PASS C1-C7, 1363 rows within 5e-11); 26 / 23 / 3 anomaly counts; 11 flagged held-out days. These are cited as "PROGRESS.md, row X" and are not independently reproduced by the reporter. The 0.00513 and 83/89% figures have no source CSV in the allowed list.

---

## 5. Planned figures and tables (generated later; sources only)

| ID | Item | Content | Source (columns to confirm at build) |
| --- | --- | --- | --- |
| F1 | Held-out cumulative NAV | P2 base, P1 base, P0 base, S1 sample, SPY on 1363 common dates | `results/D2/daily_paired_heldout.csv` (cols `P2_base_ret`, `P1_base_ret`, `P0_base_ret`, `S1_sample_ret`, `spy_ret`; cumulate in the plotting script, check against terminal NAV in metrics.csv col terminal_nav) |
| F2 | P2 drawdown, held-out | Drawdown path with the 2020-03-20 to 03-24 event marked | same file |
| F3 | Calendar-year returns | P0, P1, P2 base, SPY, S1 sample, 2019-2024 | `results/D2/annual_returns.csv` |
| F4 | P2 per-leg attribution | Stacked bars by year, f30 / SPY / f90 | `results/D2/leg_attribution_annual.csv` (P2 base) |
| F5 | Expiry-bucket concentration | P2 sum_ret by bucket, three windows side by side | `results/D2x/expiry_by_bucket.csv` (P2 rows) |
| F6 | Feb-Mar 2020 and Feb-2018 episodes | Cumulative return paths, P0 / P1 base / P1 delay / P2 | `results/D2/episode_feb2018.csv`, `episode_feb_mar2020.csv` |
| F7 | H-b / H-f bootstrap summary | Point estimates and 95% CIs as a forest plot (H-b(1), H-b(2), H-f D, P2 vs SPY, P2 vs S1) | `comparisons.csv`, `hf_pitch_test.csv` |
| T1 | Held-out summary table | P0, P1, P2, S1, SPY: return, vol, Sharpe, MDD, invested share, turnover | `results/D2/metrics.csv` |
| T2 | Window comparison | P0, P1, P2, SPY, S1 across design, validation, held-out | `results/D1b/metrics.csv` (design, validation per P1-a only for validation; design as supporting H-d), `results/D2/metrics.csv` |
| T3 | Primary and H-f results | Δ, CI, verdict | `comparisons.csv`, `hf_pitch_test.csv` |
| T4 | Cost table | P2 at 0, 5, 10 bp, base and delay | `results/D2/turnover_costs.csv`, `metrics.csv` |
| T5 | Disclosure table | Item, source, effect on conclusions | PROGRESS, `refit_log.csv`, NOTES |
| T6 | Specification table | A1-A4, T1-T4, DT1-DT4 parameters | SPEC, `results/D2/NOTES.md` config line |

No figure re-runs a strategy. A table that sums or ratios file values is tagged "derived" with the inputs listed in its caption.

---

## 6. Rubric map (project.pdf p. 1 and p. 6)

| # | Rubric requirement | Where met | Status |
| --- | --- | --- | --- |
| R-a | Group of three or fewer, one write-up per group (p. 1) | Title block, Q1 | Open (Q1) |
| R-b | Summary of answers on the first page (p. 1) | W0 | Met in outline |
| R-c | 5 or more decimals where appropriate (p. 1) | §1 table convention, all tables | Met; some R3/D2x sources print fewer (G4) |
| R-d | Explain main steps and formulas used (p. 1) | W3 (formulas), W4, Appendix A | Met in outline |
| R-e | Row and column headings in spreadsheet printouts (p. 1) | All tables have headings; no spreadsheet printouts planned | Gap G6 (not applicable if no printouts; confirm) |
| R-f | Organized, clean, reproducible by a peer (p. 1) | Appendix A, file map, run commands | Met in outline |
| R-g | Report data anomalies, corrective actions, missing-value treatment (p. 3) | W3 item 10 (DT1-DT4, 26/23/3 zero days, NA) | Partly met: anomaly counts are PROGRESS-only (G2) |
| R-h | Tradable vs non-tradable assets, ≥2 tradable (pp. 3-5) | W2 | Met |
| R-i | Action rule, no look-ahead, information set at time t (p. 5) | W3 (T1, A1-A4), D1b look-ahead perturbation checks | Met; cite `unit_checks.csv` look-ahead rows (D1b, allowed for identity checks only; see G9) |
| R-j | "Interesting" strategy, substantiated (p. 5 c) | W11, pitch slides 5, 8, 10 | Partial: the substantiation is diversification and low beta, offset by validation loss |
| R-k | Synchronization assumption stated (p. 5) | W2 | Met |
| R-l | Transaction costs addressed through turnover (p. 5) | W7, pitch slide 13 | Met with the proxy caveat |
| R-m | Outside help disclosed (p. 5) | Q1 | Open |
| R-n | Deliverable 1: systematic process, methodology, rationale, implementation in the markets | W2, W3 | Met; real-world contract implementation is a short paragraph only (G5) |
| R-o | Deliverable 2: unattended runnable code | Appendix A, `submission/` | Met by existing code; reporter documents commands only |
| R-p | Deliverable 3: analysis with return statistics, comparable statistics, robustness discussion, critical conditions | W5 to W8 | Partial: robustness is the delay, costs, published-vs-reconstructed and bootstrap; no parameter grid (G3) |
| R-q | Deliverable 4: pitch book for capital raising | Pitch §3 | Partial: no terms or fee data (Q2, G5) |
| R-r | Content over performance (p. 6) | W1, W9, W11 | Met |

### Gaps and conflicts (numbered)

- **G1 (wording conflict, H-b(1)).** The dispatch says the gate "under-performed". The file shows a negative ΔSharpe whose CI includes 0. The outline uses "not supported" with the point estimate and CI (Q3).
- **G2 (anomaly numbers).** The anomaly and flagged-day counts (26 / 23 / 3; 11 held-out flagged days; 2 reconstructed days) come from PROGRESS only. The `results/D1b/data_treatment_summary.csv` that would give per-window counts is not in the allowed source list. Either the user adds it, or the documents quote PROGRESS verbatim.
- **G3 (robustness gap).** The rubric asks for robustness across parameters and choices. P2 was frozen and the holdout is spent, so no parameter grid exists. The documents say so (Q6) and list the checks that were run.
- **G4 (precision).** R3 note values and D2x NOTES values are printed with 2 to 4 decimals. The 5-decimal rule needs `r3_results.json` and the D2x CSV columns read at build. Some ledger cells above are marked "5 dp from the print; read 8 dp at build".
- **G5 (pitch content with no source).** Capacity, fee terms, AUM ask, a real-world contract-level execution plan and live trading cost estimates are not in any allowed source, so the pitch cannot state them. The user supplies or accepts placeholders.
- **G6 (spreadsheet printouts).** The p. 1 row and column headings rule applies to spreadsheet printouts. None are planned. Every table has headings. Confirm this is acceptable.
- **G7 (geometric above arithmetic).** P2's geometric annual return 0.08954558 exceeds its arithmetic 0.08756003, which looks wrong to a reader. Both come from the same file. The drafts define them (arithmetic = mean daily × 252; geometric = annualised compounded NAV) and explain the gap by the positive skew and the 1363-day window. Reviewer should check the definition in `src/strategy/metrics.py` before the drafts state it.
- **G8 (turnover reference).** `turnover_costs.csv` reports the ratio to the sample's full-sample 66.8× (0.06530 for P2) while the same-window sample proxy is 55.72176. The documents quote the ratio with its reference.
- **G9 (D1b allowed use).** P1-a allows `results/D1b/metrics.csv` for 2017-2018 validation only and `unit_checks.csv` for the identity checks only. The outline also uses design rows (H-d rationale, which SPEC H-d itself quotes from D1b `metrics.csv`) and the schedule and cap-binding rows of `unit_checks.csv`. Confirm these are acceptable, or drop them.
- **G10 (headline context).** The held-out maximum drawdown (−0.03683) is the mildest of the three windows (design −0.18599, validation −0.19768) and the held-out return is concentrated in 2019-2021. The pitch places these next to the headline. This is a presentation choice, not a numerical conflict.
- **G11 (PROGRESS vs files, checked and consistent).** PROGRESS D2 row values (H-b(1) −0.14610, CI [−0.59496, 0.31294]; H-b(2) 1.43826, CI [0.33960, 2.43125]; H-f D −0.40160, CI [−0.72248, −0.07340]) agree with `comparisons.csv` and `hf_pitch_test.csv`. The SPEC H-d validation and delay figures agree with `results/D1b/metrics.csv`. D2x numbers (0.275 of 0.342; 0.234 of 0.474; correlations 0.92-0.94; disagreement 2.2-3.4%) agree with the D2x CSVs. No disagreement found.
- **G12 (PROGRESS items without a source file).** The whipsaw figures (83%, 89%, −0.04435) and the Feb-Mar 2020 contribution (−0.00513) are PROGRESS-only. They are cited as such. They are not reproduced.
- **G13 (R2 label).** `results/D1c/comparisons.csv` labels P4 vs P1 as "primary" (PROGRESS D1c note 5). D2 reports it as secondary. The documents use the D2 tiers.
- **G14 (S1 held-out vs full-sample).** The S1 sample's full-sample headline (Sharpe 1.53123, PROGRESS S1 row) is far above its held-out 0.58049 and its design-window 2.64315 (D1b). Pitch slide 9 uses held-out and validation only (Q4) to keep common-date comparisons with P2.
- **G15 (D2x NOTES vs "NOTES line 11").** PROGRESS refers to two different NOTES files: the D2x NOTES (corrected by the coordinator at line 11) and the D2 NOTES line 11 (smoke-template wording, left unedited). The documents disclose only the D2 file's issue; the D2x correction is already fixed.

---

## 7. Review readiness

When drafting starts: each numeric claim carries its ledger ID in a build-time comment (not in the rendered text); a script checks each ID against its file; the reviewer checks numbers and the rubric (project.pdf pp. 1 and 6). Claims awaiting evidence at this gate: none that block the outline. Items flagged "read 8 dp at build" are confirmed to 5 decimals already.

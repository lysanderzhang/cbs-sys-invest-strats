# R3-lite note: a VIX z-score as a further-research signal

The coordinator wrote this note on 2026-12-13. It is descriptive and feeds only the write-up's further-research section. It changes no strategy, rule or output (SPEC "Post-held-out descriptive stage", H-a). It has had no independent review.

## Set-up

All variables are observed at close t.

- **Signal.** z_t = (log VIX_t − m_t) / s_t, where m_t and s_t are the mean and standard deviation of log VIX over the 126 sessions t−126 … t−1. The window excludes t.
- **Basis and slope.** basis = f30 − VIX, in vol points. slope = f60/f30 − 1.
- **Targets.** Both are 5 days ahead:
  - the 5-day log change in spot VIX, log VIX_{t+5} − log VIX_t;
  - the 5-day forward P2 base return, log ∏(1 + r_{t+k}) for k = 1…5. Row t+1 is earned on the weights decided at close t (T1). The source is `results/D1b` for design and validation, and `results/D2` for 2019 onwards.
- **Inference.** Overlapping daily observations, OLS with Newey-West SEs at lag 4. Inference covers the design window only (t ≥ 2007-07, after z warm-up, with t+5 ≤ 2016-12-30; n = 2,387). The other two windows are descriptive only. The 2019 to 2024-05 window is a **reused holdout**: it was already spent in D2 and cannot support inference here.
- **Rerun and provenance.** `$HOME/.venvs/sys-inv/bin/python project/research/R3_code/r3.py` writes `research/R3_code/out/r3_results.json` and `loyo_design.csv`. The input SHA-256 is `0dab7531…109e`, the same as in D2.

## Results

| | Design (inference) | 2017–2018 (descriptive) | 2019–2024-05 (reused holdout, descriptive) |
| --- | --- | --- | --- |
| (1) corr(z, basis) / corr(z, slope) | −0.70 / −0.72 | −0.90 / −0.83 | −0.73 / −0.79 |
| (2) ΔlogVIX₅ on z: slope (t), R² | −0.0236 (−5.19), 0.045 | −0.0278 (−2.29), 0.051 | −0.0261 (−2.90), 0.047 |
| (3) P2₅ on basis + slope: R² | 0.0303 | 0.0199 | 0.1819 |
| (3) with z added: R², ΔR² | 0.0343, **+0.0039** | 0.0327, +0.0128 | 0.2010, +0.0191 |
| (3) z coefficient (t) | −0.00054 (−1.33) | −0.00156 (−1.05) | −0.00174 (−2.11) |
| (3) basis / slope coefficients without z, t-stats | +2.44 / −4.29 | +1.55 / −1.82 | −1.49 / −0.37 |

The z coefficient is per unit of z, which is roughly one standard deviation, and is measured in 5-day log return.

## Reading

1. **z largely restates the curve.** z correlates at −0.70 to −0.90 with both basis and slope. When VIX is high relative to its last six months, the curve is flat or inverted. A z-based gate would overlap heavily with P1's inversion gate.
2. **Spot VIX mean-reverts, and the evidence is robust.** A one-unit rise in z predicts about a 2.4% fall in VIX over five days in design (t = −5.2). The estimate holds in every leave-one-year-out fit (t from −4.1 to −6.4). It gets stronger once the GFC, 2011, Aug-2015 and early-2016 episodes are removed (−0.035, t = −6.8). The descriptive windows show similar magnitudes. Spot VIX is not tradable, however, and the futures basis already prices much of this mean reversion, which is the point of (3).
3. **z adds little to P2 forecasts beyond basis and slope in design.** It adds ΔR² = 0.004, with a coefficient that is not significant (t = −1.33).
4. **The P2 increment concentrates in a few episodes.**
   - Dropping 2008 flips the sign of the z coefficient (+0.0004, t = +1.14).
   - Dropping the four stress episodes also flips it (+0.0003, t = +0.69, ΔR² = 0.0008).
   - The top 5% of days by |partial-covariance contribution| account for 46% of the design z covariance, and 2007–2009 supplies 58 of those 119 days.
5. **The descriptive windows lean the same way, but cannot count as evidence.** Their z coefficients are larger (t = −2.11 in the reused holdout). That window was already used to evaluate P2, and 2017–2018 was used for validation choices. Neither can confirm anything.
6. **R² values are small and overlapping.** The P2 regressions explain 2–4% of 5-day variation in the design window. The 0.18 in 2019–2024 is driven by 2020 and is descriptive only.

## Further research (for the write-up)

The one robust finding is that z predicts spot-VIX mean reversion. Whether that converts into futures P&L beyond basis and slope is not shown, and the design evidence for it rests on the GFC. A clean test needs four things:

- a fresh untouched sample, data after 2024-05 or another market;
- the target f30w_ret, not spot VIX;
- z orthogonalised to basis and slope;
- a pre-registered gate rule judged by its incremental effect on P1 or P2, not by R².

## Caveats

- The z window (126 days), the horizon (5 days) and the NW lag (4) were set by the user before the fit, and nothing was tuned.
- The episode list in point 4 was chosen after looking at the data, so it is illustrative.
- The P2 coefficients mix the effect of signal on spread with that of P2's own vol-targeting and hedge.

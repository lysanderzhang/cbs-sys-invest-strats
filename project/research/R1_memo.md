# R1 memo: ranked strategy hypotheses H1–H4

Task R1, written by the researcher on 2026-12-13. Status: a proposal for user review. **No rule is approved here** (SPEC R1-d).

Inputs: `project/SPEC.md` (R1 row, data and timing constraints, R1-a to R1-e), `project/IDEAS.md`, `project/project.pdf` pp. 2–6, `project/project.data.xlsx` (sheets `project.data` and `project.sampleStrategy`), and `project/reference/` (Guyon & Lekeufack 2023, "Volatility Is (Mostly) Path-Dependent", SSRN 4174589, referred to below as **GL**; Guyon 2014, "Path-Dependent Volatility", SSRN 2425048).

> **Statement of compliance with R1-a.** I computed no backtests, no candidate or signal returns, no Sharpe ratios or P&L, no correlations between signals and future returns, and no return-based screening. The workbook inspection was descriptive only: field names, date coverage, missing values, the expiry calendar, how often signal states occur (for example the share of days with an inverted curve), and an *identity check* of how `f30`–`f180` and `f*w_ret` are built from `F1`–`F9`. That check compares each published value with a reconstruction of the same value. It is not a return statistic of any strategy. Ranks below come from investment rationale, information timing and tradability, supported by published literature. The inspection scripts are in a scratch directory outside the repository.

---

## 0. Data facts that constrain the design (descriptive inspection)

All facts below come from sheet `project.data` unless stated otherwise.

| Fact | Evidence (sheet/column) | Design implication |
| --- | --- | --- |
| 4,384 daily rows from 2007-01-03 to 2024-05-31. Dates are unique and increasing. Gaps between rows are 1–5 calendar days (weekends and holidays). | `Date` | A return in row t+1 covers the calendar interval since row t, so carry accrues over weekends. |
| `SPY`, `VIX`, `VVIX`, `f30`–`f150`, `F1`–`F5` and `F1x`–`F8x` have no missing values. | the columns named | The core signal and trading set is complete. |
| `f180` has 149 missing values (all in 2007–2008-04). `f210` has 384 (to 2011-07). `f240` has 3,556. `f240w_ret` is populated only from 2007-03 to 2010-11, and sparsely. | `f180`, `f210`, `f240`, `f*w_ret` | **Do not use f240.** f180 and f210 cannot cover the full sample. For a full-sample back leg, the longest tenor is **f150**. f90 and f120 are complete. |
| `F6` has 15 missing values, `F7` 155, `F8` 338, `F9` 1,117. | `F6`–`F9` | Deferred contracts are patchy, so the f-points are preferable to raw `F6`–`F9`. |
| `f30w_ret` is missing on 2007-01-03 (first row), 2022-10-04 and 2023-03-20. The other `f30`–`f150` return columns are missing only in the first row. | `f30w_ret` | Missing-value rule is open (S1/S2), for example zero return with the position held, or carrying the position flat. |
| There are 26, 36 and 46 days on which `f30w_ret`, `f60w_ret` and `f90w_ret` equal exactly 0 (for example 2009-07-17 and 2013-03-19 for f30). `F1` is unchanged from the previous row 91 times, `F2` 128 times and `VVIX` 30 times. | `f*w_ret`, `F1`, `F2`, `VVIX` | These are possible stale quotes. Log them as anomalies (S1/S2 owner). A gate that uses changes in VVIX must tolerate stale prints. |
| `SPY` is 101.54 on 2007-01-03, while the nominal close was about 141. | `SPY` | The series appears to be dividend-adjusted (total return). S1 should confirm this. |
| Expiry calendar: `F1x`–`F5x` contain 210 distinct expiries. They fall on Wednesdays, except 5 Tuesday expiries around holidays (2008-02-19, 2014-03-18, 2019-03-19, 2022-03-15, 2024-06-18). `F1` is quoted on its expiry date (206 rows with `Date == F1x`). Calendar days to F1 expiry range from 0 to 43, and trading days from 0 to 31. | `F1x`–`F5x`, `F1` | The calendar is known in advance, so using `F*x` at row t involves no look-ahead. On expiry day, `F1` is the final quote, not the special opening quotation (SOQ) settlement. |
| **How f-points are built (verified identity).** Each `fT` is a linear interpolation in *calendar* days to expiry between the nodes {VIX at day 0, F1, F2, …}, using row-t values. **`F1` is dropped from the nodes in its last 3 trading days (0, 1 or 2 trading days to expiry).** f60–f180 match this rule exactly on every row. f30 matches on every row (2 rows on the boundary also match the alternative rule). | `f30`–`f180`, `F1`–`F9`, `F*x`, `VIX` | The f-points are deterministic functions of row-t data, so they are fine as signals at t. |
| On **402 days (9.2%)** the first live contract is more than 30 days from expiry, so **f30 interpolates between spot VIX and that contract**. Spot VIX is not tradable. On those days `f30w_ret(t+1) = (F_front(t+1) − F_front(t)) / f30(t)` (matches on 99.75% of those days). That is one front contract per unit of f30 notional. On every other day `fTw_ret(t+1) = Σ_k w_k(t) F_k(t+1) / Σ_k w_k(t) F_k(t) − 1`, with the weights fixed at t (matches on 100% of rows for f30, f60 and f90). | `f30w_ret`, `f30`, `VIX`, `F1`–`F3` | **Position timing:** a weight decided at close t earns `f*w_ret` in row t+1. The VIX-node days give the f30 return a small, deterministic leverage distortion (the ratio F_front/f30), and the level of f30 jumps on the days the node switches. This matters most for H4 and for any signal built on the level of f30. |
| An inverted 30/60 curve (`f60 < f30`) occurs on 763 of 4,384 days (17.4%). `f30 < VIX` occurs on 786 days (17.9%). VIX is above 40 on 174 days (2008–2011, 2015, 2020). This describes how often signal states occur. It says nothing about returns. | `f30`, `f60`, `VIX` | A gate based on inversion would be active roughly one day in six. That is enough activity to matter without dominating the strategy. |

Timing convention (PDF p. 5: data assumed synchronized; SPY at 16:00 and futures at 16:15 ET): **compute signal at the close of t, hold over (t, t+1], earn the row t+1 values of `SPY` return and `f*w_ret`.** A conservative variant lags one more day (trade at close t+1) and should be a pre-registered robustness check. VIX and VVIX are used only as inputs to signals (PDF p. 4; SPEC R1-b).

---

## 1. Candidate hypotheses

### H1: Term-structure carry with a regime gate (core)

**Rationale and source of return.** VIX futures trade above expected future spot VIX on average. This is a risk premium paid by investors who buy volatility as crash insurance, and its sign is the same as the variance risk premium (Carr & Wu 2009, *RFS* 22(3); Bollerslev, Tauchen & Zhou 2009, *RFS* 22(11)). Futures in contango roll down toward spot as maturity shortens. The VIX futures basis predicts *futures* returns but not changes in *spot* VIX (Simon & Campasano, "The VIX Futures Basis: Evidence and Trading Strategies", 2012 working paper, later in *J. Derivatives*; publication details to confirm). The slope of the VIX term structure predicts VIX futures returns (Johnson 2017, *JFQA* 52(6)). An equilibrium account of the negative average returns of VIX futures is in Eraker & Wu 2017, *JFE* 125(1). In short, a short position in constant-maturity f30 collects a premium for bearing crash risk. It is a "beta" strategy in the PDF's taxonomy (p. 4). The gate is there to limit exposure when the premium is likely negative. Cheng (2019, *RFS* 32(1)) shows that the VIX futures premium *falls*, and can turn negative, when risk rises. That is the economic case for cutting exposure in stressed or rising-risk states rather than "fading spikes".

**Features (all inputs from row t; decision at close t).**
```
basis_t   = f30_t / VIX_t − 1                         # project.data: f30, VIX
slope_t   = f60_t / f30_t − 1                         # roll-down per ~30d; f60, f30
carryF_t  = (F2_t − F1_t) / F1_t * 30 / (dte2_t − dte1_t)   # contract-based alt.; F1,F2,F1x,F2x
            (use F2/F3 when F1 is in its last 3 trading days, matching the f30 drop rule)
VVIXz_t   = (VVIX_t − mean(VVIX_{t−251..t})) / sd(VVIX_{t−251..t})   # past-only
```
Gate options (compare up to three; choose one **before** seeing results):
- **G1, curve state:** `g_t = 0` if `slope_t < 0` or `basis_t < 0` (inverted). Otherwise 1.
- **G2, VVIX:** `g_t = 0` if `VVIXz_t > z*` or `VVIX_t / VVIX_{t−5} − 1 > c*`. This uses VVIX only as a signal.
- **G3, PDV volatility-premium gap:** the SPY-only GL forecast `RVhat_t` (section 3) gives `gap_t = f30_t − RVhat_t` in vol points. `g_t = 0` if `gap_t < 0`, meaning forecast realized volatility exceeds the price of the futures. A softer form scales exposure by `clip(gap_t / gap*, 0, 1)`.

**Tradable instruments.** Short **f30** (`f30w_ret`), hedged with **SPY** (daily return from `SPY` closes). That meets the two-asset requirement (PDF p. 5(a)). An alternative front leg is a blend of F1 and F2. f30 is preferred because `f30w_ret` already handles the roll (PDF p. 2).

**Sizing (proposal).**
```
s_t      = clip(slope_t / s_ref, 0, 1)                          # carry strength, s_ref fixed ex ante
sig_t    = EWMA std of f30w_ret over rows ≤ t (half-life 20d)   # or VVIX_t/100/√252 × k (signal-only)
w_f30,t  = − g_t · s_t · min(L, σ* / (√252 · sig_t))            # σ* e.g. 10% p.a., L leverage cap
β_t      = OLS slope of f30w_ret on SPY_ret over rows t−125..t  # past-only; β_t < 0
w_SPY,t  = − β_t · w_f30,t                                      # beta-neutral; short SPY since w_f30<0, β<0
```
Positions are set at the close of t and earn row t+1. To cut turnover, rebalance weekly or when |Δw| exceeds a band (see H4).

**Benchmarks.** (i) The primary benchmark is the same position *without the gate*: ungated short f30 with the same volatility target and β hedge. This isolates what the gate adds. (ii) The sample strategy in `project.sampleStrategy` (`SPY_alloc`, `f30_alloc`), an informal benchmark the PDF suggests (p. 4). (iii) SPY buy-and-hold, as a reference for diversification and correlation.

**Regimes where it fails.** Spikes that start from calm, steep-contango regimes, such as 2018-02-05 ("Volmageddon": Augustin, Cheng & Van den Bergen 2021, *FAJ* 77(3)) and late February to March 2020. A close-to-close gate can only react after the first day's jump. Other failure regimes are prolonged backwardation (2008-Q4) and VVIX-driven whipsaw, where the gate switches on and off repeatedly. The β hedge fails when the f30/SPY relationship is convex, because the beta of VIX futures to SPY rises in sell-offs.

**Falsification checks (to run only after approval, under a frozen design).** (a) On the training window only: does `slope_t` predict f30 futures returns and *not* changes in spot VIX? If it predicts spot VIX, the source is mean reversion rather than carry, and the premise fails (the test of Simon & Campasano). (b) Does the gate's off-state concentrate the *largest* daily losses of the ungated position, rather than turning off at random? (c) Does the residual SPY beta of the hedged book stay near zero out of sample?

**Implementation risks.** The VIX-node days (9.2%) cause small distortions of the f30 level and leverage (section 0). Sizing by a trailing EWMA lags spikes. The β estimate is unstable in crises. If G3 is chosen, the PDV fit carries look-ahead risk (section 3).

### H2: Calendar spread on the VIX futures curve

**Rationale.** Back tenors move less than the front (the volatility term structure mean-reverts, so short-dated VIX expectations react more: Mixon 2007, *J. Empirical Finance* 14(3); Johnson 2017). A position short f30 and long f90 or f120 keeps the steeper front-end roll-down and offsets part of a parallel spike. The premium earned is the *difference* between the front and back slopes. It is a variant of H1 with smaller tail exposure and lower expected carry.

**Features.** As in H1, plus the back-leg slope, `slopeB_t = f120_t / f90_t − 1`. Net carry proxy: `carry_net_t = slope_t − h_t · slopeB_t·(scaling)`, with inputs from row t.

**Hedge-ratio methods (compare three; freeze one).**
1. **Beta-neutral to the front:** `h_t = Cov(f30w_ret, f90w_ret) / Var(f90w_ret)` over rows t−125..t. Assumes linear co-movement. Check: is the out-of-sample beta of the spread to Δf30 near zero?
2. **Volatility-weighted:** `h_t = sd(f30w_ret) / sd(f90w_ret)` over the same window. More robust but ignores correlation. Check: the ex-post volatility ratio of the legs.
3. **Structural (term-structure decay):** `h = exp(−κ·(90−30)/365)`⁻¹ from a mean-reverting model of the VIX term structure, with κ fitted only on the training window. Few parameters, so it is stable. Check: whether the κ fitted on the training window stays stable when refitted later.

Pseudocode: `w_f30,t = −g_t·s_t·N_t`, `w_f90,t = +h_t·g_t·s_t·N_t`. Here N_t is a volatility-targeted notional on the *spread*. Optionally add a SPY leg to neutralize residual beta. That would make three tradables, though two already meet the requirement.

**Tradable instruments.** `f30w_ret` and `f90w_ret` (or `f120w_ret`). Both columns are complete from 2007-01-04. f90 interpolates F3/F4 for most of the sample (F3 is 55–106 days from expiry). These are less liquid than F1/F2 but still listed monthly contracts.

**Benchmark.** H1 ungated, and the ungated spread with the same h.

**Regimes where it fails.** Whole-curve parallel shifts, where the long back leg does not offset the front. Prolonged backwardation, where both slopes earn negative carry and the spread may bleed. A front-only spike (2018-02), where an h estimated in calm windows is too *small*. And crash recoveries, where the back end falls faster than expected.

**Falsification check.** After approval: if the estimated h_t moves by more than about 50% between adjacent windows in calm regimes, the hedge is noise. Check whether the realized drawdown in pre-specified stress episodes is actually smaller than for H1.

**Implementation risks.** Hedge-ratio estimation error is the main risk. Each leg has its own interpolation across F2–F5, so f90 and f120 share a node on some days. That creates mechanical correlation that is not economic. Using two futures legs doubles turnover.

### H3: Momentum and trend overlay (scales H1/H2; not standalone)

**Rationale.** Time-series momentum is widely documented across asset classes (Moskowitz, Ooi & Pedersen 2012, *JFE* 104(2)). Equity drawdowns and high volatility tend to coincide with downtrends. Sizing by volatility improves the risk-adjusted payoff of risk premia (Moreira & Muir 2017, *JF* 72(4)). As an overlay, a SPY trend signal would reduce short-vol exposure in persistent bear markets (2008, 2022).

**Features.** `TSMOM_t = SPY_t / SPY_{t−252} − 1` (or the 12-1 month version), or `MA_t = SPY_t / mean(SPY_{t−199..t})`. Alternatively, slope momentum: `Δslope_t = slope_t − mean(slope_{t−20..t})`. Overlay: `m_t = 1` if TSMOM_t > 0, else `m_low` (for example 0.5). Final weights are `m_t · w_H1,t`.

**Tradability.** It uses the same instruments as the base rule. It adds no new tradables and only small turnover, because trend signals change slowly.

**Regimes where it fails.** **It does not address the H1 failure mode.** Both 2018-02 and 2020-02 began with SPY near all-time highs, so a trend filter would have been fully *on*. It also fails in V-shaped recoveries and choppy, sideways markets (2011, 2015–16), where whipsaw cuts carry right after the loss.

**Falsification check.** After approval: compare exposure-days removed in pre-specified bear windows with those removed in calm windows. If it mainly cuts calm-regime carry, reject it.

**Implementation risks.** Lookback choice and parameter-mining risk. It interacts with the gate, so the user should apply only one discrete overlay.

### H4: Roll and expiry timing (refinement of H1/H2)

**Rationale.** The expiry calendar is a true event schedule known in advance (`F1x`–`F5x`). Literature on VIX settlement (Griffin & Shams 2018, "Manipulation in the VIX?", *RFS* 31(4)) documents unusual trading around monthly settlement. The economic case that *carry* clusters around expiry is weak. Constant-maturity f30 rolls continuously, and its interpolation already smooths the roll.

**Features.** `tdte1_t` = trading days from row t to `F1x_t` (known at t). `exp_window_t = 1{tdte1_t ≤ 2}`, which flags exactly the days on which f30 drops F1 from its nodes (section 0). `vixnode_t = 1{first live contract DTE > 30}`, which flags when f30 is partly spot VIX.

**Uses.** (a) **Implementation convention (recommended use):** rebalance once a week, or on a fixed schedule anchored to expiry, rather than daily, to cut turnover. Avoid rebalancing on `exp_window` days. (b) **Hypothesis (weak):** scale exposure down while `vixnode_t = 1`, because the f30 return then has distorted leverage relative to its level.

**Tradability.** Same as H1/H2. However, the "effect" may be partly **an artefact of the interpolation**. Node switches change the f30 *level* mechanically (by up to about 0.5 vol points against the alternative rule), so any signal built on the f30 level shows expiry seasonality by construction.

**Regimes where it fails.** The effect is small relative to noise. Results then depend on construction details rather than on market behavior.

**Falsification check.** Rebuild the signal from `F1`/`F2` with contract-based carry (`carryF_t`). If an "expiry effect" disappears, it was an interpolation artefact.

---

## 2. Ranking (scored on rationale, timing and tradability only; 1 = weak, 5 = strong)

| Rank | ID | Role | Investment rationale | Information timing | Tradability | Total | Note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **H1** | Standalone rule | 5: risk premium documented in several studies, with a clear economic source | 4: G1 and G2 use only row-t data. G3 is sound but needs a careful walk-forward PDV fit | 5: f30 and SPY are complete, the roll is already in `f30w_ret`, and it meets the two-asset requirement | **14** | Recommended core |
| 2 | **H2** | Standalone or H1 variant | 4: same premium, partly hedged. Back-leg carry dilutes it | 4: h_t is estimated on a trailing window, with an estimation lag | 4: f90/f120 are complete. Less liquid back months, and two futures legs double turnover | **12** | Recommended fallback |
| 3 | H3 | **Overlay only** | 3: trend evidence is strong in its own right, but it misses calm-regime spikes | 5: closing SPY prices only | 5: no new instruments, low turnover | 13 as overlay | Ranked below H2 because it is not a standalone strategy and does not address H1's main risk |
| 4 | H4 | **Overlay / implementation convention** | 2: weak economic case. Main value is lower turnover | 5: calendar known in advance | 3: risk of interpolation artefacts (402 VIX-node days; F1 dropped in its last 3 trading days) | 10 | Use as rebalance-schedule convention, not as alpha |

---

## 3. Can the PDV forecaster (GL) be implemented from the workbook alone?

**Yes, with caveats. External data is not required.**

- **Inputs.** The GL features need only daily index returns. These are the trend feature R1,t = Σ K1(t−ti) r_ti and the activity feature Σt = √(Σ K2(t−ti) r²_ti), with time-shifted power-law kernels K(τ) = Z⁻¹(τ+δ)^(−α) (GL eqs. 3.1, 3.5–3.10, pp. 7–8). They can be computed from `SPY` closes up to and including t. The model is linear: Vol_t = β0 + β1 R1,t + β2 Σt (GL eq. 3.7).
- **Target.** GL use Oxford-Man 5-minute realized variance for RV (§3.5, p. 14). That is not in the workbook. The external series ended in 2022, so it cannot cover the sample. The workbook alternative is **close-to-close SPY realized volatility** over (t, t+h], h = 1, 5 or 21 days. It is noisier, and GL already report lower r² for RV than for implied volatility (Table 4 against Table 2). A second option is to use **VIX as the target** (GL §3.4). The forecast `VIXhat_t` is then "the VIX explained by the SPY path", and `VIX_t − VIXhat_t` is a measure of excess fear. That is legitimate, because VIX is used as a signal and only through row t.
- **Look-ahead risks.** (1) **The published parameters are fitted on 2000–2018** (GL p. 7; Tables 3 and 5). That training set overlaps our sample, so plugging in Table 5 values for SPX RV (α1 = 2.82, δ1 = 0.044, β1 = −0.042, α2 = 1.86, δ2 = 0.025, β2 = 0.71) is **look-ahead** for 2007–2018. Acceptable options: (a) fit α, δ and β by walk-forward on an expanding window, refitted annually, using only targets whose window closed by the refit date (purge h days); or (b) fix only the kernel *shapes* (α, δ) a priori, disclose that they come from the literature, and refit β walk-forward. Option (a) is cleaner. (2) **Burn-in.** GL use 1,000 business days of history (p. 10), and the workbook starts in 2007-01. Either truncate and renormalize the kernels and accept a burn-in of about 1 year (the RV kernels decay within weeks: δ ≈ 0.017–0.06 years, GL p. 15), or obtain SPY history before 2007 externally. The second is not recommended, because it adds external data for little gain. (3) The VIX-target kernel has α1 ≈ 1.06 (GL Table 3), which means very long memory, so truncation matters more for that target. This favors the RV target for a gate. (4) The overlap of h-day targets in fitting needs a purge or embargo.
- **Verdict.** G3 can be implemented and has a sound economic basis. It adds a non-trivial estimation pipeline and is the gate most exposed to look-ahead. G1 is the simplest gate with no look-ahead. The comparison of gates must be frozen before any results are seen. See the open decisions below.
- Guyon 2014 (SSRN 2425048) is mainly about PDV *pricing* models. For this project it only supports using path features (moving-average ratios, recent realized volatility) as volatility predictors. GL is the operational reference.

## 4. External data (WRDS)

**Not needed** for H1–H4. All signals and tradables are in `project.data`. OptionMetrics would only matter for a true gamma or straddle trade. The user's original idea 1 needs it, but options are outside the supplied tradables (IDEAS; SPEC R1-b), and the strategy would still have to trade at least two supplied assets (PDF pp. 3–5). Pre-2007 SPY history (CRSP via WRDS) would only shorten the PDV burn-in. It is optional and not recommended. If it were used, it would need documented timestamps and would be a feature only, not a tradable (PDF p. 3). Oxford-Man RV is not needed and does not cover the sample.

---

## 5. Recommendation (for the coordinator to propose; not approved)

**Recommended rule: H1. Volatility-targeted, beta-hedged short f30 + SPY, scaled by carry strength, with a pre-committed regime gate.** Instruments: `f30w_ret` (short) and `SPY` (beta hedge). Decision at close t, earning the row t+1 return. The default gate is **G1 (curve inversion)**. **G3 (walk-forward PDV volatility-premium gap)** is pre-registered as the single alternative gate, or the user picks one of the two now. **H4** is used as the rebalance convention (weekly, avoiding `exp_window` days). **H3** is left out of the base rule and, at most, pre-registered as one robustness variant.

**Fallback: H2.** Short f30, long f90, with a beta-neutral hedge ratio estimated on trailing data and the same gate and sizing. Use this if the user prefers lower tail exposure, or if the SPY β hedge proves unstable on the *training* window.

Rationale: H1 has the strongest documented economic source, the cleanest timing (every input is in row t), and the simplest tradable set. It is also directly comparable with the sample strategy, which trades the same f30 and SPY. H2 directly addresses H1's main failure mode (spike exposure) at the cost of carry and estimation risk.

## 6. Open decisions for the user (freeze before any results)

1. **Gate:** G1 only, G3 only, or G1 with G3 as one pre-registered alternative. Thresholds (s_ref, z*, c*, gap*) are fixed from economic reasoning or from the training window only.
2. **Hedge:** a trailing OLS β for the SPY hedge (window 126 days?) against a fixed β. For H2, choose among beta-neutral, volatility-weighted and structural h.
3. **Framing:** hedged absolute return (beta-neutral, short SPY) or "SPY + short-vol overlay" (relative return). The PDF allows both (p. 4).
4. **Sizing:** the volatility target σ*, the leverage cap L, and the source of ex-ante volatility (EWMA of `f30w_ret` or VVIX scaling).
5. **Rebalance:** daily, weekly, or a no-trade band. Whether to avoid the 3 trading days before expiry.
6. **Execution lag:** base case (close t, earn t+1). The extra-lag variant is a pre-registered robustness check.
7. **Evaluation windows (proposal):** estimation and design 2007-01 to 2016-12, validation 2017-01 to 2018-12, held-out 2019-01 to 2024-05. That held-out window matches GL's test period from 2019 and contains 2020 and 2022. The alternative is a walk-forward expanding window. Note the hindsight risk: Feb 2018 and Mar 2020 are already named as failure regimes.
8. **Missing and stale data:** treatment of the `f30w_ret` gaps (2022-10-04, 2023-03-20), the exact-zero `f*w_ret` days, and stale VVIX (coordinate with S1/S2).
9. **Benchmarks and metrics:** confirm ungated H1 as the primary benchmark, with the sample strategy and SPY as secondary. Fix the robustness grid (gate thresholds, β window, σ*) and a cost-sensitivity assumption (for example, x bp per unit of turnover).

## References

- Augustin, P., Cheng, I.-H., Van den Bergen, L. (2021). Volmageddon and the Failure of Short Volatility Products. *Financial Analysts Journal* 77(3), 35–51.
- Bollerslev, T., Tauchen, G., Zhou, H. (2009). Expected Stock Returns and Variance Risk Premia. *Review of Financial Studies* 22(11).
- Carr, P., Wu, L. (2009). Variance Risk Premiums. *Review of Financial Studies* 22(3).
- Cheng, I.-H. (2019). The VIX Premium. *Review of Financial Studies* 32(1).
- Eraker, B., Wu, Y. (2017). Explaining the Negative Returns to VIX Futures and ETNs: An Equilibrium Approach. *Journal of Financial Economics* 125(1).
- Griffin, J. M., Shams, A. (2018). Manipulation in the VIX? *Review of Financial Studies* 31(4).
- Guyon, J. (2014). Path-Dependent Volatility. SSRN 2425048 (`project/reference/PATH-DEPENDENT VOLATILITY.pdf`).
- Guyon, J., Lekeufack, J. (2023). Volatility Is (Mostly) Path-Dependent. SSRN 4174589 (`project/reference/VOLATILITY IS (MOSTLY) PATH-DEPENDENT.pdf`), §§3.1–3.5, Tables 2–6.
- Johnson, T. L. (2017). Risk Premia and the VIX Term Structure. *Journal of Financial and Quantitative Analysis* 52(6).
- Mixon, S. (2007). The Implied Volatility Term Structure of Stock Index Options. *Journal of Empirical Finance* 14(3).
- Moreira, A., Muir, T. (2017). Volatility-Managed Portfolios. *Journal of Finance* 72(4).
- Moskowitz, T., Ooi, Y. H., Pedersen, L. H. (2012). Time Series Momentum. *Journal of Financial Economics* 104(2).
- Simon, D. P., Campasano, J. (2012 working paper; published in *Journal of Derivatives*, details to confirm). The VIX Futures Basis: Evidence and Trading Strategies. https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/EFMA2013_0164_fullpaper.pdf

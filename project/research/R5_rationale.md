# R5 | What could pay for the P2 hedge?

The frozen portfolio sells short-dated volatility exposure and buys protection farther out. A positive expected return requires the compensation earned on the short position to exceed the expected cost of both hedges. Lower historical variance alone says nothing about that inequality.

**Recovery record.** The interrupted research session (agent a61d48dda0454dbd2, zero-based records) retrieved metadata at 123–126, 159–162 and 169, a basis paper at 200 and model excerpts at 204–214. Search snippets are leads only. Record 188 returned 403, 157 and 241 returned 429 and 243/245 hit the usage limit. No finished economic assessment was recovered. The audit below checks the publications independently.

## 1. Which premium?

P2 is a relative-value calendar spread with an absolute-return objective and residual exposure to volatility risk premia. Its economic hypothesis is that investors pay more for immediate crash protection than the spread spends insuring against broader repricing. A payoff concentrated in states of high marginal utility can command a high price and a low physical expected return. Protection demand and constrained risk-bearing capacity are possible mechanisms. Neither is observed directly in this workbook.

An individual option's implied volatility is the volatility input that matches its price at a given strike and expiry. VIX aggregates SPX options across strikes to measure roughly the square root of annualized risk-neutral variance over the next month, in percentage points. Define the **seller's variance premium** as the variance swap rate less physical expected realized variance over the same interval. Realized variance less the swap rate uses the opposite sign and contains forecast error. A positive seller premium in variance units need not survive a square-root transformation, a change of horizon or an equity hedge.

A future settling at T references the VIX settlement value then, itself forward-looking. Under deterministic rates its price approximates the risk-neutral expectation of that value. The short's expected point gain to expiry is therefore the futures quote less the physical expectation of settlement. This differs from today's futures-minus-spot basis by the expected change in VIX. A high spot index can fall exactly as anticipated, leaving the future unchanged. P2 earns daily marked returns on rolling exposures, so even the fixed-contract terminal premium is insufficient to forecast its return.

## 2. Maturity and relative repricing

A temporary jump affects the volatility window starting near the shock more strongly than a window starting months later. If front futures absorb more of that bad-state exposure per dollar, investors may accept a more negative expected percentage return for holding them. The back end can respond strongly when a shock changes beliefs about persistence. The expected ordering depends on price levels, horizon and risk prices. It need not hold per unit of risk or after scaling the hedge.

[Dew-Becker, Giglio, Le and Rodriguez (2017), *The price of variance risk*, Journal of Financial Economics 123(2), 225–250](https://doi.org/10.1016/j.jfineco.2016.04.003) find that compensation in variance swaps was concentrated in unexpected current variance, with little average compensation for news about future variance. This is the one additional citation recommended. It motivates distinguishing near-term shocks from future expectations. Both P2 legs reference future VIX, so this evidence leaves the sign of their hedged differential open.

## 3. Break-even condition

Write $r_{30},r_{90},r_S$ for the supplied f30w_ret, f90w_ret and SPY returns. At an eligible refresh use the trailing 126 sessions through close $t$ to estimate

$$
h=\frac{\operatorname{Cov}(r_{30},r_{90})}{\operatorname{Var}(r_{90})},\quad
u=-r_{30}+h r_{90},\quad
\beta=\frac{\operatorname{Cov}(u,r_S)}{\operatorname{Var}(r_S)}.
$$

With $\sigma=\sqrt{252}\,\mathrm{sd}_{63}(u-\beta r_S)$ using current slopes and sample standard deviation, let $k=\min\{0.10/\sigma,0.25,2/(1+|h|+|\beta|)\}$. Here $k$ denotes the effective scale after caps. The engine stores the uncapped scale and multiplier separately. Carry the last implemented coefficients between weekly resets, skipping week-ends one through three sessions before front expiry. P2 has no gate. Sources are [engine.py](../src/strategy/engine.py), estimate and refresh_schedule, and [SPEC](../SPEC.md), A1–A4 and D1b.

For $\mu_{j,t}=E_t^P[r_{j,t+1}]$ conditional on close information, the synchronized, zero-cost base case gives

$$
R_{t+1}=k_t(-r_{30,t+1}+h_t r_{90,t+1}-\beta_t r_{S,t+1}),\qquad
E_t[R_{t+1}]=k_t(-\mu_{30,t}+h_t\mu_{90,t}-\beta_t\mu_{S,t}).
$$

For positive scale the required inequality is $-\mu_{30,t}>h_t(-\mu_{90,t})+\beta_t\mu_{S,t}$. Expected trading and financing costs per NAV would add their amount divided by $k_t$ to the right side. When both long futures means are negative and $h>0$, a more negative front mean alone can still fall short if the back hedge is large.

## 4. What the hedges remove

The first slope minimizes historical spread variance. Conditional on that slope the second removes the sample linear SPY exposure. The two sequential projections need not jointly minimize variance when SPY and f90 covary. Shifting historical return means by constants leaves both slopes unchanged while changing the expected payoff under analogous shifts in future means. A positive residual beta calls for short SPY, which can help in a selloff and cost equity drift in a rally. A negative beta reverses the trade. Neither projection guarantees stable jump sensitivities, zero future beta or alpha.

## 5. Curve mechanics

On a stable upward-sloping maturity curve, an aging contract moves toward a lower quote. Locally, for a smooth curve $F_t(\tau)$ the long's proportional aging component is approximately $-\partial_\tau\log F_t(\tau)\,\Delta t$. The spread benefits when front proportional roll-down exceeds hedge-weighted back roll-down and equity drag. Actual changes also include revisions to the curve at fixed maturity. Roll-down and risk premia are different descriptions of expected gains and must not be added as independent income. A roll trade itself creates no instantaneous profit.

Convergence anchors each listed contract to its own final settlement. The workbook maintains standardized maturities and changes basket weights. Use market returns, never level differences. Even when f30 interpolates against spot, its market return uses the live front move over the prior f30 level. Basket rolls are absent from the target-weight turnover proxy. See [report](../report/template.tex), Market implementation, and [assignment](../project.pdf), pp. 3–6.

## 6. Regimes and observed shocks

Calm contango or normalization led by the front can reward the short. Sustained backwardation can reverse the aging benefit. A gradual rise concentrated at the front can consume carry repeatedly before hedge estimates adjust. A flat curve offers little buffer against hedge drag. An abrupt broad rise can instead favor the scaled back position. The distinction is visible even with similar beginning weights.

| Session | f30 return | f90 return | f30 weight | f90 weight | SPY weight | P2 return |
|---|---:|---:|---:|---:|---:|---:|
| 2018-02-05 | 0.99631 | 0.49535 | −0.25000 | 0.43909 | −0.09772 | −0.02748 |
| 2020-03-18 | 0.14923 | 0.22454 | −0.25000 | 0.44376 | −0.02714 | 0.06371 |

Sources throughout are under [results](../results/), with CSV row numbers counting the header as row 1. These rows are D2/episode_feb2018.csv:8 and D2/episode_feb_mar2020.csv:24, base timing. In February the scaled back gain fell short of the front loss. In March the back rose more even before scaling. The back also hurt on the reversal of March 23 (P2 −0.01043, latter file row 27). These observations explain the accounting. They cannot identify the news or flows that moved the curve.

## 7. Evidence and limits

P2 base annual arithmetic returns were 0.03609 in design, −0.09823 in validation and 0.08756 in the holdout (D1b/metrics.csv:12,30 and D2/metrics.csv:16). The registered P2 versus inversion-gated P1 Sharpe difference was 1.43826 with paired 95% interval [0.33960, 2.43125]. P1 versus matched-volatility P0 was −0.14610 [−0.59496, 0.31294] (D2/comparisons.csv:3,2). The former supports a portfolio comparison in that sample. It combines a change of exposure, hedge, sizing and gating, precluding attribution to a single premium.

The held-out sum of daily contributions was +0.70335 front, −0.18386 back and −0.04590 SPY, giving +0.47359 before compounding (D2/leg_attribution_annual.csv:36). In 2019 and 2021 front gains absorbed both hedge costs. In 2020 the back contributed +0.44240 against −0.16328 front and −0.01288 SPY (rows 30–32). This reversal matters because the largest calendar-year gain came from the hedge.

### 7b. Retrospective held-out evidence

These diagnostics reuse the same sample and are descriptive only. Removing 2020 observations leaves a Sharpe of 1.15783. January 2022 through May 2024 produced annual arithmetic return 0.00811 and Sharpe 0.21923 (D4_retro/subperiod_metrics.csv, ex_2020 and 2022-01_2024-05). The ten best days all occurred in 2020 and contributed 44.98798% of summed daily returns (D4_retro/concentration.csv:3). Deleting dates leaves subsequent portfolio decisions unchanged.

Compounded returns fell from 0.03200 in 2022 to 0.01048 in 2023 and −0.02379 through May 2024 (D2/annual_returns.csv:5–7, P2 base). In 2022 the front contributed little. In 2023 the back consumed nearly all of the front gain (+0.28735 versus −0.27211), and in partial 2024 it cost more than the front earned (D2/leg_attribution_annual.csv:33–35). A smaller relative carry advantage, changing shock persistence or mismatch between estimated and realized hedge sensitivities could each produce this pattern. A general disappearance of front carry is too strong an explanation.

The early comparison matters. Including 2020, annualized back contributions moved from +0.05148 to −0.14077. Comparing only 2019 and 2021 with the late period, back drag was similar (−0.14387 versus −0.14077) while annualized front gains fell from 0.25140 to 0.15130 ([D4 leg attribution](../results/D4_retro/leg_attribution_subperiods.csv), rows 5–7). These are realized contributions, with no decomposition into carry and news.

The front cap applied on 95.01101% of held-out days and 207 of 218 actual refreshes. Ten early resets lack sufficient return history for reconstruction. Unscaled gross exceeded its limit on 59 of 208 reconstructible resets (28.36538%), yet gross never determined the final reduction in that subset. No held day hit the gross cap ([D4 cap table](../results/D4_retro/cap_binding.csv), row 2 and [notes](../results/D4_retro/NOTES.md), bullets 1–2). Every baseline day in the common design and validation windows was at the front cap ([D3 sensitivity table](../results/D3_sensitivity/sensitivity_table.csv), rows 2 and 13). The tighter proportional constraint wins. Realized held-out volatility was 0.06004 against a 0.10 target (D4_retro/vol_target_vs_realized.csv:2). The book usually held a fixed front fraction with varying hedge weights. The cap limits exposure, leaves gap risk and prevents inferring what an unconstrained volatility target would have earned. It applied throughout the late subsample and outside 2020, so its frequency alone cannot explain deterioration.

## 8. Evidence verdict

The first two trading days to expiry plus expiry itself accounted for 49.39519% of summed held-out returns (D2x/expiry_by_bucket.csv:27, bucket 0–2). Both SPY trend states had positive held-out means and both had negative validation means (D2x/trend_by_state.csv:10–11,14–15). Expiry clustering could reflect settlement exposure, basket construction or a few exceptional moves. [R3 note](R3_note.md), design results (2)–(3), finds that a higher spot z-score predicts a five-day spot decline (t = −5.19), yet its incremental P2 coefficient controlling for basis and slope has t = −1.33. Spot predictability is an unreliable shortcut to spread profitability.

**Consistent with the proposed mechanism.** The accounting supports distinct sources of gains across episodes. Establishing compensation for front risk would require independently measured conditional expectations by maturity and evidence that their weighted differential predicts subsequent returns after equity exposure and costs in fresh data. A persistent nonpositive differential or profits confined to unexpected back repricing would weigh against the proposed mechanism. No such new test was run.

## 9. P4 as a secondary forecast test

[P4 code](../src/strategy/pdv.py), PDVConfig, kernel, GLModel, walk_forward and gates, agrees with [SPEC](../SPEC.md), R2 approved. It gates the SPY-hedged front short. P2 never conditions on this signal.

For SPY close $S_t$, set $r_t=S_t/S_{t-1}-1$, $\ell_t=\log(1+r_t)$, $\Delta=1/252$ year. For lag $i=0,\ldots,251$ and feature $m=1,2$, exponent $\alpha_m$ controls decay and shift $\delta_m$ regularizes the weight at zero.

$$
K_{mi}=\frac{(i\Delta+\delta_m)^{-\alpha_m}}
{\Delta\sum_{j=0}^{251}(j\Delta+\delta_m)^{-\alpha_m}},
\quad T_t=\sum_i K_{1i}r_{t-i},\qquad A_t=\sqrt{\sum_i K_{2i}r_{t-i}^2}.
$$

Only the normalization uses $\Delta$. Each kernel sums to 252. The trend and activity features include today's return. In annualized volatility points the forecast and subsequent realized target are

$$
\widehat{RV}_t=100(b_0+b_1T_t+b_2 A_t),\qquad
Y_t=100\sqrt{\frac{252}{21}\sum_{j=1}^{21}\ell_{t+j}^2}.
$$

Minimize $\sum_t[(Y_t-\widehat{RV}_t)/100]^2$ over eligible training rows. Profile out unconstrained $b$ by OLS. Start trust-region reflective least squares at the best grid combination in PDVConfig (grids listed in [R2 memo](R2_memo.md) §2). Bounds are $\alpha_1\in[0.5,6]$, $\alpha_2\in[1.05,6]$, both shifts in $[1/252,0.25]$ years. There is no forecast floor.

At the last row $d$ of each year from 2009, fit all seven parameters on expanding zero-based rows $252\le t\le d-42$. Purge incomplete forward targets and impose another 21 sessions of separation, allowing equality at $t+21=d-21$. Apply this fit throughout the following year. At close $t$, exit for the next return iff $VIX_t-\widehat{RV}_t<0$. Equality and pre-forecast dates leave the gate open. Reopen at full target, otherwise follow weekly resets and expiry skips. This gap compares SPX option-implied volatility with a SPY forecast over roughly matching horizons. It is an imperfect stress indicator.

The [supplied Guyon–Lekeufack paper](../reference/VOLATILITY%20IS%20%28MOSTLY%29%20PATH-DEPENDENT.pdf), pp. 7–11, equations 3.2, 3.5–3.10, motivates the affine form and shifted power laws. P4 renormalizes on 252 observations in place of the paper's infinite-grid convention and 1,000-day empirical history. The finite sum permits exponents below one. P4 substitutes a grid start for their lasso initialization and specifies its own SPY target, annual refits, embargo and trading rule.

[Refit log](../results/D2/refit_log.csv), rows 2–16, shows equal maximum target and cutoff rows throughout. The first fit uses 462 observations and first forecasts on 2010-01-04. Activity decay reaches 6 at the 2009–2015 refits and trend decay reaches 6 in 2020 and 2023 (rows 2–8, 13, 16). A boundary optimum limits interpretation of the memory horizon and may make forecasts sensitive to the allowed range. The trend lower bound was relaxed from 1.05 to 0.5 after design forecast fits ([R2 memo](R2_memo.md) §2). Disclose that the 2020 forecast used 2019 SPY history and February 2020 signal levels were inspected before held-out evaluation (SPEC R2-f). This was prior signal exposure.

## 10. Citation audit

[Technical source](../report/template.tex), lines 102, 115, 138 and 468–477. [Pitch source](../report/pitch/Investor_Presentation.tex), references 1–6, contains internal evidence references only. All ten publications are identifiable. Nine bibliographic entries are correct as written, allowing abbreviated page information. One title needs replacement. Claim qualifications apply separately. RFS denotes The Review of Financial Studies.

| Existing citation | Verified publication | Status | Claim and action |
|---|---|---|---|
| Augustin et al. 2021 | Patrick Augustin, Ing-Haw Cheng and Ludovic Van den Bergen, [Volmageddon and the Failure of Short Volatility Products](https://doi.org/10.1080/0015198X.2021.1913040), Financial Analysts Journal 77(3), 35–51 | Correct | Documents the February crash and rebalancing risks. Treat the back hedge as this project's response. |
| Bollerslev et al. 2009 | Tim Bollerslev, George Tauchen and Hao Zhou, [Expected Stock Returns and Variance Risk Premia](https://doi.org/10.1093/rfs/hhp008), RFS 22(11), 4463–4492 | Correct | Implied versus realized variance predicts equity returns in their study. Qualify any inference to futures profitability. |
| Carr and Wu 2009 | Peter Carr and Liuren Wu, [Variance Risk Premiums](https://doi.org/10.1093/rfs/hhn038), RFS 22(3), 1311–1341 | Correct | Supports option-based variance measurement. Specify the sign convention and describe P2 premium capture as a hypothesis. |
| Cheng 2019 | Ing-Haw Cheng, [The VIX Premium](https://doi.org/10.1093/rfs/hhy062), RFS 32(1), 180–227 | Correct | State that estimates fall or remain flat as risk rises and can be negative in some periods. No validation of these gates. |
| Eraker and Wu 2017 | Bjørn Eraker and Yue Wu, [Explaining the negative returns to volatility claims: An equilibrium approach](https://doi.org/10.1016/j.jfineco.2017.04.007), Journal of Financial Economics 125(1), 72–98 | Fix title | Replace “VIX futures and ETNs” with “volatility claims”. Negative long returns are supported in sample. |
| Guyon and Lekeufack 2023 | Julien Guyon and Jordan Lekeufack, [Volatility is (mostly) path-dependent](https://doi.org/10.1080/14697688.2023.2221281), Quantitative Finance 23(9), 1221–1258 | Correct | Show the square root in activity. Identify P4 as an adaptation. |
| Johnson 2017 | Travis L. Johnson, [Risk Premia and the VIX Term Structure](https://doi.org/10.1017/S0022109017000825), Journal of Financial and Quantitative Analysis 52(6), 2461–2490 | Correct | The second principal component conveys predictive information. Distinguish that slope factor from the particular two-node gate. |
| Moreira and Muir 2017 | Alan Moreira and Tyler Muir, [Volatility-Managed Portfolios](https://doi.org/10.1111/jofi.12513), Journal of Finance 72(4), 1611–1644 | Correct | Credit the principle only. Their [monthly inverse-variance rule](https://conference.nber.org/confer/2016/LTAMs16/Moreira_Muir.pdf) differs from weekly capped inverse standard deviation. |
| Politis and Romano 1994 | Dimitris N. Politis and Joseph P. Romano, [The Stationary Bootstrap](https://doi.org/10.1080/01621459.1994.10476870), Journal of the American Statistical Association 89(428), 1303–1313 | Correct | Supports resampling dependent stationary observations. Block length and paired statistics are project decisions. Structural breaks limit interpretation. |
| Simon and Campasano 2013 | David P. Simon and Jim Campasano, [The VIX Futures Basis: Evidence and Trading Strategies](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/VIX%20paper_EFMA.pdf), EFMA Reading conference manuscript, April 16, 2013 | Correct | Keep this version. In 2006–2011 the basis predicted futures returns with little evidence of predicting spot changes. |

**Interrupted DOI checks.** Johnson is the report entry above. Robert E. Whaley (2013), [Trading Volatility: At What Cost?](https://doi.org/10.3905/jpm.2013.40.1.095), The Journal of Portfolio Management 40(1), 95–108, studies VIX products and holding costs ([author manuscript](https://buildingarks.wordpress.com/wp-content/uploads/2014/06/whaley-on-vix-products.pdf)). Scott Mixon (2007), [The implied volatility term structure of stock index options](https://doi.org/10.1016/j.jempfin.2006.06.003), Journal of Empirical Finance 14(3), 333–354, concerns option term structure. Neither establishes the expected return of this hedged spread. Omit both from the report.

## Suggested text for the report

We study a relative-value position across volatility maturities with an absolute-return objective. Protection against an immediate volatility jump may be especially valuable when equity losses are severe. A nearby future may therefore offer its seller more compensation per dollar than a deferred future. The economic question is whether this advantage survives the quantity of deferred protection purchased and the cost of hedging residual equity exposure.

With $k_t$ the effective short weight in absolute value, $h_t$ the back hedge ratio, $\beta_t$ the spread's estimated equity beta and $\mu_{j,t}$ the conditional mean long return on leg $j$, the expected gross return is

$$
E_t[R_{t+1}]=k_t(-\mu_{30,t}+h_t\mu_{90,t}-\beta_t\mu_{\mathrm{SPY},t}).
$$

The hedge estimates minimize historical variation in successive steps. They impose no sign restriction on the expression in parentheses. A steep front curve can reward the short if quotes decline as contracts age, but a localized jump can overwhelm both hedges. A broad repricing can instead generate a gain on the larger deferred position.

The distinction mattered in the sample. Front gains covered hedge costs in 2019 and 2021, while the deferred leg drove the exceptional 2020 result. The front exposure limit usually determined position size. Weak validation and much smaller gains after 2021 argue for caution about persistence. The observed returns are consistent with compensation for bearing relative volatility risk, but they do not establish its source or demonstrate pure alpha.

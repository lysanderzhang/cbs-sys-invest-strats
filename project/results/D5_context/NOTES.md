# D5 portfolio context and market conditions for P2 (retrospective, descriptive)

Everything here is **retrospective and descriptive**. The held-out window (2019-01-02..2024-05-31) was already
spent in D2; nothing below is confirmatory, and nothing here selects, gates or filters P2 (SPEC D5). P2 is
`portfolio=P2, variant=base, data=recon`, zero cost, stitched from D1b design/validation and D2 held-out. SPY is
the workbook close-to-close return. Rerun: `cd project && $HOME/.venvs/sys-inv/bin/python src/diagnostics/d5_context.py`.
Checks: 49 of 49 PASS (see `checks.csv`).

## 1. Headline: does a 10/20/30% P2 sleeve improve an SPY portfolio? (monthly rebalanced, `blends_monthly.csv`)

| window | w | Sharpe | max DD | worst month | CVaR 5% | downside beta | corr SPY |
|---|---|---|---|---|---|---|---|
| design | 0.00 | 0.39625 | -0.55189 | -0.16519 | -0.03251 | 1.00000 | 1.00000 |
| design | 0.10 | 0.41210 | -0.50754 | -0.15044 | -0.02916 | 0.90328 | 0.99958 |
| design | 0.20 | 0.43282 | -0.45930 | -0.13570 | -0.02587 | 0.80655 | 0.99795 |
| design | 0.30 | 0.46012 | -0.40686 | -0.12096 | -0.02263 | 0.70983 | 0.99412 |
| validation | 0.00 | 0.64389 | -0.19349 | -0.08805 | -0.02245 | 1.00000 | 1.00000 |
| validation | 0.10 | 0.55812 | -0.17504 | -0.08025 | -0.02041 | 0.87786 | 0.99878 |
| validation | 0.20 | 0.44958 | -0.15643 | -0.07245 | -0.01841 | 0.75572 | 0.99387 |
| validation | 0.30 | 0.31001 | -0.13775 | -0.06465 | -0.01646 | 0.63359 | 0.98235 |
| heldout | 0.00 | 0.85621 | -0.33717 | -0.12487 | -0.03097 | 1.00000 | 1.00000 |
| heldout | 0.10 | 0.91274 | -0.29205 | -0.09630 | -0.02761 | 0.84373 | 0.99910 |
| heldout | 0.20 | 0.98178 | -0.24595 | -0.07467 | -0.02430 | 0.68747 | 0.99570 |
| heldout | 0.30 | 1.06749 | -0.19887 | -0.06578 | -0.02107 | 0.53120 | 0.98802 |
| full | 0.00 | 0.56094 | -0.55189 | -0.16519 | -0.03107 | 1.00000 | 1.00000 |
| full | 0.10 | 0.58171 | -0.50754 | -0.15044 | -0.02785 | 0.88565 | 0.99938 |
| full | 0.20 | 0.60745 | -0.45930 | -0.13570 | -0.02468 | 0.77130 | 0.99698 |
| full | 0.30 | 0.63968 | -0.40686 | -0.12096 | -0.02157 | 0.65695 | 0.99146 |

Change against SPY (w = 0):

| window | w | Sharpe up | max DD shallower | worst month better | CVaR better |
|---|---|---|---|---|---|
| design | 0.10 | yes | yes | yes | yes |
| design | 0.20 | yes | yes | yes | yes |
| design | 0.30 | yes | yes | yes | yes |
| validation | 0.10 | no | yes | yes | yes |
| validation | 0.20 | no | yes | yes | yes |
| validation | 0.30 | no | yes | yes | yes |
| heldout | 0.10 | yes | yes | yes | yes |
| heldout | 0.20 | yes | yes | yes | yes |
| heldout | 0.30 | yes | yes | yes | yes |
| full | 0.10 | yes | yes | yes | yes |
| full | 0.20 | yes | yes | yes | yes |
| full | 0.30 | yes | yes | yes | yes |

- In design, held-out and full, every listed metric improves monotonically in w: at 20%, Sharpe
  0.396 -> 0.433 (design),
  0.856 -> 0.982 (held-out),
  0.561 -> 0.607 (full); max drawdown
  -55.19% -> -45.93% (full).
- In **validation (2017-2018) the blend lowers Sharpe** (0.644 ->
  0.450 at 20%), while drawdown, worst month and CVaR still improve.
- The arithmetic return falls with w in every window (P2's mean is below SPY's). Part of the drawdown, CVaR and
  worst-month improvement is the lower volatility of the blend. Downside beta falls faster than daily beta in
  held-out (0.687 vs 0.778 at 20%),
  but not in design (0.807 vs 0.787).
  Daily correlation with SPY stays at or above 0.982 even at 30%.
- The daily-rebalanced check blend (`blends_daily.csv`) gives the same signs.

Paired stationary bootstrap, Sharpe(20% monthly blend) - Sharpe(SPY), daily returns (H-c settings: mean block 21,
10,000 resamples, seed 20261213, same implementation as D2; `bootstrap_blend20_vs_spy.csv`). Secondary and
descriptive:

| window | sharpe_blend20 | sharpe_spy | sharpe_diff_point | ci_lo | ci_hi | share_gt0 |
|---|---|---|---|---|---|---|
| design | 0.43282 | 0.39625 | 0.03657 | -0.00869 | 0.08566 | 0.94490 |
| validation | 0.44958 | 0.64389 | -0.19431 | -0.35884 | -0.05601 | 0.00220 |
| heldout | 0.98178 | 0.85621 | 0.12557 | 0.04772 | 0.19078 | 0.99960 |
| full | 0.60745 | 0.56094 | 0.04651 | 0.00491 | 0.08857 | 0.98680 |

The interval excludes zero on the positive side in held-out and full, includes zero in design, and excludes zero on
the negative side in validation.

## 2. Stress episodes (`stress_episodes.csv`; fixed calendar dates; compounded return and max drawdown inside the episode)

| episode | start | end | n_days | p2_ret | spy_ret | blend20_ret | p2_maxdd | spy_maxdd | blend20_maxdd |
|---|---|---|---|---|---|---|---|---|---|
| GFC | 2008-09-01 | 2008-11-28 | 63 | -0.02341 | -0.29644 | -0.24624 | -0.07797 | -0.41077 | -0.34141 |
| US downgrade | 2011-08-01 | 2011-08-31 | 23 | -0.00688 | -0.05498 | -0.04536 | -0.02628 | -0.13199 | -0.10798 |
| China deval | 2015-08-10 | 2015-08-31 | 16 | 0.00862 | -0.04943 | -0.03776 | -0.01754 | -0.11074 | -0.08878 |
| Volmageddon | 2018-01-29 | 2018-02-28 | 22 | -0.05425 | -0.05210 | -0.05264 | -0.05774 | -0.10102 | -0.08800 |
| Q4 2018 | 2018-10-01 | 2018-12-24 | 60 | -0.00473 | -0.18922 | -0.15329 | -0.02384 | -0.19203 | -0.15562 |
| COVID | 2020-02-19 | 2020-03-23 | 24 | 0.16244 | -0.33400 | -0.24265 | -0.02001 | -0.33717 | -0.24595 |
| 2022 bear | 2022-01-03 | 2022-10-12 | 196 | 0.02501 | -0.24059 | -0.19102 | -0.02235 | -0.24496 | -0.19495 |

P2 lost less than SPY in every episode except Volmageddon; it had a positive
return in China deval, COVID, 2022 bear. The 20% blend had a shallower drawdown than SPY in all seven episodes. In
Volmageddon P2 (-5.42%) lost about as much as SPY (-5.21%),
so the blend gave no return protection there (-5.26%).

## 3. SPY worst-decile months (`worst_decile_months.csv`; contemporaneous co-movement, not a decision rule)

Worst decile = the ceil(0.10 N) lowest SPY calendar months within each window.

| window | n_months | k_worst | spy_mean_worst | p2_mean_worst | p2_mean_other | p2_diff_worst_minus_other | p2_share_pos_worst |
|---|---|---|---|---|---|---|---|
| design | 114 | 12 | -0.08229 | 0.00119 | 0.00326 | -0.00207 | 0.58333 |
| validation | 24 | 3 | -0.06450 | -0.01556 | -0.00713 | -0.00843 | 0.33333 |
| heldout | 65 | 7 | -0.08402 | 0.02421 | 0.00537 | 0.01885 | 0.57143 |
| full | 203 | 21 | -0.08251 | 0.00889 | 0.00244 | 0.00644 | 0.57143 |

In held-out, P2 averaged 2.42% per month in SPY's worst 7
months against 0.54% otherwise. In design the sign is reversed
(0.12% vs 0.33%), and in validation P2 also lost in
SPY's worst months (-1.56%, only 3 months). The full-sample
gap (0.64%) comes from held-out (March 2020 among the worst months).
P2 is not a consistent hedge of SPY's worst months across windows.

## 4. Conditions (`conditions.csv`, `conditions_cutoffs.json`)

The state is the workbook value at each row's decision_date (close t, the previous session), paired with that row's
P2 return (t -> t+1). Cutoffs are fixed in SPEC D5. No full-sample quantiles. VVIX is compared with its expanding
median over workbook dates <= t; the first 251 workbook days are unassigned (125 design rows). P2 has no zero-return
days, so the two hit rates coincide. The t-statistics are Newey-West (Bartlett, 5 lags) on the bucket's daily
returns in time order. There are 5 overlapping conditions x 2-3 buckets x 4 windows and no multiple-testing
adjustment, and the conditions are correlated with each other (high VIX, flat or inverted slope and high VVIX tend to
coincide). Held-out and full:

| condition | bucket | window | n_days | share_days | ann_mean | ann_sharpe | nw_t_5lag | sum_ret_pp |
|---|---|---|---|---|---|---|---|---|
| vix | vix<15 | heldout | 330 | 0.2421 | 0.0282 | 0.7890 | 0.8932 | 3.6893 |
| vix | vix15-25 | heldout | 723 | 0.5304 | 0.0530 | 1.2113 | 2.1747 | 15.1933 |
| vix | vix>25 | heldout | 310 | 0.2274 | 0.2315 | 2.3195 | 2.2069 | 28.4763 |
| vix | vix<15 | full | 1354 | 0.3181 | -0.0391 | -0.8912 | -1.9738 | -21.0223 |
| vix | vix15-25 | full | 2061 | 0.4841 | 0.0505 | 1.0647 | 3.0130 | 41.3030 |
| vix | vix>25 | full | 842 | 0.1978 | 0.1248 | 1.5983 | 2.5035 | 41.7133 |
| c1 | backwardation | heldout | 202 | 0.1482 | 0.2390 | 2.1533 | 1.5612 | 19.1604 |
| c1 | mild_contango | heldout | 574 | 0.4211 | 0.0567 | 1.2208 | 1.8719 | 12.9043 |
| c1 | steep_contango | heldout | 587 | 0.4307 | 0.0657 | 1.4644 | 2.3093 | 15.2942 |
| c1 | backwardation | full | 761 | 0.1788 | 0.0747 | 0.8851 | 1.3540 | 22.5492 |
| c1 | mild_contango | full | 1619 | 0.3803 | 0.0248 | 0.5432 | 1.3772 | 15.9315 |
| c1 | steep_contango | full | 1877 | 0.4409 | 0.0316 | 0.7161 | 1.8100 | 23.5132 |
| c2 | backwardation | heldout | 222 | 0.1629 | 0.3714 | 3.4040 | 2.6795 | 32.7171 |
| c2 | mild_contango | heldout | 270 | 0.1981 | 0.0449 | 0.8067 | 0.7863 | 4.8085 |
| c2 | steep_contango | heldout | 871 | 0.6390 | 0.0284 | 0.7190 | 1.3245 | 9.8332 |
| c2 | backwardation | full | 759 | 0.1783 | 0.1577 | 1.8891 | 2.8826 | 47.5009 |
| c2 | mild_contango | full | 756 | 0.1776 | 0.0918 | 1.8096 | 2.7245 | 27.5299 |
| c2 | steep_contango | full | 2742 | 0.6441 | -0.0120 | -0.2770 | -0.8266 | -13.0368 |
| trend21 | down | heldout | 428 | 0.3140 | 0.1157 | 1.4251 | 1.5482 | 19.6579 |
| trend21 | up | heldout | 935 | 0.6860 | 0.0747 | 1.5775 | 3.2748 | 27.7010 |
| trend21 | down | full | 1445 | 0.3394 | 0.0540 | 0.8178 | 1.7691 | 30.9691 |
| trend21 | up | full | 2812 | 0.6606 | 0.0278 | 0.5953 | 1.9132 | 31.0249 |
| vvix | below | heldout | 436 | 0.3199 | -0.0247 | -0.7118 | -0.9209 | -4.2790 |
| vvix | above | heldout | 927 | 0.6801 | 0.1404 | 2.0473 | 3.5885 | 51.6378 |
| vvix | below | full | 1472 | 0.3458 | -0.0279 | -0.6786 | -1.5194 | -16.2852 |
| vvix | above | full | 2660 | 0.6249 | 0.0670 | 1.1435 | 3.4087 | 70.6742 |
| vvix | unassigned | full | 125 | 0.0294 | 0.1533 | 1.9192 | 1.5688 | 7.6050 |

- **VIX level.** Full: VIX < 15 ann. mean -3.91% (t -1.97),
  15-25 5.05% (t 3.01),
  > 25 12.48% (t 2.50).
  Validation losses sit mostly in VIX < 15 (-16.59 pp of
  -19.61 pp, t -2.89).
- **Slope c2 = f90/f30 - 1.** Full: steep contango (>= 0.05, 64.41% of days)
  -1.20% (t -0.83);
  mild 9.18% (t 2.72);
  backwardation 15.77% (t 2.88).
  In validation steep contango carries -18.48 pp
  (t -3.15).
- **Front basis c1 = f30/VIX - 1.** No monotone pattern: full-sample t-statistics are
  1.35 / 1.38 /
  1.81 (backwardation / mild / steep).
- **SPY 21-day trend.** Little difference between up and down states (full ann. mean
  2.78% up vs 5.40% down; t
  1.91 and 1.77).
- **VVIX vs expanding median.** Full: above 6.70% (t 3.41),
  below -2.79% (t -1.52). Held-out
  above-median days carry 51.64 pp of the window's
  47.36 pp. In validation both VVIX buckets lose.

## 5. Mechanism (`mechanism_legs.csv`; summed daily leg contributions w_leg x r_leg in pp, driver leg returns)

| period | n_days | spy_leg_pp | f30_leg_pp | f90_leg_pp | p2_sum_ret_pp | mean_w_f30 | mean_w_f90 | f30_leg_return_compounded | f90_leg_return_compounded | state_VIX | state_c1 | state_c2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calendar 2017 | 251 | -3.7378 | 29.9085 | -38.0778 | -11.9070 | -0.2500 | 0.4272 | -0.7342 | -0.6017 | 14.0400 | 0.1179 | 0.1364 |
| Feb 2018 | 22 | 0.4472 | -22.3660 | 16.4166 | -5.5022 | -0.2500 | 0.4512 | 0.6638 | 0.2977 | 11.0800 | 0.1336 | 0.1041 |
| COVID | 30 | 0.6058 | -36.4720 | 50.1929 | 14.3267 | -0.2405 | 0.4085 | 2.3412 | 1.4279 | 14.8300 | 0.0688 | 0.0515 |

The legs sum to P2's summed return in each period (max daily residual below 1e-10).
- **2017:** the short front leg earned 29.91 pp, but the long f90 leg
  (mean weight 0.427) lost -38.08 pp as the 90-day
  futures index fell -60.17% in a low-VIX, steep-contango year. The
  SPY hedge leg added -3.74 pp. Net -11.91 pp.
- **Feb 2018:** the front index rose 66.38%, so the short front leg
  lost -22.37 pp; the long f90 leg recovered 16.42 pp.
  Net -5.50 pp. The episode started from VIX 11.08 and steep contango.
- **COVID:** the long f90 leg earned 50.19 pp against -36.47 pp on
  the short front leg. Net 14.33 pp. The spike was larger and longer than in Feb
  2018, so the larger long-f90 weight outweighed the short front leg.

## 6. When P2 earns / when it bleeds (descriptive, these samples only)

P2 earned when the VIX was at or above 15, when the futures curve was flat or inverted (c2 < 0.05), when VVIX was
above its running median, and in prolonged volatility spikes such as COVID 2020. In those periods the long 90-day
leg gained more than the short front leg lost. P2 bled in calm markets: VIX below 15, a steep contango curve
(c2 >= 0.05) and VVIX below its median, as in 2017. There the long 90-day leg rolled down faster than the short front
leg earned. This calm-market loss is clear in the full sample and in 2017-2018. In held-out, calm days were still
slightly positive: VIX < 15 2.82% (t 0.89)
and steep contango 2.84% (t 1.32).
Most held-out return came on high-VIX, inverted-curve and above-median-VVIX days. P2 also lost in a sudden front-end spike from a calm start (Feb 2018), when the short front leg lost
more than the 90-day leg gained. As a 10-30% sleeve it raised SPY's Sharpe and cut drawdown, worst month and
CVaR in design, held-out and full. In 2017-2018 the sleeve cut risk but lowered Sharpe. These are associations in
one history. They do not show that the conditions cause the returns, and they are not a timing rule.

## Conventions

- Timing: state at decision_date t (the previous workbook session for every row, checked) paired with the row's `ret`.
- Monthly blend: target weights at the start of each month's first trading day, drift within the month. The first
  window day starts at target. Daily blend: fixed weights each day.
- Drawdown: NAV = 1 before the first return of the window or episode. Monthly returns compound inside the window
  (July 2007 is partial in design and full).
- CVaR 5%: mean of the ceil(0.05 n) lowest daily returns. Beta and correlation use daily data with ddof 1.
  Downside beta: OLS slope of the monthly blend on monthly SPY over SPY < 0 months.
- Leg reconciliation uses driver leg returns: D1b `inputs_*.csv` (`f*_ret_base`, `spy_ret`) and D2 paired
  (`f*_ret_recon`, `spy_ret`). Blends and conditions use the workbook SPY return. It matches the driver SPY return
  within the 10 dp storage rounding (`checks.csv`).
- `stitched_p2_spy.csv` holds every row: returns, weights, legs, state at the decision date, bucket labels and blend returns.

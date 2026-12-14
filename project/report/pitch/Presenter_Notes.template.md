# VIX Futures Calendar-Spread Carry

1. **Opening.** P2 earned @@CoverReturn@@ annualized arithmetic return with Sharpe @@PxHoPtwoSh@@ and a @@CoverDrawdown@@ maximum drawdown over @@HoDays@@ held-out sessions. These are gross simulated results.
2. **Portfolio application.** Low average SPY beta (@@PxHoPtwoBeta@@) suggests a role alongside equities. Point to the validation drawdown before discussing any allocation.
3. **Portfolio benefit.** An 80/20 SPY and spread mix, rebalanced monthly, had a shallower maximum drawdown, a better worst month and lower daily CVaR than SPY alone in every period. Out-of-sample its Sharpe rose from @@PxBlHoZeroSh@@ to @@PxBlHoTwentySh@@ and drawdown went from @@PxBlHoZeroMdd@@ to @@PxBlHoTwentyMdd@@. Say plainly that 2017–2018 is the exception on Sharpe (@@PxBlVaZeroSh@@ to @@PxBlVaTwentySh@@) and that every period gave up some return. These periods were already used in testing, so this is context, not a new test.
4. **When it earns.** The spread did best with VIX above @@CutVixHi@@, an inverted curve or elevated VVIX, and bled in calm, steep-contango markets such as 2017. February 2018 shows the other weakness: a sudden front-end spike from a calm start. The 2020 gain came from the long f90 leg (@@PxMcCovidFb@@ points). These are associations, not a timing rule, and the rules stay unchanged.
5. **Basis.** A decline in VIX can be fully priced in. The fixed-contract examples show how changes in basis can offset changes in spot.
6. **Exit or hedge.** The central decision is whether to exit the front short during stress or keep a deferred hedge in place.
7. **Three legs.** A near-term protection premium can pay only if it covers the expected drag from the longer maturity, the SPY adjustment and costs. The sequential regressions estimate hedge ratios, not expected returns.
8. **Limits.** The @@PxCapFthirty@@ short cap bound on @@PxCapDays@@ of invested days and @@PxCapResets@@ of actual resets. Dollar exposures vary with NAV. A @@PxVolTarget@@ risk target produced @@PxHoPtwoVol@@ realized volatility over the holdout.
9. **Shock example.** In the hypothetical reset, the hedges recover 128 of the 160 basis points lost on the short. A large front-end spike can overwhelm both.
10. **Benchmarks.** SPY earned more, while P2 had a higher sample Sharpe. The interval for the difference versus SPY spans zero.
11. **Drawdown.** Point to the sharp rise in 2020 and slow progress after 2021. The worst held-out drawdown understates the loss experienced in validation.
12. **Primary tests.** The inversion gate's Sharpe difference of @@PxHbOneD@@ has an interval spanning zero. The spread beat the gated strategy by @@PxHbTwoD@@ over this sample.
13. **Annual attribution.** In 2020 f90 contributed @@PxLegFbTwenty@@ points and f30 contributed @@PxLegFaTwenty@@ points. The annual portfolio return compounds daily returns.
14. **Attribution by period.** The table annualizes each daily mean. Excluding 2020, Sharpe was @@PxExShock@@. From 2022 through May 2024 it fell to @@PxRecent@@. Against 2019 and 2021, weaker front gains explain most of the deterioration. Against the full early period, the deferred leg's reversal dominates. The comparison cannot identify a lasting regime shift.
15. **Validation and delay.** All sensitivity variants lost money in validation. The pre-specified relative delay hypothesis failed as delayed P1 benefited from several short-lived inversions.
16. **Episodes.** February 2018 illustrates front-end shock risk. The longer leg helped in March 2020, then hurt during the reversal.
17. **Costs.** Modeled turnover of @@PxHoPtwoTurnD@@ times NAV per year excludes underlying basket rolls. Reconcile daily contract quantities, spread costs and margin before relying on modeled net results.
18. **Expiry.** The 0–2 day bucket contributed @@PxXHoPtwoZSum@@ percentage points or @@PxXHoPtwoZShare@@ of the summed holdout. The same bucket lost money in validation.
19. **Mandate.** Seek a $1m allocation conditional on replication and a written risk budget. Independent review must address observed net returns, costs, capacity and operations before any increase to $10m.
20. **Sensitivity.** Invariance when the cap binds tells us little about the quality of volatility forecasts. No parameters changed as a result of these diagnostics.
21. **Signal diagnostics.** Separate the forecast comparator and descriptive regressions from the spreads actually implemented in P2.
22. **Sources.** Use the technical report and number map to connect historical figures to their original result files.

# D3 NOTES (descriptive; no recommendation, no adoption)

Common dates: design 2008-01-04..2016-12-30 (n=2265), validation 2017-01-03..2018-12-31 (n=503); data truncated at 2018-12-31.

1. Baseline reproduces D1b P2 base exactly (in-memory 0.0; CSV differences are print rounding only), so all variants sit on the frozen engine.
2. In the baseline the f30 cap binds on 100% of invested days and 100% of refresh decisions in both windows, so P2 is effectively held at |w_f30| = 0.25 rather than at the vol target.
3. Consequence: sigma window (21, 126) and vol target 0.12 give results identical to baseline (Sharpe, return, MDD all unchanged to the printed precision); vol target 0.08 changes Sharpe only in the 4th decimal in design (0.6259 vs 0.6261) because the cap stops binding on about 0.6% of days.
4. The cap level scales return, vol, MDD and turnover almost proportionally and leaves Sharpe near-constant: cap 0.15 gives ann_ret 1.8% / vol 2.8% (design) against 2.9% / 4.7% baseline; cap 0.35 gives 4.1% / 6.6%, and the cap binds on 97.9% of days (design) and 92.3% (validation).
5. The beta/h window moves Sharpe most among the non-trivial parameters in design (63: 0.600, 126: 0.626, 252: 0.533), with no monotone pattern; the 252 variant enters at a later date, which is a coupled warm-up change.
6. Validation Sharpe is negative for every variant (range about -1.79 to -1.35). The beta/h window variants (63, 252) are less negative (-1.35, -1.48) than baseline (-1.71); the cap and vol-target variants leave it at -1.70 to -1.71.
7. Design Sharpe is positive for all 11 variants (0.53 to 0.63), so the sign of design and validation results is the same for every variant (design positive, validation negative); validation is only 503 days.
8. Refresh frequency: daily lowers Sharpe in both windows (design 0.616, validation -1.789) and raises turnover (4.28 and 4.41 against 4.22 and 4.26); biweekly is close to baseline (0.621 and -1.696) with turnover 4.19 and 4.12.
9. Turnover (synthetic-leg proxy, drift-adjusted) is 2.5 to 5.9 per year across variants (design and validation); it scales with the cap, and among the non-cap variants it is highest for the 63-day beta/h window (4.5 design, 4.8 validation).
10. Max drawdown is -18.6% baseline in design and -19.8% in validation; cap 0.35 widens it to -25.2% and -26.6%, cap 0.15 narrows it to -11.5% and -12.3%.
11. The gross cap (2.0) never binds on any refresh decision in any variant (cap_gross_refresh_share = 0).
12. Biweekly uses the protocol's skip-not-shift convention and the first week-end after row 126 as anchor; other conventions were not run. The study explores parameter dependence only.

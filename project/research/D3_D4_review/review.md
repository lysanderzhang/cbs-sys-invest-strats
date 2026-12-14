# P2 independent checks

D3-R PASS and D4-R PASS after corrections. Run check3.py and check4.py with the course interpreter from project/. Initial audit findings follow. D3 protocol mtime 04:56:27 UTC on December 14 precedes run_log start 04:57:00 and output creation 04:57:02. Local timestamps support order for this run only. Initial sensitivity.py:113–118 read the full workbook before truncation. Original D4 NOTES and checks use workbook and D1b, invert the volatility condition and conflate NAV weights with notionals. Original 1e-12 leg check failed. The review scripts use no project imports and never rerun held-out performance.

## D4-R retrospective, descriptive only

From results/D2/daily_long_heldout.csv (P2/base/recon) and daily_paired_heldout.csv, check4.py aligns every decision with the preceding close and confirms identical archived returns and weights across files. All 1,363 return days invested from 2019-01-02 to 2024-05-31. No weight changes on 1,081 holds or 64 expiry skips. At cap on 1,295/1,363 invested days (95.011%) and 207/218 refreshes (94.954%). These differ from 1,297/1,363 archived daily targets at the cap. A fresh unconstrained 10%/σ exceeds 25% on 1,171/1,237 independently estimable decisions (2019-07-02 to 2024-05-30, prior 126 D2 rows including decision close). Minimum distance from threshold 0.000153. Capped daily targets agree within 4.86e-11 and all three refreshed weights within 1.92e-10 over 198 refreshes. Earlier raw daily targets cannot be recovered exactly.

Recovering unit weights from archived refresh positions requires only 63 prior returns for volatility. 208/218 refreshes qualify starting 2019-04-05. On 2024-05-24 the normalized f30, f90 and SPY exposures were −1, 1.45563713 and −0.33476136, giving σ=11.46486%, k=0.87223 and effective weights −0.25, 0.36390928 and −0.08369034. Over available refreshes median unit σ was 16.4588%, median raw k 0.607579 (2.43× cap), and median estimated portfolio volatility 4.1147%. Of those 208, 197 exceeded the front cap, 59 also exceeded gross 2 before limits, none bound on gross first. Maximum realized gross was 0.817052 across all days. The initial ten refreshes have known weights but insufficient return history for raw k. A full-sample raw median is unsupported. Realized volatility was 6.0044%, median trailing 63-day vol 4.2232%, 65/1,301 windows above 10%. Overlapping windows do not test forecast accuracy. This is a capped calendar spread with volatility-based deleveraging. With gross slack the target is attainable when unit σ ≥40%. Weights are NAV fractions, dollar notionals vary.

|Sample|Days|Arithmetic %|Vol %|Sharpe|Compounded %|Daily sum %|f30 pp/yr|f90 pp/yr|SPY pp/yr|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|All|1363|8.7560|6.0044|1.4583|59.0195|47.3589|13.0040|−3.3994|−0.8486|
|Ex 2020|1110|4.7073|4.0656|1.157832|22.5916|20.7344|19.6749|−14.2180|−0.7497|
|2020|253|26.5192|10.9806|2.4151|29.7148|26.6245|−16.2635|44.0655|−1.2828|
|2019–21|757|15.1165|7.3247|2.0638|56.2059|45.4096|11.3021|5.1485|−1.3341|
|2019 and 2021|504|9.3926|4.4541|2.1087|20.4225|18.7851|25.1396|−14.3873|−1.3598|
|2022–May 2024|606|0.8106|3.6975|0.219227|1.8012|1.9493|15.1299|−14.0771|−0.2422|

2020 provided 56.2185% of summed daily returns. The best five and ten days, all in 2020, supplied 32.87% and 44.99%. Relative to 2019–21, the long f90 contribution dropped 19.23 percentage points annually while f30 and SPY improved 3.83 and 1.09 points. Against 2019 and 2021 alone, f30 fell 10.01 points while f90 and SPY improved 0.31 and 1.12. These are arithmetic contributions, not transaction costs or estimates of a causal risk premium. The data do not establish structural change. 2024 through May compounded −2.379%, annualized arithmetic −5.733%.

src/strategy/run_d2.py write_daily formats three weights, three underlying returns and the portfolio return independently to ten decimals. No prior rounding in that export. For e=5e−11, each archived product differs by at most e(|w|+|r|)+e² via expansion. Sum over three products, add e for the stored return and 1e−15 for binary arithmetic (three products, two additions, subtraction and conversion at magnitudes below one). 1,333 days fail the old 1e−12 test. The largest residual, 5.60879e−11 on 2021-01-07, lies below its 9.32626e−11 bound. Maximum residual/bound across all dates is 0.604. Thus storage precision suffices to explain the discrepancy, without proving the exact discarded digits. Annual leg sums differ from leg_attribution_annual.csv by at most 7.49e−11, within summed product bounds plus one annual rounding. No frozen edits.

**D4-R PASS after correction.** Revised src/diagnostics/d4_retro.py reads only four D2 files, with hashes rechecked against results/D4_retro/inputs_sha256.csv. Original concentration.csv used full N for annual return and reduced N for Sharpe. Corrected full-sample top-five exclusion is 5.89934% annual arithmetic versus 5.87770% originally. Top-ten exclusion gives 4.85246% versus 4.81685%, Sharpe 1.01153. The corrected concentration, subperiod_metrics, annualized leg_attribution_subperiods, refresh_level_derived, overall cap_binding and refresh quantiles in vol_target_vs_realized match within 1e−13 absolute on checked fields. D2 metrics agree within 5e−9 at eight decimals. The nine revised checks passed. The code uses a slightly larger floating-point allowance than this independent test. The original failure is preserved in _archive/pre_checkpoint_2026-12-14/.

## D3-R PASS after correction

The revised src/robustness/sensitivity.py streams the first 3,021 observations only. The workbook hash matches 0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e. Hashing reads bytes but exposes no later observations to the analysis. Expiries beyond cutoff are at least 12 weekdays away, outside both F1-drop and skip windows. The final Monday earns no later observation. The bounded rerun’s three CSVs and configuration matched results/D3_sensitivity/ byte-for-byte. The original PROTOCOL.md refers to the earlier calendar method.

check3.py independently reads the prefix and reconstructs flagged rows. Of 23 f30 and 42 f90 flags including initial blanks, only f30 on 2009-07-17 and 2017-03-07 qualified for reconstruction with moved, expiry-matched, nonspot contracts. Both weighted changes were zero. At close t, regress f30 on f90 and then the short-front plus h times back spread on SPY with intercepts. Size the hedged unit by the minimum of target divided by annual sample volatility, front cap and 2 divided by unit gross. Carry NAV fractions from each decision into the following return. Gross never limits. Baseline through row 126 warms up even with the 63-day hedge. The 252-day hedge alone requires 252 warm-up returns. First entry is independent of the schedule. Other changes affect one parameter each.

Use the final ISO week row, every trading day, or alternating week ends after row 126 starting with the first. One to three trading days to F1 expiry suppress a scheduled refresh without shifting parity. Common design/validation skip counts are weekly 108/24, daily 324/72 and biweekly 55/12. Native D1b design and validation dates, actions, P2 base recon returns, three weights and drift turnover match daily_returns_weights files over 2,391 and 503 rows within 5.001e−11 absolute. Five native statistics match metrics.csv within 5e−9. Annual turnover is 252 times mean sum of absolute differences between today’s weights and yesterday’s weights multiplied by each leg’s gross return divided by portfolio gross return. It excludes basket rolls. Annual arithmetic and sample volatility use 252 and √252. Sharpe uses zero cash rate. Drawdown starts from unit wealth in each window.

All 30,448 daily_returns_variants rows match within 5.1e−13 absolute including weights. All 22 sensitivity_table rows match within 5.01e−10 relative plus 1e−14 absolute for ten significant digits. D covers 2008-01-04 through 2016-12-30 (2,265 days). V covers 2017-01-03 through 2018-12-31 (503 days). Cap days use absolute tolerance 1e−12. Refresh counts exclude entry.

|Change|Period|Return %|Vol %|Sharpe|MDD %|Turnover ×/yr|Cap days %|Capped/refresh|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|baseline|D|2.9450|4.7035|0.6261|-18.5987|4.2176|100.0000|361/361|
|baseline|V|-9.8234|5.7555|-1.7068|-19.7677|4.2560|100.0000|81/81|
|beta h window=63|D|2.8160|4.6930|0.6000|-18.6348|4.5142|100.0000|361/361|
|beta h window=63|V|-8.5875|6.3489|-1.3526|-17.9473|4.8498|100.0000|81/81|
|beta h window=252|D|2.4753|4.6471|0.5327|-19.4438|4.1476|100.0000|361/361|
|beta h window=252|V|-8.5804|5.7828|-1.4838|-18.8142|3.8898|100.0000|81/81|
|sigma window=21|D|2.9450|4.7035|0.6261|-18.5987|4.2176|100.0000|361/361|
|sigma window=21|V|-9.8234|5.7555|-1.7068|-19.7677|4.2560|100.0000|81/81|
|sigma window=126|D|2.9450|4.7035|0.6261|-18.5987|4.2176|100.0000|361/361|
|sigma window=126|V|-9.8234|5.7555|-1.7068|-19.7677|4.2560|100.0000|81/81|
|cap f30=0.15|D|1.7670|2.8221|0.6261|-11.5253|2.5256|100.0000|361/361|
|cap f30=0.15|V|-5.8940|3.4533|-1.7068|-12.3203|2.5625|100.0000|81/81|
|cap f30=0.35|D|4.0917|6.5698|0.6228|-25.2078|5.9179|97.9249|353/361|
|cap f30=0.35|V|-13.7101|8.0434|-1.7045|-26.5839|5.9398|92.2465|75/81|
|vol target=0.08|D|2.9436|4.7031|0.6259|-18.5987|4.2186|99.3819|359/361|
|vol target=0.08|V|-9.8234|5.7555|-1.7068|-19.7677|4.2560|100.0000|81/81|
|vol target=0.12|D|2.9450|4.7035|0.6261|-18.5987|4.2176|100.0000|361/361|
|vol target=0.12|V|-9.8234|5.7555|-1.7068|-19.7677|4.2560|100.0000|81/81|
|refresh=daily|D|2.8740|4.6645|0.6161|-18.5577|4.2793|100.0000|1941/1941|
|refresh=daily|V|-10.3527|5.7870|-1.7890|-20.5616|4.4095|100.0000|431/431|
|refresh=biweekly|D|2.9240|4.7074|0.6211|-19.2779|4.1910|100.0000|180/180|
|refresh=biweekly|V|-9.7713|5.7608|-1.6962|-19.9233|4.1161|100.0000|40/40|

Every design Sharpe is positive and every validation Sharpe negative. Across both samples the lowest raw refresh scales for baseline, σ21, σ126 and target 12% were 0.30726, 0.25145, 0.35465 and 0.36872. Each exceeds the front cap, explaining identical returns. At target 8%, scales fell to 0.245810 and 0.247608 on two December 2008 refreshes. Fourteen return days from December 8–26 were below cap, so blanket invariance is false. The 15% cap scales baseline weights by 0.6. A 35% cap increases drawdowns and sometimes permits volatility scaling. The hedge window materially changes Sharpe without reversing either sign. Daily refresh raises turnover relative to weekly in both periods. These descriptive comparisons give no basis here to change the frozen specification.

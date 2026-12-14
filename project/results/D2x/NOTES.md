# D2x descriptive diagnostics (P1/P2, base, recon). Descriptive conditioning only, not rules, no tests.

Command: `$HOME/.venvs/sys-inv/bin/python project/src/diagnostics/d2x.py` (interpreter /Users/lysanzh/.venvs/sys-inv/bin/python verified).
Inputs and SHA-256: see `inputs_sha256.csv` (workbook 0dab7531...099f109e; D1b design 4b535c51...; D1b validation 69a50a76...; D2 held-out 74b9c643...).
Outputs: trend_by_state.csv, expiry_by_bucket.csv, vixnode_split.csv, vixnode_by_bucket_P1.csv, slope_artefact.csv, checks.csv, inputs_sha256.csv.
Conventions: state/bucket/gate use decision close t (return row t+1). Gate closed iff f60<f30. Gate exit = open at t-1, closed at t; re-entry = the reverse (t-1 is the previous workbook row). Design rows start 2007-07-06 (warm-up), so the first 126 design return rows have no 252-row SPY history and are shown as state "n/a". Slope disagreement = (s_int<0) != (s_con<0); s_con uses F3/F2 when F1 tdte<=2. VIX-node flag = positive VIX weight in the f30 or f60 basket at t. Held-out label: "held-out (post-run, descriptive)".

Checks (all pass): returns summed across states, buckets and VIX flag equal the window total within 1e-12 (max abs diff 5.6e-17), for all window x portfolio. Derived gate matches gate_open_at_decision on 1363/1363 held-out P1 rows. Closed iff P1 w_f30==0: 2391/2391 design, 503/503 validation.

Observations (descriptive)
1. Trend: the gate is closed far more often when SPY 12m state is down (design 49% of down days vs 8% of up; held-out 27% vs 11%; validation has only 10 down days). Exits and re-entries are within a few counts of each other in every state (corrected by coordinator after the D2x-R review).
2. P1 return by state is not stable across windows: design up Sharpe 0.49 / down 1.84; held-out up -0.20 / down 0.83; validation is up-only (-0.92). Down-state days carry 40% of the design P1 sum and 895% of the held-out P1 sum (the held-out total is near zero, so shares are unstable).
3. P2 (ungated) is positive in both states in design and held-out (held-out up 1.65, down 1.27 Sharpe) and negative in validation (all up-state days).
4. Expiry: the 0-2 and 3-5 day buckets hold ~29% of design days. P2 earns most in the 0-2 bucket (design 0.275 of 0.342 total sum; held-out 0.234 of 0.474). P1 in 0-2 is +0.159 in design but -0.064 held-out and -0.037 validation, i.e. no consistent sign.
5. VIX-node days are ~9-10% of days (214/2391 design, 133/1363 held-out). P1 design Sharpe on those days is 2.57 against 0.43 elsewhere; this does not carry to validation (-0.79 vs -0.94) or held-out (-0.30 vs 0.05).
6. Slope artefact: interpolated and contract slopes correlate 0.94 (design), 0.94 (validation), 0.92 (held-out). The gate state disagrees on 3.0%, 2.2% and 3.4% of days. Disagreement is more frequent in the 0-2 and 3-5 buckets in design (4.4%) than 16+ (1.8%). P1 return on disagreement days is small and mixed in sign by bucket (design all-bucket sum +0.011; held-out +0.008).
Caveats: small cells (validation down state n=10, several disagreement cells) and share-of-total is unstable when the total is near zero.

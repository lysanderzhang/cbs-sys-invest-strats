# Final project — VIX Futures Calendar-Spread Carry

Hanyu Zhang · FINCB9339 Systematic Investment Strategies · Fall 2026

**Read the deliverables:**
- [**Research report (PDF, 17 pages)**](submission/Project_Hanyu_Zhang_FINCB9339.pdf) — methodology, results, robustness, portfolio context and reproduction appendix.
- [**Pitch book (PDF, 22 slides)**](submission/Project_Pitch_Hanyu_Zhang_FINCB9339.pdf) — the investor presentation.
- [Reproduction guide](submission/README_RUN.md) — how to rebuild every result and both documents.

## The strategy in brief

P2 sells 30-day constant-maturity VIX futures exposure (f30), buys a minimum-variance-hedged amount of 90-day exposure (f90) and hedges the remaining equity beta with SPY. It is sized to a 10% volatility target with a 25% front-leg cap and rebalanced weekly; decisions at the close earn the next session's return.

| Out-of-sample, 2019-01-02 to 2024-05-31, before costs | P2 | SPY |
|---|---|---|
| Annualized arithmetic return | 8.76% | 17.47% |
| Sharpe ratio | 1.46 | 0.86 |
| Maximum drawdown | −3.68% | −33.72% |
| Beta to SPY | −0.05 | 1.00 |

The report is explicit about the weaknesses: the 2017–2018 validation window lost money, 2020 supplied most of the out-of-sample return, and performance after 2021 was weak. Its robustness and portfolio-context sections cover parameter sensitivity, a 20% sleeve beside SPY and the market conditions in which the spread earns or bleeds.

## Research design

| Window | Dates | Use |
|---|---|---|
| Design | 2007–2016 | Build and calibrate rules |
| Validation | 2017–2018 | Check before selection |
| Out-of-sample | 2019-01-02 to 2024-05-31 | Run once with pre-specified tests |

The rules and tests were fixed in advance in [SPEC.md](SPEC.md). Analyses added after the out-of-sample run are labeled as descriptive.

## Repository layout

| Path | Contents |
|---|---|
| `src/strategy/` | Strategy engine, portfolios P0–P4, metrics, bootstrap and run scripts |
| `src/sample_replication.py` | Replication of the supplied benchmark strategy (S1) |
| `src/diagnostics/`, `src/robustness/` | Expiry, retrospective, sensitivity and portfolio-context analyses |
| `src/report/` | Builders that turn results into the report, pitch and submission package |
| `results/` | Archived outputs: S1, D1–D1c (design/validation), D2 (out-of-sample), D2x, D3–D5 (diagnostics) |
| `research/` | Research memos and independent review notes |
| `report/` | Report and pitch LaTeX sources (`template.tex`, `pitch/Investor_Presentation.tex`) |
| `submission/` | Final PDFs and the reproduction guide |
| `project.data.xlsx`, `project.pdf`, `reference/` | Course workbook, assignment and reference papers |

Python dependencies are listed in [requirements.txt](requirements.txt).

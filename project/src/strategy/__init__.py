"""D1 implementation of the frozen strategy portfolios P0, P1 and P2 (SPEC.md, frozen 2026-12-13).

Modules
-------
config   frozen parameters and evaluation windows
data     workbook loading, f-point baskets, DT2-DT4 flagging and reconstruction
engine   A1-A4 hedge/sizing/caps, T1-T4 gate, band and timing
metrics  E2-E4 statistics, comparisons, turnover and costs
checks   unit checks (look-ahead, caps, gate, band, P&L, held-out lock)

Entry script: ``run_d1.py`` in this directory.
"""

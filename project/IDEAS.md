# Strategy ideas (R1 brief)

Input for the researcher. These are candidate hypotheses, not approved rules. Rank them on rationale, information timing and tradability only. **No backtests of candidates before the coordinator approves a rule.**

## Constraints to respect

- Tradable: SPY, VIX futures F1–F9, standardized f30–f240 (trade via the `f*w_ret` columns). Not tradable: VIX, VVIX (signals only).
- **No options in the data**, so gamma/straddle trades are out. The implied-vs-realized premium must be expressed through VIX futures.
- Prefer the supplied workbook (2007 – May 2024). Add external data only if an approved rule needs it (see "Data" below).

## Candidates

### H1 — Term-structure carry with a regime gate (core idea)
Harvest the volatility risk premium: VIX futures in contango tend to roll down toward spot, so short front-end exposure earns carry. VIX mean reversion is already priced into the futures, so the edge is carry, not "fading spikes."
- Expression: short f30 (or F1/F2), hedged with SPY and/or long a longer tenor (see H2).
- Signal: curve slope / basis (e.g. f30 vs VIX, f60/f30), sized by its strength.
- Regime gate: cut or flip exposure when the curve inverts, VVIX is elevated/rising, or forecast realized vol jumps. Candidate forecaster: the SPY-only path-dependent volatility model in `reference/` (Guyon & Lekeufack).
- Expected failure: sudden spikes from calm regimes (Feb 2018, Mar 2020), where the gate lags.

### H2 — Calendar spread on the VIX futures curve
Short the front (f30), long a back tenor (f90/f120). Back tenors move less than the front, so the spread keeps much of H1's carry while hedging part of a spike.
- Key design question: hedge ratio. Equal notional is not neutral; consider beta- or volatility-weighted legs, estimated with only past data.
- Could be the main expression of H1 or a variant of it.
- Expected failure: whole-curve parallel shifts; long backwardated periods.

### H3 — Momentum / trend overlay
Outside high-vol regimes, trend should be informative. Use as a filter or tilt, not a standalone strategy: SPY time-series momentum, or momentum in the curve slope, to scale H1/H2 exposure.
- Expected failure: sharp reversals; whipsaw in choppy markets.

### H4 — VIX futures roll/expiry timing (event-driven)
The original idea was SPY index-rebalancing events, but index rebalances mostly move single stocks and we have no event calendar. The data do contain a real event calendar: VIX futures expiries (`F1x`–`F5x`). Test whether carry or roll dynamics cluster around expiry, as a timing refinement of H1/H2.
- Expected failure: effect too small relative to noise; it depends on how the standardized f-points interpolate across expiries.

## Data

- WRDS access is available but probably unnecessary. Only consider it if an approved rule requires it (e.g. OptionMetrics for a true gamma trade). Any added data needs documented source, timestamps, cleaning and tradability, and the strategy must still trade ≥2 supplied assets.

## Original notes (verbatim)

1. VIX turns out to be mean-reverting, hence a mean-reversion strategy might be profitable; however, often the case the spike in VIX means potential market clash. Therefore, a way to leverage this is to play with the gamma around these moments (high vol periods) so that we can reap the gain from the realised vol < implied vol; we could also explore how VVIX or time structure can leverage this effect to profit;

2. I currently have the access to the WRDS data, which could be usable to retreive relevant data if needed; but tell me how

3. Often the case, other than the high-vol environment, the momentum (ideally) should be quite obvious; also, the event-driven strategy should be quite appealing as well (especially for the SPY when there's re-balancing)

4. given the term structure, maybe a calendar spread is appropriate (bor maybe using the future long-short to gain a edge)
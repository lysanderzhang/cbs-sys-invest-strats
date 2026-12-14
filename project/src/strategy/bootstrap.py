"""H-c inference: Politis-Romano (1994) stationary block bootstrap with paired resampling.

SPEC "Held-out analysis plan" H-c: paired resampling of two daily return series on common dates, 95% percentile
confidence intervals for the Sharpe difference and the max-drawdown difference, mean block length 21 trading days,
10,000 resamples, fixed seed (coordinator default).

Index generation (one resample of length n, p = 1 / mean_block):
    I_0       ~ Uniform{0, ..., n-1}
    I_t       = I_{t-1} + 1 (mod n)     with probability 1 - p   (block continues, wraps around the end)
              ~ Uniform{0, ..., n-1}    with probability p       (a new block starts)
Block lengths are therefore geometric with mean 1/p. The same index matrix is applied to both series of a
comparison (paired), so the cross-sectional dependence on each date is kept.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

ANN = 252


@dataclass(frozen=True)
class BootConfig:
    mean_block: float = 21.0       # H-c: mean block length (trading days)
    n_resamples: int = 10_000      # H-c: number of resamples
    seed: int = 20261213           # H-c: fixed seed (recorded in config.json)
    ci: float = 0.95               # H-c: 95% percentile interval

    def as_dict(self) -> dict:
        return asdict(self)


def stationary_indices(n: int, mean_block: float, n_resamples: int, seed: int) -> np.ndarray:
    """(n_resamples, n) int32 matrix of stationary-bootstrap indices into a length-n series."""
    assert n >= 2 and mean_block >= 1
    rng = np.random.default_rng(seed)
    p = 1.0 / mean_block
    idx = np.empty((n_resamples, n), dtype=np.int32)
    idx[:, 0] = rng.integers(0, n, size=n_resamples)
    for t in range(1, n):                       # column by column: draw order fixed -> deterministic per seed
        new_block = rng.random(n_resamples) < p
        start = rng.integers(0, n, size=n_resamples)
        idx[:, t] = np.where(new_block, start, (idx[:, t - 1] + 1) % n)
    return idx


def sharpe_rows(X: np.ndarray) -> np.ndarray:
    """Annualized Sharpe (rf = 0) of each row; NaN where the row has zero dispersion."""
    mu = X.mean(axis=1)
    sd = X.std(axis=1, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(sd > 0, mu / sd * np.sqrt(ANN), np.nan)


def mdd_rows(X: np.ndarray) -> np.ndarray:
    """Maximum drawdown (negative number, NAV starting at 1 before the first return) of each row."""
    nav = np.cumprod(1.0 + X, axis=1)
    nav = np.concatenate([np.ones((X.shape[0], 1)), nav], axis=1)
    peak = np.maximum.accumulate(nav, axis=1)
    return (nav / peak - 1.0).min(axis=1)


def paired_ci(a: np.ndarray, b: np.ndarray, idx: np.ndarray, ci: float = 0.95) -> dict:
    """Paired stationary-bootstrap percentile CIs for Sharpe(a) - Sharpe(b) and MDD(a) - MDD(b).
    MDD is the (negative) max drawdown, so a positive MDD difference means a shallower drawdown for a."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    assert a.shape == b.shape and idx.shape[1] == len(a)
    ds = np.empty(len(idx))
    dm = np.empty(len(idx))
    for c0 in range(0, len(idx), 2000):         # chunks bound memory; results do not depend on chunking
        ix = idx[c0:c0 + 2000]
        A, B = a[ix], b[ix]                     # identical indices for both legs (paired)
        ds[c0:c0 + 2000] = sharpe_rows(A) - sharpe_rows(B)
        dm[c0:c0 + 2000] = mdd_rows(A) - mdd_rows(B)
    lo_q, hi_q = 100 * (1 - ci) / 2, 100 * (1 + ci) / 2
    pt_s = sharpe_rows(a[None, :])[0] - sharpe_rows(b[None, :])[0]
    pt_m = mdd_rows(a[None, :])[0] - mdd_rows(b[None, :])[0]
    ok = np.isfinite(ds)
    return {"sharpe_diff_point": pt_s,
            "sharpe_diff_ci_lo": float(np.percentile(ds[ok], lo_q)) if ok.any() else np.nan,
            "sharpe_diff_ci_hi": float(np.percentile(ds[ok], hi_q)) if ok.any() else np.nan,
            "sharpe_diff_boot_mean": float(ds[ok].mean()) if ok.any() else np.nan,
            "sharpe_diff_share_resamples_gt0": float(np.mean(ds[ok] > 0)) if ok.any() else np.nan,
            "sharpe_diff_n_undefined_resamples": int((~ok).sum()),
            "mdd_diff_point": pt_m,
            "mdd_diff_ci_lo": float(np.percentile(dm, lo_q)), "mdd_diff_ci_hi": float(np.percentile(dm, hi_q)),
            "mdd_diff_boot_mean": float(dm.mean()), "mdd_diff_share_resamples_gt0": float(np.mean(dm > 0))}


def block_lengths(idx_row: np.ndarray, n: int) -> np.ndarray:
    """Observed block lengths in one resample (a block continues while I_t = I_{t-1} + 1 mod n). The last block is
    censored at the resample end; a fresh draw that happens to equal I_{t-1} + 1 is indistinguishable (prob 1/n)."""
    cont = idx_row[1:] == (idx_row[:-1] + 1) % n
    starts = np.r_[0, np.where(~cont)[0] + 1, len(idx_row)]
    return np.diff(starts)


def self_tests(cfg: BootConfig) -> list:
    """Unit tests of the bootstrap (H-c). Returns (check, passed, detail) tuples."""
    out = []
    # 1. mean block length on simulation: n large relative to the block so censoring is negligible
    n, R = 5000, 200
    idx = stationary_indices(n, cfg.mean_block, R, seed=12345)
    lens = np.concatenate([block_lengths(r, n)[:-1] for r in idx])      # drop the censored last block
    m = float(lens.mean())
    se = float(lens.std(ddof=1) / np.sqrt(len(lens)))
    out.append(("bootstrap: mean block length on simulation ~= 21 (n 5000, 200 resamples, censored last block "
                "dropped; tolerance 3 standard errors + 1/n contamination)", abs(m - cfg.mean_block) < 3 * se + 0.2,
                f"mean {m:.4f}, se {se:.4f}, blocks {len(lens)}; geometric check: share of length-1 blocks "
                f"{np.mean(lens == 1):.4f} vs p = {1 / cfg.mean_block:.4f}"))
    # 2. wrap-around and index range
    wraps = int(np.sum((idx[:, :-1] == n - 1) & (idx[:, 1:] == 0)))
    out.append(("bootstrap: indices in [0, n) and blocks wrap around the end (n-1 -> 0 transitions occur)",
                bool(idx.min() >= 0 and idx.max() <= n - 1 and wraps > 0),
                f"min {idx.min()}, max {idx.max()}, n-1->0 transitions {wraps}"))
    # 3. paired: identical indices applied to both legs
    rng = np.random.default_rng(7)
    a = rng.normal(0.0004, 0.01, 300)
    b = 0.5 * a + rng.normal(0, 0.005, 300)
    ix = stationary_indices(300, cfg.mean_block, 500, seed=99)
    r_same = paired_ci(a, a, ix)
    by_hand = sharpe_rows(a[ix]) - sharpe_rows(b[ix])
    r_ab = paired_ci(a, b, ix)
    ok_hand = np.isclose(np.percentile(by_hand, 2.5), r_ab["sharpe_diff_ci_lo"], rtol=0, atol=1e-14)
    out.append(("bootstrap: paired resampling (same index matrix on both legs): a vs a gives zero differences in "
                "every resample; a vs b equals a by-hand recomputation with one shared index matrix",
                bool(r_same["sharpe_diff_ci_lo"] == r_same["sharpe_diff_ci_hi"] == 0.0
                     and r_same["mdd_diff_ci_lo"] == r_same["mdd_diff_ci_hi"] == 0.0 and ok_hand),
                f"a vs a CI sharpe [{r_same['sharpe_diff_ci_lo']}, {r_same['sharpe_diff_ci_hi']}], mdd "
                f"[{r_same['mdd_diff_ci_lo']}, {r_same['mdd_diff_ci_hi']}]; a vs b by-hand 2.5% match {ok_hand}"))
    # 4. deterministic with seed
    i1 = stationary_indices(400, cfg.mean_block, 300, seed=cfg.seed)
    i2 = stationary_indices(400, cfg.mean_block, 300, seed=cfg.seed)
    i3 = stationary_indices(400, cfg.mean_block, 300, seed=cfg.seed + 1)
    out.append(("bootstrap: deterministic with the fixed seed (same seed -> identical indices; other seed differs)",
                bool(np.array_equal(i1, i2) and not np.array_equal(i1, i3)), f"seed {cfg.seed}"))
    # 5. statistics helpers against metrics.stats conventions
    from .metrics import drawdown
    x = rng.normal(0.0003, 0.01, 250)
    mdd_ref = drawdown(x, np.arange(250).astype("datetime64[D]"), "start")[0]
    sh_ref = x.mean() * ANN / (x.std(ddof=1) * np.sqrt(ANN))
    out.append(("bootstrap: Sharpe and max-drawdown helpers equal metrics.stats definitions (rf 0, sqrt 252, NAV 1 "
                "before the first return)", bool(abs(mdd_rows(x[None])[0] - mdd_ref) < 1e-15
                                                 and abs(sharpe_rows(x[None])[0] - sh_ref) < 1e-12),
                f"mdd {mdd_rows(x[None])[0]:.12f} vs {mdd_ref:.12f}; sharpe {sharpe_rows(x[None])[0]:.12f} vs {sh_ref:.12f}"))
    return out

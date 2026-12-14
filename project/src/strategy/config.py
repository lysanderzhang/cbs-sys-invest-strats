"""Frozen parameters (SPEC.md "Approved strategy (frozen 2026-12-13)"). Do not change without a SPEC amendment."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]  # project/
INPUT = PROJECT / "project.data.xlsx"
SHEET = "project.data"
EXPECTED_SHA256 = "0dab75317bd5e8554a492f3171dd35bb98f1a6cf2c3cc428d7c2345a099f109e"
D1_OUT = PROJECT / "results" / "D1"
S1_RETURNS = PROJECT / "results" / "S1" / "sample_returns.csv"

ANN = 252
HELDOUT_START = "2019-01-01"


@dataclass(frozen=True)
class Config:
    beta_window: int = 126          # A1: trailing OLS window (trading days, ending at t)
    vol_window: int = 63            # A2: trailing window for sigma_t of the hedged unit
    vol_target: float = 0.10        # A2: k_t = vol_target / sigma_t
    cap_f30: float = 0.25           # A3: |w_f30| <= 0.25
    cap_gross: float = 2.0          # A3: sum |w| <= 2
    band: float = 0.10              # T3: resize only if |target_f30 - held_f30| > band * |held_f30|
    warmup_returns: int = 126       # A4: first weight once 126 return days are available
    costs_bp: tuple = (0.0, 5.0, 10.0)  # E4: cost per unit of turnover
    sample_turnover_ref: float = 66.8   # E4: S1 sample annual turnover
    tenors: dict = field(default_factory=lambda: {"f30": 30, "f60": 60, "f90": 90})
    f1_drop_tdte: int = 2           # R1 memo: F1 dropped from nodes when <= 2 trading days to expiry
    tol_zero: float = 0.0           # DT2: "exact zero" means == 0.0

    def as_dict(self) -> dict:
        d = asdict(self)
        d["costs_bp"] = list(self.costs_bp)
        return d


# E1 windows: return-row dates (the row t+1 on which a return is earned).
WINDOWS_D1 = {
    "design": ("2007-01-01", "2016-12-31"),
    "validation": ("2017-01-01", "2018-12-31"),
}
# Common-sample sub-window for comparisons with the S1 sample (S1 returns start 2008-01-04).
COMMON_S1 = ("design_common_S1", ("2008-01-04", "2016-12-31"))
WINDOWS_HELDOUT = {"heldout": ("2019-01-01", "2024-05-31")}

D1_DATA_END = "2018-12-31"   # inputs are truncated here before anything is computed in D1 mode
FULL_DATA_END = "2024-05-31"

PORTFOLIOS = ("P0", "P1", "P2")
LEGS = ("spy", "f30", "f90")


# ----------------------------------------------------------------------------------------------
# Amendment D1b (SPEC.md "Amendment D1b (2026-12-13, user decision)"). The D1 Config above is the
# frozen record of the original rule and is left unchanged; D1b uses this subclass.
D1B_OUT = PROJECT / "results" / "D1b"
TURNOVER_LABEL = "synthetic-leg turnover proxy (excludes basket rolls)"


@dataclass(frozen=True)
class ConfigD1b(Config):
    rebalance: str = "weekly"       # T3 (amended): refresh all legs at the last trading day of each calendar week
    band: float | None = None       # T3 (amended): f30-only no-trade band dropped (not used)
    expiry_skip_tdays: int = 3      # skip the refresh if that day is 1..3 trading days before an F1 expiry

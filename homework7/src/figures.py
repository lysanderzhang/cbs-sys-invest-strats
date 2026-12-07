"""Vector figures for the report."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from pandas.tseries.offsets import MonthEnd

from .model import PRIMARY, RISKY, ROOT, wealth_and_drawdown

COLORS = ("#a9512b", "#176582", "#3d724f")
OUT = ROOT / "results/figures"


def finish(fig, filename):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(pad=0.65)
    fig.savefig(OUT / f"{filename}.pdf", bbox_inches="tight",
                metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def date_axis(ax):
    ax.xaxis.set_major_locator(mdates.YearLocator(3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def render(vol, corr, matrix, performance, weights):
    plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "grid.alpha": 0.23, "legend.frameon": False})
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 4.4), sharex=True)
    for ax, label, (a, b) in zip(axes.flat, ("Equities", "Credit", "Real estate", "Economic stress"),
                                 zip(RISKY[::2], RISKY[1::2]), strict=True):
        for asset, color in zip((a, b), COLORS[:2], strict=True):
            ax.plot(vol.index, vol[asset], lw=1.25, color=color, label=asset)
        ax.set_title(label)
        ax.set_ylim(0, vol.loc[:, list(RISKY)].max().max() * 1.04)
        ax.grid(axis="y")
        ax.legend(loc="upper right")
        date_axis(ax)
    for ax in axes[:, 0]:
        ax.set_ylabel("Annualized volatility (%)")
    finish(fig, "rolling_volatility")

    fig, axes = plt.subplots(2, 1, figsize=(7.4, 4.1), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    for pair, color in zip(("VTI_TLT", "VTI_EFA", "HYG_LQD"), COLORS, strict=True):
        axes[0].plot(corr.index, corr[pair], lw=1.2, label=pair.replace("_", " / "), color=color)
    axes[0].plot(matrix.index, matrix.median_pair_correlation, "--", lw=0.95,
                 color="#505050", label="Median across 28 pairs")
    axes[0].axhline(0, color="#999999", lw=.6)
    axes[0].set(ylim=(-1.02, 1.09), ylabel="24-month correlation")
    axes[0].legend(ncol=2, loc="lower right")
    for lag, color in zip((1, 12), COLORS[:2], strict=True):
        axes[1].plot(matrix.index, 100 * matrix[f"relative_cov_change_{lag}m"], lw=1.0,
                     color=color, label=f"vs. {lag} month{'s' if lag > 1 else ''} earlier")
    axes[1].set_ylabel("Covariance matrix\nchange (%)")
    axes[1].legend(ncol=2)
    for ax in axes:
        ax.grid(axis="y")
    date_axis(axes[1])
    finish(fig, "rolling_covariance")

    wealth, drawdown = wealth_and_drawdown(performance.loc[:, list(PRIMARY)])
    fig, axes = plt.subplots(2, 1, figsize=(7.4, 4.9), sharex=True)
    initial_date = wealth.index[0] - MonthEnd()
    dates = [initial_date, *wealth.index]
    for strategy, color in zip(PRIMARY, COLORS, strict=True):
        axes[0].plot(dates, np.r_[1, wealth[strategy]], lw=1.25, color=color, label=strategy)
        axes[1].plot(dates, np.r_[0, 100 * drawdown[strategy]], lw=1.05, color=color)
    axes[0].set(yscale="log", ylabel="Growth of $1 (log scale)")
    axes[0].set_yticks([1, 1.5, 2, 3, 4], labels=["1", "1.5", "2", "3", "4"])
    axes[0].legend(ncol=3, loc="upper left")
    axes[1].set_ylabel("Month-end drawdown (%)")
    for ax in axes:
        ax.grid(axis="y")
    date_axis(axes[1])
    finish(fig, "wealth_drawdown")

    fig, axes = plt.subplots(3, 1, figsize=(7.4, 4.65), sharex=True)
    colors = ("#244967", "#638aaa", "#9c6132", "#c88c53", "#77526b",
              "#af85a4", "#ccab40", "#4b826a", "#b7b8bd")
    for ax, name in zip(axes, PRIMARY, strict=True):
        w = weights[name]
        values = (100 * w).to_numpy()
        dates = [w.index[0] - MonthEnd(), *w.index]
        ax.stackplot(dates, np.vstack([values[0], values]).T, colors=colors,
                     labels=w.columns, linewidth=0, step="pre")
        ax.set(ylim=(0, 100), yticks=(0, 50, 100), ylabel="Weight (%)", title=name)
        ax.margins(x=0.005)
    axes[0].legend(ncol=9, loc="lower left", bbox_to_anchor=(0, 1.22), columnspacing=.9,
                   handlelength=1.1)
    date_axis(axes[-1])
    finish(fig, "weights")

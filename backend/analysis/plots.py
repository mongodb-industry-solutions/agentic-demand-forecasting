"""Sanity-check plots: weekly sales around a store's event."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # file output only, no display needed
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

SURFACE = "#fcfcfb"
TEXT_PRIMARY = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
SERIES = "#2a78d6"
GRID = "#e6e5e0"
EXCLUDED = "#ecebe6"


def plot_store_event(weekly: pd.DataFrame, event: pd.Series, candidate: pd.Series, out_path: Path) -> Path:
    """Weekly sales for one store, with the event and before/after averages marked.

    `event` is a row from events.events_in_range; `candidate` a row from
    metrics.rank_candidates.
    """
    store = int(candidate["Store"])
    series = weekly.loc[weekly["Store"] == store].set_index("WeekStart")["Sales"]
    # Reindex to every week so gaps render as breaks instead of bridged lines
    series = series.reindex(pd.date_range(series.index.min(), series.index.max(), freq="7D"))

    fig, ax = plt.subplots(figsize=(10, 4), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)

    ax.axvspan(event["BeforeEnd"], event["AfterStart"], color=EXCLUDED, zorder=0)
    ax.axvline(event["CompetitionOpenDate"], color=TEXT_SECONDARY, linestyle="--", linewidth=1)
    ax.plot(series.index, series.values, color=SERIES, linewidth=2)

    for start, end, value, label in (
        (series.index.min(), event["BeforeEnd"], candidate["AvgSalesBefore"], "avg before"),
        (event["AfterStart"], series.index.max(), candidate["AvgSalesAfter"], "avg after"),
    ):
        ax.hlines(value, start, end, color=TEXT_SECONDARY, linewidth=1)
        ax.annotate(f"{label}: {value:,.0f}", (start, value), xytext=(4, 4),
                    textcoords="offset points", color=TEXT_SECONDARY, fontsize=8)

    ax.annotate("competitor opens", (event["CompetitionOpenDate"], 1), xycoords=("data", "axes fraction"),
                xytext=(4, -12), textcoords="offset points", color=TEXT_SECONDARY, fontsize=8)

    change = candidate["PercentChange"]
    ax.set_title(f"Store {store} — weekly sales ({change:+.1f}% after competitor opening)",
                 color=TEXT_PRIMARY, loc="left", fontsize=11)
    ax.set_ylabel("Weekly sales", color=TEXT_SECONDARY)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120, facecolor=SURFACE)
    plt.close(fig)
    return out_path

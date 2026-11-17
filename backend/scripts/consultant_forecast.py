"""Simulated-consultant forecast for the selected stores (MFG-751).

Monthly threshold-gated reviews with timing jitter; see analysis/consultant.py for the rules.
Defaults are documented there, not tuned: pass --threshold / --seed to explore, or run
scripts.consultant_sweep to see how sensitive the result is.

Usage (from backend/):
    uv run --group analysis python -m scripts.consultant_forecast [--stores 882 685]
        [--threshold PCT] [--metric mape|bias] [--seed N] [--jitter-days N] [--cadence-weeks N]
"""

import argparse
from pathlib import Path

import pandas as pd

from analysis.consultant import CADENCE_WEEKS, DEFAULT_SEED, JITTER_DAYS, METRICS, run_consultant
from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.events import competitor_open_dates, events_in_range
from analysis.metrics import weekly_sales
from analysis.results import write_results

DEFAULT_OUT_PATH = DEFAULT_DATA_DIR.parent / "outputs" / "simulated_consultant_results.json"
SELECTED_STORES = [882, 685]  # MFG-734, data/STORE_SELECTION.md


def load_inputs(data_dir: Path, stores: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (weekly sales for the stores, their event rows with comparison windows)."""
    train = load_train(data_dir)
    events = events_in_range(competitor_open_dates(load_stores(data_dir)), train["Date"].min(), train["Date"].max())
    missing = set(stores) - set(events["Store"])
    if missing:
        raise SystemExit(f"No in-range competitor opening for stores: {sorted(missing)}")
    return weekly_sales(train[train["Store"].isin(stores)]), events


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH, help="results JSON path")
    parser.add_argument("--stores", type=int, nargs="+", default=SELECTED_STORES)
    parser.add_argument("--threshold", type=float, default=None, help="deviation %% that triggers an adjustment "
                        "(default: 1.5x the store's pre-event MAPE)")
    parser.add_argument("--metric", choices=METRICS, default="mape")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="seed for review-timing jitter")
    parser.add_argument("--jitter-days", type=int, default=JITTER_DAYS)
    parser.add_argument("--cadence-weeks", type=int, default=CADENCE_WEEKS)
    args = parser.parse_args()

    weekly, events = load_inputs(args.data_dir, args.stores)
    results = [
        run_consultant(
            weekly[weekly["Store"] == store], events[events["Store"] == store].iloc[0],
            threshold=args.threshold, metric=args.metric, seed=args.seed,
            jitter_days=args.jitter_days, cadence_weeks=args.cadence_weeks,
        )
        for store in args.stores
    ]
    out_path = write_results("simulated_consultant", results, args.out)

    for r in results:
        m, n = r["model"], r["normal_weeks"]
        print(f"Store {r['store']}: event {r['event_date']}, eval {r['eval_weeks']} wks, "
              f"threshold {m['threshold_pct']:.1f}% ({m['threshold_source']}, {m['metric']}), "
              f"{m['adjustments']} adjustments in {m['reviews']} reviews")
        print(f"  RMSE {r['rmse']:,.0f}, MAPE {r['mape']:.1f}% | "
              f"normal weeks ({n['open_days']} open days, {n['weeks']} wks): RMSE {n['rmse']:,.0f}, MAPE {n['mape']:.1f}%")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

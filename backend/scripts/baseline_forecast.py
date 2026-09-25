"""Blind baseline forecast for the selected stores (see data/STORE_SELECTION.md).

Trains on pre-event weeks only and scores the forecast on post-event weeks.

Usage (from backend/):
    uv run --group analysis python -m scripts.baseline_forecast [--stores 882 685] [--model ses]
"""

import argparse
from pathlib import Path

from analysis.baseline import run_baseline
from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.events import competitor_open_dates, events_in_range
from analysis.metrics import weekly_sales
from analysis.results import write_results

DEFAULT_OUT_PATH = DEFAULT_DATA_DIR.parent / "outputs" / "baseline_results.json"
SELECTED_STORES = [882, 685]  # MFG-734, data/STORE_SELECTION.md


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="folder with train.csv and store.csv")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH, help="results JSON path")
    parser.add_argument("--stores", type=int, nargs="+", default=SELECTED_STORES, help="store IDs")
    parser.add_argument("--model", choices=["ses", "ma"], default="ses",
                        help="ses = simple exponential smoothing, ma = 8-week moving average")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    train = load_train(args.data_dir)
    stores = load_stores(args.data_dir)
    events = events_in_range(competitor_open_dates(stores), train["Date"].min(), train["Date"].max())

    missing = set(args.stores) - set(events["Store"])
    if missing:
        raise SystemExit(f"No in-range competitor opening for stores: {sorted(missing)}")

    weekly = weekly_sales(train[train["Store"].isin(args.stores)])
    results = [
        run_baseline(weekly, events[events["Store"] == store].iloc[0], model=args.model)
        for store in args.stores
    ]
    out_path = write_results("baseline", results, args.out)

    for r in results:
        print(f"Store {r['store']}: event {r['event_date']}, train {r['train_weeks']} wks, "
              f"eval {r['eval_weeks']} wks, model {r['model']}, RMSE {r['rmse']:,.0f}, MAPE {r['mape']:.1f}%")
        n = r["normal_weeks"]
        print(f"  normal weeks only ({n['open_days']} open days, {n['weeks']} wks): "
              f"RMSE {n['rmse']:,.0f}, MAPE {n['mape']:.1f}%")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

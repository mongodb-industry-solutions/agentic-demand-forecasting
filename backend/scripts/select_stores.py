"""Rank Rossmann stores by sales change around a competitor opening.

Usage (from backend/):
    uv run --group analysis python -m scripts.select_stores [--top 5] [--min-weeks 8]
"""

import argparse
from pathlib import Path

from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.events import competitor_open_dates, events_in_range
from analysis.metrics import before_after, rank_candidates, stores_with_gaps, weekly_sales
from analysis.plots import plot_store_event

DEFAULT_OUT_DIR = DEFAULT_DATA_DIR.parent / "outputs"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="folder with train.csv and store.csv")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="where to write the table and plots")
    parser.add_argument("--min-weeks", type=int, default=8, help="minimum complete weeks on each side of the event")
    parser.add_argument("--top", type=int, default=5, help="number of top candidates to plot (0 to skip)")
    parser.add_argument("--include-open-month", action="store_true",
                        help="count the opening month as 'after' instead of excluding it")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    train = load_train(args.data_dir)
    stores = load_stores(args.data_dir)
    data_start, data_end = train["Date"].min(), train["Date"].max()

    events = events_in_range(
        competitor_open_dates(stores), data_start, data_end,
        exclude_open_month=not args.include_open_month,
    )
    weekly = weekly_sales(train)
    summary = before_after(weekly, events, stores_with_gaps(train))
    ranked = rank_candidates(summary, min_weeks=args.min_weeks)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    table_path = args.out_dir / "candidates.csv"
    ranked.to_csv(table_path, index=False)

    events_by_store = events.set_index("Store")
    for _, candidate in ranked.head(args.top).iterrows():
        event = events_by_store.loc[candidate["Store"]]
        plot_store_event(weekly, event, candidate, args.out_dir / f"store_{int(candidate['Store'])}.png")

    print(f"Data range: {data_start.date()} to {data_end.date()}")
    print(f"Competitor openings inside range: {len(events)}")
    print(f"Candidates with >= {args.min_weeks} weeks each side: {len(ranked)}")
    print(f"Wrote {table_path}" + (f" and {min(args.top, len(ranked))} plots" if args.top else ""))
    print()
    print(ranked.head(15).to_string(index=False))


if __name__ == "__main__":
    main()

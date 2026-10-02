"""Run the agentic forecasting graph for the selected stores.

Usage (from backend/):
    uv run --group analysis --group agentic python -m scripts.agentic_forecast [--stores 882 685]
"""

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

from agentic.graph import build_checkpointer, build_graph
from agentic.state import ForecastState
from agentic.tools import forecast_post_event, make_event_tool
from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.metrics import weekly_sales
from analysis.results import write_results
from db.mdb import MongoDBConnector

DEFAULT_OUT_PATH = DEFAULT_DATA_DIR.parent / "outputs" / "agentic_results.json"
SELECTED_STORES = [882, 685]  # MFG-734, data/STORE_SELECTION.md


def require_env(*names: str) -> None:
    """Fail early by name; never print values. MongoClient(None) would silently use localhost."""
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        raise SystemExit(f"Missing required environment variables: {', '.join(missing)} (set them in backend/.env)")


def initial_state(weekly, store: int) -> ForecastState:
    rows = weekly[weekly["Store"] == store]
    return {
        "store_id": store,
        "sales_data": [
            {"week_start": r.WeekStart.date().isoformat(), "sales": float(r.Sales), "open_days": int(r.OpenDays)}
            for r in rows.itertuples()
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stores", type=int, nargs="+", default=SELECTED_STORES)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH, help="results JSON path")
    args = parser.parse_args()

    require_env("MONGODB_URI", "DATABASE_NAME")
    train = load_train(args.data_dir)
    weekly = weekly_sales(train)
    event_tool = make_event_tool(load_stores(args.data_dir), train["Date"].min(), train["Date"].max())
    graph = build_graph(build_checkpointer(MongoDBConnector()), event_tool, forecast_post_event)

    # One thread per store per run, so state from an earlier run can never leak into this one
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    threads = {store: {"configurable": {"thread_id": f"store-{store}-{run_id}"}} for store in args.stores}

    results = []
    for store, config in threads.items():
        graph.invoke(initial_state(weekly, store), config)
        snapshot = graph.get_state(config)
        v = snapshot.values
        print(f"Store {store}: {len(v['sales_data'])} weeks, event_flag {v['event_flag']}, event_date {v['event_date']}, "
              f"checkpoint {snapshot.config['configurable']['checkpoint_id']}")
        f = v.get("forecast")
        if f:
            results.append(f)
            n = f["normal_weeks"]
            print(f"  forecast ran: eval {f['eval_weeks']} wks, RMSE {f['rmse']:,.0f}, MAPE {f['mape']:.1f}% | "
                  f"normal weeks ({n['open_days']} open days, {n['weeks']} wks): RMSE {n['rmse']:,.0f}, MAPE {n['mape']:.1f}%")
        else:
            print("  no event: graph ended without forecasting")

    out_path = write_results("agentic", results, args.out)
    print(f"Wrote {out_path} ({len(results)} of {len(args.stores)} stores forecast)")

    # Persistence check: read each thread back through a brand-new client and saver
    reader = build_graph(build_checkpointer(MongoDBConnector()), event_tool, forecast_post_event)
    for store, config in threads.items():
        stored = reader.get_state(config).values.get("forecast")
        expected = next((r for r in results if r["store"] == store), None)
        ok = (stored or {}).get("rmse") == (expected or {}).get("rmse")
        n_ckpt = sum(1 for _ in reader.get_state_history(config))
        print(f"  Mongo check store {store} ({config['configurable']['thread_id']}): {n_ckpt} checkpoints, "
              f"state {'matches' if ok else 'DIFFERS'}")


if __name__ == "__main__":
    main()

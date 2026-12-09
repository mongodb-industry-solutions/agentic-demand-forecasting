"""Load the demo's data into MongoDB Atlas so the deployed API can read it (run locally, never on the server).

Reads what the pipelines already wrote under data/outputs/ plus the Kaggle CSVs in data/raw/, and upserts:
  weekly_sales      weekly aggregates (not the daily CSV rows) for the stores that have results
  stores            store.csv metadata for those stores
  forecast_results  baseline and agentic results, one doc per pipeline and store
  consultant_sweep  the sweep curve, one doc per store and metric
Idempotent: rerunning replaces the same docs. Prints the database name and counts only, never the URI
or stored values. Use --dry-run to see the counts without writing.

Usage (from backend/):
    uv run --group analysis python -m scripts.load_to_atlas [--dry-run]
Needs MONGODB_URI and DATABASE_NAME in backend/.env (a user that can write to that database).
"""

import argparse
import json
import os
from pathlib import Path

import pandas as pd
from pymongo import ReplaceOne

from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.metrics import weekly_sales
from db import collection_names as names
from db.mdb import MongoDBConnector

OUT_DIR = DEFAULT_DATA_DIR.parent / "outputs"


def read_entries(name: str) -> list[dict]:
    path = OUT_DIR / name
    if not path.exists():
        raise SystemExit(f"{path} not found; run the pipeline scripts first (see README).")
    return json.loads(path.read_text())["stores"]


def store_doc(row: pd.Series) -> dict:
    """One store.csv row as a document: native types, and fields that are missing in the CSV left out."""
    fields = json.loads(row.dropna().to_json())
    return {"_id": str(fields["Store"]), "store": fields.pop("Store"), **fields}


def build_documents(data_dir: Path) -> dict[str, list[dict]]:
    """Every collection's documents, each with a stable _id so reruns replace instead of duplicate."""
    baseline, agentic = read_entries("baseline_results.json"), read_entries("agentic_results.json")
    stores = sorted({e["store"] for e in baseline} | {e["store"] for e in agentic})

    weekly = weekly_sales(load_train(data_dir))
    weekly = weekly[weekly["Store"].isin(stores)].sort_values(["Store", "WeekStart"])
    store_rows = load_stores(data_dir)
    store_rows = store_rows[store_rows["Store"].isin(stores)]

    results = [("baseline", e) for e in baseline] + [("agentic", e) for e in agentic]
    return {
        names.WEEKLY_SALES: [
            {
                "_id": f"{r.Store}:{r.WeekStart.date().isoformat()}",
                "store": int(r.Store),
                "week_start": r.WeekStart.to_pydatetime(),
                "sales": float(r.Sales),
                "open_days": int(r.OpenDays),
                "promo_days": int(r.PromoDays),
                "state_holiday_days": int(r.StateHolidayDays),
                "school_holiday_days": int(r.SchoolHolidayDays),
            }
            for r in weekly.itertuples()
        ],
        names.STORES: [store_doc(row) for _, row in store_rows.iterrows()],
        names.FORECAST_RESULTS: [{"_id": f"{p}:{e['store']}", "pipeline": p, **e} for p, e in results],
        names.CONSULTANT_SWEEP: [
            {"_id": f"{e['store']}:{e['metric']}", **e} for e in read_entries("consultant_sweep.json")
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--dry-run", action="store_true", help="count documents without writing")
    args = parser.parse_args()

    documents = build_documents(args.data_dir)
    if args.dry_run:
        for collection, docs in documents.items():
            print(f"[dry run] {collection}: {len(docs)} documents")
        return

    if not (os.getenv("MONGODB_URI") and os.getenv("DATABASE_NAME")):  # db.mdb already loaded backend/.env
        raise SystemExit("MONGODB_URI and DATABASE_NAME must be set (backend/.env).")
    connector = MongoDBConnector()
    print(f"Writing to database '{connector.database_name}'")
    for collection, docs in documents.items():
        result = connector.get_collection(collection).bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs])
        print(f"{collection}: {len(docs)} documents ({result.upserted_count} new, {result.modified_count} changed)")


if __name__ == "__main__":
    main()

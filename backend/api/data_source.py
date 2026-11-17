"""Where the API reads its data from: local files (default) or MongoDB Atlas.

DATA_SOURCE=files  data/outputs/*.json and data/raw/train.csv, written by the scripts (local development).
DATA_SOURCE=mongo  the collections filled by scripts.load_to_atlas (deployed). Read-only: the API never
                   writes, and nothing is computed from the raw Kaggle data on the server.

Both sources return the same shapes, so the routers and analysis code do not know which one is in use.
"""

import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

from db import collection_names as collections

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "outputs"
SOURCES = ("files", "mongo")


def _source() -> str:
    source = os.getenv("DATA_SOURCE", "files")
    if source not in SOURCES:
        raise HTTPException(500, f"DATA_SOURCE must be one of {SOURCES}.")
    return source


@lru_cache(maxsize=1)
def _database():
    from pymongo.errors import PyMongoError

    from db.mdb import MongoDBConnector

    # MongoClient(None) would silently target localhost, so fail loudly instead.
    if not (os.getenv("MONGODB_URI") and os.getenv("DATABASE_NAME")):
        raise HTTPException(503, "DATA_SOURCE=mongo needs MONGODB_URI and DATABASE_NAME.")
    try:
        return MongoDBConnector().db
    except PyMongoError:
        raise HTTPException(503, "Could not connect to MongoDB.")


def _find(collection: str, query: dict | None = None) -> list[dict]:
    from pymongo.errors import PyMongoError

    try:
        return list(_database()[collection].find(query or {}, {"_id": 0}))
    except PyMongoError:
        raise HTTPException(503, f"Could not read '{collection}' from MongoDB.")


def read_results(pipeline: str) -> dict[int, dict]:
    """Per-store results of one pipeline ("baseline" or "agentic"), keyed by store id."""
    if _source() == "mongo":
        docs = _find(collections.FORECAST_RESULTS, {"pipeline": pipeline})
        if not docs:
            raise HTTPException(503, f"{pipeline} results not found in MongoDB; run scripts.load_to_atlas first.")
        return {d["store"]: {k: v for k, v in d.items() if k != "pipeline"} for d in docs}
    path = OUT_DIR / f"{pipeline}_results.json"
    if not path.exists():
        raise HTTPException(503, f"{pipeline} results not found; run scripts.{pipeline}_forecast first.")
    return {s["store"]: s for s in json.loads(path.read_text())["stores"]}


@lru_cache(maxsize=1)
def weekly_actuals():
    """Weekly actuals (Store, WeekStart, Sales, OpenDays); loaded once per process."""
    try:
        import pandas as pd
    except ImportError:
        raise HTTPException(503, "Weekly actuals need the analysis dependency group (pandas).")
    if _source() == "mongo":
        docs = _find(collections.WEEKLY_SALES)
        if not docs:
            raise HTTPException(503, "Weekly sales not found in MongoDB; run scripts.load_to_atlas first.")
        return pd.DataFrame(
            {
                "Store": [d["store"] for d in docs],
                "WeekStart": pd.to_datetime([d["week_start"] for d in docs]),
                "Sales": [d["sales"] for d in docs],
                "OpenDays": [d["open_days"] for d in docs],
            }
        )
    from analysis.data_loader import load_train
    from analysis.metrics import weekly_sales

    return weekly_sales(load_train())


def read_sweep(store_id: int, metric: str) -> dict | None:
    """Precomputed RMSE-vs-threshold curve for one store and metric, or None if there is none."""
    if _source() == "mongo":
        docs = _find(collections.CONSULTANT_SWEEP, {"store": store_id, "metric": metric})
        return docs[0] if docs else None
    path = OUT_DIR / "consultant_sweep.json"
    if not path.exists():
        raise HTTPException(503, "Sweep results not found; run scripts.consultant_sweep first.")
    return next((s for s in json.loads(path.read_text())["stores"] if s["store"] == store_id and s["metric"] == metric), None)

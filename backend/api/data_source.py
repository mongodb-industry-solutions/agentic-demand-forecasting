"""Where the API reads its data from: local files (default) or MongoDB Atlas.

DATA_SOURCE=files  data/outputs/*.json, data/raw/train.csv and data/synthetic/*.json, written by the scripts or
                   checked in (local development).
DATA_SOURCE=mongo  the collections filled by scripts.load_to_atlas and scripts.load_context (deployed). Nothing
                   is computed from the raw Kaggle data on the server. The API only reads this data; its one
                   write is saving AI Agent suggestion runs (agentic/advisor.py checkpoints), which is skipped
                   with a warning if the database user can't write.

Both sources return the same shapes, so the routers and analysis code do not know which one is in use.
"""

import json
import logging
import operator
import os
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

from db import collection_names as collections

logger = logging.getLogger(__name__)

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "outputs"
SYNTHETIC_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic"
SOURCES = ("files", "mongo")
MAX_NEWS_ITEMS = 10
RANGE_OPERATORS = {"$gte": operator.ge, "$lt": operator.lt}
# weekly_sales fields the AI agent's promotion and holiday tools read, when the loaded documents have them
CALENDAR_FIELDS = {"PromoDays": "promo_days", "StateHolidayDays": "state_holiday_days", "SchoolHolidayDays": "school_holiday_days"}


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


def _find(collection: str, query: dict | None = None, sort: list | None = None, limit: int = 0) -> list[dict]:
    from pymongo.errors import PyMongoError

    try:
        cursor = _database()[collection].find(query or {}, {"_id": 0})
        if sort:
            cursor = cursor.sort(sort)
        return list(cursor.limit(limit))  # limit 0 means no limit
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
    """Weekly actuals (Store, WeekStart, Sales, OpenDays, plus promotion and holiday days when available); loaded
    once per process."""
    try:
        import pandas as pd
    except ImportError:
        raise HTTPException(503, "Weekly actuals need the analysis dependency group (pandas).")
    if _source() == "mongo":
        docs = _find(collections.WEEKLY_SALES)
        if not docs:
            raise HTTPException(503, "Weekly sales not found in MongoDB; run scripts.load_to_atlas first.")
        columns = {
            "Store": [d["store"] for d in docs],
            "WeekStart": pd.to_datetime([d["week_start"] for d in docs]),
            "Sales": [d["sales"] for d in docs],
            "OpenDays": [d["open_days"] for d in docs],
        }
        # Documents loaded before these fields existed lack them; the agent's tools then say they're unavailable
        for column, field in CALENDAR_FIELDS.items():
            if all(field in d for d in docs):
                columns[column] = [d[field] for d in docs]
        return pd.DataFrame(columns)
    from analysis.data_loader import load_train
    from analysis.metrics import weekly_sales

    return weekly_sales(load_train())


def mongo_database():
    """The MongoDB database when DATA_SOURCE=mongo (used to save the AI agent's runs); None otherwise."""
    return _database() if _source() == "mongo" else None


def read_sweep(store_id: int, metric: str) -> dict | None:
    """Precomputed RMSE-vs-threshold curve for one store and metric, or None if there is none."""
    if _source() == "mongo":
        docs = _find(collections.CONSULTANT_SWEEP, {"store": store_id, "metric": metric})
        return docs[0] if docs else None
    path = OUT_DIR / "consultant_sweep.json"
    if not path.exists():
        raise HTTPException(503, "Sweep results not found; run scripts.consultant_sweep first.")
    return next((s for s in json.loads(path.read_text())["stores"] if s["store"] == store_id and s["metric"] == metric), None)


def news_filter(store_id: int, before: datetime, days_back: int, category: str | None = None) -> dict:
    """News published in the `days_back` days before `before` (exclusive). Both sources run this exact filter."""
    query = {"store_id": store_id, "published_at": {"$gte": before - timedelta(days=days_back), "$lt": before}}
    if category is not None:
        query["category"] = category
    return query


def weather_filter(store_id: int, before: datetime, weeks_back: int) -> dict:
    """The `weeks_back` weeks of weather that start before `before` (exclusive)."""
    return {"store_id": store_id, "week_start": {"$gte": before - timedelta(weeks=weeks_back), "$lt": before}}


def read_news(
    store_id: int, before: datetime, days_back: int, category: str | None = None, limit: int = MAX_NEWS_ITEMS
) -> list[dict]:
    """Synthetic news for one store published before `before`, newest first (scripts.load_context loads it)."""
    return _read_context(collections.NEWS, "published_at", news_filter(store_id, before, days_back, category), limit)


def read_weather(store_id: int, before: datetime, weeks_back: int) -> list[dict]:
    """Synthetic weekly weather for one store, for weeks starting before `before`, newest first."""
    return _read_context(collections.WEATHER, "week_start", weather_filter(store_id, before, weeks_back), 0)


def read_procedures() -> list[dict]:
    """Enabled advisor procedure documents from MongoDB (with checked-in JSON fallback if not seeded yet)."""
    if _source() == "mongo":
        docs = _find(collections.PROCEDURES, {"enabled": True}, sort=[("procedure_id", 1)])
        if docs:
            return docs
        logger.warning("No enabled procedures in MongoDB '%s'; falling back to local procedures.json.", collections.PROCEDURES)
    return [dict(doc) for doc in _procedures_file() if doc.get("enabled", True)]


@lru_cache(maxsize=1)
def _procedures_file() -> tuple[dict, ...]:
    path = SYNTHETIC_DIR / "procedures.json"
    if not path.exists():
        return ()
    return tuple(json.loads(path.read_text()))


def _read_context(collection: str, date_field: str, query: dict, limit: int) -> list[dict]:
    if _source() == "mongo":
        return _find(collection, query, sort=[(date_field, -1)], limit=limit)
    docs = sorted(
        (dict(doc) for doc in _synthetic_file(collection, date_field) if _matches(doc, query)),
        key=lambda doc: doc[date_field],
        reverse=True,
    )
    return docs[:limit] if limit else docs


@lru_cache(maxsize=None)
def _synthetic_file(collection: str, date_field: str) -> tuple[dict, ...]:
    """The checked-in JSON behind a context collection, with dates parsed as MongoDB returns them."""
    path = SYNTHETIC_DIR / f"{collection}.json"
    if not path.exists():
        raise HTTPException(503, f"{path.name} not found in data/synthetic.")
    return tuple({**doc, date_field: datetime.fromisoformat(doc[date_field])} for doc in json.loads(path.read_text()))


def _matches(doc: dict, query: dict) -> bool:
    """Apply a filter the way MongoDB would; only equality, $gte and $lt are needed."""
    for field, condition in query.items():
        value = doc.get(field)
        if isinstance(condition, dict):
            if value is None or not all(RANGE_OPERATORS[op](value, bound) for op, bound in condition.items()):
                return False
        elif value != condition:
            return False
    return True

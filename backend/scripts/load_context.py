"""Load the synthetic news and weather into MongoDB so the agents can query them (run locally, never on the server).

Reads data/synthetic/news.json and data/synthetic/weather.json, checks every document against each store's replay
window (built from the Kaggle CSVs in data/raw/), then replaces the contents of the `news` and `weather` collections
and creates their indexes. The files carry no _id; MongoDB assigns one, and rerunning replaces everything.
Prints the database name and counts only, never the URI or stored values. Use --dry-run to validate without writing.

Usage (from backend/):
    uv run --group analysis python -m scripts.load_context [--dry-run]
Needs MONGODB_URI and DATABASE_NAME in backend/.env (a user that can write to that database).
"""

import argparse
import json
import os
import re
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from pymongo import ReplaceOne

from analysis.data_loader import DEFAULT_DATA_DIR, load_stores, load_train
from analysis.events import competitor_open_dates, with_windows
from analysis.metrics import weekly_sales
from analysis.replay import POST_WEEKS, PRE_WEEKS, build_window
from db import collection_names as names
from db.mdb import MongoDBConnector

SYNTHETIC_DIR = DEFAULT_DATA_DIR.parent / "synthetic"
NEWS_CATEGORIES = {"competitor", "local_event", "local_business", "roadworks", "chain", "store_ops"}
WEATHER_CONDITIONS = {"typical", "heatwave", "cold_snap", "storm", "heavy_rain"}
ADVISOR_TOOLS = {
    "get_rules_agent_assessment",
    "get_sales_history",
    "get_promotions",
    "get_holidays",
    "get_news",
    "get_weather",
    "compare_alphas",
}
# News leaves the conclusions to the agent: no performance figures or talk of sales
FORBIDDEN_NEWS_TEXT = re.compile(r"%|\bpercent\b|\bsales\b|\brevenue\b|\bturnover\b|\bfootfall\b", re.IGNORECASE)
# Before the opening week, no item may give the competitor away
COMPETITOR_WORDS = re.compile(r"\b(drugstores?|competitors?|rivals?|chemists?|pharmac(y|ies))\b", re.IGNORECASE)
INDEXES = {
    names.NEWS: [("store_id", 1), ("published_at", -1)],
    names.WEATHER: [("store_id", 1), ("week_start", -1)],
    names.PROCEDURES: [("procedure_id", 1)],
}
UPSERT_KEYS = {
    names.NEWS: ("store_id", "published_at", "category", "headline"),
    names.WEATHER: ("store_id", "week_start"),
    names.PROCEDURES: ("procedure_id",),
}


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_text(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _is_date(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


NEWS_FIELDS = {
    "store_id": _is_int,
    "published_at": _is_date,
    "category": lambda v: isinstance(v, str) and v in NEWS_CATEGORIES,
    "headline": _is_text,
    "summary": _is_text,
    "synthetic": lambda v: v is True,
}
NEWS_OPTIONAL_FIELDS = {"distance_m": _is_int}
WEATHER_FIELDS = {
    "store_id": _is_int,
    "week_start": _is_date,
    "avg_temp_c": lambda v: _is_number(v) and -30 <= v <= 45,
    "rain_days": lambda v: _is_int(v) and 0 <= v <= 7,
    "condition": lambda v: isinstance(v, str) and v in WEATHER_CONDITIONS,
    "synthetic": lambda v: v is True,
}
PROCEDURE_FIELDS = {
    "procedure_id": _is_text,
    "name": _is_text,
    "description": _is_text,
    "when_to_use": _is_text,
    "tools": lambda v: isinstance(v, list) and len(v) > 0 and all(isinstance(t, str) and t in ADVISOR_TOOLS for t in v),
    "instructions": _is_text,
    "enabled": lambda v: isinstance(v, bool),
}


@dataclass(frozen=True)
class Window:
    """One store's demo weeks, as the live demo replays them."""

    weeks: list[date]  # Monday of each demo week, in order
    event_week: int  # 0-based index of the first week of the competitor-opening month
    opening: date  # first of the opening month (store.csv only records month and year)
    distance_m: int  # competitor distance from store.csv

    def week_of(self, day: date) -> int | None:
        """0-based demo week containing `day`, or None when it falls outside the demo."""
        index = bisect_right(self.weeks, day) - 1
        if index < 0 or day >= self.weeks[index] + timedelta(days=7):
            return None
        return index


def store_windows(data_dir: Path, store_ids: set[int]) -> dict[int, Window]:
    """Each store's replay window, built the same way as the live demo's."""
    stores = load_stores(data_dir)
    weekly = weekly_sales(load_train(data_dir))
    events = with_windows(competitor_open_dates(stores))
    distances = stores.set_index("Store")["CompetitionDistance"]
    windows = {}
    for store in sorted(store_ids):
        matches = events[events["Store"] == store]
        if matches.empty:
            raise SystemExit(f"Store {store} has no competitor opening in store.csv, so it has no demo window.")
        event = matches.iloc[0]
        window = build_window(weekly.loc[weekly["Store"] == store, ["WeekStart", "Sales", "OpenDays"]], event,
                              PRE_WEEKS, POST_WEEKS)
        windows[store] = Window(
            weeks=[d.date() for d in window["window"]["WeekStart"]],
            event_week=int(window["event_week"]),
            opening=event["CompetitionOpenDate"].date(),
            distance_m=int(distances[store]),
        )
    return windows


def _field_errors(doc, required: dict, optional: dict, where: str) -> list[str]:
    if not isinstance(doc, dict):
        return [f"{where}: must be an object"]
    errors = []
    if "_id" in doc:
        errors.append(f"{where}: remove _id; MongoDB assigns it")
    missing = sorted(set(required) - set(doc))
    unknown = sorted(set(doc) - set(required) - set(optional) - {"_id"})
    if missing:
        errors.append(f"{where}: missing {', '.join(missing)}")
    if unknown:
        errors.append(f"{where}: unknown field(s) {', '.join(unknown)}")
    checks = {**required, **optional}
    errors += [f"{where}: invalid {name} {doc[name]!r}" for name in sorted(doc) if name in checks and not checks[name](doc[name])]
    return errors


def validate_news(docs: list, windows: dict[int, Window]) -> list[str]:
    """Problems with the news items; an empty list means they can be loaded."""
    errors, competitor_items = [], defaultdict(int)
    for i, doc in enumerate(docs):
        where = f"news[{i}]"
        problems = _field_errors(doc, NEWS_FIELDS, NEWS_OPTIONAL_FIELDS, where)
        if problems:
            errors += problems
            continue
        store, published = doc["store_id"], date.fromisoformat(doc["published_at"])
        window = windows.get(store)
        if window is None:
            errors.append(f"{where}: store {store} has no demo window")
            continue
        week = window.week_of(published)
        if week is None:
            errors.append(f"{where}: {published} is outside store {store}'s demo weeks")
            continue
        text = f"{doc['headline']} {doc['summary']}"
        if FORBIDDEN_NEWS_TEXT.search(text):
            errors.append(f"{where}: mentions sales or percentages; leave the conclusions to the agent")
        if doc["category"] == "competitor":
            competitor_items[store] += 1
            # The rules agent's alarm reads this item, so it must land in the opening week to keep today's alarm week
            if week != window.event_week:
                errors.append(f"{where}: competitor item must be dated in demo week {window.event_week + 1}, "
                              f"not week {week + 1}")
            if (published.year, published.month) != (window.opening.year, window.opening.month):
                errors.append(f"{where}: competitor item must be dated in the opening month, {window.opening:%Y-%m}")
            if doc.get("distance_m") != window.distance_m:
                errors.append(f"{where}: distance_m must match store.csv ({window.distance_m} m)")
        else:
            if "distance_m" in doc:
                errors.append(f"{where}: only competitor items have distance_m")
            if week < window.event_week and COMPETITOR_WORDS.search(text):
                errors.append(f"{where}: gives the competitor away before the opening week")
    for store in windows:
        if competitor_items[store] != 1:
            errors.append(f"news: store {store} needs exactly one competitor item, found {competitor_items[store]}")
    return errors


def validate_weather(docs: list, windows: dict[int, Window]) -> list[str]:
    """Problems with the weather weeks; every demo week of every store needs exactly one."""
    errors, seen = [], defaultdict(set)
    for i, doc in enumerate(docs):
        where = f"weather[{i}]"
        problems = _field_errors(doc, WEATHER_FIELDS, {}, where)
        if problems:
            errors += problems
            continue
        store, week_start = doc["store_id"], date.fromisoformat(doc["week_start"])
        window = windows.get(store)
        if window is None:
            errors.append(f"{where}: store {store} has no demo window")
        elif week_start not in window.weeks:
            errors.append(f"{where}: {week_start} is not the start of one of store {store}'s demo weeks")
        elif week_start in seen[store]:
            errors.append(f"{where}: store {store} already has weather for {week_start}")
        seen[store].add(week_start)
    for store, window in windows.items():
        missing = len(set(window.weeks) - seen[store])
        if missing:
            errors.append(f"weather: store {store} is missing {missing} of its {len(window.weeks)} demo weeks")
    return errors


def validate_procedures(docs: list) -> list[str]:
    """Problems with advisor procedure definitions; at least one enabled procedure is required."""
    errors, seen_ids = [], set()
    enabled_count = 0
    for i, doc in enumerate(docs):
        where = f"procedures[{i}]"
        problems = _field_errors(doc, PROCEDURE_FIELDS, {}, where)
        if problems:
            errors += problems
            continue
        procedure_id = doc["procedure_id"]
        if procedure_id in seen_ids:
            errors.append(f"{where}: duplicate procedure_id {procedure_id!r}")
        seen_ids.add(procedure_id)
        if len(set(doc["tools"])) != len(doc["tools"]):
            errors.append(f"{where}: tools list contains duplicates")
        if doc["enabled"]:
            enabled_count += 1
    if enabled_count == 0:
        errors.append("procedures: at least one enabled procedure is required")
    return errors


def to_documents(docs: list[dict], date_field: str) -> list[dict]:
    """Copies ready to insert, with the ISO date stored as a BSON date so range queries work."""
    return [{**doc, date_field: datetime.combine(date.fromisoformat(doc[date_field]), time())} for doc in docs]


def upsert_documents(collection, docs: list[dict], key_fields: tuple[str, ...]):
    """Upsert a generated context snapshot without deleting the data already in use."""
    operations = [
        ReplaceOne({field: doc[field] for field in key_fields}, doc, upsert=True)
        for doc in docs
    ]
    return collection.bulk_write(operations, ordered=False)


def read_json(path: Path) -> list:
    if not path.exists():
        raise SystemExit(f"{path} not found.")
    docs = json.loads(path.read_text())
    if not isinstance(docs, list):
        raise SystemExit(f"{path} must contain a JSON array.")
    return docs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="folder with the Kaggle CSVs")
    parser.add_argument("--dry-run", action="store_true", help="validate and count documents without writing")
    args = parser.parse_args()

    news, weather = read_json(SYNTHETIC_DIR / "news.json"), read_json(SYNTHETIC_DIR / "weather.json")
    procedures = read_json(SYNTHETIC_DIR / "procedures.json")
    store_ids = {doc.get("store_id") for doc in news + weather if isinstance(doc, dict) and _is_int(doc.get("store_id"))}
    windows = store_windows(args.data_dir, store_ids)
    errors = validate_news(news, windows) + validate_weather(weather, windows) + validate_procedures(procedures)
    if errors:
        raise SystemExit("Nothing was loaded. Fix these first:\n  " + "\n  ".join(errors))

    documents = {
        names.NEWS: to_documents(news, "published_at"),
        names.WEATHER: to_documents(weather, "week_start"),
        names.PROCEDURES: [dict(doc) for doc in procedures],
    }
    if args.dry_run:
        for collection, docs in documents.items():
            scope = f" for stores {sorted(windows)}" if collection != names.PROCEDURES else ""
            print(f"[dry run] {collection}: {len(docs)} documents{scope}, all valid")
        return

    if not (os.getenv("MONGODB_URI") and os.getenv("DATABASE_NAME")):  # db.mdb already loaded backend/.env
        raise SystemExit("MONGODB_URI and DATABASE_NAME must be set (backend/.env).")
    connector = MongoDBConnector()
    print(f"Writing to database '{connector.database_name}'")
    for collection, docs in documents.items():
        target = connector.get_collection(collection)
        result = upsert_documents(target, docs, UPSERT_KEYS[collection])
        target.create_index(INDEXES[collection])
        print(f"{collection}: {result.upserted_count} inserted, {result.modified_count} updated, index on "
              f"{', '.join(field for field, _ in INDEXES[collection])}")


if __name__ == "__main__":
    main()

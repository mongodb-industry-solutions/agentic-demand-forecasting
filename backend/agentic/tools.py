"""Tools used by the graph nodes.

Each capability is a plain, testable function plus a thin @tool wrapper. Nodes call the tools
directly and deterministically; no LLM decides whether they run.
"""

import pandas as pd
from langchain_core.tools import tool

from agentic.state import WeeklyRecord
from analysis.events import competitor_open_dates, events_in_range, with_windows
from analysis.expanding import run_expanding


def detect_event(store_id: int, stores: pd.DataFrame, data_start: pd.Timestamp, data_end: pd.Timestamp) -> dict:
    """Look up the store's competitor opening and keep it only if it falls inside the data range.

    Returns {"event_flag": bool, "event_date": ISO date or None}. This is a metadata lookup
    (store.csv), not detection from the sales series.
    """
    events = events_in_range(competitor_open_dates(stores), data_start, data_end)
    hit = events[events["Store"] == store_id]
    if hit.empty:
        return {"event_flag": False, "event_date": None}
    return {"event_flag": True, "event_date": hit.iloc[0]["CompetitionOpenDate"].date().isoformat()}


def make_event_tool(stores: pd.DataFrame, data_start: pd.Timestamp, data_end: pd.Timestamp):
    """Bind the loaded store metadata and data range so the tool only needs a store ID."""

    @tool
    def detect_competitor_event(store_id: int) -> dict:
        """Check whether a competitor opened near the store within the sales history.

        Returns event_flag (bool) and event_date (ISO date, or null when there is no event).
        """
        return detect_event(store_id, stores, data_start, data_end)

    return detect_competitor_event


def forecast_after_event(store_id: int, event_date: str, sales_data: list[WeeklyRecord]) -> dict:
    """Expanding-window SES forecast of the post-event weeks, in the baseline's result format."""
    weekly = pd.DataFrame(sales_data).rename(columns={"week_start": "WeekStart", "sales": "Sales", "open_days": "OpenDays"})
    weekly["WeekStart"] = pd.to_datetime(weekly["WeekStart"])
    event = with_windows(
        pd.DataFrame({"Store": [store_id], "CompetitionOpenDate": [pd.Timestamp(event_date)]})
    ).iloc[0]
    return {"pipeline": "agentic", **run_expanding(weekly, event)}


@tool
def forecast_post_event(store_id: int, event_date: str, sales_data: list[dict]) -> dict:
    """Refit the store's sales forecast after a competitor opening using an expanding window.

    Each post-event week is forecast one step ahead from earlier weeks only. Returns the forecast
    series with RMSE/MAPE (all post-event weeks and normal weeks only).
    """
    return forecast_after_event(store_id, event_date, sales_data)

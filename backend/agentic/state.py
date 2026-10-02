"""Shared state for the agentic forecasting graph.

State is checkpointed to MongoDB, so every field is JSON-friendly: dates are ISO strings and
weekly sales are a list of records rather than a DataFrame.
"""

from typing import TypedDict


class WeeklyRecord(TypedDict):
    week_start: str  # ISO date, Monday
    sales: float
    open_days: int


class ForecastState(TypedDict, total=False):
    store_id: int
    sales_data: list[WeeklyRecord]  # full weekly history for the store
    event_flag: bool  # set by the sensing node
    event_date: str | None  # ISO date of the detected event, set by the sensing node
    forecast: dict  # per-store result in the baseline output format, set by the forecasting node

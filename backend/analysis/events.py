"""Competitor-opening events: the dated, ground-truth demand shifts."""

import pandas as pd


def competitor_open_dates(stores: pd.DataFrame) -> pd.DataFrame:
    """One row per store with a known competitor opening date.

    Rossmann only records month/year, so the date is the 1st of that month.
    """
    known = stores.dropna(subset=["CompetitionOpenSinceMonth", "CompetitionOpenSinceYear"])
    dates = pd.to_datetime(
        {
            "year": known["CompetitionOpenSinceYear"].astype(int),
            "month": known["CompetitionOpenSinceMonth"].astype(int),
            "day": 1,
        }
    )
    return pd.DataFrame({"Store": known["Store"], "CompetitionOpenDate": dates}).reset_index(drop=True)


def with_windows(events: pd.DataFrame, exclude_open_month: bool = True) -> pd.DataFrame:
    """Add comparison windows around each event.

    BeforeEnd is exclusive; AfterStart is inclusive. With exclude_open_month,
    the opening month (exact day unknown) belongs to neither window.
    """
    out = events.copy()
    out["BeforeEnd"] = out["CompetitionOpenDate"]
    out["AfterStart"] = (
        out["CompetitionOpenDate"] + pd.offsets.MonthBegin(1)
        if exclude_open_month
        else out["CompetitionOpenDate"]
    )
    return out


def events_in_range(
    events: pd.DataFrame,
    data_start: pd.Timestamp,
    data_end: pd.Timestamp,
    exclude_open_month: bool = True,
) -> pd.DataFrame:
    """Keep events strictly inside the data range and add comparison windows."""
    out = with_windows(events, exclude_open_month)
    inside = (out["BeforeEnd"] > data_start) & (out["AfterStart"] <= data_end)
    return out[inside].reset_index(drop=True)

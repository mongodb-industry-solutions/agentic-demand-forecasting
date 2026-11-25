"""Weekly aggregation and before/after comparison around an event."""

import pandas as pd


def weekly_sales(train: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily rows into complete Monday-Sunday weeks per store.

    Weeks with fewer than 7 days of data (dataset edges, data gaps) or with no
    open days are dropped so they can't distort averages.
    """
    df = train.assign(
        WeekStart=train["Date"] - pd.to_timedelta(train["Date"].dt.dayofweek, unit="D"),
        PromoOpen=(train["Promo"] == 1) & (train["Open"] == 1),
        StateHolidayDay=train["StateHoliday"].astype(str) != "0",
        SchoolHolidayDay=train["SchoolHoliday"] == 1,
    )
    weekly = (
        df.groupby(["Store", "WeekStart"])
        .agg(
            Days=("Date", "size"),
            Sales=("Sales", "sum"),
            OpenDays=("Open", "sum"),
            PromoDays=("PromoOpen", "sum"),
            StateHolidayDays=("StateHolidayDay", "sum"),
            SchoolHolidayDays=("SchoolHolidayDay", "sum"),
        )
        .reset_index()
    )
    complete = (weekly["Days"] == 7) & (weekly["OpenDays"] > 0)
    return weekly[complete].drop(columns="Days").reset_index(drop=True)


def stores_with_gaps(train: pd.DataFrame) -> set[int]:
    """Stores missing at least one day inside the overall dataset range."""
    expected_days = train["Date"].nunique()
    days_per_store = train.groupby("Store")["Date"].nunique()
    return set(days_per_store[days_per_store < expected_days].index)


def _summarize(side: pd.DataFrame) -> pd.DataFrame:
    return side.groupby("Store").agg(
        Weeks=("WeekStart", "size"),
        AvgSales=("Sales", "mean"),
        TotalSales=("Sales", "sum"),
        OpenDays=("OpenDays", "sum"),
        PromoDays=("PromoDays", "sum"),
    )


def before_after(weekly: pd.DataFrame, events: pd.DataFrame, gap_stores: set[int]) -> pd.DataFrame:
    """Compare complete weeks before vs. after each store's event.

    `events` needs Store, CompetitionOpenDate, BeforeEnd (exclusive) and
    AfterStart (inclusive), as produced by events.events_in_range.
    """
    df = weekly.merge(events, on="Store", how="inner")
    week_end = df["WeekStart"] + pd.Timedelta(days=7)  # exclusive
    before = _summarize(df[week_end <= df["BeforeEnd"]])
    after = _summarize(df[df["WeekStart"] >= df["AfterStart"]])

    out = events[["Store", "CompetitionOpenDate"]].set_index("Store")
    out = out.join(before.add_suffix("Before"), how="inner").join(after.add_suffix("After"), how="inner")

    per_day_before = out["TotalSalesBefore"] / out["OpenDaysBefore"]
    per_day_after = out["TotalSalesAfter"] / out["OpenDaysAfter"]

    result = pd.DataFrame(
        {
            "CompetitionOpenDate": out["CompetitionOpenDate"].dt.date,
            "WeeksBefore": out["WeeksBefore"],
            "WeeksAfter": out["WeeksAfter"],
            "AvgSalesBefore": out["AvgSalesBefore"].round(0),
            "AvgSalesAfter": out["AvgSalesAfter"].round(0),
            "PercentChange": ((out["AvgSalesAfter"] / out["AvgSalesBefore"] - 1) * 100).round(1),
            "PercentChangePerOpenDay": ((per_day_after / per_day_before - 1) * 100).round(1),
            "PromoShareBefore": (out["PromoDaysBefore"] / out["OpenDaysBefore"]).round(2),
            "PromoShareAfter": (out["PromoDaysAfter"] / out["OpenDaysAfter"]).round(2),
        }
    )
    result["HasGap"] = result.index.isin(gap_stores)
    return result.reset_index()


def rank_candidates(summary: pd.DataFrame, min_weeks: int = 8) -> pd.DataFrame:
    """Keep stores with enough data on both sides; rank by |PercentChange|.

    Direction is deliberately not assumed: dips and spikes rank equally.
    """
    enough = (summary["WeeksBefore"] >= min_weeks) & (summary["WeeksAfter"] >= min_weeks)
    ranked = summary[enough].copy()
    ranked = ranked.iloc[ranked["PercentChange"].abs().argsort()[::-1]]
    return ranked.reset_index(drop=True)

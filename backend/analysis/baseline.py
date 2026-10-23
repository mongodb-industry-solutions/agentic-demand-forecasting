"""Blind baseline forecast: trained on pre-event weeks only, never sees the event.

Mimics a static forecast with no reason to expect a change. Simple exponential
smoothing is fit once on pre-event data and held flat across the post-event
period.
"""

import numpy as np
import pandas as pd

ALPHA_GRID = np.round(np.arange(0.05, 1.0, 0.05), 2)


def split_at_event(series: pd.DataFrame, event: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split one store's weekly rows into (pre, post).

    Pre: weeks ending on or before BeforeEnd. Post: weeks starting on or after
    AfterStart. Weeks in between (the opening month) belong to neither.
    """
    week_end = series["WeekStart"] + pd.Timedelta(days=7)  # exclusive
    pre = series[week_end <= event["BeforeEnd"]]
    post = series[series["WeekStart"] >= event["AfterStart"]]
    return pre.reset_index(drop=True), post.reset_index(drop=True)


def _ses_level(values: np.ndarray, alpha: float) -> tuple[float, float]:
    """Return (final level, one-step-ahead SSE) for simple exponential smoothing."""
    level, sse = values[0], 0.0
    for y in values[1:]:
        sse += (y - level) ** 2
        level = alpha * y + (1 - alpha) * level
    return level, sse


def fit_ses(pre_sales: pd.Series) -> dict:
    """Pick alpha by one-step-ahead SSE on pre-event data; return model params."""
    values = pre_sales.to_numpy(dtype=float)
    if len(values) < 2:
        raise ValueError("Need at least 2 pre-event weeks to fit the baseline.")
    fits = {alpha: _ses_level(values, alpha) for alpha in ALPHA_GRID}
    alpha = min(fits, key=lambda a: fits[a][1])
    return {"name": "simple_exponential_smoothing", "alpha": float(alpha), "level": float(fits[alpha][0])}


def fit_moving_average(pre_sales: pd.Series, window: int = 8) -> dict:
    """Mean of the last `window` pre-event weeks."""
    tail = pre_sales.tail(window)
    return {"name": "moving_average", "window": len(tail), "level": float(tail.mean())}


def rmse(actual: pd.Series, forecast: pd.Series) -> float:
    return float(np.sqrt(np.mean((actual.to_numpy() - forecast.to_numpy()) ** 2)))


def mape(actual: pd.Series, forecast: pd.Series) -> float:
    a, f = actual.to_numpy(dtype=float), forecast.to_numpy(dtype=float)
    return float(np.mean(np.abs((a - f) / a)) * 100)


def split_checked(series: pd.DataFrame, event: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """split_at_event plus the leak guard: training data must end before the competitor opens."""
    store = int(event["Store"])
    pre, post = split_at_event(series, event)
    if pre.empty or post.empty:
        raise ValueError(f"Store {store}: empty pre or post window.")
    if pre["WeekStart"].max() + pd.Timedelta(days=7) > event["CompetitionOpenDate"]:
        raise AssertionError(f"Store {store}: training data overlaps the event.")
    return pre, post


def run_baseline(weekly: pd.DataFrame, event: pd.Series, model: str = "ses") -> dict:
    """Fit on pre-event weeks of one store and score the flat forecast on post-event weeks.

    `weekly` is metrics.weekly_sales output; `event` a row from events.events_in_range.
    """
    store = int(event["Store"])
    series = weekly.loc[weekly["Store"] == store, ["WeekStart", "Sales", "OpenDays"]].sort_values("WeekStart")
    pre, post = split_checked(series, event)

    params = fit_ses(pre["Sales"]) if model == "ses" else fit_moving_average(pre["Sales"])
    forecast = pd.Series(params["level"], index=post.index)
    return score_forecast(event, series, pre, post, params, forecast)


def score_forecast(
    event: pd.Series,
    series: pd.DataFrame,
    pre: pd.DataFrame,
    post: pd.DataFrame,
    params: dict,
    forecast: pd.Series,
) -> dict:
    """Per-store result dict (series, RMSE/MAPE, normal-weeks RMSE/MAPE); shared by all pipelines."""
    store = int(event["Store"])

    # Supplementary: score only normal weeks (the store's usual open-day count),
    # to show how much holiday/short weeks contribute to the error
    normal_open_days = int(series["OpenDays"].mode().iloc[0])
    normal = post["OpenDays"] == normal_open_days

    return {
        "store": store,
        "event_date": event["CompetitionOpenDate"].date().isoformat(),
        "model": params,
        "train_window": [pre["WeekStart"].min().date().isoformat(), pre["WeekStart"].max().date().isoformat()],
        "eval_window": [post["WeekStart"].min().date().isoformat(), post["WeekStart"].max().date().isoformat()],
        "train_weeks": len(pre),
        "eval_weeks": len(post),
        "series": [
            {"week_start": ws.date().isoformat(), "open_days": int(d), "actual": float(a), "forecast": round(float(f), 2)}
            for ws, d, a, f in zip(post["WeekStart"], post["OpenDays"], post["Sales"], forecast)
        ],
        "rmse": round(rmse(post["Sales"], forecast), 2),
        "mape": round(mape(post["Sales"], forecast), 2),
        "normal_weeks": {
            "open_days": normal_open_days,
            "weeks": int(normal.sum()),
            "rmse": round(rmse(post.loc[normal, "Sales"], forecast[normal]), 2),
            "mape": round(mape(post.loc[normal, "Sales"], forecast[normal]), 2),
        },
    }

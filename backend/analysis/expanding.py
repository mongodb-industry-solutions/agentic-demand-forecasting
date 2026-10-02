"""Expanding-window forecast: same SES as the baseline, but it keeps learning after the event.

Alpha and the starting level come from pre-event data, exactly as in the baseline. Then, for each
post-event week, the forecast uses only weeks before it (level so far), and the level is updated
with that week's actual once it has been scored. The opening month stays excluded, as in the baseline.
"""

import numpy as np
import pandas as pd

from analysis.baseline import fit_ses, score_forecast, split_checked


def expanding_ses(pre_sales: pd.Series, post_sales: pd.Series) -> tuple[dict, np.ndarray]:
    """Return (model params, one-step-ahead forecast for each post-event week)."""
    fit = fit_ses(pre_sales)
    alpha, level = fit["alpha"], fit["level"]
    forecasts = []
    for actual in post_sales.to_numpy(dtype=float):
        forecasts.append(level)  # made before seeing this week
        level = alpha * actual + (1 - alpha) * level
    params = {
        "name": "simple_exponential_smoothing_expanding",
        "alpha": alpha,
        "initial_level": fit["level"],
    }
    return params, np.array(forecasts)


def run_expanding(weekly_store: pd.DataFrame, event: pd.Series) -> dict:
    """Score the expanding-window forecast on post-event weeks, in the baseline's result format.

    `weekly_store` has WeekStart, Sales, OpenDays for one store; `event` has Store,
    CompetitionOpenDate, BeforeEnd, AfterStart.
    """
    series = weekly_store.sort_values("WeekStart").reset_index(drop=True)
    pre, post = split_checked(series, event)
    params, forecasts = expanding_ses(pre["Sales"], post["Sales"])
    return score_forecast(event, series, pre, post, params, pd.Series(forecasts, index=post.index))

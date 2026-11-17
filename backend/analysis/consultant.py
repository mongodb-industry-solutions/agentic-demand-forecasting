"""Simulated demand-planning consultant: periodic, threshold-gated reviews with timing jitter.

Same SES model as the baseline and agentic pipelines, but the published forecast only changes at a
review, and only if the forecast has drifted from actuals by more than a threshold. This is the
middle case between the baseline (never updates) and the agentic pipeline (reacts every week).

The consultant is blind to the event, like the baseline: it reacts only through the gate.

How a review works (all choices are documented defaults, none tuned on post-event results):
- Cadence: every CADENCE_WEEKS weeks from the first post-event week, on a fixed clock. Each review
  is shifted by a seeded random offset of up to +/- jitter_days days, then mapped to the week that
  contains it. Jitter does not accumulate: it is drawn around the nominal date each time.
- A review in week w only sees weeks before w. The forecast it sets applies from week w onward.
- Deviation is measured on the weeks since the previous review (the weeks the current forecast
  covered): "mape" is the mean absolute % error, "bias" the absolute value of the mean signed % error.
- If deviation exceeds the threshold, the forecast is re-leveled (SES with the baseline's alpha on
  all data so far, i.e. the expanding-window level). Otherwise it is held unchanged.
- Default threshold: THRESHOLD_MULTIPLE x the model's in-sample pre-event MAPE, i.e. "react when the
  miss is clearly bigger than normal noise". FALLBACK_THRESHOLD_PCT applies if that is unusable.
"""

import numpy as np
import pandas as pd

from analysis.baseline import fit_ses, score_forecast, split_checked
from analysis.expanding import expanding_ses

CADENCE_WEEKS = 4
JITTER_DAYS = 3
THRESHOLD_MULTIPLE = 1.5
FALLBACK_THRESHOLD_PCT = 10.0
DEFAULT_SEED = 0
METRICS = ("mape", "bias")


def pre_event_mape(pre_sales: pd.Series, alpha: float) -> float:
    """In-sample one-step-ahead MAPE (%) of SES on pre-event weeks: the normal level of noise."""
    values = pre_sales.to_numpy(dtype=float)
    level, errors = values[0], []
    for y in values[1:]:
        errors.append(abs(y - level) / y)
        level = alpha * y + (1 - alpha) * level
    return float(np.mean(errors) * 100)


def default_threshold(pre_sales: pd.Series, alpha: float) -> tuple[float, str]:
    """Return (threshold %, source label)."""
    noise = pre_event_mape(pre_sales, alpha)
    if np.isfinite(noise) and noise > 0:
        return THRESHOLD_MULTIPLE * noise, f"{THRESHOLD_MULTIPLE}x pre-event MAPE"
    return FALLBACK_THRESHOLD_PCT, "fallback"


def review_offsets(n_weeks: int, cadence_weeks: int, jitter_days: int, seed: int) -> list[tuple[int, int, int]]:
    """Return [(review number k, review week index, jitter offset in days)] for n_weeks post-event weeks.

    Nominal review k is on day cadence_weeks*7*k after the first post-event week starts. Reviews that
    fall outside the window are dropped. Offsets are drawn up front so a given seed gives the same
    reviews regardless of window length.
    """
    step = cadence_weeks * 7
    max_k = (n_weeks * 7 + jitter_days) // step + 1
    rng = np.random.default_rng(seed)
    offsets = rng.integers(-jitter_days, jitter_days + 1, size=max_k)
    reviews = []
    for k, offset in enumerate(offsets, start=1):
        week = (step * k + int(offset)) // 7
        if 0 < week < n_weeks:
            reviews.append((k, week, int(offset)))
    return reviews


def deviation_pct(actual: np.ndarray, forecast: np.ndarray, metric: str) -> float:
    """Deviation (%) of a forecast from actuals: MAPE, or absolute value of the mean signed error."""
    signed = (actual - forecast) / actual * 100
    return float(np.mean(np.abs(signed)) if metric == "mape" else abs(np.mean(signed)))


def review_decision(actual: np.ndarray, forecast: np.ndarray, threshold: float, metric: str) -> tuple[float, bool]:
    """The consultant's rule at a review: return (deviation %, whether it exceeds the threshold)."""
    deviation = deviation_pct(actual, forecast, metric)
    return deviation, deviation > threshold


def consultant_forecast(
    pre_sales: pd.Series,
    post_sales: pd.Series,
    post_start: pd.Timestamp,
    *,
    threshold: float | None = None,
    metric: str = "mape",
    seed: int = DEFAULT_SEED,
    jitter_days: int = JITTER_DAYS,
    cadence_weeks: int = CADENCE_WEEKS,
) -> tuple[dict, np.ndarray]:
    """Return (model params incl. review log, forecast for each post-event week)."""
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    if threshold is not None and threshold < 0:
        raise ValueError("threshold must be >= 0")

    exp_params, tracked = expanding_ses(pre_sales, post_sales)  # tracked[w]: level using weeks < w
    alpha, initial_level = exp_params["alpha"], exp_params["initial_level"]
    default, default_source = default_threshold(pre_sales, alpha)
    if threshold is None:
        threshold, source = default, default_source
    else:
        threshold, source = float(threshold), "user"

    actual = post_sales.to_numpy(dtype=float)
    forecast = np.full(len(actual), initial_level)
    published, last_review, log = initial_level, 0, []
    for k, week, offset in review_offsets(len(actual), cadence_weeks, jitter_days, seed):
        deviation, adjusted = review_decision(actual[last_review:week], forecast[last_review:week], threshold, metric)
        if adjusted:
            published = tracked[week]
        forecast[week:] = published
        log.append({
            "review_date": (post_start + pd.Timedelta(days=cadence_weeks * 7 * k + offset)).date().isoformat(),
            "week_start": (post_start + pd.Timedelta(weeks=week)).date().isoformat(),
            "jitter_days": offset,
            "deviation_pct": round(deviation, 2),
            "adjusted": bool(adjusted),
            "level": round(float(published), 2),
        })
        last_review = week

    params = {
        "name": "simulated_consultant_ses",
        "alpha": alpha,
        "initial_level": initial_level,
        "cadence_weeks": cadence_weeks,
        "jitter_days": jitter_days,
        "seed": seed,
        "metric": metric,
        "threshold_pct": round(threshold, 2),
        "default_threshold_pct": round(default, 2),
        "threshold_source": source,
        "reviews": len(log),
        "adjustments": sum(r["adjusted"] for r in log),
        "review_log": log,
    }
    return params, forecast


def run_consultant(weekly_store: pd.DataFrame, event: pd.Series, **kwargs) -> dict:
    """Score the consultant on post-event weeks, in the baseline's result format.

    `weekly_store` has WeekStart, Sales, OpenDays for one store; `event` has Store,
    CompetitionOpenDate, BeforeEnd, AfterStart. kwargs go to consultant_forecast.
    """
    series = weekly_store.sort_values("WeekStart").reset_index(drop=True)
    pre, post = split_checked(series, event)
    params, forecast = consultant_forecast(pre["Sales"], post["Sales"], post["WeekStart"].min(), **kwargs)
    return {
        "pipeline": "simulated_consultant",
        **score_forecast(event, series, pre, post, params, pd.Series(forecast, index=post.index)),
    }

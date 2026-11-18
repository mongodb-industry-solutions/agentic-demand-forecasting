"""Live-demo replay: sales arrive one week at a time and five forecasts evolve, one driven by a human.

Lines (all start from the same pre-event SES level, fitted on all pre-event weeks like the pipelines):
- baseline: that level, flat.
- fixed: the weekly SES level with a constant alpha, used by the unassisted consultant.
- agent: the SES level, updated each week after the event. Adaptive mode can raise alpha after the
  event flag or consecutive sales misses; the unassisted consultant still uses fixed alpha.
- alone: the automatic consultant rule on a monthly clock with jitter, with no agent input.
- assisted: a human consultant with the agent's input. Same monthly clock, plus weekly "agent alerts":
  when the agent flags the event, and when its forecast gap crosses the threshold or widens materially
  since the last decision. At each prompt the human chooses `adjust` (publish the agent's level) or
  `hold`. In fixed mode both consultants adopt the same forecast when they adjust in the same week.

The replay is a pure function of (data, settings, decisions). `run_replay` runs week by week until the
assisted line needs a decision it has not been given, and returns only actuals before that point.
The prompt includes forecasts for the upcoming week, but not its actual sales. The caller adds the
decision and calls again, so no server state is needed.

Differences from the pipelines: the window is `pre_weeks` before the event plus `post_weeks` after the
opening month, the clock starts at the window start, and the agent learns during the opening month
(the pipelines skip it because its exact day is unknown). Scoring still covers only post-event weeks, so
replay numbers are not the full-period table numbers.
"""

import numpy as np
import pandas as pd

from analysis.baseline import fit_ses, split_checked
from analysis.consultant import (
    CADENCE_WEEKS,
    DEFAULT_SEED,
    JITTER_DAYS,
    default_threshold,
    review_decision,
    review_offsets,
)

PRE_WEEKS = 12
POST_WEEKS = 28
LINES = ("baseline", "fixed", "agent", "alone", "assisted")
ACTIONS = ("adjust", "hold")
FIXED_TRACK_TEST_ALPHA = 0.10
RESPONSIVE_ALPHA = 0.40
LOW_SALES_FRACTION = 0.95
LOW_SALES_WEEKS = 2


def build_window(series: pd.DataFrame, event: pd.Series, pre_weeks: int, post_weeks: int) -> dict:
    """Cut the replay window out of one store's weekly rows.

    The window runs from `pre_weeks` weeks before the first event-month week to `post_weeks` scored weeks
    after it. Returns the window rows, the event week index and first scored week index within it, and
    the SES fit on all pre-event weeks (as in the pipelines).
    """
    series = series.sort_values("WeekStart").reset_index(drop=True)
    pre, post = split_checked(series, event)  # includes the leak guard
    n_pre, post_pos = len(pre), len(series) - len(post)
    start, end = max(0, n_pre - pre_weeks), min(len(series), post_pos + post_weeks)
    return {
        "window": series.iloc[start:end].reset_index(drop=True),
        "event_week": n_pre - start,
        "scored_from": post_pos - start,
        "pre_sales": pre["Sales"],
        "fit": fit_ses(pre["Sales"]),
    }


def tracked_levels(actual: np.ndarray, alpha: float, level0: float, event_week: int) -> np.ndarray:
    """Agent level used to forecast each week: SES over the weeks from the event week up to the one before."""
    tracked = np.full(len(actual), level0)
    level = level0
    for i in range(event_week, len(actual) - 1):
        level = alpha * actual[i] + (1 - alpha) * level
        tracked[i + 1] = level
    return tracked


def adaptive_levels(actual: np.ndarray, fixed: np.ndarray, base_alpha: float, event_week: int):
    """Forecast each week using the previous actual and record the reason for its alpha."""
    tracked = fixed.copy()
    model = [{"base_alpha": base_alpha, "alpha": base_alpha, "reason": "normal"} for _ in actual]
    low_sales_streak = 0
    for i in range(event_week, len(actual) - 1):
        low_sales_streak = low_sales_streak + 1 if actual[i] < LOW_SALES_FRACTION * fixed[i] else 0
        reason = "normal"
        if i == event_week:
            reason = "event_flag"
        elif low_sales_streak >= LOW_SALES_WEEKS:
            reason = "sustained_drop"
        alpha = base_alpha if reason == "normal" else max(base_alpha, RESPONSIVE_ALPHA)
        tracked[i + 1] = alpha * actual[i] + (1 - alpha) * tracked[i]
        model[i + 1] = {"base_alpha": base_alpha, "alpha": alpha, "reason": reason}
    return tracked, model


def _cumulative_rmse(sq_errors: dict[str, list[float]]) -> dict[str, float | None]:
    return {k: (round(float(np.sqrt(np.mean(v))), 2) if v else None) for k, v in sq_errors.items()}


def run_replay(
    series: pd.DataFrame,
    event: pd.Series,
    decide,
    *,
    threshold: float | None = None,
    metric: str = "mape",
    seed: int = DEFAULT_SEED,
    jitter_days: int = JITTER_DAYS,
    cadence_weeks: int = CADENCE_WEEKS,
    pre_weeks: int = PRE_WEEKS,
    post_weeks: int = POST_WEEKS,
    adaptive_alpha: bool = False,
) -> dict:
    """Replay the window until the assisted line needs an undecided decision, or to the end.

    `decide(week_index, prompt)` returns "adjust", "hold", or None (not decided yet: stop here).
    Returns {config, rows, pending, summary}: `rows` are the weeks before the stop point (actual, the
    five forecasts, and cumulative RMSE over scored weeks); `pending` is the prompt awaiting a decision
    (None at the end); `summary` is only set at the end.
    """
    w = build_window(series, event, pre_weeks, post_weeks)
    window, e, scored_from = w["window"], w["event_week"], w["scored_from"]
    alpha, level0 = w["fit"]["alpha"], w["fit"]["level"]
    actual = window["Sales"].to_numpy(dtype=float)
    n = len(actual)
    fitted = tracked_levels(actual, alpha, level0, e)
    fixed = (
        fitted if FIXED_TRACK_TEST_ALPHA is None
        else tracked_levels(actual, FIXED_TRACK_TEST_ALPHA, level0, e)
    )
    tracked, agent_model = adaptive_levels(actual, fitted, alpha, e) if adaptive_alpha else (fitted, None)

    default, source = default_threshold(w["pre_sales"], alpha)
    thr = default if threshold is None else float(threshold)
    review_weeks = {week for _, week, _ in review_offsets(n, cadence_weeks, jitter_days, seed)}
    config = _config(thr, default, source, metric, seed, window, e, scored_from, pre_weeks, post_weeks)
    config["forecast_mode"] = "adaptive" if adaptive_alpha else "fixed"

    forecasts = {k: np.full(n, level0) for k in LINES}
    forecasts["fixed"] = fixed
    forecasts["agent"] = tracked
    pub = {"alone": level0, "assisted": level0}
    last = {"alone": 0, "assisted": 0}  # week of the previous decision on each line
    reviewed_gap = 0.0
    followup_increase = max(1.0, thr / 2)  # percentage points
    sq_errors = {k: [] for k in LINES}
    rows, decisions = [], []

    for i in range(n):
        is_review = i in review_weeks

        # Automatic consultant: only at scheduled reviews
        alone_review = None
        if is_review:
            dev, adjusted = review_decision(actual[last["alone"]:i], forecasts["alone"][last["alone"]:i], thr, metric)
            if adjusted:
                pub["alone"] = fixed[i]
            last["alone"] = i
            alone_review = {"adjusted": bool(adjusted), "deviation_pct": round(dev, 2)}

        # Assisted consultant: scheduled review, or an agent alert (event flag, then drift from the agent)
        gap_pct = (tracked[i] - pub["assisted"]) / pub["assisted"] * 100
        gap = abs(gap_pct)
        if gap <= thr:
            reviewed_gap = 0.0
        kind, reason = None, None
        if is_review:
            kind, reason = "review", "scheduled"
        elif i == e + 1:
            kind, reason = "alert", "agent_flag"
        elif gap > thr and (reviewed_gap == 0.0 or gap >= reviewed_gap + followup_increase):
            kind, reason = "alert", "agent_gap"

        assisted_decision = None
        if kind:
            dev, rule_adjusts = review_decision(
                actual[last["assisted"]:i], forecasts["assisted"][last["assisted"]:i], thr, metric
            )
            prompt = {
                "week_index": i,
                "week_start": window["WeekStart"].iloc[i].date().isoformat(),
                "kind": kind,
                "reason": reason,
                "published": round(float(pub["assisted"]), 2),
                "agent_forecast": round(float(tracked[i]), 2),
                "fixed_forecast": round(float(fixed[i]), 2),
                "alone_forecast": round(float(pub["alone"]), 2),
                "change_pct_if_adjusted": round(float(gap_pct), 2),
                "drift_pct": round(dev, 2),
                "threshold_pct": round(thr, 2),
                "metric": metric,
                "rule_advice": "adjust" if rule_adjusts else "hold",
                "weeks_since_last": i - last["assisted"],
                "agent_flagged": i > e,
            }
            if agent_model is not None:
                prompt["agent_model"] = agent_model[i]
            action = decide(i, prompt)
            if action is None:
                return {"config": config, "rows": rows, "pending": prompt, "summary": None}
            if action not in ACTIONS:
                raise ValueError(f"decision must be one of {ACTIONS}, got {action!r}")
            if action == "adjust":
                pub["assisted"] = tracked[i]
            reviewed_gap = gap if action == "hold" and gap > thr else 0.0
            last["assisted"] = i
            assisted_decision = {
                "kind": kind, "reason": reason, "action": action,
                "rule_advice": prompt["rule_advice"], "drift_pct": prompt["drift_pct"],
            }
            decisions.append({"week_start": prompt["week_start"], **assisted_decision})

        forecasts["alone"][i] = pub["alone"]
        forecasts["assisted"][i] = pub["assisted"]
        if i >= scored_from:
            for k in LINES:
                sq_errors[k].append((actual[i] - forecasts[k][i]) ** 2)
        row = {
            "week_start": window["WeekStart"].iloc[i].date().isoformat(),
            "actual": float(actual[i]),
            "scored": bool(i >= scored_from),
            **{k: round(float(forecasts[k][i]), 2) for k in LINES},
            "agent_flag": bool(i == e),
            "alone_review": alone_review,
            "assisted_decision": assisted_decision,
            "rmse": _cumulative_rmse(sq_errors),
        }
        if agent_model is not None:
            row["agent_model"] = agent_model[i]
        rows.append(row)

    return {
        "config": config,
        "rows": rows,
        "pending": None,
        "summary": {
            "event_date": event["CompetitionOpenDate"].date().isoformat(),
            "rmse": _cumulative_rmse(sq_errors),
            "scored_weeks": len(sq_errors["agent"]),
            "decisions": decisions,
        },
    }


def _config(thr, default, source, metric, seed, window, e, scored_from, pre_weeks, post_weeks) -> dict:
    return {
        "threshold_pct": round(thr, 2),
        "default_threshold_pct": round(default, 2),
        "threshold_source": source,
        "metric": metric,
        "seed": seed,
        "weeks": len(window),
        "week_starts": [d.date().isoformat() for d in window["WeekStart"]],  # dates only, so the x-axis can be fixed
        "pre_weeks": pre_weeks,
        "post_weeks": post_weeks,
    }

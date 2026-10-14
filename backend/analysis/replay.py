"""Live-demo replay: sales arrive one week at a time and four forecasts evolve, one driven by a human.

Lines (all start from the same pre-event SES level, fitted on all pre-event weeks like the pipelines):
- baseline: that level, flat.
- agent: the expanding-window SES level. It starts learning when the event week arrives (the agent's
  event check flags it) and updates every week after.
- alone: the automatic consultant rule on a monthly clock with jitter, with no agent input.
- assisted: a human consultant with the agent's input. Same monthly clock, plus weekly "agent alerts":
  when the agent flags the event, and whenever the agent's level drifts from the published forecast by
  more than the threshold. At each prompt the human chooses `adjust` (publish the agent's level) or
  `hold`. Adjust always publishes the agent's current level, the same re-level the rule uses, so the
  agent's help is timing and a ready answer, not a better model.

The replay is a pure function of (data, settings, decisions). `run_replay` runs week by week until the
assisted line needs a decision it has not been given, and returns only weeks before that point (the
future is never exposed). The caller adds the decision and calls again, so no server state is needed.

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
LINES = ("baseline", "agent", "alone", "assisted")
ACTIONS = ("adjust", "hold")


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
) -> dict:
    """Replay the window until the assisted line needs an undecided decision, or to the end.

    `decide(week_index, prompt)` returns "adjust", "hold", or None (not decided yet: stop here).
    Returns {config, rows, pending, summary}: `rows` are the weeks before the stop point (actual, the
    four forecasts, and cumulative RMSE over scored weeks); `pending` is the prompt awaiting a decision
    (None at the end); `summary` is only set at the end.
    """
    w = build_window(series, event, pre_weeks, post_weeks)
    window, e, scored_from = w["window"], w["event_week"], w["scored_from"]
    alpha, level0 = w["fit"]["alpha"], w["fit"]["level"]
    actual = window["Sales"].to_numpy(dtype=float)
    n = len(actual)
    tracked = tracked_levels(actual, alpha, level0, e)

    default, source = default_threshold(w["pre_sales"], alpha)
    thr = default if threshold is None else float(threshold)
    review_weeks = {week for _, week, _ in review_offsets(n, cadence_weeks, jitter_days, seed)}

    forecasts = {k: np.full(n, level0) for k in LINES}
    forecasts["agent"] = tracked
    pub = {"alone": level0, "assisted": level0}
    last = {"alone": 0, "assisted": 0}  # week of the previous decision on each line
    armed = True  # an agent alert may fire; any decision at an alert disarms it until drift clears
    sq_errors = {k: [] for k in LINES}
    rows, decisions = [], []

    for i in range(n):
        is_review = i in review_weeks

        # Automatic consultant: only at scheduled reviews
        alone_review = None
        if is_review:
            dev, adjusted = review_decision(actual[last["alone"]:i], forecasts["alone"][last["alone"]:i], thr, metric)
            if adjusted:
                pub["alone"] = tracked[i]
            last["alone"] = i
            alone_review = {"adjusted": bool(adjusted), "deviation_pct": round(dev, 2)}

        # Assisted consultant: scheduled review, or an agent alert (event flag, then drift from the agent)
        gap_pct = (tracked[i] - pub["assisted"]) / pub["assisted"] * 100
        drifted = abs(gap_pct) > thr
        if is_review:
            armed = True
        kind, reason = None, None
        if is_review:
            kind, reason = "review", "scheduled"
        elif i == e + 1:
            kind, reason = "alert", "agent_flag"
        elif armed and drifted:
            kind, reason = "alert", "agent_gap"
        if not drifted:
            armed = True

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
                "change_pct_if_adjusted": round(float(gap_pct), 2),
                "drift_pct": round(dev, 2),
                "threshold_pct": round(thr, 2),
                "metric": metric,
                "rule_advice": "adjust" if rule_adjusts else "hold",
                "weeks_since_last": i - last["assisted"],
                "agent_flagged": i > e,
            }
            action = decide(i, prompt)
            if action is None:
                return {
                    "config": _config(thr, default, source, metric, seed, window, e, scored_from, pre_weeks, post_weeks),
                    "rows": rows, "pending": prompt, "summary": None,
                }
            if action not in ACTIONS:
                raise ValueError(f"decision must be one of {ACTIONS}, got {action!r}")
            if action == "adjust":
                pub["assisted"] = tracked[i]
            if kind == "alert":
                armed = False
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
        rows.append({
            "week_start": window["WeekStart"].iloc[i].date().isoformat(),
            "actual": float(actual[i]),
            "scored": bool(i >= scored_from),
            **{k: round(float(forecasts[k][i]), 2) for k in LINES},
            "agent_flag": bool(i == e),
            "alone_review": alone_review,
            "assisted_decision": assisted_decision,
            "rmse": _cumulative_rmse(sq_errors),
        })

    return {
        "config": _config(thr, default, source, metric, seed, window, e, scored_from, pre_weeks, post_weeks),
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

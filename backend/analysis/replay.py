"""Live-demo replay: sales arrive one week at a time and five forecasts evolve, one driven by a human.

Lines (all start from the same pre-event SES level, fitted on all pre-event weeks like the pipelines):
- baseline: that level, flat.
- fixed: the weekly SES level with a constant alpha, used by the unassisted consultant.
- agent: the SES level, updated each week after the event. Adaptive mode uses a LangGraph agent
  to choose alpha from recent forecast errors; the unassisted consultant still uses fixed alpha.
- alone: the automatic consultant rule on a monthly clock with jitter, with no agent input.
- assisted: a human consultant with the agent's input. Same monthly clock, plus weekly "agent alerts":
  when the agent flags the event, and when its forecast gap crosses the threshold or widens materially
  since the last decision. At each prompt the human chooses `adjust` (publish the agent's level) or
  `hold`. Adjust adopts the agent's forecast; the unassisted consultant uses the fixed-alpha forecast.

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

PRE_WEEKS = 8  # warm-up before the opening month: two monthly reviews, then the agent's first alarm
POST_WEEKS = 28
LINES = ("baseline", "fixed", "agent", "alone", "assisted")
ACTIONS = ("adjust", "hold", "custom")
FIXED_TRACK_TEST_ALPHA = 0.10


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
    """Run the feedback graph once per observed week, without exposing future sales to its tools."""
    from agentic.feedback import build_feedback_graph, initial_feedback_state

    graph = build_feedback_graph()
    state = initial_feedback_state(base_alpha, float(fixed[0]))
    tracked = fixed.copy()
    model = [
        {"base_alpha": base_alpha, "alpha": base_alpha, "reason": "waiting_for_observations",
         "scored_weeks": 0, "scores": []}
        for _ in actual
    ]
    for i in range(event_week, len(actual) - 1):
        state = graph.invoke({**state, "actual": float(actual[i])})
        tracked[i + 1] = state["level"]
        model[i + 1] = {
            "base_alpha": base_alpha, "alpha": state["alpha"], "reason": state["reason"],
            "scored_weeks": state["scored_weeks"], "scores": state["scores"],
        }
    return tracked, model


def _cumulative_rmse(sq_errors: dict[str, list[float]]) -> dict[str, float | None]:
    return {k: (round(float(np.sqrt(np.mean(v))), 2) if v else None) for k, v in sq_errors.items()}


def _parse_choice(choice) -> tuple[str, float | None, float | None]:
    """A decision is "adjust", "hold", or a dict with action ("adjust"|"hold"|"custom"), optional forecast,
    and optional alpha parameter override in (0, 1]."""
    if isinstance(choice, dict):
        action, forecast, new_alpha = choice.get("action"), choice.get("forecast"), choice.get("alpha")
    else:
        action, forecast, new_alpha = choice, None, None
    if action not in ACTIONS:
        raise ValueError(f"decision must be one of {ACTIONS}, got {action!r}")
    parsed_alpha = None
    if new_alpha is not None:
        if not isinstance(new_alpha, (int, float)) or not np.isfinite(new_alpha) or not 0 < float(new_alpha) <= 1:
            raise ValueError("alpha override must be in (0, 1]")
        parsed_alpha = round(float(new_alpha), 2)
    if action == "custom":
        if not isinstance(forecast, (int, float)) or not np.isfinite(forecast) or forecast <= 0:
            raise ValueError("a custom decision needs a positive forecast")
        return action, float(forecast), parsed_alpha
    return action, None, parsed_alpha


def forecast_model_context(series: pd.DataFrame, event: pd.Series, pre_weeks: int = PRE_WEEKS,
                           post_weeks: int = POST_WEEKS) -> dict:
    """What the forecasting model needs to recompute its forecast with another alpha (see run_replay)."""
    w = build_window(series, event, pre_weeks, post_weeks)
    return {
        "actual": w["window"]["Sales"].to_numpy(dtype=float).tolist(),
        "level0": float(w["fit"]["level"]),
        "base_alpha": float(w["fit"]["alpha"]),
        "event_week": int(w["event_week"]),
    }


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

    `decide(week_index, prompt)` returns "adjust", "hold", {"action": "custom", "forecast": value} to
    publish a set amount, or None (not decided yet: stop here).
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
    tracked = np.full(n, level0)
    feedback_graph, feedback_state, agent_model = None, None, None
    if adaptive_alpha:
        from agentic.feedback import build_feedback_graph, initial_feedback_state

        feedback_graph = build_feedback_graph()
        feedback_state = initial_feedback_state(alpha, float(level0))
        agent_model = [
            {"base_alpha": alpha, "alpha": alpha, "reason": "waiting_for_observations",
             "scored_weeks": 0, "scores": []}
            for _ in range(n)
        ]

    default, source = default_threshold(w["pre_sales"], alpha)
    thr = default if threshold is None else float(threshold)
    review_weeks = {week for _, week, _ in review_offsets(n, cadence_weeks, jitter_days, seed)}
    config = _config(thr, default, source, metric, seed, window, e, scored_from, pre_weeks, post_weeks)
    config["forecast_mode"] = "adaptive" if adaptive_alpha else "fixed"

    forecasts = {k: np.full(n, level0) for k in LINES}
    forecasts["fixed"] = fixed
    pub = {"alone": level0, "assisted": level0}
    last = {"alone": 0, "assisted": 0}  # week of the previous decision on each line
    alpha_override: float | None = None
    reviewed_gap = 0.0
    followup_increase = max(1.0, thr / 2)  # percentage points
    sq_errors = {k: [] for k in LINES}
    rows, decisions = [], []

    for i in range(n):
        forecasts["agent"][i] = tracked[i]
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
            choice = decide(i, prompt)
            if choice is None:
                return {"config": config, "rows": rows, "pending": prompt, "summary": None}
            action, custom_forecast, new_alpha = _parse_choice(choice)
            if action == "adjust":
                pub["assisted"] = tracked[i]
            elif action == "custom":
                pub["assisted"] = custom_forecast
            if new_alpha is not None:
                alpha_override = new_alpha
            # Hold and a custom amount leave a gap to the agent; only a wider gap re-alerts before it closes
            new_gap = abs(tracked[i] - pub["assisted"]) / pub["assisted"] * 100
            reviewed_gap = new_gap if new_gap > thr else 0.0
            last["assisted"] = i
            assisted_decision = {
                "kind": kind, "reason": reason, "action": action,
                "rule_advice": prompt["rule_advice"], "drift_pct": prompt["drift_pct"],
                "published": round(float(pub["assisted"]), 2),
                **({"alpha": new_alpha} if new_alpha is not None else {}),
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

        # Advance the model for week i + 1 using only sales observed through week i (zero lookahead)
        if i < n - 1:
            if i >= e and alpha_override is not None:
                next_level = alpha_override * actual[i] + (1 - alpha_override) * tracked[i]
                tracked[i + 1] = next_level
                if feedback_state is not None and agent_model is not None:
                    feedback_state = {**feedback_state, "level": float(next_level), "alpha": alpha_override}
                    agent_model[i + 1] = {
                        "base_alpha": alpha, "alpha": alpha_override, "reason": "manual_override",
                        "scored_weeks": feedback_state.get("scored_weeks", 0),
                        "scores": feedback_state.get("scores", []),
                    }
            elif i >= e:
                if adaptive_alpha and feedback_graph is not None and feedback_state is not None and agent_model is not None:
                    feedback_state = feedback_graph.invoke({**feedback_state, "actual": float(actual[i])})
                    tracked[i + 1] = feedback_state["level"]
                    agent_model[i + 1] = {
                        "base_alpha": alpha, "alpha": feedback_state["alpha"], "reason": feedback_state["reason"],
                        "scored_weeks": feedback_state["scored_weeks"], "scores": feedback_state["scores"],
                    }
                else:
                    tracked[i + 1] = alpha * actual[i] + (1 - alpha) * tracked[i]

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

"""Deterministic weekly forecasting agent: score past predictions, choose alpha, forecast."""

from math import isfinite, sqrt
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

ERROR_WINDOW = 4
ALPHA_CANDIDATES = (0.1, 0.3, 0.5, 0.7, 0.9)


class Candidate(TypedDict):
    alpha: float
    level: float
    errors: list[float]


class AlphaScore(TypedDict):
    alpha: float
    rmse: float


class FeedbackState(TypedDict, total=False):
    actual: float
    level: float
    base_alpha: float
    alpha: float
    candidates: list[Candidate]
    scores: list[AlphaScore]
    scored_weeks: int
    reason: str


@tool
def score_alpha_candidates(actual: float, candidates: list[Candidate]) -> dict:
    """Score each candidate's previously made prediction, then update it with observed sales.

    Only the most recent four squared errors are retained. Updated candidate levels are predictions
    for next week; they are not scored until that week's sales become available.
    """
    if not isfinite(actual) or actual < 0:
        raise ValueError("Observed sales must be finite and non-negative.")
    if not candidates:
        raise ValueError("At least one alpha candidate is required.")
    updated: list[Candidate] = []
    scores: list[AlphaScore] = []
    for candidate in candidates:
        alpha, level = candidate["alpha"], candidate["level"]
        errors = [*candidate["errors"], (actual - level) ** 2][-ERROR_WINDOW:]
        updated.append({
            "alpha": alpha,
            "level": alpha * actual + (1 - alpha) * level,
            "errors": errors,
        })
        scores.append({"alpha": alpha, "rmse": sqrt(sum(errors) / len(errors))})
    return {"candidates": updated, "scores": scores, "scored_weeks": len(updated[0]["errors"])}


@tool
def forecast_with_alpha(actual: float, level: float, alpha: float) -> float:
    """Use observed sales and the selected alpha to forecast next week's sales."""
    if not isfinite(alpha) or not 0 < alpha <= 1:
        raise ValueError("Alpha must be finite and in (0, 1].")
    if not all(isfinite(value) and value >= 0 for value in (actual, level)):
        raise ValueError("Sales and forecast level must be finite and non-negative.")
    return alpha * actual + (1 - alpha) * level


def initial_feedback_state(base_alpha: float, level: float) -> FeedbackState:
    if not isfinite(base_alpha) or not 0 < base_alpha <= 1:
        raise ValueError("Base alpha must be finite and in (0, 1].")
    if not isfinite(level) or level < 0:
        raise ValueError("Initial forecast level must be finite and non-negative.")
    return {
        "level": level,
        "alpha": base_alpha,
        "base_alpha": base_alpha,
        "candidates": [
            {"alpha": alpha, "level": level, "errors": []}
            for alpha in sorted({base_alpha, *ALPHA_CANDIDATES})
        ],
    }


def score_node(state: FeedbackState) -> dict:
    return score_alpha_candidates.invoke({"actual": state["actual"], "candidates": state["candidates"]})


def select_alpha_node(state: FeedbackState) -> dict:
    # Keep the previous alpha on equal scores instead of changing it without evidence.
    best = min(state["scores"], key=lambda score: (score["rmse"], abs(score["alpha"] - state["alpha"])))
    return {
        "alpha": best["alpha"],
        "reason": "warming_up" if state["scored_weeks"] == 1 else "recent_error",
    }


def forecast_node(state: FeedbackState) -> dict:
    return {"level": forecast_with_alpha.invoke({
        "actual": state["actual"], "level": state["level"], "alpha": state["alpha"],
    })}


def build_feedback_graph():
    """Compile a one-week graph; its caller carries state between observed weeks."""
    builder = StateGraph(FeedbackState)
    builder.add_node("score_candidates", score_node)
    builder.add_node("select_alpha", select_alpha_node)
    builder.add_node("forecast", forecast_node)
    builder.add_edge(START, "score_candidates")
    builder.add_edge("score_candidates", "select_alpha")
    builder.add_edge("select_alpha", "forecast")
    builder.add_edge("forecast", END)
    return builder.compile()

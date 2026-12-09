"""Live-demo replay endpoints: the agent runs on its own, a human decides for the assisted consultant.

Stateless: the browser sends the decisions made so far; the backend replays from the start and
returns every week before the next undecided prompt (see analysis/replay.py). The prompt can include
forecasts for the upcoming week, but not its actual sales. Needs the `analysis` dependency group (pandas).
`/ai-suggestion` replays the same way, then asks the LLM advisor (agentic/advisor.py) about the pending prompt.
"""

import logging
import os
import re
from functools import partial
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from api.data_source import mongo_database, read_news, read_procedures, read_results, read_weather, weekly_actuals

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/replay", tags=["replay"])

MAX_THRESHOLD_PCT = 100.0
MAX_SEED = 10_000
DECISION_ITEM = r"\d{1,3}:(?:[ah]|c\d{1,9})(?:@(?:100|[1-9]\d?))?"
DECISIONS_PATTERN = re.compile(rf"^{DECISION_ITEM}(,{DECISION_ITEM}){{0,99}}$")
MAX_DECISIONS_LENGTH = 2000  # 100 decisions, each up to "999:c999999999@100"
ACTION_BY_CODE = {"a": "adjust", "h": "hold"}


def parse_decisions(raw: str) -> dict[int, str | dict]:
    """Parse "16:a,20:h@70,24:c45000@50" into per-week choices.

    Empty means no decisions yet. `c` publishes a set forecast amount (whole sales units), and an optional
    `@<pct>` (1..100) overrides the forecasting model's alpha parameter (0.01..1.00) from that week onward.
    """
    if not raw:
        return {}
    if not DECISIONS_PATTERN.match(raw):
        raise HTTPException(
            422,
            "decisions must look like '16:a,20:h@70,24:c45000@50' (a = adjust, h = hold, c = set forecast, @ = alpha %).",
        )
    pairs = [item.split(":") for item in raw.split(",")]
    decisions: dict[int, str | dict] = {}
    for week_str, code in pairs:
        if "@" in code:
            action_code, alpha_str = code.split("@", 1)
            alpha_val = round(int(alpha_str) / 100, 2)
        else:
            action_code, alpha_val = code, None
        if action_code.startswith("c"):
            choice: str | dict = {"action": "custom", "forecast": float(action_code[1:])}
            if alpha_val is not None:
                choice["alpha"] = alpha_val
        elif alpha_val is not None:
            choice = {"action": ACTION_BY_CODE[action_code], "alpha": alpha_val}
        else:
            choice = ACTION_BY_CODE[action_code]
        decisions[int(week_str)] = choice
    if len(decisions) != len(pairs):
        raise HTTPException(422, "decisions repeat a week.")
    if any(isinstance(d, dict) and "forecast" in d and d["forecast"] <= 0 for d in decisions.values()):
        raise HTTPException(422, "a set forecast must be positive.")
    return decisions


def _replay(store_id: int, decisions: str, threshold: float | None, jitter_seed: int, metric: str, forecast_mode: str):
    """Run the replay for the given settings; returns (replay result, the store's weekly rows, its event)."""
    try:
        import pandas as pd

        from analysis.events import with_windows
        from analysis.replay import run_replay
    except ImportError:
        raise HTTPException(503, "The replay needs the analysis dependency group (pandas).")

    if forecast_mode == "adaptive":
        try:
            from agentic.feedback import build_feedback_graph
        except ImportError as exc:
            raise HTTPException(503, "Adaptive forecasting needs the agentic dependency group (LangGraph).") from exc

    baseline = read_results("baseline")  # which stores and event dates exist
    if store_id not in baseline:
        raise HTTPException(404, f"No results for store {store_id}.")
    event = with_windows(
        pd.DataFrame({"Store": [store_id], "CompetitionOpenDate": [pd.Timestamp(baseline[store_id]["event_date"])]})
    ).iloc[0]
    weekly = weekly_actuals()
    store_weekly = weekly[weekly["Store"] == store_id]

    given, used = parse_decisions(decisions), set()

    def decide(week: int, _prompt: dict):
        if week in given:
            used.add(week)
        return given.get(week)

    try:
        result = run_replay(
            store_weekly[["WeekStart", "Sales", "OpenDays"]], event, decide, threshold=threshold, metric=metric,
            seed=jitter_seed, adaptive_alpha=forecast_mode == "adaptive",
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if used != set(given):
        raise HTTPException(422, f"decisions for weeks {sorted(set(given) - used)} do not match any prompt.")
    return result, store_weekly, event


@router.get("")
def get_replay(
    store_id: int,
    decisions: str = Query("", max_length=MAX_DECISIONS_LENGTH),
    threshold: float | None = Query(None, ge=0, le=MAX_THRESHOLD_PCT),
    jitter_seed: int = Query(0, ge=0, le=MAX_SEED),
    metric: Literal["mape", "bias"] = "mape",
    forecast_mode: Literal["fixed", "adaptive"] = "fixed",
):
    """Weeks revealed so far, the five forecast lines, running error, and the prompt awaiting a decision."""
    result, _, _ = _replay(store_id, decisions, threshold, jitter_seed, metric, forecast_mode)
    return result


@router.get("/ai-suggestion")
def get_ai_suggestion(
    store_id: int,
    decisions: str = Query("", max_length=MAX_DECISIONS_LENGTH),
    threshold: float | None = Query(None, ge=0, le=MAX_THRESHOLD_PCT),
    jitter_seed: int = Query(0, ge=0, le=MAX_SEED),
    metric: Literal["mape", "bias"] = "mape",
    forecast_mode: Literal["fixed", "adaptive"] = "fixed",
):
    """The LLM advisor's second opinion on the pending decision: Adjust or Hold, the amount, and its reasons."""
    try:
        from agentic.advisor import AdvisorAnswerError, run_advisor
        from agentic.checkpoint_reader import resolve_advisor_checkpointer
        from agentic.llm import LLMNotConfiguredError, build_chat_model
        from analysis.replay import forecast_model_context
    except ImportError as exc:
        raise HTTPException(503, "AI suggestions need the agentic dependency group (LangGraph).") from exc
    try:
        model = build_chat_model()
    except LLMNotConfiguredError as exc:
        raise HTTPException(503, str(exc)) from exc

    result, store_weekly, event = _replay(store_id, decisions, threshold, jitter_seed, metric, forecast_mode)
    pending = result["pending"]
    if pending is None:
        raise HTTPException(409, "There is no pending decision to review.")
    # The model's starting level and event week stay server-side; the browser never receives them
    context = forecast_model_context(store_weekly[["WeekStart", "Sales", "OpenDays"]], event)
    # With DATA_SOURCE=mongo, runs save to advisor_checkpoints; locally, fall back to the session memory saver
    checkpointer, _ = resolve_advisor_checkpointer(mongo_database())
    procedures = read_procedures()
    run_info = {"store_id": store_id, "model": os.environ["LLM_MODEL"], "forecast_mode": forecast_mode, "decisions": decisions}
    try:
        suggestion = run_advisor(
            model, store_weekly, pending, context,
            read_news=partial(read_news, store_id), read_weather=partial(read_weather, store_id),
            checkpointer=checkpointer, run_info=run_info, procedures=procedures,
        )
    except AdvisorAnswerError as exc:
        logger.warning("Unusable AI suggestion for store %s, week %s: %s", store_id, pending["week_index"], exc)
        raise HTTPException(502, "The AI agent's answer was not usable. Try again.") from exc
    except Exception:
        logger.exception("The AI advisor failed for store %s, week %s", store_id, pending["week_index"])
        raise HTTPException(502, "The AI agent could not produce a suggestion. Check the LLM settings and try again.")
    return {
        **suggestion,
        "model": os.environ["LLM_MODEL"],
        "week_index": pending["week_index"],
        "base_alpha": round(context["base_alpha"], 2),
    }

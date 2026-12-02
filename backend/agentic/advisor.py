"""AI second opinion for the live demo: a LangGraph agent that reviews one pending decision.

The rules-based agent decides when to prompt the planner and what Adjust would publish. This agent
gets the same decision and read-only tools, then recommends Hold, or Adjust with an amount of its own:
the forecasting agent's number, another alpha's forecast from compare_alphas, or a figure justified by
promotions or holidays. It is advisory: the planner chooses whether to use it.

Graph: agent <-> tools for at most MAX_TOOL_ROUNDS, then respond (structured output). Sales history,
alpha comparisons, news and weather stop before the decision week; promotions and holidays are planned
in advance, so they can also look a few weeks ahead. News and weather are read with a cutoff fixed to the
decision week's start: the model only chooses how far back to look.

With a checkpointer, every step of a run is saved under its own thread: the system prompt, the question,
each model turn and tool call, each tool result, and the final suggestion. In MongoDB these go to
ADVISOR_CHECKPOINT_COLLECTION and ADVISOR_CHECKPOINT_WRITES_COLLECTION, apart from the forecasting graph's.
"""

import logging
import math
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import uuid4

import pandas as pd
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)

ADVISOR_CHECKPOINT_COLLECTION = "advisor_checkpoints"
ADVISOR_CHECKPOINT_WRITES_COLLECTION = "advisor_checkpoint_writes"

MAX_TOOL_ROUNDS = 4
MAX_HISTORY_WEEKS = 26
MAX_LOOKBACK_WEEKS = 8
MAX_LOOKAHEAD_WEEKS = 4
MAX_FACTORS = 4
MAX_ALPHAS = 8
DEFAULT_ALPHAS = (0.1, 0.3, 0.5, 0.7, 0.9)
MAX_SCORED_WEEKS = 8
MAX_CHANGE_PCT = 50  # an amount further than this from the published forecast is rejected as unusable
DEFAULT_NEWS_DAYS = 28
MAX_NEWS_DAYS = 90
DEFAULT_WEATHER_WEEKS = 4
MAX_WEATHER_WEEKS = 12

NewsCategory = Literal["competitor", "local_event", "local_business", "roadworks", "chain", "store_ops"]
# Readers for one store, e.g. functools.partial(api.data_source.read_news, store_id)
NewsReader = Callable[..., list[dict]]
WeatherReader = Callable[..., list[dict]]

SYSTEM_PROMPT = (
    "You give a second opinion on one weekly sales-forecast decision for a retail store. The planner "
    "can Hold (keep the current published forecast) or Adjust (publish a new forecast for next week). "
    "If you recommend Adjust, choose the amount: the forecasting agent's forecast, or a different one. "
    "Start with get_rules_agent_assessment, then check recent sales and whether promotions or holidays "
    "explain recent or upcoming changes. Check get_news and get_weather for local events that could "
    "explain a change; a single news item is a lead, not proof, so weigh it against the sales. When you "
    "rely on a news item, name its week (for example 'week 9'); news and weather are simulated for this "
    "demo, so say so briefly. Use compare_alphas to see how the same forecasting model would "
    "forecast next week if it weighted recent sales more (higher alpha) or less (lower alpha), and how "
    "each alpha has performed recently. Look for what simple rules can miss: short or holiday weeks, "
    "promotion weeks, and a sustained trend versus a one-off week. Base every number on tool results; "
    "never invent numbers."
)
RESPOND_INSTRUCTION = (
    "Give your recommendation now: adjust or hold; for adjust, the forecast to publish for next week in "
    "sales units, and the alpha behind it if it came from compare_alphas; your confidence; a rationale "
    "of at most three plain-language sentences for a planner without a technical background; and up to "
    "four short factors you considered."
)
TRIGGER_TEXT = {
    ("review", "scheduled"): "a scheduled monthly review",
    ("alert", "agent_flag"): "an alarm: the forecasting agent's event check found a change at this store",
    ("alert", "agent_gap"): "an alarm: the forecasting agent's forecast moved away from the published one",
}


class AdvisorAnswerError(ValueError):
    """The model's answer can't be shown, e.g. its forecast is missing or implausible."""


class Suggestion(BaseModel):
    """The AI agent's second opinion on a pending forecast decision."""

    recommendation: Literal["adjust", "hold"] = Field(
        description="adjust publishes the forecast below; hold keeps the current published forecast."
    )
    forecast: float | None = Field(
        default=None,
        description="For adjust: the forecast to publish for next week, in sales units. Omit for hold.",
    )
    alpha: float | None = Field(
        default=None, description="The alpha from compare_alphas behind the forecast, if any; otherwise omit."
    )
    confidence: Literal["low", "medium", "high"]
    rationale: str = Field(description="At most three plain-language sentences.")
    factors: list[str] = Field(default_factory=list, description="Up to four short evidence items.")


class AdvisorState(MessagesState):
    tool_rounds: int
    suggestion: dict


def _week_rows(frame: pd.DataFrame, columns: dict[str, str]) -> list[dict]:
    return [
        {
            "week_start": row.WeekStart.date().isoformat(),
            **{name: int(round(float(getattr(row, col)))) for name, col in columns.items()},
        }
        for row in frame.itertuples()
    ]


def _alpha_paths(context: dict, week_index: int, alphas: list[float]) -> dict[float, list[float]]:
    """Forecast for each week up to the decision week, per alpha, using only weeks before the decision.

    Same model as the forecasting agent: the pre-event level, updated with each week's sales from the
    event week on. Before the event, every alpha gives the same forecast.
    """
    observed = context["actual"][:week_index]
    event_week, paths = context["event_week"], {}
    for alpha in alphas:
        level, forecasts = context["level0"], []
        for week in range(week_index + 1):
            forecasts.append(level)
            if event_week <= week < week_index:
                level = alpha * observed[week] + (1 - alpha) * level
        paths[alpha] = forecasts
    return paths


def make_advisor_tools(
    weekly: pd.DataFrame,
    prompt: dict,
    context: dict | None = None,
    read_news: NewsReader | None = None,
    read_weather: WeatherReader | None = None,
) -> list[BaseTool]:
    """Read-only tools over one store's data, bounded by the pending decision's week.

    `context` (from analysis.replay.forecast_model_context) enables compare_alphas; `read_news` and
    `read_weather` (bound to the store) enable get_news and get_weather.
    """
    decision_week = pd.Timestamp(prompt["week_start"])
    weekly = weekly.sort_values("WeekStart")
    past = weekly[weekly["WeekStart"] < decision_week]
    ahead = weekly[weekly["WeekStart"] >= decision_week]

    def calendar(columns: dict[str, str], weeks_back: int, weeks_ahead: int, label: str) -> dict:
        if not set(columns.values()) <= set(weekly.columns):
            return {"available": False, "reason": f"{label} are not in the current data source."}
        back = past.tail(max(0, min(int(weeks_back), MAX_LOOKBACK_WEEKS)))
        upcoming = ahead.head(max(0, min(int(weeks_ahead), MAX_LOOKAHEAD_WEEKS)))
        return {"recent_weeks": _week_rows(back, columns), "upcoming_weeks": _week_rows(upcoming, columns)}

    @tool
    def get_rules_agent_assessment() -> dict:
        """The decision being reviewed: what triggered it, the current and suggested forecasts, how far
        off the published forecast has been, and what the rules-based agent advises."""
        assessment = {
            "decision_week_start": prompt["week_start"],
            "trigger": TRIGGER_TEXT.get((prompt["kind"], prompt["reason"]), prompt["kind"]),
            "published_forecast": prompt["published"],
            "forecasting_agent_forecast": prompt["agent_forecast"],
            "change_if_adjusted_pct": prompt["change_pct_if_adjusted"],
            "recent_miss_pct": prompt["drift_pct"],
            "miss_measure": "average miss" if prompt["metric"] == "mape" else "average lean (bias)",
            "rule_threshold_pct": prompt["threshold_pct"],
            "rule_advice": prompt["rule_advice"],
            "weeks_since_last_decision": prompt["weeks_since_last"],
            "event_check_flagged_change": prompt["agent_flagged"],
        }
        if "agent_model" in prompt:
            model = prompt["agent_model"]
            assessment["forecasting_agent_alpha"] = {"selected": model["alpha"], "store_usual": model["base_alpha"]}
        return assessment

    @tool
    def get_sales_history(weeks: int = 12) -> dict:
        """Weekly sales and open days for the most recent weeks before the decision, oldest first."""
        rows = past.tail(max(1, min(int(weeks), MAX_HISTORY_WEEKS)))
        return {"weeks": _week_rows(rows, {"sales": "Sales", "open_days": "OpenDays"})}

    @tool
    def get_promotions(weeks_back: int = 4, weeks_ahead: int = 2) -> dict:
        """Promotion days per week for recent weeks and planned upcoming weeks, including the decision week."""
        return calendar({"promotion_days": "PromoDays"}, weeks_back, weeks_ahead, "Promotions")

    @tool
    def get_holidays(weeks_back: int = 4, weeks_ahead: int = 2) -> dict:
        """State and school holiday days per week for recent and upcoming weeks, including the decision week."""
        columns = {"state_holiday_days": "StateHolidayDays", "school_holiday_days": "SchoolHolidayDays"}
        return calendar(columns, weeks_back, weeks_ahead, "Holidays")

    tools = [
        get_rules_agent_assessment, get_sales_history, get_promotions, get_holidays,
        *_context_tools(prompt, read_news, read_weather),
    ]
    if context is None:
        return tools

    week_index = prompt["week_index"]
    # Copy only the observed weeks into the tool, so it can't reach the decision week's sales
    known = {**context, "actual": list(context["actual"][:week_index])}

    @tool
    def compare_alphas(alphas: list[float] | None = None) -> dict:
        """Next week's forecast from the forecasting model with different alphas, and each alpha's recent
        average miss. Higher alpha weights recent sales more and reacts faster; lower alpha smooths more.
        Defaults to 0.1, 0.3, 0.5, 0.7, 0.9 and the store's usual alpha."""
        requested = alphas or [*DEFAULT_ALPHAS, known["base_alpha"]]
        valid = sorted({round(float(a), 2) for a in requested if 0 < float(a) <= 1})[:MAX_ALPHAS]
        if not valid:
            return {"error": "Alphas must be between 0 (exclusive) and 1."}
        paths = _alpha_paths(known, week_index, valid)
        scored = [w for w in range(known["event_week"] + 1, week_index) if known["actual"][w] > 0][-MAX_SCORED_WEEKS:]
        candidates = []
        for alpha, forecasts in paths.items():
            misses = [abs(known["actual"][w] - forecasts[w]) / known["actual"][w] * 100 for w in scored]
            candidates.append({
                "alpha": alpha,
                "next_week_forecast": round(forecasts[week_index]),
                "recent_average_miss_pct": round(sum(misses) / len(misses), 1) if misses else None,
            })
        note = None
        if week_index <= known["event_week"]:
            note = "The model hasn't started updating yet, so every alpha gives the same forecast."
        elif not scored:
            note = "No weeks have been forecast since the model started updating, so there is no recent miss yet."
        return {
            "store_usual_alpha": round(known["base_alpha"], 2),
            "weeks_scored": len(scored),
            "candidates": candidates,
            **({"note": note} if note else {}),
        }

    return [*tools, compare_alphas]


def _context_tools(prompt: dict, read_news: NewsReader | None, read_weather: WeatherReader | None) -> list[BaseTool]:
    """get_news and get_weather. The cutoff is the decision week's start, fixed here rather than taken as a tool
    argument, so the model can choose how far back to look but never see the decision week or later."""
    before = datetime.fromisoformat(prompt["week_start"])
    decision_week = prompt["week_index"] + 1  # 1-based, as the demo labels weeks

    def demo_week(day: datetime) -> str:
        weeks_back = -(-(before - day).days // 7)  # any day of the week before the decision is one week back
        return f"week {decision_week - weeks_back}"

    tools = []
    if read_news is not None:

        @tool
        def get_news(days_back: int = DEFAULT_NEWS_DAYS, category: NewsCategory | None = None) -> dict:
            """Local news for the store's area published before the decision week, newest first (at most 10
            items), optionally for one category. Each item has the demo week it appeared in. Simulated demo data."""
            days = max(1, min(int(days_back), MAX_NEWS_DAYS))
            items = read_news(before=before, days_back=days, category=category)
            if not items:
                return {"count": 0, "note": f"No news in the {days} days before the decision week."}
            return {
                "count": len(items),
                "items": [
                    {
                        "week": demo_week(item["published_at"]),
                        "published": item["published_at"].date().isoformat(),
                        "category": item["category"],
                        "headline": item["headline"],
                        "summary": item["summary"],
                        **({"distance_m": item["distance_m"]} if "distance_m" in item else {}),
                        "synthetic": item.get("synthetic", True),
                    }
                    for item in items
                ],
            }

        tools.append(get_news)

    if read_weather is not None:

        @tool
        def get_weather(weeks_back: int = DEFAULT_WEATHER_WEEKS) -> dict:
            """Weekly weather before the decision week, newest first: average temperature (°C), days with rain,
            and a condition (typical, heatwave, cold_snap, storm, heavy_rain). Simulated demo data."""
            weeks = max(1, min(int(weeks_back), MAX_WEATHER_WEEKS))
            rows = read_weather(before=before, weeks_back=weeks)
            return {
                "weeks": [
                    {
                        "week": demo_week(row["week_start"]),
                        "week_start": row["week_start"].date().isoformat(),
                        "avg_temp_c": row["avg_temp_c"],
                        "rain_days": row["rain_days"],
                        "condition": row["condition"],
                    }
                    for row in rows
                ],
                "synthetic": True,
            }

        tools.append(get_weather)
    return tools


class BestEffortWrites:
    """Checkpoint-saver mixin: if the database refuses a write (e.g. a read-only user), log it once and let the
    run finish unsaved instead of failing the suggestion. `failed` tells the caller afterwards."""

    failed = False

    def put(self, config, checkpoint, metadata, new_versions):
        if not self.failed:
            try:
                return super().put(config, checkpoint, metadata, new_versions)
            except PyMongoError as exc:
                self._give_up(exc)
        configurable = config["configurable"]
        return {
            "configurable": {
                "thread_id": configurable["thread_id"],
                "checkpoint_ns": configurable.get("checkpoint_ns", ""),
                "checkpoint_id": checkpoint["id"],
            }
        }

    def put_writes(self, config, writes, task_id, task_path=""):
        if self.failed:
            return
        try:
            super().put_writes(config, writes, task_id, task_path)
        except PyMongoError as exc:
            self._give_up(exc)

    def _give_up(self, exc: PyMongoError) -> None:
        logger.warning("Could not save the AI agent's checkpoints, so this run isn't saved: %s", exc)
        self.failed = True


class BestEffortMongoDBSaver(BestEffortWrites, MongoDBSaver):
    """MongoDBSaver whose refused writes don't fail the run."""


def build_advisor_checkpointer(client: MongoClient, db_name: str) -> BaseCheckpointSaver | None:
    """Saver for advisor runs in their own collections, or None (runs aren't saved) if it can't be set up."""
    try:
        return BestEffortMongoDBSaver(
            client,
            db_name=db_name,
            checkpoint_collection_name=ADVISOR_CHECKPOINT_COLLECTION,
            writes_collection_name=ADVISOR_CHECKPOINT_WRITES_COLLECTION,
        )
    except PyMongoError as exc:  # creating the collections' indexes needs write access
        logger.warning("AI agent runs won't be saved: could not set up '%s': %s", ADVISOR_CHECKPOINT_COLLECTION, exc)
        return None


def build_advisor_graph(model: BaseChatModel, tools: list[BaseTool], checkpointer: BaseCheckpointSaver | None = None):
    """agent <-> tools until the agent stops calling tools or reaches MAX_TOOL_ROUNDS, then respond.

    The system prompt is the first message in the state, so a checkpointed run records exactly what the model saw.
    """
    model_with_tools = model.bind_tools(tools)
    structured = model.with_structured_output(Suggestion, method="function_calling")

    def agent(state: AdvisorState) -> dict:
        response = model_with_tools.invoke(state["messages"])
        return {"messages": [response], "tool_rounds": state["tool_rounds"] + bool(response.tool_calls)}

    def route_after_agent(state: AdvisorState) -> str:
        last = state["messages"][-1]
        wants_tools = isinstance(last, AIMessage) and bool(last.tool_calls)
        return "tools" if wants_tools and state["tool_rounds"] <= MAX_TOOL_ROUNDS else "respond"

    def respond(state: AdvisorState) -> dict:
        messages = state["messages"]
        # Past the round limit the last message can request tools that never ran; models reject that history.
        if isinstance(messages[-1], AIMessage) and messages[-1].tool_calls:
            messages = messages[:-1]
        suggestion = structured.invoke([*messages, HumanMessage(RESPOND_INSTRUCTION)])
        return {"suggestion": suggestion.model_dump()}

    builder = StateGraph(AdvisorState)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("respond", respond)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", route_after_agent, ["tools", "respond"])
    builder.add_edge("tools", "agent")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer)


def _usable_suggestion(suggestion: dict, prompt: dict) -> dict:
    """Fill in the amount each recommendation publishes and reject amounts that can't be right.

    Hold always publishes the current forecast. Adjust without an amount means the forecasting agent's.
    """
    published = float(prompt["published"])
    alpha = suggestion.get("alpha")
    if suggestion["recommendation"] == "hold":
        return {**suggestion, "forecast": round(published), "alpha": None}

    forecast = suggestion.get("forecast")
    forecast = float(prompt["agent_forecast"]) if forecast is None else float(forecast)
    if not math.isfinite(forecast) or forecast <= 0:
        raise AdvisorAnswerError("The suggested forecast must be a positive number.")
    if abs(forecast / published - 1) * 100 > MAX_CHANGE_PCT:
        raise AdvisorAnswerError(f"The suggested forecast is more than {MAX_CHANGE_PCT}% from the published one.")
    valid_alpha = alpha is not None and math.isfinite(alpha) and 0 < alpha <= 1
    return {**suggestion, "forecast": round(forecast), "alpha": round(alpha, 2) if valid_alpha else None}


def run_advisor(
    model: BaseChatModel,
    weekly: pd.DataFrame,
    prompt: dict,
    context: dict | None = None,
    read_news: NewsReader | None = None,
    read_weather: WeatherReader | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    run_info: dict | None = None,
) -> dict:
    """Second opinion on the pending prompt: recommendation, forecast, alpha, confidence, rationale,
    factors, and tools used. Raises AdvisorAnswerError if the model's amount can't be used.

    With a checkpointer, every step is saved under a new thread whose metadata holds `run_info` (plain values such
    as store_id and model) and the decision week. Its ID is returned as checkpoint_thread_id; None if not saved.
    """
    tools = make_advisor_tools(weekly, prompt, context, read_news, read_weather)
    graph = build_advisor_graph(model, tools, checkpointer)
    trigger = TRIGGER_TEXT.get((prompt["kind"], prompt["reason"]), prompt["kind"])
    question = (
        f"The forecast for the week of {prompt['week_start']} is up for {trigger}. Should the planner Hold, "
        "or Adjust, and to what amount?"
    )
    config = {"recursion_limit": 2 * MAX_TOOL_ROUNDS + 6}
    thread_id = None
    if checkpointer is not None:
        info = run_info or {}
        decision_week = prompt["week_index"] + 1
        thread_id = f"advisor-{info.get('store_id', 'store')}-week{decision_week}-{uuid4().hex[:12]}"
        config["configurable"] = {"thread_id": thread_id}
        config["metadata"] = {
            **info, "decision_week": decision_week, "decision_week_start": prompt["week_start"], "trigger": trigger,
        }
    state = graph.invoke(
        {"messages": [SystemMessage(SYSTEM_PROMPT), HumanMessage(question)], "tool_rounds": 0}, config
    )
    tools_used = sorted({
        call["name"] for message in state["messages"] if isinstance(message, AIMessage) for call in message.tool_calls
    })
    suggestion = _usable_suggestion(state["suggestion"], prompt)
    saved = thread_id is not None and not getattr(checkpointer, "failed", False)
    return {
        **suggestion,
        "factors": suggestion["factors"][:MAX_FACTORS],
        "tools_used": tools_used,
        "checkpoint_thread_id": thread_id if saved else None,
    }

"""Live-demo replay endpoint: the agent runs on its own, a human decides for the assisted consultant.

Stateless: the browser sends the decisions made so far; the backend replays from the start and
returns every week before the next undecided prompt (see analysis/replay.py). The prompt can include
forecasts for the upcoming week, but not its actual sales. Needs the `analysis` dependency group (pandas).
"""

import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from api.data_source import read_results, weekly_actuals

router = APIRouter(prefix="/replay", tags=["replay"])

MAX_THRESHOLD_PCT = 100.0
MAX_SEED = 10_000
DECISIONS_PATTERN = re.compile(r"^\d{1,3}:[ah](,\d{1,3}:[ah]){0,99}$")
ACTION_BY_CODE = {"a": "adjust", "h": "hold"}


def parse_decisions(raw: str) -> dict[int, str]:
    """Parse "16:a,20:h" into {16: "adjust", 20: "hold"}; empty means no decisions yet."""
    if not raw:
        return {}
    if not DECISIONS_PATTERN.match(raw):
        raise HTTPException(422, "decisions must look like '16:a,20:h' (a = adjust, h = hold).")
    pairs = [item.split(":") for item in raw.split(",")]
    decisions = {int(week): ACTION_BY_CODE[code] for week, code in pairs}
    if len(decisions) != len(pairs):
        raise HTTPException(422, "decisions repeat a week.")
    return decisions


@router.get("")
def get_replay(
    store_id: int,
    decisions: str = Query("", max_length=600),
    threshold: float | None = Query(None, ge=0, le=MAX_THRESHOLD_PCT),
    jitter_seed: int = Query(0, ge=0, le=MAX_SEED),
    metric: Literal["mape", "bias"] = "mape",
    forecast_mode: Literal["fixed", "adaptive"] = "fixed",
):
    """Weeks revealed so far, the five forecast lines, running error, and the prompt awaiting a decision."""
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
    store_weekly = weekly[weekly["Store"] == store_id][["WeekStart", "Sales", "OpenDays"]]

    given, used = parse_decisions(decisions), set()

    def decide(week: int, _prompt: dict):
        if week in given:
            used.add(week)
        return given.get(week)

    try:
        result = run_replay(
            store_weekly, event, decide, threshold=threshold, metric=metric, seed=jitter_seed,
            adaptive_alpha=forecast_mode == "adaptive",
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if used != set(given):
        raise HTTPException(422, f"decisions for weeks {sorted(set(given) - used)} do not match any prompt.")
    return result

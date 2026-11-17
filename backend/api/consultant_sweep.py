"""Live consultant endpoint: re-run the simulated consultant with the caller's threshold / seed / metric.

Calls analysis.consultant.run_consultant directly (the same function the CLI and the sweep use), so
the live numbers are exactly what the scripts would produce. Baseline and agentic are not computed
here: they stay replayed from their results files via /api/forecast/{store_id}.
Needs the `analysis` dependency group (pandas).
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from api.data_source import read_results, read_sweep, weekly_actuals

router = APIRouter(prefix="/consultant-sweep", tags=["consultant-sweep"])

MAX_THRESHOLD_PCT = 100.0
MAX_SEED = 10_000


@router.get("")
def get_consultant_sweep(
    store_id: int,
    threshold: float | None = Query(None, ge=0, le=MAX_THRESHOLD_PCT, description="deviation %; omit for the default rule"),
    jitter_seed: int = Query(0, ge=0, le=MAX_SEED),
    metric: Literal["mape", "bias"] = "mape",
):
    """Consultant result for one store in the shared results format, incl. model.review_log."""
    try:
        import pandas as pd

        from analysis.consultant import run_consultant
        from analysis.events import with_windows
    except ImportError:
        raise HTTPException(503, "The consultant needs the analysis dependency group (pandas).")

    baseline = read_results("baseline")  # also the source of truth for which stores / event dates exist
    if store_id not in baseline:
        raise HTTPException(404, f"No results for store {store_id}.")
    event = with_windows(
        pd.DataFrame({"Store": [store_id], "CompetitionOpenDate": [pd.Timestamp(baseline[store_id]["event_date"])]})
    ).iloc[0]
    weekly = weekly_actuals()
    store_weekly = weekly[weekly["Store"] == store_id][["WeekStart", "Sales", "OpenDays"]]
    try:
        return run_consultant(store_weekly, event, threshold=threshold, metric=metric, seed=jitter_seed)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/curve")
def get_sweep_curve(store_id: int, metric: Literal["mape", "bias"] = "mape"):
    """Precomputed RMSE-vs-threshold curve (min/mean/max across jitter seeds) from scripts.consultant_sweep."""
    match = read_sweep(store_id, metric)
    if match is None:
        raise HTTPException(404, f"No sweep for store {store_id} with metric {metric}.")
    return match

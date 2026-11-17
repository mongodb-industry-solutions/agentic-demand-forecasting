"""Read-only forecast endpoint: baseline and agentic results merged with the store's weekly actuals.

Reads the results written by scripts.baseline_forecast and scripts.agentic_forecast and the weekly
actuals, from local files or MongoDB (see api.data_source). Computes nothing new.
Needs the `analysis` dependency group (pandas) for the weekly actuals.
"""

from fastapi import APIRouter, HTTPException

from api.data_source import read_results, weekly_actuals

router = APIRouter(prefix="/forecast", tags=["forecast"])


def _metrics(result: dict) -> dict:
    return {
        "rmse": result["rmse"],
        "mape": result["mape"],
        "eval_weeks": result["eval_weeks"],
        "normal_weeks": result["normal_weeks"],
    }


@router.get("/{store_id}")
def get_forecast(store_id: int):
    baseline, agentic = read_results("baseline"), read_results("agentic")
    if store_id not in baseline or store_id not in agentic:
        raise HTTPException(404, f"No forecast results for store {store_id}.")
    b, a = baseline[store_id], agentic[store_id]
    if b["event_date"] != a["event_date"]:
        raise HTTPException(500, "Baseline and agentic results disagree on the event date; rerun both.")

    weekly = weekly_actuals()
    rows = weekly[weekly["Store"] == store_id].sort_values("WeekStart")
    base_by_week = {r["week_start"]: r for r in b["series"]}
    agent_by_week = {r["week_start"]: r for r in a["series"]}

    series = []
    for row in rows.itertuples():
        week = row.WeekStart.date().isoformat()
        base, agent = base_by_week.get(week), agent_by_week.get(week)
        actual = float(row.Sales)
        if any(f and f["actual"] != actual for f in (base, agent)):
            raise HTTPException(500, "Results files are out of sync with train.csv; rerun both pipelines.")
        series.append({
            "week_start": week,
            "actual": actual,
            "baseline": base["forecast"] if base else None,  # null before/around the event
            "agentic": agent["forecast"] if agent else None,
        })

    return {
        "store": store_id,
        "event_date": b["event_date"],
        "series": series,
        "metrics": {"baseline": _metrics(b), "agentic": _metrics(a)},
    }

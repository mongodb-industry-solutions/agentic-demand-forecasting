"""Read-only forecast endpoint: baseline and agentic results merged with the store's weekly actuals.

Reads data/outputs/{baseline,agentic}_results.json (written by scripts.baseline_forecast and
scripts.agentic_forecast) and the weekly actuals from data/raw/train.csv. Computes nothing new.
Needs the `analysis` dependency group (pandas) for the weekly actuals.
"""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/forecast", tags=["forecast"])

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "outputs"


def _read_results(pipeline: str) -> dict[int, dict]:
    path = OUT_DIR / f"{pipeline}_results.json"
    if not path.exists():
        raise HTTPException(503, f"{pipeline} results not found; run scripts.{pipeline}_forecast first.")
    return {s["store"]: s for s in json.loads(path.read_text())["stores"]}


@lru_cache(maxsize=1)
def _weekly():
    """Weekly actuals for all stores; loaded once because train.csv is large."""
    try:
        from analysis.data_loader import load_train
        from analysis.metrics import weekly_sales
    except ImportError:
        raise HTTPException(503, "Weekly actuals need the analysis dependency group (pandas).")
    return weekly_sales(load_train())


def _metrics(result: dict) -> dict:
    return {
        "rmse": result["rmse"],
        "mape": result["mape"],
        "eval_weeks": result["eval_weeks"],
        "normal_weeks": result["normal_weeks"],
    }


@router.get("/{store_id}")
def get_forecast(store_id: int):
    baseline, agentic = _read_results("baseline"), _read_results("agentic")
    if store_id not in baseline or store_id not in agentic:
        raise HTTPException(404, f"No forecast results for store {store_id}.")
    b, a = baseline[store_id], agentic[store_id]
    if b["event_date"] != a["event_date"]:
        raise HTTPException(500, "Baseline and agentic results disagree on the event date; rerun both.")

    weekly = _weekly()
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

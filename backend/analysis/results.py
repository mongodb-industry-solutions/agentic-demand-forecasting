"""Shared results file format for baseline and agentic pipelines."""

import json
from datetime import datetime, timezone
from pathlib import Path


def write_results(pipeline: str, store_results: list[dict], out_path: Path) -> Path:
    """Write per-store forecast/actual series and metrics as JSON.

    Contains weekly actuals derived from the Kaggle data: keep it under
    data/outputs/ (gitignored), never commit it.
    """
    payload = {
        "pipeline": pipeline,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "granularity": "weekly",
        "stores": store_results,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))
    return out_path

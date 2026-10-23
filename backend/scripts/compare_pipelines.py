"""Print baseline vs agentic RMSE/MAPE side by side (main and normal weeks).

Reads the two results files written by scripts.baseline_forecast and scripts.agentic_forecast.

Usage (from backend/):
    uv run --group analysis python -m scripts.compare_pipelines
"""

import argparse
import json
from pathlib import Path

from analysis.data_loader import DEFAULT_DATA_DIR

OUT_DIR = DEFAULT_DATA_DIR.parent / "outputs"


def load(path: Path) -> dict[int, dict]:
    if not path.exists():
        raise SystemExit(f"{path} not found. Run the pipeline that writes it first (see data/README.md).")
    return {s["store"]: s for s in json.loads(path.read_text())["stores"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--baseline", type=Path, default=OUT_DIR / "baseline_results.json")
    parser.add_argument("--agentic", type=Path, default=OUT_DIR / "agentic_results.json")
    args = parser.parse_args()

    baseline, agentic = load(args.baseline), load(args.agentic)
    stores = sorted(set(baseline) & set(agentic))
    if not stores:
        raise SystemExit("No stores in common between the two results files.")

    print(f"{'Store':<7}{'Scope':<14}{'Weeks':>6}  {'Baseline RMSE':>14}{'Agentic RMSE':>14}{'Change':>8}"
          f"  {'Baseline MAPE':>14}{'Agentic MAPE':>13}")
    for store in stores:
        b, a = baseline[store], agentic[store]
        if b["eval_window"] != a["eval_window"]:
            raise SystemExit(f"Store {store}: pipelines were scored on different weeks.")
        for scope, bm, am, weeks in (
            ("all weeks", b, a, b["eval_weeks"]),
            ("normal weeks", b["normal_weeks"], a["normal_weeks"], b["normal_weeks"]["weeks"]),
        ):
            change = (am["rmse"] / bm["rmse"] - 1) * 100
            print(f"{store:<7}{scope:<14}{weeks:>6}  {bm['rmse']:>14,.0f}{am['rmse']:>14,.0f}{change:>7.0f}%"
                  f"  {bm['mape']:>13.1f}%{am['mape']:>12.1f}%")


if __name__ == "__main__":
    main()

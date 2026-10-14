"""Print baseline vs agentic vs simulated-consultant RMSE/MAPE side by side (main and normal weeks).

Reads the results files written by scripts.baseline_forecast, scripts.agentic_forecast and
scripts.consultant_forecast.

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
    parser.add_argument("--consultant", type=Path, default=OUT_DIR / "simulated_consultant_results.json")
    args = parser.parse_args()

    names = ("Baseline", "Agentic", "Consultant")
    runs = [load(p) for p in (args.baseline, args.agentic, args.consultant)]
    stores = sorted(set.intersection(*(set(r) for r in runs)))
    if not stores:
        raise SystemExit("No stores in common between the results files.")

    print(f"{'Store':<7}{'Scope':<14}{'Weeks':>6}  " + "".join(f"{n + ' RMSE':>17}" for n in names)
          + "  " + "".join(f"{n + ' MAPE':>17}" for n in names))
    for store in stores:
        b, a, c = (r[store] for r in runs)
        if not (b["eval_window"] == a["eval_window"] == c["eval_window"]):
            raise SystemExit(f"Store {store}: pipelines were scored on different weeks.")
        for scope, parts, weeks in (
            ("all weeks", (b, a, c), b["eval_weeks"]),
            ("normal weeks", (b["normal_weeks"], a["normal_weeks"], c["normal_weeks"]), b["normal_weeks"]["weeks"]),
        ):
            print(f"{store:<7}{scope:<14}{weeks:>6}  " + "".join(f"{m['rmse']:>17,.0f}" for m in parts)
                  + "  " + "".join(f"{m['mape']:>16.1f}%" for m in parts))


if __name__ == "__main__":
    main()

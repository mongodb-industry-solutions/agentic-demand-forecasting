"""Sensitivity sweep for the simulated consultant (MFG-751): how much does the result depend on the knobs?

Runs the consultant over a threshold grid x many jitter seeds, for each deviation metric, and reports, per threshold, the RMSE
min / mean / max across seeds next to the baseline and agentic RMSE and the documented default.
The point is to show the default is not a cherry-picked setting.

Usage (from backend/):
    uv run --group analysis python -m scripts.consultant_sweep [--stores 882 685] [--seeds 30] [--metric mape bias]
"""

import argparse
import json
from pathlib import Path

import numpy as np

from analysis.consultant import DEFAULT_SEED, METRICS, run_consultant
from analysis.data_loader import DEFAULT_DATA_DIR
from scripts.consultant_forecast import SELECTED_STORES, load_inputs

OUT_DIR = DEFAULT_DATA_DIR.parent / "outputs"
THRESHOLDS = [0, 2.5, 5, 7.5, 10, 12.5, 15, 17.5, 20, 25, 30, 35, 40]  # deviation %, shared by both metrics


def reference_rmse(name: str, store: int) -> float | None:
    path = OUT_DIR / f"{name}_results.json"
    if not path.exists():
        return None
    return next((s["rmse"] for s in json.loads(path.read_text())["stores"] if s["store"] == store), None)


def format_reference_rmse(rmse: float | None) -> str:
    return "N/A" if rmse is None else f"{rmse:,.0f}"


def sweep_store(weekly, event, metric: str, seeds: int) -> dict:
    store_weekly = weekly[weekly["Store"] == int(event["Store"])]
    default = [run_consultant(store_weekly, event, metric=metric, seed=s) for s in range(seeds)]
    rows = []
    for threshold in THRESHOLDS:
        rmses = [run_consultant(store_weekly, event, threshold=threshold, metric=metric, seed=s)["rmse"]
                 for s in range(seeds)]
        rows.append({"threshold_pct": threshold, "rmse_min": min(rmses), "rmse_mean": float(np.mean(rmses)),
                     "rmse_max": max(rmses)})
    d = [r["rmse"] for r in default]
    return {
        "store": int(event["Store"]),
        "metric": metric,
        "seeds": seeds,
        "default_threshold_pct": default[0]["model"]["threshold_pct"],
        "default_rmse": {"min": min(d), "mean": float(np.mean(d)), "max": max(d), "seed0": d[DEFAULT_SEED]},
        "baseline_rmse": reference_rmse("baseline", int(event["Store"])),
        "agentic_rmse": reference_rmse("agentic", int(event["Store"])),
        "by_threshold": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out", type=Path, default=OUT_DIR / "consultant_sweep.json")
    parser.add_argument("--stores", type=int, nargs="+", default=SELECTED_STORES)
    parser.add_argument("--seeds", type=int, default=30, help="number of jitter seeds per threshold")
    parser.add_argument("--metric", choices=METRICS, nargs="+", default=list(METRICS))
    args = parser.parse_args()

    weekly, events = load_inputs(args.data_dir, args.stores)
    sweeps = [
        sweep_store(weekly, events[events["Store"] == s].iloc[0], metric, args.seeds)
        for metric in args.metric
        for s in args.stores
    ]

    for sw in sweeps:
        baseline = format_reference_rmse(sw["baseline_rmse"])
        agentic = format_reference_rmse(sw["agentic_rmse"])
        print(f"\nStore {sw['store']} ({sw['metric']}, {sw['seeds']} seeds) | baseline RMSE {baseline}, agentic RMSE {agentic}")
        d = sw["default_rmse"]
        print(f"  default threshold {sw['default_threshold_pct']:.1f}%: RMSE min {d['min']:,.0f} / mean {d['mean']:,.0f} "
              f"/ max {d['max']:,.0f}")
        print(f"  {'threshold %':>12}{'min':>10}{'mean':>10}{'max':>10}")
        for r in sw["by_threshold"]:
            print(f"  {r['threshold_pct']:>12}{r['rmse_min']:>10,.0f}{r['rmse_mean']:>10,.0f}{r['rmse_max']:>10,.0f}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"stores": sweeps}, indent=2))
    print(f"\nWrote {args.out}")


if __name__ == "__main__":
    main()

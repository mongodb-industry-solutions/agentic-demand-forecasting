"""Checks for analysis/consultant.py on synthetic series (no dataset needed).

Run (from backend/): uv run --group analysis --with pytest pytest tests
"""

import json
import sys

import numpy as np
import pandas as pd
import pytest

from analysis.baseline import fit_ses, run_baseline
from analysis.consultant import consultant_forecast, review_offsets, run_consultant
from analysis.events import with_windows
from scripts import consultant_sweep

START = pd.Timestamp("2014-01-06")  # a Monday


def make_series(n_pre=30, n_post=40, shift=0.6, seed=1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sales = np.concatenate([100 + rng.normal(0, 3, n_pre), 100 * shift + rng.normal(0, 3, n_post)])
    weeks = pd.date_range("2013-01-07", periods=n_pre + n_post, freq="7D")
    return pd.DataFrame({"WeekStart": weeks, "Sales": sales, "OpenDays": 6})


def make_event(series: pd.DataFrame, n_pre=30) -> pd.Series:
    # opening in the first week after the pre window; the next month start begins the post window
    opening = series["WeekStart"].iloc[n_pre] - pd.Timedelta(days=3)
    event = with_windows(pd.DataFrame({"Store": [1], "CompetitionOpenDate": [opening]}))
    return event.iloc[0]


def split(series=None):
    series = make_series() if series is None else series
    return series["Sales"].iloc[:30], series["Sales"].iloc[30:].reset_index(drop=True)


def test_same_seed_same_result_and_seeds_vary_timing():
    pre, post = split()
    a = consultant_forecast(pre, post, START, seed=3)
    b = consultant_forecast(pre, post, START, seed=3)
    assert a[0]["review_log"] == b[0]["review_log"] and np.array_equal(a[1], b[1])
    timings = {tuple(r["week_start"] for r in consultant_forecast(pre, post, START, seed=s)[0]["review_log"])
               for s in range(20)}
    assert len(timings) > 1


def test_review_weeks_stay_within_jitter():
    for seed in range(50):
        for k, week, offset in review_offsets(60, 4, 3, seed):
            assert abs(offset) <= 3
            assert (28 * k - 3) // 7 <= week <= (28 * k + 3) // 7


def test_forecast_is_causal():
    """Changing actuals from week W on must not change any forecast before week W."""
    pre, post = split()
    base = consultant_forecast(pre, post, START, seed=2, threshold=5)[1]
    for cut in (8, 15, 25):
        altered = post.copy()
        altered.iloc[cut:] *= 3
        assert np.array_equal(consultant_forecast(pre, altered, START, seed=2, threshold=5)[1][:cut], base[:cut])


def test_huge_threshold_never_adjusts_and_matches_baseline_level():
    series = make_series()
    event = make_event(series)
    res = run_consultant(series, event, threshold=1e9)
    baseline = run_baseline(series.assign(Store=1), event)
    assert res["model"]["adjustments"] == 0
    assert [r["forecast"] for r in res["series"]] == [r["forecast"] for r in baseline["series"]]
    assert res["pipeline"] == "simulated_consultant"


def test_zero_threshold_zero_jitter_adjusts_at_every_clean_review():
    pre, post = split()
    params, forecast = consultant_forecast(pre, post, START, threshold=0, jitter_days=0)
    assert [r["jitter_days"] for r in params["review_log"]] == [0] * params["reviews"]
    assert params["adjustments"] == params["reviews"]
    assert forecast[:4].tolist() == [params["initial_level"]] * 4
    assert forecast[4] != params["initial_level"]  # re-leveled onto the post-shift sales


def test_default_threshold_catches_a_big_shift_and_mostly_holds_on_noise():
    pre, post = split(make_series(shift=0.6))
    log = consultant_forecast(pre, post, START)[0]["review_log"]
    assert log[0]["adjusted"]  # the first review after a 40% drop reacts
    pre, post = split(make_series(shift=1.0))
    params = consultant_forecast(pre, post, START)[0]
    # noise can still occasionally cross a 1.5x-noise gate; that is the documented trade-off
    assert params["adjustments"] <= params["reviews"] // 3


def test_bad_inputs_rejected():
    pre, post = split()
    with pytest.raises(ValueError):
        consultant_forecast(pre, post, START, metric="rmse")
    with pytest.raises(ValueError):
        consultant_forecast(pre, post, START, threshold=-1)


@pytest.mark.parametrize(("baseline_store", "baseline_rmse", "display"), [(1, 1234.5, "1,234"), (2, None, "N/A")])
def test_sweep_writes_results_when_reference_missing(tmp_path, monkeypatch, capsys, baseline_store, baseline_rmse, display):
    series = make_series().assign(Store=1)
    events = make_event(series).to_frame().T
    (tmp_path / "baseline_results.json").write_text(json.dumps({"stores": [{"store": baseline_store, "rmse": 1234.5}]}))
    out = tmp_path / "consultant_sweep.json"
    monkeypatch.setattr(consultant_sweep, "OUT_DIR", tmp_path)
    monkeypatch.setattr(consultant_sweep, "load_inputs", lambda *_: (series, events))
    monkeypatch.setattr(sys, "argv", ["consultant_sweep", "--stores", "1", "--seeds", "1", "--metric", "mape", "--out", str(out)])

    consultant_sweep.main()

    assert f"baseline RMSE {display}, agentic RMSE N/A" in capsys.readouterr().out
    result, = json.loads(out.read_text())["stores"]
    assert result["baseline_rmse"] == baseline_rmse
    assert result["agentic_rmse"] is None
    assert result["by_threshold"]

"""Checks for analysis/replay.py on synthetic series (no dataset needed).

Run (from backend/): uv run --group analysis --with pytest pytest tests
"""

import numpy as np
import pytest

from analysis.replay import LINES, run_replay
from tests.test_consultant import make_event, make_series

WINDOW_START = 17  # series index where the window begins: 29 pre-event weeks - 12


def follow_rule(_week, prompt):
    return prompt["rule_advice"]


def always(action):
    return lambda _week, _prompt: action


def run(series=None, decide=follow_rule, **kwargs):
    series = make_series() if series is None else series
    return run_replay(series, make_event(series), decide, **kwargs)


def drive_like_a_client(policy, series=None, **kwargs):
    """What the browser does: add one decision at a time and re-ask until nothing is pending."""
    series = make_series() if series is None else series
    event, decisions = make_event(series), {}
    while True:
        result = run_replay(series, event, lambda week, _p: decisions.get(week), **kwargs)
        if result["pending"] is None:
            return result
        decisions[result["pending"]["week_index"]] = policy(result["pending"]["week_index"], result["pending"])


def test_stops_at_first_undecided_prompt_and_never_returns_the_future():
    result = run(decide=lambda _w, _p: None)
    assert result["pending"] is not None and result["summary"] is None
    assert len(result["rows"]) == result["pending"]["week_index"]


def test_runs_to_the_end_when_every_prompt_is_decided():
    result = run()
    assert result["pending"] is None
    assert len(result["rows"]) == result["config"]["weeks"]
    assert result["summary"]["scored_weeks"] == sum(r["scored"] for r in result["rows"])
    assert set(result["summary"]["rmse"]) == set(LINES)


def test_incremental_client_loop_matches_a_single_run():
    direct = run(decide=follow_rule, seed=4)
    stepped = drive_like_a_client(follow_rule, seed=4)
    assert direct["rows"] == stepped["rows"] and direct["summary"] == stepped["summary"]


@pytest.mark.parametrize("cut", [20, 28, 36])
def test_replay_is_causal(cut):
    """Changing sales from window week `cut` on must not change anything shown before it."""
    series = make_series()
    altered = series.copy()
    altered.loc[WINDOW_START + cut:, "Sales"] *= 3
    a, b = run(series, seed=2)["rows"], run(altered, seed=2)["rows"]
    assert a[:cut] == b[:cut]


def test_unassisted_consultant_ignores_the_human():
    adjust, hold = run(decide=always("adjust")), run(decide=always("hold"))
    assert [r["alone"] for r in adjust["rows"]] == [r["alone"] for r in hold["rows"]]


def test_assisted_that_never_adjusts_stays_on_the_baseline_level():
    rows = run(decide=always("hold"))["rows"]
    assert {r["assisted"] for r in rows} == {r["baseline"] for r in rows}


def test_agent_flags_the_event_once_and_lines_start_together():
    rows = run()["rows"]
    assert sum(r["agent_flag"] for r in rows) == 1
    first = rows[0]
    assert first["baseline"] == first["agent"] == first["alone"] == first["assisted"]


def test_agent_alert_fires_right_after_the_event_week():
    result = run(decide=lambda _w, p: p["rule_advice"] if p["kind"] == "review" else None)
    pending = result["pending"]
    assert pending["kind"] == "alert" and pending["reason"] == "agent_flag"
    assert pending["agent_flagged"] and pending["week_index"] == 13  # event week 12, first sales visible


@pytest.mark.parametrize(
    ("sales_after_event", "expected_alerts"),
    [
        ([70, 65, 50] + [62.5] * 38, [(13, 15), (14, 25), (15, 37.5)]),
        ([70, 79, 78] + [80] * 38, [(13, 15), (15, 20)]),
    ],
)
def test_agent_can_alert_again_when_gap_widens_after_hold(monkeypatch, sales_after_event, expected_alerts):
    monkeypatch.setattr("analysis.replay.fit_ses", lambda _sales: {"level": 100.0, "alpha": 0.5})
    series = make_series()
    series.loc[WINDOW_START + 12:, "Sales"] = sales_after_event
    alerts = []

    def hold(week, prompt):
        if prompt["kind"] == "alert":
            alerts.append((week, abs(prompt["change_pct_if_adjusted"])))
        return "hold"

    result = run(series, decide=hold, threshold=10, jitter_days=0)

    assert alerts == expected_alerts
    assert [i for i, row in enumerate(result["rows"]) if row["alone_review"]] == list(range(4, len(result["rows"]), 4))


def test_pending_forecasts_match_the_next_week_and_do_not_use_its_sales():
    def stop_at_alert(_week, prompt):
        return prompt["rule_advice"] if prompt["kind"] == "review" else None

    series = make_series()
    result = run(series, decide=stop_at_alert)
    pending = result["pending"]
    week = pending["week_index"]
    next_row = run(series)["rows"][week]
    assert len(result["rows"]) == week
    assert "actual" not in pending
    assert pending["agent_forecast"] == next_row["agent"]
    assert pending["fixed_forecast"] == next_row["fixed"]
    assert pending["alone_forecast"] == next_row["alone"]

    series.loc[WINDOW_START + week:, "Sales"] *= 3
    assert run(series, decide=stop_at_alert)["pending"] == pending


def test_assistance_helps_on_a_clear_level_shift_with_the_same_model(monkeypatch):
    monkeypatch.setattr("analysis.replay.FIXED_TRACK_TEST_ALPHA", None)
    series = make_series(shift=0.5)
    alone = run(series, decide=always("adjust"))["summary"]["rmse"]
    assert alone["assisted"] <= alone["alone"]


def test_adaptive_alpha_reacts_to_a_flag_and_a_sustained_drop_not_an_isolated_miss(monkeypatch):
    monkeypatch.setattr("analysis.replay.fit_ses", lambda _sales: {"level": 100.0, "alpha": 0.2})
    monkeypatch.setattr("analysis.replay.FIXED_TRACK_TEST_ALPHA", 1.0)
    series = make_series()
    series.loc[WINDOW_START + 12:, "Sales"] = [60, 100, 60, 60, 100] + [100] * 36
    settings = {"decide": always("adjust"), "jitter_days": 0, "threshold": 10}
    fixed = run(series, **settings)
    adaptive = run(series, **settings, adaptive_alpha=True)
    rows = adaptive["rows"]

    assert [row["agent_model"]["reason"] for row in rows[13:18]] == [
        "event_flag", "normal", "normal", "sustained_drop", "normal",
    ]
    assert rows[13]["agent_model"]["alpha"] == rows[16]["agent_model"]["alpha"] == 0.75
    assert rows[15]["agent_model"]["alpha"] == 0.2
    assert rows[13]["agent"] == rows[13]["assisted"] == 70
    assert rows[13]["fixed"] == rows[12]["actual"] == 60
    assert rows[14]["fixed"] == rows[13]["actual"] == 100
    assert fixed["rows"][13]["agent"] == 92
    assert rows[16]["alone_review"]["adjusted"]  # a shared scheduled review
    assert rows[16]["alone"] == rows[16]["fixed"]
    assert rows[16]["assisted"] == rows[16]["agent"] != rows[16]["fixed"]
    assert [(row["alone"], row["alone_review"]) for row in rows] == [
        (row["alone"], row["alone_review"]) for row in fixed["rows"]
    ]


def test_adaptive_prompt_explains_forecast_without_using_target_week_sales():
    def stop_at_alert(_week, prompt):
        return prompt["rule_advice"] if prompt["kind"] == "review" else None

    series = make_series()
    pending = run(series, decide=stop_at_alert, adaptive_alpha=True)["pending"]
    assert pending["agent_model"]["reason"] == "event_flag"
    next_row = run(series, adaptive_alpha=True)["rows"][pending["week_index"]]
    assert pending["agent_model"] == next_row["agent_model"]
    assert pending["fixed_forecast"] == next_row["fixed"]

    series.loc[WINDOW_START + pending["week_index"]:, "Sales"] *= 3
    assert run(series, decide=stop_at_alert, adaptive_alpha=True)["pending"] == pending


def test_bad_action_rejected():
    with pytest.raises(ValueError):
        run(decide=always("maybe"))

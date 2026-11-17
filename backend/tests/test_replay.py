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


def test_assistance_helps_on_a_clear_level_shift():
    series = make_series(shift=0.5)
    alone = run(series, decide=always("adjust"))["summary"]["rmse"]
    assert alone["assisted"] <= alone["alone"]


def test_bad_action_rejected():
    with pytest.raises(ValueError):
        run(decide=always("maybe"))

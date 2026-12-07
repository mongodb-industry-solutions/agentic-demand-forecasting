"""Checks for analysis/replay.py on synthetic series (no dataset needed).

Run (from backend/): uv run --group analysis --group agentic --with pytest pytest tests
"""

import numpy as np
import pandas as pd
import pytest

from analysis.replay import LINES, run_replay
from tests.test_consultant import make_event, make_series

TEST_PRE_WEEKS = 12  # these checks use their own warm-up length, independent of the demo's PRE_WEEKS
WINDOW_START = 29 - TEST_PRE_WEEKS  # series index where the window begins: 29 pre-event weeks


def follow_rule(_week, prompt):
    return prompt["rule_advice"]


def always(action):
    return lambda _week, _prompt: action


def run(series=None, decide=follow_rule, **kwargs):
    series = make_series() if series is None else series
    return run_replay(series, make_event(series), decide, **{"pre_weeks": TEST_PRE_WEEKS, **kwargs})


def drive_like_a_client(policy, series=None, **kwargs):
    """What the browser does: add one decision at a time and re-ask until nothing is pending."""
    series = make_series() if series is None else series
    event, decisions = make_event(series), {}
    kwargs = {"pre_weeks": TEST_PRE_WEEKS, **kwargs}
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


@pytest.mark.parametrize("adaptive", [False, True])
def test_incremental_client_loop_matches_a_single_run(adaptive):
    direct = run(decide=follow_rule, seed=4, adaptive_alpha=adaptive)
    stepped = drive_like_a_client(follow_rule, seed=4, adaptive_alpha=adaptive)
    assert direct["rows"] == stepped["rows"] and direct["summary"] == stepped["summary"]


@pytest.mark.parametrize("cut", [20, 28, 36])
@pytest.mark.parametrize("adaptive", [False, True])
def test_replay_is_causal(cut, adaptive):
    """Changing sales from window week `cut` on must not change anything shown before it."""
    series = make_series()
    altered = series.copy()
    altered.loc[WINDOW_START + cut:, "Sales"] *= 3
    a = run(series, seed=2, adaptive_alpha=adaptive)["rows"]
    b = run(altered, seed=2, adaptive_alpha=adaptive)["rows"]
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


def test_feedback_agent_chooses_alpha_from_errors_and_consultants_use_separate_models(monkeypatch):
    monkeypatch.setattr("analysis.replay.fit_ses", lambda _sales: {"level": 100.0, "alpha": 0.2})
    monkeypatch.setattr("analysis.replay.FIXED_TRACK_TEST_ALPHA", 1.0)
    series = make_series()
    series.loc[WINDOW_START + 12:, "Sales"] = [60] * 41
    settings = {"decide": always("adjust"), "jitter_days": 0, "threshold": 10}
    fixed = run(series, **settings)
    adaptive = run(series, **settings, adaptive_alpha=True)
    rows = adaptive["rows"]

    assert rows[13]["agent_model"]["reason"] == "warming_up"
    assert rows[13]["agent_model"]["alpha"] == 0.2
    assert rows[14]["agent_model"]["alpha"] == 0.9
    assert rows[14]["agent_model"]["reason"] == "recent_error"
    assert rows[14]["agent"] == pytest.approx(63.2)
    assert rows[14]["assisted"] == rows[14]["agent"]
    assert rows[13]["fixed"] == rows[12]["actual"] == 60
    assert rows[14]["fixed"] == rows[13]["actual"] == 60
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
    assert pending["agent_model"]["reason"] == "warming_up"
    next_row = run(series, adaptive_alpha=True)["rows"][pending["week_index"]]
    assert pending["agent_model"] == next_row["agent_model"]
    assert pending["fixed_forecast"] == next_row["fixed"]

    series.loc[WINDOW_START + pending["week_index"]:, "Sales"] *= 3
    assert run(series, decide=stop_at_alert, adaptive_alpha=True)["pending"] == pending


def test_bad_action_rejected():
    with pytest.raises(ValueError):
        run(decide=always("maybe"))
    with pytest.raises(ValueError):
        run(decide=always({"action": "custom", "forecast": -5}))


def test_set_forecast_is_published_until_the_next_change_and_does_not_re_alert_while_the_gap_narrows(monkeypatch):
    monkeypatch.setattr("analysis.replay.fit_ses", lambda _sales: {"level": 100.0, "alpha": 0.5})
    series = make_series()
    series.loc[WINDOW_START + 12:, "Sales"] = [60] * 41  # agent: 80, 70, 65, ... toward 60
    alerts = []

    def decide(week, prompt):
        if prompt["reason"] == "agent_gap":
            alerts.append(week)
        return {"action": "custom", "forecast": 50.0} if prompt["reason"] == "agent_flag" else "hold"

    rows = run(series, decide=decide, threshold=10, jitter_days=0)["rows"]

    decision = rows[13]["assisted_decision"]
    assert (decision["action"], decision["published"]) == ("custom", 50.0)
    assert all(row["assisted"] == 50.0 for row in rows[13:])
    assert alerts == []  # the agent's gap to 50 shrinks from 60% toward 20%, so it never widens


def test_decisions_query_accepts_a_set_forecast():
    from fastapi import HTTPException

    from api.replay import parse_decisions

    assert parse_decisions("16:a,20:h,24:c45000") == {
        16: "adjust", 20: "hold", 24: {"action": "custom", "forecast": 45000.0},
    }
    for bad in ("24:c0", "24:c-5", "24:c", "24:c1.5"):
        with pytest.raises(HTTPException):
            parse_decisions(bad)


def test_feedback_graph_reduces_alpha_on_noisy_sales_and_only_keeps_recent_errors():
    from agentic.feedback import ERROR_WINDOW, build_feedback_graph, initial_feedback_state

    graph = build_feedback_graph()
    state = initial_feedback_state(0.2, 100.0)
    for actual in [60.0] * 6:
        state = graph.invoke({**state, "actual": actual})
    fast_alpha = state["alpha"]
    for actual in [20.0, 100.0] * 5:
        state = graph.invoke({**state, "actual": actual})

    assert fast_alpha == 0.9
    assert state["alpha"] < fast_alpha
    assert all(len(candidate["errors"]) == ERROR_WINDOW for candidate in state["candidates"])
    best = min(state["scores"], key=lambda score: score["rmse"])
    assert state["alpha"] == best["alpha"]


def test_replay_endpoint_returns_feedback_metadata_and_accepts_prior_decisions(monkeypatch):
    import json

    from api import replay

    series = make_series().assign(Store=1)
    event = make_event(series)
    monkeypatch.setattr(replay, "read_results", lambda _: {1: {"event_date": str(event["CompetitionOpenDate"].date())}})
    monkeypatch.setattr(replay, "weekly_actuals", lambda: series)
    params = {"store_id": 1, "threshold": None, "jitter_seed": 0, "metric": "mape", "forecast_mode": "adaptive"}
    result = replay.get_replay(decisions="", **params)
    decisions = []
    while result["pending"] is not None:
        prompt = result["pending"]
        decisions.append(f"{prompt['week_index']}:a")
        result = replay.get_replay(decisions=",".join(decisions), **params)

    assert result["config"]["forecast_mode"] == "adaptive"
    assert any(row["agent_model"]["scored_weeks"] > 1 for row in result["rows"])
    json.dumps(result, allow_nan=False)


def scripted_model(turns, suggestion, procedure_choice=None):
    """A chat model that replays scripted agent turns, then returns a fixed structured suggestion."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.runnables import RunnableLambda

    class ScriptedChatModel(GenericFakeChatModel):
        answer: dict
        procedure_answer: dict
        bound_tool_names: list[list[str]] = []

        def bind_tools(self, tools, **kwargs):
            self.bound_tool_names.append([t.name for t in tools])
            return self

        def with_structured_output(self, schema, **kwargs):
            if schema.__name__ == "ProcedureSelection":
                return RunnableLambda(lambda _messages: schema(**self.procedure_answer))
            return RunnableLambda(lambda _messages: schema(**self.answer))

    return ScriptedChatModel(
        messages=iter(turns),
        answer=suggestion,
        procedure_answer=procedure_choice or {"procedure_id": "demand_shift_review", "reason": "Weekly review."},
    )


def tool_call(name, args, number=0):
    from langchain_core.messages import AIMessage

    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}-{number}"}])


def test_advisor_tools_end_sales_before_the_decision_week_and_only_plans_look_ahead():
    from agentic.advisor import MAX_LOOKAHEAD_WEEKS, make_advisor_tools

    series = make_series().assign(PromoDays=5, StateHolidayDays=0, SchoolHolidayDays=1)
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    tools = {t.name: t for t in make_advisor_tools(series, pending)}

    history = tools["get_sales_history"].invoke({"weeks": 100})["weeks"]
    previous_week = (pd.Timestamp(pending["week_start"]) - pd.Timedelta(days=7)).date().isoformat()
    assert history[-1]["week_start"] == previous_week
    assert all(week["week_start"] < pending["week_start"] for week in history)

    promotions = tools["get_promotions"].invoke({"weeks_back": 2, "weeks_ahead": 10})
    assert promotions["upcoming_weeks"][0] == {"week_start": pending["week_start"], "promotion_days": 5}
    assert len(promotions["upcoming_weeks"]) == MAX_LOOKAHEAD_WEEKS

    without_calendar = {t.name: t for t in make_advisor_tools(make_series(), pending)}
    assert without_calendar["get_holidays"].invoke({})["available"] is False


def test_news_and_weather_tools_only_see_what_was_published_before_the_decision_week(monkeypatch):
    from functools import partial

    from agentic.advisor import make_advisor_tools
    from api import data_source

    monkeypatch.delenv("DATA_SOURCE", raising=False)  # the checked-in synthetic files

    def tools_for(week_start, week_index):
        pending = {"week_start": week_start, "week_index": week_index}
        readers = {"read_news": partial(data_source.read_news, 882), "read_weather": partial(data_source.read_weather, 882)}
        return {t.name: t for t in make_advisor_tools(make_series(), pending, **readers)}

    # Store 882's demo starts Feb 4, 2013; its competitor opened during demo week 9 (Apr 1-7)
    week_10 = tools_for("2013-04-08", 9)
    assert set(week_10["get_news"].args) == {"days_back", "category"}  # the cutoff isn't the model's to choose
    news = week_10["get_news"].invoke({"days_back": 500})["items"]
    assert [(item["week"], item["category"]) for item in news] == [
        ("week 9", "competitor"), ("week 4", "local_business"), ("week 1", "local_event"),
    ]
    weather = week_10["get_weather"].invoke({"weeks_back": 2})["weeks"]
    assert [(week["week"], week["week_start"]) for week in weather] == [("week 9", "2013-04-01"), ("week 8", "2013-03-25")]

    week_9 = tools_for("2013-04-01", 8)
    assert week_9["get_news"].invoke({"category": "competitor"})["count"] == 0
    assert week_9["get_weather"].invoke({"weeks_back": 1})["weeks"][0]["week_start"] == "2013-03-25"


def test_mongo_news_query_carries_the_cutoff(monkeypatch):
    from datetime import datetime

    from api import data_source

    queries = []
    monkeypatch.setenv("DATA_SOURCE", "mongo")
    monkeypatch.setattr(data_source, "_find", lambda collection, query, sort, limit: queries.append(query) or [])

    data_source.read_news(882, datetime(2013, 4, 8), days_back=28, category="competitor")

    assert queries == [
        {"store_id": 882, "published_at": {"$gte": datetime(2013, 3, 11), "$lt": datetime(2013, 4, 8)}, "category": "competitor"}
    ]


def test_advisor_answers_after_the_tool_round_limit_even_if_the_model_keeps_calling_tools():
    from agentic.advisor import MAX_FACTORS, MAX_TOOL_ROUNDS, run_advisor

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    answer = {"recommendation": "hold", "confidence": "medium", "rationale": "Short week.", "factors": list("abcdef")}
    # More tool calls than allowed: without the limit the script runs out and the model raises
    turns = [tool_call("get_sales_history", {"weeks": 4}, number) for number in range(MAX_TOOL_ROUNDS + 3)]

    result = run_advisor(scripted_model(turns, answer), series, pending)

    assert result["recommendation"] == "hold"
    assert result["tools_used"] == ["get_sales_history"]
    assert len(result["factors"]) == MAX_FACTORS


def test_advisor_run_is_saved_step_by_step_under_its_own_thread():
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver

    from agentic.advisor import SYSTEM_PROMPT, run_advisor

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    answer = {"recommendation": "hold", "confidence": "medium", "rationale": "Steady.", "factors": []}
    turns = [tool_call("get_sales_history", {"weeks": 4}), AIMessage(content="Sales look steady.")]
    saver = InMemorySaver()

    result = run_advisor(scripted_model(turns, answer), series, pending, checkpointer=saver, run_info={"store_id": 882})

    thread_id = result["checkpoint_thread_id"]
    assert thread_id.startswith(f"advisor-882-week{pending['week_index'] + 1}-")
    saved = saver.get_tuple({"configurable": {"thread_id": thread_id}})
    messages = saved.checkpoint["channel_values"]["messages"]
    assert [type(m).__name__ for m in messages] == ["SystemMessage", "HumanMessage", "AIMessage", "ToolMessage", "AIMessage"]
    assert messages[0].content == SYSTEM_PROMPT
    assert messages[3].name == "get_sales_history"
    assert saved.checkpoint["channel_values"]["suggestion"]["recommendation"] == "hold"
    assert (saved.metadata["store_id"], saved.metadata["decision_week_start"]) == (882, pending["week_start"])


def test_a_refused_checkpoint_write_does_not_fail_the_suggestion():
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from pymongo.errors import OperationFailure

    from agentic.advisor import BestEffortWrites, run_advisor

    class RefusingSaver(InMemorySaver):  # like MongoDB with a read-only user
        def put(self, *args):
            raise OperationFailure("not authorized")

        def put_writes(self, *args):
            raise OperationFailure("not authorized")

    class ReadOnlySaver(BestEffortWrites, RefusingSaver):
        pass

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    answer = {"recommendation": "hold", "confidence": "low", "rationale": "Steady.", "factors": []}

    result = run_advisor(scripted_model([AIMessage(content="Steady.")], answer), series, pending, checkpointer=ReadOnlySaver())

    assert result["recommendation"] == "hold"
    assert result["checkpoint_thread_id"] is None


def test_mongo_weekly_sales_give_the_agent_promotion_and_holiday_days_once_loaded(monkeypatch):
    from datetime import datetime

    from api import data_source

    week = {"store": 1, "week_start": datetime(2013, 1, 7), "sales": 100.0, "open_days": 6}
    monkeypatch.setenv("DATA_SOURCE", "mongo")
    try:
        monkeypatch.setattr(data_source, "_find", lambda *_args: [week])
        data_source.weekly_actuals.cache_clear()
        assert "PromoDays" not in data_source.weekly_actuals().columns  # loaded before the fields existed

        calendar = {"promo_days": 5, "state_holiday_days": 0, "school_holiday_days": 2}
        monkeypatch.setattr(data_source, "_find", lambda *_args: [{**week, **calendar}])
        data_source.weekly_actuals.cache_clear()
        row = data_source.weekly_actuals().iloc[0]
        assert (row.PromoDays, row.StateHolidayDays, row.SchoolHolidayDays) == (5, 0, 2)
    finally:
        data_source.weekly_actuals.cache_clear()


def test_compare_alphas_uses_the_agents_model_and_only_weeks_before_the_decision():
    from agentic.advisor import MAX_SCORED_WEEKS, make_advisor_tools
    from analysis.replay import forecast_model_context

    def compare(series, pending):
        context = forecast_model_context(series, make_event(series), pre_weeks=TEST_PRE_WEEKS)
        tools = {t.name: t for t in make_advisor_tools(series, pending, context)}
        return tools["compare_alphas"].invoke({})

    series = make_series()
    pending = run(series, decide=lambda week, p: None if week >= 16 else p["rule_advice"])["pending"]
    result = compare(series, pending)

    usual = next(c for c in result["candidates"] if c["alpha"] == result["store_usual_alpha"])
    assert usual["next_week_forecast"] == round(pending["agent_forecast"])
    assert result["weeks_scored"] == min(pending["week_index"] - 13, MAX_SCORED_WEEKS)  # event week 12
    assert len({c["next_week_forecast"] for c in result["candidates"]}) > 1

    altered = series.copy()
    altered.loc[WINDOW_START + pending["week_index"]:, "Sales"] *= 3
    assert compare(altered, pending) == result


def test_advisor_amount_defaults_to_the_agents_forecast_and_rejects_implausible_amounts():
    from langchain_core.messages import AIMessage

    from agentic.advisor import AdvisorAnswerError, run_advisor

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    published = pending["published"]

    def ask(**answer):
        answer = {"confidence": "medium", "rationale": "Reason.", **answer}
        return run_advisor(scripted_model([AIMessage(content="Done.")], answer), series, pending)

    held = ask(recommendation="hold", forecast=1.0, alpha=0.5)
    assert (held["forecast"], held["alpha"]) == (round(published), 0.5)
    assert ask(recommendation="hold", forecast=1.0, alpha=3.0)["alpha"] is None
    assert ask(recommendation="adjust")["forecast"] == round(pending["agent_forecast"])
    custom = ask(recommendation="adjust", forecast=0.9 * published, alpha=0.6)
    assert (custom["forecast"], custom["alpha"]) == (round(0.9 * published), 0.6)
    assert ask(recommendation="adjust", forecast=0.9 * published, alpha=3.0)["alpha"] is None
    with pytest.raises(AdvisorAnswerError):
        ask(recommendation="adjust", forecast=3 * published)


def test_alpha_override_updates_model_without_requiring_forecast_change():
    from fastapi import HTTPException

    from api.replay import parse_decisions

    parsed = parse_decisions("13:h@80,16:c45000@50,20:a@100")
    assert parsed == {
        13: {"action": "hold", "alpha": 0.8},
        16: {"action": "custom", "forecast": 45000.0, "alpha": 0.5},
        20: {"action": "adjust", "alpha": 1.0},
    }
    for bad in ("13:h@0", "13:h@101", "13:h@abc"):
        with pytest.raises(HTTPException) as err:
            parse_decisions(bad)
        assert err.value.status_code == 422

    series = make_series()
    baseline_run = run(series, decide=lambda _w, _p: "hold", adaptive_alpha=True)
    override_run = run(
        series,
        decide=lambda w, _p: {"action": "hold", "alpha": 0.85} if w == 13 else "hold",
        adaptive_alpha=True,
    )
    # Parameter-only override keeps the published forecast held, updates only the agentic model, and never touches manual/static lines
    assert override_run["rows"][13]["assisted"] == baseline_run["rows"][13]["assisted"]
    assert override_run["rows"][13]["assisted_decision"]["alpha"] == 0.85
    assert override_run["rows"][14]["agent_model"]["alpha"] == 0.85
    assert override_run["rows"][14]["agent_model"]["reason"] == "manual_override"
    assert override_run["rows"][14]["agent"] != baseline_run["rows"][14]["agent"]
    assert [r["alone"] for r in override_run["rows"]] == [r["alone"] for r in baseline_run["rows"]]
    assert [r["fixed"] for r in override_run["rows"]] == [r["fixed"] for r in baseline_run["rows"]]


def test_advisor_refines_alpha_instead_of_echoing_current_alpha():
    from langchain_core.messages import AIMessage

    from agentic.advisor import make_advisor_tools, run_advisor
    from analysis.replay import forecast_model_context

    series = make_series()
    pending = run(series, decide=lambda w, p: None if w >= 16 else p["rule_advice"], adaptive_alpha=True)["pending"]
    current_alpha = round(float(pending["agent_model"]["alpha"]), 2)

    context = forecast_model_context(series, make_event(series), pre_weeks=TEST_PRE_WEEKS)
    tools = {t.name: t for t in make_advisor_tools(series, pending, context)}
    compared = tools["compare_alphas"].invoke({})
    candidate_alphas = {c["alpha"] for c in compared["candidates"]}
    assert round(current_alpha + 0.05, 2) in candidate_alphas or round(current_alpha - 0.05, 2) in candidate_alphas

    # Echoing current alpha on adjust refines by ±0.05; echoing or omitting alpha on hold stays a pure Hold
    adj = run_advisor(
        scripted_model(
            [AIMessage(content="Done.")],
            {"recommendation": "adjust", "confidence": "high", "rationale": "Shift.", "factors": [], "alpha": current_alpha},
        ),
        series, pending,
    )
    hld_pure = run_advisor(
        scripted_model(
            [AIMessage(content="Done.")],
            {"recommendation": "hold", "confidence": "medium", "rationale": "Steady.", "factors": [], "alpha": current_alpha},
        ),
        series, pending,
    )
    tuned_alpha = round(max(0.05, current_alpha - 0.05), 2) if current_alpha > 0.1 else round(current_alpha + 0.05, 2)
    hld_tune = run_advisor(
        scripted_model(
            [AIMessage(content="Done.")],
            {"recommendation": "hold", "confidence": "medium", "rationale": "Smooth.", "factors": [], "alpha": tuned_alpha},
        ),
        series, pending,
    )
    assert adj["alpha"] != current_alpha and abs(adj["alpha"] - current_alpha) == pytest.approx(0.05)
    assert hld_pure["alpha"] is None
    assert hld_tune["alpha"] == tuned_alpha


def test_ai_suggestion_endpoint_needs_llm_settings_and_reviews_the_pending_decision(monkeypatch):
    from fastapi import HTTPException
    from langchain_core.messages import AIMessage

    from agentic import llm
    from api import replay

    series = make_series().assign(Store=1)
    event = make_event(series)
    monkeypatch.setattr(replay, "read_results", lambda _: {1: {"event_date": str(event["CompetitionOpenDate"].date())}})
    monkeypatch.setattr(replay, "weekly_actuals", lambda: series)
    params = {"store_id": 1, "decisions": "", "threshold": None, "jitter_seed": 0, "metric": "mape", "forecast_mode": "fixed"}
    for name in (
        "LLM_GATEWAY",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "AI_GATEWAY_API_KEY",
        "AI_GATEWAY_ANTHROPIC_BASE_URL",
        "GROVE_API_KEY",
        "GROVE_OPENAI_BASE_URL",
        "GROVE_ANTHROPIC_BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(HTTPException) as missing:
        replay.get_ai_suggestion(**params)
    assert missing.value.status_code == 503
    assert "LLM_MODEL, AI_GATEWAY_API_KEY, and AI_GATEWAY_ANTHROPIC_BASE_URL" in missing.value.detail

    monkeypatch.setenv("LLM_MODEL", "test-model")
    answer = {"recommendation": "adjust", "confidence": "high", "rationale": "Sales keep falling.", "factors": []}
    turns = [tool_call("get_rules_agent_assessment", {}), AIMessage(content="Reviewed.")]
    monkeypatch.setattr(llm, "build_chat_model", lambda: scripted_model(turns, answer))

    result = replay.get_ai_suggestion(**params)

    pending = replay.get_replay(**params)["pending"]
    assert result["week_index"] == pending["week_index"]
    assert (result["recommendation"], result["model"]) == ("adjust", "test-model")
    assert result["forecast"] == round(pending["agent_forecast"])
    assert result["tools_used"] == ["get_rules_agent_assessment"]


def test_ai_gateway_requests_match_the_gateway_api(monkeypatch):
    from anthropic._models import FinalRequestOptions

    from agentic.llm import build_chat_model

    monkeypatch.delenv("LLM_GATEWAY", raising=False)
    monkeypatch.setenv("LLM_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "test-key")
    model = build_chat_model()
    options = FinalRequestOptions.construct(method="post", url="/v1/messages", json_data={})

    for client in (model._client, model._async_client):
        request = client._build_request(options)
        assert request.headers["x-api-key"] == "test-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert "authorization" not in request.headers

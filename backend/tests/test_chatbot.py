"""Focused tests for advisor procedure selection, checkpoint reading, and the chatbot API."""

from fastapi import HTTPException
from langchain_core.messages import AIMessage
import pytest

from tests.test_replay import make_series, run, scripted_model, tool_call


def test_advisor_selects_procedure_and_binds_only_its_tools():
    from agentic.advisor import run_advisor
    from agentic.checkpoint_reader import RecordingInMemorySaver, get_run_trace

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    procedures = [
        {
            "procedure_id": "quick_check",
            "name": "Quick Check",
            "description": "Checks only the rules assessment.",
            "when_to_use": "Routine checks.",
            "tools": ["get_rules_agent_assessment"],
            "instructions": "Inspect only the rules agent assessment.",
            "enabled": True,
        },
        {
            "procedure_id": "full_review",
            "name": "Full Review",
            "description": "Full sales and assessment review.",
            "when_to_use": "Shift alarms.",
            "tools": ["get_rules_agent_assessment", "get_sales_history"],
            "instructions": "Check assessment and sales.",
            "enabled": True,
        },
    ]
    model = scripted_model(
        [tool_call("get_rules_agent_assessment", {}), AIMessage(content="Checked.")],
        {"recommendation": "hold", "confidence": "high", "rationale": "Steady.", "factors": []},
        procedure_choice={"procedure_id": "quick_check", "reason": "Routine check needs only assessment."},
    )
    saver = RecordingInMemorySaver()

    result = run_advisor(
        model, series, pending, checkpointer=saver, run_info={"store_id": 882}, procedures=procedures
    )

    assert result["procedure_used"]["procedure_id"] == "quick_check"
    assert result["procedure_used"]["tools"] == ["get_rules_agent_assessment"]
    assert model.bound_tool_names == [["get_rules_agent_assessment"]]

    trace = get_run_trace(saver, result["checkpoint_thread_id"])
    assert trace is not None
    assert trace["selected_procedure"]["procedure_id"] == "quick_check"
    assert any(step["kind"] == "procedure" and step["procedure_id"] == "quick_check" for step in trace["steps"])


def test_checkpoint_reader_lists_latest_runs_and_filters_by_store():
    from agentic.advisor import run_advisor
    from agentic.checkpoint_reader import RecordingInMemorySaver, list_recent_runs

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    saver = RecordingInMemorySaver()
    answer = {"recommendation": "hold", "confidence": "medium", "rationale": "Steady.", "factors": []}

    first = run_advisor(
        scripted_model([AIMessage(content="Ok.")], answer),
        series, pending, checkpointer=saver, run_info={"store_id": 882},
    )
    second = run_advisor(
        scripted_model([AIMessage(content="Ok.")], answer),
        series, pending, checkpointer=saver, run_info={"store_id": 685},
    )

    all_runs = list_recent_runs(saver, limit=10)
    assert [r["thread_id"] for r in all_runs] == [second["checkpoint_thread_id"], first["checkpoint_thread_id"]]

    store_882 = list_recent_runs(saver, limit=10, store_id=882)
    assert [r["thread_id"] for r in store_882] == [first["checkpoint_thread_id"]]
    assert store_882[0]["metadata"]["store_id"] == 882


def test_chatbot_reads_checkpoint_trace_and_api_endpoints_work(monkeypatch):
    from agentic import llm
    from agentic.advisor import run_advisor
    from agentic.checkpoint_reader import RecordingInMemorySaver
    from api import chatbot as chatbot_api

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    saver = RecordingInMemorySaver()
    advisor_res = run_advisor(
        scripted_model(
            [tool_call("get_sales_history", {"weeks": 4}), AIMessage(content="Sales dropped.")],
            {"recommendation": "adjust", "confidence": "high", "rationale": "Sales fell.", "factors": ["Drop"]},
        ),
        series, pending, checkpointer=saver, run_info={"store_id": 882, "model": "test-model"},
    )
    thread_id = advisor_res["checkpoint_thread_id"]
    monkeypatch.setattr(chatbot_api, "_get_store", lambda: (saver, "memory"))

    listed = chatbot_api.get_advisor_runs(limit=5, store_id=882)
    assert listed["source"] == "memory"
    assert listed["runs"][0]["thread_id"] == thread_id

    detail = chatbot_api.get_advisor_run_detail(thread_id)
    assert detail["thread_id"] == thread_id
    assert detail["tools_used"] == ["get_sales_history"]

    with pytest.raises(HTTPException) as missing_run:
        chatbot_api.get_advisor_run_detail("advisor-does-not-exist")
    assert missing_run.value.status_code == 404

    for name in ("LLM_GATEWAY", "LLM_MODEL", "AI_GATEWAY_API_KEY", "AI_GATEWAY_ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(HTTPException) as unconfigured:
        chatbot_api.post_chat_message(chatbot_api.ChatRequest(message="Why?"))
    assert unconfigured.value.status_code == 503

    monkeypatch.setenv("LLM_MODEL", "test-model")
    turns = [
        tool_call("get_advisor_run_trace", {"thread_id": thread_id}),
        AIMessage(content="The advisor checked 4 weeks of sales history and saw a drop."),
    ]
    monkeypatch.setattr(llm, "build_chat_model", lambda: scripted_model(turns, {}))

    reply = chatbot_api.post_chat_message(
        chatbot_api.ChatRequest(message="Why did it adjust?", thread_id=thread_id, store_id=882)
    )
    assert "sales history" in reply["reply"]
    assert reply["tools_used"] == ["get_advisor_run_trace"]
    assert reply["thread_ids_used"] == [thread_id]
    assert reply["source"] == "memory"


def test_message_text_excludes_private_thinking_blocks():
    from agentic.checkpoint_reader import message_text

    blocks = [
        {"type": "thinking", "thinking": "Internal chain-of-thought that should stay hidden."},
        {"type": "text", "text": "Visible answer."},
    ]
    assert message_text(blocks) == "Visible answer."


def test_best_effort_mongodb_saver_stamps_created_at_on_checkpoints_and_writes(monkeypatch):
    from datetime import UTC, datetime

    from langgraph.checkpoint.mongodb import MongoDBSaver

    from agentic.advisor import BestEffortMongoDBSaver

    checkpoint_updates, write_updates = [], []

    class FakeCollection:
        def __init__(self, log):
            self.log = log

        def update_one(self, query, update, **_kwargs):
            self.log.append((query, update))

        def update_many(self, query, update, **_kwargs):
            self.log.append((query, update))

    saver = object.__new__(BestEffortMongoDBSaver)
    saver.failed = False
    saver.checkpoint_collection = FakeCollection(checkpoint_updates)
    saver.writes_collection = FakeCollection(write_updates)

    config = {"configurable": {"thread_id": "advisor-882-week10-abc", "checkpoint_ns": "", "checkpoint_id": "cp-1"}}
    monkeypatch.setattr(MongoDBSaver, "put", lambda _self, *_args: config)
    monkeypatch.setattr(MongoDBSaver, "put_writes", lambda _self, *_args: None)

    saver.put(config, {"id": "cp-1"}, {}, {})
    saver.put_writes(config, [("messages", [])], task_id="task-1")

    assert len(checkpoint_updates) == 1
    assert checkpoint_updates[0][0] == {"thread_id": "advisor-882-week10-abc", "checkpoint_ns": "", "checkpoint_id": "cp-1"}
    cp_ts = checkpoint_updates[0][1]["$set"]["created_at"]
    assert isinstance(cp_ts, datetime) and cp_ts.tzinfo == UTC

    assert len(write_updates) == 1
    assert write_updates[0][0]["task_id"] == "task-1"
    wr_ts = write_updates[0][1]["$set"]["created_at"]
    assert isinstance(wr_ts, datetime) and wr_ts.tzinfo == UTC

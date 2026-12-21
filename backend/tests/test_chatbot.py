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


def _capture_model(turns, suggestion, procedure_choice=None):
    """Scripted model that records the exact messages passed to agent turns, bare invoke, and structured output."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.runnables import RunnableLambda

    class RecordingChatModel(GenericFakeChatModel):
        answer: dict
        procedure_answer: dict
        agent_calls: list = []
        bare_calls: list = []
        respond_calls: list = []

        def bind_tools(self, tools, **kwargs):
            def _call(messages, *_args, **_kwargs):
                self.agent_calls.append(list(messages))
                return next(self.messages)

            return RunnableLambda(_call)

        def invoke(self, input, config=None, **kwargs):
            self.bare_calls.append(list(input))
            return next(self.messages)

        def with_structured_output(self, schema, **kwargs):
            if schema.__name__ == "ProcedureSelection":
                return RunnableLambda(lambda _messages: schema(**self.procedure_answer))

            def _respond(messages):
                self.respond_calls.append(list(messages))
                return schema(**self.answer)

            return RunnableLambda(_respond)

    return RecordingChatModel(
        messages=iter(turns),
        answer=suggestion,
        procedure_answer=procedure_choice or {"procedure_id": "quick_check", "reason": "Routine check."},
    )


def test_advisor_respond_strips_thinking_blocks_and_matches_procedure_system_prompt():
    from langchain_anthropic.chat_models import _format_messages
    from langchain_core.messages import SystemMessage

    from agentic.advisor import run_advisor
    from agentic.checkpoint_reader import RecordingInMemorySaver

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    procedures = [{
        "procedure_id": "quick_check",
        "name": "Quick Check",
        "description": "Routine check.",
        "when_to_use": "Scheduled review.",
        "tools": ["get_rules_agent_assessment", "get_sales_history"],
        "instructions": "Inspect the rules assessment and recent sales.",
        "enabled": True,
    }]
    turns = [
        AIMessage(
            content=[
                {"type": "thinking", "thinking": "Step 1", "signature": "sig-1"},
                {"type": "tool_use", "id": "call-1", "name": "get_rules_agent_assessment", "input": {}},
            ],
            tool_calls=[{"name": "get_rules_agent_assessment", "args": {}, "id": "call-1"}],
        ),
        AIMessage(
            content=[
                {"type": "redacted_thinking", "data": "opaque-2"},
            ],
            tool_calls=[{"name": "get_sales_history", "args": {"weeks": 4}, "id": "call-2"}],
        ),
        AIMessage(
            content=[
                {"type": "thinking", "thinking": "Final thought", "signature": "sig-3"},
                {"type": "text", "text": "Sales look steady."},
            ],
        ),
    ]
    model = _capture_model(
        turns,
        {"recommendation": "hold", "confidence": "high", "rationale": "Steady.", "factors": []},
    )
    saver = RecordingInMemorySaver()

    result = run_advisor(
        model, series, pending, checkpointer=saver, run_info={"store_id": 882}, procedures=procedures
    )

    assert result["recommendation"] == "hold"
    assert len(model.respond_calls) == 1
    respond_msgs = model.respond_calls[0]
    assert isinstance(respond_msgs[0], SystemMessage)
    assert respond_msgs[0].content == model.agent_calls[0][0].content
    assert "Selected procedure (Quick Check): Inspect the rules assessment and recent sales." in respond_msgs[0].content

    system, formatted = _format_messages(respond_msgs, model="claude-sonnet-5-5")
    assert "Selected procedure (Quick Check)" in system
    block_types = [
        block["type"]
        for msg in formatted
        if isinstance(msg["content"], list)
        for block in msg["content"]
    ]
    assert "thinking" not in block_types
    assert "redacted_thinking" not in block_types
    assert formatted[-1]["role"] == "user"
    assert formatted[-2]["role"] == "assistant"

    # Saved checkpoint retains the original unmutated messages (including thinking blocks)
    saved = saver.get_tuple({"configurable": {"thread_id": result["checkpoint_thread_id"], "checkpoint_ns": ""}})
    saved_ai = [m for m in saved.checkpoint["channel_values"]["messages"] if isinstance(m, AIMessage)]
    assert saved_ai[-1].content[0]["type"] == "thinking"


def test_advisor_respond_bridges_trailing_tool_result_after_thinking_only_turn_or_round_limit():
    from langchain_anthropic.chat_models import _format_messages

    from agentic.advisor import MAX_TOOL_ROUNDS, run_advisor

    series = make_series()
    pending = run(series, decide=lambda _w, _p: None)["pending"]
    answer = {"recommendation": "hold", "confidence": "medium", "rationale": "Steady.", "factors": []}

    # Case 1: final AIMessage has only thinking + whitespace text -> dropped, bridged cleanly before RESPOND_INSTRUCTION
    thinking_only_model = _capture_model(
        [
            AIMessage(
                content=[{"type": "thinking", "thinking": "Check sales", "signature": "sig-a"}],
                tool_calls=[{"name": "get_sales_history", "args": {"weeks": 4}, "id": "call-a"}],
            ),
            AIMessage(
                content=[
                    {"type": "thinking", "thinking": "Done", "signature": "sig-b"},
                    {"type": "text", "text": "   "},
                ],
            ),
        ],
        answer,
    )
    run_advisor(thinking_only_model, series, pending)
    _, formatted_1 = _format_messages(thinking_only_model.respond_calls[0], model="claude-sonnet-5-5")
    assert formatted_1[-2]["role"] == "assistant"
    assert formatted_1[-2]["content"]
    assert formatted_1[-1]["role"] == "user"
    assert isinstance(formatted_1[-1]["content"], str)

    # Case 2: MAX_TOOL_ROUNDS exceeded -> trailing unrun tool call dropped, ToolMessage bridged cleanly
    limit_turns = [
        AIMessage(
            content=[{"type": "thinking", "thinking": f"Round {i}", "signature": f"sig-{i}"}],
            tool_calls=[{"name": "get_sales_history", "args": {"weeks": 4}, "id": f"call-{i}"}],
        )
        for i in range(MAX_TOOL_ROUNDS + 2)
    ]
    limit_model = _capture_model(limit_turns, answer)
    run_advisor(limit_model, series, pending)
    _, formatted_2 = _format_messages(limit_model.respond_calls[0], model="claude-sonnet-5-5")
    assert formatted_2[-2]["role"] == "assistant"
    assert formatted_2[-1]["role"] == "user"
    assert isinstance(formatted_2[-1]["content"], str)
    assert all(
        block["type"] not in ("thinking", "redacted_thinking")
        for msg in formatted_2
        if isinstance(msg["content"], list)
        for block in msg["content"]
    )


def test_chatbot_finalize_flattens_thinking_and_tool_blocks_on_round_limit():
    from langchain_anthropic.chat_models import _format_messages

    from agentic.chatbot import MAX_TOOL_ROUNDS, run_chatbot
    from agentic.checkpoint_reader import RecordingInMemorySaver

    saver = RecordingInMemorySaver()
    tool_turns = [
        AIMessage(
            content=[{"type": "thinking", "thinking": f"Inspect {i}", "signature": f"sig-{i}"}],
            tool_calls=[{"name": "list_recent_advisor_runs", "args": {"limit": 5}, "id": f"call-{i}"}],
        )
        for i in range(MAX_TOOL_ROUNDS + 1)
    ]
    final_turn = AIMessage(content="No saved advisor runs exist yet.")
    model = _capture_model([*tool_turns, final_turn], {})

    result = run_chatbot(model, saver, "Show recent advisor runs")

    assert result["reply"] == "No saved advisor runs exist yet."
    assert len(model.bare_calls) == 1
    _, formatted = _format_messages(model.bare_calls[0], model="claude-sonnet-5-5")
    block_types = [
        block["type"]
        for msg in formatted
        if isinstance(msg["content"], list)
        for block in msg["content"]
    ]
    assert not (set(block_types) & {"thinking", "redacted_thinking", "tool_use", "tool_result"})
    assert "list_recent_advisor_runs" in str(formatted[-1]["content"])


"""Chatbot agent that explains the AI advisor's thinking process from saved LangGraph checkpoints.

Read-only and stateless on the server: the browser sends the current conversation history and an optional
selected `thread_id` (and/or `store_id`). The chatbot inspects `advisor_checkpoints` and
`advisor_checkpoint_writes` (or the local in-memory fallback when DATA_SOURCE=files) through two tools:
  - list_recent_advisor_runs
  - get_advisor_run_trace
"""

from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from agentic.checkpoint_reader import get_run_trace, list_recent_runs, message_text

MAX_TOOL_ROUNDS = 4
MAX_HISTORY_MESSAGES = 20
MAX_RUNS_LIST = 15

SYSTEM_PROMPT = (
    "You are an assistant that explains how the AI Forecast Advisor reached its recommendations in the "
    "Agentic Demand Forecasting demo. The demo separates model recommendations (Static Model Recommendation "
    "and Agentic Model Recommendation) from human-published forecasts (Manual Published Forecast and "
    "Agent-Assisted Published Forecast). The AI Advisor advises ONLY on the planner's Agent-Assisted "
    "Published Forecast and the Agentic Model Recommendation's alpha parameter; it never changes the "
    "separate Manual Published Forecast or Static Model benchmark. "
    "You have read-only access to the advisor's saved LangGraph checkpoints "
    "(from advisor_checkpoints and advisor_checkpoint_writes). "
    "When the user asks why a decision was made, what data or tools were used, which procedure was chosen, "
    "or asks to compare recent runs, call your tools to inspect the actual saved checkpoint(s) first. "
    "If the user already has a selected checkpoint thread_id in context, inspect that thread unless they ask "
    "about another run or a comparison across runs. "
    "Base every number, tool name, week, procedure, and piece of evidence strictly on the checkpoint trace; "
    "never invent facts that are not in the checkpoint. If no checkpoints exist yet, explain clearly that the "
    "user should click 'Ask AI Agent' on a decision card first so a run is saved. Keep answers concise, clear, "
    "and easy to follow for both planners and non-technical audiences."
    "Data may change between prompts, this is most likely due to having more context available from newly saved checkpoints."
    
)


class ChatState(MessagesState):
    tool_rounds: int


def make_chatbot_tools(saver: BaseCheckpointSaver, default_store_id: int | None = None) -> list[BaseTool]:
    """Read-only tools for inspecting the latest advisor checkpoints."""

    @tool
    def list_recent_advisor_runs(limit: int = 8, store_id: int | None = None) -> dict:
        """List the most recent saved AI advisor runs (newest first) with their thread_id, timestamp, store_id,
        decision week, selected MongoDB procedure, tools used, and final recommendation."""
        capped = max(1, min(int(limit), MAX_RUNS_LIST))
        effective_store = store_id if store_id is not None else default_store_id
        runs = list_recent_runs(saver, limit=capped, store_id=effective_store)
        return {"count": len(runs), "store_filter": effective_store, "runs": runs}

    @tool
    def get_advisor_run_trace(thread_id: str) -> dict:
        """Read the full step-by-step thinking trace for one advisor checkpoint thread: metadata, selected
        procedure, question, model reasoning, every tool call with arguments and results, and final suggestion."""
        trace = get_run_trace(saver, thread_id.strip())
        if trace is None:
            return {"found": False, "error": f"No saved advisor checkpoint found for thread_id '{thread_id}'."}
        return {"found": True, **trace}

    return [list_recent_advisor_runs, get_advisor_run_trace]


def _messages_for_text_only_reply(messages: list[BaseMessage], instruction: str) -> list[BaseMessage]:
    """Flatten tool calls, tool results, and thinking blocks so bare `model.invoke` (no tools bound) succeeds."""
    cleaned: list[BaseMessage] = []
    tool_results: list[str] = []
    for msg in messages:
        if isinstance(msg, (SystemMessage, HumanMessage)):
            cleaned.append(msg)
        elif isinstance(msg, AIMessage):
            if text := message_text(msg.content):
                cleaned.append(AIMessage(text))
        elif isinstance(msg, ToolMessage):
            tool_name = msg.name or "tool"
            tool_results.append(f"- {tool_name}: {message_text(msg.content)}")

    final_prompt = instruction
    if tool_results:
        final_prompt = "Checkpoint tool results gathered so far:\n" + "\n".join(tool_results) + f"\n\n{instruction}"
    cleaned.append(HumanMessage(final_prompt))
    return cleaned


def build_chatbot_graph(model: BaseChatModel, tools: list[BaseTool]):
    """Simple read-only tool loop bounded by MAX_TOOL_ROUNDS."""
    model_with_tools = model.bind_tools(tools)

    def agent(state: ChatState) -> dict:
        response = model_with_tools.invoke(state["messages"])
        return {"messages": [response], "tool_rounds": state["tool_rounds"] + bool(response.tool_calls)}

    def route_after_agent(state: ChatState) -> str:
        last = state["messages"][-1]
        wants_tools = isinstance(last, AIMessage) and bool(last.tool_calls)
        return "tools" if wants_tools and state["tool_rounds"] <= MAX_TOOL_ROUNDS else "finalize"

    def finalize(state: ChatState) -> dict:
        last = state["messages"][-1]
        # If the model hit the tool-round limit while still requesting tools, ask it to answer with what it has.
        if isinstance(last, AIMessage) and last.tool_calls:
            prompt_messages = _messages_for_text_only_reply(
                state["messages"][:-1],
                "Answer the user's question now using only the checkpoint information already gathered.",
            )
            reply = model.invoke(prompt_messages)
            return {"messages": [reply]}
        return {}

    builder = StateGraph(ChatState)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("finalize", finalize)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", route_after_agent, ["tools", "finalize"])
    builder.add_edge("tools", "agent")
    builder.add_edge("finalize", END)
    return builder.compile()


def _to_langchain_history(history: list[dict[str, str]]) -> list[BaseMessage]:
    converted: list[BaseMessage] = []
    for item in history[-MAX_HISTORY_MESSAGES:]:
        role: Literal["user", "assistant"] | str = item.get("role", "")
        content = (item.get("content") or "").strip()
        if not content:
            continue
        if role == "user":
            converted.append(HumanMessage(content))
        elif role == "assistant":
            converted.append(AIMessage(content))
    return converted


def run_chatbot(
    model: BaseChatModel,
    saver: BaseCheckpointSaver,
    message: str,
    *,
    history: list[dict[str, str]] | None = None,
    thread_id: str | None = None,
    store_id: int | None = None,
) -> dict:
    """Run one turn of the checkpoint-explainer chatbot and return the reply and metadata."""
    tools = make_chatbot_tools(saver, default_store_id=store_id)
    graph = build_chatbot_graph(model, tools)

    context_hints = []
    if thread_id:
        context_hints.append(f"Currently active advisor checkpoint thread_id in this session: {thread_id}")
    else:
        context_hints.append(
            "No advisor checkpoint is active yet in this session (0 weeks known so far). "
            "If the user asks about the current decision, tell them to click 'Ask AI Agent' on a decision card first "
            "(unless they explicitly ask to inspect past saved runs in MongoDB)."
        )
    if store_id is not None:
        context_hints.append(f"Currently selected store in the UI: Store {store_id}")
    system_content = SYSTEM_PROMPT
    if context_hints:
        system_content = f"{SYSTEM_PROMPT}\n\nUI context:\n" + "\n".join(f"- {h}" for h in context_hints)

    messages: list[BaseMessage] = [
        SystemMessage(system_content),
        *_to_langchain_history(history or []),
        HumanMessage(message.strip()),
    ]
    state = graph.invoke(
        {"messages": messages, "tool_rounds": 0},
        {"recursion_limit": 2 * MAX_TOOL_ROUNDS + 6},
    )

    reply = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, AIMessage) and not msg.tool_calls:
            reply = message_text(msg.content)
            if reply:
                break

    tools_used = sorted({
        call["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for call in msg.tool_calls
    })
    thread_ids_used = sorted({
        str(call["args"]["thread_id"]).strip()
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for call in msg.tool_calls
        if call["name"] == "get_advisor_run_trace" and call.get("args", {}).get("thread_id")
    })
    return {
        "reply": reply or "I couldn't produce an explanation from the saved checkpoints. Please try again.",
        "tools_used": tools_used,
        "thread_ids_used": thread_ids_used,
    }

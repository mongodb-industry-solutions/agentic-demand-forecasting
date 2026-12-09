"""Print the AI agent's saved runs from MongoDB, readable (the checkpoints themselves are stored serialized).

Each AI Agent suggestion made with DATA_SOURCE=mongo is saved as one thread in advisor_checkpoints. Without
arguments this lists the latest runs; with a thread ID it prints that run step by step: the question, what the
model said, every tool it called with its arguments and result, and the final suggestion.

Usage (from backend/):
    uv run --group agentic python -m scripts.show_advisor_runs
    uv run --group agentic python -m scripts.show_advisor_runs advisor-882-week14-1a2b3c4d5e6f
Needs MONGODB_URI and DATABASE_NAME in backend/.env.
"""

import argparse
import json
import os

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agentic.advisor import ADVISOR_CHECKPOINT_COLLECTION, build_advisor_checkpointer
from db.mdb import MongoDBConnector

MAX_RESULT_CHARS = 800
METADATA_KEYS = ("store_id", "decision_week", "decision_week_start", "trigger", "model", "forecast_mode", "decisions")


def _text(content) -> str:
    """A message's text; Anthropic models return a list of blocks."""
    if isinstance(content, str):
        return content.strip()
    return " ".join(block.get("text", "") for block in content if isinstance(block, dict)).strip()


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[:limit]}… ({len(text)} characters)"


def latest_threads(connector: MongoDBConnector, limit: int) -> list[str]:
    """Thread IDs of the most recent runs; checkpoint IDs are time-ordered, so the newest sort last."""
    pipeline = [
        {"$group": {"_id": "$thread_id", "latest": {"$max": "$checkpoint_id"}}},
        {"$sort": {"latest": -1}},
        {"$limit": limit},
    ]
    return [doc["_id"] for doc in connector.get_collection(ADVISOR_CHECKPOINT_COLLECTION).aggregate(pipeline)]


def print_run(saver, thread_id: str) -> None:
    saved = saver.get_tuple({"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}})
    if saved is None:
        raise SystemExit(f"No saved run with thread ID {thread_id}.")
    print(f"Run {thread_id}")
    for key in METADATA_KEYS:
        if key in saved.metadata:
            print(f"  {key}: {saved.metadata[key]}")
    values = saved.checkpoint["channel_values"]
    if proc := values.get("selected_procedure"):
        print(f"\nPROCEDURE: {proc.get('name')} ({proc.get('procedure_id')}) — tools: {', '.join(proc.get('tools', []))}")
        if proc.get("reason"):
            print(f"  reason: {proc['reason']}")
    for message in values.get("messages", []):
        if isinstance(message, SystemMessage):
            print(f"\nSYSTEM PROMPT: {_shorten(message.content, 160)}")
        elif isinstance(message, HumanMessage):
            print(f"\nQUESTION: {message.content}")
        elif isinstance(message, AIMessage):
            if text := _text(message.content):
                print(f"\nMODEL: {text}")
            for call in message.tool_calls:
                print(f"\nCALLS {call['name']}({json.dumps(call['args'])})")
        elif isinstance(message, ToolMessage):
            print(f"RESULT {message.name}: {_shorten(_text(message.content), MAX_RESULT_CHARS)}")
    if "suggestion" in values:
        # Before the API's checks: an Adjust without an amount publishes the forecasting agent's forecast
        print(f"\nSUGGESTION (the model's answer):\n{json.dumps(values['suggestion'], indent=2)}")
    else:
        print("\nNo final suggestion was saved (the run stopped early).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("thread_id", nargs="?", help="a run's thread ID; omit to list the latest runs")
    parser.add_argument("--limit", type=int, default=10, help="how many runs to list")
    args = parser.parse_args()

    if not (os.getenv("MONGODB_URI") and os.getenv("DATABASE_NAME")):  # db.mdb already loaded backend/.env
        raise SystemExit("MONGODB_URI and DATABASE_NAME must be set (backend/.env).")
    connector = MongoDBConnector()
    saver = build_advisor_checkpointer(connector.client, connector.database_name)
    if saver is None:
        raise SystemExit(f"Could not open '{ADVISOR_CHECKPOINT_COLLECTION}'; see the warning above.")

    if args.thread_id:
        print_run(saver, args.thread_id)
        return
    threads = latest_threads(connector, args.limit)
    if not threads:
        print(f"No runs saved in '{ADVISOR_CHECKPOINT_COLLECTION}' yet.")
        return
    print(f"Latest runs in '{ADVISOR_CHECKPOINT_COLLECTION}' (newest first):")
    for thread_id in threads:
        print(f"  {thread_id}")


if __name__ == "__main__":
    main()

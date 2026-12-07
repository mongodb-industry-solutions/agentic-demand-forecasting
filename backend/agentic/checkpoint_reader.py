"""Read and summarize saved advisor runs from LangGraph checkpoints (MongoDB or local in-memory fallback).

Uses only the metadata and state stored in `advisor_checkpoints` and `advisor_checkpoint_writes` (via LangGraph's
MongoDBSaver). When running locally with DATA_SOURCE=files, falls back to a bounded process-local InMemorySaver
so advisor runs from the current session are still inspectable by the chatbot and trace viewer.
"""

from collections import deque
import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.checkpoint.mongodb.utils import dumps_metadata

from agentic.advisor import build_advisor_checkpointer

METADATA_KEYS = ("store_id", "decision_week", "decision_week_start", "trigger", "model", "forecast_mode", "decisions")
MAX_MEMORY_THREADS = 50
DEFAULT_RESULT_CHARS = 2000


class RecordingInMemorySaver(InMemorySaver):
    """InMemorySaver that tracks thread order and store_id from checkpoint metadata for local files mode."""

    def __init__(self, max_threads: int = MAX_MEMORY_THREADS) -> None:
        super().__init__()
        self._max_threads = max_threads
        self._order: deque[str] = deque()
        self._store_by_thread: dict[str, int | None] = {}

    def put(self, config, checkpoint, metadata, new_versions):
        result = super().put(config, checkpoint, metadata, new_versions)
        thread_id = config["configurable"]["thread_id"]
        if thread_id in self._order:
            self._order.remove(thread_id)
        self._order.appendleft(thread_id)
        store_id = (metadata or {}).get("store_id")
        if store_id is None:
            store_id = (config.get("metadata") or {}).get("store_id")
        if store_id is not None or thread_id not in self._store_by_thread:
            self._store_by_thread[thread_id] = store_id
        while len(self._order) > self._max_threads:
            evicted = self._order.pop()
            self._store_by_thread.pop(evicted, None)
            self.storage.pop(evicted, None)
        return result

    def recent_thread_ids(self, limit: int, store_id: int | None = None) -> list[str]:
        threads = [
            tid for tid in self._order
            if store_id is None or self._store_by_thread.get(tid) == store_id
        ]
        return threads[:limit]


_MEMORY_SAVER = RecordingInMemorySaver()


def get_memory_checkpointer() -> RecordingInMemorySaver:
    """Shared process-local fallback checkpointer used when DATA_SOURCE=files."""
    return _MEMORY_SAVER


def resolve_advisor_checkpointer(database) -> tuple[BaseCheckpointSaver, str]:
    """Return (checkpointer, source) where source is 'mongo' or 'memory'."""
    if database is not None:
        saver = build_advisor_checkpointer(database.client, database.name)
        if saver is not None:
            return saver, "mongo"
    return get_memory_checkpointer(), "memory"


def message_text(content: Any) -> str:
    """Extract plain text from a LangChain message content string or block list."""
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            text = block.get("text") or block.get("thinking")
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
    return "\n".join(parts).strip()


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[:limit]}… ({len(text)} chars)"


def _try_parse_json(text: str) -> Any:
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def _extract_metadata(raw: dict | None) -> dict:
    if not isinstance(raw, dict):
        return {}
    return {key: raw[key] for key in METADATA_KEYS if key in raw}


def _extract_steps(values: dict, max_result_chars: int) -> list[dict]:
    steps: list[dict] = []
    procedure = values.get("selected_procedure")
    procedure_inserted = False

    for message in values.get("messages", []):
        if isinstance(message, HumanMessage):
            steps.append({"kind": "question", "content": message_text(message.content)})
            if procedure and not procedure_inserted:
                steps.append({
                    "kind": "procedure",
                    "procedure_id": procedure.get("procedure_id"),
                    "name": procedure.get("name"),
                    "tools": procedure.get("tools", []),
                    "reason": procedure.get("reason", ""),
                })
                procedure_inserted = True
        elif isinstance(message, AIMessage):
            if text := message_text(message.content):
                steps.append({"kind": "model", "content": text})
            for call in message.tool_calls:
                steps.append({"kind": "tool_call", "tool": call["name"], "args": call["args"]})
        elif isinstance(message, ToolMessage):
            raw_text = message_text(message.content)
            steps.append({
                "kind": "tool_result",
                "tool": message.name,
                "content": _truncate(raw_text, max_result_chars),
                "parsed": _try_parse_json(raw_text) if len(raw_text) <= max_result_chars else None,
            })

    if procedure and not procedure_inserted:
        steps.insert(0, {
            "kind": "procedure",
            "procedure_id": procedure.get("procedure_id"),
            "name": procedure.get("name"),
            "tools": procedure.get("tools", []),
            "reason": procedure.get("reason", ""),
        })
    return steps


def _tools_used(values: dict) -> list[str]:
    return sorted({
        call["name"]
        for message in values.get("messages", [])
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    })


def _latest_thread_ids(saver: BaseCheckpointSaver, *, limit: int, store_id: int | None) -> list[str]:
    if isinstance(saver, MongoDBSaver):
        pipeline: list[dict[str, Any]] = []
        if store_id is not None:
            pipeline.append({"$match": {"metadata.store_id": dumps_metadata(saver.serde, store_id)}})
        pipeline += [
            {"$group": {"_id": "$thread_id", "latest": {"$max": "$checkpoint_id"}}},
            {"$sort": {"latest": -1}},
            {"$limit": limit},
        ]
        return [doc["_id"] for doc in saver.checkpoint_collection.aggregate(pipeline)]

    if isinstance(saver, RecordingInMemorySaver):
        return saver.recent_thread_ids(limit=limit, store_id=store_id)

    # Generic InMemorySaver fallback (used in tests)
    if hasattr(saver, "storage"):
        ranked = []
        for tid, namespaces in saver.storage.items():
            ns_map = namespaces.get("", {})
            if not ns_map:
                continue
            latest_id = max(ns_map.keys())
            saved = saver.get_tuple({"configurable": {"thread_id": tid, "checkpoint_ns": ""}})
            if saved is None:
                continue
            if store_id is not None and (saved.metadata or {}).get("store_id") != store_id:
                continue
            ranked.append((latest_id, tid))
        ranked.sort(reverse=True)
        return [tid for _, tid in ranked[:limit]]
    return []


def list_recent_runs(
    saver: BaseCheckpointSaver,
    *,
    limit: int = 10,
    store_id: int | None = None,
) -> list[dict]:
    """Summarize the most recent advisor runs (newest first) using only checkpoint metadata and state."""
    thread_ids = _latest_thread_ids(saver, limit=max(1, min(limit, 50)), store_id=store_id)
    runs = []
    for thread_id in thread_ids:
        saved = saver.get_tuple({"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}})
        if saved is None:
            continue
        values = saved.checkpoint.get("channel_values", {})
        procedure = values.get("selected_procedure")
        runs.append({
            "thread_id": thread_id,
            "timestamp": saved.checkpoint.get("ts"),
            "metadata": _extract_metadata(saved.metadata),
            "selected_procedure": (
                {
                    "procedure_id": procedure.get("procedure_id"),
                    "name": procedure.get("name"),
                    "tools": procedure.get("tools", []),
                    "reason": procedure.get("reason", ""),
                }
                if isinstance(procedure, dict)
                else None
            ),
            "suggestion": values.get("suggestion"),
            "tools_used": _tools_used(values),
            "step_count": len(_extract_steps(values, max_result_chars=200)),
        })
    return runs


def get_run_trace(
    saver: BaseCheckpointSaver,
    thread_id: str,
    *,
    max_result_chars: int = DEFAULT_RESULT_CHARS,
) -> dict | None:
    """Full readable trace for one advisor run from advisor_checkpoints and advisor_checkpoint_writes."""
    saved = saver.get_tuple({"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}})
    if saved is None:
        return None
    values = saved.checkpoint.get("channel_values", {})
    steps = _extract_steps(values, max_result_chars=max_result_chars)
    checkpoints_count = None
    writes_count = None
    if isinstance(saver, MongoDBSaver):
        checkpoints_count = saver.checkpoint_collection.count_documents({"thread_id": thread_id})
        writes_count = saver.writes_collection.count_documents({"thread_id": thread_id})
    elif hasattr(saver, "storage"):
        checkpoints_count = len(saver.storage.get(thread_id, {}).get("", {}))
        writes_count = sum(1 for key in getattr(saver, "writes", {}) if key[0] == thread_id)

    return {
        "thread_id": thread_id,
        "timestamp": saved.checkpoint.get("ts"),
        "metadata": _extract_metadata(saved.metadata),
        "selected_procedure": values.get("selected_procedure"),
        "suggestion": values.get("suggestion"),
        "tools_used": _tools_used(values),
        "steps": steps,
        "checkpoints_count": checkpoints_count,
        "writes_count": writes_count,
    }

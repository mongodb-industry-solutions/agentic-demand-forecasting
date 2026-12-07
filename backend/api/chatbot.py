"""Chatbot endpoints for inspecting advisor checkpoints and explaining the AI advisor's reasoning."""

import logging
import os
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from api.data_source import mongo_database

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chatbot", tags=["chatbot"])

MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_ITEMS = 20


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: list[ChatHistoryItem] = Field(default_factory=list, max_length=MAX_HISTORY_ITEMS)
    thread_id: str | None = None
    store_id: int | None = None


def _get_store():
    try:
        from agentic.checkpoint_reader import resolve_advisor_checkpointer
    except ImportError as exc:
        raise HTTPException(503, "The chatbot needs the agentic dependency group (LangGraph).") from exc
    return resolve_advisor_checkpointer(mongo_database())


@router.get("/runs")
def get_advisor_runs(
    limit: int = Query(10, ge=1, le=50),
    store_id: int | None = Query(None, ge=1),
):
    """Latest saved advisor runs from advisor_checkpoints (or local in-memory fallback), newest first."""
    try:
        from agentic.checkpoint_reader import list_recent_runs
    except ImportError as exc:
        raise HTTPException(503, "The chatbot needs the agentic dependency group (LangGraph).") from exc

    saver, source = _get_store()
    try:
        runs = list_recent_runs(saver, limit=limit, store_id=store_id)
    except Exception:
        logger.exception("Failed to list advisor checkpoints")
        raise HTTPException(503, "Could not read saved advisor checkpoints.")
    return {"source": source, "runs": runs}


@router.get("/runs/{thread_id}")
def get_advisor_run_detail(thread_id: str):
    """Readable step-by-step checkpoint trace for one advisor run."""
    from agentic.checkpoint_reader import get_run_trace

    saver, source = _get_store()
    try:
        trace = get_run_trace(saver, thread_id)
    except Exception:
        logger.exception("Failed to load advisor checkpoint '%s'", thread_id)
        raise HTTPException(503, "Could not read the requested advisor checkpoint.")
    if trace is None:
        raise HTTPException(404, f"No saved advisor checkpoint found for '{thread_id}'.")
    return {"source": source, **trace}


@router.post("/message")
def post_chat_message(payload: ChatRequest):
    """Ask the chatbot to explain the thinking process behind saved advisor decisions."""
    try:
        from agentic.chatbot import run_chatbot
        from agentic.llm import LLMNotConfiguredError, build_chat_model
    except ImportError as exc:
        raise HTTPException(503, "The chatbot needs the agentic dependency group (LangGraph).") from exc
    try:
        model = build_chat_model()
    except LLMNotConfiguredError as exc:
        raise HTTPException(503, str(exc)) from exc

    saver, source = _get_store()
    try:
        result = run_chatbot(
            model,
            saver,
            payload.message,
            history=[item.model_dump() for item in payload.history],
            thread_id=payload.thread_id,
            store_id=payload.store_id,
        )
    except Exception:
        logger.exception("Chatbot failed to answer question")
        raise HTTPException(502, "The chatbot could not produce an answer. Check the LLM settings and try again.")
    return {
        **result,
        "source": source,
        "model": os.environ["LLM_MODEL"],
    }

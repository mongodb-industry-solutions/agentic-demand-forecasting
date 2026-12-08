"use server";

import { fetchBackend, postBackend } from "@/lib/utils/backendFetch";

const THREAD_ID_PATTERN = /^[a-zA-Z0-9._:-]{1,128}$/;

/**
 * Fetch the latest saved advisor runs from advisor_checkpoints (or local session fallback).
 * @param params `{ storeId, limit }`
 */
export async function getAdvisorRuns({ storeId = null, limit = 10 } = {}) {
  const safeLimit = Number.isInteger(limit) ? Math.max(1, Math.min(limit, 50)) : 10;
  const safeStore = Number.isInteger(storeId) && storeId > 0 ? storeId : null;
  return fetchBackend("/api/chatbot/runs", { limit: safeLimit, store_id: safeStore });
}

/**
 * Fetch the readable step-by-step checkpoint trace for one advisor thread.
 * @param threadId checkpoint thread_id from advisor_checkpoints
 */
export async function getAdvisorRunTrace(threadId) {
  if (typeof threadId !== "string" || !THREAD_ID_PATTERN.test(threadId)) {
    return { error: "Invalid checkpoint thread ID" };
  }
  return fetchBackend(`/api/chatbot/runs/${encodeURIComponent(threadId)}`);
}

/**
 * Send one chat turn to the checkpoint-explainer chatbot. Conversation history lives in the browser.
 * @param params `{ message, history, threadId, storeId }`
 */
export async function sendChatMessage({ message, history = [], threadId = null, storeId = null }) {
  const trimmed = typeof message === "string" ? message.trim() : "";
  if (!trimmed) return { error: "Please enter a question." };
  const safeHistory = Array.isArray(history)
    ? history
        .filter((item) => item && (item.role === "user" || item.role === "assistant") && typeof item.content === "string")
        .slice(-20)
        .map((item) => ({ role: item.role, content: item.content }))
    : [];
  const safeThread = typeof threadId === "string" && THREAD_ID_PATTERN.test(threadId) ? threadId : null;
  const safeStore = Number.isInteger(storeId) && storeId > 0 ? storeId : null;

  return postBackend("/api/chatbot/message", {
    message: trimmed,
    history: safeHistory,
    thread_id: safeThread,
    store_id: safeStore,
  });
}

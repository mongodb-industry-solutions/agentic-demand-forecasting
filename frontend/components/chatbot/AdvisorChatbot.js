"use client";

import Button from "@leafygreen-ui/button";
import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";
import { useEffect, useRef, useState } from "react";

import { GRID_COLOR, SURFACE_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate } from "@/lib/utils/forecastChart";
import MarkdownMessage from "./MarkdownMessage";
import TracePanel from "./TracePanel";
import { useAdvisorChatbot } from "./useAdvisorChatbot";

const STARTER_PROMPTS = [
  "Why did the advisor make this recommendation?",
  "Which procedure and tools did it use?",
  "What evidence mattered most in this checkpoint?",
];

const formatRunOption = (run) => {
  const store = run.metadata?.store_id != null ? `Store ${run.metadata.store_id}` : "Store";
  const week = run.metadata?.decision_week != null ? `Weeks 1–${run.metadata.decision_week}` : "";
  const rec = run.suggestion?.recommendation ? run.suggestion.recommendation.toUpperCase() : "INCOMPLETE";
  const time = run.timestamp
    ? new Date(run.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : "";
  return [store, week, rec, time].filter(Boolean).join(" · ");
};

/**
 * Floating bottom-right "Chatbot" pill on /demo. Opens a drawer where the user can inspect the
 * latest advisor checkpoints (advisor_checkpoints + advisor_checkpoint_writes) and ask natural-
 * language questions about the advisor's thinking process.
 */
export default function AdvisorChatbot({ activeStoreId, latestSessionRun, refreshKey }) {
  const chat = useAdvisorChatbot({ activeStoreId, latestSessionRun, refreshKey });
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    if (chat.isOpen) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [chat.isOpen, chat.messages, chat.sending]);

  const selectedRun = chat.activeRun;

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!draft.trim() || chat.sending) return;
    const text = draft;
    setDraft("");
    chat.handleSend(text);
  };

  if (!chat.isOpen) {
    const activeWeek = selectedRun?.metadata?.decision_week;
    return (
      <button
        type="button"
        onClick={() => chat.setIsOpen(true)}
        aria-label="Open Chatbot"
        className="fixed bottom-5 right-5 z-50 flex cursor-pointer items-center gap-2 rounded-full px-4 py-2.5 text-sm font-semibold shadow-lg transition-transform hover:scale-105"
        style={{
          background: palette.green.dark2,
          color: palette.white,
          border: `1px solid ${palette.green.dark1}`,
        }}
      >
        <Icon glyph="Sparkle" size={16} fill={palette.white} />
        <span>Chatbot</span>
        {activeWeek != null && (
          <span
            className="rounded-full px-1.5 py-0.5 text-[11px] font-bold"
            style={{ background: palette.green.base, color: palette.green.dark3 }}
          >
            Wk {activeWeek}
          </span>
        )}
      </button>
    );
  }

  return (
    <section
      aria-label="Advisor Chatbot"
      className="fixed bottom-5 right-5 z-50 flex h-155 max-h-[calc(100vh-5.5rem)] w-110 max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl shadow-2xl"
      style={{ background: SURFACE_COLOR, border: `1px solid ${GRID_COLOR}` }}
    >
      <header
        className="flex items-center justify-between gap-2 px-3.5 py-2.5"
        style={{ background: palette.green.dark2, color: palette.white }}
      >
        <div className="flex items-center gap-2">
          <Icon glyph="Sparkle" size={16} fill={palette.white} />
          <div className="flex flex-col leading-tight">
            <span className="text-sm font-semibold">Chatbot</span>
            <span className="text-[11px] opacity-85">Inspect advisor decision checkpoints</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {chat.source && (
            <span
              className="rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase"
              style={{ background: palette.green.dark3, color: palette.green.light2 }}
            >
              {chat.source === "mongo" ? "MongoDB" : "Local session"}
            </span>
          )}
          <button
            type="button"
            onClick={() => chat.setIsOpen(false)}
            aria-label="Close Chatbot"
            className="cursor-pointer rounded px-1.5 py-0.5 text-base leading-none hover:opacity-80"
            style={{ color: palette.white }}
          >
            ×
          </button>
        </div>
      </header>

      <div
        className="flex flex-col gap-2 px-3.5 py-2 text-xs"
        style={{ borderBottom: `1px solid ${GRID_COLOR}`, background: palette.gray.light3 }}
      >
        <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px]">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className="rounded-full px-2 py-0.5 font-medium"
              style={{ background: palette.white, color: TEXT_PRIMARY, border: `1px solid ${GRID_COLOR}` }}
            >
              {selectedRun
                ? `Information known so far: Weeks 1–${selectedRun.metadata?.decision_week ?? "?"}${
                    selectedRun.metadata?.decision_week_start
                      ? ` (${formatDate(selectedRun.metadata.decision_week_start)})`
                      : ""
                  }`
                : "Information known so far: 0 weeks"}
            </span>
            {selectedRun?.suggestion?.recommendation && (
              <span
                className="rounded-full px-2 py-0.5 font-semibold uppercase"
                style={
                  selectedRun.suggestion.recommendation === "adjust"
                    ? { background: palette.purple.light3, color: palette.purple.dark2, border: `1px solid ${palette.purple.light2}` }
                    : { background: palette.blue.light3, color: palette.blue.dark2, border: `1px solid ${palette.blue.light2}` }
                }
              >
                {selectedRun.suggestion.recommendation}
              </span>
            )}
          </div>
          {chat.messages.length > 0 && (
            <button
              type="button"
              onClick={chat.handleClearChat}
              className="cursor-pointer underline hover:opacity-80"
              style={{ color: TEXT_SECONDARY }}
            >
              Clear chat
            </button>
          )}
        </div>

        <p className="text-[11px] leading-snug" style={{ color: TEXT_SECONDARY }}>
          To update chatbot context, summon a suggestion from the AI Agent on any review.
        </p>

        <details className="text-[11px]" style={{ color: TEXT_SECONDARY }}>
          <summary className="cursor-pointer select-none font-medium" style={{ color: TEXT_SECONDARY }}>
            Advanced options
          </summary>
          <div className="mt-1.5 flex flex-col gap-1.5">
            <div className="flex items-center gap-1.5">
              <select
                aria-label="Select saved advisor checkpoint"
                className="min-w-0 flex-1 rounded border bg-white px-2 py-1 text-xs font-[inherit]"
                style={{ borderColor: GRID_COLOR, color: TEXT_PRIMARY }}
                value={chat.selectedThreadId ?? ""}
                onChange={(e) => chat.handleSelectThread(e.target.value)}
                disabled={chat.runsLoading || chat.runs.length === 0}
              >
                <option value="">Current session (0 weeks until Ask AI Agent)</option>
                {chat.runs.map((run) => (
                  <option key={run.thread_id} value={run.thread_id}>
                    {formatRunOption(run)}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => chat.refreshRuns()}
                disabled={chat.runsLoading}
                className="cursor-pointer rounded border bg-white px-2 py-1 text-xs font-medium hover:opacity-80 disabled:opacity-50"
                style={{ borderColor: GRID_COLOR, color: TEXT_PRIMARY }}
              >
                {chat.runsLoading ? "…" : "Refresh"}
              </button>
            </div>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="checkbox"
                checked={chat.allStores}
                onChange={(e) => chat.setAllStores(e.target.checked)}
              />
              <span>Include other stores (otherwise Store {activeStoreId})</span>
            </label>
          </div>
        </details>
        {chat.runsError && (
          <p role="alert" style={{ color: palette.red.dark2 }}>
            {chat.runsError}
          </p>
        )}
      </div>

      <TracePanel
        selectedRun={selectedRun}
        trace={chat.trace}
        loading={chat.traceLoading}
        error={chat.traceError}
        expanded={chat.traceExpanded}
        onToggle={() => chat.setTraceExpanded((prev) => !prev)}
      />

      <div className="flex flex-1 flex-col gap-2.5 overflow-y-auto px-3.5 py-3 text-sm">
        {chat.messages.length === 0 ? (
          <div className="flex flex-col gap-2.5">
            <p className="text-xs leading-relaxed" style={{ color: TEXT_SECONDARY }}>
              {selectedRun
                ? "Ask why the AI made this call, or compare with an earlier week."
                : "Click Ask AI Agent on a decision card — its context will load here automatically."}
            </p>
            {selectedRun && (
              <div className="flex flex-wrap gap-1.5">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={chat.sending}
                    onClick={() => chat.handleSend(prompt)}
                    className="cursor-pointer rounded-full px-2.5 py-1 text-left text-xs transition-colors hover:opacity-85 disabled:opacity-50"
                    style={{
                      background: palette.green.light3,
                      color: palette.green.dark2,
                      border: `1px solid ${palette.green.light2}`,
                    }}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          chat.messages.map((msg, idx) => {
            if (msg.role === "notice") {
              return (
                <div
                  key={idx}
                  className="my-0.5 text-center text-[10px] font-medium"
                  style={{ color: TEXT_SECONDARY }}
                >
                  — {msg.content} —
                </div>
              );
            }
            const isUser = msg.role === "user";
            return (
              <div key={idx} className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}>
                <div
                  className={`max-w-[92%] rounded-lg px-3 py-2 text-xs leading-relaxed ${isUser ? "whitespace-pre-wrap" : ""}`}
                  style={
                    isUser
                      ? { background: palette.green.dark2, color: palette.white }
                      : {
                          background: palette.gray.light3,
                          color: TEXT_PRIMARY,
                          border: `1px solid ${GRID_COLOR}`,
                        }
                  }
                >
                  {isUser ? msg.content : <MarkdownMessage content={msg.content} />}
                </div>
                {!isUser && msg.toolsUsed?.length > 0 && (
                  <span className="mt-0.5 text-[10px]" style={{ color: TEXT_SECONDARY }}>
                    Read checkpoints via: {msg.toolsUsed.join(", ")}
                  </span>
                )}
              </div>
            );
          })
        )}

        {chat.sending && (
          <div className="flex items-center gap-2 text-xs" style={{ color: TEXT_SECONDARY }}>
            <span className="h-2 w-2 animate-pulse rounded-full" style={{ background: palette.green.dark1 }} />
            Inspecting advisor checkpoints…
          </div>
        )}

        {chat.chatError && (
          <p role="alert" className="rounded p-2 text-xs" style={{ background: palette.red.light3, color: palette.red.dark2 }}>
            {chat.chatError}
          </p>
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex items-center gap-2 px-3 py-2.5"
        style={{ borderTop: `1px solid ${GRID_COLOR}`, background: SURFACE_COLOR }}
      >
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Ask about the advisor's reasoning…"
          aria-label="Ask about the advisor's reasoning"
          disabled={chat.sending}
          className="min-w-0 flex-1 rounded-md border px-2.5 py-1.5 text-xs font-[inherit] focus:outline-none"
          style={{ borderColor: GRID_COLOR, color: TEXT_PRIMARY }}
        />
        <Button type="submit" size="small" variant="primary" disabled={chat.sending || !draft.trim()}>
          Send
        </Button>
      </form>
    </section>
  );
}

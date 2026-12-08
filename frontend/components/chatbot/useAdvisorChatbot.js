"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getAdvisorRuns, getAdvisorRunTrace, sendChatMessage } from "@/lib/actions/chatbot";

/**
 * Client state for the floating advisor-checkpoint chatbot. Starts fresh at 0 weeks known until
 * the user runs "Ask AI Agent" in this session (which immediately updates the active context) or
 * manually picks a past saved checkpoint under Advanced options.
 */
export function useAdvisorChatbot({ activeStoreId, latestSessionRun, refreshKey }) {
  const [isOpen, setIsOpen] = useState(false);
  const [allStores, setAllStores] = useState(false);
  const [runs, setRuns] = useState([]);
  const [source, setSource] = useState(null);
  const [runsLoading, setRunsLoading] = useState(false);
  const [runsError, setRunsError] = useState(null);

  const [selectedThreadId, setSelectedThreadId] = useState(null);
  const [trace, setTrace] = useState(null);
  const [traceLoading, setTraceLoading] = useState(false);
  const [traceError, setTraceError] = useState(null);
  const [traceExpanded, setTraceExpanded] = useState(false);

  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState(null);

  const lastAutoThreadRef = useRef(null);
  const latestSessionRef = useRef(latestSessionRun);
  latestSessionRef.current = latestSessionRun;
  const refreshRequestIdRef = useRef(0);
  const storeFilter = allStores ? null : activeStoreId;

  const refreshRuns = useCallback(async () => {
    const requestId = ++refreshRequestIdRef.current;
    setRunsLoading(true);
    setRunsError(null);
    const response = await getAdvisorRuns({ storeId: storeFilter, limit: 15 });
    if (requestId !== refreshRequestIdRef.current) return;
    setRunsLoading(false);
    if (response.error) {
      setRunsError(response.error);
      return;
    }
    const nextRuns = response.data?.runs ?? [];
    setRuns(nextRuns);
    setSource(response.data?.source ?? null);
    if (storeFilter != null) {
      const sessionRun = latestSessionRef.current;
      setSelectedThreadId((current) => {
        if (!current) return null;
        const matchesFetched = nextRuns.some((r) => r.thread_id === current);
        const matchesSession = sessionRun?.threadId === current && sessionRun?.storeId === storeFilter;
        return matchesFetched || matchesSession ? current : null;
      });
    }
  }, [storeFilter]);

  // Clear selected thread immediately when switching to a store filter that excludes it
  useEffect(() => {
    if (storeFilter == null || !selectedThreadId) return;
    const matched = runs.find((r) => r.thread_id === selectedThreadId);
    const matchedStore =
      matched?.metadata?.store_id ??
      (latestSessionRun?.threadId === selectedThreadId ? latestSessionRun.storeId : null);
    if (matchedStore != null && matchedStore !== storeFilter) {
      setSelectedThreadId(null);
    }
  }, [storeFilter, selectedThreadId, runs, latestSessionRun]);

  // Load saved runs list when the drawer opens or store filter changes (without auto-selecting old runs)
  useEffect(() => {
    if (isOpen || refreshKey > 0) {
      refreshRuns();
    }
  }, [isOpen, refreshKey, refreshRuns]);

  // Immediately update the chatbot's active context whenever "Ask AI Agent" completes, or reset on restart
  useEffect(() => {
    const nextThreadId = latestSessionRun?.threadId ?? null;
    if (!nextThreadId) {
      if (lastAutoThreadRef.current !== null) {
        lastAutoThreadRef.current = null;
        setSelectedThreadId(null);
        setTrace(null);
        setTraceError(null);
      }
      return;
    }
    if (lastAutoThreadRef.current === nextThreadId) return;
    lastAutoThreadRef.current = nextThreadId;
    setSelectedThreadId(nextThreadId);
    setTrace(null);
    setTraceError(null);
    const weekLabel = latestSessionRun.decisionWeek != null ? `Weeks 1–${latestSessionRun.decisionWeek}` : "latest decision";
    const recLabel = latestSessionRun.recommendation ? ` · ${latestSessionRun.recommendation.toUpperCase()}` : "";
    setMessages((prev) =>
      prev.length > 0
        ? [...prev, { role: "notice", content: `Context updated: Store ${latestSessionRun.storeId} · ${weekLabel}${recLabel}` }]
        : prev
    );
  }, [latestSessionRun]);

  // Load the detailed trace when a run is selected and the trace panel is expanded; clear when unselected
  useEffect(() => {
    if (!selectedThreadId) {
      setTrace(null);
      setTraceError(null);
      return;
    }
    if (!isOpen || !traceExpanded) {
      return;
    }
    let cancelled = false;
    setTraceLoading(true);
    setTraceError(null);
    getAdvisorRunTrace(selectedThreadId).then((response) => {
      if (cancelled) return;
      setTraceLoading(false);
      if (response.error) {
        setTrace(null);
        setTraceError(response.error);
      } else {
        setTrace(response.data);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [isOpen, selectedThreadId, traceExpanded]);

  const handleSelectThread = (threadId) => {
    setSelectedThreadId(threadId || null);
    setTrace(null);
    setTraceError(null);
  };

  // Combine saved run metadata with the instant session snapshot so the pill updates at 0ms latency
  const matchedSavedRun = runs.find((r) => r.thread_id === selectedThreadId) ?? null;
  const activeRun =
    matchedSavedRun ??
    (selectedThreadId &&
    latestSessionRun?.threadId === selectedThreadId &&
    (storeFilter == null || latestSessionRun.storeId === storeFilter)
      ? {
          thread_id: latestSessionRun.threadId,
          metadata: {
            store_id: latestSessionRun.storeId,
            decision_week: latestSessionRun.decisionWeek,
            decision_week_start: latestSessionRun.decisionWeekStart,
          },
          suggestion: latestSessionRun.recommendation
            ? { recommendation: latestSessionRun.recommendation }
            : null,
          selected_procedure: latestSessionRun.procedure,
          step_count: null,
        }
      : null);

  const handleSend = async (rawText) => {
    const text = rawText.trim();
    if (!text || sending) return;
    const historyBefore = messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .map(({ role, content }) => ({ role, content }));
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setSending(true);
    setChatError(null);

    const response = await sendChatMessage({
      message: text,
      history: historyBefore,
      threadId: activeRun?.thread_id ?? null,
      storeId: storeFilter,
    });
    setSending(false);

    if (response.error) {
      setChatError(response.error);
      return;
    }
    const data = response.data;
    setMessages((prev) => [
      ...prev,
      {
        role: "assistant",
        content: data.reply,
        toolsUsed: data.tools_used ?? [],
        threadIdsUsed: data.thread_ids_used ?? [],
        model: data.model ?? null,
      },
    ]);
    if (data.source) setSource(data.source);
  };

  const handleClearChat = () => {
    setMessages([]);
    setChatError(null);
  };

  return {
    isOpen,
    setIsOpen,
    allStores,
    setAllStores,
    runs,
    activeRun,
    source,
    runsLoading,
    runsError,
    refreshRuns,
    selectedThreadId,
    handleSelectThread,
    trace,
    traceLoading,
    traceError,
    traceExpanded,
    setTraceExpanded,
    messages,
    sending,
    chatError,
    handleSend,
    handleClearChat,
  };
}

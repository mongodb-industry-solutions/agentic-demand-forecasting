"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getAiSuggestion } from "@/lib/actions/replay";

const IDLE = { status: "idle", suggestion: null, error: null };

/**
 * On-demand AI second opinion for the pending decision. A result belongs to one decision: it clears
 * when the settings, earlier decisions, or the pending week change, and a late answer for an older
 * decision is ignored.
 * @param params the replay settings `{ storeId, decisions, threshold, seed, metric, forecastMode }` and `pending`
 * @returns `{ status, suggestion, error, handleAsk }` with status "idle" | "loading" | "ready" | "error"
 */
export const useAiSuggestion = ({ storeId, decisions, threshold, seed, metric, forecastMode, pending }) => {
  const decisionsKey = decisions.map((d) => `${d.week}:${d.action}:${d.forecast ?? ""}`).join(",");
  const key = pending
    ? [storeId, threshold, seed, metric, forecastMode, decisionsKey, pending.week_index].join("|")
    : null;
  const [result, setResult] = useState({ key: null, ...IDLE });
  const latestKey = useRef(key);

  useEffect(() => {
    latestKey.current = key;
  }, [key]);

  const handleAsk = useCallback(() => {
    if (!key) return;
    const requestKey = key;
    const settle = (update) => {
      if (latestKey.current === requestKey) setResult({ key: requestKey, ...IDLE, ...update });
    };
    setResult({ key: requestKey, ...IDLE, status: "loading" });
    getAiSuggestion({ storeId, decisions, threshold, seed, metric, forecastMode })
      .then((response) =>
        settle(response.error ? { status: "error", error: response.error } : { status: "ready", suggestion: response.data })
      )
      .catch(() => settle({ status: "error", error: "Request failed" }));
  }, [key, storeId, decisions, threshold, seed, metric, forecastMode]);

  const current = result.key === key ? result : IDLE;
  return { status: current.status, suggestion: current.suggestion, error: current.error, handleAsk };
};

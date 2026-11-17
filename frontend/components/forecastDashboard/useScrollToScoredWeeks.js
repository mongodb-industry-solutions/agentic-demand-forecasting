"use client";

import { useEffect } from "react";

/**
 * Scroll a table container so the first row that has forecasts sits just under its sticky header,
 * instead of opening on the pre-event weeks where every forecast is empty.
 * @param containerRef ref to the scrollable, positioned container
 * @param firstScoredRef ref to the first row with forecast values
 * @param series chart rows; re-runs when the store (and so the series) changes
 */
export const useScrollToScoredWeeks = (containerRef, firstScoredRef, series) => {
  useEffect(() => {
    const container = containerRef.current;
    const row = firstScoredRef.current;
    if (!container || !row) return;
    const headerHeight = container.querySelector("thead")?.offsetHeight ?? 0;
    container.scrollTop = row.offsetTop - headerHeight;
  }, [containerRef, firstScoredRef, series]);
};

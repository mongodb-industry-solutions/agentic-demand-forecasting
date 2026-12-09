"use client";

import { palette } from "@leafygreen-ui/palette";
import { Body } from "@leafygreen-ui/typography";
import { useCallback, useEffect, useRef, useState } from "react";

import { LIVE_CHART_HEIGHT, LIVE_MARKERS, LIVE_SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import {
  DEFAULT_HIDDEN_SERIES,
  PLANNER_BRIEF,
  REFERENCE_LIVE_LINE_KEYS,
  STATUS,
  WEEK_STEP,
} from "@/lib/const/liveDemo";
import {
  buildActivityLog,
  buildCallouts,
  buildLiveRows,
  buildMarkers,
  buildWeekLoop,
  countScoredWeeks,
} from "@/lib/utils/liveDemo";
import ForecastChart from "../forecastDashboard/ForecastChart";
import DecisionPrompt from "./DecisionPrompt";
import { getAloneMark, getAssistedMark, makeDecisionDot } from "./decisionDots";
import DemoIntro from "./DemoIntro";
import DemoSettings from "./DemoSettings";
import EventFeed from "./EventFeed";
import PlaybackControls from "./PlaybackControls";
import RunSummary from "./RunSummary";
import Scoreboard from "./Scoreboard";
import { useAiSuggestion } from "./useAiSuggestion";
import { useLiveDemo } from "./useLiveDemo";
import WeeklyLoop from "./WeeklyLoop";

const SERIES_WITH_MARKERS = LIVE_SERIES.map((series) => {
  if (series.key === "alone") return { ...series, dot: makeDecisionDot(getAloneMark, series.color) };
  if (series.key === "assisted") return { ...series, dot: makeDecisionDot(getAssistedMark, series.color) };
  return series;
});
const COLOR_BY_SERIES = Object.fromEntries(LIVE_SERIES.map((series) => [series.key, series.color]));
const IDLE_HINT_STYLE = { color: TEXT_SECONDARY, background: palette.gray.light3 };
const BRIEF_STYLE = { background: palette.blue.light3, border: `1px solid ${palette.blue.light2}` };

const scrollBehavior = () =>
  window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";

/**
 * The live demo, full width: settings on the left; playback, the weekly pipeline, this week at a
 * glance, your decision and the chart in the middle; the running error and the weekly log on the
 * right. Columns stack on narrower screens.
 */
export default function LiveDemo({ onStoreChange, onSuggestionReady, onSessionReset } = {}) {
  const demo = useLiveDemo();
  const [hiddenSeries, setHiddenSeries] = useState(() => new Set(DEFAULT_HIDDEN_SERIES));
  const { data, rows, pending, revealed, phase, status } = demo;
  const ai = useAiSuggestion({
    storeId: demo.storeId,
    decisions: demo.decisions,
    threshold: demo.threshold,
    seed: demo.seed,
    metric: demo.metric,
    pending,
  });

  useEffect(() => {
    onStoreChange?.(demo.storeId);
  }, [demo.storeId, onStoreChange]);

  useEffect(() => {
    if (status === STATUS.IDLE) {
      onSessionReset?.();
    }
  }, [status, onSessionReset]);

  useEffect(() => {
    if (ai.status === "ready" && ai.suggestion) {
      onSuggestionReady?.({
        threadId: ai.suggestion.checkpoint_thread_id ?? null,
        storeId: demo.storeId,
        decisionWeek: pending ? pending.week_index + 1 : null,
        decisionWeekStart: pending?.week_start ?? null,
        recommendation: ai.suggestion.recommendation ?? null,
        procedure: ai.suggestion.procedure_used ?? null,
      });
    }
  }, [ai.status, ai.suggestion, demo.storeId, pending, onSuggestionReady]);

  const config = data?.config ?? null;
  const current = revealed > 0 ? rows[revealed - 1] : null;
  const isDone = status === STATUS.DONE;
  const loop = buildWeekLoop(rows, revealed, pending, phase, isDone);
  const activeStep = loop?.activeStep ?? null;
  const showNext = activeStep == null || activeStep >= WEEK_STEP.CHECK;
  const chartRows = config ? buildLiveRows(config.week_starts, rows, revealed, pending, showNext) : null;
  const markers = buildMarkers(rows, revealed, pending, activeStep).map((marker) => ({
    x: marker.x,
    ...LIVE_MARKERS[marker.kind],
    chartLabel: marker.isFirst ? LIVE_MARKERS[marker.kind].chartLabel : undefined,
  }));
  const callouts = buildCallouts(rows, revealed, activeStep)
    .filter((callout) => !hiddenSeries.has(callout.series))
    .map((callout) => ({ ...callout, color: COLOR_BY_SERIES[callout.series] }));
  const revealedEventDate = isDone ? (data?.summary?.event_date ?? null) : null; // only at the end
  const defaultThreshold = config?.default_threshold_pct ?? null;
  const threshold = demo.threshold ?? defaultThreshold;
  const isRunning = status === STATUS.PLAYING || status === STATUS.AWAITING;
  const summary = isDone ? (data?.summary ?? null) : null;
  const summaryRef = useRef(null);

  const handleShowResults = useCallback(() => {
    summaryRef.current?.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
  }, []);

  // The reveal sits below the chart, so bring it into view when the run ends
  useEffect(() => {
    if (summary) handleShowResults();
  }, [summary, handleShowResults]);

  const handleToggleSeries = (key) => {
    setHiddenSeries((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  return (
    <Body as="div" className="flex w-full flex-col gap-3 py-2">
      <DemoIntro />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[16rem_minmax(0,1fr)] xl:grid-cols-[16rem_minmax(0,1fr)_21rem]">
        <DemoSettings demo={demo} threshold={threshold} defaultThreshold={defaultThreshold} />

        <div className="flex min-w-0 flex-col gap-3">
          {status === STATUS.IDLE && (
            <p className="rounded-lg p-3 text-sm" style={BRIEF_STYLE}>
              <strong style={{ color: TEXT_PRIMARY }}>{PLANNER_BRIEF.title}</strong>{" "}
              <span style={{ color: TEXT_SECONDARY }}>{PLANNER_BRIEF.body}</span>
            </p>
          )}
          <PlaybackControls
            status={status}
            speed={demo.speed}
            onStart={demo.handleStart}
            onPauseToggle={demo.handlePauseToggle}
            onStep={demo.handleStep}
            onRestart={demo.handleRestart}
            onSpeedChange={demo.setSpeed}
            onShowResults={handleShowResults}
          />
          {demo.error && <p role="alert">{demo.error}</p>}

          <WeeklyLoop loop={loop} isRunning={isRunning} />

          {chartRows ? (
            <div className="flex flex-col gap-1.5">
              <ForecastChart
                series={chartRows}
                eventDate={revealedEventDate}
                seriesDefs={SERIES_WITH_MARKERS}
                endLabels={false}
                hiddenSeries={hiddenSeries}
                onToggleSeries={handleToggleSeries}
                secondaryKeys={REFERENCE_LIVE_LINE_KEYS}
                height={LIVE_CHART_HEIGHT}
                markers={markers}
                callouts={callouts}
              />
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs" style={{ color: TEXT_SECONDARY }}>
                {Object.values(LIVE_MARKERS).map((marker) => (
                  <span key={marker.label} className="flex items-center gap-1.5">
                    <span
                      aria-hidden
                      style={{ height: 12, borderLeft: `2px ${marker.dash ? "dashed" : "solid"} ${marker.color}` }}
                    />
                    {marker.label}
                  </span>
                ))}
                <span>Dots on the purple lines: filled = adjusted, hollow = held</span>
              </div>
            </div>
          ) : (
            <p className="rounded-lg p-6 text-center" style={IDLE_HINT_STYLE}>
              Press <strong>Start the demo</strong> to begin replaying weekly sales. The chart appears here.
            </p>
          )}

          {status === STATUS.AWAITING && pending && (
            <DecisionPrompt
              prompt={pending}
              rows={rows}
              isBusy={false}
              onDecide={demo.handleDecide}
              onAutopilot={demo.handleAutopilot}
              ai={ai}
            />
          )}
          {status === STATUS.LOADING && pending && (
            <DecisionPrompt
              prompt={pending}
              rows={rows}
              isBusy
              onDecide={demo.handleDecide}
              onAutopilot={demo.handleAutopilot}
              ai={ai}
            />
          )}

          {summary && (
            <div ref={summaryRef} className="scroll-mt-4">
              <RunSummary summary={summary} />
            </div>
          )}
        </div>

        <div className="flex flex-col gap-6 lg:col-start-2 xl:col-start-3 xl:row-start-1">
          <Scoreboard rmse={current?.rmse ?? null} scoredWeeks={countScoredWeeks(rows, revealed)} />
          <EventFeed groups={buildActivityLog(rows, revealed, pending, phase, isDone)} />
        </div>
      </div>
    </Body>
  );
}

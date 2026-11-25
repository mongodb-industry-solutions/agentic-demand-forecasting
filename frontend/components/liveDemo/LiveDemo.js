"use client";

import { Body } from "@leafygreen-ui/typography";
import { useState } from "react";

import { LIVE_MARKERS, LIVE_SERIES, TEXT_SECONDARY } from "@/lib/const/chart";
import { DEFAULT_HIDDEN_SERIES, STATUS, WEEK_STEP } from "@/lib/const/liveDemo";
import { STORE_IDS } from "@/lib/const/stores";
import { buildFeed, buildLiveRows, buildMarkers, buildWeekLoop, countScoredWeeks } from "@/lib/utils/liveDemo";
import SweepControls from "../consultantSweep/SweepControls";
import ForecastChart from "../forecastDashboard/ForecastChart";
import DecisionPrompt from "./DecisionPrompt";
import { getAloneMark, getAssistedMark, makeDecisionDot } from "./decisionDots";
import DemoIntro from "./DemoIntro";
import EventFeed from "./EventFeed";
import PlaybackControls from "./PlaybackControls";
import RunSummary from "./RunSummary";
import Scoreboard from "./Scoreboard";
import { useLiveDemo } from "./useLiveDemo";
import WeeklyLoop from "./WeeklyLoop";

const SERIES_WITH_MARKERS = LIVE_SERIES.map((series) => {
  if (series.key === "alone") return { ...series, dot: makeDecisionDot(getAloneMark, series.color) };
  if (series.key === "assisted") return { ...series, dot: makeDecisionDot(getAssistedMark, series.color) };
  return series;
});

/**
 * The live demo: sales arrive a week at a time, the weekly loop shows the agent checking and raising
 * alarms, and the presenter plays the consultant with the agent's input, against the same consultant
 * working alone.
 */
export default function LiveDemo() {
  const demo = useLiveDemo();
  const [hiddenSeries, setHiddenSeries] = useState(() => new Set(DEFAULT_HIDDEN_SERIES));
  const { data, rows, pending, revealed, phase, status } = demo;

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
  }));
  const revealedEventDate = isDone ? (data?.summary?.event_date ?? null) : null; // only at the end
  const defaultThreshold = config?.default_threshold_pct ?? null;
  const threshold = demo.threshold ?? defaultThreshold;
  const isRunning = status === STATUS.PLAYING || status === STATUS.AWAITING;

  const handleStoreChange = (event) => demo.setStoreId(Number(event.target.value));
  const handleThresholdReset = () => demo.setThreshold(null);
  const handleToggleSeries = (key) => {
    setHiddenSeries((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  return (
    <Body as="div" className="flex flex-col gap-4 p-8 w-full max-w-5xl">
      <DemoIntro />

      <div className="flex flex-wrap items-center gap-6">
        <label className="flex items-center gap-2">
          Store
          <select
            className="border rounded px-2 py-1 font-[inherit]"
            value={demo.storeId}
            onChange={handleStoreChange}
          >
            {STORE_IDS.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
        <PlaybackControls
          status={status}
          speed={demo.speed}
          onStart={demo.handleStart}
          onPauseToggle={demo.handlePauseToggle}
          onStep={demo.handleStep}
          onRestart={demo.handleRestart}
          onSpeedChange={demo.setSpeed}
        />
      </div>

      <details className="text-sm">
        <summary className="cursor-pointer">Settings</summary>
        <div className="pt-3">
          <label className="mb-2 flex items-center gap-2">
            Agent forecast
            <select
              className="rounded border px-2 py-1 font-[inherit]"
              value={demo.forecastMode}
              onChange={(event) => demo.setForecastMode(event.target.value)}
            >
              <option value="fixed">Fixed</option>
              <option value="adaptive">Adaptive</option>
            </select>
          </label>
          <p className="mb-3 max-w-3xl" style={{ color: TEXT_SECONDARY }}>
            <strong>Fixed:</strong> the agent&apos;s forecast reacts to new sales at the store&apos;s usual rate
            (its fitted alpha). <strong>Adaptive:</strong> a LangGraph workflow chooses alpha each week from
            recent forecast errors. The hidden Fixed-alpha forecast line is what Consultant alone adopts when
            it adjusts.
          </p>
          <SweepControls
            hideStore
            storeId={demo.storeId}
            onStoreChange={demo.setStoreId}
            threshold={threshold}
            defaultThreshold={defaultThreshold}
            onThresholdChange={demo.setThreshold}
            onReset={handleThresholdReset}
            seed={demo.seed}
            onSeedChange={demo.setSeed}
            onReroll={demo.handleReroll}
            metric={demo.metric}
            onMetricChange={demo.setMetric}
          />
          <p className="pt-2" style={{ color: TEXT_SECONDARY }}>
            Changing a setting restarts the demo. The documented threshold shows once a run has begun.
          </p>
        </div>
      </details>

      {demo.error && <p role="alert">{demo.error}</p>}

      <WeeklyLoop loop={loop} isRunning={isRunning} />

      {status === STATUS.AWAITING && pending && (
        <DecisionPrompt
          prompt={pending}
          isBusy={false}
          onDecide={demo.handleDecide}
          onAutopilot={demo.handleAutopilot}
        />
      )}
      {status === STATUS.LOADING && pending && (
        <DecisionPrompt prompt={pending} isBusy onDecide={demo.handleDecide} onAutopilot={demo.handleAutopilot} />
      )}

      {chartRows && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 flex flex-col gap-2">
            <ForecastChart
              series={chartRows}
              eventDate={revealedEventDate}
              seriesDefs={SERIES_WITH_MARKERS}
              endLabels={false}
              hiddenSeries={hiddenSeries}
              onToggleSeries={handleToggleSeries}
              markers={markers}
            />
            <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm" style={{ color: TEXT_SECONDARY }}>
              {Object.values(LIVE_MARKERS).map((marker) => (
                <span key={marker.label} className="flex items-center gap-2">
                  <span
                    aria-hidden
                    style={{ height: 14, borderLeft: `2px ${marker.dash ? "dashed" : "solid"} ${marker.color}` }}
                  />
                  {marker.label}
                </span>
              ))}
              <span>On consultant lines: filled dot = Adjust, hollow ring = Hold</span>
            </div>
            <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
              Baseline and Fixed-alpha forecast start hidden. Use the legend checkboxes to show or hide lines.
            </p>
          </div>
          <div className="flex flex-col gap-6">
            <Scoreboard rmse={current?.rmse ?? null} scoredWeeks={countScoredWeeks(rows, revealed)} />
            <EventFeed entries={buildFeed(rows, revealed)} />
          </div>
        </div>
      )}

      {status === STATUS.DONE && data?.summary && (
        <RunSummary summary={data.summary} forecastMode={config?.forecast_mode} />
      )}
    </Body>
  );
}

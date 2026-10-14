"use client";

import { Body, H2 } from "@leafygreen-ui/typography";

import { LIVE_SERIES, TEXT_SECONDARY } from "@/lib/const/chart";
import { STATUS } from "@/lib/const/liveDemo";
import { STORE_IDS } from "@/lib/const/stores";
import { buildFeed, buildLiveRows, countScoredWeeks } from "@/lib/utils/liveDemo";
import SweepControls from "../consultantSweep/SweepControls";
import ForecastChart from "../forecastDashboard/ForecastChart";
import DecisionPrompt from "./DecisionPrompt";
import { getAloneMark, getAssistedMark, makeDecisionDot } from "./decisionDots";
import EventFeed from "./EventFeed";
import PlaybackControls from "./PlaybackControls";
import RunSummary from "./RunSummary";
import Scoreboard from "./Scoreboard";
import { useLiveDemo } from "./useLiveDemo";

const SERIES_WITH_MARKERS = LIVE_SERIES.map((series) => {
  if (series.key === "alone") return { ...series, dot: makeDecisionDot(getAloneMark, series.color) };
  if (series.key === "assisted") return { ...series, dot: makeDecisionDot(getAssistedMark, series.color) };
  return series;
});

/**
 * The live demo: sales arrive a week at a time, the agent adapts on its own, and the presenter plays
 * the consultant with the agent's input, against the same consultant working alone.
 */
export default function LiveDemo() {
  const demo = useLiveDemo();
  const { data, rows, pending, revealed, status } = demo;

  const config = data?.config ?? null;
  const current = revealed > 0 ? rows[revealed - 1] : null;
  const chartRows = config ? buildLiveRows(config.week_starts, rows, revealed) : null;
  const revealedEventDate = status === STATUS.DONE ? (data?.summary?.event_date ?? null) : null; // only at the end
  const defaultThreshold = config?.default_threshold_pct ?? null;
  const threshold = demo.threshold ?? defaultThreshold;

  const handleStoreChange = (event) => demo.setStoreId(Number(event.target.value));
  const handleThresholdReset = () => demo.setThreshold(null);

  return (
    <Body as="div" className="flex flex-col gap-4 p-8 w-full max-w-5xl">
      <header>
        <H2>Forecasting through a shock</H2>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          Sales arrive one week at a time. The agent adapts by itself. You play the consultant: at each
          review you either adjust the forecast or hold it. The agent gives you its input, and the same
          consultant working without it runs alongside.
        </p>
      </header>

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
      {status === STATUS.IDLE && !demo.error && (
        <p style={{ color: TEXT_SECONDARY }}>Press Start to begin the first weeks of sales.</p>
      )}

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
            <ForecastChart series={chartRows} eventDate={revealedEventDate} seriesDefs={SERIES_WITH_MARKERS} endLabels={false} />
            <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
              A filled dot on a consultant line means it adjusted that week; a hollow ring means it held.
            </p>
          </div>
          <div className="flex flex-col gap-6">
            <Scoreboard rmse={current?.rmse ?? null} scoredWeeks={countScoredWeeks(rows, revealed)} />
            <EventFeed entries={buildFeed(rows, revealed)} />
          </div>
        </div>
      )}

      {status === STATUS.DONE && data?.summary && <RunSummary summary={data.summary} />}
    </Body>
  );
}

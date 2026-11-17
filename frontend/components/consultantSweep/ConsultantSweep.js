"use client";

import { Body, H2 } from "@leafygreen-ui/typography";

import { CHART_HEIGHT, SWEEP_SERIES, TEXT_SECONDARY } from "@/lib/const/chart";
import { mergeConsultantSeries } from "@/lib/utils/consultantSweep";
import { formatDate } from "@/lib/utils/forecastChart";
import ForecastChart from "../forecastDashboard/ForecastChart";
import SweepControls from "./SweepControls";
import SweepCurve from "./SweepCurve";
import SweepMetrics from "./SweepMetrics";
import { useConsultantSweep } from "./useConsultantSweep";

/**
 * Interactive section: move the consultant's threshold, review timing and deviation measure and
 * watch its line and error change against the fixed baseline and agentic lines.
 */
export default function ConsultantSweep() {
  const sweep = useConsultantSweep();
  const { fixed, consultant, curve } = sweep;

  const defaultThreshold = consultant?.model.default_threshold_pct ?? null;
  const threshold = sweep.threshold ?? defaultThreshold;
  const handleReset = () => sweep.setThreshold(null);
  const handleThresholdChange = (value) => sweep.setThreshold(value);

  return (
    <Body as="div" className="flex flex-col gap-4 p-8 w-full max-w-5xl">
      <header>
        <H2>Try the consultant yourself</H2>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          A human planner reviews about once a month and only changes the forecast if it has clearly
          missed. Change the settings and see whether the result depends on them. Baseline and agentic
          stay as they were.
        </p>
      </header>

      <SweepControls
        storeId={sweep.storeId}
        onStoreChange={sweep.setStoreId}
        threshold={threshold}
        defaultThreshold={defaultThreshold}
        onThresholdChange={handleThresholdChange}
        onReset={handleReset}
        seed={sweep.seed}
        onSeedChange={sweep.setSeed}
        onReroll={sweep.handleReroll}
        metric={sweep.metric}
        onMetricChange={sweep.setMetric}
      />

      <div className="flex flex-col gap-4" style={{ minHeight: CHART_HEIGHT }}>
        {!(fixed && consultant) && !sweep.error && <p>Loading…</p>}
        {sweep.error && <p role="alert">{sweep.error}</p>}
        {fixed && consultant && (
          <>
            <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
              Store {fixed.store}: competitor opened {formatDate(fixed.event_date)}.
            </p>
            <ForecastChart
              series={mergeConsultantSeries(fixed.series, consultant)}
              eventDate={fixed.event_date}
              seriesDefs={SWEEP_SERIES}
            />
            <SweepMetrics metrics={fixed.metrics} consultant={consultant} isUpdating={sweep.isUpdating} />
            {curve && <SweepCurve curve={curve} threshold={threshold} />}
          </>
        )}
      </div>
    </Body>
  );
}

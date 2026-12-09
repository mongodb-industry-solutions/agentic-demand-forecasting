"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  CONSULTANT_SERIES,
  GRID_COLOR,
  LINE_WIDTH,
  SERIES_BY_KEY,
  SWEEP_BAND_COLOR,
  TEXT_PRIMARY,
  TEXT_SECONDARY,
} from "@/lib/const/chart";
import { THRESHOLD_MAX, THRESHOLD_MIN } from "@/lib/const/consultantSweep";
import { buildCurveRows } from "@/lib/utils/consultantSweep";
import { formatSales } from "@/lib/utils/forecastChart";

const CURVE_HEIGHT = 240;
const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };
const REF_LABEL = { fill: TEXT_SECONDARY, fontSize: 12 };

const formatThresholdTick = (value) => `${value}%`;
const formatTooltipValue = (value) =>
  Array.isArray(value) ? `${formatSales(value[0])} – ${formatSales(value[1])}` : formatSales(value);

/**
 * How the consultant's error changes with the threshold, across many timing seeds (precomputed).
 * Marks the documented default and the viewer's current threshold, so a lucky setting can't hide.
 * @param curve sweep for one store and metric (by_threshold, seeds, agentic_rmse, default_threshold_pct)
 * @param threshold the viewer's current threshold in %
 */
export default function SweepCurve({ curve, threshold }) {
  const rows = buildCurveRows(curve.by_threshold);
  const isAtDefault = threshold != null && Math.abs(threshold - curve.default_threshold_pct) < 0.05;

  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold" style={{ color: TEXT_PRIMARY }}>
        How sensitive is the result to the threshold?
      </h3>
      <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
        Error for every threshold, repeated over {curve.seeds} different review timings. The line is
        the average and the shaded band spans the best and worst timing. Where the line is flat, the
        exact threshold does not matter.
      </p>
      <div style={{ height: CURVE_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 24, right: 24, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={GRID_COLOR} strokeWidth={1} />
            <XAxis
              type="number"
              dataKey="threshold_pct"
              domain={[THRESHOLD_MIN, THRESHOLD_MAX]}
              tickFormatter={formatThresholdTick}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={{ stroke: GRID_COLOR }}
            />
            <YAxis
              domain={[0, "auto"]}
              tickFormatter={formatSales}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={false}
              width={64}
            />
            <Tooltip
              formatter={formatTooltipValue}
              labelFormatter={formatThresholdTick}
              isAnimationActive={false}
            />
            <Area
              dataKey="band"
              name="Best to worst timing"
              stroke="none"
              fill={SWEEP_BAND_COLOR}
              isAnimationActive={false}
            />
            <Line
              dataKey="rmse_mean"
              name="Average error (RMSE)"
              stroke={CONSULTANT_SERIES.color}
              strokeWidth={LINE_WIDTH}
              dot={false}
              isAnimationActive={false}
            />
            {curve.agentic_rmse != null && (
              <ReferenceLine
                y={curve.agentic_rmse}
                stroke={SERIES_BY_KEY.agentic.color}
                strokeDasharray="4 4"
                label={{ value: SERIES_BY_KEY.agentic.label, position: "insideTopRight", ...REF_LABEL }}
              />
            )}
            <ReferenceLine
              x={Math.min(curve.default_threshold_pct, THRESHOLD_MAX)}
              stroke={TEXT_SECONDARY}
              strokeDasharray="2 4"
              label={{ value: isAtDefault ? "Default (you)" : "Default", position: "top", ...REF_LABEL }}
            />
            {threshold != null && !isAtDefault && (
              <ReferenceLine
                x={threshold}
                stroke={TEXT_PRIMARY}
                strokeWidth={LINE_WIDTH}
                label={{ value: "You", position: "top", fill: TEXT_PRIMARY, fontSize: 12 }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

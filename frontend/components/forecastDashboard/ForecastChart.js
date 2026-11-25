"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  CHART_HEIGHT,
  END_LABEL_MARGIN,
  EVENT_LABEL,
  GRID_COLOR,
  LINE_WIDTH,
  MARKER_RADIUS,
  SERIES,
  SURFACE_COLOR,
  TEXT_PRIMARY,
  TEXT_SECONDARY,
} from "@/lib/const/chart";
import {
  formatMonthTick,
  formatSales,
  getEventWeek,
  getLastValueIndex,
} from "@/lib/utils/forecastChart";
import ChartLegend from "./ChartLegend";
import ChartTooltip from "./ChartTooltip";

const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };
const CURSOR = { stroke: GRID_COLOR, strokeWidth: 1 };

/**
 * Build a Recharts label renderer that draws the series name only at its last point.
 * @param text label text
 * @param lastIndex index of the series' last non-null point
 */
const makeEndLabel = (text, lastIndex) =>
  function EndLabel({ x, y, index }) {
    return index === lastIndex ? (
      <text x={x + 8} y={y} dy={4} fontSize={12} fill={TEXT_PRIMARY}>
        {text}
      </text>
    ) : null;
  };

/**
 * Weekly actual sales against the baseline and agentic forecasts, with the event marked.
 * @param series rows `{ week_start, actual, baseline, agentic }`, sorted by week; forecasts null before the eval window
 * @param eventDate ISO date of the competitor opening
 * @param seriesDefs lines to draw, each `{ key, label, color, curve?, width?, dash?, dot? }`; defaults to actual / baseline / agentic
 * @param endLabels draw each line's name at its last point; turn off when lines end close together (the legend names them)
 * @param hiddenSeries optional set of series keys to hide from the plot and tooltip
 * @param onToggleSeries optional callback to enable toggles in the legend
 * @param markers optional vertical lines, each `{ x, color, dash?, chartLabel? }` where x is a week_start
 */
export default function ForecastChart({
  series,
  eventDate,
  seriesDefs = SERIES,
  endLabels = true,
  hiddenSeries,
  onToggleSeries,
  markers = [],
}) {
  const eventWeek = getEventWeek(series, eventDate);
  const visibleSeries = hiddenSeries ? seriesDefs.filter((s) => !hiddenSeries.has(s.key)) : seriesDefs;

  return (
    <div className="flex flex-col gap-2">
      <ChartLegend seriesDefs={seriesDefs} hiddenSeries={hiddenSeries} onToggleSeries={onToggleSeries} />
      <div style={{ height: CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={series} margin={{ top: 24, right: endLabels ? END_LABEL_MARGIN : 16, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={GRID_COLOR} strokeWidth={1} />
            <XAxis
              dataKey="week_start"
              tickFormatter={formatMonthTick}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={{ stroke: GRID_COLOR }}
              minTickGap={56}
            />
            <YAxis
              domain={[0, "auto"]}
              tickFormatter={formatSales}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={false}
              width={64}
            />
            <Tooltip content={<ChartTooltip seriesDefs={visibleSeries} />} cursor={CURSOR} isAnimationActive={false} />
            {markers.map((marker) => (
              <ReferenceLine
                key={`${marker.x}-${marker.color}`}
                x={marker.x}
                stroke={marker.color}
                strokeWidth={1}
                strokeDasharray={marker.dash}
                label={marker.chartLabel ? { value: marker.chartLabel, position: "top", fill: marker.color, fontSize: 11 } : undefined}
              />
            ))}
            {eventWeek && (
              <ReferenceLine
                x={eventWeek}
                stroke={TEXT_SECONDARY}
                strokeWidth={1}
                label={{ value: EVENT_LABEL, position: "top", fill: TEXT_SECONDARY, fontSize: 12 }}
              />
            )}
            {visibleSeries.map((s) => (
              <Line
                key={s.key}
                type={s.curve ?? "linear"}
                dataKey={s.key}
                name={s.label}
                stroke={s.color}
                strokeWidth={s.width ?? LINE_WIDTH}
                strokeDasharray={s.dash}
                strokeLinecap="round"
                strokeLinejoin="round"
                dot={s.dot ?? false}
                activeDot={{ r: MARKER_RADIUS, fill: s.color, stroke: SURFACE_COLOR, strokeWidth: 2 }}
                connectNulls={false}
                isAnimationActive={false}
                label={endLabels ? makeEndLabel(s.label, getLastValueIndex(series, s.key)) : undefined}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

import {
  GRID_COLOR,
  LINE_WIDTH,
  SERIES,
  TEXT_PRIMARY,
  TEXT_SECONDARY,
} from "@/lib/const/chart";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";

/**
 * One tooltip listing every series at the hovered week: value first, series name second.
 * @param seriesDefs series to list; defaults to actual / baseline / agentic
 */
export default function ChartTooltip({ active, payload, label, seriesDefs = SERIES }) {
  if (!active || !payload?.length) return null;

  const rows = seriesDefs.map((series) => ({
    ...series,
    value: payload.find((entry) => entry.dataKey === series.key)?.value,
  })).filter((row) => row.value != null);
  const forecastOnly = payload[0]?.payload?.forecast_only;

  return (
    <div
      className="rounded bg-white px-3 py-2 text-sm shadow"
      style={{ border: `1px solid ${GRID_COLOR}` }}
    >
      <p style={{ color: TEXT_SECONDARY }}>{forecastOnly ? "Forecast for week of" : "Week of"} {formatDate(label)}</p>
      {rows.map((row) => (
        <p key={row.key} className="flex items-center gap-2">
          <span
            aria-hidden
            style={{ width: 12, borderTop: `${LINE_WIDTH}px solid ${row.color}` }}
          />
          <strong style={{ color: TEXT_PRIMARY }}>{formatSales(row.value)}</strong>
          <span style={{ color: TEXT_SECONDARY }}>{row.label}</span>
        </p>
      ))}
    </div>
  );
}

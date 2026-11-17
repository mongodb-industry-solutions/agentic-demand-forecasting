"use client";

import { useRef } from "react";

import { GRID_COLOR, SERIES, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";
import { useScrollToScoredWeeks } from "./useScrollToScoredWeeks";

/** Table twin of the chart: every plotted value, always visible, opening on the first scored week. */
export default function ForecastTable({ series }) {
  const containerRef = useRef(null);
  const firstScoredRef = useRef(null);
  useScrollToScoredWeeks(containerRef, firstScoredRef, series);

  const firstScoredWeek = series.find((row) => row.baseline != null || row.agentic != null)?.week_start;

  return (
    <section className="flex flex-col gap-2 text-sm">
      <h3 className="font-semibold">Weekly values</h3>
      <p style={{ color: TEXT_SECONDARY }}>
        Forecasts start after the opening month; earlier weeks show actual sales only (—).
      </p>
      <div ref={containerRef} className="relative overflow-auto max-h-80">
        <table className="w-full text-right tabular-nums">
          <thead className="sticky top-0 bg-white">
            <tr style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
              <th className="text-left font-semibold py-1">Week of</th>
              {SERIES.map((s) => (
                <th key={s.key} className="font-semibold py-1">
                  {s.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {series.map((row) => (
              <tr
                key={row.week_start}
                ref={row.week_start === firstScoredWeek ? firstScoredRef : null}
                style={{ borderBottom: `1px solid ${GRID_COLOR}` }}
              >
                <td className="text-left py-1">{formatDate(row.week_start)}</td>
                {SERIES.map((s) => (
                  <td key={s.key} className="py-1">
                    {formatSales(row[s.key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

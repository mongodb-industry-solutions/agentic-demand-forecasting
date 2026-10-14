import { GRID_COLOR, LINE_WIDTH, LIVE_SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { LIVE_LINE_KEYS } from "@/lib/const/liveDemo";
import { formatSales } from "@/lib/utils/forecastChart";
import { formatSignedPercent } from "@/lib/utils/liveDemo";

const SERIES_BY_LINE = Object.fromEntries(LIVE_SERIES.map((series) => [series.key, series]));

/**
 * Running error (RMSE) of each line over the weeks scored so far. Lower is better.
 * @param rmse the latest row's cumulative RMSE per line, or null before anything is shown
 * @param scoredWeeks how many weeks have been scored
 */
export default function Scoreboard({ rmse, scoredWeeks }) {
  return (
    <section className="flex flex-col gap-2 text-sm" aria-label="Scoreboard">
      <h3 className="font-semibold">Running error so far</h3>
      <table className="w-full tabular-nums">
        <tbody>
          {LIVE_LINE_KEYS.map((key) => {
            const series = SERIES_BY_LINE[key];
            const value = rmse?.[key];
            const base = rmse?.baseline;
            return (
              <tr key={key} style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
                <td className="py-2">
                  <span className="flex items-center gap-2">
                    <span
                      aria-hidden
                      style={{ width: 16, borderTop: `${series.width ?? LINE_WIDTH}px solid ${series.color}` }}
                    />
                    {series.label}
                  </span>
                </td>
                <td className="py-2 text-right font-semibold" style={{ color: TEXT_PRIMARY }}>
                  {value == null ? "—" : formatSales(value)}
                </td>
                <td className="py-2 text-right" style={{ color: TEXT_SECONDARY }}>
                  {value == null || key === "baseline" ? "" : `${formatSignedPercent((value / base - 1) * 100)} vs baseline`}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p style={{ color: TEXT_SECONDARY }}>
        {scoredWeeks === 0 ? "Scoring has not started yet." : `${scoredWeeks} weeks scored.`}
      </p>
    </section>
  );
}

import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, LINE_WIDTH, LIVE_SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { PRIMARY_LIVE_LINE_KEYS, REFERENCE_LIVE_LINE_KEYS } from "@/lib/const/liveDemo";
import { formatSales } from "@/lib/utils/forecastChart";

const SERIES_BY_LINE = Object.fromEntries(LIVE_SERIES.map((series) => [series.key, series]));

/**
 * Running error (RMSE) of each line over the weeks scored so far, labelled in plain words. Lower is better.
 * Primary comparison lines appear first with the user's line highlighted; optional reference lines sit below.
 * @param rmse the latest row's cumulative RMSE per line, or null before anything is shown
 * @param scoredWeeks how many weeks have been scored
 */
export default function Scoreboard({ rmse, scoredWeeks }) {
  const renderRow = (key, isReference = false) => {
    const series = SERIES_BY_LINE[key];
    const value = rmse?.[key];
    const isYou = key === "assisted";
    return (
      <tr
        key={key}
        style={{
          borderBottom: `1px solid ${GRID_COLOR}`,
          background: isYou ? palette.purple.light3 : undefined,
        }}
      >
        <td className="px-2 py-2" style={{ color: isReference ? TEXT_SECONDARY : TEXT_PRIMARY }}>
          <span className={`flex items-center gap-2 ${isYou ? "font-semibold" : ""}`}>
            <span
              aria-hidden
              className="shrink-0"
              style={{
                width: 16,
                borderTop: `${series.width ?? LINE_WIDTH}px ${series.dash ? "dashed" : "solid"} ${series.color}`,
              }}
            />
            {series.label}
          </span>
        </td>
        <td
          className="px-2 py-2 text-right font-semibold"
          style={{ color: isReference ? TEXT_SECONDARY : isYou ? palette.purple.dark2 : TEXT_PRIMARY }}
        >
          {value == null ? "—" : formatSales(value)}
        </td>
      </tr>
    );
  };

  return (
    <section className="flex flex-col gap-2 text-sm" aria-label="Scoreboard">
      <h3 className="font-semibold">Typical weekly miss so far</h3>
      <p style={{ color: TEXT_SECONDARY }}>
        How far each forecast has been from actual sales, in units sold (RMSE). Lower is better.
      </p>
      <table className="w-full tabular-nums">
        <tbody>
          {PRIMARY_LIVE_LINE_KEYS.map((key) => renderRow(key, false))}
          <tr style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
            <td
              colSpan={2}
              className="px-2 pb-1 pt-3 text-xs font-semibold uppercase tracking-wide"
              style={{ color: TEXT_SECONDARY }}
            >
              Reference baselines
            </td>
          </tr>
          {REFERENCE_LIVE_LINE_KEYS.map((key) => renderRow(key, true))}
        </tbody>
      </table>
      <p className="text-xs" style={{ color: TEXT_SECONDARY }}>
        {scoredWeeks === 0
          ? "Warm-up weeks — scoring starts once demand shifts."
          : `${scoredWeeks} weeks scored since demand shifted.`}
      </p>
    </section>
  );
}

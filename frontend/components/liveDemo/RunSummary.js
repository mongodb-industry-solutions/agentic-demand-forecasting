import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate } from "@/lib/utils/forecastChart";
import { countAgreements, describeOutcome, formatDecision } from "@/lib/utils/liveDemo";

/**
 * End-of-run reveal: when the competitor actually opened, how the run read, and each of the
 * presenter's calls next to what the rule advised.
 * @param summary the replay's summary `{ event_date, rmse, scored_weeks, decisions }`
 * @param forecastMode the run's forecast mode
 */
export default function RunSummary({ summary, forecastMode }) {
  const { agreed, total } = countAgreements(summary.decisions);

  return (
    <section
      aria-label="Run summary"
      className="rounded p-4 flex flex-col gap-3"
      style={{ background: palette.green.light3, border: `1px solid ${palette.green.light2}` }}
    >
      <header>
        <h3 className="font-semibold" style={{ color: TEXT_PRIMARY }}>
          The reveal: a competitor opened nearby on {formatDate(summary.event_date)}
        </h3>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          Scored over {summary.scored_weeks} weeks after the opening month, so these numbers are not the
          full-period ones in the static results.
        </p>
      </header>
      <p>{describeOutcome(summary.rmse)}</p>
      <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
        {forecastMode === "adaptive"
          ? "This run compares both when each forecast is updated and how strongly it reacts to recent sales."
          : "When Consultant alone adjusts, it switches to a forecast that reacts to recent sales at a fixed rate; Agentic reacts at the rate that best fit this store's past sales."}
        {" "}You agreed with the simple rule on {agreed} of {total} calls.
      </p>

      <div className="overflow-auto max-h-64 text-sm">
        <table className="w-full text-left tabular-nums">
          <thead className="sticky top-0" style={{ background: palette.green.light3 }}>
            <tr style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
              <th className="py-1 font-semibold">Week of</th>
              <th className="py-1 font-semibold">Why you were asked</th>
              <th className="py-1 font-semibold">How far off</th>
              <th className="py-1 font-semibold">Simple rule said</th>
              <th className="py-1 font-semibold">You did</th>
            </tr>
          </thead>
          <tbody>
            {summary.decisions.map((d) => (
              <tr key={d.week_start} style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
                <td className="py-1">{formatDate(d.week_start)}</td>
                <td className="py-1">{d.kind === "alert" ? "Agent alarm" : "Monthly review"}</td>
                <td className="py-1">{d.drift_pct.toFixed(1)}%</td>
                <td className="py-1">{formatDecision({ action: d.rule_advice })}</td>
                <td className="py-1 font-semibold">{formatDecision(d)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

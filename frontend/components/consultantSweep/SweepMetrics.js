import { CONSULTANT_SERIES, GRID_COLOR, LINE_WIDTH, SERIES_BY_KEY, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { buildPipelineRows, summarizeReviews } from "@/lib/utils/consultantSweep";
import { formatMetric } from "@/lib/utils/forecastMetrics";

const PIPELINES = { ...SERIES_BY_KEY, consultant: CONSULTANT_SERIES };
const COLUMNS = [
  { key: "rmse", kind: "rmse", label: "RMSE", scope: "all weeks" },
  { key: "mape", kind: "mape", label: "MAPE", scope: "all weeks" },
  { key: "normalRmse", kind: "rmse", label: "RMSE", scope: "normal weeks" },
  { key: "normalMape", kind: "mape", label: "MAPE", scope: "normal weeks" },
];

/**
 * Error numbers for the three pipelines, with the live consultant row highlighted.
 * @param metrics `{ baseline, agentic }` from /api/forecast/{store}
 * @param consultant live consultant result
 * @param isUpdating true while a new consultant result is loading
 */
export default function SweepMetrics({ metrics, consultant, isUpdating }) {
  const rows = buildPipelineRows(metrics, consultant);

  return (
    <section className="flex flex-col gap-2 text-sm" aria-busy={isUpdating}>
      <table className="w-full text-right tabular-nums">
        <thead>
          <tr style={{ borderBottom: `1px solid ${GRID_COLOR}` }}>
            <th className="text-left font-semibold py-1">Pipeline</th>
            {COLUMNS.map((column) => (
              <th key={column.key} className="font-semibold py-1">
                {column.label}
                <span className="block text-xs font-normal" style={{ color: TEXT_SECONDARY }}>
                  {column.scope}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.key}
              style={{
                borderBottom: `1px solid ${GRID_COLOR}`,
                opacity: row.key === "consultant" && isUpdating ? 0.6 : 1,
              }}
            >
              <td className="text-left py-2">
                <span className="flex items-center gap-2">
                  <span
                    aria-hidden
                    style={{ width: 16, borderTop: `${LINE_WIDTH}px solid ${PIPELINES[row.key].color}` }}
                  />
                  {PIPELINES[row.key].label}
                </span>
              </td>
              {COLUMNS.map((column) => (
                <td
                  key={column.key}
                  className={row.key === "consultant" ? "font-semibold" : ""}
                  style={{ color: TEXT_PRIMARY }}
                >
                  {formatMetric(column.kind, row[column.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ color: TEXT_SECONDARY }}>{summarizeReviews(consultant.model)}</p>
    </section>
  );
}

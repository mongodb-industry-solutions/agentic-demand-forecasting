import { LINE_WIDTH, SERIES, TEXT_SECONDARY } from "@/lib/const/chart";

/**
 * Legend with a short line-key per series; text stays in the text token, the key carries the color.
 * @param seriesDefs series to list; defaults to actual / baseline / agentic
 */
export default function ChartLegend({ seriesDefs = SERIES }) {
  return (
    <ul className="flex flex-wrap gap-4 text-sm" style={{ color: TEXT_SECONDARY }}>
      {seriesDefs.map((series) => (
        <li key={series.key} className="flex items-center gap-2">
          <span
            aria-hidden
            style={{ width: 16, borderTop: `${LINE_WIDTH}px solid ${series.color}` }}
          />
          {series.label}
        </li>
      ))}
    </ul>
  );
}

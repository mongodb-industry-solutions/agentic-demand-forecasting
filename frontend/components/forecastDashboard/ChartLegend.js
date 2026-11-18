import { LINE_WIDTH, SERIES, TEXT_SECONDARY } from "@/lib/const/chart";

/**
 * Legend with a short line-key per series; text stays in the text token, the key carries the color.
 * @param seriesDefs series to list; defaults to actual / baseline / agentic
 * @param hiddenSeries set of hidden series keys when toggles are enabled
 * @param onToggleSeries optional callback that toggles a series by key
 */
export default function ChartLegend({ seriesDefs = SERIES, hiddenSeries, onToggleSeries }) {
  return (
    <ul aria-label={onToggleSeries ? "Chart line visibility" : undefined} className="flex flex-wrap gap-4 text-sm" style={{ color: TEXT_SECONDARY }}>
      {seriesDefs.map((series) => {
        const swatch = (
          <span
            aria-hidden
            style={{ width: 16, borderTop: `${LINE_WIDTH}px solid ${series.color}` }}
          />
        );
        return (
          <li key={series.key} className="flex items-center gap-2">
            {onToggleSeries ? (
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={!hiddenSeries?.has(series.key)}
                  onChange={() => onToggleSeries(series.key)}
                />
                {swatch}
                {series.label}
              </label>
            ) : <>{swatch}{series.label}</>}
          </li>
        );
      })}
    </ul>
  );
}

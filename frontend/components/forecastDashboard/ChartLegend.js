import { GRID_COLOR, LINE_WIDTH, SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";

/**
 * Legend with a short line-key per series; text stays in the text token, the key carries the color.
 * @param seriesDefs series to list; defaults to actual / baseline / agentic
 * @param hiddenSeries set of hidden series keys when toggles are enabled
 * @param onToggleSeries optional callback that toggles a series by key
 * @param secondaryKeys optional iterable of reference series keys to group separately
 */
export default function ChartLegend({ seriesDefs = SERIES, hiddenSeries, onToggleSeries, secondaryKeys }) {
  const secondarySet = secondaryKeys ? new Set(secondaryKeys) : null;
  const primary = secondarySet ? seriesDefs.filter((s) => !secondarySet.has(s.key)) : seriesDefs;
  const secondary = secondarySet ? seriesDefs.filter((s) => secondarySet.has(s.key)) : [];

  const renderItem = (series, isSecondary = false) => {
    const swatch = (
      <span
        aria-hidden
        className="shrink-0"
        style={{
          width: 16,
          borderTop: `${series.width ?? LINE_WIDTH}px ${series.dash ? "dashed" : "solid"} ${series.color}`,
        }}
      />
    );
    const labelStyle = !isSecondary && series.key === "assisted" ? { color: TEXT_PRIMARY, fontWeight: 600 } : undefined;
    return (
      <li key={series.key} className="flex items-center gap-1.5">
        {onToggleSeries ? (
          <label className="flex cursor-pointer items-center gap-1.5" style={labelStyle}>
            <input
              type="checkbox"
              checked={!hiddenSeries?.has(series.key)}
              onChange={() => onToggleSeries(series.key)}
            />
            {swatch}
            <span>{series.label}</span>
          </label>
        ) : (
          <>
            {swatch}
            <span style={labelStyle}>{series.label}</span>
          </>
        )}
      </li>
    );
  };

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm" style={{ color: TEXT_SECONDARY }}>
      <ul
        aria-label={onToggleSeries ? "Chart line visibility" : undefined}
        className="flex flex-wrap items-center gap-x-4 gap-y-1.5"
      >
        {primary.map((series) => renderItem(series, false))}
        {secondary.length > 0 && (
          <li
            aria-hidden
            className="hidden h-4 sm:block"
            style={{ borderLeft: `1px solid ${GRID_COLOR}` }}
          />
        )}
        {secondary.length > 0 && (
          <li className="text-xs font-medium" style={{ color: TEXT_SECONDARY }}>
            Reference lines:
          </li>
        )}
        {secondary.map((series) => renderItem(series, true))}
      </ul>
    </div>
  );
}

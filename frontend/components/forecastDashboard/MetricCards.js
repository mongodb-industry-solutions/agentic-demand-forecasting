import {
  GRID_COLOR,
  LINE_WIDTH,
  SERIES_BY_KEY,
  TEXT_PRIMARY,
  TEXT_SECONDARY,
} from "@/lib/const/chart";
import { buildMetricTiles, formatChange, formatMetric } from "@/lib/utils/forecastMetrics";

const PIPELINES = [SERIES_BY_KEY.baseline, SERIES_BY_KEY.agentic];

/** Baseline vs agentic error, side by side: RMSE and MAPE over all weeks and over normal weeks. */
export default function MetricCards({ metrics }) {
  const tiles = buildMetricTiles(metrics);

  return (
    <section className="flex flex-col gap-2">
      <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
        RMSE is the typical error in sales units; MAPE is the typical error as a percent of actual
        sales. Lower is better. Normal weeks exclude holiday and short weeks.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {tiles.map((tile) => (
          <article
            key={tile.key}
            className="rounded p-4 flex flex-col gap-2 bg-white"
            style={{ border: `1px solid ${GRID_COLOR}`, boxShadow: "0 2px 6px rgba(0,0,0,0.08)" }}
          >
            <header>
              <h3 className="text-sm font-semibold" style={{ color: TEXT_PRIMARY }}>
                {tile.label}
              </h3>
              <p className="text-xs" style={{ color: TEXT_SECONDARY }}>
                {tile.scope}
              </p>
            </header>
            <dl className="flex flex-col gap-1">
              {PIPELINES.map((pipeline) => (
                <div key={pipeline.key} className="flex items-center justify-between gap-2">
                  <dt className="flex items-center gap-2 text-sm" style={{ color: TEXT_SECONDARY }}>
                    <span
                      aria-hidden
                      style={{ width: 16, borderTop: `${LINE_WIDTH}px solid ${pipeline.color}` }}
                    />
                    {pipeline.label}
                  </dt>
                  <dd className="text-xl font-semibold" style={{ color: TEXT_PRIMARY }}>
                    {formatMetric(tile.kind, tile[pipeline.key])}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
              <strong style={{ color: TEXT_PRIMARY }}>
                {formatChange(tile.baseline, tile.agentic)}
              </strong>{" "}
              vs baseline
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}

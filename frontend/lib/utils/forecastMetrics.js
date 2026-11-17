import { formatSales } from "@/lib/utils/forecastChart";

const MINUS = "−";

/**
 * Format an error value for display.
 * @param kind "rmse" (sales units) or "mape" (percent of actual sales)
 * @param value the metric value
 */
export const formatMetric = (kind, value) =>
  kind === "mape" ? `${value.toFixed(1)}%` : formatSales(value);

/**
 * Relative change from baseline to agentic, as a signed whole percent (negative = lower error).
 * @param baseline baseline metric value (non-zero)
 * @param agentic agentic metric value
 * @returns e.g. "−66%" or "+12%"
 */
export const formatChange = (baseline, agentic) => {
  const change = Math.round((agentic / baseline - 1) * 100);
  return change < 0 ? `${MINUS}${Math.abs(change)}%` : `+${change}%`;
};

/**
 * Turn the endpoint's `metrics` into the four tiles: RMSE and MAPE, over all scored weeks and over normal weeks only.
 * @param metrics `{ baseline, agentic }`, each `{ rmse, mape, eval_weeks, normal_weeks: { open_days, weeks, rmse, mape } }`
 * @returns tiles `{ key, kind, label, scope, baseline, agentic }`, main metrics first
 */
export const buildMetricTiles = (metrics) => {
  const { baseline, agentic } = metrics;
  const normal = baseline.normal_weeks;
  const scopes = [
    {
      key: "all",
      label: "all weeks",
      scope: `${baseline.eval_weeks} weeks scored`,
      base: baseline,
      agent: agentic,
    },
    {
      key: "normal",
      label: "normal weeks",
      scope: `${normal.weeks} weeks with ${normal.open_days} open days`,
      base: normal,
      agent: agentic.normal_weeks,
    },
  ];

  return scopes.flatMap(({ key, label, scope, base, agent }) =>
    ["rmse", "mape"].map((kind) => ({
      key: `${kind}-${key}`,
      kind,
      label: `${kind.toUpperCase()} · ${label}`,
      scope,
      baseline: base[kind],
      agentic: agent[kind],
    }))
  );
};

/**
 * Add the consultant forecast to the fixed actual / baseline / agentic rows, matched by week.
 * @param series rows `{ week_start, actual, baseline, agentic }` from /api/forecast/{store}
 * @param consultant consultant result (its `series` rows have week_start and forecast)
 * @returns new rows with a `consultant` value (null outside the scored weeks)
 */
export const mergeConsultantSeries = (series, consultant) => {
  const byWeek = new Map(consultant.series.map((row) => [row.week_start, row.forecast]));
  return series.map((row) => ({ ...row, consultant: byWeek.get(row.week_start) ?? null }));
};

/**
 * Rows for the numbers table: each pipeline's RMSE and MAPE over all weeks and over normal weeks.
 * @param metrics `{ baseline, agentic }` from /api/forecast/{store}
 * @param consultant consultant result in the same shape (rmse, mape, normal_weeks)
 * @returns rows `{ key, rmse, mape, normalRmse, normalMape }` in display order
 */
export const buildPipelineRows = (metrics, consultant) =>
  [
    ["baseline", metrics.baseline],
    ["agentic", metrics.agentic],
    ["consultant", consultant],
  ].map(([key, m]) => ({
    key,
    rmse: m.rmse,
    mape: m.mape,
    normalRmse: m.normal_weeks.rmse,
    normalMape: m.normal_weeks.mape,
  }));

/**
 * Chart rows for the sensitivity curve, with the min-max range as a [low, high] pair for the band.
 * @param byThreshold the sweep's `by_threshold` rows `{ threshold_pct, rmse_min, rmse_mean, rmse_max }`
 */
export const buildCurveRows = (byThreshold) =>
  byThreshold.map((row) => ({ ...row, band: [row.rmse_min, row.rmse_max] }));

/**
 * One-line summary of the reviews behind the consultant line.
 * @param model the consultant result's `model` (reviews, adjustments, threshold_pct, seed)
 */
export const summarizeReviews = (model) =>
  `${model.adjustments} of ${model.reviews} monthly reviews changed the forecast (threshold ${model.threshold_pct.toFixed(1)}%, timing seed ${model.seed}).`;

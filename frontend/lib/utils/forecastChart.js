const UTC = "UTC";

/**
 * Format a week-start ISO date (YYYY-MM-DD) for the x-axis, e.g. "Apr 2013".
 * @param iso ISO date string
 */
export const formatMonthTick = (iso) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
    timeZone: UTC,
  });

/**
 * Format an ISO date as a full date, e.g. "Apr 1, 2013".
 * @param iso ISO date string
 */
export const formatDate = (iso) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: UTC,
  });

/**
 * Format a sales value with thousands separators; null/undefined become an em dash.
 * @param value number or null
 */
export const formatSales = (value) =>
  value == null ? "—" : Math.round(value).toLocaleString("en-US");

/**
 * Find the chart week that contains the event, so a category x-axis can place the marker.
 * Assumes `series` is sorted by week_start and week_start values are ISO dates (string order = date order).
 * @param series rows with a week_start field
 * @param eventDate ISO date of the event
 * @returns the latest week_start on or before eventDate, or null if the event predates the series
 */
export const getEventWeek = (series, eventDate) => {
  const weeks = series.map((row) => row.week_start).filter((week) => week <= eventDate);
  return weeks.length ? weeks[weeks.length - 1] : null;
};

/**
 * Index of the last row that has a value for `key`, used to place a series' end label.
 * @param series rows of the chart data
 * @param key series key, e.g. "agentic"
 * @returns the index, or -1 if the series has no values
 */
export const getLastValueIndex = (series, key) => {
  for (let i = series.length - 1; i >= 0; i--) {
    if (series[i][key] != null) return i;
  }
  return -1;
};

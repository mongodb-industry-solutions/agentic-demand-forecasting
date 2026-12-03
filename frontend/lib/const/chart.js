import { palette } from "@leafygreen-ui/palette";

/**
 * Line chart series in fixed order. Actual sales is the neutral ink line (the ground truth);
 * the two forecasts take LeafyGreen's primary and secondary chart accents (PALETTE-GUIDE.md).
 * Colors live only on the marks; all text uses the text tokens below.
 */
export const SERIES = [
  { key: "actual", label: "Actual Sales", color: palette.gray.dark2 },
  { key: "baseline", label: "Baseline", color: palette.blue.base },
  { key: "agentic", label: "Agentic Model Recommendation", color: palette.green.dark1 },
];

/**
 * Series for the consultant sweep section: the three above plus the live consultant.
 * The consultant forecast only changes at reviews, so it is drawn as steps rather than a slope.
 */
export const CONSULTANT_SERIES = {
  key: "consultant",
  label: "Consultant",
  color: palette.purple.dark2,
  curve: "stepAfter",
};
export const SWEEP_SERIES = [...SERIES, CONSULTANT_SERIES];
/**
 * Series for the live demo. Baseline is a faint reference; both consultant lines are drawn as steps
 * (they only change when someone decides), and the assisted one is the thickest, as the star of the demo.
 */
export const LIVE_SERIES = [
  SERIES[0],
  { ...SERIES[1], width: 1, dash: "4 4" },
  { ...SERIES[2], key: "agent" }, // the replay calls this line "agent"; the static results call it "agentic"
  { key: "fixed", label: "Static Model Recommendation", color: palette.yellow.dark2, dash: "5 3" },
  { key: "alone", label: "Manual Published Forecast", color: palette.purple.dark2, curve: "stepAfter", dash: "6 4" },
  { key: "assisted", label: "Agent-Assisted Published Forecast", color: palette.purple.base, curve: "stepAfter", width: 3 },
];
/** Live-demo line labels by key, for text that names a line, so it always matches the legend. */
export const LIVE_LABELS = Object.fromEntries(LIVE_SERIES.map((series) => [series.key, series.label]));
export const SWEEP_BAND_COLOR = palette.purple.light2;

/** Vertical markers on the live chart: scheduled reviews stay faint, agent alarms stand out. Only the first alarm is labeled. */
export const LIVE_MARKERS = {
  review: { label: "Scheduled review", color: palette.gray.base, dash: "3 3" },
  alarm: { label: "Agent alarm", color: palette.red.base, chartLabel: "First agent alarm" },
};

export const SERIES_BY_KEY = Object.fromEntries(SERIES.map((series) => [series.key, series]));

export const TEXT_PRIMARY = palette.gray.dark3;
export const TEXT_SECONDARY = palette.gray.dark1;
export const GRID_COLOR = palette.gray.light2;
export const SURFACE_COLOR = palette.white;

export const LINE_WIDTH = 2;
export const MARKER_RADIUS = 4;
export const CHART_HEIGHT = 420; // includes the x-axis band
export const LIVE_CHART_HEIGHT = 245; // compact height so chart and decision controls fit together above the fold
export const END_LABEL_MARGIN = 80; // right margin so end labels are not clipped
export const EVENT_LABEL = "Competitor opens";

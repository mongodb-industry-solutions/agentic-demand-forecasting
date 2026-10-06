import { palette } from "@leafygreen-ui/palette";

/**
 * Line chart series in fixed order. Actual sales is the neutral ink line (the ground truth);
 * the two forecasts take LeafyGreen's primary and secondary chart accents (PALETTE-GUIDE.md).
 * Colors live only on the marks; all text uses the text tokens below.
 */
export const SERIES = [
  { key: "actual", label: "Actual", color: palette.gray.dark2 },
  { key: "baseline", label: "Baseline", color: palette.blue.base },
  { key: "agentic", label: "Agentic", color: palette.green.dark1 },
];

export const SERIES_BY_KEY = Object.fromEntries(SERIES.map((series) => [series.key, series]));

export const TEXT_PRIMARY = palette.gray.dark3;
export const TEXT_SECONDARY = palette.gray.dark1;
export const GRID_COLOR = palette.gray.light2;
export const SURFACE_COLOR = palette.white;

export const LINE_WIDTH = 2;
export const MARKER_RADIUS = 4;
export const CHART_HEIGHT = 420; // includes the x-axis band
export const END_LABEL_MARGIN = 80; // right margin so end labels are not clipped
export const EVENT_LABEL = "Competitor opens";

import { MARKER_RADIUS, SURFACE_COLOR } from "@/lib/const/chart";

/**
 * Build a Recharts dot renderer that marks only the weeks where a decision happened:
 * a filled dot for "adjusted", a hollow ring for "held".
 * @param getMark takes a chart row and returns `{ isAdjusted }`, or null when nothing was decided that week
 * @param color the line's color
 */
export const makeDecisionDot = (getMark, color) =>
  function DecisionDot({ cx, cy, payload, index }) {
    const mark = getMark(payload);
    if (!mark || cx == null || cy == null) return null;
    return (
      <circle
        key={`decision-${index}`}
        cx={cx}
        cy={cy}
        r={MARKER_RADIUS + 1}
        fill={mark.isAdjusted ? color : SURFACE_COLOR}
        stroke={color}
        strokeWidth={2}
      />
    );
  };

export const getAloneMark = (row) => (row.alone_review ? { isAdjusted: row.alone_review.adjusted } : null);
export const getAssistedMark = (row) =>
  row.assisted_decision ? { isAdjusted: row.assisted_decision.action === "adjust" } : null;

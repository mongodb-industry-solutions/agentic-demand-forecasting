import { FEED_LIMIT } from "@/lib/const/liveDemo";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";

const MINUS = "−";

/**
 * Format a percent change with an explicit sign, e.g. "−11%" or "+4%".
 * @param value percent as a number (can be fractional)
 */
export const formatSignedPercent = (value) => {
  const rounded = Math.round(value);
  return rounded < 0 ? `${MINUS}${Math.abs(rounded)}%` : `+${rounded}%`;
};

/**
 * Chart rows for a fixed x-axis, with forecasts visible one week ahead of actuals.
 * @param weekStarts all week-start dates of the window (config.week_starts)
 * @param rows completed rows from the replay, in week order
 * @param revealed how many weeks of actuals to show
 * @param pending the undecided prompt after the last completed row, or null
 */
export const buildLiveRows = (weekStarts, rows, revealed, pending) =>
  weekStarts.map((week, index) => {
    if (index < revealed) return rows[index];
    if (index !== revealed || revealed === 0) return { week_start: week };

    const next = rows[index];
    if (next) {
      const { agent, fixed, alone, assisted } = next;
      return { week_start: week, forecast_only: true, agent, fixed, alone, assisted };
    }
    if (pending?.week_index === index) {
      return {
        week_start: week,
        forecast_only: true,
        agent: pending.agent_forecast,
        fixed: pending.fixed_forecast,
        alone: pending.alone_forecast,
        assisted: pending.published,
      };
    }
    return { week_start: week };
  });

/**
 * Feed entries for the weeks revealed so far, newest first. Never mentions the competitor: the agent's
 * event check is shown as a bare flag.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @returns entries `{ key, tone, text }` where tone is "sales" | "agent" | "alone" | "you"
 */
export const buildFeed = (rows, revealed) => {
  const entries = [];
  rows.slice(0, revealed).forEach((row) => {
    entries.push({
      key: `${row.week_start}-sales`,
      tone: "sales",
      text: `Week of ${formatDate(row.week_start)}: sales ${formatSales(row.actual)}, agent forecast ${formatSales(row.agent)}`,
    });
    if (row.agent_flag) {
      entries.push({ key: `${row.week_start}-flag`, tone: "agent", text: "Agent: event check raised a flag" });
    }
    if (row.alone_review) {
      const { adjusted, deviation_pct: drift } = row.alone_review;
      entries.push({
        key: `${row.week_start}-alone`,
        tone: "alone",
        text: `Consultant alone ${adjusted ? "adjusted" : "held"} (drift ${drift.toFixed(1)}%)`,
      });
    }
    if (row.assisted_decision) {
      const { action, kind } = row.assisted_decision;
      entries.push({
        key: `${row.week_start}-you`,
        tone: "you",
        text: `You ${action === "adjust" ? "adjusted" : "held"} (${kind === "alert" ? "agent alert" : "monthly review"})`,
      });
    }
  });
  return entries.reverse().slice(0, FEED_LIMIT);
};

/**
 * Number of weeks already scored among the revealed ones (scoring starts after the opening month).
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 */
export const countScoredWeeks = (rows, revealed) => rows.slice(0, revealed).filter((row) => row.scored).length;

/**
 * One line of plain-language reading of a finished run. States the comparison, makes no claim
 * beyond it.
 * @param rmse final cumulative RMSE per line `{ baseline, agent, alone, assisted }`
 */
export const describeOutcome = (rmse) => {
  const compare = (reference, label) => {
    if (rmse.assisted === reference) return `tied with ${label}`;
    if (reference === 0) return `higher than ${label}`;
    const difference = Math.round(Math.abs((rmse.assisted / reference - 1) * 100));
    if (difference === 0) return `about the same as ${label}`;
    return `${difference}% ${rmse.assisted < reference ? "lower" : "higher"} than ${label}`;
  };
  return `Your forecast error was ${compare(rmse.alone, "the consultant working alone")} and ${compare(rmse.agent, "the agent on its own")}.`;
};

/**
 * Count how often the presenter's call matched what the rule advised.
 * @param decisions summary.decisions `{ action, rule_advice }`
 * @returns `{ agreed, total }`
 */
export const countAgreements = (decisions) => ({
  agreed: decisions.filter((d) => d.action === d.rule_advice).length,
  total: decisions.length,
});


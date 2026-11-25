import { HOW_IT_WORKS } from "@/lib/const/landing";
import { FEED_LIMIT, WEEK_STEP } from "@/lib/const/liveDemo";
import { formatDate, formatSales } from "@/lib/utils/forecastChart";

const MINUS = "−";

const ALARM_TEXT = {
  agent_flag: "Its event check found a change at this store.",
  agent_gap: "Its forecast for next week has moved away from yours.",
};

/**
 * Format a percent change with an explicit sign, e.g. "−11%" or "+4%".
 * @param value percent as a number (can be fractional)
 */
export const formatSignedPercent = (value) => {
  const rounded = Math.round(value);
  return rounded < 0 ? `${MINUS}${Math.abs(rounded)}%` : `+${rounded}%`;
};

/**
 * Short label for a planner's decision, e.g. "Adjust", "Hold" or "Set to 45,000".
 * @param decision `{ action, published }` where action is "adjust" | "hold" | "custom"
 */
export const formatDecision = ({ action, published }) => {
  if (action === "custom") return `Set to ${formatSales(published)}`;
  return action === "adjust" ? "Adjust" : "Hold";
};

/**
 * Chart rows for a fixed x-axis, with forecasts visible one week ahead of actuals.
 * @param weekStarts all week-start dates of the window (config.week_starts)
 * @param rows completed rows from the replay, in week order
 * @param revealed how many weeks of actuals to show
 * @param pending the undecided prompt after the last completed row, or null
 * @param showNext whether next week's forecasts are visible yet (they appear when the agent checks)
 */
export const buildLiveRows = (weekStarts, rows, revealed, pending, showNext = true) =>
  weekStarts.map((week, index) => {
    if (index < revealed) return rows[index];
    if (index !== revealed || revealed === 0 || !showNext) return { week_start: week };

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
      };
    }
    return { week_start: week };
  });

/**
 * The prompt about next week's forecast, raised after the latest revealed week: already decided
 * (from the replay rows) or still pending.
 * @returns the prompt with a `decided` flag, or null when there is nothing to decide
 */
const getNextPrompt = (rows, revealed, pending) => {
  const decision = rows[revealed]?.assisted_decision;
  if (decision) return { ...decision, decided: true };
  if (pending && pending.week_index === revealed) return { ...pending, decided: false };
  return null;
};

/**
 * Steps of the weekly loop that run for the latest revealed week, in order. New data and the
 * agent's check always run; the alarm runs only when the agent raises one, and the planner
 * decides at alarms and scheduled reviews.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @returns step indexes from WEEK_STEP
 */
export const getWeekSequence = (rows, revealed, pending) => {
  const next = getNextPrompt(rows, revealed, pending);
  if (!next) return [WEEK_STEP.DATA, WEEK_STEP.CHECK];
  if (next.kind === "alert") return [WEEK_STEP.DATA, WEEK_STEP.CHECK, WEEK_STEP.ALARM, WEEK_STEP.DECIDE];
  return [WEEK_STEP.DATA, WEEK_STEP.CHECK, WEEK_STEP.DECIDE];
};

const describeCheck = (row, nextAgentForecast) => {
  const gap = (row.actual / row.assisted - 1) * 100;
  const comparison =
    Math.abs(gap) < 1
      ? "In line with your published forecast"
      : `${Math.round(Math.abs(gap))}% ${gap < 0 ? "below" : "above"} your published forecast`;
  return nextAgentForecast == null
    ? `${comparison}.`
    : `${comparison}. Agent's forecast for next week: ${formatSales(nextAgentForecast)}.`;
};

const describeDecision = (next) => {
  if (!next) return "Nothing to decide this week.";
  if (next.decided) return `You chose: ${formatDecision(next)}.`;
  return next.kind === "review" ? "Monthly review: make your call below." : "Make your call below: Adjust or Hold.";
};

/**
 * The weekly loop for the latest revealed week: each landing-page step with its state and what it
 * found. A step's finding is shown only once the step has run.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @param phase position within this week's sequence (see getWeekSequence)
 * @param isComplete true once the replay has ended
 * @returns `{ weekStart, activeStep, steps: [{ title, detail, state }] }` with state
 *   "done" | "active" | "upcoming" | "skipped", or null before the first week
 */
export const buildWeekLoop = (rows, revealed, pending, phase, isComplete) => {
  if (revealed === 0) return null;
  const row = rows[revealed - 1];
  const next = getNextPrompt(rows, revealed, pending);
  const sequence = getWeekSequence(rows, revealed, pending);
  const position = isComplete ? sequence.length : Math.min(phase, sequence.length - 1);
  const details = [
    `Sales came in at ${formatSales(row.actual)}.`,
    describeCheck(row, rows[revealed]?.agent ?? pending?.agent_forecast),
    next?.kind === "alert" ? ALARM_TEXT[next.reason] : "No alarm this week.",
    describeDecision(next),
  ];

  const getState = (stepIndex) => {
    const order = sequence.indexOf(stepIndex);
    if (order === -1) return position >= 1 ? "skipped" : "upcoming";
    if (order < position) return "done";
    if (order > position) return "upcoming";
    return stepIndex === WEEK_STEP.DECIDE && next?.decided ? "done" : "active";
  };

  return {
    weekStart: row.week_start,
    activeStep: isComplete ? null : sequence[position],
    steps: HOW_IT_WORKS.steps.map((step, index) => ({ title: step.title, detail: details[index], state: getState(index) })),
  };
};

/**
 * Vertical chart markers for scheduled reviews and agent alarms, for the revealed weeks. Next week's
 * marker appears once the weekly loop reaches its alarm or decision step.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @param activeStep the step the weekly loop is on, or null
 * @returns markers `{ x, kind }` with kind "review" | "alarm"
 */
export const buildMarkers = (rows, revealed, pending, activeStep) => {
  const markers = [];
  rows.slice(0, revealed).forEach((row) => {
    if (row.alone_review) markers.push({ x: row.week_start, kind: "review" });
    if (row.assisted_decision?.kind === "alert") markers.push({ x: row.week_start, kind: "alarm" });
  });

  const next = revealed > 0 && activeStep != null ? getNextPrompt(rows, revealed, pending) : null;
  const nextWeek = rows[revealed]?.week_start ?? pending?.week_start;
  if (next?.kind === "alert" && activeStep >= WEEK_STEP.ALARM) markers.push({ x: nextWeek, kind: "alarm" });
  if (next?.kind === "review" && activeStep >= WEEK_STEP.DECIDE) markers.push({ x: nextWeek, kind: "review" });
  return markers;
};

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
      const { kind } = row.assisted_decision;
      entries.push({
        key: `${row.week_start}-you`,
        tone: "you",
        text: `You chose ${formatDecision(row.assisted_decision)} (${kind === "alert" ? "agent alert" : "monthly review"})`,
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


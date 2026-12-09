import { LIVE_LABELS } from "@/lib/const/chart";
import { HOW_IT_WORKS } from "@/lib/const/landing";
import { WEEK_STEP } from "@/lib/const/liveDemo";
import { formatSales } from "@/lib/utils/forecastChart";

const MINUS = "−";

const ALARM_TEXT = {
  agent_flag: "The agent's event check found a change at this store.",
  agent_gap: "The agent's forecast for next week has moved away from yours.",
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
export const formatDecision = ({ action, published, alpha }) => {
  const base =
    action === "custom" ? `Set to ${formatSales(published)}` : action === "adjust" ? "Adjust" : "Hold";
  return alpha != null ? `${base} (α → ${alpha.toFixed(2)})` : base;
};

/**
 * How a forecast's alpha compares with the store's usual one, in plain words.
 * @returns "faster than usual", "slower than usual" or "at the store's usual speed"
 */
export const describeReactionSpeed = (alpha, baseAlpha) => {
  if (alpha > baseAlpha) return "faster than usual";
  if (alpha < baseAlpha) return "slower than usual";
  return "at the store's usual speed";
};

/**
 * How sales compared with the published forecast since the planner's last call, in plain words,
 * e.g. "Sales have been 8% below your forecast, on average, over the last 4 weeks."
 * @param rows replay rows (they include every week before the prompt)
 * @param prompt the pending prompt
 * @returns the sentence, or null when there are no weeks to compare
 */
export const describeRecentSales = (rows, prompt) => {
  const weeks = rows.slice(Math.max(0, prompt.week_index - prompt.weeks_since_last), prompt.week_index);
  const gaps = weeks.filter((row) => row.assisted > 0).map((row) => (row.actual / row.assisted - 1) * 100);
  if (gaps.length === 0) return null;
  const average = gaps.reduce((sum, gap) => sum + gap, 0) / gaps.length;
  const direction = `${Math.round(Math.abs(average))}% ${average < 0 ? "below" : "above"} your forecast`;
  if (gaps.length === 1) return Math.abs(average) < 1 ? "Sales matched your forecast last week." : `Sales were ${direction} last week.`;
  if (Math.abs(average) < 1) return `Sales have been in line with your forecast over the last ${gaps.length} weeks.`;
  return `Sales have been ${direction}, on average, over the last ${gaps.length} weeks.`;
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
        assisted: pending.published,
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

const DECIDED_TEXT = { adjust: "Adjusted your forecast to", hold: "Held your forecast at", custom: "Set your forecast to" };

const describeDecision = (next) => {
  if (!next.decided) {
    return next.kind === "review"
      ? "Monthly review: make your call in the decision panel."
      : "Make your call in the decision panel.";
  }
  const when = next.kind === "review" ? " at the monthly review" : "";
  const param = next.alpha != null ? ` and set model alpha to ${next.alpha.toFixed(2)}` : "";
  return `${DECIDED_TEXT[next.action]} ${formatSales(next.published)}${param}${when}.`;
};

/**
 * How many steps of a week's loop have run: all of them for past weeks, up to the current phase for
 * the latest one.
 */
const countStepsRun = (sequence, phase, isLatest, isComplete) =>
  isLatest && !isComplete ? Math.min(phase, sequence.length - 1) + 1 : sequence.length;

/**
 * The weekly loop's progress for the latest revealed week: each landing-page step and its state.
 * What each step found goes to the weekly log (buildActivityLog), so the loop's text never changes.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @param phase position within this week's sequence (see getWeekSequence)
 * @param isComplete true once the replay has ended
 * @returns `{ weekStart, activeStep, steps: [{ title, state }] }` with state
 *   "done" | "active" | "upcoming" | "skipped", or null before the first week
 */
export const buildWeekLoop = (rows, revealed, pending, phase, isComplete) => {
  if (revealed === 0) return null;
  const next = getNextPrompt(rows, revealed, pending);
  const sequence = getWeekSequence(rows, revealed, pending);
  const position = isComplete ? sequence.length : Math.min(phase, sequence.length - 1);

  const getState = (stepIndex) => {
    const order = sequence.indexOf(stepIndex);
    if (order === -1) return position >= 1 ? "skipped" : "upcoming";
    if (order < position) return "done";
    if (order > position) return "upcoming";
    return stepIndex === WEEK_STEP.DECIDE && next?.decided ? "done" : "active";
  };

  return {
    weekStart: rows[revealed - 1].week_start,
    weekNumber: (rows[revealed - 1].week_index ?? revealed - 1) + 1,
    activeStep: isComplete ? null : sequence[position],
    steps: HOW_IT_WORKS.steps.map((step, index) => ({ title: step.title, state: getState(index) })),
  };
};

/**
 * What happened in one revealed week, in order: the static/manual forecast's review (it reviews before the
 * week's sales), then each step of the weekly loop that has run.
 */
const describeWeek = (rows, weekIndex, pending, stepsRun) => {
  const row = rows[weekIndex];
  const next = getNextPrompt(rows, weekIndex + 1, pending);
  const steps = getWeekSequence(rows, weekIndex + 1, pending).slice(0, stepsRun);
  const entries = [];

  if (row.alone_review) {
    const { adjusted, deviation_pct: drift } = row.alone_review;
    entries.push({
      tone: "alone",
      text: `Monthly review: ${adjusted ? "adjusted" : "held"} (forecast was off by ${drift.toFixed(1)}%).`,
    });
  }
  steps.forEach((step) => {
    if (step === WEEK_STEP.DATA) entries.push({ tone: "sales", text: `Came in at ${formatSales(row.actual)}.` });
    if (step === WEEK_STEP.CHECK) {
      const check = describeCheck(row, rows[weekIndex + 1]?.agent ?? pending?.agent_forecast);
      // The flag usually raises next week's alarm; say it here only when a review takes that slot
      const flag = row.agent_flag && next?.reason !== "agent_flag" ? ` ${ALARM_TEXT.agent_flag}` : "";
      entries.push({ tone: "agent", text: `${check}${flag}` });
    }
    if (step === WEEK_STEP.ALARM) entries.push({ tone: "alarm", text: ALARM_TEXT[next.reason] });
    if (step === WEEK_STEP.DECIDE) entries.push({ tone: "you", text: describeDecision(next) });
  });
  return entries.map((entry) => ({ ...entry, key: `${row.week_start}-${entry.tone}` }));
};

/**
 * The weekly log: every revealed week's steps and the static/manual forecast's reviews, newest week first.
 * The latest week grows as its loop runs, so nothing is overwritten. Never names the competitor.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @param phase position within the latest week's sequence
 * @param isComplete true once the replay has ended
 * @returns groups `{ weekStart, isLatest, entries: [{ key, tone, text }] }` where tone is
 *   "alone" | "sales" | "agent" | "alarm" | "you"
 */
export const buildActivityLog = (rows, revealed, pending, phase, isComplete) => {
  const groups = [];
  for (let weekIndex = revealed - 1; weekIndex >= 0; weekIndex -= 1) {
    const isLatest = weekIndex === revealed - 1;
    const sequence = getWeekSequence(rows, weekIndex + 1, pending);
    const stepsRun = countStepsRun(sequence, phase, isLatest, isComplete);
    groups.push({
      weekStart: rows[weekIndex].week_start,
      isLatest,
      entries: describeWeek(rows, weekIndex, pending, stepsRun),
    });
  }
  return groups;
};

/**
 * Vertical chart markers for scheduled reviews and agent alarms, for the revealed weeks. Next week's
 * marker appears once the weekly loop reaches its alarm or decision step.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param pending the undecided prompt, or null
 * @param activeStep the step the weekly loop is on, or null
 * @returns markers `{ x, kind, isFirst }` with kind "review" | "alarm"; isFirst marks the first alarm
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
  const firstAlarm = markers.find((marker) => marker.kind === "alarm");
  return markers.map((marker) => ({ ...marker, isFirst: marker === firstAlarm }));
};

/**
 * Text labels on the chart for key moments that changed a consultant line: only the first
 * adjustment on each consultant line (plus any custom AI amount) is labeled so repeated later
 * adjustments stay readable via their filled dots and hover tooltips.
 * @param rows replay rows
 * @param revealed how many weeks are on screen
 * @param activeStep the step the weekly loop is on, or null
 * @returns callouts `{ x, y, text, series, position }`
 */
export const buildCallouts = (rows, revealed, activeStep) => {
  const callouts = [];
  let labeledAssisted = false;
  let labeledAlone = false;

  rows.forEach((row, index) => {
    const decision = row.assisted_decision;
    const isDecisionShown = index < revealed || (index === revealed && activeStep >= WEEK_STEP.DECIDE);
    if (decision && decision.action !== "hold" && isDecisionShown) {
      if (decision.action === "custom") {
        callouts.push({
          x: row.week_start,
          y: row.assisted,
          text: `You set ${formatSales(decision.published)}`,
          series: "assisted",
          position: "top",
        });
        labeledAssisted = true;
      } else if (!labeledAssisted) {
        callouts.push({
          x: row.week_start,
          y: row.assisted,
          text: "Your first adjust",
          series: "assisted",
          position: "top",
        });
        labeledAssisted = true;
      }
    }
    if (row.alone_review?.adjusted && index < revealed && !labeledAlone) {
      callouts.push({
        x: row.week_start,
        y: row.alone,
        text: `${LIVE_LABELS.alone} first adjusts`,
        series: "alone",
        position: "bottom",
      });
      labeledAlone = true;
    }
  });
  return callouts;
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
  return `Your forecast error was ${compare(rmse.alone, LIVE_LABELS.alone)} and ${compare(rmse.agent, LIVE_LABELS.agent)}.`;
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


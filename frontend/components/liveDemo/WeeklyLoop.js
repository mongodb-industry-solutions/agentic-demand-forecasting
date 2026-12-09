import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { HOW_IT_WORKS } from "@/lib/const/landing";
import { WEEK_STEP, WEEK_STEP_HINTS, WEEK_STEP_ICONS } from "@/lib/const/liveDemo";
import { formatDate } from "@/lib/utils/forecastChart";

const IDLE_STEPS = HOW_IT_WORKS.steps.map((step) => ({ title: step.title, state: "guide" }));
const ACTIVE_COLOR_BY_STEP = { [WEEK_STEP.ALARM]: palette.red.base, [WEEK_STEP.DECIDE]: palette.purple.base };
const IDLE_NODE_SIZE = 34;
const COMPACT_NODE_SIZE = 24;

/**
 * Node and title styling for one step, by state. The alarm and decision steps use the alarm and
 * assisted-line ("with HITL") colors while they run, so the pipeline matches the chart.
 */
const getStepStyle = (state, index) => {
  const active = ACTIVE_COLOR_BY_STEP[index] ?? palette.green.dark1;
  if (state === "done") {
    return { ring: `2px solid ${palette.green.dark1}`, fill: palette.green.dark1, icon: palette.white, title: TEXT_PRIMARY, accent: palette.green.dark1 };
  }
  if (state === "active") {
    return { ring: `2.5px solid ${active}`, fill: palette.white, icon: active, title: TEXT_PRIMARY, accent: active, glow: `0 0 0 4px ${active}33` };
  }
  if (state === "skipped") {
    return { ring: `2px dashed ${palette.gray.light1}`, fill: palette.gray.light3, icon: palette.gray.base, title: palette.gray.base, accent: palette.gray.base };
  }
  if (state === "guide") {
    return { ring: `2px solid ${palette.green.dark1}`, fill: palette.green.light3, icon: palette.green.dark2, title: TEXT_PRIMARY, accent: palette.green.dark1 };
  }
  return { ring: `2px solid ${GRID_COLOR}`, fill: palette.white, icon: palette.gray.base, title: palette.gray.base, accent: palette.gray.base };
};

/**
 * The link into a step: dashes flow while that step runs, solid green once it has run, faint otherwise.
 * @param state the state of the step this connector leads into
 * @param color the color of that step while it runs
 * @param compact true when rendered inline during playback
 */
function Connector({ state, color, compact }) {
  const isFlowing = state === "active";
  const background = isFlowing ? undefined : state === "done" ? palette.green.dark1 : GRID_COLOR;
  return (
    <span
      aria-hidden
      className={`mx-1 hidden h-1 w-4 shrink-0 rounded md:block ${isFlowing ? "pipeline-flow" : ""}`}
      style={{ marginTop: compact ? 0 : IDLE_NODE_SIZE / 2 - 2, background, color }}
    />
  );
}

/**
 * The weekly pipeline above the chart: the landing page's four steps as connected nodes, lit up as
 * each runs for the latest week. Descriptions show before the first week and collapse to a single-row
 * progress strip while running so the chart and decision panel stay visible together.
 * @param loop result of buildWeekLoop, or null before the first week
 * @param isRunning true while playback is moving or waiting for a decision, so the active step pulses
 */
export default function WeeklyLoop({ loop, isRunning }) {
  const steps = loop?.steps ?? IDLE_STEPS;
  const compact = Boolean(loop);
  const nodeSize = compact ? COMPACT_NODE_SIZE : IDLE_NODE_SIZE;

  return (
    <section
      aria-label="Weekly loop"
      className="flex min-w-0 flex-col gap-2 overflow-hidden rounded-lg px-3.5 py-2"
      style={{ border: `1px solid ${GRID_COLOR}` }}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold">
          {loop ? `This week: ${formatDate(loop.weekStart)} (Week ${loop.weekNumber})` : "What happens each week"}
        </h3>
        <span className="text-xs" style={{ color: TEXT_SECONDARY }}>
          Details are recorded in the weekly log.
        </span>
      </div>
      <ol className={`flex min-w-0 flex-col gap-2.5 md:flex-row md:gap-0 ${compact ? "md:items-center" : "md:items-start"}`}>
        {steps.map((step, index) => {
          const style = getStepStyle(step.state, index);
          const isActive = step.state === "active";
          return (
            <li
              key={step.title}
              className={`flex min-w-0 md:flex-1 ${compact ? "md:items-center" : "md:items-start"}`}
              aria-current={isActive ? "step" : undefined}
            >
              {index > 0 && <Connector state={step.state} color={style.accent} compact={compact} />}
              <div
                className={
                  compact
                    ? "flex min-w-0 flex-1 items-center gap-1.5"
                    : "flex min-w-0 flex-1 items-center gap-2.5 md:flex-col md:items-center md:text-center"
                }
              >
                <span
                  aria-hidden
                  className={`flex shrink-0 items-center justify-center rounded-full ${isActive && isRunning ? "animate-pulse" : ""}`}
                  style={{ width: nodeSize, height: nodeSize, border: style.ring, background: style.fill, boxShadow: style.glow }}
                >
                  <Icon glyph={WEEK_STEP_ICONS[index]} size={compact ? 13 : 16} fill={style.icon} />
                </span>
                <div className="flex min-w-0 flex-col gap-0.5">
                  <p className="text-xs font-semibold leading-tight" style={{ color: style.title }}>
                    {step.title}
                  </p>
                  {!compact && (
                    <p className="text-xs leading-snug" style={{ color: TEXT_SECONDARY }}>
                      {WEEK_STEP_HINTS[index]}
                    </p>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

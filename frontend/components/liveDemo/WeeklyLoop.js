import { palette } from "@leafygreen-ui/palette";

import { HOW_IT_WORKS } from "@/lib/const/landing";
import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { WEEK_STEP, WEEK_STEP_HINTS } from "@/lib/const/liveDemo";
import { formatDate } from "@/lib/utils/forecastChart";

const IDLE_STEPS = HOW_IT_WORKS.steps.map((step, index) => ({
  title: step.title,
  detail: WEEK_STEP_HINTS[index],
  state: "guide",
}));

const ACTIVE_COLOR_BY_STEP = { [WEEK_STEP.ALARM]: palette.red.base, [WEEK_STEP.DECIDE]: palette.purple.base };

/**
 * Circle and text colors for one step, by state. The alarm and decision steps use the alarm and
 * "Consultant + agent" colors while they run, so the loop matches the chart.
 */
const getStepColors = (state, index) => {
  const active = ACTIVE_COLOR_BY_STEP[index] ?? palette.green.dark1;
  if (state === "done") return { ring: palette.green.dark1, fill: palette.green.dark1, mark: palette.white, title: TEXT_PRIMARY };
  if (state === "active") return { ring: active, fill: palette.white, mark: active, title: TEXT_PRIMARY };
  if (state === "skipped") return { ring: GRID_COLOR, fill: palette.gray.light3, mark: palette.gray.base, title: palette.gray.base };
  if (state === "guide") return { ring: palette.green.dark1, fill: palette.white, mark: palette.green.dark1, title: TEXT_PRIMARY };
  return { ring: GRID_COLOR, fill: palette.white, mark: palette.gray.base, title: palette.gray.base };
};

const getStepMark = (state, index) => {
  if (state === "done") return "✓";
  if (state === "skipped") return "–";
  return index + 1;
};

/**
 * The weekly loop above the chart: the landing page's four steps, highlighted as each one runs for
 * the latest week, with what each step found. Before the first week it explains the steps instead.
 * @param loop result of buildWeekLoop, or null before the first week
 * @param isRunning true while playback is moving or waiting for a decision, so the active step pulses
 */
export default function WeeklyLoop({ loop, isRunning }) {
  const steps = loop?.steps ?? IDLE_STEPS;

  return (
    <section
      aria-label="Weekly loop"
      className="flex flex-col gap-3 rounded-lg p-4"
      style={{ border: `1px solid ${GRID_COLOR}` }}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">{loop ? "This week" : "What happens each week"}</h3>
        {loop && (
          <span className="text-sm" style={{ color: TEXT_SECONDARY }}>
            Week of {formatDate(loop.weekStart)}
          </span>
        )}
      </div>
      <ol className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map((step, index) => {
          const colors = getStepColors(step.state, index);
          const isActive = step.state === "active";
          return (
            <li key={step.title} className="flex gap-3" aria-current={isActive ? "step" : undefined}>
              <span
                aria-hidden
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${
                  isActive && isRunning ? "animate-pulse" : ""
                }`}
                style={{ border: `2px solid ${colors.ring}`, background: colors.fill, color: colors.mark }}
              >
                {getStepMark(step.state, index)}
              </span>
              <div className="flex flex-col gap-0.5">
                <p className="text-sm font-semibold" style={{ color: colors.title }}>
                  {step.title}
                </p>
                {step.state !== "upcoming" && (
                  <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
                    {step.detail}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

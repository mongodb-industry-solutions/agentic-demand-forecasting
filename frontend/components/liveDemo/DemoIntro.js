import { H2 } from "@leafygreen-ui/typography";

import { LINE_WIDTH, LIVE_SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { DEMO_STORY, LINE_GUIDE } from "@/lib/const/liveDemo";

const SERIES_BY_KEY = Object.fromEntries(LIVE_SERIES.map((series) => [series.key, series]));

/**
 * The demo's story in plain language, and a guide to the chart lines grouped by approach.
 */
export default function DemoIntro() {
  return (
    <header className="flex flex-col gap-3">
      <H2>Forecasting through a shock</H2>
      <p className="max-w-4xl" style={{ color: TEXT_SECONDARY }}>
        {DEMO_STORY}
      </p>
      <div className="grid grid-cols-1 gap-4 text-sm md:grid-cols-3">
        {LINE_GUIDE.map((group) => (
          <div key={group.heading} className="flex flex-col gap-2">
            <p className="font-semibold" style={{ color: TEXT_PRIMARY }}>
              {group.heading}
            </p>
            {group.lines.map(({ key, text }) => {
              const series = SERIES_BY_KEY[key];
              return (
                <p key={key} className="flex gap-2" style={{ color: TEXT_SECONDARY }}>
                  <span
                    aria-hidden
                    className="mt-2 shrink-0"
                    style={{ width: 16, borderTop: `${series.width ?? LINE_WIDTH}px ${series.dash ? "dashed" : "solid"} ${series.color}` }}
                  />
                  <span>
                    <strong style={{ color: TEXT_PRIMARY }}>{series.label}:</strong> {text}
                  </span>
                </p>
              );
            })}
          </div>
        ))}
      </div>
    </header>
  );
}

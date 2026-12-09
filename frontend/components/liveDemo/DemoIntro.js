import { palette } from "@leafygreen-ui/palette";
import { H3 } from "@leafygreen-ui/typography";

import { LIVE_SERIES, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { DEMO_STORY } from "@/lib/const/liveDemo";

const ASSISTED_SERIES = LIVE_SERIES.find((series) => series.key === "assisted");

/**
 * Compact header: the demo's story in one sentence, and a clear role badge identifying the user
 * as the assisted line without duplicating the interactive chart legend.
 */
export default function DemoIntro() {
  return (
    <header className="flex flex-col gap-2 xl:flex-row xl:items-center xl:justify-between xl:gap-8">
      <div className="flex max-w-2xl flex-col gap-1">
        <H3>Forecasting through a shock</H3>
        <p className="text-sm" style={{ color: TEXT_SECONDARY }}>
          {DEMO_STORY}
        </p>
      </div>
      <div
        className="flex shrink-0 flex-col gap-0.5 self-start rounded-lg px-3.5 py-2 text-sm xl:self-center"
        style={{ background: palette.purple.light3, border: `1px solid ${palette.purple.light2}` }}
      >
        <div className="flex items-center gap-2 font-semibold" style={{ color: palette.purple.dark2 }}>
          <span
            aria-hidden
            className="shrink-0"
            style={{ width: 18, borderTop: `3px solid ${ASSISTED_SERIES.color}` }}
          />
          <span>You play: {ASSISTED_SERIES.label}</span>
        </div>
        <p className="text-xs" style={{ color: TEXT_PRIMARY }}>
          You own the official forecast: Adjust publishes the model recommendation; Hold keeps the
          current published number. HITL means human in the loop.
        </p>
      </div>
    </header>
  );
}

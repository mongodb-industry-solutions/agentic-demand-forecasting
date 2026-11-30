import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate } from "@/lib/utils/forecastChart";

const TONES = {
  alone: { label: "Consultant alone", color: palette.purple.dark2 },
  sales: { label: "Sales", color: palette.gray.dark2 },
  agent: { label: "Agent check", color: palette.green.dark2 },
  alarm: { label: "Alarm", color: palette.red.dark2 },
  you: { label: "You", color: palette.purple.dark2 },
};

/**
 * The weekly log beside the chart: everything the weekly loop found, plus Consultant alone's
 * reviews, grouped by week with the newest week first. The latest week grows as its steps run.
 * @param groups week groups from buildActivityLog
 */
export default function EventFeed({ groups }) {
  return (
    <section className="flex flex-col gap-2 text-sm" aria-label="Weekly log">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-semibold">Weekly log</h3>
        <span style={{ color: TEXT_SECONDARY }}>Newest first</span>
      </div>
      <ol className="flex max-h-[28rem] flex-col overflow-auto" style={{ borderTop: `1px solid ${GRID_COLOR}` }}>
        {groups.length === 0 && (
          <li className="py-2" style={{ color: TEXT_SECONDARY }}>
            Waiting for the first week of sales.
          </li>
        )}
        {groups.map((group) => (
          <li
            key={group.weekStart}
            className="flex flex-col gap-1 px-2 py-2"
            style={{
              borderBottom: `1px solid ${GRID_COLOR}`,
              background: group.isLatest ? palette.gray.light3 : undefined,
            }}
            aria-live={group.isLatest ? "polite" : undefined}
          >
            <p className="font-semibold" style={{ color: TEXT_PRIMARY }}>
              Week of {formatDate(group.weekStart)}
            </p>
            <ul className="flex flex-col gap-1">
              {group.entries.map((entry) => (
                <li key={entry.key} style={{ color: TEXT_PRIMARY }}>
                  <strong style={{ color: TONES[entry.tone].color }}>{TONES[entry.tone].label}:</strong> {entry.text}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}

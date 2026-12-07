import Icon from "@leafygreen-ui/icon";
import { palette } from "@leafygreen-ui/palette";
import { useId, useState } from "react";

import { GRID_COLOR, LIVE_LABELS, TEXT_PRIMARY, TEXT_SECONDARY } from "@/lib/const/chart";
import { formatDate } from "@/lib/utils/forecastChart";

const TONES = {
  alone: { label: LIVE_LABELS.alone, color: palette.purple.dark2 },
  sales: { label: "Sales", color: palette.gray.dark2 },
  agent: { label: "Agent check", color: palette.green.dark2 },
  alarm: { label: "Alarm", color: palette.red.dark2 },
  you: { label: "You", color: palette.purple.dark2 },
};

/**
 * The weekly log beside the chart: everything the weekly loop found, plus the monthly reviews of
 * the static/manual forecast, grouped by week with the newest week first. The latest week grows as
 * its steps run. Clicking the header slides the log closed or open; while closed it is inert, so
 * it's skipped by keyboard focus and screen readers.
 * @param groups week groups from buildActivityLog
 */
export default function EventFeed({ groups }) {
  const [isOpen, setIsOpen] = useState(false);
  const panelId = useId();
  const handleToggle = () => setIsOpen((open) => !open);

  return (
    <section className="flex flex-col gap-2 text-sm" aria-label="Weekly log">
      <h3>
        <button
          type="button"
          className="flex w-full cursor-pointer items-center justify-between gap-2 rounded text-left"
          aria-expanded={isOpen}
          aria-controls={panelId}
          onClick={handleToggle}
        >
          <span className="flex items-center gap-1.5 font-semibold">
            <span aria-hidden className="flex">
              <Icon
                glyph="ChevronDown"
                size={14}
                className={`transition-transform duration-300 motion-reduce:transition-none ${isOpen ? "" : "-rotate-90"}`}
              />
            </span>
            Weekly log
          </span>
          <span style={{ color: TEXT_SECONDARY }}>{isOpen ? "Newest first · Hide" : "Show"}</span>
        </button>
      </h3>
      {/* Animating grid rows between 0fr and 1fr slides the log to its natural height */}
      <div
        id={panelId}
        inert={!isOpen}
        className="grid transition-[grid-template-rows] duration-300 ease-out motion-reduce:transition-none"
        style={{ gridTemplateRows: isOpen ? "1fr" : "0fr" }}
      >
        <div className="min-h-0 overflow-hidden">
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
        </div>
      </div>
    </section>
  );
}

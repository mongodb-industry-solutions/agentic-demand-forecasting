import { palette } from "@leafygreen-ui/palette";

import { GRID_COLOR, TEXT_SECONDARY } from "@/lib/const/chart";

const TONE_COLOR = {
  sales: TEXT_SECONDARY,
  agent: palette.green.dark2,
  alone: palette.purple.dark2,
  you: palette.purple.dark2,
};

/**
 * What is happening, newest first: sales arriving, the agent's updates and flag, and every decision.
 * @param entries feed entries `{ key, tone, text }` from buildFeed
 */
export default function EventFeed({ entries }) {
  return (
    <section className="flex flex-col gap-2 text-sm" aria-label="Event feed">
      <h3 className="font-semibold">Feed</h3>
      <ul
        className="flex flex-col overflow-auto max-h-72"
        style={{ borderTop: `1px solid ${GRID_COLOR}` }}
        aria-live="polite"
      >
        {entries.length === 0 && (
          <li className="py-2" style={{ color: TEXT_SECONDARY }}>
            Waiting for the first week of sales.
          </li>
        )}
        {entries.map((entry) => (
          <li
            key={entry.key}
            className="py-1"
            style={{
              borderBottom: `1px solid ${GRID_COLOR}`,
              color: TONE_COLOR[entry.tone],
              fontWeight: entry.tone === "sales" ? 400 : 600,
            }}
          >
            {entry.text}
          </li>
        ))}
      </ul>
    </section>
  );
}

import { palette } from "@leafygreen-ui/palette";

import { BUILD_STATUS, BUILD_STATUS_LABELS } from "@/lib/const/landing";

const COLORS_BY_STATUS = {
  [BUILD_STATUS.DEMO]: { background: palette.green.light3, border: palette.green.light2, color: palette.green.dark2 },
  [BUILD_STATUS.PARTIAL]: { background: palette.yellow.light3, border: palette.yellow.light2, color: palette.yellow.dark2 },
  [BUILD_STATUS.NEXT]: { background: palette.gray.light3, border: palette.gray.light2, color: palette.gray.dark1 },
};

/**
 * Small pill showing whether a capability is in the demo, partly built, or next.
 * @param status one of BUILD_STATUS
 */
export default function StatusBadge({ status }) {
  const { background, border, color } = COLORS_BY_STATUS[status];

  return (
    <span
      className="inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold"
      style={{ background, border: `1px solid ${border}`, color }}
    >
      {BUILD_STATUS_LABELS[status]}
    </span>
  );
}

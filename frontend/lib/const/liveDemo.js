/**
 * Playback and limits for the live demo; the decision cap must match the backend's pattern.
 * `stepMs` is how long each step of the weekly loop stays highlighted.
 */
export const SPEEDS = [
  { value: "slow", label: "Slow", stepMs: 900 },
  { value: "normal", label: "Normal", stepMs: 450 },
  { value: "fast", label: "Fast", stepMs: 150 },
];
export const DEFAULT_SPEED = "normal";
export const MAX_DECISIONS = 100;
export const AUTOPILOT_DELAY_MS = 450; // so each automatic decision is visible before the next
export const FEED_LIMIT = 60;

/** Plain-language names for the AI agent's tools, shown under its suggestion. */
export const AI_TOOL_LABELS = {
  get_rules_agent_assessment: "the forecasting agent's numbers",
  get_sales_history: "sales history",
  get_promotions: "promotions",
  get_holidays: "holidays",
  compare_alphas: "alpha comparison",
};

/** Order and wording of the lines in the scoreboard and summary. */
export const LIVE_LINE_KEYS = ["baseline", "agent", "fixed", "alone", "assisted"];

/** Reference lines that start hidden so the chart opens on the story's four lines. */
export const DEFAULT_HIDDEN_SERIES = ["baseline", "fixed"];

/** Steps of the weekly loop, in the landing page's order. */
export const WEEK_STEP = { DATA: 0, CHECK: 1, ALARM: 2, DECIDE: 3 };

/** What each step does, shown before the first week arrives. */
export const WEEK_STEP_HINTS = [
  "This week's sales are revealed.",
  "It compares your forecast with the new sales.",
  "Only when your forecast seems to be falling behind.",
  "At monthly reviews and alarms, you choose Adjust or Hold.",
];

export const DEMO_STORY =
  "You plan sales for one store, replaying its real weekly sales. Your forecast is reviewed about once a month. At some point, something changes this store's sales, and you'll find out what at the end. Each week, an agent checks the new sales and raises an alarm when your forecast seems to be falling behind. You decide what to do.";

/** Plain-language guide to the chart, grouped the way the story is told. */
export const LINE_GUIDE = [
  {
    heading: "What happened",
    lines: [{ key: "actual", text: "What the store actually sold." }],
  },
  {
    heading: "Scheduled process",
    lines: [{ key: "alone", text: "Reviews about once a month and adjusts only after a large miss." }],
  },
  {
    heading: "With the agent",
    lines: [
      { key: "agent", text: "The agent's own forecast. Once it spots a change, it updates every week." },
      {
        key: "assisted",
        text: "Your forecast. At monthly reviews and agent alarms, Adjust adopts the agent's forecast and Hold keeps yours.",
      },
    ],
  },
];

export const STATUS = {
  IDLE: "idle",
  LOADING: "loading",
  PLAYING: "playing",
  PAUSED: "paused",
  AWAITING: "awaiting",
  DONE: "done",
};

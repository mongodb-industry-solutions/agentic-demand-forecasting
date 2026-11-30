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

/** Plain-language names for the AI agent's tools, shown under its suggestion. */
export const AI_TOOL_LABELS = {
  get_rules_agent_assessment: "the forecasting agent's numbers",
  get_sales_history: "sales history",
  get_promotions: "promotions",
  get_holidays: "holidays",
  compare_alphas: "faster vs. slower reaction to recent sales",
};

/** Order of lines in the scoreboard: primary comparison first, optional reference baselines below. */
export const PRIMARY_LIVE_LINE_KEYS = ["assisted", "alone", "agent"];
export const REFERENCE_LIVE_LINE_KEYS = ["baseline", "fixed"];
export const LIVE_LINE_KEYS = [...PRIMARY_LIVE_LINE_KEYS, ...REFERENCE_LIVE_LINE_KEYS];

/** Reference lines that start hidden so the chart opens on the story's four lines. */
export const DEFAULT_HIDDEN_SERIES = ["baseline", "fixed"];

/** Steps of the weekly loop, in the landing page's order. */
export const WEEK_STEP = { DATA: 0, CHECK: 1, ALARM: 2, DECIDE: 3 };

/** LeafyGreen icon for each step of the weekly pipeline. */
export const WEEK_STEP_ICONS = ["Database", "Visibility", "Bell", "Person"];

/** How the agent's forecast reacts to new sales, chosen in the settings panel. */
export const FORECAST_MODES = [
  { value: "fixed", label: "Fixed", hint: "the agent reacts to new sales at this store's usual speed." },
  { value: "adaptive", label: "Adaptive", hint: "the agent re-tunes how fast it reacts each week, based on its recent misses." },
];

/** What each step does, shown under it in the weekly loop; what each step found goes to the weekly log. */
export const WEEK_STEP_HINTS = [
  "This week's sales are revealed.",
  "It compares your forecast with the new sales.",
  "Only when your forecast seems to be falling behind.",
  "At monthly reviews and alarms, you choose Adjust or Hold.",
];

export const DEMO_STORY =
  "Replay real weekly sales from a Rossmann store where a competitor opened nearby. Your forecast is reviewed monthly; an agent checks every week and raises an alarm when it falls behind. You'll find out when the opening happened at the end.";

/** Shown above the Start button: who the visitor plays and what they're asked to judge. Never says when the change comes. */
export const PLANNER_BRIEF = {
  title: "You play Consultant + AI agent (solid purple line).",
  body: "Sales arrive one week at a time. When the demo pauses, Hold keeps your forecast and Adjust switches to the agent's. There's no wrong answer: at the end you'll see when the change happened and how your calls compared with a consultant working alone.",
};

/** One-line guide to the chart lines, in the story's order: what happened, the scheduled process, the agent. */
export const LINE_GUIDE = [
  { key: "actual", text: "what the store sold" },
  { key: "alone", text: "monthly reviews, adjusts only after a big miss" },
  { key: "agent", text: "the agent's forecast, updated weekly once it spots a change" },
  { key: "assisted", text: "you: Adjust or Hold at reviews and alarms" },
];

export const STATUS = {
  IDLE: "idle",
  LOADING: "loading",
  PLAYING: "playing",
  PAUSED: "paused",
  AWAITING: "awaiting",
  DONE: "done",
};

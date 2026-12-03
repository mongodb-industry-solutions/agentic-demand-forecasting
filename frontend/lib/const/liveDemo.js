import { LIVE_LABELS } from "./chart";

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
  get_news: "local news",
  get_weather: "weather",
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

/** The live demo always runs the adaptive agent, which re-tunes how fast it reacts from its recent misses. */
export const FORECAST_MODE = "adaptive";

/** What each step does, shown under it in the weekly loop; what each step found goes to the weekly log. */
export const WEEK_STEP_HINTS = [
  "This week's sales are revealed.",
  "It compares the published forecast with the new sales.",
  "Only when the published forecast seems to be falling behind.",
  "At monthly reviews and alarms, you choose Adjust or Hold.",
];

export const DEMO_STORY =
  "Two processes work together: the model produces a recommendation, and the planner decides what becomes the official published forecast. Replay weekly sales to see the difference between static and agentic recommendations—and the human decisions built on them.";

/** Shown above the Start button: who the visitor plays and what they're asked to judge. Never says when the change comes. */
export const PLANNER_BRIEF = {
  title: `You play ${LIVE_LABELS.assisted} (solid purple line).`,
  body: `Sales arrive one week at a time. The green model recommendation may adapt weekly, but only you can publish a new official number. "Hold" keeps the published forecast; "Adjust" adopts the recommendation. Compare your calls with ${LIVE_LABELS.alone}.`,
};

/** One-line guide to the chart lines, in the story's order: what happened, the scheduled process, the agent. */
export const LINE_GUIDE = [
  { key: "actual", text: "what the store sold" },
  { key: "alone", text: "human-published forecast from manual reviews" },
  { key: "agent", text: "agentic model's current recommendation" },
  { key: "assisted", text: "your official forecast, published with agent assistance" },
];

export const STATUS = {
  IDLE: "idle",
  LOADING: "loading",
  PLAYING: "playing",
  PAUSED: "paused",
  AWAITING: "awaiting",
  DONE: "done",
};

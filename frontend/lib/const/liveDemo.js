/** Playback and limits for the live demo; the decision cap must match the backend's pattern. */
export const SPEEDS = [
  { value: "slow", label: "Slow", tickMs: 1100 },
  { value: "normal", label: "Normal", tickMs: 600 },
  { value: "fast", label: "Fast", tickMs: 220 },
];
export const DEFAULT_SPEED = "normal";
export const MAX_DECISIONS = 100;
export const AUTOPILOT_DELAY_MS = 450; // so each automatic decision is visible before the next
export const FEED_LIMIT = 60;

/** Order and wording of the lines in the scoreboard and summary. */
export const LIVE_LINE_KEYS = ["baseline", "agent", "fixed", "alone", "assisted"];

export const STATUS = {
  IDLE: "idle",
  LOADING: "loading",
  PLAYING: "playing",
  PAUSED: "paused",
  AWAITING: "awaiting",
  DONE: "done",
};

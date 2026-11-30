/** Controls and limits for the interactive consultant sweep; the API limits must match the backend. */
export const THRESHOLD_MIN = 0;
export const THRESHOLD_MAX = 40; // slider range; the sweep curve is computed over the same range
export const THRESHOLD_STEP = 0.5;
export const API_THRESHOLD_MAX = 100; // backend rejects anything above this
export const SEED_MIN = 0;
export const SEED_MAX = 10000;
export const DEFAULT_SEED = 0;
export const DEBOUNCE_MS = 150; // wait for the slider to settle before calling the backend

export const METRIC_OPTIONS = [
  { value: "mape", label: "Average miss (MAPE)", hint: "how big the misses are" },
  { value: "bias", label: "One-sided miss (bias)", hint: "whether misses lean one way" },
];
export const DEFAULT_METRIC = METRIC_OPTIONS[0].value;

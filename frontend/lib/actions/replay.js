"use server";

import {
  API_THRESHOLD_MAX,
  METRIC_OPTIONS,
  SEED_MAX,
  SEED_MIN,
} from "@/lib/const/consultantSweep";
import { MAX_DECISIONS } from "@/lib/const/liveDemo";
import { STORE_IDS } from "@/lib/const/stores";
import { fetchBackend } from "@/lib/utils/backendFetch";

const METRICS = METRIC_OPTIONS.map((option) => option.value);
const FORECAST_MODES = ["fixed", "adaptive"];
const CODE_BY_ACTION = { adjust: "a", hold: "h" };
const MAX_SET_FORECAST = 999_999_999; // the backend accepts up to 9 digits

/** A decision is Adjust, Hold, or "custom": publish a set forecast amount (e.g. the AI agent's). */
const isValidDecision = (d) =>
  Number.isInteger(d.week) &&
  d.week >= 0 &&
  d.week < 1000 &&
  (d.action in CODE_BY_ACTION ||
    (d.action === "custom" && Number.isFinite(d.forecast) && Math.round(d.forecast) >= 1 && d.forecast <= MAX_SET_FORECAST));

const encodeDecision = (d) =>
  `${d.week}:${d.action === "custom" ? `c${Math.round(d.forecast)}` : CODE_BY_ACTION[d.action]}`;

/**
 * Check replay settings that come from the browser; the backend checks them again.
 * @returns an error message, or null when the settings are valid
 */
const findSettingsError = ({ storeId, decisions, threshold, seed, metric, forecastMode }) => {
  const isThresholdValid =
    threshold === null || (Number.isFinite(threshold) && threshold >= 0 && threshold <= API_THRESHOLD_MAX);
  const isSeedValid = Number.isInteger(seed) && seed >= SEED_MIN && seed <= SEED_MAX;
  const areDecisionsValid =
    Array.isArray(decisions) && decisions.length <= MAX_DECISIONS && decisions.every(isValidDecision);

  if (!STORE_IDS.includes(storeId)) return `Unknown store ${storeId}`;
  if (!METRICS.includes(metric)) return `Unknown metric ${metric}`;
  if (!FORECAST_MODES.includes(forecastMode)) return "Invalid forecast mode";
  if (!isThresholdValid || !isSeedValid || !areDecisionsValid) return "Invalid replay settings";
  return null;
};

const toQuery = ({ storeId, decisions, threshold, seed, metric, forecastMode }) => ({
  store_id: storeId,
  decisions: decisions.map(encodeDecision).join(","),
  threshold,
  jitter_seed: seed,
  metric,
  forecast_mode: forecastMode,
});

/**
 * Replay a store's sales week by week up to the next decision the human has not made yet.
 * @param settings `{ storeId, decisions, threshold, seed, metric, forecastMode }`: storeId is one of
 *   STORE_IDS; decisions are the presenter's calls so far, `[{ week, action }]` with action "adjust"
 *   or "hold"; threshold is the deviation % for the rule and alerts, or null for the documented
 *   default; seed is the review-timing jitter seed; metric is "mape" or "bias"; forecastMode is
 *   "fixed" or "adaptive"
 * @returns `{ data }` (config, rows, pending prompt, summary) or `{ error }`
 */
export async function getReplay(settings) {
  const error = findSettingsError(settings);
  return error ? { error } : fetchBackend("/api/replay", toQuery(settings));
}

/**
 * Ask the backend's LLM agent for a second opinion on the pending decision. It replays with the same
 * settings, so the answer is about the decision the presenter sees.
 * @param settings same as getReplay
 * @returns `{ data }` (recommendation, confidence, rationale, factors, tools_used, model) or `{ error }`
 */
export async function getAiSuggestion(settings) {
  const error = findSettingsError(settings);
  return error ? { error } : fetchBackend("/api/replay/ai-suggestion", toQuery(settings));
}

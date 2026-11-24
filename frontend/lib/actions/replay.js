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
const CODE_BY_ACTION = { adjust: "a", hold: "h" };

/**
 * Replay a store's sales week by week up to the next decision the human has not made yet.
 * Inputs come from the browser, so they are checked here as well as in the backend.
 * @param storeId one of STORE_IDS
 * @param decisions the presenter's calls so far, `[{ week, action }]` with action "adjust" or "hold"
 * @param threshold deviation % for the rule and alerts, or null for the documented default
 * @param seed integer seed for review-timing jitter
 * @param metric "mape" or "bias"
 * @param forecastMode "fixed" or "adaptive"
 * @returns `{ data }` (config, rows, pending prompt, summary) or `{ error }`
 */
export async function getReplay({ storeId, decisions, threshold, seed, metric, forecastMode }) {
  const isThresholdValid =
    threshold === null || (Number.isFinite(threshold) && threshold >= 0 && threshold <= API_THRESHOLD_MAX);
  const isSeedValid = Number.isInteger(seed) && seed >= SEED_MIN && seed <= SEED_MAX;
  const areDecisionsValid =
    Array.isArray(decisions) &&
    decisions.length <= MAX_DECISIONS &&
    decisions.every(
      (d) => Number.isInteger(d.week) && d.week >= 0 && d.week < 1000 && d.action in CODE_BY_ACTION
    );

  if (!STORE_IDS.includes(storeId)) return { error: `Unknown store ${storeId}` };
  if (!METRICS.includes(metric)) return { error: `Unknown metric ${metric}` };
  if (!["fixed", "adaptive"].includes(forecastMode)) return { error: "Invalid forecast mode" };
  if (!isThresholdValid || !isSeedValid || !areDecisionsValid) return { error: "Invalid replay settings" };

  return fetchBackend("/api/replay", {
    store_id: storeId,
    decisions: decisions.map((d) => `${d.week}:${CODE_BY_ACTION[d.action]}`).join(","),
    threshold,
    jitter_seed: seed,
    metric,
    forecast_mode: forecastMode,
  });
}

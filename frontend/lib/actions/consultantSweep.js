"use server";

import {
  API_THRESHOLD_MAX,
  METRIC_OPTIONS,
  SEED_MAX,
  SEED_MIN,
} from "@/lib/const/consultantSweep";
import { STORE_IDS } from "@/lib/const/stores";
import { fetchBackend } from "@/lib/utils/backendFetch";

const METRICS = METRIC_OPTIONS.map((option) => option.value);

/**
 * Run the simulated consultant live for one store with the viewer's settings.
 * Inputs are checked here as well as in the backend, since they come from the browser.
 * @param storeId one of STORE_IDS
 * @param threshold deviation % that triggers an adjustment, or null for the documented default
 * @param seed integer seed for the review-timing jitter
 * @param metric "mape" or "bias"
 * @returns `{ data }` (consultant result with model.review_log) or `{ error }`
 */
export async function getConsultantSweep({ storeId, threshold, seed, metric }) {
  const isThresholdValid =
    threshold === null || (Number.isFinite(threshold) && threshold >= 0 && threshold <= API_THRESHOLD_MAX);
  const isSeedValid = Number.isInteger(seed) && seed >= SEED_MIN && seed <= SEED_MAX;

  if (!STORE_IDS.includes(storeId)) return { error: `Unknown store ${storeId}` };
  if (!METRICS.includes(metric)) return { error: `Unknown metric ${metric}` };
  if (!isThresholdValid || !isSeedValid) return { error: "Threshold or seed out of range" };

  return fetchBackend("/api/consultant-sweep", {
    store_id: storeId,
    threshold,
    jitter_seed: seed,
    metric,
  });
}

/**
 * Fetch the precomputed RMSE-vs-threshold curve (min/mean/max across jitter seeds) for a store.
 * @param storeId one of STORE_IDS
 * @param metric "mape" or "bias"
 * @returns `{ data }` or `{ error }`
 */
export async function getSweepCurve(storeId, metric) {
  if (!STORE_IDS.includes(storeId)) return { error: `Unknown store ${storeId}` };
  if (!METRICS.includes(metric)) return { error: `Unknown metric ${metric}` };
  return fetchBackend("/api/consultant-sweep/curve", { store_id: storeId, metric });
}

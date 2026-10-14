"use client";

import { useEffect, useState } from "react";

import { getConsultantSweep, getSweepCurve } from "@/lib/actions/consultantSweep";
import { getForecast } from "@/lib/actions/forecast";
import { DEBOUNCE_MS, DEFAULT_METRIC, DEFAULT_SEED, SEED_MAX } from "@/lib/const/consultantSweep";
import { STORE_IDS } from "@/lib/const/stores";

/**
 * State for the consultant sweep section: the controls, the fixed baseline/agentic data, the live
 * consultant result and the precomputed sensitivity curve.
 *
 * Only the consultant is recomputed when a control moves (debounced, stale responses ignored); the
 * previous result stays on screen while the next one loads. Switching store clears everything.
 * `threshold` is null until the viewer moves the slider, which means "the documented default".
 * @returns controls and setters, `fixed` (forecast response), `consultant`, `curve`, `error`, `isUpdating`
 */
export const useConsultantSweep = () => {
  const [storeId, setStoreId] = useState(STORE_IDS[0]);
  const [threshold, setThreshold] = useState(null);
  const [seed, setSeed] = useState(DEFAULT_SEED);
  const [metric, setMetric] = useState(DEFAULT_METRIC);
  const [fixed, setFixed] = useState(null);
  const [consultant, setConsultant] = useState(null);
  const [curve, setCurve] = useState(null);
  const [error, setError] = useState(null);
  const [isUpdating, setIsUpdating] = useState(true);

  // Baseline and agentic: replayed once per store, never recomputed
  useEffect(() => {
    let isStale = false;
    setFixed(null);
    setConsultant(null);
    setThreshold(null);
    getForecast(storeId)
      .then((result) => {
        if (isStale) return;
        setFixed(result.data ?? null);
        if (result.error) setError(result.error);
      })
      .catch(() => !isStale && setError("Request failed"));
    return () => {
      isStale = true;
    };
  }, [storeId]);

  // Precomputed sensitivity curve for this store and metric
  useEffect(() => {
    let isStale = false;
    setCurve(null);
    getSweepCurve(storeId, metric)
      .then((result) => !isStale && setCurve(result.data ?? null))
      .catch(() => !isStale && setCurve(null));
    return () => {
      isStale = true;
    };
  }, [storeId, metric]);

  // Live consultant: debounced so a slider drag makes a few calls, not hundreds
  useEffect(() => {
    let isStale = false;
    setIsUpdating(true);
    const timer = setTimeout(() => {
      getConsultantSweep({ storeId, threshold, seed, metric })
        .then((result) => {
          if (isStale) return;
          if (result.data) setConsultant(result.data);
          setError(result.error ?? null);
        })
        .catch(() => !isStale && setError("Request failed"))
        .finally(() => !isStale && setIsUpdating(false));
    }, DEBOUNCE_MS);
    return () => {
      isStale = true;
      clearTimeout(timer);
    };
  }, [storeId, threshold, seed, metric]);

  const handleReroll = () => setSeed(Math.floor(Math.random() * (SEED_MAX + 1)));

  return {
    storeId, setStoreId,
    threshold, setThreshold,
    seed, setSeed,
    metric, setMetric,
    handleReroll,
    fixed, consultant, curve, error, isUpdating,
  };
};

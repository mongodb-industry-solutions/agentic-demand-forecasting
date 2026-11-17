"use client";

import { useEffect, useState } from "react";

import { getForecast } from "@/lib/actions/forecast";
import { STORE_IDS } from "@/lib/const/stores";

/**
 * State for the dashboard: the selected store and its forecast data.
 * Data is cleared on every store change so the previous store is never shown as the new one,
 * and a response that arrives after the selection changed again is ignored.
 * @returns `{ storeId, setStoreId, forecast, error, isLoading }`
 */
export const useForecast = () => {
  const [storeId, setStoreId] = useState(STORE_IDS[0]);
  const [forecast, setForecast] = useState(null);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isStale = false;
    setIsLoading(true);
    setForecast(null);
    setError(null);

    getForecast(storeId)
      .then((result) => {
        if (isStale) return;
        setForecast(result.data ?? null);
        setError(result.error ?? null);
      })
      .catch(() => {
        if (!isStale) setError("Request failed");
      })
      .finally(() => {
        if (!isStale) setIsLoading(false);
      });

    return () => {
      isStale = true;
    };
  }, [storeId]);

  return { storeId, setStoreId, forecast, error, isLoading };
};

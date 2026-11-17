"use server";

import { STORE_IDS } from "@/lib/const/stores";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

/**
 * Fetch one store's merged actual / baseline / agentic series and metrics from the backend.
 * Runs on the server, so the backend URL never reaches the browser.
 * @param storeId one of STORE_IDS
 * @returns `{ data }` on success, or `{ error }` with a message safe to show in the UI
 */
export async function getForecast(storeId) {
  if (!STORE_IDS.includes(storeId)) {
    return { error: `Unknown store ${storeId}` };
  }

  try {
    const response = await fetch(`${BACKEND_URL}/api/forecast/${storeId}`, {
      cache: "no-store",
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      return { error: body.detail ?? `Backend returned ${response.status}` };
    }
    return { data: await response.json() };
  } catch (error) {
    console.error("Forecast fetch failed:", error);
    return { error: "Could not reach the backend" };
  }
}

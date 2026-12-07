const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

/**
 * GET a backend path from a server action, so the backend URL never reaches the browser.
 * @param path path under the backend, e.g. "/api/consultant-sweep"
 * @param params query parameters; null/undefined values are left out
 * @returns `{ data }` on success, or `{ error }` with a message safe to show in the UI
 */
export const fetchBackend = async (path, params = {}) => {
  const query = new URLSearchParams(
    Object.entries(params)
      .filter(([, value]) => value != null)
      .map(([key, value]) => [key, String(value)])
  );

  try {
    const response = await fetch(`${BACKEND_URL}${path}?${query}`, { cache: "no-store" });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      return { error: typeof body.detail === "string" ? body.detail : `Backend returned ${response.status}` };
    }
    return { data: await response.json() };
  } catch (error) {
    console.error("Backend fetch failed:", error);
    return { error: "Could not reach the backend" };
  }
};

/**
 * POST JSON to a backend path from a server action, keeping BACKEND_URL server-side.
 * @param path path under the backend, e.g. "/api/chatbot/message"
 * @param body JSON-serializable payload
 * @returns `{ data }` on success, or `{ error }` with a message safe to show in the UI
 */
export const postBackend = async (path, body) => {
  try {
    const response = await fetch(`${BACKEND_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      return { error: typeof payload.detail === "string" ? payload.detail : `Backend returned ${response.status}` };
    }
    return { data: await response.json() };
  } catch (error) {
    console.error("Backend POST failed:", error);
    return { error: "Could not reach the backend" };
  }
};

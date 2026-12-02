import type { BackendHealth, HealthCheckResult } from "../types/health";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://127.0.0.1:8000";

const HEALTH_TIMEOUT_MS = 4000;

/**
 * Query the FastAPI backend health endpoint and measure response latency.
 */
export async function checkBackendHealth(): Promise<HealthCheckResult> {
  const startedAt = performance.now();
  const controller = new AbortController();
  const timeoutId = window.setTimeout(
    () => controller.abort(),
    HEALTH_TIMEOUT_MS
  );

  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    const latencyMs = Math.round(performance.now() - startedAt);

    if (!response.ok) {
      return {
        online: false,
        latencyMs,
        data: null,
        error: `Backend responded with HTTP ${response.status} ${response.statusText}`,
        checkedAt: new Date().toISOString(),
      };
    }

    const data = (await response.json()) as BackendHealth;
    return {
      online: true,
      latencyMs,
      data,
      error: null,
      checkedAt: new Date().toISOString(),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - startedAt);
    const message =
      err instanceof DOMException && err.name === "AbortError"
        ? `Request timed out after ${HEALTH_TIMEOUT_MS} ms`
        : err instanceof Error
          ? err.message
          : "Unable to reach backend service";

    return {
      online: false,
      latencyMs,
      data: null,
      error: message,
      checkedAt: new Date().toISOString(),
    };
  } finally {
    window.clearTimeout(timeoutId);
  }
}

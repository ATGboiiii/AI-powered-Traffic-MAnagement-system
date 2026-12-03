import type { BackendHealth, HealthCheckResult } from "../types/health";
import type {
  CalibrationUpdateRequest,
  DashboardSnapshot,
  IntersectionCalibration,
  ManualEmergencyRequest,
  ManualEmergencyResponse,
  RoadId,
  SimulationConfigResponse,
  SimulationConfigUpdate,
  SimulationControlResponse,
  SystemHealth,
  VisionStatusResponse,
} from "../types/traffic";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://127.0.0.1:8000";

const REQUEST_TIMEOUT_MS = 5000;

export function getWebSocketUrl(): string {
  const wsBase = API_BASE_URL.replace(/^http/i, "ws");
  return `${wsBase}/ws/live`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(
    () => controller.abort(),
    REQUEST_TIMEOUT_MS
  );

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `HTTP ${response.status} ${response.statusText}`;
      try {
        const errBody = (await response.json()) as { detail?: unknown };
        if (typeof errBody.detail === "string") {
          detail = errBody.detail;
        }
      } catch {
        // Keep HTTP status fallback
      }
      throw new Error(detail);
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error(`Request timed out after ${REQUEST_TIMEOUT_MS} ms`);
    }
    throw err instanceof Error
      ? err
      : new Error("Unable to communicate with TRAFFICMIND AI backend");
  } finally {
    window.clearTimeout(timeoutId);
  }
}

export async function getHealth(): Promise<SystemHealth> {
  return requestJson<SystemHealth>("/health");
}

export async function getDashboardState(): Promise<DashboardSnapshot> {
  return requestJson<DashboardSnapshot>("/api/state");
}

export async function startSimulation(): Promise<SimulationControlResponse> {
  return requestJson<SimulationControlResponse>("/api/simulation/start", {
    method: "POST",
  });
}

export async function stopSimulation(): Promise<SimulationControlResponse> {
  return requestJson<SimulationControlResponse>("/api/simulation/stop", {
    method: "POST",
  });
}

export async function getSimulationConfig(): Promise<SimulationConfigResponse> {
  return requestJson<SimulationConfigResponse>("/api/simulation/config");
}

export async function updateSimulationConfig(
  payload: SimulationConfigUpdate
): Promise<SimulationConfigResponse> {
  return requestJson<SimulationConfigResponse>("/api/simulation/config", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getVisionStatus(): Promise<VisionStatusResponse> {
  return requestJson<VisionStatusResponse>("/api/vision/status");
}

export async function startVisionPipeline(): Promise<VisionStatusResponse> {
  return requestJson<VisionStatusResponse>("/api/vision/start", {
    method: "POST",
  });
}

export async function stopVisionPipeline(): Promise<VisionStatusResponse> {
  return requestJson<VisionStatusResponse>("/api/vision/stop", {
    method: "POST",
  });
}

export async function updateVisionCalibration(
  payload: CalibrationUpdateRequest
): Promise<IntersectionCalibration> {
  return requestJson<IntersectionCalibration>("/api/vision/calibration", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function resetVisionCalibration(
  calibrated = true
): Promise<IntersectionCalibration> {
  return requestJson<IntersectionCalibration>(
    `/api/vision/calibration/reset?calibrated=${String(calibrated)}`,
    { method: "POST" }
  );
}

export async function clearRoadCalibration(
  roadId: RoadId
): Promise<IntersectionCalibration> {
  return requestJson<IntersectionCalibration>(
    `/api/vision/calibration/${roadId}`,
    { method: "DELETE" }
  );
}

export function getVisionPreviewUrl(cacheBust: number): string {
  return `${API_BASE_URL}/api/vision/preview?t=${cacheBust}`;
}

export async function triggerManualEmergency(
  payload: ManualEmergencyRequest
): Promise<ManualEmergencyResponse> {
  return requestJson<ManualEmergencyResponse>("/api/emergency/manual", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/**
 * Legacy helper retained for direct health diagnostics.
 */
export async function checkBackendHealth(): Promise<HealthCheckResult> {
  const startedAt = performance.now();
  try {
    const data = await requestJson<BackendHealth>("/health");
    return {
      online: true,
      latencyMs: Math.round(performance.now() - startedAt),
      data,
      error: null,
      checkedAt: new Date().toISOString(),
    };
  } catch (err) {
    return {
      online: false,
      latencyMs: Math.round(performance.now() - startedAt),
      data: null,
      error: err instanceof Error ? err.message : "Backend unreachable",
      checkedAt: new Date().toISOString(),
    };
  }
}

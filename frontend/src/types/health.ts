export interface BackendHealth {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  mode: "simulation" | "camera" | "hybrid";
  simulation_available: boolean;
  safety_notice: string;
  timestamp_utc: string;
}

export interface HealthCheckResult {
  online: boolean;
  latencyMs: number;
  data: BackendHealth | null;
  error: string | null;
  checkedAt: string;
}

import type { SystemHealth } from "./traffic";

export type BackendHealth = SystemHealth;

export interface HealthCheckResult {
  online: boolean;
  latencyMs: number;
  data: BackendHealth | null;
  error: string | null;
  checkedAt: string;
}

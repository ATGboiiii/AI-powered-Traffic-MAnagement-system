import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  RefreshCw,
  ServerOff,
  ShieldAlert,
  TrafficCone,
} from "lucide-react";
import { API_BASE_URL, checkBackendHealth } from "./services/api";
import type { HealthCheckResult } from "./types/health";

const POLL_INTERVAL_MS = 5000;

export function App() {
  const [health, setHealth] = useState<HealthCheckResult | null>(null);
  const [isChecking, setIsChecking] = useState<boolean>(true);
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);

  const runHealthCheck = useCallback(async () => {
    setIsChecking(true);
    const result = await checkBackendHealth();
    setHealth(result);
    setIsChecking(false);
  }, []);

  useEffect(() => {
    void runHealthCheck();
  }, [runHealthCheck]);

  useEffect(() => {
    if (!autoRefresh) {
      return;
    }
    const timer = window.setInterval(() => {
      void runHealthCheck();
    }, POLL_INTERVAL_MS);

    return () => window.clearInterval(timer);
  }, [autoRefresh, runHealthCheck]);

  const isOnline = health?.online ?? false;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
              <TrafficCone className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-white">
                TRAFFICMIND AI
              </h1>
              <p className="text-xs text-slate-400">
                Smart Traffic Management &amp; Emergency Response Platform
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-medium ring-1 ${
                isChecking && !health
                  ? "bg-slate-800 text-slate-300 ring-slate-700"
                  : isOnline
                    ? "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30"
                    : "bg-rose-500/15 text-rose-300 ring-rose-500/30"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isChecking && !health
                    ? "animate-pulse bg-slate-400"
                    : isOnline
                      ? "bg-emerald-400"
                      : "bg-rose-400"
                }`}
              />
              {isChecking && !health
                ? "Checking Backend..."
                : isOnline
                  ? "Backend Online"
                  : "Backend Offline"}
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
          <div>
            <p className="font-medium text-amber-100">
              Educational Miniature Traffic Demonstration Only
            </p>
            <p className="mt-0.5 text-amber-200/80">
              Phase 1 foundation mode: monitors backend API availability and
              system readiness. Never connect this software to real public-road
              traffic infrastructure.
            </p>
          </div>
        </div>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
            <div className="flex items-center gap-3">
              {isOnline ? (
                <CheckCircle2 className="h-6 w-6 text-emerald-400" />
              ) : (
                <ServerOff className="h-6 w-6 text-rose-400" />
              )}
              <div>
                <h2 className="text-base font-semibold text-white">
                  Backend Connectivity Monitor
                </h2>
                <p className="text-xs text-slate-400">
                  Target endpoint:{" "}
                  <code className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-200">
                    {API_BASE_URL}/api/v1/health
                  </code>
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-700 bg-slate-800 accent-emerald-500"
                />
                Auto-check (5s)
              </label>

              <button
                type="button"
                onClick={() => void runHealthCheck()}
                disabled={isChecking}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${isChecking ? "animate-spin" : ""}`}
                />
                {isChecking ? "Checking..." : "Check Backend"}
              </button>
            </div>
          </div>

          {!isOnline && health && (
            <div className="mt-4 flex items-start gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
              <div>
                <p className="font-medium text-rose-100">
                  Backend is not reachable — Safe Standby Active
                </p>
                <p className="mt-1 text-xs text-rose-200/80">
                  Error: {health.error}
                </p>
                <p className="mt-2 text-xs text-slate-300">
                  Start the FastAPI server from{" "}
                  <code className="rounded bg-slate-800 px-1.5 py-0.5">
                    trafficmind-ai/backend
                  </code>{" "}
                  using{" "}
                  <code className="rounded bg-slate-800 px-1.5 py-0.5">
                    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
                  </code>
                  .
                </p>
              </div>
            </div>
          )}

          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <p className="text-xs text-slate-400">Connection State</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {health ? (isOnline ? "CONNECTED" : "DISCONNECTED") : "CHECKING"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Latency: {health ? `${health.latencyMs} ms` : "—"}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <p className="text-xs text-slate-400">Operation Mode</p>
              <p className="mt-1 text-lg font-semibold uppercase text-emerald-300">
                {health?.data?.mode ?? "standby"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Simulation fallback:{" "}
                {health?.data
                  ? health.data.simulation_available
                    ? "Enabled"
                    : "Disabled"
                  : "Unknown"}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <p className="text-xs text-slate-400">Backend Version</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {health?.data?.version ?? "—"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Env: {health?.data?.environment ?? "—"}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <p className="text-xs text-slate-400">Last Checked</p>
              <p className="mt-1 text-sm font-medium text-white">
                {health
                  ? new Date(health.checkedAt).toLocaleTimeString()
                  : "—"}
              </p>
              <p className="mt-1 truncate text-xs text-slate-500">
                {health?.data?.service ?? "Awaiting backend"}
              </p>
            </div>
          </div>
        </section>

        <section className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Activity className="h-4 w-4 text-emerald-400" />
              Phase 1 Scope Active
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Project scaffolding, typed configuration, backend health API, and
              frontend connectivity verification are active. Vehicle detection,
              ML congestion forecasting, and adaptive signal controllers will be
              added in upcoming phases.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Cpu className="h-4 w-4 text-sky-400" />
              Safety-First Architecture
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              All future AI timing proposals will pass through a deterministic
              Signal Safety Controller enforcing green → yellow → all-red
              clearance and preventing conflicting green approaches.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;

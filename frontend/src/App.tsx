import { AlertTriangle, Loader2, RefreshCw, WifiOff } from "lucide-react";
import { AIIntelligencePanel } from "./components/AIIntelligencePanel";
import { AnalyticsPanel } from "./components/AnalyticsPanel";
import { EmergencyResponsePanel } from "./components/EmergencyResponsePanel";
import { ExplainableAIPanel } from "./components/ExplainableAIPanel";
import { HeaderBar } from "./components/HeaderBar";
import { IntersectionVisualizer } from "./components/IntersectionVisualizer";
import { RoadMonitoringGrid } from "./components/RoadMonitoringGrid";
import { SimulationControlPanel } from "./components/SimulationControlPanel";
import { SystemHealthPanel } from "./components/SystemHealthPanel";
import { VisionCalibrationPanel } from "./components/VisionCalibrationPanel";
import { useTrafficDashboard } from "./hooks/useTrafficDashboard";
import { API_BASE_URL } from "./services/api";

export function App() {
  const {
    snapshot,
    presets,
    connectionStatus,
    isInitialLoading,
    isActionPending,
    actionError,
    isStale,
    lastUpdatedAgeSeconds,
    history,
    vehiclesServedCount,
    emergencyEventCount,
    voiceEnabled,
    announcementStatus,
    setVoiceEnabled,
    handleStartSimulation,
    handleStopSimulation,
    handleApplyPreset,
    handleUpdateArrivalRates,
    handleTriggerEmergency,
    handleClearEmergency,
    replayEmergencyAnnouncement,
    reconnectNow,
  } = useTrafficDashboard();

  return (
    <div className="min-h-screen bg-[#070b12] text-slate-100">
      <HeaderBar
        connectionStatus={connectionStatus}
        isStale={isStale}
        lastUpdatedAgeSeconds={lastUpdatedAgeSeconds}
        systemHealth={snapshot?.system_health ?? null}
        simulationRunning={snapshot?.simulation_running ?? false}
        isActionPending={isActionPending}
        voiceEnabled={voiceEnabled}
        onToggleVoice={setVoiceEnabled}
        onStartSimulation={() => void handleStartSimulation()}
        onStopSimulation={() => void handleStopSimulation()}
        onReconnect={reconnectNow}
      />

      <main className="mx-auto max-w-[1600px] space-y-6 px-4 py-6 sm:px-6">
        {/* Disconnected Banner */}
        {connectionStatus === "disconnected" && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
            <div className="flex items-center gap-2.5">
              <WifiOff className="h-4 w-4 shrink-0 text-rose-400" />
              <div>
                <p className="font-semibold text-rose-100">
                  Live backend stream disconnected ({API_BASE_URL})
                </p>
                <p className="text-rose-200/80">
                  {snapshot
                    ? "Displaying last known telemetry snapshot while attempting automatic reconnect."
                    : "Start the FastAPI backend server to stream live intersection telemetry."}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={reconnectNow}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 bg-rose-500/20 px-3 py-1.5 font-semibold text-rose-100 hover:bg-rose-500/30"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Connection
            </button>
          </div>
        )}

        {/* Stale Telemetry Banner */}
        {isStale && snapshot && (
          <div className="flex items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            <span className="inline-flex items-center gap-2 font-medium">
              <AlertTriangle className="h-4 w-4 text-amber-400" />
              Telemetry may be stale — last snapshot received{" "}
              <span className="font-bold tabular-nums">
                {lastUpdatedAgeSeconds}s
              </span>{" "}
              ago.
            </span>
            <button
              type="button"
              onClick={reconnectNow}
              className="rounded-md border border-amber-400/40 px-2.5 py-1 text-[11px] font-semibold text-amber-100 hover:bg-amber-500/20"
            >
              Refresh
            </button>
          </div>
        )}

        {/* Action Error Banner */}
        {actionError && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-2.5 text-xs text-rose-200">
            <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{actionError}</span>
          </div>
        )}

        {/* Initial Loading State */}
        {isInitialLoading && !snapshot ? (
          <div className="flex min-h-[420px] flex-col items-center justify-center rounded-2xl border border-slate-800 bg-[#0d1526] p-8 text-center">
            <Loader2 className="h-8 w-8 animate-spin text-teal-400" />
            <h2 className="mt-4 text-base font-semibold text-white">
              Connecting to TRAFFICMIND AI Control Plane...
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Fetching intersection state from {API_BASE_URL}/api/state and
              subscribing to /ws/live
            </p>
          </div>
        ) : !snapshot ? (
          <div className="flex min-h-[360px] flex-col items-center justify-center rounded-2xl border border-slate-800 bg-[#0d1526] p-8 text-center">
            <WifiOff className="h-8 w-8 text-rose-400" />
            <h2 className="mt-4 text-base font-semibold text-white">
              Backend Unavailable — Safe Standby Mode
            </h2>
            <p className="mt-1 max-w-md text-xs text-slate-400">
              Could not load initial intersection telemetry from{" "}
              <code className="rounded bg-slate-800 px-1.5 py-0.5 text-slate-200">
                {API_BASE_URL}
              </code>
              . Ensure FastAPI is running and click Retry Connection.
            </p>
            <button
              type="button"
              onClick={reconnectNow}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-teal-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-teal-400"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Connection
            </button>
          </div>
        ) : (
          <>
            {/* Top Primary Workspace: Intersection Twin + Emergency & AI Intelligence */}
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-6 xl:col-span-5">
                <IntersectionVisualizer
                  snapshot={snapshot}
                  isStale={isStale}
                />
              </div>

              <div className="space-y-6 lg:col-span-6 xl:col-span-7">
                <div className="grid gap-6 xl:grid-cols-2">
                  <AIIntelligencePanel snapshot={snapshot} />
                  <EmergencyResponsePanel
                    snapshot={snapshot}
                    isActionPending={isActionPending}
                    voiceEnabled={voiceEnabled}
                    announcementStatus={announcementStatus}
                    onTriggerEmergency={(road) =>
                      void handleTriggerEmergency(road)
                    }
                    onClearEmergency={(road) =>
                      void handleClearEmergency(road)
                    }
                    onReplayAnnouncement={replayEmergencyAnnouncement}
                  />
                </div>

                <ExplainableAIPanel snapshot={snapshot} />
              </div>
            </div>

            {/* Simulation Presets & Configurable Arrival Rates */}
            <SimulationControlPanel
              snapshot={snapshot}
              presets={presets}
              isActionPending={isActionPending}
              onApplyPreset={(presetId) => void handleApplyPreset(presetId)}
              onUpdateArrivalRates={(rates) =>
                void handleUpdateArrivalRates(rates)
              }
            />

            {/* 4-Road Monitoring Grid */}
            <RoadMonitoringGrid snapshot={snapshot} />

            {/* 4-Road Vision Calibration & Region Metrics */}
            <VisionCalibrationPanel />

            {/* Analytics & System Health */}
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-6">
                <AnalyticsPanel
                  snapshot={snapshot}
                  history={history}
                  vehiclesServedCount={vehiclesServedCount}
                  emergencyEventCount={emergencyEventCount}
                />
              </div>
              <div className="lg:col-span-6">
                <SystemHealthPanel
                  health={snapshot.system_health}
                  connectionStatus={connectionStatus}
                  lastUpdatedAgeSeconds={lastUpdatedAgeSeconds}
                />
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

export default App;

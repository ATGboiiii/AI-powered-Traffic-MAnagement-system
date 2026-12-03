import { useEffect, useState } from "react";
import {
  Camera,
  Clock,
  Play,
  Radio,
  RefreshCw,
  ShieldCheck,
  Square,
  TrafficCone,
  Volume2,
  VolumeX,
} from "lucide-react";
import type { ConnectionStatus, SystemHealth } from "../types/traffic";

interface HeaderBarProps {
  connectionStatus: ConnectionStatus;
  isStale: boolean;
  lastUpdatedAgeSeconds: number;
  systemHealth: SystemHealth | null;
  simulationRunning: boolean;
  isActionPending: boolean;
  voiceEnabled: boolean;
  onToggleVoice: (enabled: boolean) => void;
  onStartSimulation: () => void;
  onStopSimulation: () => void;
  onReconnect: () => void;
}

export function HeaderBar({
  connectionStatus,
  isStale,
  lastUpdatedAgeSeconds,
  systemHealth,
  simulationRunning,
  isActionPending,
  voiceEnabled,
  onToggleVoice,
  onStartSimulation,
  onStopSimulation,
  onReconnect,
}: HeaderBarProps) {
  const [clockText, setClockText] = useState<string>(() =>
    new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    })
  );

  useEffect(() => {
    const timer = window.setInterval(() => {
      setClockText(
        new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      );
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const mode = systemHealth?.mode ?? "simulation";
  const isOnline = connectionStatus === "connected";

  const statusPill = (() => {
    if (isStale) {
      return {
        label: `Stale Data (${lastUpdatedAgeSeconds}s)`,
        classes:
          "border-amber-500/40 bg-amber-500/10 text-amber-300",
        dot: "bg-amber-400 animate-pulse",
      };
    }
    if (connectionStatus === "connected") {
      return {
        label: "System Online",
        classes:
          "border-teal-500/40 bg-teal-500/10 text-teal-300",
        dot: "bg-teal-400",
      };
    }
    if (
      connectionStatus === "connecting" ||
      connectionStatus === "reconnecting"
    ) {
      return {
        label:
          connectionStatus === "connecting"
            ? "Connecting..."
            : "Reconnecting...",
        classes:
          "border-cyan-500/40 bg-cyan-500/10 text-cyan-300",
        dot: "bg-cyan-400 animate-pulse",
      };
    }
    return {
      label: "System Offline",
      classes: "border-rose-500/40 bg-rose-500/10 text-rose-300",
      dot: "bg-rose-400",
    };
  })();

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-[#0b1220]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        {/* Brand Identity */}
        <div className="flex items-center gap-3.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-teal-500/35 bg-gradient-to-br from-teal-500/20 to-cyan-500/10 text-teal-300 shadow-[0_0_20px_rgba(20,184,166,0.18)]">
            <TrafficCone className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-wider text-slate-50 sm:text-lg">
                TRAFFICMIND AI
              </h1>
              <span className="hidden rounded border border-teal-500/30 bg-teal-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-teal-300 sm:inline-block">
                Smart Intersection OS
              </span>
            </div>
            <p className="flex items-center gap-1.5 text-[11px] text-slate-400">
              <ShieldCheck className="h-3.5 w-3.5 text-teal-400" />
              Educational Miniature Demo — Non-Public Infrastructure
            </p>
          </div>
        </div>

        {/* Status Badges & Live Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Online / Offline / Stale Badge */}
          <span
            className={`inline-flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${statusPill.classes}`}
          >
            <span className={`h-2 w-2 rounded-full ${statusPill.dot}`} />
            {statusPill.label}
          </span>

          {/* Mode Badge: Simulation vs Live Camera */}
          <span
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
              mode === "simulation"
                ? "border-cyan-500/35 bg-cyan-500/10 text-cyan-200"
                : "border-emerald-500/35 bg-emerald-500/10 text-emerald-200"
            }`}
          >
            {mode === "simulation" ? (
              <Radio className="h-3.5 w-3.5 text-cyan-400" />
            ) : (
              <Camera className="h-3.5 w-3.5 text-emerald-400" />
            )}
            {mode === "simulation"
              ? "Simulation Mode (Mock Data)"
              : mode === "camera"
                ? "Live Camera Mode"
                : "Hybrid Mode"}
          </span>

          {/* Simulation Start / Stop */}
          {isOnline ? (
            simulationRunning ? (
              <button
                type="button"
                onClick={onStopSimulation}
                disabled={isActionPending}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
                Stop Sim
              </button>
            ) : (
              <button
                type="button"
                onClick={onStartSimulation}
                disabled={isActionPending}
                className="inline-flex items-center gap-1.5 rounded-lg border border-teal-400/50 bg-teal-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5 fill-current" />
                Start Sim
              </button>
            )
          ) : (
            <button
              type="button"
              onClick={onReconnect}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-semibold text-cyan-200 transition hover:bg-cyan-500/25"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reconnect
            </button>
          )}

          {/* Voice Alert Toggle */}
          <button
            type="button"
            onClick={() => onToggleVoice(!voiceEnabled)}
            title={
              voiceEnabled
                ? "Mute emergency voice alerts"
                : "Enable emergency voice alerts"
            }
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
              voiceEnabled
                ? "border-slate-700 bg-slate-800/80 text-slate-200 hover:border-teal-500/40"
                : "border-slate-800 bg-slate-900/80 text-slate-500 hover:text-slate-300"
            }`}
          >
            {voiceEnabled ? (
              <Volume2 className="h-3.5 w-3.5 text-teal-400" />
            ) : (
              <VolumeX className="h-3.5 w-3.5" />
            )}
            <span className="hidden md:inline">
              {voiceEnabled ? "Voice On" : "Voice Muted"}
            </span>
          </button>

          {/* Current Time */}
          <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-xs font-medium text-slate-300 tabular-nums">
            <Clock className="h-3.5 w-3.5 text-cyan-400" />
            {clockText}
          </div>
        </div>
      </div>
    </header>
  );
}

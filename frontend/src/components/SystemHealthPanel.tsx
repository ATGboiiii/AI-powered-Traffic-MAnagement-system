import {
  AlertTriangle,
  Camera,
  Cpu,
  Database,
  ScanEye,
  Server,
  ShieldCheck,
} from "lucide-react";
import type { ConnectionStatus, SystemHealth } from "../types/traffic";

interface SystemHealthPanelProps {
  health: SystemHealth;
  connectionStatus: ConnectionStatus;
  lastUpdatedAgeSeconds: number;
}

type TileStatus = "healthy" | "standby" | "warning" | "offline";

function badgeClasses(state: TileStatus): string {
  switch (state) {
    case "healthy":
      return "border-teal-500/40 bg-teal-500/15 text-teal-300";
    case "standby":
      return "border-cyan-500/35 bg-cyan-500/10 text-cyan-300";
    case "warning":
      return "border-amber-500/40 bg-amber-500/15 text-amber-300";
    case "offline":
      return "border-rose-500/40 bg-rose-500/15 text-rose-300";
  }
}

export function SystemHealthPanel({
  health,
  connectionStatus,
  lastUpdatedAgeSeconds,
}: SystemHealthPanelProps) {
  const backendTileState: TileStatus =
    connectionStatus !== "connected"
      ? "offline"
      : health.status === "ok"
        ? "healthy"
        : "warning";

  const cameraTileState: TileStatus =
    health.camera_status === "connected"
      ? "healthy"
      : health.camera_status === "standby"
        ? "standby"
        : "warning";

  const yoloTileState: TileStatus =
    health.mode === "camera" && health.camera_status === "connected"
      ? "healthy"
      : "standby";

  const hardwareTileState: TileStatus =
    health.hardware_status === "connected"
      ? "healthy"
      : health.hardware_status === "mock"
        ? "standby"
        : "warning";

  const subsystems = [
    {
      name: "Camera Feed",
      icon: Camera,
      value: health.camera_status.toUpperCase(),
      detail:
        health.mode === "simulation"
          ? "Mock simulation active"
          : "Video input status",
      state: cameraTileState,
    },
    {
      name: "YOLO Detector",
      icon: ScanEye,
      value:
        health.mode === "camera" && health.camera_status === "connected"
          ? "ACTIVE"
          : "STANDBY",
      detail: "Pretrained CV pipeline (Phase 5)",
      state: yoloTileState,
    },
    {
      name: "Backend API",
      icon: Server,
      value:
        connectionStatus === "connected"
          ? `${health.status.toUpperCase()} v${health.version}`
          : connectionStatus.toUpperCase(),
      detail: `Sync age: ${lastUpdatedAgeSeconds}s`,
      state: backendTileState,
    },
    {
      name: "Database",
      icon: Database,
      value: "STANDBY",
      detail: "SQLite analytics store (Phase 3)",
      state: "standby" as TileStatus,
    },
    {
      name: "Hardware Link",
      icon: Cpu,
      value: health.hardware_status.toUpperCase(),
      detail: "ESP32 / Arduino bridge (Phase 6)",
      state: hardwareTileState,
    },
  ];

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Server className="h-4 w-4 text-cyan-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            System Health &amp; Subsystems
          </h2>
        </div>

        <span className="text-[11px] text-slate-400">
          Environment:{" "}
          <span className="font-semibold text-slate-200">
            {health.environment}
          </span>
        </span>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {subsystems.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.name}
              className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300">
                  <Icon className="h-3.5 w-3.5 text-cyan-400" />
                  {item.name}
                </span>
              </div>
              <div className="mt-2">
                <span
                  className={`inline-block rounded border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${badgeClasses(item.state)}`}
                >
                  {item.value}
                </span>
              </div>
              <p className="mt-2 text-[11px] text-slate-500">{item.detail}</p>
            </div>
          );
        })}
      </div>

      {health.warnings.length > 0 && (
        <div className="mt-4 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
          <p className="flex items-center gap-1.5 font-semibold text-amber-100">
            <AlertTriangle className="h-4 w-4 text-amber-400" />
            Active Warnings
          </p>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-5">
            {health.warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4 flex items-center gap-2 rounded-xl border border-teal-500/25 bg-teal-500/5 px-3.5 py-2.5 text-xs text-slate-300">
        <ShieldCheck className="h-4 w-4 shrink-0 text-teal-400" />
        <span>{health.safety_notice}</span>
      </div>
    </section>
  );
}

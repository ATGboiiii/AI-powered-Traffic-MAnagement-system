import { Activity, Clock3, Siren, TrendingUp } from "lucide-react";
import type { DashboardSnapshot, TrafficHistoryPoint } from "../types/traffic";
import { computeTotalVehicles } from "../utils/analytics";

interface AnalyticsPanelProps {
  snapshot: DashboardSnapshot;
  history: TrafficHistoryPoint[];
  vehiclesServedCount: number;
  emergencyEventCount: number;
}

export function AnalyticsPanel({
  snapshot,
  history,
  vehiclesServedCount,
  emergencyEventCount,
}: AnalyticsPanelProps) {
  const avgWait = snapshot.intersection_avg_wait_seconds;
  const maxWait = snapshot.intersection_max_wait_seconds;
  const currentTotal = computeTotalVehicles(snapshot);
  const isSimulated =
    snapshot.is_simulated || snapshot.system_health.mode === "simulation";

  // Build SVG polyline coordinates for total vehicles history
  const width = 460;
  const height = 140;
  const padX = 12;
  const padY = 16;

  const points = history.length > 0 ? history : [];
  const maxVehicles = Math.max(
    10,
    ...points.map((p) => p.totalVehicles),
    currentTotal
  );

  const coords = points.map((pt, idx) => {
    const x =
      points.length <= 1
        ? width / 2
        : padX + (idx / (points.length - 1)) * (width - padX * 2);
    const y =
      height -
      padY -
      (pt.totalVehicles / maxVehicles) * (height - padY * 2);
    return { x, y, pt };
  });

  const polylinePoints = coords.map((c) => `${c.x},${c.y}`).join(" ");
  const areaPath =
    coords.length > 1
      ? `M ${coords[0].x},${height - padY} L ${coords
          .map((c) => `${c.x},${c.y}`)
          .join(" L ")} L ${coords[coords.length - 1].x},${height - padY} Z`
      : "";

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-teal-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            Session Traffic Analytics
          </h2>
        </div>

        <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
          {isSimulated ? "Simulated Session" : "Live Session"}
        </span>
      </div>

      {/* KPI Tiles */}
      <div className="mb-4 grid grid-cols-3 gap-3">
        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Clock3 className="h-3.5 w-3.5 text-cyan-400" />
            Avg / Max Wait
          </div>
          <p className="mt-1 text-xl font-bold text-white tabular-nums">
            {avgWait.toFixed(1)}s{" "}
            <span className="text-xs font-medium text-slate-400">
              / {maxWait.toFixed(1)}s
            </span>
          </p>
          <p className="mt-0.5 text-[10px] text-slate-500">
            Queued wait across 4 roads
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Activity className="h-3.5 w-3.5 text-teal-400" />
            Vehicles Served
          </div>
          <p className="mt-1 text-xl font-bold text-teal-300 tabular-nums">
            {vehiclesServedCount}
          </p>
          <p className="mt-0.5 text-[10px] text-slate-500">
            Session green throughput
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Siren className="h-3.5 w-3.5 text-rose-400" />
            Emergency Events
          </div>
          <p className="mt-1 text-xl font-bold text-rose-300 tabular-nums">
            {emergencyEventCount}
          </p>
          <p className="mt-0.5 text-[10px] text-slate-500">
            Triggered this session
          </p>
        </div>
      </div>

      {/* Traffic History Chart */}
      <div className="rounded-xl border border-slate-800 bg-[#080e1a] p-3.5">
        <div className="mb-2 flex items-center justify-between text-xs">
          <span className="font-medium text-slate-300">
            Total Intersection Load History
          </span>
          <span className="text-[11px] text-slate-400 tabular-nums">
            Current: {currentTotal} vehicles • Samples: {points.length}/40
          </span>
        </div>

        {coords.length < 2 ? (
          <div className="flex h-[140px] items-center justify-center text-xs text-slate-500">
            Start simulation to accumulate live tick history...
          </div>
        ) : (
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="h-[140px] w-full overflow-visible"
            role="img"
            aria-label="Traffic volume history chart"
          >
            <defs>
              <linearGradient id="trafficArea" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#14b8a6" stopOpacity="0.35" />
                <stop offset="100%" stopColor="#14b8a6" stopOpacity="0.02" />
              </linearGradient>
            </defs>

            {/* Horizontal guides */}
            {[0.25, 0.5, 0.75].map((ratio) => {
              const y = padY + ratio * (height - padY * 2);
              return (
                <line
                  key={ratio}
                  x1={padX}
                  y1={y}
                  x2={width - padX}
                  y2={y}
                  stroke="#1e293b"
                  strokeDasharray="4 4"
                />
              );
            })}

            {areaPath && <path d={areaPath} fill="url(#trafficArea)" />}

            <polyline
              fill="none"
              stroke="#2dd4bf"
              strokeWidth="2.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              points={polylinePoints}
            />

            {coords.length > 0 && (
              <circle
                cx={coords[coords.length - 1].x}
                cy={coords[coords.length - 1].y}
                r="4"
                fill="#22d3ee"
                stroke="#080e1a"
                strokeWidth="1.5"
              />
            )}
          </svg>
        )}
      </div>
    </section>
  );
}

import { Bike, Bus, Car, Siren, Truck } from "lucide-react";
import {
  ROAD_IDS,
  type DashboardSnapshot,
  type DensityCategory,
  type LampColor,
  type RoadId,
} from "../types/traffic";
import { formatRoadName } from "../utils/analytics";

interface RoadMonitoringGridProps {
  snapshot: DashboardSnapshot;
}

const LAMP_BADGE_MAP: Record<LampColor, string> = {
  green: "border-teal-400/40 bg-teal-500/15 text-teal-300",
  yellow: "border-amber-400/40 bg-amber-500/15 text-amber-300",
  red: "border-rose-400/40 bg-rose-500/15 text-rose-300",
};

const DENSITY_BADGE_MAP: Record<DensityCategory, string> = {
  LOW: "border-cyan-500/35 bg-cyan-500/10 text-cyan-300",
  MEDIUM: "border-teal-500/40 bg-teal-500/15 text-teal-300",
  HIGH: "border-amber-500/45 bg-amber-500/15 text-amber-300",
  "VERY HIGH": "border-rose-500/45 bg-rose-500/15 text-rose-300",
};

function getDensityBarColor(density: number): string {
  if (density >= 0.75) return "bg-rose-500";
  if (density >= 0.5) return "bg-amber-400";
  if (density >= 0.25) return "bg-teal-400";
  return "bg-cyan-400";
}

export function RoadMonitoringGrid({ snapshot }: RoadMonitoringGridProps) {
  const isSimulated = snapshot.is_simulated || snapshot.system_health.mode === "simulation";

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            Road Approach Monitoring
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Live vehicle classification, queue depth, wait times, and lane
            occupancy
          </p>
        </div>
        {isSimulated && (
          <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
            Simulated Data
          </span>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {ROAD_IDS.map((roadId: RoadId) => {
          const road = snapshot.roads[roadId];
          const lamp = snapshot.signal_phase.road_states[roadId];
          const densityPct = Math.round(road.density_score * 100);

          return (
            <article
              key={roadId}
              className={`rounded-xl border p-4 transition ${
                road.emergency_detected
                  ? "border-rose-500/60 bg-rose-950/20"
                  : lamp === "green"
                    ? "border-teal-500/45 bg-[#101c31]"
                    : "border-slate-800 bg-[#0a111f]"
              }`}
            >
              {/* Card Header */}
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-white">
                    {formatRoadName(roadId)} Road
                  </h3>
                  {road.emergency_detected && (
                    <span className="inline-flex items-center gap-1 rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-rose-300">
                      <Siren className="h-3 w-3 animate-pulse" />
                      EMS
                    </span>
                  )}
                </div>

                <span
                  className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${LAMP_BADGE_MAP[lamp]}`}
                >
                  {lamp}
                </span>
              </div>

              {/* Total Vehicles */}
              <div className="mt-3 flex items-baseline justify-between border-b border-slate-800/80 pb-3">
                <span className="text-xs text-slate-400">Vehicle Count</span>
                <span className="text-2xl font-bold text-white tabular-nums">
                  {road.vehicle_counts.total}
                </span>
              </div>

              {/* Vehicle Class Breakdown */}
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                <div className="flex items-center justify-between rounded-lg bg-slate-900/70 px-2.5 py-1.5">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Car className="h-3.5 w-3.5 text-teal-400" />
                    Cars
                  </span>
                  <span className="font-semibold text-slate-100 tabular-nums">
                    {road.vehicle_counts.cars}
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-lg bg-slate-900/70 px-2.5 py-1.5">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Bike className="h-3.5 w-3.5 text-sky-400" />
                    Moto
                  </span>
                  <span className="font-semibold text-slate-100 tabular-nums">
                    {road.vehicle_counts.motorcycles}
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-lg bg-slate-900/70 px-2.5 py-1.5">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Bus className="h-3.5 w-3.5 text-amber-400" />
                    Buses
                  </span>
                  <span className="font-semibold text-slate-100 tabular-nums">
                    {road.vehicle_counts.buses}
                  </span>
                </div>

                <div className="flex items-center justify-between rounded-lg bg-slate-900/70 px-2.5 py-1.5">
                  <span className="inline-flex items-center gap-1.5 text-slate-400">
                    <Truck className="h-3.5 w-3.5 text-indigo-400" />
                    Trucks
                  </span>
                  <span className="font-semibold text-slate-100 tabular-nums">
                    {road.vehicle_counts.trucks}
                  </span>
                </div>
              </div>

              {/* Queue, Throughput, Wait & Density */}
              <div className="mt-3 space-y-2 border-t border-slate-800/80 pt-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Queue Length</span>
                  <span className="font-medium text-slate-200 tabular-nums">
                    {road.queue_length} veh ({road.estimated_queue_meters} m)
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Arriving / Served</span>
                  <span className="font-medium text-slate-200 tabular-nums">
                    +{road.vehicles_arriving} / -{road.vehicles_served} (Total:{" "}
                    {road.total_served})
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Avg / Max Wait</span>
                  <span className="font-medium text-slate-200 tabular-nums">
                    {road.avg_wait_seconds.toFixed(1)}s /{" "}
                    {road.max_wait_seconds.toFixed(1)}s
                  </span>
                </div>

                <div>
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-slate-400">Density</span>
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${DENSITY_BADGE_MAP[road.normalized?.density_category ?? "LOW"]}`}
                    >
                      {road.normalized?.density_category ?? "LOW"} ({densityPct}%)
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${getDensityBarColor(road.density_score)}`}
                      style={{ width: `${Math.min(100, densityPct)}%` }}
                    />
                  </div>
                </div>

                {/* Normalized Q / W / D Scores & Quality */}
                <div className="grid grid-cols-3 gap-1.5 rounded-lg border border-slate-800/80 bg-slate-900/60 p-2 text-center text-[10px]">
                  <div>
                    <span className="block text-slate-500">Q (Queue)</span>
                    <span className="font-bold text-teal-300 tabular-nums">
                      {(road.normalized?.queue_score_q ?? 0).toFixed(2)}
                    </span>
                  </div>
                  <div>
                    <span className="block text-slate-500">W (Wait)</span>
                    <span className="font-bold text-cyan-300 tabular-nums">
                      {(road.normalized?.waiting_score_w ?? 0).toFixed(2)}
                    </span>
                  </div>
                  <div>
                    <span className="block text-slate-500">D (Demand)</span>
                    <span className="font-bold text-sky-300 tabular-nums">
                      {(road.normalized?.demand_score_d ?? 0).toFixed(2)}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>
                    Roll Avg ({road.rolling_summary?.sample_count ?? 0}):{" "}
                    <span className="text-slate-300 tabular-nums">
                      {(road.rolling_summary?.rolling_avg_vehicles ?? 0).toFixed(1)}
                    </span>{" "}
                    veh
                  </span>
                  <span className="uppercase text-teal-400">
                    {road.data_quality?.quality_status ?? "fresh"}
                  </span>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

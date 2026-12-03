import { useEffect, useState } from "react";
import { ShieldAlert, SlidersHorizontal } from "lucide-react";
import {
  ROAD_IDS,
  type DashboardSnapshot,
  type RoadId,
  type SimulationPresetId,
  type SimulationPresetInfo,
} from "../types/traffic";
import { formatRoadName } from "../utils/analytics";

interface SimulationControlPanelProps {
  snapshot: DashboardSnapshot;
  presets: SimulationPresetInfo[];
  isActionPending: boolean;
  onApplyPreset: (presetId: SimulationPresetId) => void;
  onUpdateArrivalRates: (rates: Partial<Record<RoadId, number>>) => void;
}

const FALLBACK_PRESET_LABELS: Array<{ id: SimulationPresetId; label: string }> = [
  { id: "balanced", label: "Balanced Traffic" },
  { id: "heavy_north", label: "Heavy North Traffic" },
  { id: "heavy_east", label: "Heavy East Traffic" },
  { id: "heavy_south", label: "Heavy South Traffic" },
  { id: "heavy_west", label: "Heavy West Traffic" },
  { id: "sudden_congestion", label: "Sudden Congestion" },
  { id: "low_traffic", label: "Low Traffic" },
];

export function SimulationControlPanel({
  snapshot,
  presets,
  isActionPending,
  onApplyPreset,
  onUpdateArrivalRates,
}: SimulationControlPanelProps) {
  const [draftRates, setDraftRates] = useState<Record<RoadId, number>>({
    north: snapshot.roads.north.arrival_rate,
    east: snapshot.roads.east.arrival_rate,
    south: snapshot.roads.south.arrival_rate,
    west: snapshot.roads.west.arrival_rate,
  });

  useEffect(() => {
    setDraftRates({
      north: snapshot.roads.north.arrival_rate,
      east: snapshot.roads.east.arrival_rate,
      south: snapshot.roads.south.arrival_rate,
      west: snapshot.roads.west.arrival_rate,
    });
  }, [
    snapshot.active_preset,
    snapshot.roads.north.arrival_rate,
    snapshot.roads.east.arrival_rate,
    snapshot.roads.south.arrival_rate,
    snapshot.roads.west.arrival_rate,
  ]);

  const presetItems =
    presets.length > 0
      ? presets.map((p) => ({ id: p.preset_id, label: p.label }))
      : FALLBACK_PRESET_LABELS;

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-cyan-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            Traffic Simulation Scenarios &amp; Arrival Rates
          </h2>
        </div>

        <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
          Simulated Environment
        </span>
      </div>

      {/* 7 Demonstration Presets */}
      <div>
        <p className="mb-2 text-xs font-medium text-slate-400">
          Demonstration Presets
        </p>
        <div className="flex flex-wrap gap-2">
          {presetItems.map((preset) => {
            const isActive = snapshot.active_preset === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => onApplyPreset(preset.id)}
                disabled={isActionPending}
                className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                  isActive
                    ? "border-teal-400 bg-teal-500/20 text-teal-200 shadow-[0_0_12px_rgba(20,184,166,0.18)]"
                    : "border-slate-800 bg-[#0a111f] text-slate-300 hover:border-slate-700 hover:text-white"
                }`}
              >
                {preset.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Configurable Per-Road Arrival Rates */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {ROAD_IDS.map((road) => (
          <div
            key={road}
            className="rounded-xl border border-slate-800 bg-[#0a111f] p-3"
          >
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-200">
                {formatRoadName(road)} Arrival Rate
              </span>
              <span className="font-bold text-cyan-300 tabular-nums">
                {draftRates[road].toFixed(2)} veh/s
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={2.0}
              step={0.05}
              value={draftRates[road]}
              onChange={(e) =>
                setDraftRates((prev) => ({
                  ...prev,
                  [road]: Number(e.target.value),
                }))
              }
              className="w-full cursor-pointer accent-teal-400"
              aria-label={`${road} vehicle arrival rate`}
            />
          </div>
        ))}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <ShieldAlert className="h-3.5 w-3.5 text-teal-400" />
          All counts and wait times above are simulated. The simulator never
          operates physical lights directly.
        </p>

        <button
          type="button"
          onClick={() => onUpdateArrivalRates(draftRates)}
          disabled={isActionPending}
          className="rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-1.5 text-xs font-semibold text-cyan-200 transition hover:bg-cyan-500/25 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Apply Custom Rates
        </button>
      </div>
    </section>
  );
}

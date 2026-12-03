import { ShieldAlert, Siren } from "lucide-react";
import type {
  DashboardSnapshot,
  LampColor,
  RoadId,
  VehicleCounts,
} from "../types/traffic";
import { formatRoadName } from "../utils/analytics";

interface IntersectionVisualizerProps {
  snapshot: DashboardSnapshot;
  isStale: boolean;
}

interface VehicleSprite {
  kind: "ambulance" | "bus" | "truck" | "car" | "motorcycle";
  color: string;
  length: number;
  width: number;
}

function buildVehicleSprites(counts: VehicleCounts): VehicleSprite[] {
  const sprites: VehicleSprite[] = [];
  for (let i = 0; i < counts.ambulances; i += 1) {
    sprites.push({
      kind: "ambulance",
      color: "#f43f5e",
      length: 22,
      width: 12,
    });
  }
  for (let i = 0; i < counts.buses; i += 1) {
    sprites.push({ kind: "bus", color: "#f59e0b", length: 24, width: 12 });
  }
  for (let i = 0; i < counts.trucks; i += 1) {
    sprites.push({ kind: "truck", color: "#818cf8", length: 22, width: 12 });
  }
  for (let i = 0; i < counts.cars; i += 1) {
    sprites.push({ kind: "car", color: "#2dd4bf", length: 16, width: 10 });
  }
  for (let i = 0; i < counts.motorcycles; i += 1) {
    sprites.push({
      kind: "motorcycle",
      color: "#38bdf8",
      length: 10,
      width: 6,
    });
  }
  return sprites.slice(0, 7);
}

function getHeatColor(density: number): string {
  if (density >= 0.75) return "rgba(244, 63, 94, 0.28)";
  if (density >= 0.5) return "rgba(245, 158, 11, 0.24)";
  if (density >= 0.25) return "rgba(20, 184, 166, 0.20)";
  return "rgba(56, 189, 248, 0.12)";
}

function TrafficSignalHead({
  x,
  y,
  lamp,
  label,
}: {
  x: number;
  y: number;
  lamp: LampColor;
  label: string;
}) {
  return (
    <g transform={`translate(${x}, ${y})`}>
      <rect
        x={-14}
        y={-34}
        width={28}
        height={68}
        rx={7}
        fill="#0b1220"
        stroke="#334155"
        strokeWidth={1.5}
      />
      <circle
        cx={0}
        cy={-20}
        r={6.5}
        fill={lamp === "red" ? "#fb7185" : "#3f1d28"}
        stroke={lamp === "red" ? "#fda4af" : "none"}
        strokeWidth={1}
      />
      <circle
        cx={0}
        cy={0}
        r={6.5}
        fill={lamp === "yellow" ? "#fbbf24" : "#3b2f13"}
        stroke={lamp === "yellow" ? "#fde68a" : "none"}
        strokeWidth={1}
      />
      <circle
        cx={0}
        cy={20}
        r={6.5}
        fill={lamp === "green" ? "#2dd4bf" : "#11322e"}
        stroke={lamp === "green" ? "#99f6e4" : "none"}
        strokeWidth={1}
      />
      <text
        x={0}
        y={46}
        textAnchor="middle"
        fill="#94a3b8"
        fontSize={9}
        fontWeight={700}
      >
        {label}
      </text>
    </g>
  );
}

export function IntersectionVisualizer({
  snapshot,
  isStale,
}: IntersectionVisualizerProps) {
  const { signal_phase: phase, roads, emergency, system_health: health } =
    snapshot;

  const progressRatio = Math.max(
    0,
    Math.min(1, phase.remaining_seconds / Math.max(1, phase.duration_seconds))
  );
  const ringRadius = 42;
  const ringCircumference = 2 * Math.PI * ringRadius;
  const ringOffset = ringCircumference * (1 - progressRatio);

  const ringStroke =
    phase.state === "green"
      ? "#2dd4bf"
      : phase.state === "yellow"
        ? "#fbbf24"
        : "#fb7185";

  const activeGreenLabel =
    phase.active_green_roads.length > 0
      ? phase.active_green_roads.map(formatRoadName).join(" & ")
      : phase.state === "yellow"
        ? "Yellow Clearance"
        : "All-Red Clearance";

  const renderVehiclesForApproach = (road: RoadId) => {
    const sprites = buildVehicleSprites(roads[road].vehicle_counts);
    return sprites.map((sprite, idx) => {
      const offset = 28 + idx * 24;
      if (road === "north") {
        // Incoming downward on left-hand incoming lane (x=212)
        const y = 164 - offset;
        return (
          <g
            key={`n-${idx}`}
            transform={`translate(${212 - sprite.width / 2}, ${y - sprite.length / 2})`}
          >
            <rect
              width={sprite.width}
              height={sprite.length}
              rx={3}
              fill={sprite.color}
              stroke="#0f172a"
              strokeWidth={1}
            />
            {sprite.kind === "ambulance" && (
              <circle
                cx={sprite.width / 2}
                cy={sprite.length / 2}
                r={3}
                fill="#ffffff"
              />
            )}
          </g>
        );
      }
      if (road === "south") {
        // Incoming upward on right-hand incoming lane (x=268)
        const y = 316 + offset;
        return (
          <g
            key={`s-${idx}`}
            transform={`translate(${268 - sprite.width / 2}, ${y - sprite.length / 2})`}
          >
            <rect
              width={sprite.width}
              height={sprite.length}
              rx={3}
              fill={sprite.color}
              stroke="#0f172a"
              strokeWidth={1}
            />
            {sprite.kind === "ambulance" && (
              <circle
                cx={sprite.width / 2}
                cy={sprite.length / 2}
                r={3}
                fill="#ffffff"
              />
            )}
          </g>
        );
      }
      if (road === "west") {
        // Incoming rightward on lower incoming lane (y=268)
        const x = 164 - offset;
        return (
          <g
            key={`w-${idx}`}
            transform={`translate(${x - sprite.length / 2}, ${268 - sprite.width / 2})`}
          >
            <rect
              width={sprite.length}
              height={sprite.width}
              rx={3}
              fill={sprite.color}
              stroke="#0f172a"
              strokeWidth={1}
            />
            {sprite.kind === "ambulance" && (
              <circle
                cx={sprite.length / 2}
                cy={sprite.width / 2}
                r={3}
                fill="#ffffff"
              />
            )}
          </g>
        );
      }
      // east: Incoming leftward on upper incoming lane (y=212)
      const x = 316 + offset;
      return (
        <g
          key={`e-${idx}`}
          transform={`translate(${x - sprite.length / 2}, ${212 - sprite.width / 2})`}
        >
          <rect
            width={sprite.length}
            height={sprite.width}
            rx={3}
            fill={sprite.color}
            stroke="#0f172a"
            strokeWidth={1}
          />
          {sprite.kind === "ambulance" && (
            <circle
              cx={sprite.length / 2}
              cy={sprite.width / 2}
              r={3}
              fill="#ffffff"
            />
          )}
        </g>
      );
    });
  };

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
              Four-Way Intersection Live Twin
            </h2>
            {health.mode === "simulation" && (
              <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
                Simulated Telemetry
              </span>
            )}
            {isStale && (
              <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                Stale
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Active Green:{" "}
            <span className="font-semibold text-teal-300">
              {activeGreenLabel}
            </span>{" "}
            • Cycle{" "}
            <span className="tabular-nums text-slate-200">
              #{phase.cycle_number}
            </span>{" "}
            • Tick{" "}
            <span className="tabular-nums text-slate-200">
              {snapshot.tick}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-teal-400" /> Car
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-sky-400" /> Moto
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" /> Bus
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-indigo-400" /> Truck
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" /> Ambulance
          </span>
        </div>
      </div>

      {emergency.active && emergency.road_id && (
        <div className="mb-4 flex items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          <div className="flex items-center gap-2 font-semibold">
            <Siren className="h-4 w-4 animate-pulse text-rose-400" />
            Emergency Override Active — Priority Approach:{" "}
            <span className="uppercase text-white">{emergency.road_id}</span>
          </div>
          <span className="text-[11px] text-rose-300">
            Safe transition enforced
          </span>
        </div>
      )}

      <div className="relative mx-auto w-full max-w-[500px]">
        <svg
          viewBox="0 0 480 480"
          className="h-auto w-full rounded-xl border border-slate-800 bg-[#080e1a]"
          role="img"
          aria-label="Four-way smart traffic intersection visualization"
        >
          {/* Subtle coordinate grid */}
          <defs>
            <pattern
              id="grid"
              width="24"
              height="24"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 24 0 L 0 0 0 24"
                fill="none"
                stroke="#1e293b"
                strokeOpacity="0.35"
                strokeWidth="0.7"
              />
            </pattern>
          </defs>
          <rect width="480" height="480" fill="url(#grid)" />

          {/* Road Asphalt Surfaces */}
          <rect x="180" y="0" width="120" height="480" fill="#131d31" />
          <rect x="0" y="180" width="480" height="120" fill="#131d31" />
          <rect x="180" y="180" width="120" height="120" fill="#18243c" />

          {/* Approach Congestion Glow Heat Overlays */}
          <rect
            x="184"
            y="8"
            width="54"
            height="168"
            rx="4"
            fill={getHeatColor(roads.north.density_score)}
          />
          <rect
            x="242"
            y="304"
            width="54"
            height="168"
            rx="4"
            fill={getHeatColor(roads.south.density_score)}
          />
          <rect
            x="8"
            y="242"
            width="168"
            height="54"
            rx="4"
            fill={getHeatColor(roads.west.density_score)}
          />
          <rect
            x="304"
            y="184"
            width="168"
            height="54"
            rx="4"
            fill={getHeatColor(roads.east.density_score)}
          />

          {/* Road Center Yellow/Cyan Dividers */}
          <line
            x1="240"
            y1="0"
            x2="240"
            y2="176"
            stroke="#334155"
            strokeWidth="2"
            strokeDasharray="8 6"
          />
          <line
            x1="240"
            y1="304"
            x2="240"
            y2="480"
            stroke="#334155"
            strokeWidth="2"
            strokeDasharray="8 6"
          />
          <line
            x1="0"
            y1="240"
            x2="176"
            y2="240"
            stroke="#334155"
            strokeWidth="2"
            strokeDasharray="8 6"
          />
          <line
            x1="304"
            y1="240"
            x2="480"
            y2="240"
            stroke="#334155"
            strokeWidth="2"
            strokeDasharray="8 6"
          />

          {/* Active Green Lane Highlights */}
          {phase.road_states.north === "green" && (
            <line
              x1="212"
              y1="20"
              x2="212"
              y2="174"
              stroke="#2dd4bf"
              strokeOpacity="0.45"
              strokeWidth="4"
            />
          )}
          {phase.road_states.south === "green" && (
            <line
              x1="268"
              y1="306"
              x2="268"
              y2="460"
              stroke="#2dd4bf"
              strokeOpacity="0.45"
              strokeWidth="4"
            />
          )}
          {phase.road_states.east === "green" && (
            <line
              x1="306"
              y1="212"
              x2="460"
              y2="212"
              stroke="#2dd4bf"
              strokeOpacity="0.45"
              strokeWidth="4"
            />
          )}
          {phase.road_states.west === "green" && (
            <line
              x1="20"
              y1="268"
              x2="174"
              y2="268"
              stroke="#2dd4bf"
              strokeOpacity="0.45"
              strokeWidth="4"
            />
          )}

          {/* Stop Lines */}
          <line
            x1="184"
            y1="176"
            x2="238"
            y2="176"
            stroke="#cbd5e1"
            strokeWidth="3"
          />
          <line
            x1="242"
            y1="304"
            x2="296"
            y2="304"
            stroke="#cbd5e1"
            strokeWidth="3"
          />
          <line
            x1="176"
            y1="242"
            x2="176"
            y2="296"
            stroke="#cbd5e1"
            strokeWidth="3"
          />
          <line
            x1="304"
            y1="184"
            x2="304"
            y2="238"
            stroke="#cbd5e1"
            strokeWidth="3"
          />

          {/* Vehicles */}
          {renderVehiclesForApproach("north")}
          {renderVehiclesForApproach("south")}
          {renderVehiclesForApproach("east")}
          {renderVehiclesForApproach("west")}

          {/* 4 Traffic Signal Heads */}
          <TrafficSignalHead
            x={148}
            y={132}
            lamp={phase.road_states.north}
            label="N"
          />
          <TrafficSignalHead
            x={332}
            y={132}
            lamp={phase.road_states.east}
            label="E"
          />
          <TrafficSignalHead
            x={332}
            y={348}
            lamp={phase.road_states.south}
            label="S"
          />
          <TrafficSignalHead
            x={148}
            y={348}
            lamp={phase.road_states.west}
            label="W"
          />

          {/* Compass & Count Badges */}
          <text
            x="240"
            y="22"
            textAnchor="middle"
            fill="#e2e8f0"
            fontSize="11"
            fontWeight="700"
            letterSpacing="1.5"
          >
            NORTH ({roads.north.vehicle_counts.total})
          </text>
          <text
            x="240"
            y="468"
            textAnchor="middle"
            fill="#e2e8f0"
            fontSize="11"
            fontWeight="700"
            letterSpacing="1.5"
          >
            SOUTH ({roads.south.vehicle_counts.total})
          </text>
          <text
            x="16"
            y="224"
            textAnchor="start"
            fill="#e2e8f0"
            fontSize="11"
            fontWeight="700"
            letterSpacing="1"
          >
            WEST ({roads.west.vehicle_counts.total})
          </text>
          <text
            x="464"
            y="264"
            textAnchor="end"
            fill="#e2e8f0"
            fontSize="11"
            fontWeight="700"
            letterSpacing="1"
          >
            EAST ({roads.east.vehicle_counts.total})
          </text>

          {/* Center Phase Countdown Ring */}
          <g transform="translate(240, 240)">
            <circle
              r={ringRadius}
              fill="#0b1220"
              stroke="#1e293b"
              strokeWidth="6"
            />
            <circle
              r={ringRadius}
              fill="none"
              stroke={ringStroke}
              strokeWidth="6"
              strokeDasharray={ringCircumference}
              strokeDashoffset={ringOffset}
              strokeLinecap="round"
              transform="rotate(-90)"
            />
            <text
              x="0"
              y="-6"
              textAnchor="middle"
              fill="#f8fafc"
              fontSize="22"
              fontWeight="700"
              className="tabular-nums"
            >
              {phase.remaining_seconds}s
            </text>
            <text
              x="0"
              y="12"
              textAnchor="middle"
              fill={ringStroke}
              fontSize="9"
              fontWeight="700"
              letterSpacing="1"
            >
              {phase.state.toUpperCase()}
            </text>
            <text
              x="0"
              y="24"
              textAnchor="middle"
              fill="#94a3b8"
              fontSize="8"
            >
              {phase.phase_id}
            </text>
          </g>
        </svg>
      </div>

      <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <ShieldAlert className="h-3.5 w-3.5 text-teal-400" />
          Safe FSM Sequence: Green → Yellow → All-Red → Next Green
        </span>
        <span className="tabular-nums">
          Phase Duration: {phase.duration_seconds}s
        </span>
      </div>
    </section>
  );
}

import { Scale, Sparkles } from "lucide-react";
import type { DashboardSnapshot } from "../types/traffic";
import {
  computeExplainabilityBreakdown,
  formatRoadName,
} from "../utils/analytics";

interface ExplainableAIPanelProps {
  snapshot: DashboardSnapshot;
}

export function ExplainableAIPanel({ snapshot }: ExplainableAIPanelProps) {
  const { decision_explanation: exp } = snapshot;
  const breakdown = computeExplainabilityBreakdown(snapshot);

  const selectedLabel =
    exp.selected_roads.length > 0
      ? exp.selected_roads.map(formatRoadName).join(" & ")
      : `${formatRoadName(breakdown.focusRoad)} (Clearance)`;

  const fc = exp.factor_contributions;
  const contributions = [
    {
      label: "Queue Length (Q)",
      pct: fc?.queue ?? breakdown.queuePct,
      barColor: "bg-teal-400",
    },
    {
      label: "Waiting Time (W)",
      pct: fc?.waiting_time ?? breakdown.waitPct,
      barColor: "bg-cyan-400",
    },
    {
      label: "Current Demand (D)",
      pct: fc?.demand ?? breakdown.demandPct,
      barColor: "bg-sky-400",
    },
    {
      label: "ML Forecast",
      pct: fc?.forecast ?? breakdown.forecastPct,
      barColor: "bg-indigo-400",
    },
  ];

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-teal-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            Explainable AI Decision Log
          </h2>
        </div>

        <div className="flex items-center gap-2">
          {exp.fairness_applied && (
            <span className="inline-flex items-center gap-1 rounded border border-teal-500/40 bg-teal-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-teal-300">
              <Scale className="h-3 w-3" />
              Fairness Rule
            </span>
          )}
          {exp.emergency_override && (
            <span className="rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-rose-300">
              Emergency Override
            </span>
          )}
        </div>
      </div>

      {/* Why Selected Banner */}
      <div className="rounded-xl border border-teal-500/25 bg-[#0a1424] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-teal-400">
            Selected Focus: {selectedLabel}
          </span>
          <span className="text-[11px] text-slate-400 tabular-nums">
            Allocated Green: {exp.allocated_green_seconds}s
          </span>
        </div>
        <p className="mt-1.5 text-sm font-medium text-slate-100">
          {exp.summary}
        </p>
      </div>

      {/* Factor Contributions */}
      <div className="mt-4">
        <p className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Decision Weight Contributions ({formatRoadName(breakdown.focusRoad)}{" "}
          Approach)
        </p>
        <div className="space-y-2.5">
          {contributions.map((item) => (
            <div key={item.label}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-slate-300">{item.label}</span>
                <span className="font-semibold text-slate-100 tabular-nums">
                  {item.pct}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${item.barColor}`}
                  style={{ width: `${item.pct}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Supporting Reasoning Bullets */}
      <div className="mt-4 border-t border-slate-800/80 pt-3.5">
        <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Telemetry Rationale
        </p>
        <ul className="space-y-1.5 text-xs text-slate-300">
          {exp.reasons.map((reason, index) => (
            <li key={index} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-400" />
              <span>{reason}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

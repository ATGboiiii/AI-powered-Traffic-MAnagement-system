import { BrainCircuit, Compass, Gauge, Timer } from "lucide-react";
import {
  ROAD_IDS,
  type CongestionLevel,
  type DashboardSnapshot,
} from "../types/traffic";
import { computeAIRecommendation, formatRoadName } from "../utils/analytics";

interface AIIntelligencePanelProps {
  snapshot: DashboardSnapshot;
}

const LEVEL_STYLES: Record<CongestionLevel, string> = {
  low: "border-teal-500/35 bg-teal-500/10 text-teal-300",
  moderate: "border-cyan-500/35 bg-cyan-500/10 text-cyan-300",
  high: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  severe: "border-rose-500/40 bg-rose-500/10 text-rose-300",
};

export function AIIntelligencePanel({ snapshot }: AIIntelligencePanelProps) {
  const recommendation = computeAIRecommendation(snapshot);

  const avgConfidence = Math.round(
    (ROAD_IDS.reduce(
      (sum, id) => sum + snapshot.predictions[id].confidence,
      0
    ) /
      ROAD_IDS.length) *
      100
  );

  const firstSource = snapshot.predictions.north.source;

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BrainCircuit className="h-4 w-4 text-cyan-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            AI Intelligence &amp; 30–60s Forecast
          </h2>
        </div>

        <span className="rounded border border-cyan-500/35 bg-cyan-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
          {firstSource === "ml_model"
            ? "Random Forest ML"
            : "Simulated Heuristic"}
        </span>
      </div>

      {/* Top Recommendation Summary Cards */}
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Compass className="h-3.5 w-3.5 text-teal-400" />
            Recommended Next Road
          </div>
          <p className="mt-1 text-lg font-bold text-teal-300">
            {formatRoadName(recommendation.nextRoad)} Road
          </p>
          <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-400">
            {recommendation.rationale}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Timer className="h-3.5 w-3.5 text-cyan-400" />
            Adaptive Green Time
          </div>
          <p className="mt-1 text-lg font-bold text-white tabular-nums">
            {recommendation.recommendedGreenSeconds}s
          </p>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Active phase allocation:{" "}
            <span className="tabular-nums text-slate-200">
              {snapshot.decision_explanation.allocated_green_seconds}s
            </span>
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <Gauge className="h-3.5 w-3.5 text-cyan-400" />
            Prediction Confidence
          </div>
          <p className="mt-1 text-lg font-bold text-cyan-300 tabular-nums">
            {avgConfidence}%
          </p>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Horizon: {snapshot.predictions.north.horizon_seconds}s ahead
          </p>
        </div>
      </div>

      {/* Per-Road Predicted Congestion */}
      <div className="space-y-2.5">
        {ROAD_IDS.map((roadId) => {
          const pred = snapshot.predictions[roadId];
          const scorePct = Math.round(pred.congestion_score * 100);
          const confPct = Math.round(pred.confidence * 100);

          return (
            <div
              key={roadId}
              className="rounded-xl border border-slate-800/80 bg-[#0a111f] px-3.5 py-2.5"
            >
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-slate-200">
                  {formatRoadName(roadId)}
                </span>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-slate-400 tabular-nums">
                    Conf {confPct}%
                  </span>
                  <span
                    className={`rounded border px-2 py-0.5 text-[10px] font-bold uppercase ${LEVEL_STYLES[pred.predicted_level]}`}
                  >
                    {pred.predicted_level} ({scorePct}%)
                  </span>
                </div>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-teal-400 to-cyan-400 transition-all duration-300"
                  style={{ width: `${scorePct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

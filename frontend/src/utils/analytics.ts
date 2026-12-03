import { ROAD_IDS, type DashboardSnapshot, type RoadId } from "../types/traffic";

export interface ExplainabilityBreakdown {
  focusRoad: RoadId;
  queuePct: number;
  waitPct: number;
  demandPct: number;
  forecastPct: number;
}

export interface AIRecommendation {
  nextRoad: RoadId;
  recommendedGreenSeconds: number;
  rationale: string;
}

export function formatRoadName(road: RoadId): string {
  return road.charAt(0).toUpperCase() + road.slice(1);
}

/**
 * Compute an interpretable next-road and adaptive green recommendation from the
 * live snapshot (for dashboard preview while Phase 2 ML/Decision Engine is pending).
 */
export function computeAIRecommendation(
  snapshot: DashboardSnapshot
): AIRecommendation {
  if (snapshot.emergency.active && snapshot.emergency.road_id) {
    const emRoad = snapshot.emergency.road_id;
    return {
      nextRoad: emRoad,
      recommendedGreenSeconds: 20,
      rationale: `Emergency priority requested on ${formatRoadName(emRoad)} road.`,
    };
  }

  let bestRoad: RoadId = "north";
  let bestScore = -1;

  for (const road of ROAD_IDS) {
    const metrics = snapshot.roads[road];
    const pred = snapshot.predictions[road];
    const isCurrentlyGreen =
      snapshot.signal_phase.active_green_roads.includes(road);

    // Favor waiting red approaches with high queue & congestion prediction
    const priorityScore =
      metrics.queue_length * 0.45 +
      metrics.avg_wait_seconds * 0.25 +
      pred.congestion_score * 15 +
      (isCurrentlyGreen ? -4 : 3);

    if (priorityScore > bestScore) {
      bestScore = priorityScore;
      bestRoad = road;
    }
  }

  const targetMetrics = snapshot.roads[bestRoad];
  const targetPred = snapshot.predictions[bestRoad];
  const recommendedGreenSeconds = Math.min(
    45,
    Math.max(
      10,
      Math.round(
        10 +
          targetMetrics.queue_length * 1.4 +
          targetPred.congestion_score * 12
      )
    )
  );

  return {
    nextRoad: bestRoad,
    recommendedGreenSeconds,
    rationale: `${formatRoadName(bestRoad)} shows ${targetMetrics.queue_length} queued vehicles and ${Math.round(targetPred.congestion_score * 100)}% predicted congestion.`,
  };
}

/**
 * Compute normalized factor contribution percentages (queue, wait, demand, forecast)
 * for the active or selected approach in the Explainable AI panel.
 */
export function computeExplainabilityBreakdown(
  snapshot: DashboardSnapshot
): ExplainabilityBreakdown {
  const focusRoad =
    (snapshot.emergency.active && snapshot.emergency.road_id) ||
    snapshot.decision_explanation.selected_roads[0] ||
    snapshot.signal_phase.active_green_roads[0] ||
    "north";

  const metrics = snapshot.roads[focusRoad];
  const pred = snapshot.predictions[focusRoad];

  const queueRaw = Math.max(0.05, metrics.queue_length / 18);
  const waitRaw = Math.max(0.05, metrics.avg_wait_seconds / 45);
  const demandRaw = Math.max(0.05, metrics.density_score);
  const forecastRaw = Math.max(0.05, pred.congestion_score);

  const sum = queueRaw + waitRaw + demandRaw + forecastRaw;
  const queuePct = Math.round((queueRaw / sum) * 100);
  const waitPct = Math.round((waitRaw / sum) * 100);
  const demandPct = Math.round((demandRaw / sum) * 100);
  const forecastPct = Math.max(0, 100 - queuePct - waitPct - demandPct);

  return {
    focusRoad,
    queuePct,
    waitPct,
    demandPct,
    forecastPct,
  };
}

export function computeAverageWait(snapshot: DashboardSnapshot): number {
  const total = ROAD_IDS.reduce(
    (acc, id) => acc + snapshot.roads[id].avg_wait_seconds,
    0
  );
  return Number((total / ROAD_IDS.length).toFixed(1));
}

export function computeTotalVehicles(snapshot: DashboardSnapshot): number {
  return ROAD_IDS.reduce(
    (acc, id) => acc + snapshot.roads[id].vehicle_counts.total,
    0
  );
}

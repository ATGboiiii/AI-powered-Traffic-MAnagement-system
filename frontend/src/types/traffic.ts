export type RoadId = "north" | "east" | "south" | "west";

export const ROAD_IDS: readonly RoadId[] = [
  "north",
  "east",
  "south",
  "west",
] as const;

export type SimulationPresetId =
  | "balanced"
  | "heavy_north"
  | "heavy_east"
  | "heavy_south"
  | "heavy_west"
  | "sudden_congestion"
  | "low_traffic";

export type LampColor = "green" | "yellow" | "red";
export type PhaseTransitionState = "green" | "yellow" | "all_red";
export type CongestionLevel = "low" | "moderate" | "high" | "severe";
export type PredictionSource =
  | "ml_model"
  | "simulation_heuristic"
  | "fallback";

export interface VehicleCounts {
  cars: number;
  motorcycles: number;
  buses: number;
  trucks: number;
  ambulances: number;
  total: number;
}

export type DensityCategory = "LOW" | "MEDIUM" | "HIGH" | "VERY HIGH";
export type QualityState = "fresh" | "degraded" | "stale" | "unavailable";

export interface NormalizedRoadScores {
  queue_score_q: number;
  waiting_score_w: number;
  demand_score_d: number;
  composite_density: number;
  density_category: DensityCategory;
}

export interface DataQualityStatus {
  quality_status: QualityState;
  freshness_seconds: number | null;
  is_stale: boolean;
  is_available: boolean;
  anomalies_detected: string[];
  reason: string | null;
}

export interface RoadRollingSummary {
  sample_count: number;
  rolling_avg_vehicles: number;
  rolling_avg_queue: number;
  rolling_avg_wait: number;
}

export interface RoadMetrics {
  road_id: RoadId;
  vehicle_counts: VehicleCounts;
  queue_length: number;
  vehicles_arriving: number;
  vehicles_served: number;
  total_arrived: number;
  total_served: number;
  estimated_queue_meters: number;
  waiting_time_seconds: number;
  avg_wait_seconds: number;
  max_wait_seconds: number;
  arrival_rate: number;
  density_score: number;
  emergency_detected: boolean;
  is_simulated: boolean;
  normalized: NormalizedRoadScores;
  data_quality: DataQualityStatus;
  rolling_summary: RoadRollingSummary;
}

export interface CongestionPrediction {
  road_id: RoadId;
  horizon_seconds: number;
  predicted_level: CongestionLevel;
  congestion_score: number;
  confidence: number;
  source: PredictionSource;
}

export interface SignalPhase {
  phase_id: string;
  state: PhaseTransitionState;
  active_green_roads: RoadId[];
  road_states: Record<RoadId, LampColor>;
  remaining_seconds: number;
  duration_seconds: number;
  is_emergency_override: boolean;
  cycle_number: number;
}

export interface EmergencyEvent {
  event_id: string;
  active: boolean;
  road_id: RoadId | null;
  source: "manual" | "camera" | "simulation" | "none";
  triggered_at_utc: string | null;
  cleared_at_utc: string | null;
  reason: string;
  announcement_text: string | null;
}

export interface SystemHealth {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  mode: "simulation" | "camera" | "hybrid";
  simulation_running: boolean;
  simulation_available: boolean;
  camera_status: "standby" | "connected" | "unavailable";
  ml_model_status: "standby" | "loaded" | "fallback";
  hardware_status: "disconnected" | "connected" | "mock";
  warnings: string[];
  safety_notice: string;
  timestamp_utc: string;
}

export interface DecisionExplanation {
  decision_id: string;
  timestamp_utc: string;
  selected_roads: RoadId[];
  allocated_green_seconds: number;
  fairness_applied: boolean;
  emergency_override: boolean;
  summary: string;
  reasons: string[];
  factor_contributions?: Record<string, number>;
}

export interface DashboardSnapshot {
  snapshot_id: string;
  timestamp_utc: string;
  tick: number;
  simulation_running: boolean;
  is_simulated: boolean;
  data_source: "simulation" | "camera" | "hybrid";
  active_preset: SimulationPresetId;
  total_vehicles_served: number;
  intersection_avg_wait_seconds: number;
  intersection_max_wait_seconds: number;
  roads: Record<RoadId, RoadMetrics>;
  signal_phase: SignalPhase;
  predictions: Record<RoadId, CongestionPrediction>;
  emergency: EmergencyEvent;
  decision_explanation: DecisionExplanation;
  system_health: SystemHealth;
}

export interface SimulationPresetInfo {
  preset_id: SimulationPresetId;
  label: string;
  description: string;
  arrival_rates: Record<RoadId, number>;
  is_simulated: boolean;
}

export interface SimulationConfigUpdate {
  preset_id?: SimulationPresetId;
  arrival_rates?: Partial<Record<RoadId, number>>;
  seed?: number;
}

export interface SimulationConfigResponse {
  status: "ok" | "updated";
  active_preset: SimulationPresetId;
  arrival_rates: Record<RoadId, number>;
  seed: number;
  is_simulated: boolean;
  presets: SimulationPresetInfo[];
  snapshot: DashboardSnapshot;
}

export interface SimulationControlResponse {
  status: "started" | "already_running" | "stopped" | "already_stopped";
  simulation_running: boolean;
  tick: number;
  message: string;
  snapshot: DashboardSnapshot;
}

export interface ManualEmergencyRequest {
  road_id: RoadId;
  active: boolean;
  reason?: string;
}

export interface ManualEmergencyResponse {
  status: "emergency_activated" | "emergency_cleared";
  emergency: EmergencyEvent;
  snapshot: DashboardSnapshot;
}

export type ConnectionStatus =
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected";

export interface TrafficHistoryPoint {
  tick: number;
  timeLabel: string;
  totalVehicles: number;
  avgWaitSeconds: number;
  north: number;
  east: number;
  south: number;
  west: number;
}

export type DetectedVehicleClass = "car" | "motorcycle" | "bus" | "truck";

export interface Point2D {
  x: number;
  y: number;
}

export interface RoadPolygonConfig {
  road_id: RoadId;
  calibrated: boolean;
  polygon: Point2D[];
  counting_line: Point2D[];
  queue_length_meters_ref: number;
}

export interface IntersectionCalibration {
  frame_width: number;
  frame_height: number;
  assignment_rule: "bottom_center";
  rolling_window_size: number;
  stale_feed_threshold_seconds: number;
  regions: Record<RoadId, RoadPolygonConfig>;
}

export interface CalibrationUpdateRequest {
  frame_width?: number;
  frame_height?: number;
  rolling_window_size?: number;
  stale_feed_threshold_seconds?: number;
  regions?: Partial<Record<RoadId, RoadPolygonConfig>>;
}

export interface RoadVisionMetrics {
  road_id: RoadId;
  status: "available" | "unavailable";
  unavailable_reason:
    | "not_calibrated"
    | "stale_feed"
    | "vision_stopped"
    | "error"
    | null;
  is_calibrated: boolean;
  vehicle_count: number | null;
  smoothed_vehicle_count: number | null;
  queue_length: number | null;
  estimated_queue_meters: number | null;
  class_counts: Record<DetectedVehicleClass, number> | null;
  crossing_count: number | null;
  active_track_ids: number[];
}

export interface VisionConfig {
  source_type: "simulation" | "webcam" | "video_file";
  detector_backend: "mock" | "yolov8n";
  camera_index: number;
  video_path: string | null;
  model_weights_path: string;
  confidence_threshold: number;
  resize_width: number;
  resize_height: number;
  inference_interval_frames: number;
}

export interface VisionStatusResponse {
  running: boolean;
  status: "ok" | "standby" | "degraded";
  model_loaded: boolean;
  preview_available: boolean;
  last_error: string | null;
  warnings: string[];
  config: VisionConfig;
  calibration: IntersectionCalibration | null;
  road_metrics: Partial<Record<RoadId, RoadVisionMetrics>>;
}

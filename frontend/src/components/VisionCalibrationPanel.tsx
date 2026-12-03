import { useCallback, useEffect, useState, type MouseEvent } from "react";
import {
  AlertTriangle,
  Camera,
  Check,
  Crosshair,
  Play,
  RotateCcw,
  Square,
  Trash2,
} from "lucide-react";
import {
  clearRoadCalibration,
  getVisionPreviewUrl,
  getVisionStatus,
  resetVisionCalibration,
  startVisionPipeline,
  stopVisionPipeline,
  updateVisionCalibration,
} from "../services/api";
import {
  ROAD_IDS,
  type Point2D,
  type RoadId,
  type VisionStatusResponse,
} from "../types/traffic";
import { formatRoadName } from "../utils/analytics";

const UNAVAILABLE_LABELS: Record<string, string> = {
  not_calibrated: "Not Calibrated",
  stale_feed: "Feed Stale",
  vision_stopped: "Vision Stopped",
  error: "Detector Error",
};

export function VisionCalibrationPanel() {
  const [visionStatus, setVisionStatus] =
    useState<VisionStatusResponse | null>(null);
  const [activeRoad, setActiveRoad] = useState<RoadId>("north");
  const [draftPoints, setDraftPoints] = useState<Point2D[]>([]);
  const [previewTick, setPreviewTick] = useState<number>(() => Date.now());
  const [busy, setBusy] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const refreshVision = useCallback(async () => {
    try {
      const status = await getVisionStatus();
      setVisionStatus(status);
      setErrorMsg(null);
      if (status.running) {
        setPreviewTick(Date.now());
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Vision endpoint unavailable"
      );
    }
  }, []);

  useEffect(() => {
    void refreshVision();
    const timer = window.setInterval(() => {
      void refreshVision();
    }, 1500);
    return () => window.clearInterval(timer);
  }, [refreshVision]);

  const calibration = visionStatus?.calibration;
  const frameW = calibration?.frame_width ?? 640;
  const frameH = calibration?.frame_height ?? 360;

  const handleCanvasClick = (event: MouseEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const x = Math.round(((event.clientX - rect.left) / rect.width) * frameW);
    const y = Math.round(((event.clientY - rect.top) / rect.height) * frameH);
    setDraftPoints((prev) => [
      ...prev,
      { x: Math.max(0, Math.min(frameW, x)), y: Math.max(0, Math.min(frameH, y)) },
    ]);
  };

  const handleSavePolygon = async () => {
    if (draftPoints.length < 3) return;
    setBusy(true);
    try {
      await updateVisionCalibration({
        regions: {
          [activeRoad]: {
            road_id: activeRoad,
            calibrated: true,
            polygon: draftPoints,
            counting_line: [
              draftPoints[draftPoints.length - 1],
              draftPoints[draftPoints.length - 2],
            ],
            queue_length_meters_ref: 30,
          },
        },
      });
      setDraftPoints([]);
      setPreviewTick(Date.now());
      await refreshVision();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed saving calibration"
      );
    } finally {
      setBusy(false);
    }
  };

  const handleClearRoad = async () => {
    setBusy(true);
    try {
      await clearRoadCalibration(activeRoad);
      setDraftPoints([]);
      setPreviewTick(Date.now());
      await refreshVision();
    } finally {
      setBusy(false);
    }
  };

  const handleResetDefault = async () => {
    setBusy(true);
    try {
      await resetVisionCalibration(true);
      setDraftPoints([]);
      setPreviewTick(Date.now());
      await refreshVision();
    } finally {
      setBusy(false);
    }
  };

  const handleToggleVision = async () => {
    setBusy(true);
    try {
      if (visionStatus?.running) {
        await stopVisionPipeline();
      } else {
        await startVisionPipeline();
      }
      setPreviewTick(Date.now());
      await refreshVision();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Vision toggle failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Camera className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
              Four-Road Vision Calibration &amp; Region Tracking
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Click on the camera frame to define North / East / South / West
            polygons (bottom-center anchor rule). Uncalibrated or stale roads
            report Unavailable.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleToggleVision()}
            disabled={busy}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
              visionStatus?.running
                ? "border-amber-500/40 bg-amber-500/15 text-amber-200 hover:bg-amber-500/25"
                : "border-teal-400/50 bg-teal-500 text-slate-950 hover:bg-teal-400"
            }`}
          >
            {visionStatus?.running ? (
              <>
                <Square className="h-3.5 w-3.5 fill-current" />
                Stop Vision
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" />
                Start Vision
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => void handleResetDefault()}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-500/40"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset 4-Way Default
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-950/40 px-3.5 py-2 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 text-rose-400" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Interactive Calibration Preview Canvas */}
        <div className="lg:col-span-6">
          <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              {ROAD_IDS.map((road) => (
                <button
                  key={road}
                  type="button"
                  onClick={() => {
                    setActiveRoad(road);
                    setDraftPoints([]);
                  }}
                  className={`rounded-md border px-2.5 py-1 text-xs font-semibold capitalize transition ${
                    activeRoad === road
                      ? "border-teal-400 bg-teal-500/20 text-teal-200"
                      : "border-slate-800 bg-[#0a111f] text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {road}
                </button>
              ))}
            </div>

            <span className="text-[11px] text-slate-400 tabular-nums">
              Draft vertices: {draftPoints.length} (min 3)
            </span>
          </div>

          <div className="relative overflow-hidden rounded-xl border border-slate-800 bg-[#080e1a]">
            <img
              src={getVisionPreviewUrl(previewTick)}
              alt="Annotated camera preview"
              className="block h-auto w-full select-none"
            />
            <svg
              viewBox={`0 0 ${frameW} ${frameH}`}
              onClick={handleCanvasClick}
              className="absolute inset-0 h-full w-full cursor-crosshair"
            >
              {draftPoints.length > 0 && (
                <polygon
                  points={draftPoints.map((p) => `${p.x},${p.y}`).join(" ")}
                  fill="rgba(45, 212, 191, 0.22)"
                  stroke="#2dd4bf"
                  strokeWidth="2"
                  strokeDasharray="5 4"
                />
              )}
              {draftPoints.map((pt, idx) => (
                <circle
                  key={`${pt.x}-${pt.y}-${idx}`}
                  cx={pt.x}
                  cy={pt.y}
                  r="5"
                  fill="#22d3ee"
                  stroke="#080e1a"
                  strokeWidth="1.5"
                />
              ))}
            </svg>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handleSavePolygon()}
              disabled={busy || draftPoints.length < 3}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-45"
            >
              <Check className="h-3.5 w-3.5" />
              Save {formatRoadName(activeRoad)} Polygon
            </button>

            <button
              type="button"
              onClick={() => setDraftPoints([])}
              disabled={draftPoints.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-slate-500 disabled:opacity-45"
            >
              <Crosshair className="h-3.5 w-3.5" />
              Clear Draft
            </button>

            <button
              type="button"
              onClick={() => void handleClearRoad()}
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Uncalibrate {formatRoadName(activeRoad)}
            </button>
          </div>
        </div>

        {/* Per-Road Vision Region Metrics */}
        <div className="grid gap-3 sm:grid-cols-2 lg:col-span-6">
          {ROAD_IDS.map((roadId) => {
            const metrics = visionStatus?.road_metrics?.[roadId];
            const isAvailable = metrics?.status === "available";
            const reasonText =
              UNAVAILABLE_LABELS[metrics?.unavailable_reason ?? "vision_stopped"] ??
              "Unavailable";

            return (
              <div
                key={roadId}
                className={`rounded-xl border p-4 ${
                  isAvailable
                    ? "border-slate-800 bg-[#0a111f]"
                    : "border-amber-500/35 bg-amber-950/15"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-white">
                    {formatRoadName(roadId)} Region
                  </h3>
                  <span
                    className={`rounded border px-2 py-0.5 text-[10px] font-bold uppercase ${
                      isAvailable
                        ? "border-teal-500/40 bg-teal-500/15 text-teal-300"
                        : "border-amber-500/40 bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {isAvailable ? "Available" : reasonText}
                  </span>
                </div>

                {!isAvailable || !metrics ? (
                  <div className="mt-4 space-y-1 text-xs text-amber-200/80">
                    <p className="font-medium">
                      Metrics Unavailable ({reasonText})
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Counts are omitted rather than reporting zero.{" "}
                      {metrics?.is_calibrated === false
                        ? "Draw a polygon for this approach to calibrate."
                        : "Start vision or refresh camera feed."}
                    </p>
                  </div>
                ) : (
                  <div className="mt-3 space-y-1.5 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Vehicles (Smoothed)</span>
                      <span className="font-bold text-white tabular-nums">
                        {metrics.vehicle_count} ({metrics.smoothed_vehicle_count?.toFixed(1)})
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Queue Estimate</span>
                      <span className="font-medium text-teal-300 tabular-nums">
                        {metrics.queue_length} veh ({metrics.estimated_queue_meters} m)
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Crossings (Deduped)</span>
                      <span className="font-medium text-cyan-300 tabular-nums">
                        {metrics.crossing_count}
                      </span>
                    </div>
                    <div className="flex justify-between text-[11px] text-slate-400">
                      <span>Classes</span>
                      <span className="tabular-nums">
                        C:{metrics.class_counts?.car ?? 0} M:
                        {metrics.class_counts?.motorcycle ?? 0} B:
                        {metrics.class_counts?.bus ?? 0} T:
                        {metrics.class_counts?.truck ?? 0}
                      </span>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

import { useState } from "react";
import { CheckCircle2, ShieldAlert, Siren, Volume2 } from "lucide-react";
import { ROAD_IDS, type DashboardSnapshot, type RoadId } from "../types/traffic";
import { formatRoadName } from "../utils/analytics";
import type { AnnouncementStatus } from "../utils/speech";

interface EmergencyResponsePanelProps {
  snapshot: DashboardSnapshot;
  isActionPending: boolean;
  voiceEnabled: boolean;
  announcementStatus: AnnouncementStatus;
  onTriggerEmergency: (roadId: RoadId) => void;
  onClearEmergency: (roadId: RoadId) => void;
  onReplayAnnouncement: () => void;
}

export function EmergencyResponsePanel({
  snapshot,
  isActionPending,
  voiceEnabled,
  announcementStatus,
  onTriggerEmergency,
  onClearEmergency,
  onReplayAnnouncement,
}: EmergencyResponsePanelProps) {
  const [selectedRoad, setSelectedRoad] = useState<RoadId>("north");

  const { emergency, signal_phase: phase } = snapshot;

  // Distinguish active green service vs pending safe yellow/all-red clearance
  const emergencyStateLabel = (() => {
    if (!emergency.active || !emergency.road_id) {
      return {
        text: "Standby — No Active Emergency",
        badgeClass: "border-slate-700 bg-slate-800/80 text-slate-300",
      };
    }
    const targetLamp = phase.road_states[emergency.road_id];
    if (targetLamp === "green") {
      return {
        text: `Active Priority (${formatRoadName(emergency.road_id)} Green)`,
        badgeClass: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
      };
    }
    return {
      text: `Pending Safe Clearance (${phase.state.toUpperCase()} → ${formatRoadName(emergency.road_id)})`,
      badgeClass: "border-amber-500/45 bg-amber-500/15 text-amber-300",
    };
  })();

  const announcementBadgeText = (() => {
    if (!emergency.active) return voiceEnabled ? "Ready" : "Muted";
    switch (announcementStatus) {
      case "speaking":
        return "Speaking Alert...";
      case "spoken":
        return "Announced";
      case "muted":
        return "Muted (Visual Only)";
      case "unsupported":
        return "TTS Unsupported";
      default:
        return "Queued";
    }
  })();

  return (
    <section className="rounded-2xl border border-slate-800/90 bg-[#0d1526] p-5 shadow-xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Siren
            className={`h-4 w-4 ${
              emergency.active
                ? "animate-pulse text-rose-400"
                : "text-cyan-400"
            }`}
          />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-100">
            Emergency Response Control
          </h2>
        </div>

        <span
          className={`rounded-md border px-2.5 py-0.5 text-[11px] font-semibold ${emergencyStateLabel.badgeClass}`}
        >
          {emergencyStateLabel.text}
        </span>
      </div>

      {/* Approach Selection */}
      <div>
        <label className="mb-2 block text-xs font-medium text-slate-400">
          Select Ambulance Approach
        </label>
        <div className="grid grid-cols-4 gap-2">
          {ROAD_IDS.map((road) => {
            const activeTarget =
              emergency.active && emergency.road_id === road;
            const isSelected = selectedRoad === road;
            return (
              <button
                key={road}
                type="button"
                onClick={() => setSelectedRoad(road)}
                className={`rounded-lg border px-2.5 py-2 text-xs font-semibold capitalize transition ${
                  activeTarget
                    ? "border-rose-500 bg-rose-500/20 text-rose-200"
                    : isSelected
                      ? "border-teal-400 bg-teal-500/15 text-teal-200"
                      : "border-slate-800 bg-[#0a111f] text-slate-400 hover:border-slate-700 hover:text-slate-200"
                }`}
              >
                {road}
              </button>
            );
          })}
        </div>
      </div>

      {/* Action Buttons */}
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={() => onTriggerEmergency(selectedRoad)}
          disabled={isActionPending}
          className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border border-rose-400/50 bg-rose-500 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-white transition hover:bg-rose-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Siren className="h-4 w-4" />
          Trigger Ambulance ({formatRoadName(selectedRoad)})
        </button>

        {emergency.active && emergency.road_id && (
          <button
            type="button"
            onClick={() => onClearEmergency(emergency.road_id ?? selectedRoad)}
            disabled={isActionPending}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-teal-500/40 bg-teal-500/15 px-4 py-2.5 text-xs font-semibold text-teal-200 transition hover:bg-teal-500/25 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            Clear Emergency
          </button>
        )}
      </div>

      {/* Announcement Status */}
      <div className="mt-4 rounded-xl border border-slate-800 bg-[#0a111f] p-3.5">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <Volume2 className="h-3.5 w-3.5 text-cyan-400" />
            Voice Announcement Status
          </span>
          <div className="flex items-center gap-2">
            <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-cyan-300">
              {announcementBadgeText}
            </span>
            {emergency.active && emergency.announcement_text && (
              <button
                type="button"
                onClick={onReplayAnnouncement}
                className="rounded border border-slate-700 px-2 py-0.5 text-[10px] font-medium text-slate-200 hover:border-teal-400/50"
              >
                Replay
              </button>
            )}
          </div>
        </div>

        <p className="mt-2 text-xs text-slate-400">
          {emergency.active && emergency.announcement_text
            ? emergency.announcement_text
            : "No active emergency broadcast. Manual or camera ambulance triggers preserve safe yellow → all-red clearance transitions."}
        </p>
      </div>

      <p className="mt-3 flex items-center gap-1.5 text-[11px] text-slate-500">
        <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
        Safety rule: Conflicting green phases always clear through yellow and
        all-red before serving the emergency lane.
      </p>
    </section>
  );
}

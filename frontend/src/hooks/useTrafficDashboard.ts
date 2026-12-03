import { useCallback, useEffect, useRef, useState } from "react";
import {
  getDashboardState,
  getSimulationConfig,
  getWebSocketUrl,
  startSimulation,
  stopSimulation,
  triggerManualEmergency,
  updateSimulationConfig,
} from "../services/api";
import type {
  ConnectionStatus,
  DashboardSnapshot,
  RoadId,
  SimulationPresetId,
  SimulationPresetInfo,
  TrafficHistoryPoint,
} from "../types/traffic";
import { computeTotalVehicles } from "../utils/analytics";
import {
  speakAnnouncement,
  stopSpeech,
  type AnnouncementStatus,
} from "../utils/speech";

const MAX_HISTORY_POINTS = 40;
const RECONNECT_DELAY_MS = 3000;
const STALE_RUNNING_MS = 5000;
const STALE_PAUSED_MS = 15000;

export interface DashboardControlsState {
  snapshot: DashboardSnapshot | null;
  presets: SimulationPresetInfo[];
  connectionStatus: ConnectionStatus;
  isInitialLoading: boolean;
  isActionPending: boolean;
  actionError: string | null;
  isStale: boolean;
  lastUpdatedAtMs: number | null;
  lastUpdatedAgeSeconds: number;
  history: TrafficHistoryPoint[];
  vehiclesServedCount: number;
  emergencyEventCount: number;
  voiceEnabled: boolean;
  announcementStatus: AnnouncementStatus;
  setVoiceEnabled: (enabled: boolean) => void;
  handleStartSimulation: () => Promise<void>;
  handleStopSimulation: () => Promise<void>;
  handleApplyPreset: (presetId: SimulationPresetId) => Promise<void>;
  handleUpdateArrivalRates: (
    rates: Partial<Record<RoadId, number>>
  ) => Promise<void>;
  handleTriggerEmergency: (roadId: RoadId, reason?: string) => Promise<void>;
  handleClearEmergency: (roadId: RoadId) => Promise<void>;
  replayEmergencyAnnouncement: () => void;
  reconnectNow: () => void;
}

export function useTrafficDashboard(): DashboardControlsState {
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [presets, setPresets] = useState<SimulationPresetInfo[]>([]);
  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>("connecting");
  const [isInitialLoading, setIsInitialLoading] = useState<boolean>(true);
  const [isActionPending, setIsActionPending] = useState<boolean>(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [lastUpdatedAtMs, setLastUpdatedAtMs] = useState<number | null>(null);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [history, setHistory] = useState<TrafficHistoryPoint[]>([]);
  const [emergencyEventCount, setEmergencyEventCount] = useState<number>(0);
  const [voiceEnabled, setVoiceEnabledState] = useState<boolean>(true);
  const [announcementStatus, setAnnouncementStatus] =
    useState<AnnouncementStatus>("idle");

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const lastTickRef = useRef<number | null>(null);
  const lastEmergencyIdRef = useRef<string | null>(null);
  const lastEmergencyActiveRef = useRef<boolean>(false);
  const voiceEnabledRef = useRef<boolean>(voiceEnabled);
  const unmountedRef = useRef<boolean>(false);

  voiceEnabledRef.current = voiceEnabled;

  const setVoiceEnabled = useCallback((enabled: boolean) => {
    setVoiceEnabledState(enabled);
    if (!enabled) {
      stopSpeech();
      setAnnouncementStatus("muted");
    } else {
      setAnnouncementStatus("idle");
    }
  }, []);

  const ingestSnapshot = useCallback((incoming: DashboardSnapshot) => {
    const receivedAt = Date.now();
    setSnapshot(incoming);
    setLastUpdatedAtMs(receivedAt);
    setIsInitialLoading(false);
    setActionError(null);

    if (
      lastTickRef.current === null ||
      incoming.tick !== lastTickRef.current
    ) {
      lastTickRef.current = incoming.tick;

      const point: TrafficHistoryPoint = {
        tick: incoming.tick,
        timeLabel: new Date(incoming.timestamp_utc).toLocaleTimeString([], {
          hour12: false,
          minute: "2-digit",
          second: "2-digit",
        }),
        totalVehicles: computeTotalVehicles(incoming),
        avgWaitSeconds: incoming.intersection_avg_wait_seconds,
        north: incoming.roads.north.vehicle_counts.total,
        east: incoming.roads.east.vehicle_counts.total,
        south: incoming.roads.south.vehicle_counts.total,
        west: incoming.roads.west.vehicle_counts.total,
      };

      setHistory((prev) => {
        const next = [...prev, point];
        return next.length > MAX_HISTORY_POINTS
          ? next.slice(next.length - MAX_HISTORY_POINTS)
          : next;
      });
    }

    const isNewEmergency =
      incoming.emergency.active &&
      (!lastEmergencyActiveRef.current ||
        incoming.emergency.event_id !== lastEmergencyIdRef.current);

    if (isNewEmergency) {
      setEmergencyEventCount((prev) => prev + 1);
      if (incoming.emergency.announcement_text) {
        speakAnnouncement(
          incoming.emergency.announcement_text,
          voiceEnabledRef.current,
          setAnnouncementStatus
        );
      }
    } else if (!incoming.emergency.active && lastEmergencyActiveRef.current) {
      setAnnouncementStatus(voiceEnabledRef.current ? "idle" : "muted");
    }

    lastEmergencyActiveRef.current = incoming.emergency.active;
    lastEmergencyIdRef.current = incoming.emergency.event_id;
  }, []);

  const connectWebSocket = useCallback(() => {
    if (unmountedRef.current) {
      return;
    }
    if (
      wsRef.current &&
      (wsRef.current.readyState === WebSocket.OPEN ||
        wsRef.current.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    setConnectionStatus((prev) =>
      prev === "disconnected" ? "reconnecting" : prev
    );

    const ws = new WebSocket(getWebSocketUrl());
    wsRef.current = ws;

    ws.onopen = () => {
      if (unmountedRef.current) {
        ws.close();
        return;
      }
      setConnectionStatus("connected");
    };

    ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data as string) as
          | DashboardSnapshot
          | { type?: string };
        if ("roads" in parsed && "signal_phase" in parsed) {
          ingestSnapshot(parsed);
        }
      } catch {
        // Ignore malformed non-snapshot frames
      }
    };

    ws.onerror = () => {
      setConnectionStatus("reconnecting");
    };

    ws.onclose = () => {
      wsRef.current = null;
      if (unmountedRef.current) {
        return;
      }
      setConnectionStatus("disconnected");
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      reconnectTimerRef.current = window.setTimeout(() => {
        void getDashboardState()
          .then(ingestSnapshot)
          .catch(() => {
            // Keep disconnected banner active until backend returns
          });
        connectWebSocket();
      }, RECONNECT_DELAY_MS);
    };
  }, [ingestSnapshot]);

  const loadInitialState = useCallback(async () => {
    try {
      const cfg = await getSimulationConfig();
      setPresets(cfg.presets);
      ingestSnapshot(cfg.snapshot);
    } catch {
      const state = await getDashboardState();
      ingestSnapshot(state);
    }
  }, [ingestSnapshot]);

  const reconnectNow = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setConnectionStatus("connecting");
    void loadInitialState()
      .then(() => {
        connectWebSocket();
      })
      .catch((err: unknown) => {
        setIsInitialLoading(false);
        setConnectionStatus("disconnected");
        setActionError(
          err instanceof Error ? err.message : "Backend unreachable"
        );
      });
  }, [connectWebSocket, loadInitialState]);

  useEffect(() => {
    unmountedRef.current = false;
    void loadInitialState()
      .catch((err: unknown) => {
        setIsInitialLoading(false);
        setConnectionStatus("disconnected");
        setActionError(
          err instanceof Error ? err.message : "Unable to connect to backend"
        );
      })
      .finally(() => {
        connectWebSocket();
      });

    const clockTimer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);

    const pingTimer = window.setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 15000);

    return () => {
      unmountedRef.current = true;
      window.clearInterval(clockTimer);
      window.clearInterval(pingTimer);
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
      stopSpeech();
    };
  }, [connectWebSocket, loadInitialState]);

  const handleStartSimulation = useCallback(async () => {
    setIsActionPending(true);
    setActionError(null);
    try {
      const res = await startSimulation();
      ingestSnapshot(res.snapshot);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to start simulation"
      );
    } finally {
      setIsActionPending(false);
    }
  }, [ingestSnapshot]);

  const handleStopSimulation = useCallback(async () => {
    setIsActionPending(true);
    setActionError(null);
    try {
      const res = await stopSimulation();
      ingestSnapshot(res.snapshot);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to stop simulation"
      );
    } finally {
      setIsActionPending(false);
    }
  }, [ingestSnapshot]);

  const handleApplyPreset = useCallback(
    async (presetId: SimulationPresetId) => {
      setIsActionPending(true);
      setActionError(null);
      try {
        const res = await updateSimulationConfig({ preset_id: presetId });
        setPresets(res.presets);
        ingestSnapshot(res.snapshot);
      } catch (err) {
        setActionError(
          err instanceof Error ? err.message : "Failed to apply preset"
        );
      } finally {
        setIsActionPending(false);
      }
    },
    [ingestSnapshot]
  );

  const handleUpdateArrivalRates = useCallback(
    async (rates: Partial<Record<RoadId, number>>) => {
      setIsActionPending(true);
      setActionError(null);
      try {
        const res = await updateSimulationConfig({ arrival_rates: rates });
        setPresets(res.presets);
        ingestSnapshot(res.snapshot);
      } catch (err) {
        setActionError(
          err instanceof Error ? err.message : "Failed to update arrival rates"
        );
      } finally {
        setIsActionPending(false);
      }
    },
    [ingestSnapshot]
  );

  const handleTriggerEmergency = useCallback(
    async (roadId: RoadId, reason?: string) => {
      setIsActionPending(true);
      setActionError(null);
      try {
        const res = await triggerManualEmergency({
          road_id: roadId,
          active: true,
          reason:
            reason?.trim() ||
            `Manual ambulance priority trigger for ${roadId} approach`,
        });
        ingestSnapshot(res.snapshot);
      } catch (err) {
        setActionError(
          err instanceof Error ? err.message : "Failed to trigger emergency"
        );
      } finally {
        setIsActionPending(false);
      }
    },
    [ingestSnapshot]
  );

  const handleClearEmergency = useCallback(
    async (roadId: RoadId) => {
      setIsActionPending(true);
      setActionError(null);
      try {
        const res = await triggerManualEmergency({
          road_id: roadId,
          active: false,
          reason: "Emergency cleared by dashboard operator",
        });
        ingestSnapshot(res.snapshot);
      } catch (err) {
        setActionError(
          err instanceof Error ? err.message : "Failed to clear emergency"
        );
      } finally {
        setIsActionPending(false);
      }
    },
    [ingestSnapshot]
  );

  const replayEmergencyAnnouncement = useCallback(() => {
    const text = snapshot?.emergency.announcement_text;
    if (text) {
      speakAnnouncement(text, voiceEnabledRef.current, setAnnouncementStatus);
    }
  }, [snapshot]);

  const lastUpdatedAgeSeconds =
    lastUpdatedAtMs === null
      ? 0
      : Math.max(0, Math.floor((nowMs - lastUpdatedAtMs) / 1000));

  const staleThreshold = snapshot?.simulation_running
    ? STALE_RUNNING_MS
    : STALE_PAUSED_MS;
  const isStale =
    lastUpdatedAtMs !== null &&
    nowMs - lastUpdatedAtMs > staleThreshold &&
    connectionStatus === "connected";

  return {
    snapshot,
    presets,
    connectionStatus,
    isInitialLoading,
    isActionPending,
    actionError,
    isStale,
    lastUpdatedAtMs,
    lastUpdatedAgeSeconds,
    history,
    vehiclesServedCount: snapshot?.total_vehicles_served ?? 0,
    emergencyEventCount,
    voiceEnabled,
    announcementStatus,
    setVoiceEnabled,
    handleStartSimulation,
    handleStopSimulation,
    handleApplyPreset,
    handleUpdateArrivalRates,
    handleTriggerEmergency,
    handleClearEmergency,
    replayEmergencyAnnouncement,
    reconnectNow,
  };
}

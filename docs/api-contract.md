# TRAFFICMIND AI — Backend API & WebSocket Contract

> **Safety Notice:** Educational miniature traffic demonstration only. Never connect to real public-road traffic infrastructure.

Base URL (local development): `http://127.0.0.1:8000`  
WebSocket URL (local development): `ws://127.0.0.1:8000/ws/live`

---

## 1. Core Enumerations & Schemas

### `RoadId`
```json
"north" | "east" | "south" | "west"
```

### `VehicleCounts`
```json
{
  "cars": 6,
  "motorcycles": 2,
  "buses": 0,
  "trucks": 0,
  "ambulances": 0,
  "total": 8
}
```
(`total` is computed automatically as the sum of all five vehicle classes.)

### `RoadMetrics`
```json
{
  "road_id": "north",
  "vehicle_counts": {
    "cars": 6,
    "motorcycles": 2,
    "buses": 0,
    "trucks": 0,
    "ambulances": 0,
    "total": 8
  },
  "queue_length": 6,
  "estimated_queue_meters": 27.0,
  "avg_wait_seconds": 0.0,
  "density_score": 0.4,
  "emergency_detected": false
}
```

### `CongestionPrediction`
```json
{
  "road_id": "north",
  "horizon_seconds": 45,
  "predicted_level": "moderate",
  "congestion_score": 0.34,
  "confidence": 0.72,
  "source": "simulation_heuristic"
}
```

### `SignalPhase`
```json
{
  "phase_id": "NS_AXIS",
  "state": "green",
  "active_green_roads": ["north", "south"],
  "road_states": {
    "north": "green",
    "east": "red",
    "south": "green",
    "west": "red"
  },
  "remaining_seconds": 9,
  "duration_seconds": 10,
  "is_emergency_override": false,
  "cycle_number": 1
}
```

---

## 2. REST Endpoints

### `GET /health` (alias: `GET /api/v1/health`)
Returns `SystemHealth` describing backend readiness, simulation state, and safety notice.

**Sample Response (`200 OK`):**
```json
{
  "status": "ok",
  "service": "TRAFFICMIND AI",
  "version": "0.1.0",
  "environment": "development",
  "mode": "simulation",
  "simulation_running": false,
  "simulation_available": true,
  "camera_status": "standby",
  "ml_model_status": "standby",
  "hardware_status": "mock",
  "warnings": [],
  "safety_notice": "Educational miniature traffic demonstration only. Never connect to public-road traffic infrastructure.",
  "timestamp_utc": "2026-12-02T00:00:00+00:00"
}
```

---

### `GET /api/state`
Returns the current `DashboardSnapshot` across all four roads.

**Response (`200 OK`):** Same JSON schema as the `/ws/live` `DashboardSnapshot` message below.

---

### `POST /api/simulation/start`
Starts the background simulation tick loop and broadcasts updates to `/ws/live`.

**Sample Response (`200 OK`):**
```json
{
  "status": "started",
  "simulation_running": true,
  "tick": 0,
  "message": "Simulation loop started.",
  "snapshot": { "...": "DashboardSnapshot" }
}
```
(`status` is `"started"` or `"already_running"`.)

---

### `POST /api/simulation/stop`
Stops the background simulation tick loop cleanly.

**Sample Response (`200 OK`):**
```json
{
  "status": "stopped",
  "simulation_running": false,
  "tick": 12,
  "message": "Simulation loop stopped.",
  "snapshot": { "...": "DashboardSnapshot" }
}
```
(`status` is `"stopped"` or `"already_stopped"`.)

---

### `GET /api/simulation/config`
Returns the active simulation preset, per-road arrival rates (`vehicles/second`), RNG seed, `is_simulated: true`, all 7 built-in demonstration presets (`balanced`, `heavy_north`, `heavy_east`, `heavy_south`, `heavy_west`, `sudden_congestion`, `low_traffic`), and the current `DashboardSnapshot`.

---

### `POST /api/simulation/config`
Applies a demonstration preset, updates per-road arrival rates (`0.0–3.0 veh/s`), or resets the reproducible RNG seed, and broadcasts the updated snapshot to `/ws/live`.

**Sample Request Body (`SimulationConfigUpdate`):**
```json
{
  "preset_id": "heavy_north",
  "arrival_rates": {
    "north": 1.25,
    "east": 0.4
  },
  "seed": 42
}
```

---

### `POST /api/emergency/manual`
Triggers or clears manual ambulance priority on one of `north`, `east`, `south`, or `west`.

**Request Body (`ManualEmergencyRequest`):**
```json
{
  "road_id": "east",
  "active": true,
  "reason": "Manual ambulance priority trigger"
}
```

**Sample Response (`200 OK`):**
```json
{
  "status": "emergency_activated",
  "emergency": {
    "event_id": "9f6b9a2c-4f2d-4c8d-9d4e-1b2c3d4e5f6a",
    "active": true,
    "road_id": "east",
    "source": "manual",
    "triggered_at_utc": "2026-12-02T00:00:10+00:00",
    "cleared_at_utc": null,
    "reason": "Manual ambulance priority trigger",
    "announcement_text": "Emergency alert. Ambulance approaching from the east road. Clearing intersection safely."
  },
  "snapshot": { "...": "DashboardSnapshot" }
}
```

**Validation Error (`422 Unprocessable Entity`):**
```json
{
  "error": "validation_error",
  "detail": [
    {
      "type": "enum",
      "loc": ["body", "road_id"],
      "msg": "Input should be 'north', 'east', 'south' or 'west'"
    }
  ],
  "timestamp_utc": "2026-12-02T00:00:10+00:00"
}
```

---

### `GET /api/metrics/history`
Returns the per-road rolling metric history (`window_size` and `history` keyed by `north`, `east`, `south`, `west` containing raw counts, normalized `Q`/`W`/`D`, `density_category`, and `quality_status`).

---

## 3. Computer Vision Endpoints (`/api/vision/*`)

- `GET /api/vision/status` — Returns `VisionStatusResponse` (`running`, `status`, `model_loaded`, `preview_available`, `last_error`, `warnings`, `config`, `latest_result`).
- `POST /api/vision/start` — Loads the detector once and starts the non-blocking background vision worker thread.
- `POST /api/vision/stop` — Stops the background vision worker thread and closes capture handles.
- `POST /api/vision/config` — Updates `source_type` (`simulation` | `webcam` | `video_file`), `detector_backend` (`mock` | `yolov8n`), `confidence_threshold`, `resize_width`, `resize_height`, `inference_interval_frames`, `camera_index`, or `video_path`.
- `POST /api/vision/upload` — Accepts multipart video upload (`file`), saves under `data/uploads/`, and switches to `video_file` mode.
- `GET /api/vision/preview` — Returns the latest annotated preview image (`image/jpeg` when OpenCV is active, `image/svg+xml` fallback otherwise) with calibrated road polygons, bounding boxes, track IDs, vehicle classes, and confidence scores.
- `GET /api/vision/calibration` — Returns `IntersectionCalibration` (`frame_width`, `frame_height`, `assignment_rule`, `rolling_window_size`, `stale_feed_threshold_seconds`, and `regions` for `north`, `east`, `south`, `west`).
- `PUT /api/vision/calibration` — Updates and persists polygon regions or estimation parameters (`CalibrationUpdateRequest`).
- `POST /api/vision/calibration/reset?calibrated=true|false` — Resets to the default 4-way layout or marks all four roads uncalibrated.
- `DELETE /api/vision/calibration/{road_id}` — Marks a single road region uncalibrated (`status: "unavailable"`, count fields `null`).

---

## 4. WebSocket Endpoint: `WS /ws/live`

### Connection Behavior
1. On connect, the server immediately sends the current `DashboardSnapshot` JSON payload.
2. While simulation is running (`POST /api/simulation/start`) or whenever an emergency/control endpoint mutates state, the server broadcasts the latest `DashboardSnapshot` to all connected clients.
3. Clients may optionally send `"ping"` text frames and receive `{"type": "pong"}`.

### Sample `DashboardSnapshot` WebSocket Message
```json
{
  "snapshot_id": "2c8b023e-9a4e-4b64-b78c-1f2f0d97b91e",
  "timestamp_utc": "2026-12-02T00:00:05+00:00",
  "tick": 5,
  "simulation_running": true,
  "roads": {
    "north": {
      "road_id": "north",
      "vehicle_counts": { "cars": 4, "motorcycles": 1, "buses": 0, "trucks": 0, "ambulances": 0, "total": 5 },
      "queue_length": 3,
      "estimated_queue_meters": 13.5,
      "avg_wait_seconds": 0.0,
      "density_score": 0.25,
      "emergency_detected": false
    },
    "east": {
      "road_id": "east",
      "vehicle_counts": { "cars": 6, "motorcycles": 3, "buses": 0, "trucks": 0, "ambulances": 0, "total": 9 },
      "queue_length": 9,
      "estimated_queue_meters": 40.5,
      "avg_wait_seconds": 28.8,
      "density_score": 0.45,
      "emergency_detected": false
    },
    "south": {
      "road_id": "south",
      "vehicle_counts": { "cars": 3, "motorcycles": 1, "buses": 0, "trucks": 0, "ambulances": 0, "total": 4 },
      "queue_length": 2,
      "estimated_queue_meters": 9.0,
      "avg_wait_seconds": 0.0,
      "density_score": 0.2,
      "emergency_detected": false
    },
    "west": {
      "road_id": "west",
      "vehicle_counts": { "cars": 5, "motorcycles": 0, "buses": 0, "trucks": 0, "ambulances": 0, "total": 5 },
      "queue_length": 5,
      "estimated_queue_meters": 22.5,
      "avg_wait_seconds": 16.0,
      "density_score": 0.25,
      "emergency_detected": false
    }
  },
  "signal_phase": {
    "phase_id": "NS_AXIS",
    "state": "green",
    "active_green_roads": ["north", "south"],
    "road_states": {
      "north": "green",
      "east": "red",
      "south": "green",
      "west": "red"
    },
    "remaining_seconds": 5,
    "duration_seconds": 10,
    "is_emergency_override": false,
    "cycle_number": 1
  },
  "predictions": {
    "north": { "road_id": "north", "horizon_seconds": 45, "predicted_level": "low", "congestion_score": 0.21, "confidence": 0.72, "source": "simulation_heuristic" },
    "east": { "road_id": "east", "horizon_seconds": 45, "predicted_level": "moderate", "congestion_score": 0.5, "confidence": 0.72, "source": "simulation_heuristic" },
    "south": { "road_id": "south", "horizon_seconds": 45, "predicted_level": "low", "congestion_score": 0.17, "confidence": 0.72, "source": "simulation_heuristic" },
    "west": { "road_id": "west", "horizon_seconds": 45, "predicted_level": "moderate", "congestion_score": 0.33, "confidence": 0.72, "source": "simulation_heuristic" }
  },
  "emergency": {
    "event_id": "8e103b0f-3e53-4b88-bc28-6f4dfbd1a2d1",
    "active": false,
    "road_id": null,
    "source": "none",
    "triggered_at_utc": null,
    "cleared_at_utc": null,
    "reason": "No active emergency.",
    "announcement_text": null
  },
  "decision_explanation": {
    "decision_id": "f04bb2d0-8980-4bc2-82c8-808720cf2752",
    "timestamp_utc": "2026-12-02T00:00:05+00:00",
    "selected_roads": ["north", "south"],
    "allocated_green_seconds": 10,
    "fairness_applied": false,
    "emergency_override": false,
    "summary": "Mock simulation serving NS_AXIS (green, 5s remaining).",
    "reasons": [
      "North/South combined total vehicles: 9.",
      "East/West combined total vehicles: 14.",
      "Mock simulation cycle active prior to Phase 2 adaptive & ML integration."
    ]
  },
  "system_health": {
    "status": "ok",
    "service": "TRAFFICMIND AI",
    "version": "0.1.0",
    "environment": "development",
    "mode": "simulation",
    "simulation_running": true,
    "simulation_available": true,
    "camera_status": "standby",
    "ml_model_status": "standby",
    "hardware_status": "mock",
    "warnings": [],
    "safety_notice": "Educational miniature traffic demonstration only. Never connect to public-road traffic infrastructure.",
    "timestamp_utc": "2026-12-02T00:00:05+00:00"
  }
}
```

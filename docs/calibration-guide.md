# Four-Road Polygon Calibration & Region Estimation Guide

## Overview

TRAFFICMIND AI maps detected bounding boxes from a single overhead or angled intersection camera onto four configurable polygon regions (`north`, `east`, `south`, `west`).

---

## Documented Bounding-Box Assignment Rule

- **Anchor Rule (`bottom_center`)**: Every detected vehicle bounding box `[x1, y1, x2, y2]` is mapped to its **bottom-center ground contact point**:
  ```text
  anchor_x = (x1 + x2) / 2
  anchor_y = y2
  ```
- **Why Bottom-Center?**: Tall vehicles (buses and trucks) often extend upward in perspective views into neighboring road polygons. Using `y2` (where tires touch the road surface) ensures vehicles are assigned to the physical approach lane they actually occupy.
- **Point-in-Polygon**: `backend/app/vision/calibration.py` uses a deterministic ray-casting test (`point_in_polygon`) and scales calibrated coordinates automatically if the input stream resolution changes.

---

## Tracking, Deduplication & Rolling Smoothing

1. **Multi-Object Tracking (`VehicleTracker`)**:
   - Associates detections across consecutive frames via IoU + center-distance matching and assigns persistent `track_id` values.
   - Prevents counting the same physical vehicle multiple times in a single frame or across crossings.
2. **Crossing Counts**:
   - When a road defines a 2-point `counting_line`, `RoadRegionEstimator` tests whether a track's trajectory (`prev_anchor -> last_anchor`) intersects the stop/counting line and increments `crossing_count` **at most once per `(road_id, track_id)`**.
3. **Queue Estimation**:
   - Counts unique tracked vehicles inside the approach polygon and scales physical length (`car: 4.5m`, `motorcycle: 2.2m`, `bus: 10.5m`, `truck: 9.0m`).
4. **Rolling Window Smoothing**:
   - Averages raw unique vehicle counts over the last `rolling_window_size` frames (`default: 5`) to suppress transient detector flicker.

---

## Unavailable State Semantics (Never Fake Zero)

When a road region is **not calibrated** (`calibrated=False` or fewer than 3 polygon vertices) **or** when the camera feed is **stale** (exceeds `stale_feed_threshold_seconds`, default `3.0s`, or vision is stopped):

- `RoadVisionMetrics.status` is set to `"unavailable"`.
- `unavailable_reason` is `"not_calibrated"`, `"stale_feed"`, or `"vision_stopped"`.
- `vehicle_count`, `smoothed_vehicle_count`, `queue_length`, `estimated_queue_meters`, `class_counts`, and `crossing_count` are all **`null` / `None`** — never `0`.

---

## How to Calibrate

### Option A — Live Web Dashboard
1. Open the dashboard at `http://127.0.0.1:5173/`.
2. In the **Camera Region Calibration & Vision Monitor** panel, click **Start Vision** to view the live annotated preview.
3. Select an approach (**North**, **East**, **South**, or **West**), click at least 3 points on the preview image to outline that road's inbound lane, and click **Save Road Polygon**.
4. Use **Clear Road** to mark an individual road uncalibrated (metrics immediately show `Unavailable`), or **Reset 4-Way Default** to restore the cross-intersection preset.

### Option B — REST API (`PUT /api/vision/calibration`)
```json
{
  "frame_width": 640,
  "frame_height": 360,
  "rolling_window_size": 5,
  "stale_feed_threshold_seconds": 3.0,
  "regions": {
    "north": {
      "road_id": "north",
      "calibrated": true,
      "polygon": [
        { "x": 230, "y": 10 },
        { "x": 410, "y": 10 },
        { "x": 410, "y": 125 },
        { "x": 230, "y": 125 }
      ],
      "counting_line": [
        { "x": 230, "y": 125 },
        { "x": 410, "y": 125 }
      ],
      "queue_length_meters_ref": 30.0
    }
  }
}
```

### Option C — Interactive OpenCV CLI Utility (Windows PowerShell)
```powershell
cd "c:\Users\asus\OneDrive\Documents\AI powered traffic system\trafficmind-ai"
.\.venv\Scripts\Activate.ps1
python .\scripts\calibrate_rois.py --camera 0
```
Click vertices on the live frame (`n` = confirm road, `c` = clear, `s` = save to `backend/data/road_calibration.json`, `q` = quit).

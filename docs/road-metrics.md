# TRAFFICMIND AI — Road Metrics Engine Specification

## Raw vs. Normalized Separation

`RoadMetrics` keeps raw observed/simulated counts (`vehicle_counts`, `queue_length`, `arrival_rate`, `avg_wait_seconds`, `max_wait_seconds`, `waiting_time_seconds`) strictly separate from normalized `[0.0, 1.0]` scores inside `RoadMetrics.normalized` (`NormalizedRoadScores`).

---

## Documented `0–1` Normalization Formulas

Reference bounds (`backend/app/intelligence/road_metrics_engine.py`):
- `MAX_QUEUE_REF = 20.0` vehicles
- `MAX_WAIT_REF_SECONDS = 60.0` seconds
- `MAX_VEHICLE_COUNT_REF = 24.0` vehicles
- `MAX_ARRIVAL_RATE_REF = 1.5` vehicles/second

Formulas:
1. **Normalized Queue Score `Q`**:
   `Q = clamp(queue_length / 20.0, 0.0, 1.0)`
2. **Normalized Waiting Score `W`**:
   `W = clamp(avg_wait_seconds / 60.0, 0.0, 1.0)`
3. **Normalized Demand Score `D`**:
   `D = clamp(0.55 * (vehicle_count / 24.0) + 0.45 * (arrival_rate / 1.5), 0.0, 1.0)`
4. **Composite Density Index**:
   `composite_density = clamp(0.50 * Q + 0.30 * D + 0.20 * W, 0.0, 1.0)`

---

## Density Categories

| Composite Density Range | Category |
| --- | --- |
| `< 0.25` | `LOW` |
| `0.25 – < 0.55` | `MEDIUM` |
| `0.55 – < 0.80` | `HIGH` |
| `>= 0.80` | `VERY HIGH` |

---

## Edge-Case & Data Quality Rules

- **Empty road** (`0` vehicles, `0` queue, `0` wait, `0` arrival): `Q=0.0`, `W=0.0`, `D=0.0`, `LOW`, `quality_status="fresh"`.
- **Missing road or `is_available=False`**: `quality_status="unavailable"`, `is_available=False`, anomaly recorded (`"missing_road_data"` / reason).
- **Stale frame** (`now - observed_at_monotonic > stale_threshold_seconds`): `is_stale=True`, `quality_status="stale"`, `"stale_frame"` anomaly recorded.
- **Unusual values** (negative, `NaN`, `Inf`, extreme outliers above caps): sanitized to `[0.0, outlier_cap]`, logged in `anomalies_detected`, and `quality_status="degraded"`.

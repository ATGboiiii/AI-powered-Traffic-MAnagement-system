# Computer Vision Model & License Documentation

## Selected Pretrained Model: YOLOv8n (`yolov8n.pt`)

TRAFFICMIND AI uses **YOLOv8n** (nano variant from Ultralytics) for real-time miniature intersection vehicle detection, paired with **OpenCV** for frame capture, resizing, bounding-box annotation, and JPEG preview encoding.

### Why YOLOv8n
- **Lightweight**: ~3.2M parameters (~6.2 MB `.pt` weights), suitable for CPU-only laptops at a science exhibition.
- **Pretrained COCO Vehicle Classes**:
  - `2` → `car`
  - `3` → `motorcycle`
  - `5` → `bus`
  - `7` → `truck`
- **Single-Load Lifecycle**: `YOLOVehicleDetector.load()` loads weights into memory **once** per lifecycle (`if self._model is not None: return`) rather than reloading on every frame.
- **Non-Blocking Execution**: `VisionService` executes `VideoCapture.read()`, resizing, and `YOLO.predict()` inside a dedicated background `threading.Thread` (`trafficmind-vision-worker`) so FastAPI's `asyncio` event loop remains completely responsive.

---

## Licensing

| Component | Package / Source | License | Notes |
| --- | --- | --- | --- |
| **YOLOv8n (`ultralytics`)** | Ultralytics | **AGPL-3.0** (or commercial Ultralytics Enterprise License) | Educational/open-source demonstrations under AGPL-3.0 require source disclosure if distributed or hosted as a network service; commercial closed-source deployment requires an Ultralytics commercial license. |
| **COCO Dataset Weights** | MS COCO 2017 | **CC BY 4.0** (annotations) | Pretrained weights detect standard 80 COCO classes; TRAFFICMIND AI filters strictly to IDs `2, 3, 5, 7`. |
| **OpenCV (`opencv-python`)** | OpenCV | **Apache-2.0** | Permissive open-source license for video capture, resizing, and drawing annotations. |

---

## Detector Abstraction & Safe Fallback

`BaseVehicleDetector` (`backend/app/vision/detector.py`) defines a clean interface implemented by:
1. `YOLOVehicleDetector` — Real OpenCV + Ultralytics YOLOv8n inference.
2. `MockVehicleDetector` — Deterministic mock detections for simulation mode (no webcam required) and automated unit tests.

If a webcam is missing (`MissingCameraError`), a video file is missing (`MissingVideoFileError`), weights are missing (`MissingModelWeightsError`), or inference fails (`ModelInferenceError`), `VisionService` records a warning (`status="degraded"`) and falls back safely to simulation/mock mode without crashing the backend.

---

## Installing Vision Dependencies & Weights (Windows PowerShell)

```powershell
cd "c:\Users\asus\OneDrive\Documents\AI powered traffic system\trafficmind-ai"
.\.venv\Scripts\Activate.ps1
pip install -r .\backend\requirements-vision.txt
```

Place `yolov8n.pt` at `trafficmind-ai/ml/models/yolov8n.pt` (or configure `VISION_MODEL_PATH` in `backend/.env`).

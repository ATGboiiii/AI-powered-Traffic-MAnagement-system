# TRAFFICMIND AI — Architecture & Safety Design

> **Safety Notice:** TRAFFICMIND AI is an educational miniature smart-city demonstration. Never connect this software or hardware to real public-road traffic infrastructure.

## System Pipeline

```text
Camera / Traffic Simulator
  → Computer Vision (OpenCV + Pretrained YOLO + ByteTrack)
  → Road Metrics (N/S/E/W vehicle counts, queue estimation)
  → ML Congestion Predictor (scikit-learn Random Forest, 30–60s horizon)
  → Adaptive Decision Engine (fairness caps + emergency preemption + explanations)
  → Deterministic Signal Safety Controller (conflict matrix + GREEN → YELLOW → ALL_RED → NEXT_GREEN)
  → Hardware Bridge (ESP32/Arduino) & Live React Dashboard
```

## Phase 1 Status

Phase 1 establishes the repository layout, typed configuration (`backend/app/core/config.py`), health schema (`backend/app/schemas/health.py`), FastAPI health endpoints (`/health` and `/api/v1/health`), React + TypeScript + Vite + Tailwind frontend connectivity monitor, and `pytest` verification tests.

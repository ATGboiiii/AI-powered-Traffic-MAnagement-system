# TRAFFICMIND AI

AI-Powered Smart Traffic Management & Emergency Response Platform for an educational miniature four-way intersection demonstration.

> **CRITICAL SAFETY NOTICE**
> This project is strictly an educational miniature traffic demonstration. Never connect this software, AI logic, or hardware controller to real public-road traffic infrastructure.

---

## Project Structure

```text
trafficmind-ai/
├── frontend/                     # React + TypeScript + Vite + Tailwind CSS dashboard
├── backend/
│   ├── .env.example              # Backend environment template
│   ├── requirements.txt          # Python backend dependencies
│   └── app/
│       ├── main.py               # FastAPI application entry point
│       ├── api/                  # REST & future WebSocket routes
│       ├── core/                 # Typed Pydantic settings & configuration
│       ├── schemas/              # Pydantic request/response contracts
│       ├── services/             # Business & orchestration services
│       ├── vision/               # Computer vision (Phase 5)
│       ├── intelligence/         # Adaptive decision & ML integration (Phase 2)
│       ├── traffic_control/      # Deterministic Signal Safety Controller (Phase 2+)
│       ├── hardware/             # Optional ESP32/Arduino serial bridge (Phase 6)
│       └── database/             # SQLite persistence (Phase 3)
├── ml/
│   ├── data/                     # Training datasets
│   ├── models/                   # Saved scikit-learn models
│   └── training/                 # Training & evaluation scripts
├── hardware/
│   └── firmware/                 # ESP32/Arduino firmware sketches
├── docs/                         # Architecture & exhibition guides
├── scripts/                      # Helper automation scripts
├── tests/                        # Automated pytest suite
├── pytest.ini
└── .gitignore
```

---

## Windows PowerShell Setup & Run Instructions

Open PowerShell in `trafficmind-ai/`:

```powershell
cd "c:\Users\asus\OneDrive\Documents\AI powered traffic system\trafficmind-ai"
```

### 1. Backend Setup (Python Virtual Environment + FastAPI)

> **Prerequisite:** Ensure Python 3.10–3.12 is installed with **Add Python to PATH** enabled (not only the Windows Store alias).

```powershell
# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install backend dependencies
python -m pip install --upgrade pip
pip install -r .\backend\requirements.txt

# Optional: create local .env from template
Copy-Item .\backend\.env.example .\backend\.env
```

Run the FastAPI server from `backend/`:

```powershell
cd .\backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the endpoints in another PowerShell window:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/state"
```

See [API & WebSocket Contract](docs/api-contract.md) for all REST endpoints (`/health`, `/api/state`, `/api/simulation/start`, `/api/simulation/stop`, `/api/emergency/manual`) and `/ws/live` WebSocket payloads.

### 2. Frontend Setup (React + TypeScript + Vite + Tailwind CSS)

In a new PowerShell window:

```powershell
cd "c:\Users\asus\OneDrive\Documents\AI powered traffic system\trafficmind-ai\frontend"
Copy-Item .\.env.example .\.env
npm install
npm run dev
```

Open `http://127.0.0.1:5173` in your browser. The dashboard automatically polls `http://127.0.0.1:8000/api/v1/health` and displays **Backend Online** or **Backend Offline** with latency and mode details.

### 3. Running Tests & Checks

Backend tests (from `trafficmind-ai/` with `.venv` activated):

```powershell
pytest
```

Frontend typecheck and production build (from `trafficmind-ai/frontend/`):

```powershell
npm run typecheck
npm run build
```

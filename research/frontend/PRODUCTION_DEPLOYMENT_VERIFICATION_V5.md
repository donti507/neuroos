# Production Deployment Verification v5 (Phase 5K)

**Epistemic Status:** `EXPLORATORY` (Deployment & Runtime Verification)

## 1. Verified Native Deployment & E2E

- **Startup Script:** [`deploy/start_neuroos.ps1`](file:///e:/NeuroOS/deploy/start_neuroos.ps1) supports `-Port`, `-CacheDir`, and `-CpuOnly`.
- **Frontend Production Build:** `cd frontend; npm run build` (`tsc --noEmit && vite build`) succeeded in `3.29s` (`dist/assets/index-NMHxM1Qu.js`, `801.31 kB`).
- **Full Regression Suite (`python -m pytest -v`, `task-2270`):** **`84 passed, 12 warnings in 284.10s (0:04:44)`**.
- **CPU-Only API & Headless Edge E2E (`verify_phase5k_e2e.py`, `task-2269`):** `API_CHECK_5K_OK 10 24 COMPLETED internally_reviewed False`, `E2E_PHASE5K_OK` (`82,063` bytes) in [`phase5k_labhub.png`](file:///e:/NeuroOS/research/frontend/screenshots/phase5k_labhub.png).

## 2. Track S Cold vs. Warm CUDA Investigation (`task-2232`)

- `COLD_1K`: `200.698 ms` (first-call CUDA context + cuSPARSE initialization)
- `WARM`: `1,000` neurons = `7.063 ms` (`0.227 MB`), `10,000` = `27.166 ms` (`2.264 MB`), `50,000` = `16.314 ms` (`11.303 MB`), `139,255` = `23.038 ms` (`32.352 MB`), `250,000` = `30.651 ms` (`57.435 MB`).

## 3. Docker Status

Docker container build remains **Blocked by external infrastructure** (`auth.docker.io` `x509: certificate signed by unknown authority` due to host proxy CA missing in Docker Desktop VM; TLS verification kept enabled).

# Production Deployment Verification v3 (Phase 5I)

**Epistemic Status:** `EXPLORATORY` (Deployment & Runtime Verification)

## 1. Verified Local Deployment & CPU-Only E2E

- **Frontend Production Build:** `cd frontend; npm run build` (`tsc --noEmit && vite build`) succeeded in `3.30s`, producing `dist/assets/index-DWf79FIk.js` (`787.09 kB`).
- **Full Regression & Targeted Validation (`python -m pytest -v`, `task-2032`):** `77 passed, 11 warnings in 288.17s (0:04:48)` (70 prior tests + 7 new Phase 5I tests in [`test_phase5i_multispecies.py`](file:///e:/NeuroOS/tests/test_phase5i_multispecies.py)).
- **CPU-Only Live FastAPI & Headless Edge E2E (`verify_phase5i_e2e.py`, `task-2068`):**
  - Started `uvicorn neuroos.api.app:create_app --factory` on `127.0.0.1:18059` with `CUDA_VISIBLE_DEVICES=""`.
  - Verified `/api/v1/multispecies/datasets` (`11` datasets), `/api/v1/multispecies/capabilities` (`5` species), `/api/v1/multispecies/compare` (`2` datasets), `/api/v1/multispecies/analogy` (`0.9951`), `/api/v1/multispecies/simulate`, and `/api/v1/multispecies/ai-query` (`2` scoped claims): `API_CHECK_OK 11 5 2 0.9951 0 2`.
  - Verified headless Microsoft Edge rendering of `http://127.0.0.1:18059/` (`E2E_PHASE5I_OK`, `82,521` bytes) in [`phase5i_comparativelab.png`](file:///e:/NeuroOS/research/frontend/screenshots/phase5i_comparativelab.png).

## 2. Docker & Windows Proxy CA Diagnosis (Track Q)

Environment inspection (`task-1929`) confirmed the host routes outbound HTTPS through `HTTP_PROXY=http://127.0.0.1:65413` / `HTTPS_PROXY=http://127.0.0.1:65413` with a session-scoped proxy CA (`SSL_CERT_FILE=C:\Users\yada7\AppData\Local\Temp\exebox-cert-*.crt`). Because the Docker Desktop `desktop-linux` VM does not trust that host proxy CA by default, `docker build` fails at `auth.docker.io` with `x509: certificate signed by unknown authority`.

**Authorized Remediation Procedure (without disabling TLS):**
1. Export the authorized organizational/proxy root CA `.crt` to a persistent host path.
2. Install it into Windows Trusted Root Certification Authorities (for Docker Desktop host sync) and/or copy into the Docker Desktop `desktop-linux` trust store (`/usr/local/share/ca-certificates/` followed by `update-ca-certificates`) and restart Docker Desktop.
3. Keep `E:\NeuroOS-Stable` and `E:\NeuroOS-Stable-5F` untouched, and use isolated container names/ports (`--name neuroos-phase5i-verify -p 18059:8000`).

Until the proxy CA is provisioned into the Docker Desktop VM, containerized image builds remain **Blocked by external network/CA**.

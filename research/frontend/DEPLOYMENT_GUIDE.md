# NeuroOS Deployment Guide (Workstation & Laboratory-Server Modes)

## 1. Local Workstation Mode (Default)
- Binds strictly to `127.0.0.1:8000` with `NEUROOS_AUTH_TOKEN` unset.
- **Direct Python Startup:**
  ```powershell
  $env:PYTHONPATH="src"
  python -m uvicorn neuroos.api:create_app --factory --host 127.0.0.1 --port 8000
  ```
- **Docker Compose Workstation Profile:**
  ```bash
  docker compose --profile workstation up --build
  ```

## 2. Secure Laboratory-Server Mode (Multi-User / Shared Lab Network)
- Never expose an unauthenticated computational backend to public or shared networks.
- `docker-compose.yml` (`lab` profile) requires `NEUROOS_AUTH_TOKEN` to be set (`${NEUROOS_AUTH_TOKEN:?...}`).
- When `NEUROOS_AUTH_TOKEN` is set, `src/neuroos/api/app.py` enforces `Authorization: Bearer <token>` on all `/api/v1/*` routes except `/api/v1/health` (returning `401 UNAUTHORIZED` otherwise).
- **Startup:**
  ```bash
  cp .env.example .env  # set a strong random NEUROOS_AUTH_TOKEN
  docker compose --profile lab up -d --build
  ```
- **Resource Limits & Healthcheck:**
  - `Dockerfile` runs as non-root user `neuroos`, checks `GET /api/v1/health` every `30s`, and persists SQLite `jobs.db`, `projects.db`, and result caches to `/data` (`neuroos_data` volume).
  - `docker-compose.yml` enforces CPU/memory limits (`4 CPUs / 6G` workstation; `8 CPUs / 16G` lab server).

## 3. Backup & Recovery
- **Persistent State:** `.neuroos_cache/jobs.db`, `.neuroos_cache/projects.db`, `.neuroos_cache/cache/`, and `data/anatomy/cache/`.
- **Backup:** Stop writes or use SQLite online backup (`sqlite3 projects.db ".backup projects_backup.db"`) and archive the `neuroos_data` Docker volume.
- **Recovery:** Restore `projects.db` and `jobs.db` into `NEUROOS_CACHE_DIR` or import portable `neuroos-project-v1` JSON bundles via `POST /api/v1/projects/import`.

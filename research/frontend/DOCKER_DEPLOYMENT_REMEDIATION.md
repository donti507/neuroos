# Docker Deployment Remediation Report (Phase 5L Section 4)

- **Root Cause:** Docker Desktop `desktop-linux` VM lacks the host session proxy CA (`HTTP_PROXY=http://127.0.0.1:65413`, `SSL_CERT_FILE=C:\Users\yada7\AppData\Local\Temp\exebox-cert-*.crt`), causing `auth.docker.io` TLS verification to fail (`x509: certificate signed by unknown authority`).
- **Policy:** TLS verification was **not** disabled and insecure registries were **not** configured. Docker builds remain `BLOCKED_BY_EXTERNAL_DEPENDENCY`.
- **Verified Native Fallback:** `deploy/start_neuroos.ps1` and CPU/CUDA FastAPI + React production bundle (`npm run build`) verified cleanly.

# Security and Dependency Audit (`P6A-F07`)

## 1. Dependency & Environment Audit

- `pip_audit` is not installed in the local Python environment, and PyPI/Docker Hub network checks are blocked by the host proxy (`127.0.0.1:65413`).
- Docker Desktop (`desktop-linux` VM) fails to pull base images from `auth.docker.io` due to missing proxy CA certificate (`x509: certificate signed by unknown authority`).
- TLS verification was **never** disabled (`NODE_TLS_REJECT_UNAUTHORIZED` / `REQUESTS_CA_BUNDLE` bypasses were not used).

## 2. Repository Hygiene

- No `.env` files, API secrets, or restricted raw datasets were committed.
- `references/` remains strictly read-only and unmodified.
- Frontend production build (`tsc --noEmit && vite build`) completed cleanly (`1641` modules, `6.77s`).

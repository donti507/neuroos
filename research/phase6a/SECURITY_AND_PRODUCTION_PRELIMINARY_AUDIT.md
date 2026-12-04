# Security and Production Preliminary Audit (Phase 6A)

- **Verified Controls:** `scrypt` password hashing, SHA-256 session/API key storage, RBAC + cross-org `ArtifactVault` isolation (`cross_org_vault_blocked: true`), parameterized SQLite queries (`139,255` rows intact under SQLi probe), HMAC-SHA256 JWT validation, path-traversal blocking, and allowlisted compute/workflow/notebook execution.
- **Gaps (`P6A-F05`, `P6A-F07`):** `pip-audit` not installed locally; Docker Desktop proxy CA (`auth.docker.io` `x509`) unresolved; external penetration test deferred to Phase 6C.

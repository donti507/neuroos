# Security and Privacy Assessment (Phase 5K Track Q)

**Epistemic Status:** `EXPLORATORY` (Internal Security Regression Testing — NOT External Certification)  
**Modules:** [`auth.py`](file:///e:/NeuroOS/src/neuroos/lab/auth.py), [`vault_review.py`](file:///e:/NeuroOS/src/neuroos/lab/vault_review.py), [`workflows.py`](file:///e:/NeuroOS/src/neuroos/lab/workflows.py), [`store.py`](file:///e:/NeuroOS/src/neuroos/compute/store.py)

## Controls Verified (`tests/test_phase5k_lab.py` & `tests/test_phase5j_compute.py`)

- **Password & Token Security:** `hashlib.scrypt` + per-user random salt + SHA-256-hashed sessions/API keys + `hmac.compare_digest`.
- **Access Control & Cross-Org Isolation:** `require_permission` and `ArtifactVault.get_artifact` block unauthorized roles and cross-organization reads (`PermissionError`).
- **Injection & Execution Safety:** Parameterized SQLite queries, `ALLOWED_COMPUTE_OPERATIONS`, `ALLOWED_WORKFLOW_NODES`, restricted `NotebookManager`, `auto_execute=False` on `ExtensionRegistry`, and `resolve_safe_artifact_path` path-traversal rejection.

*Limitation: Internal regression tests do not substitute for an independent external penetration test or security audit.*

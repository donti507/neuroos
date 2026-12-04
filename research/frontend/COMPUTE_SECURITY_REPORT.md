# Compute Security Report (Phase 5J Track N)

**Epistemic Status:** `EXPLORATORY`  
**Modules:** [`models.py`](file:///e:/NeuroOS/src/neuroos/compute/models.py), [`store.py`](file:///e:/NeuroOS/src/neuroos/compute/store.py), [`hpc_cloud.py`](file:///e:/NeuroOS/src/neuroos/compute/hpc_cloud.py)

## Security Controls Verified (`tests/test_phase5j_compute.py`)

1. **Operation Allowlist (`ALLOWED_COMPUTE_OPERATIONS`):** Submitting `"rm -rf /"` raises `PermissionError`; arbitrary shell commands are blocked.
2. **Path Traversal Prevention (`resolve_safe_artifact_path`):** Requests like `"../../etc/passwd"` raise `PermissionError`.
3. **Cancellation Authorization (`cancel_job`):** Non-owner, non-admin actors cannot cancel another researcher's job (`PermissionError`).
4. **Worker Authentication (`verify_worker_hmac`):** Constant-time HMAC-SHA256 verification for remote worker requests.
5. **Audit Trail (`job_audit_log`):** Every state transition records `from_state`, `to_state`, `actor`, `reason`, and `timestamp_utc`.

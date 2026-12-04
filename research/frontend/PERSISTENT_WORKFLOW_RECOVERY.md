# Persistent Workflow Recovery Report (Phase 5J Track J)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`store.py`](file:///e:/NeuroOS/src/neuroos/compute/store.py) (`PersistentComputeStore`)  
**Notebook:** [`22_persistent_workflow_recovery.ipynb`](file:///e:/NeuroOS/notebooks/22_persistent_workflow_recovery.ipynb)

## Persistence & Crash Recovery

- **Storage:** SQLite WAL-mode database (`compute_jobs.db`) with `compute_jobs`, `job_audit_log`, `workers`, `job_checkpoints`, and `budget_ledger`.
- **Idempotency:** Duplicate `idempotency_key` submissions return `duplicate_prevented: True` with the original `job_id`.
- **Checkpointing & Restart Recovery:** `save_checkpoint` writes SHA-256-verified JSON checkpoints; `recover_stale_running_jobs` transitions orphaned `RUNNING` jobs to `RETRY_SCHEDULED` (or `FAILED` when `retry_count >= max_retries`).
- **Verified:** Passed in [`test_phase5j_compute.py`](file:///e:/NeuroOS/tests/test_phase5j_compute.py) and Notebook `22` (`recovered_state: RETRY_SCHEDULED`, `sha256: aef7da4bb49ce8c2`).

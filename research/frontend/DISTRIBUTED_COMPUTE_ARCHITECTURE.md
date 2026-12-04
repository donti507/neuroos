# Distributed Compute Architecture (Phase 5J Track B/C)

**Epistemic Status:** `EXPLORATORY` (Systems & Execution Architecture)  
**Package:** [`src/neuroos/compute/`](file:///e:/NeuroOS/src/neuroos/compute/__init__.py)  
**UI Workspace:** [`ComputeLabWorkspace.tsx`](file:///e:/NeuroOS/frontend/src/components/workspaces/ComputeLabWorkspace.tsx)

## 1. Unified Execution Backends (`ExecutionBackend`)

NeuroCompute defines 7 standardized execution backends in [`models.py`](file:///e:/NeuroOS/src/neuroos/compute/models.py):
- `local_sync_cpu`, `local_async_cpu` (`ThreadPoolExecutor`), `local_cuda` (RTX 5070), `distributed_local_workers` (`ProcessPoolExecutor`) — **Implemented and verified**.
- `remote_worker`, `hpc_slurm`, `cloud_adapter` — **Implemented as opt-in adapters/templates; externally unverified** (never submit or provision without explicit authorization).

## 2. Atomic Job Lifecycle (`VALID_TRANSITIONS`)

```text
CREATED -> VALIDATED -> QUEUED | AWAITING_APPROVAL | BLOCKED_EXTERNAL
QUEUED  -> RUNNING -> COMPLETED | PAUSED | CANCELLED | FAILED | RESOURCE_EXHAUSTED | RETRY_SCHEDULED
```

Every transition is persisted atomically to SQLite (`compute_jobs.db`, WAL mode) and recorded in `job_audit_log`.

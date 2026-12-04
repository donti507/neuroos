"""NeuroCompute universal execution schemas, job lifecycle state machine, and security contracts (Phase 5J Track B/N)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ExecutionBackend(str, Enum):
    LOCAL_SYNC_CPU = "local_sync_cpu"
    LOCAL_ASYNC_CPU = "local_async_cpu"
    LOCAL_CUDA = "local_cuda"
    DISTRIBUTED_LOCAL_WORKERS = "distributed_local_workers"
    REMOTE_WORKER = "remote_worker"
    HPC_SLURM = "hpc_slurm"
    CLOUD_ADAPTER = "cloud_adapter"


class JobState(str, Enum):
    CREATED = "CREATED"
    VALIDATED = "VALIDATED"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    RESOURCE_EXHAUSTED = "RESOURCE_EXHAUSTED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"


TERMINAL_STATES: frozenset[JobState] = frozenset({
    JobState.COMPLETED,
    JobState.CANCELLED,
    JobState.FAILED,
    JobState.RESOURCE_EXHAUSTED,
})

VALID_TRANSITIONS: dict[JobState, frozenset[JobState]] = {
    JobState.CREATED: frozenset({JobState.VALIDATED, JobState.FAILED, JobState.CANCELLED}),
    JobState.VALIDATED: frozenset({
        JobState.QUEUED,
        JobState.AWAITING_APPROVAL,
        JobState.BLOCKED_EXTERNAL,
        JobState.RESOURCE_EXHAUSTED,
        JobState.CANCELLED,
    }),
    JobState.AWAITING_APPROVAL: frozenset({JobState.QUEUED, JobState.CANCELLED}),
    JobState.BLOCKED_EXTERNAL: frozenset({JobState.QUEUED, JobState.CANCELLED, JobState.FAILED}),
    JobState.QUEUED: frozenset({JobState.RUNNING, JobState.PAUSED, JobState.CANCELLED, JobState.RESOURCE_EXHAUSTED}),
    JobState.RUNNING: frozenset({
        JobState.COMPLETED,
        JobState.PAUSED,
        JobState.CANCELLED,
        JobState.FAILED,
        JobState.RESOURCE_EXHAUSTED,
        JobState.RETRY_SCHEDULED,
    }),
    JobState.PAUSED: frozenset({JobState.QUEUED, JobState.RUNNING, JobState.CANCELLED}),
    JobState.RETRY_SCHEDULED: frozenset({JobState.QUEUED, JobState.RUNNING, JobState.FAILED, JobState.CANCELLED}),
    JobState.COMPLETED: frozenset(),
    JobState.CANCELLED: frozenset(),
    JobState.FAILED: frozenset({JobState.RETRY_SCHEDULED}),
    JobState.RESOURCE_EXHAUSTED: frozenset({JobState.RETRY_SCHEDULED}),
}

ALLOWED_COMPUTE_OPERATIONS: frozenset[str] = frozenset({
    "biophys_simulate",
    "multispecies_simulate",
    "parameter_sweep",
    "perturbation_sweep",
    "monte_carlo",
    "partitioned_simulate",
    "gpu_batch_simulate",
})


class ResourceRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cpu_cores: int = Field(1, ge=1, le=128)
    ram_mb: float = Field(512.0, gt=0.0, le=524288.0)
    vram_mb: float = Field(0.0, ge=0.0, le=131072.0)
    requires_gpu: bool = False
    estimated_runtime_s: float = Field(1.0, gt=0.0)
    deadline_s: float | None = Field(None, gt=0.0)


class BudgetConstraint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_cpu_hours: float = Field(10.0, gt=0.0)
    max_gpu_hours: float = Field(2.0, ge=0.0)
    max_wall_clock_s: float = Field(3600.0, gt=0.0)
    max_memory_mb: float = Field(16384.0, gt=0.0)
    max_concurrent_jobs: int = Field(8, ge=1, le=128)
    max_cost_usd: float | None = Field(None, ge=0.0)


class JobSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: str
    payload: dict[str, Any] = Field(default_factory=dict)
    backend: ExecutionBackend = ExecutionBackend.LOCAL_ASYNC_CPU
    owner: str = "local_researcher"
    role: Literal["researcher", "admin", "worker"] = "researcher"
    priority: int = Field(5, ge=1, le=10)
    depends_on: list[str] = Field(default_factory=list)
    idempotency_key: str | None = None
    dataset_version: str = "fafb"
    max_retries: int = Field(1, ge=0, le=5)
    timeout_s: float = Field(300.0, gt=0.0, le=86400.0)
    requires_approval: bool = False
    approved: bool = True
    resources: ResourceRequirements = Field(default_factory=ResourceRequirements)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

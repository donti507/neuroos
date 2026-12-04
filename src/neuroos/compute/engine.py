"""NeuroCompute distributed local worker and async execution engine (Phase 5J Track C)."""

from __future__ import annotations

import os
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from neuroos.biophys import SimulationConfig, run_biological_simulation
from neuroos.compute.budget import NeuroBudgetEngine
from neuroos.compute.models import ExecutionBackend, JobSpec, JobState
from neuroos.compute.store import PersistentComputeStore


def _worker_exec_task(task: dict[str, Any]) -> dict[str, Any]:
    """Top-level picklable worker function for ProcessPoolExecutor multiprocessing."""
    op = task["operation"]
    payload = dict(task.get("payload", {}))
    if op == "biophys_simulate":
        cfg = SimulationConfig(**payload)
        return run_biological_simulation(cfg)
    if op == "multispecies_simulate":
        from neuroos.multispecies import load_species_dataset, run_multispecies_simulation

        ds_id = str(payload.pop("dataset_id", "fafb"))
        uc = load_species_dataset(ds_id, references_dir=payload.pop("references_dir", "references"))
        return run_multispecies_simulation(uc, **payload)
    raise ValueError(f"Unsupported worker operation: {op!r}")


class NeuroComputeEngine:
    """Unified execution engine supporting sync CPU, async CPU, CUDA, and multiprocessing workers."""

    def __init__(
        self,
        store: PersistentComputeStore,
        *,
        budget: NeuroBudgetEngine | None = None,
        max_threads: int = 4,
        max_processes: int = 4,
    ) -> None:
        self.store = store
        self.budget = budget or NeuroBudgetEngine(store)
        self._thread_pool = ThreadPoolExecutor(max_workers=max_threads, thread_name_prefix="neurocompute-thr")
        self._max_processes = max(1, min(max_processes, os.cpu_count() or 2))
        self.store.register_worker(
            "local-main-process",
            "local_cpu_cuda",
            {"cpu_cores": os.cpu_count() or 1, "pid": os.getpid()},
        )

    def submit_and_run(self, spec: JobSpec, *, actor: str = "api") -> dict[str, Any]:
        """Submit a job, enforce budget & dependency gates, and execute on the selected backend."""
        running_cnt = len(self.store.list_jobs(state=JobState.RUNNING.value, limit=200))
        self.budget.check_admission(spec.resources, active_jobs=running_cnt)
        job = self.store.create_job(spec, actor=actor)
        if job.get("duplicate_prevented"):
            return job
        if job["state"] == JobState.AWAITING_APPROVAL.value:
            return job
        if not self.store.are_dependencies_satisfied(job["job_id"]):
            return job

        if spec.backend == ExecutionBackend.LOCAL_ASYNC_CPU:
            self._thread_pool.submit(self._execute_job_sync, job["job_id"], spec)
            return self.store.get_job(job["job_id"])
        return self._execute_job_sync(job["job_id"], spec)

    def _execute_job_sync(self, job_id: str, spec: JobSpec) -> dict[str, Any]:
        self.store.transition_job(job_id, JobState.RUNNING, actor="compute_engine", worker_id="local-main-process")
        t0 = time.perf_counter()
        try:
            op = spec.operation
            payload = dict(spec.payload)
            if op in {"biophys_simulate", "multispecies_simulate"}:
                if spec.backend == ExecutionBackend.LOCAL_CUDA and op == "biophys_simulate":
                    payload["device"] = "cuda"
                res = _worker_exec_task({"operation": op, "payload": payload})
            elif op in {"parameter_sweep", "perturbation_sweep", "monte_carlo"}:
                items = list(payload.get("items", []))
                if not items:
                    raise ValueError(f"{op} requires non-empty 'items' list")
                res = self._run_parallel_items(job_id, items, use_processes=(spec.backend == ExecutionBackend.DISTRIBUTED_LOCAL_WORKERS))
            elif op == "partitioned_simulate":
                from neuroos.compute.gpu_opt import run_partitioned_simulation

                res = run_partitioned_simulation(**payload)
            elif op == "gpu_batch_simulate":
                from neuroos.compute.gpu_opt import run_gpu_batched_simulation

                res = run_gpu_batched_simulation(**payload)
            else:
                raise PermissionError(f"Blocked operation: {op}")

            elapsed = time.perf_counter() - t0
            self.store.record_budget_usage(
                job_id=job_id,
                cpu_hours=0.0 if spec.resources.requires_gpu else elapsed / 3600.0,
                gpu_hours=(elapsed / 3600.0) if spec.resources.requires_gpu else 0.0,
                wall_clock_s=elapsed,
                failed=False,
            )
            return self.store.transition_job(
                job_id,
                JobState.COMPLETED,
                actor="compute_engine",
                reason="execution_succeeded",
                result=res,
                runtime_s=round(elapsed, 4),
            )
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            self.store.record_budget_usage(
                job_id=job_id,
                cpu_hours=elapsed / 3600.0,
                gpu_hours=0.0,
                wall_clock_s=elapsed,
                failed=True,
            )
            return self.store.transition_job(
                job_id,
                JobState.FAILED,
                actor="compute_engine",
                reason="execution_error",
                error={"type": type(exc).__name__, "message": str(exc)},
                runtime_s=round(elapsed, 4),
            )

    def _run_parallel_items(self, job_id: str, items: list[dict[str, Any]], *, use_processes: bool) -> dict[str, Any]:
        results: list[dict[str, Any]] = [{} for _ in items]
        if use_processes and len(items) > 1:
            workers = min(self._max_processes, len(items))
            self.store.register_worker(f"mp-pool-{workers}", "distributed_local_workers", {"workers": workers})
            with ProcessPoolExecutor(max_workers=workers) as pool:
                fut_map = {pool.submit(_worker_exec_task, item): idx for idx, item in enumerate(items)}
                done_cnt = 0
                for fut in as_completed(fut_map):
                    idx = fut_map[fut]
                    results[idx] = fut.result()
                    done_cnt += 1
                    if done_cnt % max(1, len(items) // 2) == 0:
                        self.store.save_checkpoint(job_id, done_cnt, {"completed_indices": done_cnt, "total": len(items)})
        else:
            for idx, item in enumerate(items):
                results[idx] = _worker_exec_task(item)
        return {"n_items": len(items), "used_multiprocessing": bool(use_processes and len(items) > 1), "results": results}

    def shutdown(self) -> None:
        self._thread_pool.shutdown(wait=True)

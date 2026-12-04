"""NeuroScheduler intelligent resource-aware CPU/GPU and queue scheduler (Phase 5J Track D)."""

from __future__ import annotations

from typing import Any

import psutil


def _cuda_status() -> tuple[bool, float]:
    try:
        import torch

        if not torch.cuda.is_available():
            return False, 0.0
        free_b, _ = torch.cuda.mem_get_info(0)
        return True, float(free_b / (1024 * 1024))
    except Exception:
        return False, 0.0


class NeuroScheduler:
    """Resource-aware, priority + deadline + memory-aware scheduler with CPU fallback."""

    def __init__(self, *, max_concurrent_jobs: int = 8) -> None:
        self.max_concurrent_jobs = max_concurrent_jobs

    def evaluate_job(
        self,
        *,
        n_neurons: int,
        n_edges: int,
        model_type: str = "lif",
        solver: str = "euler",
        dt_ms: float = 0.5,
        duration_ms: float = 100.0,
        precision: str = "float64",
        max_record_neurons: int = 32,
        queue_length: int = 0,
        batch_size: int = 1,
        priority: int = 5,
        deadline_s: float | None = None,
        force_device: str | None = None,
    ) -> dict[str, Any]:
        n_steps = max(1, int(round(duration_ms / max(dt_ms, 1e-4))))
        bytes_per_float = 8 if precision == "float64" else 4
        sparsity = 1.0 - (n_edges / max(1, n_neurons * n_neurons))

        # Memory estimates (MB)
        state_mb = (n_neurons * batch_size * 8 * bytes_per_float) / (1024 * 1024)
        sparse_mb = (n_edges * (bytes_per_float + 8)) / (1024 * 1024)
        trace_mb = (min(n_neurons, max_record_neurons) * batch_size * n_steps * bytes_per_float) / (1024 * 1024)
        est_cpu_ram_mb = round(state_mb + sparse_mb + trace_mb + 64.0, 3)
        est_gpu_vram_mb = round((state_mb + sparse_mb + trace_mb) * 1.25 + 32.0, 3)

        # Runtime & transfer estimates (ms)
        model_mult = {"rate": 0.6, "lif": 1.0, "adex": 1.4, "izhikevich": 1.3, "hodgkin_huxley": 3.5}.get(model_type, 1.0)
        solver_mult = {"euler": 1.0, "exp_euler": 1.15, "rk4": 3.8}.get(solver, 1.0)
        work_units = max(1.0, (n_neurons * batch_size + n_edges * batch_size * 0.5) * n_steps * model_mult * solver_mult)

        est_cpu_ms = round(work_units * 2.5e-4 + 1.5, 3)
        transfer_overhead_ms = round(12.0 + sparse_mb * 0.4 + state_mb * 0.2, 3)
        est_gpu_ms = round(work_units * 3.5e-5 + transfer_overhead_ms + queue_length * 2.0, 3)
        uncertainty_ms = round(0.15 * min(est_cpu_ms, est_gpu_ms), 3)

        cuda_ok, free_vram_mb = _cuda_status()
        avail_ram_mb = float(psutil.virtual_memory().available / (1024 * 1024))

        reasons: list[str] = []
        if force_device in {"cpu", "cuda"}:
            selected = force_device
            if selected == "cuda" and not cuda_ok:
                selected = "cpu"
                reasons.append("CUDA requested but unavailable; fell back to CPU.")
            else:
                reasons.append(f"Explicit device override: {selected}.")
        elif not cuda_ok:
            selected = "cpu"
            reasons.append("CUDA unavailable; CPU selected.")
        elif est_gpu_vram_mb > free_vram_mb * 0.85:
            selected = "cpu"
            reasons.append(f"Estimated VRAM ({est_gpu_vram_mb:.1f} MB) exceeds 85% of free VRAM ({free_vram_mb:.1f} MB); CPU fallback.")
        elif est_gpu_ms < est_cpu_ms and (n_neurons * batch_size) >= 4000:
            selected = "cuda"
            reasons.append(
                f"Workload ({n_neurons * batch_size} neuron-instances) crosses GPU transfer overhead ({transfer_overhead_ms:.1f} ms)."
            )
        else:
            selected = "cpu"
            reasons.append(
                f"CPU faster or lower overhead for {n_neurons * batch_size} neuron-instances ({est_cpu_ms:.1f} ms vs GPU {est_gpu_ms:.1f} ms)."
            )

        deadline_feasible = True if deadline_s is None else (min(est_cpu_ms, est_gpu_ms) / 1000.0 <= deadline_s)
        admissible = est_cpu_ram_mb < avail_ram_mb * 0.9

        return {
            "recommended_device": selected,
            "admissible": admissible,
            "deadline_feasible": deadline_feasible,
            "cuda_available": cuda_ok,
            "free_vram_mb": round(free_vram_mb, 2),
            "available_ram_mb": round(avail_ram_mb, 2),
            "estimated_cpu_ram_mb": est_cpu_ram_mb,
            "estimated_gpu_vram_mb": est_gpu_vram_mb,
            "gpu_transfer_overhead_ms": transfer_overhead_ms,
            "estimated_cpu_ms": est_cpu_ms,
            "estimated_gpu_ms": est_gpu_ms,
            "runtime_uncertainty_ms": uncertainty_ms,
            "sparsity": round(sparsity, 6),
            "priority": priority,
            "reasons": reasons,
        }

    def order_queue(self, jobs: list[dict[str, Any]], *, completed_ids: set[str] | None = None) -> list[dict[str, Any]]:
        """Order queued jobs by dependency readiness, priority, deadline, and fair-share owner count."""
        done = completed_ids or set()
        owner_counts: dict[str, int] = {}
        ready: list[tuple[tuple[int, float, int, str], dict[str, Any]]] = []
        blocked: list[dict[str, Any]] = []
        for j in jobs:
            deps = set(j.get("depends_on", []))
            if not deps.issubset(done):
                blocked.append(j)
                continue
            owner = str(j.get("owner", "default"))
            owner_counts[owner] = owner_counts.get(owner, 0) + 1
            prio = int(j.get("priority", 5))
            deadline = float(j.get("deadline_s") or 1e9)
            key = (-prio, deadline, owner_counts[owner], str(j.get("created_at_utc", "")))
            ready.append((key, j))
        ready.sort(key=lambda x: x[0])
        return [j for _, j in ready] + blocked

    def compare_schedulers(self, workloads: list[dict[str, Any]]) -> dict[str, Any]:
        """Compare intelligent scheduling vs FIFO and static-CPU baselines over mixed workloads."""
        fifo_total_ms = 0.0
        static_cpu_ms = 0.0
        intelligent_ms = 0.0
        cuda_count = 0
        cpu_count = 0
        for idx, w in enumerate(workloads):
            ev = self.evaluate_job(
                n_neurons=int(w.get("n_neurons", 500)),
                n_edges=int(w.get("n_edges", 2500)),
                duration_ms=float(w.get("duration_ms", 100.0)),
                batch_size=int(w.get("batch_size", 1)),
                queue_length=idx,
                priority=int(w.get("priority", 5)),
            )
            static_cpu_ms += ev["estimated_cpu_ms"]
            fifo_total_ms += ev["estimated_gpu_ms"] if ev["cuda_available"] else ev["estimated_cpu_ms"]
            if ev["recommended_device"] == "cuda":
                intelligent_ms += ev["estimated_gpu_ms"]
                cuda_count += 1
            else:
                intelligent_ms += ev["estimated_cpu_ms"]
                cpu_count += 1
        return {
            "n_workloads": len(workloads),
            "intelligent_est_ms": round(intelligent_ms, 3),
            "static_cpu_est_ms": round(static_cpu_ms, 3),
            "static_gpu_fifo_est_ms": round(fifo_total_ms, 3),
            "device_counts": {"cpu": cpu_count, "cuda": cuda_count},
            "note": "Estimates depend on hardware state and workload mix; never generalize one benchmark universally.",
        }

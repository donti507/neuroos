"""NeuroMonitor live CPU, RAM, CUDA VRAM, queue, and budget observability (Phase 5J Track L)."""

from __future__ import annotations

from typing import Any

import psutil

from neuroos.compute.budget import NeuroBudgetEngine
from neuroos.compute.models import JobState
from neuroos.compute.storage import ScientificStorageManager
from neuroos.compute.store import PersistentComputeStore


class ComputeMonitor:
    """Collects genuine system, GPU, queue, storage, and budget metrics without fabrication."""

    def __init__(
        self,
        store: PersistentComputeStore,
        budget: NeuroBudgetEngine,
        storage: ScientificStorageManager,
    ) -> None:
        self.store = store
        self.budget = budget
        self.storage = storage

    def snapshot(self) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        cpu_pct = float(psutil.cpu_percent(interval=0.05))

        gpu_info: dict[str, Any] = {
            "cuda_available": False,
            "device_name": "unavailable",
            "vram_allocated_mb": None,
            "vram_reserved_mb": None,
            "vram_total_mb": None,
            "gpu_core_utilization_pct": "unavailable",
        }
        try:
            import torch

            if torch.cuda.is_available():
                props = torch.cuda.get_device_properties(0)
                gpu_info = {
                    "cuda_available": True,
                    "device_name": torch.cuda.get_device_name(0),
                    "vram_allocated_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 3),
                    "vram_reserved_mb": round(torch.cuda.memory_reserved(0) / (1024 * 1024), 3),
                    "vram_total_mb": round(props.total_memory / (1024 * 1024), 2),
                    "gpu_core_utilization_pct": "unavailable_without_nvml",
                }
        except Exception:
            pass

        all_jobs = self.store.list_jobs(limit=500)
        counts = {s.value: 0 for s in JobState}
        runtimes = []
        for j in all_jobs:
            counts[j["state"]] = counts.get(j["state"], 0) + 1
            if j.get("runtime_s") is not None:
                runtimes.append(float(j["runtime_s"]))

        return {
            "system": {
                "cpu_percent": round(cpu_pct, 2),
                "cpu_count_logical": psutil.cpu_count(logical=True),
                "ram_used_mb": round(vm.used / (1024 * 1024), 2),
                "ram_available_mb": round(vm.available / (1024 * 1024), 2),
                "ram_total_mb": round(vm.total / (1024 * 1024), 2),
            },
            "gpu": gpu_info,
            "queue": {
                "total_jobs": len(all_jobs),
                "by_state": counts,
                "mean_runtime_s": round(sum(runtimes) / len(runtimes), 4) if runtimes else None,
            },
            "workers": self.store.list_workers(),
            "budget": self.budget.utilization_report(),
            "storage": self.storage.storage_stats(),
        }

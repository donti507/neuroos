"""Track I: Intelligent CPU vs RTX 5070 CUDA resource selection & warm/cold benchmarking."""

from __future__ import annotations

import statistics
import time
from typing import Any

import torch

from neuroos.biophys.models import SimulationConfig, estimate_simulation_resources
from neuroos.biophys.engine import run_biological_simulation


def recommend_compute_device(
    *,
    n_neurons: int,
    n_edges: int,
    model_type: str = "lif",
    duration_ms: float = 100.0,
    dt_ms: float = 0.5,
    precision: str = "float32",
    batch_size: int = 1,
) -> dict[str, Any]:
    """Select CPU vs CUDA using Phase 5G empirical crossover evidence and VRAM safety limits."""
    try:
        cuda_ok = bool(torch.cuda.is_available())
        gpu_name = torch.cuda.get_device_name(0) if cuda_ok else None
    except Exception:
        cuda_ok = False
        gpu_name = None
    n_steps = max(1, int(round(duration_ms / dt_ms)))
    est = estimate_simulation_resources(
        n_neurons=n_neurons,
        n_edges=n_edges,
        n_steps=n_steps,
        delay_steps=2,
        precision=precision,
    )

    if model_type == "hodgkin_huxley":
        rec = "cpu"
        reason = "Hodgkin-Huxley RK4 solver runs on the CPU reference implementation."
    elif not cuda_ok:
        rec = "cpu"
        reason = "CUDA not available; falling back gracefully to CPU."
    elif not est["fits_rtx5070_8gb"]:
        rec = "cpu"
        reason = f"Estimated memory ({est['estimated_memory_mb']} MB) exceeds RTX 5070 safe VRAM budget."
    elif n_neurons * batch_size >= 10000:
        rec = "cuda"
        reason = (
            f"Effective workload N*batch={n_neurons * batch_size} >= 10,000 crossover observed in Phase 5G benchmarks "
            "(CUDA faster at 50k-139k neurons)."
        )
    else:
        rec = "cpu"
        reason = (
            f"Small/medium network (N*batch={n_neurons * batch_size} < 10,000): CPU avoids CUDA sparse-tensor "
            "launch/transfer overhead (Phase 5G: 4.97 ms CPU vs 48.78 ms CUDA at N=433)."
        )

    return {
        "recommended_device": rec,
        "cuda_available": cuda_ok,
        "gpu_name": gpu_name,
        "resource_estimate": est,
        "rationale": reason,
    }


def benchmark_cpu_vs_gpu_repeated(
    *,
    n_neurons: int = 433,
    duration_ms: float = 20.0,
    n_repeats: int = 3,
) -> dict[str, Any]:
    """Run repeated CPU and CUDA measurements reporting cold start and warm mean/std."""
    devices = ["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]
    summary: dict[str, Any] = {}
    for dev in devices:
        times: list[float] = []
        for r in range(n_repeats):
            cfg = SimulationConfig(
                n_neurons=n_neurons,
                model_type="lif",
                solver="exp_euler",
                dt_ms=0.5,
                duration_ms=duration_ms,
                precision="float32",
                device=dev,  # type: ignore[arg-type]
                seed=r,
            )
            t0 = time.perf_counter()
            run_biological_simulation(cfg)
            times.append(round((time.perf_counter() - t0) * 1000.0, 2))
        warm = times[1:] if len(times) > 1 else times
        summary[dev] = {
            "cold_ms": times[0],
            "warm_mean_ms": round(statistics.mean(warm), 2),
            "warm_std_ms": round(statistics.stdev(warm), 2) if len(warm) > 1 else 0.0,
            "all_ms": times,
        }
    rec = recommend_compute_device(n_neurons=n_neurons, n_edges=n_neurons * 10, duration_ms=duration_ms)
    return {"n_neurons": n_neurons, "n_repeats": n_repeats, "timings": summary, "recommendation": rec}

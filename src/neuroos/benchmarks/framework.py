"""Scientific benchmark framework, competitor comparison, and 20-step unified workflow (Sections 7 & 8)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np

from neuroos.biophys import SimulationConfig, run_biological_simulation
from neuroos.compute import run_gpu_batched_simulation
from neuroos.lab.ecosystem import run_unified_research_workflow

COMPETITOR_CAPABILITY_MATRIX: list[dict[str, Any]] = [
    {"tool": "Brian2", "focus": "Spiking neural networks (code-gen)", "connectome_native": False, "multi_species_provenance": False, "gpu_spmm_builtin": "Via Brian2CUDA"},
    {"tool": "NEST", "focus": "Large-scale point-neuron HPC", "connectome_native": False, "multi_species_provenance": False, "gpu_spmm_builtin": "NEST GPU"},
    {"tool": "NEURON", "focus": "Multi-compartmental biophysics", "connectome_native": False, "multi_species_provenance": False, "gpu_spmm_builtin": "CoreNEURON"},
    {"tool": "FlyBrainLab / navis / neuPrint", "focus": "Drosophila connectome queries & rendering", "connectome_native": True, "multi_species_provenance": False, "gpu_spmm_builtin": False},
    {"tool": "NeuroOS (Phase 5L)", "focus": "Connectome-to-simulation + epistemic audit + lab workflow", "connectome_native": True, "multi_species_provenance": True, "gpu_spmm_builtin": "PyTorch CSR/COO"},
]


def run_scientific_benchmark_suite(
    *,
    n_repeats: int = 3,
    references_dir: str | Path = "references",
) -> dict[str, Any]:
    """Run repeated-trial benchmarks with fixed seeds and mean +/- std reporting."""
    wb_db = Path(references_dir).parent / "data" / "whole_brain" / "fafb_783" / "wb_index.db"
    wb_latencies_ms: list[float] = []
    if wb_db.exists():
        import sqlite3

        with sqlite3.connect(str(wb_db)) as conn:
            for _ in range(n_repeats):
                t0 = time.perf_counter()
                conn.execute("SELECT * FROM wb_neurons WHERE cell_type LIKE ? LIMIT 50", ("%EPG%",)).fetchall()
                wb_latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    cpu_times_ms: list[float] = []
    for r in range(n_repeats):
        t0 = time.perf_counter()
        run_biological_simulation(SimulationConfig(n_neurons=433, duration_ms=50.0, device="cpu", seed=r))
        cpu_times_ms.append((time.perf_counter() - t0) * 1000.0)

    gpu_times_ms: list[float] = []
    gpu_vram_mb: list[float] = []
    for r in range(n_repeats):
        res = run_gpu_batched_simulation(n_neurons=10000, batch_size=4, duration_ms=20.0, device="auto", seed=r)
        gpu_times_ms.append(float(res["wall_ms"]))
        gpu_vram_mb.append(float(res["peak_vram_allocated_mb"]))

    def _stats(vals: list[float]) -> dict[str, float] | None:
        if not vals:
            return None
        arr = np.asarray(vals, dtype=np.float64)
        return {"mean": round(float(np.mean(arr)), 3), "std": round(float(np.std(arr)), 3), "min": round(float(np.min(arr)), 3), "max": round(float(np.max(arr)), 3)}

    return {
        "n_repeats": n_repeats,
        "wb_index_search_ms": _stats(wb_latencies_ms),
        "cpu_433_lif_ms": _stats(cpu_times_ms),
        "batched_10k_x4_ms": _stats(gpu_times_ms),
        "batched_10k_x4_vram_mb": _stats(gpu_vram_mb),
    }


def run_20_step_unified_workflow(
    workspace_dir: str | Path,
    *,
    references_dir: str | Path = "references",
) -> dict[str, Any]:
    """Execute the 20-step cross-module integration workflow over genuine FAFB data."""
    from neuroos.api.contracts import NeuroOSBackend, SimulationRequest

    backend = NeuroOSBackend(references_dir)
    twin = backend.run_twin(SimulationRequest(version="fafb", steps=40, seed=0))
    trust = backend.run_trust("fafb", "mcns", s=0.02)
    proof = backend.run_proof("fafb", release_b="fafb_buhmann", seed=0)
    repro = backend.run_reproduce()
    lab_res = run_unified_research_workflow(workspace_dir, references_dir=references_dir)
    return {
        "unified_lab": lab_res,
        "twin_error_40": twin["error_40"],
        "trust_wiring_map_distance": trust["wiring_map_distance"],
        "proof_top_ranked": len(proof["top_edges"]),
        "reproduce_parity_passed": bool(repro["parity"]["passed"]),
        "epistemic_note": "Combines ESTABLISHED_V2 parity with EXPLORATORY / IN_SILICO_CAUSAL workflows.",
    }

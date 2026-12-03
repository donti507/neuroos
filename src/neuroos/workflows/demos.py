"""Track B multi-parameter sweeps and Track H integrated research demonstrations."""

from __future__ import annotations

from typing import Any

import numpy as np

from neuroos.api.contracts import NeuroOSBackend, SimulationRequest
from neuroos.core.contracts import EpistemicStatus
from neuroos.experiment.design import exact_fly_sign_flip, tost_equivalence_ci


def run_parameter_sweep(
    backend: NeuroOSBackend,
    *,
    versions: list[str],
    scales: list[float],
    seeds: list[int],
    steps: int = 40,
    n_headings: int = 16,
    device: str = "auto",
    max_budget_runs: int = 24,
) -> dict[str, Any]:
    """Execute a bounded parameter sweep while strictly isolating reconstructions and seeds."""
    total = len(versions) * len(scales) * len(seeds)
    if total == 0:
        raise ValueError("Sweep grid must be non-empty")
    if total > max_budget_runs:
        raise ValueError(f"Sweep requires {total} runs, exceeding max_budget_runs={max_budget_runs}")

    runs: list[dict[str, Any]] = []
    by_reconstruction: dict[str, list[dict[str, Any]]] = {v: [] for v in versions}
    for version in versions:
        for scale in scales:
            for seed in seeds:
                res = backend.run_twin(
                    SimulationRequest(
                        version=version,
                        steps=steps,
                        scale=scale,
                        seed=seed,
                        n_headings=n_headings,
                    )
                )
                row = {
                    "version": version,
                    "scale": scale,
                    "seed": seed,
                    "steps": steps,
                    "error_40": res["error_40"],
                    "bump_lost_fraction": res["bump_lost_fraction"],
                    "device_used": res.get("device_used", device),
                }
                runs.append(row)
                by_reconstruction[version].append(row)

    summary_by_reconstruction = {
        v: {
            "n_runs": len(rows),
            "mean_error_40": float(np.mean([r["error_40"] for r in rows])),
            "max_bump_lost": float(np.max([r["bump_lost_fraction"] for r in rows])),
            "independence_warning": "Seeds within a reconstruction are NOT independent biological animals.",
        }
        for v, rows in by_reconstruction.items()
    }
    return {
        "total_runs": len(runs),
        "separate_by_reconstruction": True,
        "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
        "summary_by_reconstruction": summary_by_reconstruction,
        "runs": runs,
    }


def run_demonstration(backend: NeuroOSBackend, demo_id: str) -> dict[str, Any]:
    """Execute one of the four integrated Track H research demonstrations."""
    if demo_id == "reproduce_chessfly":
        rep = backend.run_reproduce()
        parity = rep["parity"]
        twin = backend.run_twin(SimulationRequest(version="fafb", steps=40, n_headings=16, seed=0))
        return {
            "demo_id": demo_id,
            "title": "Reproduce ChessFly Compass-Circuit Experiments",
            "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
            "parity": parity,
            "fafb_baseline": {
                "error_40": twin["error_40"],
                "bump_lost_fraction": twin["bump_lost_fraction"],
                "bump_lost_definition": twin["bump_lost_definition"],
            },
        }
    if demo_id == "compare_reconstructions":
        trust = backend.run_trust("fafb", "mcns", s=0.02)
        twin_fafb = backend.run_twin(SimulationRequest(version="fafb", steps=40, n_headings=16))
        twin_mcns = backend.run_twin(SimulationRequest(version="mcns", steps=40, n_headings=16))
        return {
            "demo_id": demo_id,
            "title": "Compare Two Connectome Reconstructions (FAFB vs mCNS)",
            "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
            "wiring_map_distance": trust["wiring_map_distance"],
            "m1_z_theta_mean": trust["m1_z_theta_mean"],
            "fafb_error_40": twin_fafb["error_40"],
            "mcns_error_40": twin_mcns["error_40"],
        }
    if demo_id == "prioritize_proofreading":
        proof = backend.run_proof("fafb", release_b="fafb_buhmann")
        return {
            "demo_id": demo_id,
            "title": "Identify Functionally Sensitive Connections & Prioritize Proofreading",
            "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
            "top_edges": proof["top_edges"][:5],
            "release_diff": proof["release_diff"],
        }
    if demo_id == "controlled_intervention":
        causal = backend.run_causal("fafb", target_prefix="Delta7")
        stats = {
            "sign_flip": exact_fly_sign_flip(np.array([4.2, 3.8, 5.1, 4.7])),
            "tost": tost_equivalence_ci(np.array([4.2, 3.8, 5.1, 4.7]), margin=15.0),
        }
        return {
            "demo_id": demo_id,
            "title": "Controlled In-Silico Intervention Study (Delta7 vs Random Controls)",
            "epistemic_tag": EpistemicStatus.IN_SILICO_CAUSAL.value,
            "causal": causal,
            "fix_b_reference_stats": stats,
        }
    raise KeyError(f"Unknown demonstration id: {demo_id!r}")

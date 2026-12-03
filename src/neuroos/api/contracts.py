"""Stable backend API facade and execution contracts for all six NeuroOS modules."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from neuroos.causal.mechanisms import run_silencing_intervention
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.core.contracts import EpistemicStatus
from neuroos.experiment.design import (
    design_next_experiment,
    exact_animal_label_permutation,
    exact_fly_sign_flip,
    tost_equivalence_ci,
)
from neuroos.proof.prioritizer import audit_release_diff, score_synapse_drift_sensitivity
from neuroos.reproduce.manifest import create_manifest, verify_reference_parity
from neuroos.trust.distances import depth_matched_distance, wiring_map_distance
from neuroos.trust.exploratory_extensions import (
    m1_finite_time_growth,
    m5_mode_resolved_drift,
    non_normal_diagnostics,
)
from neuroos.trust.slow_subspace import predict_slow_subspace_drift
from neuroos.twin.dandi import load_dandi_000289_reference_tables
from neuroos.twin.simulator import bump_lost_vs_settled_ring, settle_ring, simulate_hold, transplant_params


@dataclass(frozen=True)
class SimulationRequest:
    version: str
    target_version: str | None = None
    seed: int = 0
    noise_level: float = 0.0
    steps: int = 40
    scale: float = 1.0
    use_sparse: bool = True
    n_headings: int = 16

    def __post_init__(self) -> None:
        if self.steps <= 5:
            raise ValueError(f"steps must exceed cue_steps (5), got {self.steps}")
        if self.n_headings < 4:
            raise ValueError(f"n_headings must be >= 4, got {self.n_headings}")
        if self.scale <= 0:
            raise ValueError(f"scale must be positive, got {self.scale}")


class NeuroOSBackend:
    """Unified, stateless Python backend API across all six NeuroOS computational modules."""

    def __init__(self, references_dir: str | Path = "references") -> None:
        self.references_dir = Path(references_dir)
        self.adapter = ChessFlyZipAdapter(self.references_dir)
        self._graph_cache: dict[str, Any] = {}
        self._params_cache: dict[tuple[str, int, float], Any] = {}

    def _load_graph(self, version: str) -> Any:
        if version not in self._graph_cache:
            self._graph_cache[version] = self.adapter.load_graph(version)
        return self._graph_cache[version]

    def _load_params(self, version: str, seed: int, noise_level: float) -> Any:
        key = (version, seed, float(noise_level))
        if key not in self._params_cache:
            self._params_cache[key] = self.adapter.load_stage4d_params(version, seed=seed, noise_level=noise_level)
        return self._params_cache[key]

    def run_twin(self, req: SimulationRequest) -> dict[str, Any]:
        g_src = self._load_graph(req.version)
        params = self._load_params(req.version, req.seed, req.noise_level)
        headings = np.linspace(-np.pi, np.pi, req.n_headings, endpoint=False)
        if req.target_version and req.target_version != req.version:
            g_tgt = self._load_graph(req.target_version)
            m = self.adapter.load_transplant_map(req.version, req.target_version)
            params = transplant_params(params, m)
            g_run = g_tgt
        else:
            g_run = g_src
        W0 = g_run.signed_normalized_matrix()
        masks = g_run.family_masks()
        sim = simulate_hold(
            W0,
            masks,
            params,
            headings,
            steps=req.steps,
            scale=req.scale,
            use_sparse=req.use_sparse,
        )
        W_eff = W0 * (req.scale * np.exp(params.g)[:, None])
        ring, _, _ = settle_ring(W_eff, masks, params, n_headings=req.n_headings)
        lost_ring = bump_lost_vs_settled_ring(ring, W_eff, masks, params, horizon=req.steps)
        readout_flag = sim.readout_amp_ratio_flag if sim.readout_amp_ratio_flag is not None else sim.bump_lost_mask
        return {
            "error_40": sim.error_40,
            "error_200": sim.error_200,
            "bump_lost_fraction": float(lost_ring.mean()),
            "bump_lost_definition": "epg_norm_vs_settled_ring",
            "readout_amp_ratio_flag_fraction": float(readout_flag.mean()),
            "epistemic_tag": sim.epistemic_tag.value,
        }

    def run_trust(self, source: str, target: str, s: float = 0.02, seed: int = 0) -> dict[str, Any]:
        g_src = self._load_graph(source)
        g_tgt = self._load_graph(target)
        mcns = self._load_graph("mcns")
        p = self._load_params(source, seed=seed, noise_level=0.0)
        m = self.adapter.load_target_in_source_order(source, target)

        W_base = g_src.signed_normalized_matrix() * np.exp(p.g)[:, None]
        W_tgt = g_tgt.signed_normalized_matrix()[np.ix_(m, m)] * np.exp(p.g)[:, None]
        W_pert = W_base + s * (W_tgt - W_base)
        ring, theta, _ = settle_ring(W_base, g_src.family_masks(), p, n_headings=32)

        h1 = predict_slow_subspace_drift(ring, theta, W_base, W_pert, g_src.family_masks()["EPG"], p.R, p.r)
        m1 = m1_finite_time_growth(ring, W_base, W_pert, horizon_steps=200)
        m5 = m5_mode_resolved_drift(ring, theta, W_base, W_pert, g_src.family_masks()["EPG"], p.R, p.r)
        return {
            "wiring_map_distance": wiring_map_distance(g_src, g_tgt, reference=mcns),
            "h1_valid": h1["valid"],
            "m1_z_theta_mean": float(np.mean(m1["z_theta"])),
            "m5_regimes": m5["regimes_observed"],
            "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
        }

    def run_causal(self, version: str, target_prefix: str = "Delta7", seed: int = 0) -> dict[str, Any]:
        g = self._load_graph(version)
        p = self._load_params(version, seed=seed, noise_level=0.0)
        return run_silencing_intervention(g, p, target_prefix=target_prefix, steps=40)

    def run_proof(self, version: str, release_b: str | None = None, seed: int = 0) -> dict[str, Any]:
        g = self._load_graph(version)
        p = self._load_params(version, seed=seed, noise_level=0.0)
        df = score_synapse_drift_sensitivity(g, p, n_headings=16)
        out: dict[str, Any] = {"top_edges": df.head(10).to_dict(orient="records"), "epistemic_tag": EpistemicStatus.EXPLORATORY.value}
        if release_b:
            out["release_diff"] = audit_release_diff(g, self._load_graph(release_b))
        return out

    def run_experiment(self, candidates: list[dict[str, Any]]) -> dict[str, Any]:
        return {"ranked_designs": design_next_experiment(candidates), "epistemic_tag": EpistemicStatus.EXPLORATORY.value}

    def run_reproduce(self) -> dict[str, Any]:
        parity = verify_reference_parity(self.adapter, tolerance_deg=0.05)
        dandi = load_dandi_000289_reference_tables(self.references_dir)
        manifest = create_manifest(
            run_id="backend_parity_check",
            module="neuroos.api",
            epistemic_status=EpistemicStatus.V3_AUDIT,
            inputs={"reference_json": "46_cases"},
            seeds={"seed": 0},
            hyperparameters={"tolerance_deg": 0.05},
            metrics={"parity_passed": parity["passed"], "dandi_flies": int(len(dandi["per_fly_D"]))},
            repo_root=self.references_dir.parent,
        )
        return {"parity": parity, "manifest": manifest.to_dict()}

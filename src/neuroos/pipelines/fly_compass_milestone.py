"""First end-to-end NeuroOS milestone exercising all 6 modules on the fly compass circuit."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from neuroos.causal.mechanisms import run_silencing_intervention
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.core.contracts import EpistemicStatus, ProvenanceManifest
from neuroos.experiment.design import (
    exact_fly_sign_flip,
    exact_unordered_pair_permutation,
    expected_information_gain,
    tost_equivalence_ci,
)
from neuroos.proof.prioritizer import audit_release_diff, score_synapse_drift_sensitivity
from neuroos.reproduce.manifest import create_manifest, verify_reference_parity
from neuroos.trust.distances import depth_matched_distance, wiring_map_distance
from neuroos.trust.slow_subspace import (
    jacobian_spectrum,
    predict_slow_subspace_drift,
    weight_scale_fragility,
)
from neuroos.twin.simulator import settle_ring, simulate_hold, transplant_params


def run_fly_compass_milestone(
    *,
    fly_effects: np.ndarray,
    tost_diffs: np.ndarray,
    references_dir: str | Path = "references",
    n_headings: int = 16,
    eig_candidates: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run all six NeuroOS modules end-to-end on the archived Drosophila compass circuit.

    Requires caller-supplied `fly_effects` and `tost_diffs` (never fabricated inside the pipeline).
    """
    from neuroos.experiment.design import design_next_experiment

    fly_effects_arr = np.asarray(fly_effects, dtype=np.float64)
    tost_diffs_arr = np.asarray(tost_diffs, dtype=np.float64)
    adapter = ChessFlyZipAdapter(references_dir)
    headings = np.linspace(-np.pi, np.pi, n_headings, endpoint=False)

    # 1. NeuroTwin: load connectomes & run 40/200-step hold + zero-shot transplant
    fafb = adapter.load_graph("fafb")
    fafb_buhmann = adapter.load_graph("fafb_buhmann")
    mcns = adapter.load_graph("mcns")
    banc = adapter.load_graph("banc")
    banc_v626 = adapter.load_graph("banc_v626")

    p_fafb_clean = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    p_fafb_noise = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.5)

    sim_own_200 = simulate_hold(
        fafb.signed_normalized_matrix(), fafb.family_masks(), p_fafb_clean, headings,
        steps=200, epistemic_tag=EpistemicStatus.ESTABLISHED_V2,
    )
    map_fb = adapter.load_transplant_map("fafb", "fafb_buhmann")
    moved_noise = transplant_params(p_fafb_noise, map_fb)
    sim_transplant_200 = simulate_hold(
        fafb_buhmann.signed_normalized_matrix(), fafb_buhmann.family_masks(), moved_noise, headings,
        steps=200, epistemic_tag=EpistemicStatus.ESTABLISHED_V2,
    )

    # 2. NeuroTrust: distance decomposition (raw + Fix A), fragility, and H1 slow-subspace drift
    raw_det_dist = wiring_map_distance(fafb, fafb_buhmann, reference=mcns)
    target_depth = float(banc.adjacency.sum())
    fixa_det = depth_matched_distance(fafb, fafb_buhmann, target_depth=target_depth, thresh=5, reps=5, seed=0)
    fragility = weight_scale_fragility(fafb, p_fafb_clean, headings, scales=(0.99, 1.0, 1.01))

    W_fafb = fafb.signed_normalized_matrix() * np.exp(p_fafb_clean.g)[:, None]
    map_fb_rev = adapter.load_target_in_source_order("fafb", "fafb_buhmann")
    W_buh_mapped = fafb_buhmann.signed_normalized_matrix()[np.ix_(map_fb_rev, map_fb_rev)] * np.exp(p_fafb_clean.g)[:, None]
    W_pert = W_fafb + 0.02 * (W_buh_mapped - W_fafb)
    ring, theta, _ = settle_ring(W_fafb, fafb.family_masks(), p_fafb_clean, n_headings=32)
    spec = jacobian_spectrum(ring, W_fafb)
    drift_pred = predict_slow_subspace_drift(
        ring, theta, W_fafb, W_pert, fafb.family_masks()["EPG"], p_fafb_clean.R, p_fafb_clean.r
    )

    # 3. NeuroCausal: in-silico Delta7 silencing (positive control)
    delta7_ablation = run_silencing_intervention(fafb, p_fafb_clean, target_prefix="Delta7", headings=headings, steps=40)

    # 4. NeuroProof: synapse drift sensitivity + BANC proofreading release diff
    edge_sens = score_synapse_drift_sensitivity(fafb, p_fafb_clean, n_headings=16)
    banc_diff = audit_release_diff(banc_v626, banc)

    # 5. NeuroExperiment: Fix B statistical checks + EIG perturbation ranking (no fabricated numbers)
    fly_effects_res = exact_fly_sign_flip(fly_effects_arr)
    tost = tost_equivalence_ci(tost_diffs_arr)

    if eig_candidates is not None:
        eig_ranking = design_next_experiment(eig_candidates)
    else:
        eig_ranking = design_next_experiment([
            {"name": "uniform_1pct", "n_flies": 4, "networks_per_fly": 3, "tau_fly": 0.4, "sigma_net": 0.2, "prior_sd": 1.0},
            {"name": "celltype_1pct", "n_flies": 4, "networks_per_fly": 3, "tau_fly": 0.8, "sigma_net": 0.4, "prior_sd": 1.0},
        ])

    # 6. NeuroReproduce: 46-case reference parity + immutable ProvenanceManifest
    parity = verify_reference_parity(adapter, tolerance_deg=0.05)
    manifest: ProvenanceManifest = create_manifest(
        run_id="fly_compass_milestone_v1",
        module="neuroos.pipelines.fly_compass_milestone",
        epistemic_status=EpistemicStatus.V3_AUDIT,
        inputs={"fafb_sha": fafb.checksum, "fafb_buhmann_sha": fafb_buhmann.checksum, "banc_sha": banc.checksum},
        seeds={"stage4d_seed": 0, "fixA_seed": 0},
        hyperparameters={"n_headings": n_headings, "s_drift": 0.02},
        metrics={
            "own_err40": sim_own_200.error_40,
            "own_err200": sim_own_200.error_200,
            "transplant_err40": sim_transplant_200.error_40,
            "raw_detector_dist": raw_det_dist,
            "fixa_excess_mean": fixa_det["excess_mean"],
            "parity_cases": parity["cases_checked"],
        },
        repo_root=Path(references_dir).parent,
    )

    return {
        "twin": {"own_200": sim_own_200, "transplant_200": sim_transplant_200},
        "trust": {"raw_detector_dist": raw_det_dist, "fixa": fixa_det, "fragility": fragility, "spectrum": spec, "drift_pred": drift_pred},
        "causal": delta7_ablation,
        "proof": {"top_sensitive_edges": edge_sens.head(10), "banc_release_diff": banc_diff},
        "experiment": {"fly_effects": fly_effects_res, "tost": tost, "eig_ranking": eig_ranking},
        "reproduce": {"parity": parity, "manifest": manifest.to_dict()},
    }

"""Phase 3 tests: Track A (M1, M5, non-normal, AUCs), Track B (biology, DANDI), Track C (inference, EIG), Track D (API)."""

from __future__ import annotations

import numpy as np
import pytest

from neuroos.api import NeuroOSBackend, SimulationRequest
from neuroos.core.contracts import EpistemicStatus
from neuroos.experiment.design import (
    design_next_experiment,
    exact_animal_label_permutation,
    gaussian_linear_eig,
    hierarchical_fly_eig,
    nested_mc_gaussian_eig,
)
from neuroos.trust.distances import infer_compass_positions
from neuroos.trust.exploratory_extensions import (
    m1_finite_time_growth,
    m5_mode_resolved_drift,
    non_normal_diagnostics,
    perturbation_specificity_control,
    reproduce_exploratory_aucs,
    trajectory_dependent_jacobian,
)
from neuroos.trust.slow_subspace import predict_slow_subspace_drift
from neuroos.twin.biological import (
    build_cross_connectome_mapping_table,
    decompose_reconstruction_vs_biological_variance,
    simulate_stochastic_and_gain_controlled,
)
from neuroos.twin.dandi import extract_epg_bump_metrics, load_dandi_000289_reference_tables, pb_angles
from neuroos.twin.simulator import settle_ring


@pytest.mark.local_data
def test_reproduce_claude_exploratory_aucs(repo_root):
    zip_path = repo_root / "research" / "external_review" / "review_scripts_and_outputs.zip"
    res = reproduce_exploratory_aucs(zip_path)
    assert res["epistemic_tag"] == EpistemicStatus.EXPLORATORY.value
    assert res["n_starts"] == 6630
    assert res["n_lost"] == 1417
    assert np.isclose(res["pooled_auc"]["rho_max"], 0.6749, atol=1e-3)
    assert np.isclose(res["pooled_auc"]["rho_theta"], 0.7880, atol=1e-3)
    assert np.isclose(res["pooled_auc"]["dtheta"], 0.8083, atol=1e-3)


def test_m1_m5_non_normal_and_trajectory_jacobian(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    fafb_buh = chessfly_adapter.load_graph("fafb_buhmann")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    masks = fafb.family_masks()
    W_base = fafb.signed_normalized_matrix() * np.exp(p.g)[:, None]
    W_buh = fafb_buh.signed_normalized_matrix() * np.exp(p.g)[:, None]
    W_pert = W_base + 0.02 * (W_buh - W_base)

    ring, theta, _ = settle_ring(W_base, masks, p, n_headings=32)
    m1 = m1_finite_time_growth(ring, W_base, W_pert, horizon_steps=200, compute_transient_gain=True)
    assert m1["epistemic_tag"] == EpistemicStatus.EXPLORATORY.value
    assert m1["gamma_T"] is not None and np.all(np.isfinite(m1["gamma_T"]))

    m5 = m5_mode_resolved_drift(ring, theta, W_base, W_pert, masks["EPG"], p.R, p.r, horizon_steps=200)
    assert m5["valid"] is True
    assert m5["epistemic_tag"] == EpistemicStatus.EXPLORATORY.value
    # Effective speed scales finite-time displacement by 1/200 (never double-multiplies by 200)
    assert np.allclose(m5["effective_speed"], m5["direct_displacement"] / 200.0, atol=1e-12)

    j0 = 0.5 * np.eye(fafb.n_neurons) + 0.5 * (ring[0] > 0)[:, None] * W_base
    nn = non_normal_diagnostics(j0, max_steps=12)
    assert nn["henrici_relative"] > 0.0
    assert nn["transient_amp_max"] >= 1.0

    u_base = p.bc * masks["ER"] + p.bv * masks["PEN"]
    j_traj = trajectory_dependent_jacobian(ring[0], W_base, u_base, steps=3)
    assert j_traj.shape == (fafb.n_neurons, fafb.n_neurons)


def test_perturbation_specificity_control():
    rng = np.random.default_rng(0)
    x_a = rng.normal(size=32)
    x_b = rng.normal(size=32)
    preds = {"A": x_a, "B": x_b}
    obs = {"A": x_a + 0.05 * rng.normal(size=32), "B": x_b + 0.05 * rng.normal(size=32)}
    lost = {"A": np.zeros(32, dtype=bool), "B": np.zeros(32, dtype=bool)}
    spec = perturbation_specificity_control(preds, obs, lost)
    assert spec["matched_median_r"] > 0.95
    assert abs(spec["mismatched_median_r"]) < 0.4


def test_track_b_biology_and_dandi_000289(chessfly_adapter, references_dir):
    fafb = chessfly_adapter.load_graph("fafb")
    mcns = chessfly_adapter.load_graph("mcns")
    m = chessfly_adapter.load_transplant_map("mcns", "fafb")
    _, ang_s = infer_compass_positions(mcns.adjacency.toarray().astype(float), mcns.neurons["type"])
    _, ang_t = infer_compass_positions(fafb.adjacency.toarray().astype(float), fafb.neurons["type"])
    table = build_cross_connectome_mapping_table(mcns, fafb, m, ang_s, ang_t)
    assert len(table) == fafb.n_neurons
    assert all(0.0 <= row["mapping_confidence"] <= 1.0 for row in table)

    var = decompose_reconstruction_vs_biological_variance(
        np.array([0.084, 0.090]), np.array([0.022, 0.038]), np.array([0.108, 0.117, 0.212])
    )
    assert 0.7 < var["detector_fraction_of_min_between_fly"] < 0.9

    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    sim_bio = simulate_stochastic_and_gain_controlled(
        fafb, p, np.linspace(-np.pi, np.pi, 8, endpoint=False),
        steps=40, weak_release_prob=0.8, homeostatic_gain_rate=0.05, seed=0,
    )
    assert sim_bio.epistemic_tag == EpistemicStatus.EXPLORATORY
    assert np.isfinite(sim_bio.error_40)

    dandi = load_dandi_000289_reference_tables(references_dir)
    assert len(dandi["per_fly_D"]) == 11
    # Synthetic travelling cosine bump on PB angles for analytical phase/FWHM/drift extraction check
    t = np.arange(200) * 0.1
    roi_ang = pb_angles(16)
    dff = 1.0 + np.cos(roi_ang[None, :] - 0.1 * t[:, None])
    met = extract_epg_bump_metrics(dff, dt_s=0.1, max_lag_s=1.5)
    assert 150.0 < np.nanmedian(met["fwhm_deg"]) < 210.0
    assert np.isfinite(met["diffusion_D_rad2_s"])


def test_track_c_animal_inference_and_eig_validation():
    pairs = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
    vals = {p: float(i) for i, p in enumerate(pairs)}
    dists = {p: float(i) for i, p in enumerate(pairs)}
    res_holm3 = exact_animal_label_permutation(vals, dists, n_animals=4, alpha=0.05, n_family_tests=3)
    assert res_holm3["n_distinct_arrangements"] == 24
    assert np.isclose(res_holm3["min_attainable_p"], 1.0 / 24.0)
    assert res_holm3["family_can_reject"] is False  # SAP unrejectability caught!

    res_single = exact_animal_label_permutation(vals, dists, n_animals=4, alpha=0.05, n_family_tests=1)
    assert res_single["family_can_reject"] is True

    # EIG closed form vs nested MC (M=2000)
    closed = gaussian_linear_eig(n_eff=21.0, tau=0.5, sigma=1.0)
    nmc = nested_mc_gaussian_eig(n_eff=21.0, tau=0.5, sigma=1.0, n_outer=2000, n_inner=2000, seed=0)
    assert abs(closed - nmc) < 0.05

    h_eig = hierarchical_fly_eig(n_flies=4, networks_per_fly=3, tau_fly=0.3, sigma_net=1.0, prior_sd=0.5)
    assert h_eig["eig_nats"] < h_eig["asymptotic_ceiling_nats"]

    # Equal total networks (24): adding flies beats adding seeds when between-fly heterogeneity > 0
    ranked = design_next_experiment([
        {"name": "more_seeds", "n_flies": 4, "networks_per_fly": 6, "cost_hours": 10.0},
        {"name": "more_flies", "n_flies": 8, "networks_per_fly": 3, "cost_hours": 10.0},
    ])
    assert ranked[0]["name"] == "more_flies"


def test_track_d_backend_api_facade(references_dir):
    backend = NeuroOSBackend(references_dir)
    twin_res = backend.run_twin(SimulationRequest(version="fafb", steps=40, n_headings=16))
    assert twin_res["error_40"] < 2.0
    rep = backend.run_reproduce()
    assert rep["parity"]["passed"] is True
    assert rep["parity"]["cases_checked"] == 46

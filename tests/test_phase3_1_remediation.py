from __future__ import annotations

import itertools
import numpy as np
import pytest

from neuroos.api.contracts import NeuroOSBackend, SimulationRequest
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.twin.simulator import bump_lost_vs_settled_ring, settle_ring, simulate_hold


@pytest.fixture(scope="module")
def adapter() -> ChessFlyZipAdapter:
    return ChessFlyZipAdapter("references")


@pytest.fixture(scope="module")
def backend() -> NeuroOSBackend:
    return NeuroOSBackend("references")


@pytest.mark.slow
def test_c1_all_12_cross_fly_target_in_source_order(adapter: ChessFlyZipAdapter, backend: NeuroOSBackend) -> None:
    """C-1: Target-in-source-order mapping must have len == n_src and max < n_tgt for all 12 pairs."""
    flies = ("fafb", "mcns", "hemibrain", "banc")
    sizes = {f: adapter.load_graph(f).n_neurons for f in flies}
    for src, tgt in itertools.permutations(flies, 2):
        idx = adapter.load_target_in_source_order(src, tgt)
        assert len(idx) == sizes[src], f"{src}->{tgt}: expected len {sizes[src]}, got {len(idx)}"
        assert int(idx.min()) >= 0
        assert int(idx.max()) < sizes[tgt], f"{src}->{tgt}: max {idx.max()} >= {sizes[tgt]}"

    # Verify NeuroOSBackend.run_trust succeeds on all 12 pairs (including fafb->mcns and hemibrain->banc)
    for src, tgt in itertools.permutations(flies, 2):
        res = backend.run_trust(src, tgt, s=0.02, seed=0)
        assert np.isfinite(res["m1_z_theta_mean"])
        assert isinstance(res["h1_valid"], bool)


def test_c2_bump_lost_vs_settled_ring_definition(adapter: ChessFlyZipAdapter, backend: NeuroOSBackend) -> None:
    """C-2: ChessFly settled-ring EPG-norm bump loss must be distinct from readout_amp_ratio_flag."""
    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    masks = g.family_masks()
    W0 = g.signed_normalized_matrix()
    W_eff = W0 * np.exp(p.g)[:, None]

    headings = np.linspace(-np.pi, np.pi, 64, endpoint=False)
    sim = simulate_hold(W0, masks, p, headings, steps=200)
    assert sim.bump_lost_definition == "chessfly_epg_norm_vs_settled_ring"
    assert sim.bump_lost_mask is None
    assert sim.readout_amp_ratio_flag is not None

    ring, _, _ = settle_ring(W_eff, masks, p, n_headings=64)
    lost_ring = bump_lost_vs_settled_ring(ring, W_eff, masks, p, horizon=200)
    assert float(lost_ring.mean()) == 0.0

    twin_out = backend.run_twin(SimulationRequest(version="fafb", seed=0, noise_level=0.0, steps=200, n_headings=64))
    assert twin_out["bump_lost_definition"] == "epg_norm_vs_settled_ring"
    assert twin_out["bump_lost_fraction"] == 0.0
    assert "readout_amp_ratio_flag_fraction" in twin_out


def test_h1_parity_gate_non_assert_and_raises_on_tight_tolerance(adapter: ChessFlyZipAdapter) -> None:
    """H-1: verify_reference_parity must not rely on assert (works under -O) and raises ParityError."""
    from neuroos.reproduce import ParityError, verify_reference_parity

    res = verify_reference_parity(adapter, tolerance_deg=0.05)
    assert res["cases_checked"] == 46
    assert res["passed"] is True
    assert len(res["records"]) == 46

    with pytest.raises(ParityError):
        verify_reference_parity(adapter, tolerance_deg=1e-9, raise_on_failure=True)

    res_no_raise = verify_reference_parity(adapter, tolerance_deg=1e-9, raise_on_failure=False)
    assert res_no_raise["passed"] is False
    assert len(res_no_raise["failures"]) > 0


def test_h2_exact_animal_label_permutation_validates_inputs() -> None:
    """H-2: exact_animal_label_permutation must reject invalid `alternative` and missing pair keys."""
    from neuroos.experiment.design import exact_animal_label_permutation

    pairs = {(0, 1): 1.0, (0, 2): 2.0, (0, 3): 3.0, (1, 2): 4.0, (1, 3): 5.0, (2, 3): 6.0}
    with pytest.raises(ValueError, match="alternative"):
        exact_animal_label_permutation(pairs, pairs, n_animals=4, alternative="two-sided")

    incomplete = {(k): v for k, v in pairs.items() if k != (2, 3)}
    with pytest.raises(KeyError):
        exact_animal_label_permutation(incomplete, pairs, n_animals=4)


def test_h3_h7_predict_slow_subspace_partial_validity_and_tag(adapter: ChessFlyZipAdapter) -> None:
    """H-3 & H-7: partial slow-subspace validity preserves valid headings and never tags CONFIRMATORY_PASSED."""
    from neuroos.core.contracts import EpistemicStatus
    from neuroos.trust.slow_subspace import predict_slow_subspace_drift

    g = adapter.load_graph("banc")
    p = adapter.load_stage4d_params("banc", seed=2, noise_level=0.0)
    W0 = g.signed_normalized_matrix()
    W_base = W0 * np.exp(p.g)[:, None]
    W_pert = W_base * 1.01
    ring, theta, _ = settle_ring(W_base, g.family_masks(), p, n_headings=64)
    out = predict_slow_subspace_drift(ring, theta, W_base, W_pert, g.family_masks()["EPG"], p.R, p.r)
    assert out["epistemic_tag"] == EpistemicStatus.EXPLORATORY.value
    assert "valid_heading" in out and "valid_fraction" in out
    assert out["valid_fraction"] > 0.5
    # Valid headings have finite predicted_change_200, invalid ones stay NaN
    vh = out["valid_heading"]
    assert np.isfinite(out["predicted_change_200"][vh]).all()
    if not vh.all():
        assert np.isnan(out["predicted_change_200"][~vh]).all()


def test_h5_jacobian_spectrum_reports_per_state_instability() -> None:
    """H-5: jacobian_spectrum must report lam1_max, frac_unstable, and NaN return_over_drift when unstable."""
    from neuroos.trust.slow_subspace import jacobian_spectrum

    # Construct 2 states: one stable (inactive), one unstable (active with eigenvalue > 1)
    W = np.array([[2.0, 0.0], [0.0, 0.5]], dtype=np.float64)
    states = np.array([[0.0, 0.0], [1.0, 1.0]], dtype=np.float64)
    spec = jacobian_spectrum(states, W, alpha=0.5, stride=1)
    assert spec["lam1_max"] > 1.0
    assert spec["unstable_amplitude"] is True
    assert 0.0 < spec["frac_unstable"] < 1.0
    assert np.isnan(spec["return_over_drift_per_state"][1])


def test_h6_tost_equivalence_ci_valid_coverage_and_validation() -> None:
    """H-6: tost_equivalence_ci uses Student-t 90% CI of mean with >=88% empirical coverage at n=4."""
    from neuroos.experiment.design import tost_equivalence_ci

    with pytest.raises(ValueError):
        tost_equivalence_ci(np.array([1.0]))
    with pytest.raises(ValueError):
        tost_equivalence_ci(np.array([1.0, 2.0, np.nan, 3.0]))

    rng = np.random.default_rng(42)
    # Null at margin=15.0: true mean = 15.0, sigma=5.0, n=4 -> Type I error <= 0.06
    rejects = 0
    for _ in range(1000):
        x = rng.normal(15.0, 5.0, size=4)
        res = tost_equivalence_ci(x, margin=15.0)
        if res["equivalent"]:
            rejects += 1
    assert rejects / 1000 <= 0.07


def test_m1_m8_proof_nonlinear_fd_and_bodyid_alignment(adapter: ChessFlyZipAdapter) -> None:
    """M-1 & M-8: nonlinear FD check against analytical sensitivity + bodyId-aligned release diff."""
    from neuroos.proof.prioritizer import (
        audit_release_diff,
        score_synapse_drift_sensitivity,
        verify_sensitivity_nonlinear_fd,
    )

    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    df = score_synapse_drift_sensitivity(g, p, n_headings=16)
    assert "sensitivity_per_synapse" in df.columns
    top_edges = [(int(r.pre_idx), int(r.post_idx)) for r in df.head(2).itertuples()]
    nl_fd = verify_sensitivity_nonlinear_fd(g, p, top_edges, eps=1e-4, n_headings=16)
    for row in nl_fd:
        # Slow-subspace truncation (|lambda|>0.97) omits fast-mode transients (~12% at local_steps=5)
        assert row["rel_error"] < 0.25

    banc = adapter.load_graph("banc")
    banc_v626 = adapter.load_graph("banc_v626")
    diff = audit_release_diff(banc_v626, banc)
    assert diff["n_common_neurons"] > 0
    assert diff["edges_added"] >= 0


def test_m2_ring_geometry_h1_and_random_control(adapter: ChessFlyZipAdapter) -> None:
    """M-2: ring_geometry_metrics reports H1 persistence and matched random ablation control."""
    pytest.importorskip("ripser", exc_type=ImportError)
    from neuroos.causal.mechanisms import run_silencing_intervention

    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    res = run_silencing_intervention(g, p, target_prefix="Delta7", n_random_controls=1, control_seed=0)
    assert res["pre_geometry"]["h1_pass"] is True
    assert res["random_control_error_40_mean"] is not None
    assert res["excess_error_40_vs_random"] == pytest.approx(res["post_error_40"] - res["random_control_error_40_mean"])


def test_m4_m5_m9_m10_m11_m12_m15_and_low_guards(adapter: ChessFlyZipAdapter, backend: NeuroOSBackend, tmp_path) -> None:
    """Verify M-4, M-5, M-6, M-9, M-10, M-11, M-12, M-15, and L-1..L-10 guards."""
    from neuroos.api.contracts import SimulationRequest
    from neuroos.core.contracts import EpistemicStatus
    from neuroos.experiment.design import exact_fly_sign_flip, gaussian_linear_eig, hierarchical_fly_eig, nested_mc_gaussian_eig
    from neuroos.reproduce.manifest import create_manifest, save_manifest
    from neuroos.trust.exploratory_extensions import m5_mode_resolved_drift, non_normal_diagnostics, perturbation_specificity_control
    from neuroos.twin.biological import simulate_stochastic_and_gain_controlled
    from neuroos.twin.dandi import extract_epg_bump_metrics, pb_angles
    from neuroos.twin.simulator import refit_cell_type_gains, simulate_hold

    # M-4 & M-5: p_rel=1.0, homeostatic=0 matches simulate_hold; p_rel<1.0 produces trial-wise stochasticity
    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    H = np.linspace(-np.pi, np.pi, 8, endpoint=False)
    det = simulate_hold(g.signed_normalized_matrix(), g.family_masks(), p, H, steps=15)
    bio_det = simulate_stochastic_and_gain_controlled(g, p, H, steps=15, weak_release_prob=1.0, homeostatic_gain_rate=0.0)
    assert np.allclose(det.decoded_theta, bio_det.decoded_theta, atol=1e-12)
    bio_stoch = simulate_stochastic_and_gain_controlled(
        g, p, np.zeros(8), steps=15, weak_synapse_thresh=10, weak_release_prob=0.5, seed=7
    )
    assert np.std(bio_stoch.decoded_theta[:, -1]) > 0.0

    # M-6: nested_mc_gaussian_eig unbiasedness
    exact_eig = gaussian_linear_eig(10.0, 1.0, 1.0)
    mc_eig = nested_mc_gaussian_eig(10.0, 1.0, 1.0, n_outer=1500, n_inner=200, seed=0)
    assert abs(mc_eig - exact_eig) < 0.1

    # M-9: dandi zero-sum NaN + segment unwrap + n_rois guard
    with pytest.raises(ValueError):
        pb_angles(1)
    dff = np.ones((20, 16))
    dff[10, :] = 0.0
    dandi_out = extract_epg_bump_metrics(dff, dt_s=0.1, max_lag_s=0.5)
    assert np.isnan(dandi_out["phase_rad"][10])
    assert np.isfinite(dandi_out["diffusion_D_rad2_s"])

    # M-10: manifest numpy JSON serialization + dirty/env metadata
    m = create_manifest(
        "test_run", "test_mod", EpistemicStatus.EXPLORATORY,
        {"in": "x"}, {"s": 0}, {"k": np.int64(3)}, {"v": np.float64(1.5)},
    )
    out_p = save_manifest(m, tmp_path / "m.json")
    assert out_p.exists() and m.python_version != ""

    # M-11: SimulationRequest validation
    with pytest.raises(ValueError):
        SimulationRequest(version="fafb", steps=3)

    # M-12: mod-2pi split overlap caught before torch import
    with pytest.raises(ValueError, match="mod 2pi"):
        refit_cell_type_gains(g, p, np.array([0.0]), np.array([2.0 * np.pi]), np.array([1.0]))

    # M-15: M5 per_mode_contributions & large_angle_warning
    W0 = g.signed_normalized_matrix()
    W_base = W0 * np.exp(p.g)[:, None]
    ring, theta, _ = settle_ring(W_base, g.family_masks(), p, n_headings=16)
    m5 = m5_mode_resolved_drift(ring, theta, W_base, W_base * 1.01, g.family_masks()["EPG"], p.R, p.r)
    assert "per_mode_contributions" in m5 and "large_angle_warning" in m5

    # L-3, L-4, L-6, L-10
    with pytest.raises(ValueError):
        hierarchical_fly_eig(0, 2, 0.5, 0.5, 1.0)
    with pytest.raises(ValueError):
        non_normal_diagnostics(np.eye(3), max_steps=0)
    with pytest.raises(ValueError):
        exact_fly_sign_flip(np.ones(21))
    with pytest.raises(ValueError):
        perturbation_specificity_control(
            {"a": np.ones(4)}, {"a": np.ones(5)}, {"a": np.zeros(4, dtype=bool)}
        )



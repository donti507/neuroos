"""Phase 2 hardening regression tests: conditioning, ties, finite-diff, Ripser, adapters, splits."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import scipy.sparse as sp
from scipy.stats import spearmanr

from neuroos.causal.mechanisms import ring_geometry_metrics
from neuroos.core.adapters import LocalTableConnectomeAdapter, NWBPhysiologyAdapter
from neuroos.core.contracts import CircuitParams, ConnectomeGraph
from neuroos.experiment.design import exact_fly_sign_flip, exact_unordered_pair_permutation
from neuroos.proof.prioritizer import score_synapse_drift_sensitivity, verify_sensitivity_finite_difference
from neuroos.trust.distances import angular_maps, infer_compass_positions
from neuroos.trust.slow_subspace import predict_slow_subspace_drift, slow_projection, slow_projection_checked
from neuroos.twin.simulator import refit_cell_type_gains, simulate_hold


def test_empty_slow_subspace_and_ill_conditioned_overlap():
    """Empty slow subspace must set valid=False & NaNs; ill-conditioned overlap must not use pinv."""
    # 1. Sub-threshold contraction (all |lambda| = 0.5 < 0.97)
    j_fast = 0.5 * np.eye(4)
    _, _, info_empty = slow_projection_checked(j_fast, cutoff=0.97)
    assert info_empty["empty_slow_subspace"] is True
    assert info_empty["valid"] is False

    # 2. Exact defective Jordan block at lambda = 1.0 -> biorthogonal overlap is singular (cond > 1e12)
    j_def = np.array([[1.0, 1.0], [0.0, 1.0]], dtype=np.float64)
    _, _, info_ill = slow_projection_checked(j_def, cutoff=0.97, cond_threshold=1e12)
    assert info_ill["valid"] is False
    assert info_ill["condition_number"] > 1e12 or not np.isfinite(info_ill["condition_number"])
    with pytest.raises(ValueError, match="Ill-conditioned|Singular"):
        slow_projection(j_def, cutoff=0.97, cond_threshold=1e12)

    # 3. predict_slow_subspace_drift on empty slow subspace returns valid=False and NaNs
    n = 4
    ring = np.ones((8, n))
    theta = np.linspace(-np.pi, np.pi, 8, endpoint=False)
    W = np.zeros((n, n))  # J = 0.5 I -> all |lambda| = 0.5
    pred = predict_slow_subspace_drift(
        ring, theta, W, W + 0.01, np.array([1, 1, 0, 0]), np.ones((n, 2)), np.zeros(2)
    )
    assert pred["empty_slow_subspace"] is True
    assert pred["valid"] is False
    assert np.isnan(pred["predicted_change_200"]).all()


def test_missing_epg_partner_sets_nan_angle_and_excludes_from_maps():
    """Isolated non-EPG neuron with 0 EPG synapses gets NaN angle rather than 0.0."""
    types = pd.Series(["EPG", "EPG", "EPG", "PEG", "PEG"])
    A = np.zeros((5, 5), dtype=np.float64)
    # Connect EPGs in a ring and PEG[3] to EPG[0]; leave PEG[4] completely isolated
    A[0, 1] = A[1, 2] = A[2, 0] = 10.0
    A[3, 0] = 5.0
    g, ang = infer_compass_positions(A, types)
    assert np.isfinite(ang[3])
    assert np.isnan(ang[4])
    m = angular_maps(A, g, ang)
    assert ("PEG", "EPG") in m


def test_invalid_simulation_horizon_raises(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    with pytest.raises(ValueError, match="must exceed cue_steps"):
        simulate_hold(fafb.signed_normalized_matrix(), fafb.family_masks(), p, np.array([0.0]), steps=5, cue_steps=5)


def test_vectorized_permutation_matches_scipy_with_ties():
    x = np.array([1.0, 2.0, 2.0, 3.0, 4.0, 4.0, 5.0])
    y = np.array([10.0, 12.0, 11.0, 12.0, 15.0, 14.0, 20.0])
    res = exact_unordered_pair_permutation(x, y, alternative="greater")
    expected_rho = float(spearmanr(x, y).statistic)
    assert np.isclose(res["spearman_rho"], expected_rho, atol=1e-12)
    assert res["inference_scope"] == "pair_level_conditional_sensitivity"

    fly_res = exact_fly_sign_flip(np.array([0.5, 0.6, 0.7, 0.8]))
    assert fly_res["inference_scope"] == "animal_level_valid"


def test_refit_disjoint_splits_and_seed_isolation(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.5)
    th_tr = np.array([0.0, 0.5, 1.0])
    th_va = np.array([0.5, 1.5])  # overlaps with th_tr!
    th_te = np.array([2.0, 2.5])
    with pytest.raises(ValueError, match="Data leakage"):
        refit_cell_type_gains(fafb, p, th_tr, th_va, th_te, steps=5, restarts=1)

    th_va_clean = np.array([1.5, 1.8])
    _, off1, _ = refit_cell_type_gains(fafb, p, th_tr, th_va_clean, th_te, protocol="cold", steps=10, restarts=1, seed=7)
    _, off2, _ = refit_cell_type_gains(fafb, p, th_tr, th_va_clean, th_te, protocol="cold", steps=10, restarts=1, seed=7)
    assert off1 == pytest.approx(off2, abs=1e-7)


def test_finite_difference_sensitivity_verification(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    df = score_synapse_drift_sensitivity(fafb, p, n_headings=16)
    top_edges = [(int(r.pre_idx), int(r.post_idx)) for r in df.head(4).itertuples()]
    checks = verify_sensitivity_finite_difference(fafb, p, top_edges, eps=1e-5, n_headings=16)
    for row in checks:
        assert row["rel_error"] < 1e-4


def test_ripser_h1_persistent_homology_validated():
    pytest.importorskip("ripser", exc_type=ImportError)
    phi = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    circle = np.column_stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)])
    geom = ring_geometry_metrics(circle)
    assert geom["h1_top"] is not None
    assert geom["h1_top"] > 1.0
    assert geom["h1_ratio"] > 10.0


def test_local_table_connectome_adapter_and_nwb_error(tmp_path):
    neurons = pd.DataFrame({"bodyId": [10, 20, 30], "type": ["EPG", "Delta7", "ER1"]})
    conns = pd.DataFrame({
        "pre_root_id": [10, 10, 20, 30],
        "post_root_id": [10, 20, 30, 10],  # 10->10 is self-loop; 30->10 below threshold 3
        "syn_count": [12, 8, 5, 2],
    })
    np_path = tmp_path / "neurons.csv"
    cp_path = tmp_path / "conns.csv"
    neurons.to_csv(np_path, index=False)
    conns.to_csv(cp_path, index=False)

    adapter = LocalTableConnectomeAdapter(np_path, cp_path, threshold=3)
    g = adapter.load_graph("local_v1")
    assert g.n_neurons == 3
    assert g.n_edges == 2  # self-loop and syn_count=2 excluded
    assert list(g.signs) == [-1.0, 1.0, -1.0]  # sorted by type: Delta7, EPG, ER1

    with pytest.raises(FileNotFoundError):
        NWBPhysiologyAdapter().load_bump_timeseries(str(tmp_path / "missing.nwb"), "fly1")


def test_sparse_matches_dense_simulate_hold(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    th = np.linspace(-np.pi, np.pi, 16, endpoint=False)
    W0 = fafb.signed_normalized_matrix()
    masks = fafb.family_masks()

    res_dense = simulate_hold(W0, masks, p, th, steps=40, use_sparse=False)
    res_sparse = simulate_hold(sp.csr_matrix(W0), masks, p, th, steps=40, use_sparse=True)
    assert np.allclose(res_dense.decoded_theta, res_sparse.decoded_theta, atol=1e-12)
    assert np.isclose(res_dense.error_40, res_sparse.error_40, atol=1e-12)

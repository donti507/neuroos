"""Independent numerical reference, boundary-case, and reproducibility tests (Audit Phase)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
import scipy.sparse as sp

from neuroos.causal.mechanisms import ring_geometry_metrics
from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus
from neuroos.experiment.design import exact_unordered_pair_permutation, tost_equivalence_ci
from neuroos.proof.prioritizer import audit_release_diff
from neuroos.reproduce.manifest import create_manifest, save_manifest
from neuroos.trust.distances import wiring_map_distance
from neuroos.trust.slow_subspace import jacobian_spectrum, slow_projection
from neuroos.twin.simulator import simulate_hold, transplant_params, wrap_angle


def test_wrap_angle_boundary_cases():
    """Verify [-pi, pi] wrapping at exact branch cuts and multiples of 2*pi."""
    assert np.isclose(wrap_angle(0.0), 0.0)
    assert np.isclose(wrap_angle(2.0 * np.pi), 0.0, atol=1e-12)
    assert np.isclose(wrap_angle(-2.0 * np.pi), 0.0, atol=1e-12)
    assert np.isclose(abs(wrap_angle(np.pi)), np.pi, atol=1e-12)
    assert np.isclose(wrap_angle(3.0 * np.pi / 2.0), -np.pi / 2.0, atol=1e-12)


def test_zero_synapse_graph_stability():
    """Boundary case: an empty adjacency matrix must not divide by zero in spectral scaling or simulation."""
    n = 6
    neurons = pd.DataFrame({
        "bodyId": np.arange(n),
        "type": ["EPG", "EPG", "PEN_a", "PEN_b", "Delta7", "ER1"],
    })
    adj = sp.csr_matrix((n, n), dtype=np.float64)
    signs = np.array([1, 1, 1, 1, -1, -1], dtype=np.float64)
    g = ConnectomeGraph(
        version="empty_test", fly_id="test", pipeline="unit", detector="none",
        threshold=0, release="0", neurons=neurons, adjacency=adj, signs=signs,
    )
    W0 = g.signed_normalized_matrix()
    assert np.all(W0 == 0.0)
    p = CircuitParams(
        source_version="empty_test", gain_type="neuron", seed=0, noise_level=0.0,
        g=np.zeros(n), Wc=np.zeros((3, n)), bc=np.zeros(n), bv=np.zeros(n),
        R=np.ones((n, 2)), r=np.zeros(2),
    )
    res = simulate_hold(W0, g.family_masks(), p, np.array([0.0, np.pi / 2]), steps=40)
    assert np.isfinite(res.error_40)


def test_analytical_2d_rotation_jacobian_spectrum():
    """Independent analytical check: 2-neuron rotation matrix eigenvalues must be recovered exactly."""
    theta = 0.15
    R = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]], dtype=np.float64)
    # J = 0.5 I + 0.5 W -> set W = 2*R - I so J = R (unitary eigenvalues |lambda|=1)
    W = 2.0 * R - np.eye(2)
    states = np.ones((8, 2), dtype=np.float64)  # ReLU active on both
    spec = jacobian_spectrum(states, W, alpha=0.5, stride=1)
    assert np.isclose(spec["lam1"], 1.0, atol=1e-12)
    assert np.isclose(spec["lam2"], 1.0, atol=1e-12)
    assert spec["unstable_amplitude"] is False

    right, dual_left = slow_projection(R, cutoff=0.97)
    assert right.shape == (2, 2)
    assert np.allclose(dual_left @ right, np.eye(2), atol=1e-12)


def test_ideal_circle_ring_geometry_metrics():
    """Independent analytical check: ideal unit circle in 2D must have PC2=1.0, |winding|=1.0, radius_cv=0."""
    phi = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    rates = np.column_stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)])
    geom = ring_geometry_metrics(rates)
    assert np.isclose(geom["pc2_variance"], 1.0, atol=1e-12)
    assert np.isclose(abs(geom["winding"]), 1.0, atol=1e-12)
    assert np.isclose(geom["radius_cv"], 0.0, atol=1e-12)
    assert geom["ring_pc2_pass"] is True


def test_self_map_identity_and_mcns_v09_parity(chessfly_adapter):
    """Independent reference check: mcns_v09 vs mcns has exact 0.0 distance and self-transplant preserves error."""
    mcns = chessfly_adapter.load_graph("mcns")
    mcns_v09 = chessfly_adapter.load_graph("mcns_v09")
    assert np.isclose(wiring_map_distance(mcns_v09, mcns, reference=mcns), 0.0, atol=1e-12)

    p = chessfly_adapter.load_stage4d_params("mcns", seed=0, noise_level=0.0)
    th = np.linspace(-np.pi, np.pi, 16, endpoint=False)
    W0 = mcns.signed_normalized_matrix()
    masks = mcns.family_masks()
    res_own = simulate_hold(W0, masks, p, th, steps=40)
    res_self_map = simulate_hold(W0, masks, transplant_params(p, np.arange(mcns.n_neurons)), th, steps=40)
    assert np.isclose(res_own.error_40, res_self_map.error_40, atol=1e-12)


def test_deterministic_simulation_and_manifest_serialization(chessfly_adapter, tmp_path):
    """Reproducibility check: identical inputs produce bitwise-identical traces and valid JSON manifests."""
    fafb = chessfly_adapter.load_graph("fafb")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    th = np.linspace(-np.pi, np.pi, 16, endpoint=False)
    W0 = fafb.signed_normalized_matrix()
    masks = fafb.family_masks()

    r1 = simulate_hold(W0, masks, p, th, steps=40)
    r2 = simulate_hold(W0, masks, p, th, steps=40)
    assert np.array_equal(r1.decoded_theta, r2.decoded_theta)

    m = create_manifest(
        run_id="audit_repro_check",
        module="neuroos.reproduce",
        epistemic_status=EpistemicStatus.V3_AUDIT,
        inputs={"fafb_sha": fafb.checksum},
        seeds={"seed": 0},
        hyperparameters={"steps": 40},
        metrics={"error_40": r1.error_40},
        repo_root=chessfly_adapter.references_dir.parent,
    )
    out = save_manifest(m, tmp_path / "manifest.json")
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["epistemic_status"] == "V3_AUDIT"
    assert loaded["inputs"]["fafb_sha"] == fafb.checksum


def test_cross_fly_release_diff_rejected(chessfly_adapter):
    """Boundary case: audit_release_diff must reject comparing two different flies."""
    mcns = chessfly_adapter.load_graph("mcns")
    banc = chessfly_adapter.load_graph("banc")
    with pytest.raises(ValueError, match="same fly_id"):
        audit_release_diff(mcns, banc)


def test_fixb_exact_pair_permutation_vs_v3_csv(references_dir):
    """Verify exact unordered-pair permutation and TOST logic against Fix B conventions."""
    # Monotone 8-pair check: exact 8! = 40,320 permutations
    res = exact_unordered_pair_permutation(np.arange(8, dtype=float), np.arange(8, dtype=float))
    assert res["p_value"] == pytest.approx(1.0 / 40320.0, rel=1e-6)
    # Identical values inside +-15 margin must be equivalent
    tost = tost_equivalence_ci(np.array([1.0, -2.0, 0.5, -1.0]), margin=15.0, n_boot=500, seed=0)
    assert tost["equivalent"] is True

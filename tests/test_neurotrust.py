"""Tests for NeuroTrust: wiring-map distance parity, Fix A depth matching, and H1 slow-subspace drift."""

import numpy as np
import pandas as pd

from neuroos.trust.distances import depth_matched_distance, wiring_map_distance
from neuroos.trust.slow_subspace import jacobian_spectrum, predict_slow_subspace_drift
from neuroos.twin.simulator import settle_ring, simulate_hold, wrap_angle


def test_wiring_map_distance_matches_v2_csv(chessfly_adapter, references_dir):
    mcns = chessfly_adapter.load_graph("mcns")
    fafb = chessfly_adapter.load_graph("fafb")
    fafb_buh = chessfly_adapter.load_graph("fafb_buhmann")
    d_det = wiring_map_distance(fafb, fafb_buh, reference=mcns)

    v2_df = pd.read_csv(references_dir / "chessfly" / "new_study" / "results" / "difference_decomposition.csv")
    expected = float(v2_df.loc[v2_df["comparison"] == "FlyWire Princeton vs Buhmann", "map_distance"].iloc[0])
    assert abs(d_det - expected) < 5e-5


def test_fixa_depth_matched_distance_positive_excess(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    fafb_buh = chessfly_adapter.load_graph("fafb_buhmann")
    res = depth_matched_distance(fafb, fafb_buh, target_depth=141579, thresh=5, reps=5, seed=0)
    assert res["raw_thinned_mean"] > res["noise_floor_mean"] > 0
    assert res["excess_mean"] > 0


def test_slow_subspace_drift_h1_correlation(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    fafb_buh = chessfly_adapter.load_graph("fafb_buhmann")
    p = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    W_base = fafb.signed_normalized_matrix() * np.exp(p.g)[:, None]
    W_buh = fafb_buh.signed_normalized_matrix() * np.exp(p.g)[:, None]
    W_pert = W_base + 0.02 * (W_buh - W_base)

    masks = fafb.family_masks()
    ring, theta, own_err = settle_ring(W_base, masks, p, n_headings=64)
    assert own_err < 10.0
    spec = jacobian_spectrum(ring, W_base)
    assert spec["lam1"] > 0.97

    pred = predict_slow_subspace_drift(ring, theta, W_base, W_pert, masks["EPG"], p.R, p.r)
    # Compare against baseline-subtracted 200-step simulation from the same settled ring (intact bumps only, as in H1)
    mER, mPEN, mEPG = masks["ER"], masks["PEN"], masks["EPG"]
    u_base = p.bc * mER + p.bv * mPEN
    y0 = (np.maximum(ring, 0.0) * mEPG) @ p.R + p.r
    amp0 = np.linalg.norm(y0, axis=1)

    def _run_200(W):
        h = ring.copy()
        lost = np.zeros(len(ring), dtype=bool)
        for _ in range(200):
            for _ in range(2):
                h = 0.5 * h + 0.5 * (np.maximum(h, 0.0) @ W + u_base)
            y = (np.maximum(h, 0.0) * mEPG) @ p.R + p.r
            ratio = np.linalg.norm(y, axis=1) / np.maximum(amp0, 1e-12)
            lost |= (ratio < 0.5) | (ratio > 2.0) | ~np.isfinite(ratio)
        y = (np.maximum(h, 0.0) * mEPG) @ p.R + p.r
        return np.arctan2(y[:, 1], y[:, 0]), lost

    th_pert, lost_pert = _run_200(W_pert)
    th_base, lost_base = _run_200(W_base)
    intact = ~(lost_pert | lost_base)
    d_sim = wrap_angle(th_pert[intact] - th_base[intact])
    r = float(np.corrcoef(pred["predicted_change_200"][intact], d_sim)[0, 1])
    assert r > 0.80

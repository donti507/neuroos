"""Tests for NeuroTwin: 46-case reference.json parity, MSD diffusion recovery, and gain refit."""

import numpy as np

from neuroos.reproduce.manifest import verify_reference_parity
from neuroos.twin.simulator import fit_msd_diffusion, refit_cell_type_gains, simulate_hold


def test_46_case_connectometwin_parity(chessfly_adapter):
    report = verify_reference_parity(chessfly_adapter, tolerance_deg=0.05)
    assert report["passed"] is True
    assert report["cases_checked"] == 46
    assert report["max_abs_diff_deg"] <= 0.05


def test_msd_diffusion_unbiased_recovery():
    rng = np.random.default_rng(42)
    true_d, true_sigma, dt = 0.04, 0.1, 0.1
    bouts = []
    for _ in range(40):
        steps = 150
        true_angle = np.cumsum(rng.normal(0.0, np.sqrt(2.0 * true_d * dt), size=steps))
        obs = true_angle + rng.normal(0.0, true_sigma, size=steps)
        bouts.append(obs)
    d_est, sig_est = fit_msd_diffusion(bouts, dt_s=dt, max_lag_s=1.5, wrapped=True)
    assert abs(d_est - true_d) / true_d < 0.25
    assert abs(sig_est - true_sigma) < 0.05


def test_cold_refit_smoke(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    params = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.5)
    rng = np.random.default_rng(12345)
    th_train = rng.uniform(-np.pi, np.pi, 200)
    th_val = np.linspace(-np.pi, np.pi, 32, endpoint=False)
    th_test = np.linspace(-np.pi + 0.05, np.pi + 0.05, 16, endpoint=False)
    updated, offsets, metrics = refit_cell_type_gains(
        fafb, params, th_train, th_val, th_test, protocol="cold", steps=30, restarts=1, seed=0
    )
    assert len(offsets) == 19
    assert updated.gain_type == "celltype_refit"
    assert np.isfinite(metrics["best_val_error"])
    assert np.isfinite(metrics["test_error"])
    res = simulate_hold(fafb.signed_normalized_matrix(), fafb.family_masks(), updated, th_test, steps=40)
    assert np.isclose(res.error_40, metrics["test_error"], atol=1e-3)

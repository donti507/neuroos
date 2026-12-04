"""Track H: NeuroOptimizer budget-aware optimization (Random Search, GP-EI, Multi-Fidelity)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel

from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation


def run_budget_optimization(
    *,
    target_rate_hz: float = 30.0,
    budget_evals: int = 12,
    seed: int = 0,
) -> dict[str, Any]:
    """Compare Random Search vs GP-Guided Acquisition & check low-fidelity proxy correlation."""
    rng = np.random.default_rng(seed)
    bounds = (0.5, 4.0)  # Stimulus amplitude in nA

    def _eval(amp: float, dur_ms: float) -> float:
        res = run_biological_simulation(
            SimulationConfig(
                n_neurons=16,
                model_type="lif",
                solver="exp_euler",
                duration_ms=dur_ms,
                weight_scale=0.0,
                device="cpu",
                stimulus=StimulusSpec(kind="constant", amplitude=float(amp), start_ms=0.0, end_ms=dur_ms),
            )
        )
        return abs(float(res["mean_firing_rate_hz"]) - target_rate_hz)

    # 1. Random Search (full fidelity 100 ms)
    rand_amps = rng.uniform(bounds[0], bounds[1], size=budget_evals)
    rand_losses = [_eval(float(a), 100.0) for a in rand_amps]
    best_rand_idx = int(np.argmin(rand_losses))

    # 2. GP Surrogate-Guided Search
    init_n = max(4, budget_evals // 3)
    gp_X = rng.uniform(bounds[0], bounds[1], size=(init_n, 1))
    gp_y = np.array([_eval(float(a), 100.0) for a in gp_X[:, 0]])
    cand_grid = np.linspace(bounds[0], bounds[1], 41).reshape(-1, 1)
    for _ in range(budget_evals - init_n):
        gp = GaussianProcessRegressor(kernel=RBF(0.5) + WhiteKernel(1e-3), random_state=seed)
        gp.fit(gp_X, gp_y)
        mu, std = gp.predict(cand_grid, return_std=True)
        # Lower confidence bound acquisition
        next_x = cand_grid[int(np.argmin(mu - 1.5 * std)), 0]
        next_y = _eval(float(next_x), 100.0)
        gp_X = np.vstack([gp_X, [[next_x]]])
        gp_y = np.append(gp_y, next_y)
    best_gp_idx = int(np.argmin(gp_y))

    # 3. Low-fidelity (20 ms) vs High-fidelity (100 ms) proxy reliability test
    probe_amps = np.linspace(bounds[0], bounds[1], 8)
    low_f = [_eval(float(a), 20.0) for a in probe_amps]
    high_f = [_eval(float(a), 100.0) for a in probe_amps]
    rho, _ = stats.spearmanr(low_f, high_f)

    rho_val = float(np.nan_to_num(rho, nan=0.0))
    proxy_reliable = rho_val >= 0.5

    return {
        "target_rate_hz": target_rate_hz,
        "budget_evals": budget_evals,
        "random_search_best": {"amplitude_na": round(float(rand_amps[best_rand_idx]), 4), "loss_hz": round(float(rand_losses[best_rand_idx]), 4)},
        "gp_guided_best": {"amplitude_na": round(float(gp_X[best_gp_idx, 0]), 4), "loss_hz": round(float(gp_y[best_gp_idx]), 4)},
        "low_vs_high_fidelity_spearman": round(rho_val, 4),
        "proxy_reliable": proxy_reliable,
        "proxy_action": "ALLOW_MULTI_FIDELITY" if proxy_reliable else "REJECT_LOW_FIDELITY_PROXY_USE_DIRECT_HIGH_FIDELITY",
        "proxy_warning": (
            "Low-fidelity 20 ms proxy has quantized boundary-spike aliasing (1 spike = 50 Hz); "
            + ("proxy rank correlation acceptable." if proxy_reliable else "proxy rejected—using direct 100 ms evaluations.")
        ),
    }

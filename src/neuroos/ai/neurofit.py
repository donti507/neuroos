"""Track E: NeuroFit biological model calibration & synthetic ground-truth parameter recovery."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import optimize

from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation


def fit_lif_to_synthetic_ground_truth(
    *,
    true_tau_m_ms: float = 18.0,
    true_r_m_mohm: float = 12.0,
    method: str = "differential_evolution",
    max_evals: int = 25,
    seed: int = 0,
) -> dict[str, Any]:
    """Fit LIF (tau_m_ms, r_m_mohm) to synthetic subthreshold + suprathreshold trace with train/val split."""
    def _sim_trace(tau: float, rm: float) -> np.ndarray:
        cfg = SimulationConfig(
            n_neurons=2,
            model_type="lif",
            solver="exp_euler",
            dt_ms=0.5,
            duration_ms=40.0,
            weight_scale=0.0,
            tau_m_ms=float(tau),
            r_m_mohm=float(rm),
            device="cpu",
            stimulus=StimulusSpec(kind="constant", amplitude=1.2, start_ms=0.0, end_ms=40.0),
        )
        return np.asarray(run_biological_simulation(cfg)["v_traces_mv"], dtype=np.float64)[:, 0]

    target = _sim_trace(true_tau_m_ms, true_r_m_mohm)
    split = len(target) // 2
    train_target = target[:split]
    val_target = target[split:]

    def _loss_train(params: np.ndarray) -> float:
        pred = _sim_trace(params[0], params[1])[:split]
        return float(np.mean((pred - train_target) ** 2))

    bounds = [(8.0, 35.0), (5.0, 25.0)]
    if method == "random_search":
        rng = np.random.default_rng(seed)
        best_p = np.array([20.0, 10.0])
        best_l = float("inf")
        for _ in range(max_evals):
            cand = np.array([rng.uniform(*bounds[0]), rng.uniform(*bounds[1])])
            l = _loss_train(cand)
            if l < best_l:
                best_l = l
                best_p = cand
        fit_tau, fit_rm = float(best_p[0]), float(best_p[1])
        train_mse = best_l
    else:
        res = optimize.differential_evolution(_loss_train, bounds, maxiter=12, popsize=6, seed=seed, polish=True)
        fit_tau, fit_rm = float(res.x[0]), float(res.x[1])
        train_mse = float(res.fun)

    val_pred = _sim_trace(fit_tau, fit_rm)[split:]
    val_mse = float(np.mean((val_pred - val_target) ** 2))
    return {
        "method": method,
        "true_params": {"tau_m_ms": true_tau_m_ms, "r_m_mohm": true_r_m_mohm},
        "fitted_params": {"tau_m_ms": round(fit_tau, 4), "r_m_mohm": round(fit_rm, 4)},
        "train_mse_mv2": round(train_mse, 6),
        "val_mse_mv2": round(val_mse, 6),
        "tau_abs_err_ms": round(abs(fit_tau - true_tau_m_ms), 4),
        "rm_abs_err_mohm": round(abs(fit_rm - true_r_m_mohm), 4),
        "epistemic_note": "Synthetic ground-truth parameter recovery only; NOT experimental calibration.",
    }

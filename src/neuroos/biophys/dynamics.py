"""Track G: Network dynamics (fixed-point stability, raw Jacobian spectra, PCA, functional connectivity, resilience)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import optimize


def analyze_network_dynamics(
    W_signed: np.ndarray,
    v_traces_mv: np.ndarray,
) -> dict[str, Any]:
    """Analyze local Jacobian stability, structural vs functional connectivity, E/I balance, and PCA."""
    n = W_signed.shape[0]
    W_sub = W_signed[: min(n, 64), : min(n, 64)]
    n_sub = W_sub.shape[0]

    # Fixed point of rate network: x = tanh(W_sub @ x + 0.1)
    def _res(x: np.ndarray) -> np.ndarray:
        return np.tanh(W_sub.T @ x + 0.1) - x

    sol = optimize.root(_res, np.zeros(n_sub), method="hybr")
    x_star = sol.x
    sech2 = 1.0 - np.tanh(W_sub.T @ x_star + 0.1) ** 2
    J = (sech2[:, None] * W_sub.T) - np.eye(n_sub)
    eigs = np.linalg.eigvals(J)
    max_real = float(np.max(np.real(eigs)))
    locally_stable = max_real < 0.0

    # E/I balance
    exc_sum = float(np.sum(W_signed[W_signed > 0]))
    inh_sum = float(np.sum(-W_signed[W_signed < 0]))
    ei_ratio = exc_sum / max(inh_sum, 1e-9)

    # Functional connectivity & PCA on simulated v_traces_mv (T x N_rec)
    V = np.asarray(v_traces_mv, dtype=np.float64)
    if V.ndim == 2 and V.shape[0] >= 3 and V.shape[1] >= 2:
        V_c = V - np.mean(V, axis=0, keepdims=True)
        stds = np.std(V_c, axis=0)
        valid = stds > 1e-12
        if np.sum(valid) >= 2:
            fc = np.corrcoef(V_c[:, valid].T)
            fc = np.nan_to_num(fc, nan=0.0)
            k = fc.shape[0]
            w_cmp = np.abs(W_signed[:k, :k])
            iu = np.triu_indices(k, k=1)
            struct_fc_corr = float(np.corrcoef(w_cmp[iu], np.abs(fc[iu]))[0, 1]) if np.std(w_cmp[iu]) > 1e-9 and np.std(fc[iu]) > 1e-9 else 0.0
        else:
            struct_fc_corr = 0.0

        # PCA via SVD
        _, svals, _ = np.linalg.svd(V_c, full_matrices=False)
        var = svals ** 2
        tot = float(np.sum(var))
        evr = (var / tot).tolist() if tot > 0 else [1.0]
        proj = V_c @ np.linalg.svd(V_c, full_matrices=False)[2][:2].T
    else:
        struct_fc_corr = 0.0
        evr = [1.0]
        proj = np.zeros((1, 2))

    # Resilience: spectral norm retention after removing top 10%, 25%, 50% edges
    flat_abs = np.sort(np.abs(W_sub[W_sub != 0]))
    resilience = []
    base_norm = float(np.linalg.norm(W_sub))
    for frac in [0.0, 0.1, 0.25, 0.5]:
        if frac == 0.0 or len(flat_abs) == 0:
            resilience.append({"removed_fraction": frac, "norm_retained": 1.0})
        else:
            thresh = flat_abs[min(len(flat_abs) - 1, int(frac * len(flat_abs)))]
            W_les = np.where(np.abs(W_sub) >= thresh, W_sub, 0.0)
            resilience.append({"removed_fraction": frac, "norm_retained": round(float(np.linalg.norm(W_les) / max(base_norm, 1e-9)), 4)})

    return {
        "fixed_point_converged": bool(sol.success),
        "jacobian_max_real_eig": round(max_real, 5),
        "locally_stable": locally_stable,
        "eig_real": np.round(np.real(eigs), 4).tolist(),
        "eig_imag": np.round(np.imag(eigs), 4).tolist(),
        "ei_balance_ratio": round(ei_ratio, 4),
        "structural_functional_corr": round(float(np.nan_to_num(struct_fc_corr, nan=0.0)), 4),
        "pca_explained_variance_ratio": [round(float(x), 4) for x in evr[:5]],
        "pca_trajectory_2d": np.round(proj[:100], 4).tolist(),
        "resilience_curve": resilience,
        "epistemic_note": "Local Jacobian stability does not guarantee global attractor stability across arbitrary trajectories.",
    }

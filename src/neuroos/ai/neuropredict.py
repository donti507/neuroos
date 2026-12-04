"""Track F: NeuroPredict intervention outcome prediction with interpretable baselines & OOD checks."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation

if TYPE_CHECKING:
    from neuroos.api.contracts import NeuroOSBackend


def train_and_evaluate_predictor(
    backend: NeuroOSBackend,
    *,
    dataset_version: str = "fafb",
    n_samples: int = 24,
    seed: int = 0,
) -> dict[str, Any]:
    """Train Ridge, RandomForest, and GP predictors on simulation-generated single-neuron silencing deltas."""
    g = backend._load_graph(dataset_version)
    W_signed = g.signed_normalized_matrix()
    from scipy import sparse as _sp

    W_csr = _sp.csr_matrix(W_signed)
    signs = np.asarray(g.signs, dtype=np.float64)
    n_total = W_csr.shape[0]

    base_cfg = SimulationConfig(
        dataset_version=dataset_version,
        model_type="lif",
        solver="exp_euler",
        duration_ms=40.0,
        device="cpu",
        stimulus=StimulusSpec(kind="constant", amplitude=2.1, start_ms=0.0, end_ms=40.0),
    )
    base_res = run_biological_simulation(base_cfg, W_signed=W_csr, signs=signs)
    base_rate = float(base_res["mean_firing_rate_hz"])

    rng = np.random.default_rng(seed)
    chosen = rng.choice(n_total, size=min(n_samples, n_total), replace=False)

    X_rows: list[list[float]] = []
    y_vals: list[float] = []
    for idx in chosen:
        out_w = float(np.sum(np.abs(W_signed[idx, :])))
        in_w = float(np.sum(np.abs(W_signed[:, idx])))
        out_deg = float(np.count_nonzero(W_signed[idx, :]))
        s_val = float(signs[idx])
        X_rows.append([out_w, in_w, out_deg, s_val])

        W_mod = W_csr.tolil()
        W_mod[int(idx), :] = 0.0
        r_pert = run_biological_simulation(base_cfg, W_signed=W_mod.tocsr(), signs=signs)
        y_vals.append(float(r_pert["mean_firing_rate_hz"]) - base_rate)

    X = np.asarray(X_rows, dtype=np.float64)
    y = np.asarray(y_vals, dtype=np.float64)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=seed)

    models: dict[str, Any] = {
        "ridge": Ridge(alpha=1.0),
        "random_forest": RandomForestRegressor(n_estimators=50, random_state=seed),
        "gaussian_process": GaussianProcessRegressor(kernel=RBF(1.0) + WhiteKernel(1e-3), random_state=seed),
    }
    benchmarks: dict[str, dict[str, float]] = {}
    gp_std_mean = 0.0
    for name, mdl in models.items():
        mdl.fit(X_tr, y_tr)
        if name == "gaussian_process":
            preds, stds = mdl.predict(X_te, return_std=True)
            gp_std_mean = float(np.mean(stds))
        else:
            preds = mdl.predict(X_te)
        benchmarks[name] = {
            "test_mae_hz": round(float(mean_absolute_error(y_te, preds)), 4),
            "test_r2": round(float(r2_score(y_te, preds)) if len(y_te) >= 2 and np.std(y_te) > 1e-9 else 0.0, 4),
        }

    mu = np.mean(X_tr, axis=0)
    sd = np.maximum(np.std(X_tr, axis=0), 1e-6)
    ood_scores = np.linalg.norm((X_te - mu) / sd, axis=1)

    return {
        "dataset_version": dataset_version,
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "leakage_prevented": True,
        "benchmarks": benchmarks,
        "gp_mean_uncertainty_hz": round(gp_std_mean, 4),
        "max_test_ood_zscore": round(float(np.max(ood_scores)), 3),
        "epistemic_note": "Trained strictly on simulation-generated perturbations; NOT an experimentally validated biological predictor.",
    }

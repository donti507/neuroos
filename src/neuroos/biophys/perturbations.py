"""Track E: Configurable in-silico neural perturbation experiments with matched controls & effect sizes."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from scipy import sparse

from neuroos.biophys.engine import run_biological_simulation
from neuroos.biophys.models import SimulationConfig, StimulusSpec

PerturbationKind = Literal[
    "silencing",
    "activation",
    "optogenetic_pulse",
    "synaptic_blocking",
    "weight_scaling",
    "connectivity_lesion",
    "noise_injection",
    "delay_perturbation",
]


def run_perturbation_experiment(
    base_config: SimulationConfig,
    *,
    kind: PerturbationKind,
    target_indices: list[int],
    W_signed: sparse.csr_matrix,
    signs: np.ndarray,
    magnitude: float = 0.0,
    n_trials: int = 3,
    n_random_controls: int = 2,
) -> dict[str, Any]:
    """Run baseline vs perturbation vs matched random controls across repeated seeds."""
    n = W_signed.shape[0]
    valid_targets = [i for i in target_indices if 0 <= i < n]
    if not valid_targets:
        valid_targets = list(range(min(10, n)))

    def _apply_protocol(cfg: SimulationConfig, idxs: list[int]) -> tuple[SimulationConfig, sparse.csr_matrix]:
        W_mod = W_signed.copy()
        if kind == "silencing":
            # Zero outgoing weights from targeted neurons
            W_lil = W_mod.tolil()
            for i in idxs:
                W_lil[i, :] = 0.0
            W_mod = W_lil.tocsr()
            return cfg, W_mod
        if kind == "synaptic_blocking" or kind == "connectivity_lesion":
            W_lil = W_mod.tolil()
            for i in idxs:
                W_lil[:, i] = 0.0
            return cfg, W_lil.tocsr()
        if kind == "weight_scaling":
            return cfg.model_copy(update={"weight_scale": float(cfg.weight_scale * magnitude)}), W_mod
        if kind == "activation":
            return cfg.model_copy(
                update={"stimulus": StimulusSpec(kind="constant", amplitude=float(cfg.stimulus.amplitude + magnitude), target_indices=idxs, end_ms=cfg.duration_ms)}
            ), W_mod
        if kind == "optogenetic_pulse":
            return cfg.model_copy(
                update={"stimulus": StimulusSpec(kind="pulse", amplitude=float(max(1.0, magnitude)), freq_hz=20.0, target_indices=idxs, end_ms=cfg.duration_ms)}
            ), W_mod
        if kind == "noise_injection":
            return cfg.model_copy(update={"noise_std": float(cfg.noise_std + abs(magnitude))}), W_mod
        if kind == "delay_perturbation":
            return cfg.model_copy(update={"delay_ms": float(min(25.0, max(0.0, cfg.delay_ms + magnitude)))}), W_mod
        return cfg, W_mod

    base_rates: list[float] = []
    pert_rates: list[float] = []
    ctrl_rates: list[float] = []
    rng = np.random.default_rng(base_config.seed)

    for trial in range(n_trials):
        c_base = base_config.model_copy(update={"seed": base_config.seed + trial})
        r_b = run_biological_simulation(c_base, W_signed=W_signed, signs=signs)
        base_rates.append(float(r_b["mean_firing_rate_hz"]))

        c_p, W_p = _apply_protocol(c_base, valid_targets)
        r_p = run_biological_simulation(c_p, W_signed=W_p, signs=signs)
        pert_rates.append(float(r_p["mean_firing_rate_hz"]))

    for ctrl_i in range(n_random_controls):
        rand_idxs = rng.choice(n, size=min(len(valid_targets), n), replace=False).tolist()
        c_ctrl_base = base_config.model_copy(update={"seed": base_config.seed + ctrl_i})
        c_c, W_c = _apply_protocol(c_ctrl_base, rand_idxs)
        r_c = run_biological_simulation(c_c, W_signed=W_c, signs=signs)
        ctrl_rates.append(float(r_c["mean_firing_rate_hz"]))

    b_arr = np.asarray(base_rates, dtype=np.float64)
    p_arr = np.asarray(pert_rates, dtype=np.float64)
    diffs = p_arr - b_arr
    pooled_sd = float(np.sqrt(0.5 * (np.var(b_arr) + np.var(p_arr)))) if n_trials > 1 else 0.0
    cohens_d = float(np.mean(diffs) / pooled_sd) if pooled_sd > 1e-9 else 0.0

    return {
        "protocol": kind,
        "n_targets": len(valid_targets),
        "n_trials": n_trials,
        "baseline_rates_hz": [round(x, 4) for x in base_rates],
        "perturbed_rates_hz": [round(x, 4) for x in pert_rates],
        "random_control_rates_hz": [round(x, 4) for x in ctrl_rates],
        "mean_delta_hz": round(float(np.mean(diffs)), 4),
        "cohens_d": round(cohens_d, 4),
        "epistemic_tag": "IN_SILICO_CAUSAL",
        "disclaimer": (
            "Computational perturbation in exploratory biophysical model; NOT a validated prediction of a biological experiment."
        ),
    }

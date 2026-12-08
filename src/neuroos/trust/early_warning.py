"""NeuroTrust: Frozen X2b 10-step bump-loss early-warning scorer (Confirmatory P3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import numpy as np
from scipy.linalg import eigvals
from scipy.special import softmax

from neuroos.twin.simulator import advance_microsteps

EarlyWarningLabel = Literal["VERIFIED", "EXPERIMENTAL"]

DEFAULT_FROZEN_MODEL_PATH = (
    Path(__file__).resolve().parents[3]
    / "references"
    / "chessfly"
    / "new_study"
    / "results_v3"
    / "x2b_frozen_model.json"
)


def early_warning_label(hold_trained_compass_rate: bool) -> EarlyWarningLabel:
    """Return VERIFIED for hold-trained compass rate models only; EXPERIMENTAL otherwise."""
    return "VERIFIED" if hold_trained_compass_rate else "EXPERIMENTAL"


def load_frozen_x2b_model(model_path: str | Path | None = None) -> dict[str, Any]:
    """Load the frozen X2b multinomial logistic model without refitting."""
    if model_path is not None:
        path = Path(model_path)
    elif DEFAULT_FROZEN_MODEL_PATH.exists():
        path = DEFAULT_FROZEN_MODEL_PATH
    else:
        path = (
            Path.home()
            / ".neuroos"
            / "references"
            / "chessfly"
            / "new_study"
            / "results_v3"
            / "x2b_frozen_model.json"
        )
    if not path.exists():
        raise FileNotFoundError(f"Missing frozen X2b model JSON: {path}")
    model = json.loads(path.read_text(encoding="utf-8"))
    required = ("K", "feature_order", "classes", "coefficients", "intercept", "scaler", "protocol")
    missing = [key for key in required if key not in model]
    if missing:
        raise ValueError(f"Frozen X2b model missing required keys: {missing}")
    return model


def _quotient(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    """Safe elementwise division returning NaN where denominator is non-positive or non-finite."""
    denom = np.broadcast_to(denominator, numerator.shape)
    return np.divide(
        numerator,
        denom,
        where=(denom > 0) & np.isfinite(denom),
        out=np.full_like(denom, np.nan, dtype=np.float64),
    )


def _read_epg_heading(
    state: np.ndarray,
    epg_mask: np.ndarray,
    readout: np.ndarray,
    offset: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Decode heading angle (rad) and EPG L2 activity norm from state."""
    activity = np.maximum(state[..., epg_mask], 0).astype(np.float64)
    xy = activity @ readout.astype(np.float64) + offset.astype(np.float64)
    return np.arctan2(xy[..., 1], xy[..., 0]), np.linalg.norm(activity, axis=-1)


def _perturbed_radii(
    perturbed: np.ndarray,
    active: np.ndarray,
    alpha: float = 0.5,
) -> np.ndarray:
    """Spectral radii of the micro-step Jacobians at a fixed ReLU mask."""
    indices = np.flatnonzero(active)
    inactive_eigenvalue = 1.0 - alpha if not active.all() else 0.0
    if not len(indices):
        return np.full(len(perturbed), inactive_eigenvalue, dtype=np.float64)
    blocks = alpha * perturbed[:, indices[:, None], indices].astype(np.float64)
    diag = np.arange(len(indices))
    blocks[:, diag, diag] += 1.0 - alpha
    radii = [
        np.abs(eigvals(block, overwrite_a=True, check_finite=False)).max()
        for block in blocks
    ]
    return np.maximum(radii, inactive_eigenvalue)


def _radii_at_window(
    state: np.ndarray,
    perturbed: np.ndarray,
    lost: np.ndarray,
    alpha: float = 0.5,
) -> np.ndarray:
    """Compute perturbed micro-step Jacobian spectral radius for each non-lost start."""
    values = np.full(lost.shape, np.nan, dtype=np.float64)
    for i, weights in enumerate(perturbed):
        eligible = np.flatnonzero(~lost[i])
        if not len(eligible):
            continue
        masks, ids = np.unique(state[i, eligible] > 0, axis=0, return_inverse=True)
        radii = [_perturbed_radii(weights[None], mask, alpha=alpha)[0] for mask in masks]
        values[i, eligible] = np.asarray(radii, dtype=np.float64)[ids]
    return values


def compute_p3_features(
    weights: np.ndarray,
    perturbed: np.ndarray,
    bias: np.ndarray,
    cue_weights: np.ndarray,
    er_mask: np.ndarray,
    epg_mask: np.ndarray,
    readout: np.ndarray,
    offset: np.ndarray,
    scales: np.ndarray | tuple[float, ...],
    *,
    cue_headings: np.ndarray | None = None,
    n_headings: int = 64,
    cue_steps: int = 5,
    k_steps: int = 10,
    micro_steps: int = 2,
    alpha: float = 0.5,
) -> dict[str, np.ndarray]:
    """Compute 10-step P3 early-warning features matching ChessFly's confirm_p3_early_warning.py."""
    sim_dtype = weights.dtype
    if cue_headings is None:
        headings = np.linspace(-np.pi, np.pi, n_headings + 1, dtype=np.float32)[:-1]
    else:
        headings = np.asarray(cue_headings, dtype=sim_dtype)

    cue = np.column_stack((np.cos(headings), np.sin(headings), np.ones_like(headings))).astype(sim_dtype)
    stimulus = (cue @ cue_weights.astype(sim_dtype)) * er_mask + bias.astype(sim_dtype)
    initial = np.zeros_like(stimulus)
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(cue_steps):
            initial = advance_microsteps(initial, weights, stimulus, alpha=alpha, micro_steps=micro_steps)

    matrices = np.concatenate((weights[None], perturbed.astype(sim_dtype)), axis=0)
    state = np.broadcast_to(initial, (len(matrices), *initial.shape)).copy()
    _, initial_amp = _read_epg_heading(initial, epg_mask, readout, offset)
    start_activity = np.maximum(initial[:, epg_mask], 0).astype(np.float64)
    changed = np.zeros((len(perturbed), *start_activity.shape), dtype=bool)
    lost = np.broadcast_to(~np.isfinite(initial_amp) | (initial_amp <= 0), state.shape[:2]).copy()

    bias_sim = bias.astype(sim_dtype)
    early_lost = np.zeros(perturbed.shape[:1] + initial.shape[:1], dtype=bool)
    early_ratio = np.full(early_lost.shape, np.nan, dtype=np.float64)
    mask_change = np.full(early_lost.shape, np.nan, dtype=np.float64)
    rho_current = np.full(early_lost.shape, np.nan, dtype=np.float64)

    with np.errstate(over="ignore", invalid="ignore"):
        for step in range(1, k_steps + 1):
            for _ in range(micro_steps):
                before = state[1:, :, epg_mask] > 0
                state = advance_microsteps(state, matrices, bias_sim, alpha=alpha, micro_steps=1)
                changed |= before != (state[1:, :, epg_mask] > 0)
            _, amplitude = _read_epg_heading(state, epg_mask, readout, offset)
            ratio = _quotient(amplitude, initial_amp)
            lost |= (ratio < 0.5) | (ratio > 2.0) | ~np.isfinite(ratio) | ~np.isfinite(state).all(axis=-1)
            if step == k_steps:
                early_lost = lost[1:].copy()
                early_ratio = ratio[1:].copy()
                mask_change = _quotient(
                    (changed * start_activity).sum(axis=-1),
                    start_activity.sum(axis=-1),
                )
                mask_change[early_lost] = np.nan
                rho_current = _radii_at_window(state[1:], perturbed, early_lost, alpha=alpha)

    scales_arr = np.asarray(scales, dtype=np.float64)
    n_h = len(headings)
    return {
        "rho_current": rho_current.ravel(),
        "epg_activity_mask_change": mask_change.ravel(),
        "log_scale": np.log(np.repeat(scales_arr, n_h)),
        "already_lost_by_K": early_lost.ravel(),
        "epg_norm_ratio_K": early_ratio.ravel(),
        "scale": np.repeat(scales_arr, n_h),
        "start": np.tile(np.arange(n_h), len(scales_arr)),
    }


def score_from_features(
    features: dict[str, np.ndarray],
    frozen_model: dict[str, Any] | None = None,
    *,
    hold_trained_compass_rate: bool = True,
) -> dict[str, Any]:
    """Apply frozen X2b coefficients to precomputed P3 features without refitting."""
    model = frozen_model if frozen_model is not None else load_frozen_x2b_model()
    feature_names = list(model["feature_order"])
    matrix = np.column_stack([np.asarray(features[name], dtype=np.float64) for name in feature_names])
    finite_mask = np.isfinite(matrix).all(axis=1)

    scaler = model["scaler"]
    mean = np.asarray(scaler["mean"], dtype=np.float64)
    scale = np.asarray(scaler["scale"], dtype=np.float64)
    coef = np.asarray(model["coefficients"], dtype=np.float64)
    intercept = np.asarray(model["intercept"], dtype=np.float64)

    n_rows = len(matrix)
    probs_by_class: dict[str, np.ndarray] = {
        cls: np.full(n_rows, np.nan, dtype=np.float64) for cls in model["classes"]
    }
    if finite_mask.any():
        z = (matrix[finite_mask] - mean) / scale
        probs = softmax(z @ coef.T + intercept, axis=1)
        for idx, cls in enumerate(model["classes"]):
            probs_by_class[cls][finite_mask] = probs[:, idx]

    prob_any_loss = 1.0 - probs_by_class["intact"]
    label = early_warning_label(hold_trained_compass_rate)
    return {
        **features,
        **{f"prob_{cls}": arr for cls, arr in probs_by_class.items()},
        "prob_any_loss": prob_any_loss,
        "label": label,
        "epistemic_status": label,
    }


def score_p3_bump_loss(
    weights: np.ndarray,
    perturbed: np.ndarray,
    bias: np.ndarray,
    cue_weights: np.ndarray,
    er_mask: np.ndarray,
    epg_mask: np.ndarray,
    readout: np.ndarray,
    offset: np.ndarray,
    scales: np.ndarray | tuple[float, ...],
    *,
    frozen_model: dict[str, Any] | None = None,
    hold_trained_compass_rate: bool = True,
    cue_headings: np.ndarray | None = None,
    n_headings: int = 64,
) -> dict[str, Any]:
    """Compute 10-step bump-loss early-warning probabilities using the frozen X2b model."""
    model = frozen_model if frozen_model is not None else load_frozen_x2b_model()
    protocol = model["protocol"]
    features = compute_p3_features(
        weights=weights,
        perturbed=perturbed,
        bias=bias,
        cue_weights=cue_weights,
        er_mask=er_mask,
        epg_mask=epg_mask,
        readout=readout,
        offset=offset,
        scales=scales,
        cue_headings=cue_headings,
        n_headings=n_headings,
        cue_steps=int(protocol["cue_steps"]),
        k_steps=int(model["K"]),
        micro_steps=int(protocol["micro_steps_per_model_step"]),
        alpha=float(protocol["alpha"]),
    )
    return score_from_features(
        features,
        frozen_model=model,
        hold_trained_compass_rate=hold_trained_compass_rate,
    )

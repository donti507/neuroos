"""NeuroTrust: Slow-subspace drift theory (H1), spectral stability, and weight-scale fragility."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.linalg import eig, eigvals

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus
from neuroos.twin.simulator import simulate_hold, wrap_angle


def slow_projection_checked(
    jacobian: np.ndarray,
    cutoff: float = 0.97,
    cond_threshold: float = 1e12,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Compute biorthogonal slow projector with explicit conditioning and empty-subspace diagnostics.

    Never silently substitutes a pseudoinverse for an ill-conditioned biorthogonal overlap matrix.
    """
    values, left, right = eig(jacobian, left=True, right=True, check_finite=False)
    keep = np.abs(values) > cutoff
    right_k = right[:, keep]
    left_rows = left[:, keep].conj().T

    if not keep.any():
        return right_k, left_rows, {
            "empty_slow_subspace": True,
            "n_slow_modes": 0,
            "condition_number": float("nan"),
            "orthogonality_residual": float("nan"),
            "valid": False,
            "reason": f"No Jacobian eigenvalues with |lambda| > {cutoff}",
        }

    overlap = left_rows @ right_k
    if not (np.isfinite(overlap).all() and np.isfinite(right_k).all() and np.isfinite(left_rows).all()):
        return right_k, np.empty_like(left_rows), {
            "empty_slow_subspace": False,
            "n_slow_modes": int(keep.sum()),
            "condition_number": float("nan"),
            "orthogonality_residual": float("nan"),
            "valid": False,
            "reason": "Non-finite slow-subspace eigenvectors",
        }
    cond_overlap = float(np.linalg.cond(overlap))
    cond_right = float(np.linalg.cond(right_k))
    cond_left = float(np.linalg.cond(left_rows))
    cond = max(cond_overlap, cond_right, cond_left)
    if not np.isfinite(cond) or cond > cond_threshold:
        return right_k, np.empty_like(left_rows), {
            "empty_slow_subspace": False,
            "n_slow_modes": int(keep.sum()),
            "condition_number": cond,
            "orthogonality_residual": float("nan"),
            "valid": False,
            "reason": f"Ill-conditioned slow-subspace basis/overlap (cond={cond:.3e} > {cond_threshold:.1e})",
        }

    try:
        dual_left = np.linalg.solve(overlap, left_rows)
    except np.linalg.LinAlgError as exc:
        return right_k, np.empty_like(left_rows), {
            "empty_slow_subspace": False,
            "n_slow_modes": int(keep.sum()),
            "condition_number": cond,
            "orthogonality_residual": float("nan"),
            "valid": False,
            "reason": f"Singular biorthogonal overlap matrix: {exc}",
        }

    residual = float(np.linalg.norm(dual_left @ right_k - np.eye(right_k.shape[1])))
    return right_k, dual_left, {
        "empty_slow_subspace": False,
        "n_slow_modes": int(keep.sum()),
        "condition_number": cond,
        "orthogonality_residual": residual,
        "valid": True,
        "reason": "ok",
    }


def slow_projection(
    jacobian: np.ndarray,
    cutoff: float = 0.97,
    cond_threshold: float = 1e12,
) -> tuple[np.ndarray, np.ndarray]:
    """Return right eigenvectors and biorthogonal dual left rows for |lambda| > cutoff."""
    right_k, dual_left, info = slow_projection_checked(jacobian, cutoff=cutoff, cond_threshold=cond_threshold)
    if not info["empty_slow_subspace"] and not info["valid"]:
        raise ValueError(info["reason"])
    return right_k, dual_left


def jacobian_spectrum(
    states: np.ndarray,
    weights: np.ndarray,
    alpha: float = 0.5,
    stride: int = 8,
    *,
    mode: str = "equilibrium_j1_sq",
    bias_u: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compute per-state and summary top-2 Jacobian eigenvalue moduli and flag |lambda_1| > 1.

    Modes:
      - 'equilibrium_j1_sq' (default, backward-compatible): J_2 = J(h_i)^2 assuming fixed active mask.
      - 'chain_rule_2step': Exact 2-microstep composite Jacobian J(h_i) @ J(h_1) where
        h_1 = (1 - alpha) * h_i + alpha * (relu(h_i) @ W + bias_u).
    """
    if stride <= 0:
        raise ValueError(f"stride must be positive, got {stride}")
    if len(states) == 0:
        raise ValueError("states must be non-empty")
    if mode not in {"equilibrium_j1_sq", "chain_rule_2step"}:
        raise ValueError(f"Unsupported jacobian_spectrum mode: {mode!r}")
    n = weights.shape[0]
    eye = np.eye(n, dtype=np.float64)
    u = np.zeros(n, dtype=np.float64) if bias_u is None else np.asarray(bias_u, dtype=np.float64)
    mults = []
    for i in range(0, len(states), stride):
        h0 = states[i]
        active0 = (h0 > 0).astype(np.float64)
        j0 = (1.0 - alpha) * eye + alpha * active0[:, None] * weights
        if mode == "chain_rule_2step":
            h1 = (1.0 - alpha) * h0 + alpha * (np.maximum(h0, 0.0) @ weights + u)
            active1 = (h1 > 0).astype(np.float64)
            j1 = (1.0 - alpha) * eye + alpha * active1[:, None] * weights
            j_comp = j0 @ j1
        else:
            j_comp = j0 @ j0
        eigs = np.sort(np.abs(eigvals(j_comp, overwrite_a=True, check_finite=False)))[::-1][:2]
        mults.append(eigs)
    arr = np.asarray(mults, dtype=np.float64)
    lam1_arr = arr[:, 0]
    lam2_arr = arr[:, 1]
    lam1_mean = float(np.mean(lam1_arr))
    lam2_mean = float(np.mean(lam2_arr))
    lam1_max = float(np.max(lam1_arr))
    frac_unstable = float(np.mean(lam1_arr > 1.0))
    unstable_amplitude = bool(lam1_max > 1.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        per_state_rod = np.where(lam1_arr < 1.0, np.log(np.maximum(lam2_arr, 1e-12)) / np.log(lam1_arr), np.nan)
    rod_summary = float(np.log(max(lam2_mean, 1e-12)) / np.log(lam1_mean)) if lam1_mean < 1.0 else float("nan")
    return {
        "mode": mode,
        "lam1": lam1_mean,
        "lam2": lam2_mean,
        "lam1_max": lam1_max,
        "frac_unstable": frac_unstable,
        "unstable_amplitude": unstable_amplitude,
        "return_over_drift": rod_summary,
        "lam1_per_state": lam1_arr,
        "lam2_per_state": lam2_arr,
        "return_over_drift_per_state": per_state_rod,
    }


def _follow_bump(theta: np.ndarray, speed: np.ndarray, long_steps: int = 200) -> np.ndarray:
    good = np.isfinite(theta) & np.isfinite(speed)
    knots, knot_ids = np.unique(theta[good] % (2.0 * np.pi), return_inverse=True)
    if len(knots) < 2:
        return np.full_like(theta, np.nan)
    values = np.bincount(knot_ids, weights=speed[good]) / np.bincount(knot_ids)
    angles = theta.copy()
    for _ in range(long_steps):
        angles = wrap_angle(angles + np.interp(angles, knots, values, period=2.0 * np.pi))
    return wrap_angle(angles - theta)


def predict_slow_subspace_drift(
    ring: np.ndarray,
    theta: np.ndarray,
    weights: np.ndarray,
    perturbed_weights: np.ndarray,
    epg_mask: np.ndarray,
    readout: np.ndarray,
    offset: np.ndarray,
    alpha: float = 0.5,
    local_steps: int = 5,
    long_steps: int = 200,
    cutoff: float = 0.97,
    cond_threshold: float = 1e12,
    min_valid_fraction: float = 0.75,
    epistemic_tag: EpistemicStatus = EpistemicStatus.EXPLORATORY,
) -> dict[str, Any]:
    """Predict 200-step drift and perturbed spectral radius via frozen slow-subspace theory (H1)."""
    epg_idx = np.flatnonzero(epg_mask > 0)
    epg_R = readout[epg_idx]
    delta_w = perturbed_weights.astype(np.float64) - weights
    forcing = np.maximum(ring, 0.0) @ delta_w

    xy = np.maximum(ring[:, epg_idx], 0.0) @ epg_R + offset
    magnitude = np.linalg.norm(xy, axis=1)
    angle_tangent = np.column_stack((-np.sin(theta), np.cos(theta)))
    unit_grad = np.divide(angle_tangent, magnitude[:, None], out=np.zeros_like(angle_tangent), where=magnitude[:, None] > 0)
    gradient = np.zeros_like(ring, dtype=np.float64)
    gradient[:, epg_idx] = (unit_grad @ epg_R.T) * (ring[:, epg_idx] > 0)

    speed = np.full(len(theta), np.nan, dtype=np.float64)
    rho_max = 0.0
    max_cond = 0.0
    max_res = 0.0
    any_empty = False
    any_ill_conditioned = False
    identity = np.eye(weights.shape[0], dtype=np.float64)
    masks, mask_ids = np.unique(ring > 0, axis=0, return_inverse=True)

    for mask_id, active in enumerate(masks):
        headings = np.flatnonzero((mask_ids == mask_id) & (magnitude > 0))
        if not len(headings):
            continue
        jacobian = (1.0 - alpha) * identity + alpha * active[:, None] * weights
        jacobian2 = jacobian @ jacobian
        push = alpha * (forcing[headings] @ (identity + jacobian))
        right, dual_left, info = slow_projection_checked(jacobian, cutoff=cutoff, cond_threshold=cond_threshold)

        if info["empty_slow_subspace"]:
            any_empty = True
            speed[headings] = np.nan
        elif not info["valid"]:
            any_ill_conditioned = True
            max_cond = max(max_cond, float(info["condition_number"]))
            speed[headings] = np.nan
        else:
            max_cond = max(max_cond, float(info["condition_number"]))
            max_res = max(max_res, float(info["orthogonality_residual"]))
            ang_grad = gradient[headings].T
            acc = np.zeros_like(ang_grad)
            for _ in range(local_steps):
                acc = ang_grad + jacobian2 @ acc
            projected = (right @ (dual_left @ acc)).real
            speed[headings] = np.einsum("hn,nh->h", push, projected) / local_steps

        active_idx = np.flatnonzero(active)
        inactive_eig = 1.0 - alpha if not active.all() else 0.0
        if len(active_idx):
            block = alpha * perturbed_weights[np.ix_(active_idx, active_idx)].astype(np.float64)
            diag = np.arange(len(active_idx))
            block[diag, diag] += 1.0 - alpha
            rho = float(np.abs(eigvals(block, overwrite_a=True, check_finite=False)).max())
            rho_max = max(rho_max, rho, inactive_eig)
        else:
            rho_max = max(rho_max, inactive_eig)

    speed[magnitude == 0] = np.nan
    valid_heading = np.isfinite(speed)
    valid_fraction = float(np.mean(valid_heading))
    valid = bool(valid_fraction >= min_valid_fraction and np.any(valid_heading))
    if not valid and epistemic_tag in (EpistemicStatus.CONFIRMATORY_PASSED, EpistemicStatus.CONFIRMATORY_FAILED):
        raise ValueError("Cannot tag an invalid slow-subspace prediction as CONFIRMATORY")

    if int(np.sum(valid_heading)) >= 2:
        predicted_200 = _follow_bump(theta, speed, long_steps=long_steps)
        predicted_200[~valid_heading] = np.nan
    else:
        predicted_200 = np.full_like(theta, np.nan)

    return {
        "local_speed": speed,
        "predicted_change_200": predicted_200,
        "rho_max": float(rho_max),
        "empty_slow_subspace": any_empty,
        "ill_conditioned": any_ill_conditioned,
        "max_condition_number": float(max_cond),
        "max_orthogonality_residual": float(max_res),
        "valid_heading": valid_heading,
        "valid_fraction": valid_fraction,
        "valid": valid,
        "epistemic_tag": epistemic_tag.value,
    }


def weight_scale_fragility(
    graph: ConnectomeGraph,
    params: CircuitParams,
    headings: np.ndarray,
    scales: tuple[float, ...] = (0.98, 0.99, 1.0, 1.01, 1.02),
    steps: int = 40,
) -> dict[float, float]:
    """Evaluate 40-step hold error across uniform weight-scale perturbations."""
    W0 = graph.signed_normalized_matrix()
    masks = graph.family_masks()
    return {
        sc: simulate_hold(W0, masks, params, headings, steps=steps, scale=sc, epistemic_tag=EpistemicStatus.ESTABLISHED_V2).error_40
        for sc in scales
    }

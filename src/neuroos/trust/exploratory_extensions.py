"""NeuroTrust EXPLORATORY extensions: M1 growth, M5 mode-resolved drift, non-normal & specificity."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.linalg import eigvals, schur
from scipy.stats import rankdata

from neuroos.core.contracts import EpistemicStatus
from neuroos.trust.slow_subspace import _follow_bump, slow_projection_checked
from neuroos.twin.simulator import wrap_angle


def _active_block_rho(weights: np.ndarray, active: np.ndarray, alpha: float = 0.5) -> float:
    """Spectral radius of the 1-microstep Jacobian J1 = (1-alpha)I + alpha*D*W."""
    idx = np.flatnonzero(active)
    inactive_eig = 1.0 - alpha if not active.all() else 0.0
    if not len(idx):
        return float(inactive_eig)
    block = alpha * weights[np.ix_(idx, idx)].astype(np.float64)
    diag = np.arange(len(idx))
    block[diag, diag] += 1.0 - alpha
    rho = float(np.abs(eigvals(block, overwrite_a=True, check_finite=False)).max())
    return max(rho, inactive_eig)


def m1_finite_time_growth(
    ring: np.ndarray,
    weights_base: np.ndarray,
    weights_pert: np.ndarray,
    *,
    horizon_steps: int = 200,
    alpha: float = 0.5,
    compute_transient_gain: bool = False,
) -> dict[str, Any]:
    """M1 (EXPLORATORY): Baseline-referenced, start-resolved finite-time growth index.

    z_theta = 2*T * (ln rho'_theta - ln rho_{0,theta}), where rho is the 1-microstep
    spectral radius and 2*T is the number of micro-steps over horizon_steps full steps.
    Optionally computes non-normal finite-horizon gain Gamma_T = (1/(2T)) ln max_{k<=T} ||J'^2k||_2.
    """
    masks, mask_ids = np.unique(ring > 0, axis=0, return_inverse=True)
    rho0_mask = np.array([_active_block_rho(weights_base, m, alpha) for m in masks], dtype=np.float64)
    rhop_mask = np.array([_active_block_rho(weights_pert, m, alpha) for m in masks], dtype=np.float64)

    rho0_theta = rho0_mask[mask_ids]
    rho_theta = rhop_mask[mask_ids]
    delta_rho = rho_theta - rho0_theta
    z_theta = 2.0 * horizon_steps * (np.log(np.maximum(rho_theta, 1e-12)) - np.log(np.maximum(rho0_theta, 1e-12)))

    gamma_t = None
    if compute_transient_gain:
        if horizon_steps < 1:
            raise ValueError(f"horizon_steps must be >= 1, got {horizon_steps}")
        n = weights_pert.shape[0]
        eye = np.eye(n, dtype=np.float64)
        gamma_mask = np.empty(len(masks), dtype=np.float64)
        for mid, active in enumerate(masks):
            j1 = (1.0 - alpha) * eye + alpha * active[:, None] * weights_pert
            j2 = j1 @ j1
            cur = eye
            max_norm = 1.0
            for _ in range(1, horizon_steps + 1):
                cur = cur @ j2
                if float(np.linalg.norm(cur, "fro")) > max_norm:
                    spec_norm = float(np.sqrt(max(float(np.linalg.eigvalsh(cur.T @ cur)[-1]), 0.0)))
                    max_norm = max(max_norm, spec_norm)
            gamma_mask[mid] = np.log(max(max_norm, 1e-12)) / (2.0 * horizon_steps)
        gamma_t = gamma_mask[mask_ids]

    return {
        "rho0_theta": rho0_theta,
        "rho_theta": rho_theta,
        "delta_rho_theta": delta_rho,
        "z_theta": z_theta,
        "gamma_T": gamma_t,
        "horizon_steps": int(horizon_steps),
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }


def _geometric_sum(lam2: np.ndarray, n_steps: int) -> np.ndarray:
    """Exact finite geometric sum S_n(lam^2) = sum_{k=0}^{n-1} lam^{2k}."""
    out = np.empty_like(lam2, dtype=np.complex128)
    near_one = np.abs(1.0 - lam2) < 1e-10
    out[near_one] = float(n_steps)
    far = ~near_one
    out[far] = (1.0 - lam2[far] ** n_steps) / (1.0 - lam2[far])
    return out


def m5_mode_resolved_drift(
    ring: np.ndarray,
    theta: np.ndarray,
    weights: np.ndarray,
    perturbed_weights: np.ndarray,
    epg_mask: np.ndarray,
    readout: np.ndarray,
    offset: np.ndarray,
    *,
    horizon_steps: int = 200,
    alpha: float = 0.5,
    cutoff: float = 0.97,
    cond_threshold: float = 1e12,
) -> dict[str, Any]:
    """M5 (EXPLORATORY): Mode-resolved finite-time drift using exact geometric sums S_T(lambda_i^2).

    Carefully distinguishes:
      - direct_displacement: sum_i S_T(lambda_i^2) * (p r_i) * (l_i g) at fixed heading
      - follow_bump_200: integrates effective speed v_eff = direct_displacement / T around the ring
        (avoiding the 200x double-counting ambiguity if S_T were passed directly into Euler steps).
    """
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

    direct_disp = np.full(len(theta), np.nan, dtype=np.float64)
    eff_speed = np.full(len(theta), np.nan, dtype=np.float64)
    per_mode_contributions: list[np.ndarray | None] = [None] * len(theta)
    identity = np.eye(weights.shape[0], dtype=np.float64)
    masks, mask_ids = np.unique(ring > 0, axis=0, return_inverse=True)

    any_empty = False
    any_ill = False
    regimes: list[str] = []

    for mask_id, active in enumerate(masks):
        headings = np.flatnonzero((mask_ids == mask_id) & (magnitude > 0))
        if not len(headings):
            continue
        jacobian = (1.0 - alpha) * identity + alpha * active[:, None] * weights
        push = alpha * (forcing[headings] @ (identity + jacobian))
        right, dual_left, info = slow_projection_checked(jacobian, cutoff=cutoff, cond_threshold=cond_threshold)
        if info["empty_slow_subspace"]:
            any_empty = True
            continue
        if not info["valid"]:
            any_ill = True
            continue

        # Biorthogonal modal eigenvalues: diag(U_dual * J * V)
        eigs = np.einsum("mn,nm->m", dual_left, jacobian @ right)
        lam2 = eigs ** 2
        s_t = _geometric_sum(lam2, horizon_steps)

        for mod in np.abs(eigs):
            if mod < 1.0 - 1e-4:
                regimes.append("pinned")
            elif mod <= 1.0 + 1e-4:
                regimes.append("near_neutral")
            else:
                regimes.append("unstable_growth")

        # p_mode = p @ V (H_m, m), g_mode = U_dual @ g (m, H_m)
        p_mode = push @ right
        g_mode = dual_left @ gradient[headings].T
        mode_terms = (p_mode * s_t[None, :] * g_mode.T).real
        disp = mode_terms.sum(axis=1)
        for local_i, h_idx in enumerate(headings):
            per_mode_contributions[int(h_idx)] = mode_terms[local_i]
        direct_disp[headings] = disp
        eff_speed[headings] = disp / float(horizon_steps)

    valid = not any_empty and not any_ill and bool(np.isfinite(eff_speed).any())
    follow_200 = _follow_bump(theta, eff_speed, long_steps=horizon_steps) if valid else np.full_like(theta, np.nan)
    large_angle_warning = bool(np.isfinite(direct_disp).any() and np.nanmax(np.abs(direct_disp)) > (np.pi / 2.0))
    return {
        "direct_displacement": direct_disp,
        "effective_speed": eff_speed,
        "follow_bump_200": follow_200,
        "per_mode_contributions": per_mode_contributions,
        "large_angle_warning": large_angle_warning,
        "regimes_observed": sorted(set(regimes)),
        "valid": valid,
        "empty_slow_subspace": any_empty,
        "ill_conditioned": any_ill,
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }


def non_normal_diagnostics(
    jacobian: np.ndarray,
    max_steps: int = 20,
) -> dict[str, Any]:
    """Compute Henrici departure from normality, spectral norm, and transient amplification max ||J^{2n}||_2."""
    if max_steps < 1:
        raise ValueError(f"max_steps must be >= 1, got {max_steps}")
    j_frob = float(np.linalg.norm(jacobian, "fro"))
    t_schur, _ = schur(jacobian, output="complex")
    diag_sq = float(np.sum(np.abs(np.diag(t_schur)) ** 2))
    henrici_rel = float(np.sqrt(max(j_frob ** 2 - diag_sq, 0.0)) / max(j_frob, 1e-12))

    j2 = jacobian @ jacobian
    cur = np.eye(jacobian.shape[0], dtype=np.float64)
    sample_steps = {1, 2, 3, 5, 8, 12, min(20, max_steps), max_steps}
    norms: dict[int, float] = {}
    for step in range(1, max_steps + 1):
        cur = cur @ j2
        if step in sample_steps:
            norms[step] = float(np.linalg.norm(cur, 2))
    best_step = max(norms, key=norms.__getitem__)
    return {
        "norm_2": float(np.linalg.norm(jacobian, 2)),
        "henrici_relative": henrici_rel,
        "transient_amp_max": float(norms[best_step]),
        "transient_amp_argmax_step": int(best_step),
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }


def trajectory_dependent_jacobian(
    h_init: np.ndarray,
    weights: np.ndarray,
    bias: np.ndarray,
    steps: int = 5,
    alpha: float = 0.5,
) -> np.ndarray:
    """Compute exact product of active-mask micro-step Jacobians along a single trajectory h(t)."""
    n = weights.shape[0]
    eye = np.eye(n, dtype=np.float64)
    h = h_init.astype(np.float64).copy()
    j_prod = eye.copy()
    for _ in range(steps):
        for _ in range(2):
            active = (h > 0).astype(np.float64)
            j_micro = (1.0 - alpha) * eye + alpha * active[:, None] * weights
            j_prod = j_prod @ j_micro
            h = (1.0 - alpha) * h + alpha * (np.maximum(h, 0.0) @ weights + bias)
    return j_prod


def perturbation_specificity_control(
    predictions_by_target: dict[str, np.ndarray],
    observations_by_target: dict[str, np.ndarray],
    lost_by_target: dict[str, np.ndarray],
) -> dict[str, Any]:
    """Compare matched-target correlation against mismatched-target null on the same source network."""
    targets = sorted(predictions_by_target)
    matched, mismatched = [], []

    def _corr(x: np.ndarray, y: np.ndarray) -> float:
        m = np.isfinite(x) & np.isfinite(y)
        if m.sum() < 5:
            return float("nan")
        xc = x[m] - x[m].mean()
        yc = y[m] - y[m].mean()
        denom = float(np.sqrt((xc @ xc) * (yc @ yc)))
        return float((xc @ yc) / denom) if denom > 0 else float("nan")

    for ta in targets:
        for tb in targets:
            if not (len(predictions_by_target[ta]) == len(observations_by_target[tb]) == len(lost_by_target[ta]) == len(lost_by_target[tb])):
                raise ValueError(f"Mismatched array lengths between targets {ta!r} and {tb!r}")
            ok = ~(lost_by_target[ta] | lost_by_target[tb])
            r = _corr(predictions_by_target[ta][ok], observations_by_target[tb][ok])
            if np.isfinite(r):
                (matched if ta == tb else mismatched).append(r)

    return {
        "matched_median_r": float(np.median(matched)) if matched else float("nan"),
        "mismatched_median_r": float(np.median(mismatched)) if mismatched else float("nan"),
        "matched_share_ge_080": float(np.mean(np.asarray(matched) >= 0.80)) if matched else float("nan"),
        "mismatched_share_ge_080": float(np.mean(np.asarray(mismatched) >= 0.80)) if mismatched else float("nan"),
        "n_matched": len(matched),
        "n_mismatched": len(mismatched),
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }


def _auc(labels: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(labels, dtype=bool)
    pos = int(y.sum())
    neg = len(y) - pos
    if pos == 0 or neg == 0:
        return float("nan")
    ranks = rankdata(scores)
    return float((ranks[y].sum() - pos * (pos + 1) / 2.0) / (pos * neg))


def reproduce_exploratory_aucs(zip_path: str | Path) -> dict[str, Any]:
    """Reproduce Claude's exploratory M1 AUCs from research/external_review/review_scripts_and_outputs.zip."""
    zpath = Path(zip_path)
    if not zpath.exists():
        raise FileNotFoundError(f"Missing review archive: {zpath}")
    with zipfile.ZipFile(zpath) as zf:
        h_df = pd.read_csv(io.BytesIO(zf.read("h3_alt_table.csv")))
        t_df = pd.read_csv(io.BytesIO(zf.read("rho_theta.csv")))
    merged = h_df.merge(t_df, on=["network", "target", "start"])
    merged["dtheta"] = merged["rho_theta"] - merged["rho0_theta"]
    base = {"mcns_neuprint": "mcns", "fafb_unfiltered": "fafb", "fafb_buhmann": "fafb"}
    merged["fly"] = merged["network"].str.split("|").str[0].map(lambda v: base.get(v, v))

    pooled = {
        col: _auc(merged["lost"].to_numpy(), merged[col].to_numpy())
        for col in ("rho_max", "rho_theta", "dtheta")
    }
    per_fly = {
        fly: {col: _auc(g["lost"].to_numpy(), g[col].to_numpy()) for col in ("rho_max", "rho_theta", "dtheta")}
        for fly, g in merged.groupby("fly")
    }
    return {
        "n_starts": int(len(merged)),
        "n_lost": int(merged["lost"].sum()),
        "pooled_auc": pooled,
        "per_fly_auc": per_fly,
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }

"""NeuroCausal: In-silico causal interventions and ring-attractor mechanism analysis."""

from __future__ import annotations

from typing import Any

import numpy as np

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus
from neuroos.trust.slow_subspace import jacobian_spectrum
from neuroos.twin.simulator import settle_ring, simulate_hold


def ring_geometry_metrics(
    epg_rates: np.ndarray,
    theta: np.ndarray | None = None,
) -> dict[str, float | bool | str | None]:
    """Compute PCA variance, winding number, radius CV, and Ripser H1 persistence."""
    rates = np.asarray(epg_rates, dtype=np.float64)
    if theta is not None:
        order = np.argsort(np.mod(np.asarray(theta, dtype=np.float64), 2.0 * np.pi))
        rates = rates[order]
    xc = rates - rates.mean(axis=0)
    s = np.linalg.svd(xc, compute_uv=False)
    denom = max(float((s ** 2).sum()), 1e-12)
    pc2 = float((s[:2] ** 2).sum() / denom)
    u = np.linalg.svd(xc, full_matrices=False)[0][:, :2] * s[:2]
    phi = np.arctan2(u[:, 1], u[:, 0])
    winding = float(np.sum(np.angle(np.exp(1j * np.diff(np.r_[phi, phi[0]])))) / (2.0 * np.pi))
    rad = np.linalg.norm(u, axis=1)
    radius_cv = float(rad.std() / max(float(rad.mean()), 1e-12))

    h1_top: float | None = None
    h1_second: float | None = None
    h1_ratio: float | None = None
    h1_pass: bool | None = None
    h1_status: str = "UNAVAILABLE: ripser not executed"
    try:
        from ripser import ripser
    except Exception as exc:
        h1_status = f"UNAVAILABLE: {exc}"
    else:
        if np.abs(xc).sum() > 1e-9:
            normed = xc / (np.linalg.norm(xc, axis=1).mean() + 1e-12)
            dg = ripser(normed, maxdim=1)["dgms"][1]
            pers = np.sort(dg[:, 1] - dg[:, 0])[::-1] if len(dg) else np.array([0.0])
            h1_top = float(pers[0])
            h1_second = float(pers[1]) if len(pers) > 1 else 0.0
            h1_ratio = float(pers[0] / (h1_second if h1_second > 0 else 1e-3))
            h1_pass = bool(h1_top > 0.1 and h1_ratio >= 2.0)
            h1_status = "OK"
        else:
            h1_pass = False
            h1_status = "DEGENERATE_ZERO_VARIANCE"

    return {
        "pc2_variance": pc2,
        "winding": winding,
        "radius_cv": radius_cv,
        "h1_top": h1_top,
        "h1_second": h1_second,
        "h1_ratio": h1_ratio,
        "h1_pass": h1_pass,
        "h1_status": h1_status,
        "ring_pc2_pass": bool(pc2 >= 0.70 and abs(abs(winding) - 1.0) < 0.1),
    }


def run_silencing_intervention(
    graph: ConnectomeGraph,
    params: CircuitParams,
    target_prefix: str = "Delta7",
    headings: np.ndarray | None = None,
    steps: int = 200,
    n_random_controls: int = 0,
    control_seed: int = 0,
) -> dict[str, Any]:
    """In-silico ablation: silence outgoing weights of target_prefix neurons and compare H4 & error."""
    if headings is None:
        headings = np.linspace(-np.pi, np.pi, 64, endpoint=False)

    W0 = graph.signed_normalized_matrix()
    masks = graph.family_masks()
    types = graph.neurons["type"].astype(str)
    silenced_idx = np.flatnonzero(types.str.startswith(target_prefix).to_numpy())
    if len(silenced_idx) == 0:
        raise ValueError(f"No neurons matched prefix {target_prefix!r} in {graph.version}")

    W0_ablated = W0.copy()
    W0_ablated[silenced_idx, :] = 0.0

    pre_sim = simulate_hold(W0, masks, params, headings, steps=steps, epistemic_tag=EpistemicStatus.IN_SILICO_CAUSAL)
    post_sim = simulate_hold(W0_ablated, masks, params, headings, steps=steps, epistemic_tag=EpistemicStatus.IN_SILICO_CAUSAL)

    W_eff_pre = W0 * np.exp(params.g)[:, None]
    W_eff_post = W0_ablated * np.exp(params.g)[:, None]
    ring_pre, th_pre, _ = settle_ring(W_eff_pre, masks, params, n_headings=len(headings), settle_steps=95)
    ring_post, th_post, _ = settle_ring(W_eff_post, masks, params, n_headings=len(headings), settle_steps=95)

    epg_idx = np.flatnonzero(masks["EPG"] > 0)
    geom_pre = ring_geometry_metrics(np.maximum(ring_pre[:, epg_idx], 0.0), theta=th_pre)
    geom_post = ring_geometry_metrics(np.maximum(ring_post[:, epg_idx], 0.0), theta=th_post)
    spec_pre = jacobian_spectrum(ring_pre, W_eff_pre)
    spec_post = jacobian_spectrum(ring_post, W_eff_post)

    ctrl_errs: list[float] = []
    if n_random_controls > 0:
        rng = np.random.default_rng(control_seed)
        pool = np.setdiff1d(np.arange(graph.n_neurons), silenced_idx)
        k_ctrl = min(len(silenced_idx), len(pool))
        for _ in range(n_random_controls):
            ctrl_idx = rng.choice(pool, size=k_ctrl, replace=False)
            W0_ctrl = W0.copy()
            W0_ctrl[ctrl_idx, :] = 0.0
            ctrl_sim = simulate_hold(W0_ctrl, masks, params, headings, steps=steps, epistemic_tag=EpistemicStatus.IN_SILICO_CAUSAL)
            ctrl_errs.append(float(ctrl_sim.error_40))

    return {
        "epistemic_tag": EpistemicStatus.IN_SILICO_CAUSAL.value,
        "disclaimer": "Simulated in-silico ablation; not experimentally confirmed biological causality.",
        "version": graph.version,
        "target_prefix": target_prefix,
        "n_silenced": int(len(silenced_idx)),
        "silenced_indices": silenced_idx.tolist(),
        "pre_error_40": pre_sim.error_40,
        "post_error_40": post_sim.error_40,
        "pre_error_200": pre_sim.error_200,
        "post_error_200": post_sim.error_200,
        "random_control_error_40_mean": float(np.mean(ctrl_errs)) if ctrl_errs else None,
        "excess_error_40_vs_random": float(post_sim.error_40 - np.mean(ctrl_errs)) if ctrl_errs else None,
        "pre_geometry": geom_pre,
        "post_geometry": geom_post,
        "pre_spectrum": spec_pre,
        "post_spectrum": spec_post,
    }

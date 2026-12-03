"""NeuroProof: Function-aware connectome proofreading prioritization and release diff auditing."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus
from neuroos.trust.slow_subspace import predict_slow_subspace_drift, slow_projection_checked
from neuroos.twin.simulator import settle_ring


def score_synapse_drift_sensitivity(
    graph: ConnectomeGraph,
    params: CircuitParams,
    alpha: float = 0.5,
    local_steps: int = 5,
    cutoff: float = 0.97,
    n_headings: int = 64,
) -> pd.DataFrame:
    """Rank existing edges by max_theta |d v(theta) / d W_ij| via slow-subspace linear response."""
    W0 = graph.signed_normalized_matrix()
    W_eff = W0 * np.exp(params.g)[:, None]
    masks = graph.family_masks()
    ring, theta, _ = settle_ring(W_eff, masks, params, n_headings=n_headings)

    epg_idx = np.flatnonzero(masks["EPG"] > 0)
    epg_R = params.R[epg_idx]
    xy = np.maximum(ring[:, epg_idx], 0.0) @ epg_R + params.r
    magnitude = np.linalg.norm(xy, axis=1)
    angle_tangent = np.column_stack((-np.sin(theta), np.cos(theta)))
    unit_grad = np.divide(angle_tangent, magnitude[:, None], out=np.zeros_like(angle_tangent), where=magnitude[:, None] > 0)
    gradient = np.zeros_like(ring, dtype=np.float64)
    gradient[:, epg_idx] = (unit_grad @ epg_R.T) * (ring[:, epg_idx] > 0)

    identity = np.eye(W_eff.shape[0], dtype=np.float64)
    unique_masks, mask_ids = np.unique(ring > 0, axis=0, return_inverse=True)

    pre_idx, post_idx = graph.adjacency.nonzero()
    syn_counts = np.asarray(graph.adjacency[pre_idx, post_idx]).ravel()
    max_sens = np.zeros(len(pre_idx), dtype=np.float64)
    max_cond = 0.0

    for mask_id, active in enumerate(unique_masks):
        headings = np.flatnonzero((mask_ids == mask_id) & (magnitude > 0))
        if not len(headings):
            continue
        jacobian = (1.0 - alpha) * identity + alpha * active[:, None] * W_eff
        jacobian2 = jacobian @ jacobian
        right, dual_left, info = slow_projection_checked(jacobian, cutoff=cutoff)
        if not info["valid"]:
            raise ValueError(f"Cannot compute drift sensitivity: {info['reason']}")
        max_cond = max(max_cond, float(info["condition_number"]))
        ang_grad = gradient[headings].T
        acc = np.zeros_like(ang_grad)
        for _ in range(local_steps):
            acc = ang_grad + jacobian2 @ acc
        projected = (right @ (dual_left @ acc)).real
        post_term = ((identity + jacobian) @ projected) * (alpha / local_steps)
        pre_rates = np.maximum(ring[headings][:, pre_idx], 0.0)
        edge_sens = np.abs(pre_rates * post_term[post_idx, :].T).max(axis=0)
        max_sens = np.maximum(max_sens, edge_sens)

    df = pd.DataFrame({
        "pre_idx": pre_idx,
        "post_idx": post_idx,
        "pre_id": graph.neurons["bodyId"].iloc[pre_idx].to_numpy(),
        "post_id": graph.neurons["bodyId"].iloc[post_idx].to_numpy(),
        "pre_type": graph.neurons["type"].iloc[pre_idx].to_numpy(),
        "post_type": graph.neurons["type"].iloc[post_idx].to_numpy(),
        "syn_count": syn_counts,
        "low_count_flag": syn_counts < 5,
        "drift_sensitivity": max_sens,
        "sensitivity_per_synapse": max_sens / np.maximum(syn_counts.astype(np.float64), 1.0),
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    })
    df.attrs["max_condition_number"] = max_cond
    return df.sort_values("drift_sensitivity", ascending=False).reset_index(drop=True)


def verify_sensitivity_finite_difference(
    graph: ConnectomeGraph,
    params: CircuitParams,
    edge_pairs: list[tuple[int, int]],
    eps: float = 1e-5,
    n_headings: int = 16,
    alpha: float = 0.5,
    local_steps: int = 5,
) -> list[dict[str, float | int]]:
    """Verify analytical edge drift sensitivity against central finite differences of v(theta)."""
    W0 = graph.signed_normalized_matrix()
    W_eff = W0 * np.exp(params.g)[:, None]
    masks = graph.family_masks()
    ring, theta, _ = settle_ring(W_eff, masks, params, n_headings=n_headings)
    df = score_synapse_drift_sensitivity(graph, params, alpha=alpha, local_steps=local_steps, n_headings=n_headings)
    lookup = {(int(r.pre_idx), int(r.post_idx)): float(r.drift_sensitivity) for r in df.itertuples()}

    results = []
    for pre, post in edge_pairs:
        W_plus = W_eff.copy()
        W_plus[pre, post] += eps
        W_minus = W_eff.copy()
        W_minus[pre, post] -= eps

        v_plus = predict_slow_subspace_drift(
            ring, theta, W_eff, W_plus, masks["EPG"], params.R, params.r,
            alpha=alpha, local_steps=local_steps,
        )["local_speed"]
        v_minus = predict_slow_subspace_drift(
            ring, theta, W_eff, W_minus, masks["EPG"], params.R, params.r,
            alpha=alpha, local_steps=local_steps,
        )["local_speed"]
        fd = float(np.nanmax(np.abs(v_plus - v_minus) / (2.0 * eps)))
        analytical = lookup[(pre, post)]
        results.append({
            "pre_idx": pre,
            "post_idx": post,
            "analytical": analytical,
            "finite_diff": fd,
            "abs_error": abs(analytical - fd),
            "rel_error": abs(analytical - fd) / max(analytical, 1e-12),
        })
    return results


def verify_sensitivity_nonlinear_fd(
    graph: ConnectomeGraph,
    params: CircuitParams,
    edge_pairs: list[tuple[int, int]],
    eps: float = 1e-4,
    n_headings: int = 16,
    local_steps: int = 5,
    alpha: float = 0.5,
) -> list[dict[str, float | int]]:
    """Verify analytical edge sensitivity against actual nonlinear `settle_ring` + `local_steps` forward drift."""
    W0 = graph.signed_normalized_matrix()
    W_eff = W0 * np.exp(params.g)[:, None]
    masks = graph.family_masks()
    ring, theta, _ = settle_ring(W_eff, masks, params, n_headings=n_headings)
    df = score_synapse_drift_sensitivity(graph, params, alpha=alpha, local_steps=local_steps, n_headings=n_headings)
    lookup = {(int(r.pre_idx), int(r.post_idx)): float(r.drift_sensitivity) for r in df.itertuples()}

    m_er, m_pen, m_epg = masks["ER"], masks["PEN"], masks["EPG"]
    u_base = params.bc * m_er + params.bv * m_pen

    def _nonlinear_speed(W_mat: np.ndarray) -> np.ndarray:
        h = ring.copy()
        for _ in range(local_steps):
            for _ in range(2):
                h = (1.0 - alpha) * h + alpha * (np.maximum(h, 0.0) @ W_mat + u_base)
        y = (np.maximum(h, 0.0) * m_epg) @ params.R + params.r
        ang = np.arctan2(y[:, 1], y[:, 0])
        diff = np.angle(np.exp(1j * (ang - theta)))
        return diff / local_steps

    results = []
    for pre, post in edge_pairs:
        W_plus = W_eff.copy()
        W_plus[pre, post] += eps
        W_minus = W_eff.copy()
        W_minus[pre, post] -= eps
        fd = float(np.nanmax(np.abs(_nonlinear_speed(W_plus) - _nonlinear_speed(W_minus)) / (2.0 * eps)))
        analytical = lookup[(pre, post)]
        results.append({
            "pre_idx": pre,
            "post_idx": post,
            "analytical": analytical,
            "nonlinear_fd": fd,
            "abs_error": abs(analytical - fd),
            "rel_error": abs(analytical - fd) / max(analytical, 1e-12),
        })
    return results


def audit_release_diff(graph_a: ConnectomeGraph, graph_b: ConnectomeGraph) -> dict[str, Any]:
    """Compare two same-fly connectome releases aligned on shared `bodyId`s."""
    if graph_a.fly_id != graph_b.fly_id:
        raise ValueError(f"Release diff requires same fly_id, got {graph_a.fly_id} vs {graph_b.fly_id}")

    ids_a = graph_a.neurons["bodyId"].astype(str).tolist()
    ids_b = graph_b.neurons["bodyId"].astype(str).tolist()
    idx_a = {bid: i for i, bid in enumerate(ids_a)}
    idx_b = {bid: i for i, bid in enumerate(ids_b)}
    common = sorted(set(ids_a) & set(ids_b))
    if not common:
        raise ValueError("Release diff found zero overlapping bodyIds between releases")

    sel_a = np.array([idx_a[bid] for bid in common], dtype=np.int64)
    sel_b = np.array([idx_b[bid] for bid in common], dtype=np.int64)
    A = graph_a.adjacency[sel_a, :][:, sel_a].toarray().astype(np.float64)
    B = graph_b.adjacency[sel_b, :][:, sel_b].toarray().astype(np.float64)
    added = int(((A == 0) & (B > 0)).sum())
    removed = int(((A > 0) & (B == 0)).sum())
    both = (A > 0) & (B > 0)
    ratios = B[both] / A[both]
    changed = int((np.abs(np.log(ratios)) > np.log(1.5)).sum())
    low_a = int(((A >= 3) & (A < 5)).sum())
    low_b = int(((B >= 3) & (B < 5)).sum())
    return {
        "fly_id": graph_a.fly_id,
        "version_a": graph_a.version,
        "version_b": graph_b.version,
        "release_a": graph_a.release,
        "release_b": graph_b.release,
        "n_common_neurons": len(common),
        "n_only_a": len(set(ids_a) - set(ids_b)),
        "n_only_b": len(set(ids_b) - set(ids_a)),
        "added_edges": added,
        "removed_edges": removed,
        "changed_gt_1_5x": changed,
        "edges_added": added,
        "edges_removed": removed,
        "edges_gt_1_5x_changed": changed,
        "shared_edges": int(both.sum()),
        "low_synapse_3_4_a": low_a,
        "low_synapse_3_4_b": low_b,
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }

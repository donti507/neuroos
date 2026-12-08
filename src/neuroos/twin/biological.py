"""NeuroTwin Track B (EXPLORATORY): Stochastic weak synapses, gain-control, variance decomposition & mapping confidence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus, SimResult
from neuroos.twin.simulator import advance_microsteps, wrap_angle


@dataclass(frozen=True)
class NeuronIdentityRecord:
    """Composite cross-connectome neuron identifier (Biomni Task 6 standard)."""

    dataset: str
    release: str
    body_id: str
    consensus_type: str
    mapping_confidence: float
    nt_status: str = "inferred"


def build_cross_connectome_mapping_table(
    source: ConnectomeGraph,
    target: ConnectomeGraph,
    map_indices: np.ndarray,
    source_angles: np.ndarray,
    target_angles: np.ndarray,
) -> list[dict[str, Any]]:
    """Attach mapping-confidence metadata (1 - |wrapped(dphi)| / pi) to each 1-to-1 mapped neuron."""
    rows = []
    for j in range(target.n_neurons):
        i = int(map_indices[j])
        ang_s = float(source_angles[i]) if source_angles is not None else float("nan")
        ang_t = float(target_angles[j]) if target_angles is not None else float("nan")
        if np.isfinite(ang_s) and np.isfinite(ang_t):
            dphi = float(abs(wrap_angle(ang_t - ang_s)))
            conf = float(max(0.0, 1.0 - dphi / np.pi))
        else:
            dphi = float("nan")
            conf = 0.0
        rows.append({
            "target_dataset": target.version,
            "target_release": target.release,
            "target_body_id": str(target.neurons["bodyId"].iloc[j]),
            "target_type": str(target.neurons["type"].iloc[j]),
            "source_dataset": source.version,
            "source_body_id": str(source.neurons["bodyId"].iloc[i]),
            "source_type": str(source.neurons["type"].iloc[i]),
            "angular_mismatch_rad": dphi,
            "mapping_confidence": conf,
            "nt_status": "inferred",
        })
    return rows


def decompose_reconstruction_vs_biological_variance(
    same_fly_detector_dists: np.ndarray,
    same_fly_filtering_dists: np.ndarray,
    between_fly_dists: np.ndarray,
) -> dict[str, Any]:
    """Separate bounded reconstruction measurement component from between-fly upper bound."""
    det_med = float(np.median(same_fly_detector_dists))
    filt_med = float(np.median(same_fly_filtering_dists))
    bf_min = float(np.min(between_fly_dists))
    bf_med = float(np.median(between_fly_dists))
    return {
        "same_fly_filtering_median": filt_med,
        "same_fly_detector_median": det_med,
        "between_fly_min": bf_min,
        "between_fly_median": bf_med,
        "detector_fraction_of_min_between_fly": det_med / max(bf_min, 1e-12),
        "estimated_biological_residual_lower_bound": max(0.0, bf_min - det_med),
        "note": "Between-fly distances confound biology and pipeline; residual is an upper-bound/lower-bound bracket.",
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }


def simulate_stochastic_and_gain_controlled(
    graph: ConnectomeGraph,
    params: CircuitParams,
    headings: np.ndarray,
    *,
    steps: int = 40,
    cue_steps: int = 5,
    weak_synapse_thresh: int = 5,
    weak_release_prob: float = 1.0,
    homeostatic_gain_rate: float = 0.0,
    target_epg_norm: float | None = None,
    seed: int = 0,
    alpha: float = 0.5,
    micro_steps: int = 2,
) -> SimResult:
    """EXPLORATORY biological extension: optional Bernoulli weak-synapse release & slow EPG gain control.

    Preserves simulate_hold() as the validated deterministic ReLU reference model.
    """
    if steps <= cue_steps:
        raise ValueError(f"steps ({steps}) must exceed cue_steps ({cue_steps})")

    rng = np.random.default_rng(seed)
    theta = np.asarray(headings, dtype=np.float64)
    n_trials = len(theta)
    n = graph.n_neurons

    C = graph.adjacency.toarray().astype(np.float64)
    signed = C * graph.signs[:, None]
    max_eig = float(np.abs(np.linalg.eigvals(signed)).max())
    W0 = signed * (graph.spectral_radius / max_eig) if max_eig > 0 else signed
    Wg = W0 * np.exp(params.g)[:, None]

    weak_mask = (C > 0) & (C < weak_synapse_thresh)
    weak_pre, weak_post = np.nonzero(weak_mask)
    weak_w = Wg[weak_pre, weak_post]
    W_strong = Wg.copy()
    if weak_mask.any():
        W_strong[weak_mask] = 0.0

    masks = graph.family_masks()
    m_er, m_pen, m_epg = masks["ER"], masks["PEN"], masks["EPG"]
    epg_idx = np.flatnonzero(m_epg > 0)

    cue = np.column_stack([np.cos(theta), np.sin(theta), np.ones(n_trials)])
    u_cue = (cue @ params.Wc + params.bc) * m_er + params.bv * m_pen
    u_base = params.bc * m_er + params.bv * m_pen

    h = np.zeros((n_trials, n), dtype=np.float64)
    g_ctrl = np.ones(n_trials, dtype=np.float64)
    decoded = np.empty((n_trials, steps), dtype=np.float64)
    epg_act = np.empty((n_trials, steps, len(epg_idx)), dtype=np.float64)
    amp = np.empty((n_trials, steps), dtype=np.float64)

    ref_norm = target_epg_norm
    trial_rows = np.arange(n_trials)[:, None]
    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(steps):
            u = u_cue if t < cue_steps else u_base
            if weak_release_prob >= 1.0 and homeostatic_gain_rate == 0.0:
                h = advance_microsteps(h, Wg, u, alpha=alpha, micro_steps=micro_steps)
            else:
                for _ in range(micro_steps):
                    rates_in = np.maximum(h, 0.0)
                    if weak_release_prob < 1.0 and len(weak_w) > 0:
                        rec = rates_in @ W_strong
                        keep = (rng.random((n_trials, len(weak_w))) < weak_release_prob).astype(np.float64) / max(weak_release_prob, 1e-6)
                        weak_contrib = (rates_in[:, weak_pre] * keep) * weak_w[None, :]
                        np.add.at(rec, (trial_rows, weak_post[None, :]), weak_contrib)
                    else:
                        rec = rates_in @ Wg
                    h = (1.0 - alpha) * h + alpha * (rec * g_ctrl[:, None] + u)

            rates = np.maximum(h, 0.0)
            y = (rates * m_epg) @ params.R + params.r
            cur_norm = np.linalg.norm(y, axis=1)
            if t == cue_steps - 1 and ref_norm is None:
                ref_norm = float(np.median(cur_norm))
            if homeostatic_gain_rate > 0.0 and ref_norm is not None and t >= cue_steps:
                err_norm = (ref_norm - cur_norm) / max(ref_norm, 1e-6)
                g_ctrl = np.clip(g_ctrl * np.exp(homeostatic_gain_rate * err_norm), 0.5, 2.0)

            decoded[:, t] = np.arctan2(y[:, 1], y[:, 0])
            epg_act[:, t, :] = rates[:, epg_idx]
            amp[:, t] = cur_norm

    baseline_amp = np.maximum(amp[:, cue_steps - 1 : cue_steps], 1e-12)
    amp_ratio = amp / baseline_amp
    post_err = np.degrees(np.abs(wrap_angle(decoded[:, cue_steps:] - theta[:, None])))
    err_40 = float(np.mean(post_err[:, : max(1, min(40, steps) - cue_steps)]))
    err_200 = float(np.mean(post_err)) if steps >= 200 else None
    readout_flag = np.any((amp_ratio[:, cue_steps:] < 0.5) | (amp_ratio[:, cue_steps:] > 2.0) | ~np.isfinite(amp_ratio[:, cue_steps:]), axis=1)
    diverged = ~np.isfinite(decoded).all(axis=1)

    return SimResult(
        headings=theta,
        decoded_theta=decoded,
        epg_activity=epg_act,
        bump_amplitude_ratio=amp_ratio,
        error_40=err_40,
        error_200=err_200,
        readout_amp_ratio_flag=readout_flag,
        diverged_mask=diverged,
        bump_lost_mask=None,
        epistemic_tag=EpistemicStatus.EXPLORATORY,
    )

"""Track F: Modular synaptic plasticity (Pair-based STDP, Tsodyks-Markram STP, homeostatic scaling)."""

from __future__ import annotations

from typing import Any

import numpy as np


def compute_stdp_window(
    *,
    a_plus: float = 0.01,
    a_minus: float = 0.012,
    tau_plus_ms: float = 20.0,
    tau_minus_ms: float = 20.0,
) -> dict[str, Any]:
    """Analytical pair-based STDP window dw(dt = t_post - t_pre)."""
    dts = np.linspace(-60.0, 60.0, 121)
    dw = np.where(
        dts > 0,
        a_plus * np.exp(-dts / tau_plus_ms),
        np.where(dts < 0, -a_minus * np.exp(dts / tau_minus_ms), 0.0),
    )
    return {"delta_t_ms": np.round(dts, 2).tolist(), "delta_w": np.round(dw, 6).tolist()}


def run_plasticity_protocol(
    *,
    n_pre: int = 10,
    duration_ms: float = 200.0,
    dt_ms: float = 1.0,
    a_plus: float = 0.015,
    a_minus: float = 0.012,
    tau_plus_ms: float = 20.0,
    tau_minus_ms: float = 20.0,
    w_init: float = 0.5,
    w_min: float = 0.0,
    w_max: float = 1.5,
    neuromodulator_gain: float = 1.0,
    target_rate_hz: float = 20.0,
    seed: int = 0,
) -> dict[str, Any]:
    """Simulate pair-based STDP + short-term facilitation/depression + homeostatic scaling with bounded weights."""
    rng = np.random.default_rng(seed)
    n_steps = max(10, int(round(duration_ms / dt_ms)))
    w = np.full(n_pre, w_init, dtype=np.float64)
    pre_trace = np.zeros(n_pre, dtype=np.float64)
    post_trace = 0.0

    # Tsodyks-Markram STP state
    u_stp = np.full(n_pre, 0.2, dtype=np.float64)
    x_stp = np.ones(n_pre, dtype=np.float64)
    U_base = 0.2

    w_mean_trace = np.zeros(n_steps, dtype=np.float64)
    u_mean_trace = np.zeros(n_steps, dtype=np.float64)
    x_mean_trace = np.zeros(n_steps, dtype=np.float64)
    post_v = -65.0
    post_spikes = 0

    decay_pre = np.exp(-dt_ms / tau_plus_ms)
    decay_post = np.exp(-dt_ms / tau_minus_ms)

    for t in range(n_steps):
        pre_spk = rng.random(n_pre) < (0.04 if t < n_steps // 2 else 0.07)
        # STP recovery & utilization
        u_stp = u_stp + dt_ms * ((U_base - u_stp) / 100.0)
        x_stp = x_stp + dt_ms * ((1.0 - x_stp) / 200.0)
        eff_in = 0.0
        if np.any(pre_spk):
            u_stp[pre_spk] += U_base * (1.0 - u_stp[pre_spk])
            rel = u_stp[pre_spk] * x_stp[pre_spk]
            x_stp[pre_spk] -= rel
            eff_in = float(np.sum(w[pre_spk] * rel))

        pre_trace = pre_trace * decay_pre + pre_spk.astype(np.float64)
        post_trace = post_trace * decay_post

        post_v = post_v + (dt_ms / 20.0) * (-(post_v + 65.0) + 12.0 * (eff_in + 1.2))
        post_spk = post_v >= -50.0
        if post_spk:
            post_v = -65.0
            post_spikes += 1
            post_trace += 1.0
            # LTP on recent pre traces
            w = w + neuromodulator_gain * a_plus * pre_trace
        if np.any(pre_spk):
            # LTD on recent post trace
            w[pre_spk] = w[pre_spk] - neuromodulator_gain * a_minus * post_trace

        # Homeostatic multiplicative scaling every 50 ms
        if t > 0 and t % 50 == 0:
            est_rate = (post_spikes / (t * dt_ms / 1000.0))
            scale = 1.0 + 0.02 * np.clip((target_rate_hz - est_rate) / max(target_rate_hz, 1.0), -1.0, 1.0)
            w = w * scale

        w = np.clip(w, w_min, w_max)
        w_mean_trace[t] = float(np.mean(w))
        u_mean_trace[t] = float(np.mean(u_stp))
        x_mean_trace[t] = float(np.mean(x_stp))

    return {
        "time_ms": (np.arange(n_steps) * dt_ms).round(2).tolist(),
        "mean_weight_trace": np.round(w_mean_trace, 5).tolist(),
        "stp_u_trace": np.round(u_mean_trace, 4).tolist(),
        "stp_x_trace": np.round(x_mean_trace, 4).tolist(),
        "initial_mean_weight": w_init,
        "final_mean_weight": round(float(w_mean_trace[-1]), 5),
        "post_firing_rate_hz": round(post_spikes / max(duration_ms / 1000.0, 1e-6), 3),
        "bounded_within_limits": bool(np.all((w >= w_min) & (w <= w_max))),
        "stdp_window": compute_stdp_window(a_plus=a_plus, a_minus=a_minus, tau_plus_ms=tau_plus_ms, tau_minus_ms=tau_minus_ms),
        "epistemic_note": "Generic STDP + Tsodyks-Markram STP + homeostatic scaling; does NOT claim biological calibration.",
    }

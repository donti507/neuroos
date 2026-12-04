"""Track D: Virtual electrophysiology (current-clamp, voltage-clamp, F-I, ISI, synchrony, PSD, LFP proxy)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import signal, sparse

from neuroos.biophys.engine import run_biological_simulation
from neuroos.biophys.models import SimulationConfig, StimulusSpec


def run_voltage_clamp(
    *,
    v_hold_mv: float = -65.0,
    v_step_mv: float = -20.0,
    duration_ms: float = 100.0,
    dt_ms: float = 0.25,
    g_leak_ns: float = 10.0,
    e_leak_mv: float = -65.0,
) -> dict[str, Any]:
    """Simulate ideal single-compartment voltage-clamp step (I_clamp = g_L * (V_cmd - E_L) + C_m * dV/dt)."""
    n_steps = max(4, int(round(duration_ms / dt_ms)))
    t_ms = np.arange(n_steps, dtype=np.float64) * dt_ms
    v_cmd = np.where((t_ms >= 20.0) & (t_ms <= 70.0), v_step_mv, v_hold_mv)
    # Capacitive transient + steady-state leak current (nA)
    i_steady_na = (g_leak_ns * 1e-3) * (v_cmd - e_leak_mv)
    dv = np.diff(v_cmd, prepend=v_cmd[0]) / dt_ms
    i_cap_na = 0.1 * dv  # C_m = 0.1 nF
    i_total_na = i_steady_na + i_cap_na
    return {
        "protocol": "voltage_clamp_step",
        "v_hold_mv": v_hold_mv,
        "v_step_mv": v_step_mv,
        "time_ms": np.round(t_ms, 3).tolist(),
        "v_cmd_mv": np.round(v_cmd, 3).tolist(),
        "i_clamp_na": np.round(i_total_na, 4).tolist(),
        "i_steady_na": float((g_leak_ns * 1e-3) * (v_step_mv - e_leak_mv)),
        "epistemic_note": "Ideal passive single-compartment voltage-clamp model; NOT an experimental fly patch-clamp recording.",
    }


def compute_fi_curve(
    base_config: SimulationConfig,
    amplitudes_na: list[float] | None = None,
    *,
    W_signed: sparse.csr_matrix | None = None,
    signs: np.ndarray | None = None,
) -> dict[str, Any]:
    """Sweep external current amplitudes to measure firing rate vs input current (F-I curve)."""
    amps = amplitudes_na or [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
    rates_hz: list[float] = []
    for amp in amps:
        cfg = base_config.model_copy(
            update={"stimulus": StimulusSpec(kind="constant", amplitude=float(amp), start_ms=0.0, end_ms=base_config.duration_ms)}
        )
        res = run_biological_simulation(cfg, W_signed=W_signed, signs=signs)
        rates_hz.append(round(float(res["mean_firing_rate_hz"]), 4))
    return {"amplitudes_na": amps, "mean_firing_rates_hz": rates_hz, "model_type": base_config.model_type}


def analyze_electrophysiology(sim_result: dict[str, Any]) -> dict[str, Any]:
    """Compute ISI distribution, autocorrelation, population synchrony, and PSD on simulation output."""
    st = np.asarray(sim_result["spike_times_ms"], dtype=np.float64)
    si = np.asarray(sim_result["spike_neurons"], dtype=np.int64)
    dt_ms = float(sim_result["dt_ms"])
    lfp = np.asarray(sim_result["lfp_proxy_mv"], dtype=np.float64)

    isis: list[float] = []
    for nid in np.unique(si):
        ts = np.sort(st[si == nid])
        if len(ts) >= 2:
            isis.extend(np.diff(ts).tolist())
    isi_arr = np.asarray(isis, dtype=np.float64)
    isi_mean = float(np.mean(isi_arr)) if len(isi_arr) else 0.0
    isi_cv = float(np.std(isi_arr) / isi_mean) if len(isi_arr) and isi_mean > 0 else 0.0

    # Population synchrony (chi = var(mean_V) / mean(var_V))
    v_traces = np.asarray(sim_result["v_traces_mv"], dtype=np.float64)
    if v_traces.ndim == 2 and v_traces.shape[1] >= 2:
        var_pop = float(np.var(np.mean(v_traces, axis=1)))
        mean_var = float(np.mean(np.var(v_traces, axis=0)))
        synchrony_chi = float(np.clip(var_pop / max(mean_var, 1e-12), 0.0, 1.0))
    else:
        synchrony_chi = 0.0

    # Welch PSD on LFP proxy
    fs_hz = 1000.0 / max(dt_ms, 1e-3)
    nperseg = min(len(lfp), 128)
    if nperseg >= 8:
        freqs, psd = signal.welch(lfp - np.mean(lfp), fs=fs_hz, nperseg=nperseg)
        dom_idx = int(np.argmax(psd[1:]) + 1) if len(psd) > 1 else 0
        dom_freq_hz = float(freqs[dom_idx])
    else:
        freqs = np.array([0.0])
        psd = np.array([0.0])
        dom_freq_hz = 0.0

    # Binned spike-train autocorrelation (5 ms bins)
    dur = float(sim_result["duration_ms"])
    bins = np.arange(0.0, dur + 5.0, 5.0)
    hist, _ = np.histogram(st, bins=bins)
    h_c = hist.astype(np.float64) - np.mean(hist)
    ac = np.correlate(h_c, h_c, mode="full")
    mid = len(ac) // 2
    ac_pos = ac[mid : mid + min(20, len(ac) - mid)]
    if len(ac_pos) and ac_pos[0] > 0:
        ac_pos = ac_pos / ac_pos[0]

    return {
        "isi_count": int(len(isi_arr)),
        "isi_mean_ms": round(isi_mean, 4),
        "isi_cv": round(isi_cv, 4),
        "isi_sample_ms": np.round(isi_arr[:200], 3).tolist(),
        "synchrony_chi": round(synchrony_chi, 4),
        "dominant_oscillation_hz": round(dom_freq_hz, 3),
        "psd_freqs_hz": np.round(freqs[:40], 3).tolist(),
        "psd_power": np.round(psd[:40], 6).tolist(),
        "autocorr_lags_ms": [float(i * 5.0) for i in range(len(ac_pos))],
        "autocorr_values": np.round(ac_pos, 4).tolist(),
        "lfp_proxy_note": "PSD computed on simulated mean V_m proxy (NOT experimental LFP).",
    }

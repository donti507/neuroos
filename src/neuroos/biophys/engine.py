"""Modular biological neural simulator (Rate, LIF, AdEx, Izhikevich, Hodgkin-Huxley) on CPU & PyTorch CUDA."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy import sparse

from neuroos.biophys.models import (
    CapabilityLevel,
    SimulationConfig,
    StimulusSpec,
    estimate_simulation_resources,
)


def resolve_biophys_device(requested: str = "auto") -> str:
    if requested == "cpu":
        return "cpu"
    try:
        import torch

        has_cuda = bool(torch.cuda.is_available())
    except Exception:
        has_cuda = False
    if requested == "cuda":
        if not has_cuda:
            raise RuntimeError("CUDA requested but torch.cuda.is_available() is False")
        return "cuda"
    return "cuda" if has_cuda else "cpu"


def build_stimulus_array(
    stim: StimulusSpec,
    *,
    n_neurons: int,
    n_steps: int,
    dt_ms: float,
    dtype: np.dtype[Any],
) -> np.ndarray:
    """Build (n_steps, n_neurons) external current matrix in nA."""
    t_ms = np.arange(n_steps, dtype=np.float64) * dt_ms
    active = (t_ms >= stim.start_ms) & (t_ms <= stim.end_ms)
    wave = np.zeros(n_steps, dtype=np.float64)
    if stim.kind == "constant":
        wave[active] = stim.amplitude
    elif stim.kind == "pulse":
        # 50% duty cycle pulse train at stim.freq_hz
        period_ms = 1000.0 / max(stim.freq_hz, 0.1)
        in_pulse = ((t_ms - stim.start_ms) % period_ms) < (0.5 * period_ms)
        wave[active & in_pulse] = stim.amplitude
    elif stim.kind == "ramp":
        span = max(stim.end_ms - stim.start_ms, dt_ms)
        wave[active] = stim.amplitude * ((t_ms[active] - stim.start_ms) / span)
    elif stim.kind == "sinusoid":
        wave[active] = stim.amplitude * 0.5 * (1.0 + np.sin(2.0 * np.pi * stim.freq_hz * (t_ms[active] - stim.start_ms) / 1000.0))

    I_ext = np.zeros((n_steps, n_neurons), dtype=dtype)
    if stim.target_indices is None:
        I_ext[:] = wave[:, None].astype(dtype)
    else:
        valid = [i for i in stim.target_indices if 0 <= i < n_neurons]
        if valid:
            I_ext[:, valid] = wave[:, None].astype(dtype)
    return I_ext


def _build_synthetic_ei_sparse(n_neurons: int, *, density: float = 0.01, seed: int = 0) -> tuple[sparse.csr_matrix, np.ndarray]:
    """Synthetic sparse E/I network strictly for scalability benchmarking (NOT biological)."""
    rng = np.random.default_rng(seed)
    k_per_row = max(1, min(64, int(round(n_neurons * density))))
    rows = np.repeat(np.arange(n_neurons, dtype=np.int32), k_per_row)
    cols = rng.integers(0, n_neurons, size=len(rows), dtype=np.int32)
    signs = np.where(rng.random(n_neurons) < 0.8, 1.0, -1.0)
    vals = rng.uniform(0.2, 1.0, size=len(rows)) * signs[rows]
    csr = sparse.csr_matrix((vals, (rows, cols)), shape=(n_neurons, n_neurons), dtype=np.float64)
    return csr, signs


def _hh_step(
    V: np.ndarray,
    m: np.ndarray,
    h: np.ndarray,
    n: np.ndarray,
    I_tot: np.ndarray,
    dt: float,
    solver: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Classical Hodgkin-Huxley squid-axon equations (C_m=1 uF/cm^2, I in uA/cm^2, V in mV)."""
    def _rates(v: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        vc = np.clip(v, -120.0, 80.0)
        dv_m = vc + 40.0
        am = np.where(np.abs(dv_m) < 1e-5, 1.0, 0.1 * dv_m / (1.0 - np.exp(-dv_m / 10.0)))
        bm = 4.0 * np.exp(-(vc + 65.0) / 18.0)
        ah = 0.07 * np.exp(-(vc + 65.0) / 20.0)
        bh = 1.0 / (1.0 + np.exp(-(vc + 35.0) / 10.0))
        dv_n = vc + 55.0
        an = np.where(np.abs(dv_n) < 1e-5, 0.1, 0.01 * dv_n / (1.0 - np.exp(-dv_n / 10.0)))
        bn = 0.125 * np.exp(-(vc + 65.0) / 80.0)
        return am, bm, ah, bh, an, bn

    def _deriv(v: np.ndarray, m_: np.ndarray, h_: np.ndarray, n_: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        am, bm, ah, bh, an, bn = _rates(v)
        i_na = 120.0 * (m_ ** 3) * h_ * (v - 50.0)
        i_k = 36.0 * (n_ ** 4) * (v + 77.0)
        i_l = 0.3 * (v + 54.387)
        dv = (I_tot - i_na - i_k - i_l) / 1.0
        dm = am * (1.0 - m_) - bm * m_
        dh = ah * (1.0 - h_) - bh * h_
        dn = an * (1.0 - n_) - bn * n_
        return dv, dm, dh, dn

    if solver == "rk4":
        k1 = _deriv(V, m, h, n)
        k2 = _deriv(V + 0.5 * dt * k1[0], m + 0.5 * dt * k1[1], h + 0.5 * dt * k1[2], n + 0.5 * dt * k1[3])
        k3 = _deriv(V + 0.5 * dt * k2[0], m + 0.5 * dt * k2[1], h + 0.5 * dt * k2[2], n + 0.5 * dt * k2[3])
        k4 = _deriv(V + dt * k3[0], m + dt * k3[1], h + dt * k3[2], n + dt * k3[3])
        Vn = V + (dt / 6.0) * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        mn = np.clip(m + (dt / 6.0) * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]), 0.0, 1.0)
        hn = np.clip(h + (dt / 6.0) * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]), 0.0, 1.0)
        nn = np.clip(n + (dt / 6.0) * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3]), 0.0, 1.0)
        return Vn, mn, hn, nn

    dv, dm, dh, dn = _deriv(V, m, h, n)
    return V + dt * dv, np.clip(m + dt * dm, 0.0, 1.0), np.clip(h + dt * dh, 0.0, 1.0), np.clip(n + dt * dn, 0.0, 1.0)


def run_biological_simulation(
    config: SimulationConfig,
    *,
    W_signed: sparse.csr_matrix | None = None,
    signs: np.ndarray | None = None,
    is_synthetic: bool = False,
    cancel_check: Callable[[], bool] | None = None,
    checkpoint_path: Path | None = None,
) -> dict[str, Any]:
    """Run modular biological simulation on CPU or PyTorch CUDA with full provenance & stability checks."""
    t_start = time.perf_counter()
    if W_signed is None:
        n_syn = config.n_neurons or 68
        W_signed, signs = _build_synthetic_ei_sparse(n_syn, seed=config.seed)
        is_synthetic = True
    n_neurons = W_signed.shape[0]
    if signs is None:
        signs = np.ones(n_neurons, dtype=np.float64)

    if config.model_type == "hodgkin_huxley" and n_neurons > 512:
        raise ValueError("Hodgkin-Huxley solver is restricted to small circuits (<= 512 neurons) for numerical cost.")
    if config.model_type == "hodgkin_huxley" and config.dt_ms > 0.05:
        raise ValueError("Hodgkin-Huxley requires dt_ms <= 0.05 ms for numerical stability.")

    n_steps = max(1, int(round(config.duration_ms / config.dt_ms)))
    delay_steps = int(round(config.delay_ms / config.dt_ms))
    res_est = estimate_simulation_resources(
        n_neurons=n_neurons,
        n_edges=int(W_signed.nnz),
        n_steps=n_steps,
        delay_steps=delay_steps,
        precision=config.precision,
        n_recorded=config.max_record_neurons,
    )
    if not res_est["fits_rtx5070_8gb"]:
        raise MemoryError(f"Estimated memory {res_est['estimated_memory_mb']} MB exceeds safety budget.")

    device_used = resolve_biophys_device(config.device)
    if config.model_type == "hodgkin_huxley":
        device_used = "cpu"  # Reference RK4/Euler HH runs on CPU

    rec_idx = (
        [i for i in config.record_indices if 0 <= i < n_neurons][: config.max_record_neurons]
        if config.record_indices
        else list(range(min(n_neurons, config.max_record_neurons)))
    )
    rec_arr = np.asarray(rec_idx, dtype=np.int64)

    np_dtype = np.float64 if config.precision == "float64" else np.float32
    I_ext = build_stimulus_array(config.stimulus, n_neurons=n_neurons, n_steps=n_steps, dt_ms=config.dt_ms, dtype=np_dtype)
    rng = np.random.default_rng(config.seed)
    W_eff = (W_signed.T * float(config.weight_scale)).tocsr()  # post x pre for fast W_eff @ x

    # Separate E/I sparse matrices for conductance-based synapses
    if config.synapse_mode == "conductance":
        W_exc = W_eff.maximum(0.0).tocsr()
        W_inh = (-W_eff).maximum(0.0).tocsr()

    if device_used == "cuda" and config.model_type in {"rate", "lif", "adex", "izhikevich"}:
        out = _run_torch_gpu(config, W_eff, I_ext, rec_arr, n_steps, delay_steps)
    else:
        out = _run_cpu_ref(
            config,
            W_eff,
            W_exc if config.synapse_mode == "conductance" else None,
            W_inh if config.synapse_mode == "conductance" else None,
            I_ext,
            rec_arr,
            n_steps,
            delay_steps,
            rng,
            cancel_check,
        )

    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    v_traces = out["v_traces"]
    spikes_t = out["spike_times_ms"]
    spikes_i = out["spike_neurons"]
    rates_hz = out["firing_rates_hz"]

    # Stability check
    finite_ok = bool(np.all(np.isfinite(v_traces)))
    cap_level = (
        CapabilityLevel.COMPUTATIONALLY_SIMULATABLE.value
        if is_synthetic
        else CapabilityLevel.EXPLORATORY_BIOLOGICAL_MODEL.value
    )
    provenance_hash = hashlib.sha256(
        json.dumps(config.model_dump(), sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    result = {
        "status": "completed",
        "device_used": device_used,
        "elapsed_ms": elapsed_ms,
        "n_neurons": n_neurons,
        "n_edges": int(W_signed.nnz),
        "n_steps": n_steps,
        "dt_ms": config.dt_ms,
        "duration_ms": config.duration_ms,
        "model_type": config.model_type,
        "solver": config.solver,
        "synapse_mode": config.synapse_mode,
        "is_synthetic_network": is_synthetic,
        "capability_level": cap_level,
        "epistemic_note": (
            "Generic biophysical parameters are exploratory; they do NOT represent experimentally calibrated FlyWire neurons."
        ),
        "numerical_stable": finite_ok,
        "resource_estimate": res_est,
        "recorded_indices": rec_idx,
        "time_ms": (np.arange(n_steps, dtype=np.float64) * config.dt_ms).round(4).tolist(),
        "v_traces_mv": (np.round(v_traces, 4) if config.round_traces else v_traces).tolist(),
        "lfp_proxy_mv": np.round(out["lfp_proxy_mv"], 4).tolist(),
        "lfp_proxy_note": "Simulated mean membrane potential proxy; NOT an experimental LFP recording.",
        "spike_times_ms": spikes_t,
        "spike_neurons": spikes_i,
        "total_spikes": int(out["total_spikes"]),
        "mean_firing_rate_hz": float(np.mean(rates_hz)),
        "firing_rates_hz": np.round(rates_hz, 4).tolist(),
        "provenance": {
            "config_sha256": provenance_hash,
            "dataset_version": config.dataset_version,
            "seed": config.seed,
            "precision": config.precision,
        },
    }
    if checkpoint_path is not None:
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        checkpoint_path.write_text(json.dumps(result), encoding="utf-8")
    return result


def _run_cpu_ref(
    cfg: SimulationConfig,
    W_eff: sparse.csr_matrix,
    W_exc: sparse.csr_matrix | None,
    W_inh: sparse.csr_matrix | None,
    I_ext: np.ndarray,
    rec_arr: np.ndarray,
    n_steps: int,
    delay_steps: int,
    rng: np.random.Generator,
    cancel_check: Callable[[], bool] | None,
) -> dict[str, Any]:
    n = W_eff.shape[0]
    dt = cfg.dt_ms
    dtype = I_ext.dtype

    V = np.full(n, cfg.v_rest_mv, dtype=np.float64)
    if cfg.model_type == "rate":
        V = np.zeros(n, dtype=np.float64)
    elif cfg.model_type == "izhikevich":
        V = np.full(n, -65.0, dtype=np.float64)
        u_izh = 0.2 * V
    elif cfg.model_type == "adex":
        w_adex = np.zeros(n, dtype=np.float64)
    elif cfg.model_type == "hodgkin_huxley":
        V = np.full(n, -65.0, dtype=np.float64)
        m_hh = np.full(n, 0.0529, dtype=np.float64)
        h_hh = np.full(n, 0.5961, dtype=np.float64)
        n_hh = np.full(n, 0.3177, dtype=np.float64)

    ref_cnt = np.zeros(n, dtype=np.int32)
    ref_steps = int(round(cfg.t_ref_ms / dt))
    g_exc = np.zeros(n, dtype=np.float64)
    g_inh = np.zeros(n, dtype=np.float64)
    i_syn = np.zeros(n, dtype=np.float64)
    decay_syn = np.exp(-dt / cfg.tau_syn_ms)
    decay_m = np.exp(-dt / cfg.tau_m_ms)

    ring_len = max(1, delay_steps + 1)
    spike_ring = np.zeros((ring_len, n), dtype=np.float64)

    v_traces = np.zeros((n_steps, len(rec_arr)), dtype=np.float64)
    lfp_proxy = np.zeros(n_steps, dtype=np.float64)
    spike_times: list[float] = []
    spike_neurons: list[int] = []
    spike_counts = np.zeros(n, dtype=np.int64)

    for t in range(n_steps):
        if cancel_check is not None and t % cfg.chunk_steps == 0 and cancel_check():
            raise RuntimeError("Simulation cancelled")

        delayed_idx = (t - delay_steps) % ring_len
        pre_act = spike_ring[delayed_idx]
        noise = rng.normal(0.0, cfg.noise_std, size=n) if cfg.noise_std > 0 else 0.0

        if cfg.synapse_mode == "conductance" and W_exc is not None and W_inh is not None:
            g_exc = g_exc * decay_syn + (W_exc @ pre_act)
            g_inh = g_inh * decay_syn + (W_inh @ pre_act)
            I_syn_tot = g_exc * (cfg.e_exc_mv - V) + g_inh * (cfg.e_inh_mv - V)
        else:
            i_syn = i_syn * decay_syn + (W_eff @ pre_act)
            I_syn_tot = i_syn

        I_tot = I_ext[t].astype(np.float64) + I_syn_tot + noise
        spiked = np.zeros(n, dtype=bool)

        if cfg.model_type == "rate":
            V = V + (dt / cfg.tau_m_ms) * (-V + np.maximum(0.0, I_tot))
            spike_ring[t % ring_len] = V
        elif cfg.model_type == "lif":
            active = ref_cnt == 0
            if cfg.solver == "exp_euler":
                v_inf = cfg.v_rest_mv + cfg.r_m_mohm * I_tot
                V[active] = v_inf[active] + (V[active] - v_inf[active]) * decay_m
            else:
                dv = (-(V - cfg.v_rest_mv) + cfg.r_m_mohm * I_tot) / cfg.tau_m_ms
                V[active] = V[active] + dt * dv[active]
            ref_cnt[ref_cnt > 0] -= 1
            spiked = V >= cfg.v_thresh_mv
            V[spiked] = cfg.v_reset_mv
            ref_cnt[spiked] = ref_steps
            spike_ring[t % ring_len] = spiked.astype(np.float64)
        elif cfg.model_type == "adex":
            active = ref_cnt == 0
            exp_term = cfg.delta_t_mv * np.exp(np.clip((V - cfg.v_thresh_mv) / cfg.delta_t_mv, -20.0, 15.0))
            dv = (-(V - cfg.v_rest_mv) + exp_term - cfg.r_m_mohm * w_adex + cfg.r_m_mohm * I_tot) / cfg.tau_m_ms
            dw = (cfg.a_adapt * (V - cfg.v_rest_mv) - w_adex) / cfg.tau_w_ms
            V[active] = V[active] + dt * dv[active]
            w_adex = w_adex + dt * dw
            ref_cnt[ref_cnt > 0] -= 1
            spiked = V >= cfg.v_peak_mv
            V[spiked] = cfg.v_reset_mv
            w_adex[spiked] += cfg.b_adapt
            ref_cnt[spiked] = ref_steps
            spike_ring[t % ring_len] = spiked.astype(np.float64)
        elif cfg.model_type == "izhikevich":
            # Standard Izhikevich (0.5 ms substeps for numerical stability)
            sub_dt = 0.5 * dt
            for _ in range(2):
                V = V + sub_dt * (0.04 * V * V + 5.0 * V + 140.0 - u_izh + I_tot * 10.0)
            u_izh = u_izh + dt * (0.02 * (0.2 * V - u_izh))
            spiked = V >= 30.0
            V[spiked] = -65.0
            u_izh[spiked] += 8.0
            spike_ring[t % ring_len] = spiked.astype(np.float64)
        elif cfg.model_type == "hodgkin_huxley":
            prev_v = V.copy()
            V, m_hh, h_hh, n_hh = _hh_step(V, m_hh, h_hh, n_hh, I_tot * 10.0, dt, cfg.solver)
            spiked = (prev_v < 0.0) & (V >= 0.0)
            spike_ring[t % ring_len] = spiked.astype(np.float64)

        if np.any(spiked):
            spike_counts += spiked.astype(np.int64)
            s_idx = np.flatnonzero(spiked)
            if len(spike_times) < 50000:
                t_val = round(t * dt, 4)
                for idx_i in s_idx[:200]:
                    spike_times.append(t_val)
                    spike_neurons.append(int(idx_i))

        v_traces[t] = V[rec_arr]
        lfp_proxy[t] = float(np.mean(V))

    dur_s = max(n_steps * dt / 1000.0, 1e-6)
    return {
        "v_traces": v_traces,
        "lfp_proxy_mv": lfp_proxy,
        "spike_times_ms": spike_times,
        "spike_neurons": spike_neurons,
        "total_spikes": int(np.sum(spike_counts)),
        "firing_rates_hz": spike_counts.astype(np.float64) / dur_s,
    }


def _run_torch_gpu(
    cfg: SimulationConfig,
    W_eff: sparse.csr_matrix,
    I_ext: np.ndarray,
    rec_arr: np.ndarray,
    n_steps: int,
    delay_steps: int,
) -> dict[str, Any]:
    import torch

    device = torch.device("cuda")
    tdtype = torch.float64 if cfg.precision == "float64" else torch.float32
    coo = W_eff.tocoo()
    indices = torch.tensor(np.vstack([coo.row, coo.col]), dtype=torch.long, device=device)
    values = torch.tensor(coo.data, dtype=tdtype, device=device)
    W_t = torch.sparse_coo_tensor(indices, values, size=W_eff.shape).coalesce()

    n = W_eff.shape[0]
    dt = cfg.dt_ms
    V = torch.full((n,), 0.0 if cfg.model_type == "rate" else cfg.v_rest_mv, dtype=tdtype, device=device)
    u_izh = 0.2 * V if cfg.model_type == "izhikevich" else None
    w_adex = torch.zeros((n,), dtype=tdtype, device=device) if cfg.model_type == "adex" else None
    ref_cnt = torch.zeros((n,), dtype=torch.int32, device=device)
    ref_steps = int(round(cfg.t_ref_ms / dt))
    i_syn = torch.zeros((n,), dtype=tdtype, device=device)
    decay_syn = float(np.exp(-dt / cfg.tau_syn_ms))
    decay_m = float(np.exp(-dt / cfg.tau_m_ms))

    ring_len = max(1, delay_steps + 1)
    spike_ring = torch.zeros((ring_len, n), dtype=tdtype, device=device)
    I_ext_t = torch.tensor(I_ext, dtype=tdtype, device=device)
    rec_t = torch.tensor(rec_arr, dtype=torch.long, device=device)

    v_traces = torch.zeros((n_steps, len(rec_arr)), dtype=tdtype, device=device)
    lfp_proxy = torch.zeros((n_steps,), dtype=tdtype, device=device)
    spike_counts = torch.zeros((n,), dtype=torch.int64, device=device)
    spike_times: list[float] = []
    spike_neurons: list[int] = []

    gen = torch.Generator(device=device)
    gen.manual_seed(cfg.seed)

    for t in range(n_steps):
        delayed_idx = (t - delay_steps) % ring_len
        pre_act = spike_ring[delayed_idx]
        syn_in = torch.mv(W_t, pre_act)
        i_syn = i_syn * decay_syn + syn_in
        noise = torch.randn((n,), generator=gen, device=device, dtype=tdtype) * cfg.noise_std if cfg.noise_std > 0 else 0.0
        I_tot = I_ext_t[t] + i_syn + noise

        if cfg.model_type == "rate":
            V = V + (dt / cfg.tau_m_ms) * (-V + torch.clamp(I_tot, min=0.0))
            spike_ring[t % ring_len] = V
        elif cfg.model_type == "lif":
            active = ref_cnt == 0
            if cfg.solver == "exp_euler":
                v_inf = cfg.v_rest_mv + cfg.r_m_mohm * I_tot
                V = torch.where(active, v_inf + (V - v_inf) * decay_m, V)
            else:
                dv = (-(V - cfg.v_rest_mv) + cfg.r_m_mohm * I_tot) / cfg.tau_m_ms
                V = torch.where(active, V + dt * dv, V)
            ref_cnt = torch.clamp(ref_cnt - 1, min=0)
            spiked = V >= cfg.v_thresh_mv
            V = torch.where(spiked, torch.tensor(cfg.v_reset_mv, dtype=tdtype, device=device), V)
            ref_cnt = torch.where(spiked, torch.tensor(ref_steps, dtype=torch.int32, device=device), ref_cnt)
            spike_ring[t % ring_len] = spiked.to(tdtype)
        elif cfg.model_type == "adex" and w_adex is not None:
            active = ref_cnt == 0
            exp_term = cfg.delta_t_mv * torch.exp(torch.clamp((V - cfg.v_thresh_mv) / cfg.delta_t_mv, -20.0, 15.0))
            dv = (-(V - cfg.v_rest_mv) + exp_term - cfg.r_m_mohm * w_adex + cfg.r_m_mohm * I_tot) / cfg.tau_m_ms
            dw = (cfg.a_adapt * (V - cfg.v_rest_mv) - w_adex) / cfg.tau_w_ms
            V = torch.where(active, V + dt * dv, V)
            w_adex = w_adex + dt * dw
            ref_cnt = torch.clamp(ref_cnt - 1, min=0)
            spiked = V >= cfg.v_peak_mv
            V = torch.where(spiked, torch.tensor(cfg.v_reset_mv, dtype=tdtype, device=device), V)
            w_adex = torch.where(spiked, w_adex + cfg.b_adapt, w_adex)
            ref_cnt = torch.where(spiked, torch.tensor(ref_steps, dtype=torch.int32, device=device), ref_cnt)
            spike_ring[t % ring_len] = spiked.to(tdtype)
        elif cfg.model_type == "izhikevich" and u_izh is not None:
            sub_dt = 0.5 * dt
            for _ in range(2):
                V = V + sub_dt * (0.04 * V * V + 5.0 * V + 140.0 - u_izh + I_tot * 10.0)
            u_izh = u_izh + dt * (0.02 * (0.2 * V - u_izh))
            spiked = V >= 30.0
            V = torch.where(spiked, torch.tensor(-65.0, dtype=tdtype, device=device), V)
            u_izh = torch.where(spiked, u_izh + 8.0, u_izh)
            spike_ring[t % ring_len] = spiked.to(tdtype)

        if cfg.model_type != "rate" and torch.any(spiked):
            spike_counts += spiked.to(torch.int64)
            if len(spike_times) < 50000:
                s_idx = torch.nonzero(spiked, as_tuple=False).flatten()[:200].cpu().tolist()
                t_val = round(t * dt, 4)
                for idx_i in s_idx:
                    spike_times.append(t_val)
                    spike_neurons.append(int(idx_i))

        v_traces[t] = V.index_select(0, rec_t)
        lfp_proxy[t] = V.mean()

    torch.cuda.synchronize()
    dur_s = max(n_steps * dt / 1000.0, 1e-6)
    return {
        "v_traces": v_traces.cpu().numpy(),
        "lfp_proxy_mv": lfp_proxy.cpu().numpy(),
        "spike_times_ms": spike_times,
        "spike_neurons": spike_neurons,
        "total_spikes": int(spike_counts.sum().item()),
        "firing_rates_hz": (spike_counts.cpu().numpy().astype(np.float64) / dur_s),
    }

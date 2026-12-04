"""PyTorch distributed (gloo) partitioned neural simulation pathway (Phase 5L Section 5)."""

from __future__ import annotations

import os
import socket
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.distributed as dist
import torch.multiprocessing as mp

from neuroos.compute.gpu_opt import _synthetic_sparse_ei


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _ddp_worker(
    rank: int,
    world_size: int,
    port: int,
    n_neurons: int,
    n_steps: int,
    dt_ms: float,
    weight_scale: float,
    stimulus_na: float,
    seed: int,
    out_file: str,
) -> None:
    os.environ["MASTER_ADDR"] = "127.0.0.1"
    os.environ["MASTER_PORT"] = str(port)
    os.environ.setdefault("GLOO_SOCKET_IFNAME", "Loopback Pseudo-Interface 1")
    dist.init_process_group(backend="gloo", rank=rank, world_size=world_size)
    try:
        W = (_synthetic_sparse_ei(n_neurons, k_per_row=12, seed=seed) * weight_scale).T.tocsr()
        bounds = np.array_split(np.arange(n_neurons), world_size)
        local_idx = bounds[rank]
        max_len = max(len(b) for b in bounds)

        V = torch.full((len(local_idx),), -65.0, dtype=torch.float64)
        spikes_local = torch.zeros((len(local_idx),), dtype=torch.float64)
        spike_counts = torch.zeros((len(local_idx),), dtype=torch.int64)
        W_rows = [torch.from_numpy(W[local_idx, :][:, b].toarray()) for b in bounds]

        v_rest, v_thresh, v_reset, tau_m, r_m = -65.0, -50.0, -65.0, 20.0, 20.0
        for _ in range(n_steps):
            padded = torch.zeros((max_len,), dtype=torch.float64)
            padded[: len(local_idx)] = spikes_local
            gathered = [torch.zeros((max_len,), dtype=torch.float64) for _ in range(world_size)]
            dist.all_gather(gathered, padded)

            I_syn = torch.zeros((len(local_idx),), dtype=torch.float64)
            for j in range(world_size):
                I_syn += W_rows[j] @ gathered[j][: len(bounds[j])]

            V = V + dt_ms * (-(V - v_rest) + r_m * (stimulus_na + I_syn)) / tau_m
            sp = V >= v_thresh
            V = torch.where(sp, torch.full_like(V, v_reset), V)
            spike_counts += sp.to(torch.int64)
            spikes_local = sp.to(torch.float64)

        padded_cnt = torch.zeros((max_len,), dtype=torch.int64)
        padded_cnt[: len(local_idx)] = spike_counts
        all_cnts = [torch.zeros((max_len,), dtype=torch.int64) for _ in range(world_size)]
        dist.all_gather(all_cnts, padded_cnt)
        if rank == 0:
            joined = torch.cat([all_cnts[j][: len(bounds[j])] for j in range(world_size)]).numpy()
            np.save(out_file, joined)
    finally:
        dist.destroy_process_group()


def run_torch_distributed_simulation(
    *,
    n_neurons: int = 120,
    world_size: int = 2,
    duration_ms: float = 40.0,
    dt_ms: float = 0.5,
    weight_scale: float = 0.05,
    stimulus_na: float = 1.2,
    seed: int = 0,
) -> dict[str, Any]:
    """Execute a genuine torch.distributed (gloo) partitioned simulation and verify vs monolithic reference."""
    n_steps = max(2, int(round(duration_ms / dt_ms)))
    port = _find_free_port()

    # Single-process reference (1-step delay matching all_gather)
    W = (_synthetic_sparse_ei(n_neurons, k_per_row=12, seed=seed) * weight_scale).T.tocsr()
    V_ref = np.full(n_neurons, -65.0, dtype=np.float64)
    sp_prev = np.zeros(n_neurons, dtype=np.float64)
    cnt_ref = np.zeros(n_neurons, dtype=np.int64)
    for _ in range(n_steps):
        I_syn = W @ sp_prev
        V_ref = V_ref + dt_ms * (-(V_ref + 65.0) + 20.0 * (stimulus_na + I_syn)) / 20.0
        sp = V_ref >= -50.0
        V_ref[sp] = -65.0
        cnt_ref += sp.astype(np.int64)
        sp_prev = sp.astype(np.float64)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        out_file = str(Path(td) / "ddp_counts.npy")
        mp.spawn(
            _ddp_worker,
            args=(world_size, port, n_neurons, n_steps, dt_ms, weight_scale, stimulus_na, seed, out_file),
            nprocs=world_size,
            join=True,
        )
        ddp_counts = np.load(out_file)

    max_diff = int(np.max(np.abs(cnt_ref - ddp_counts)))
    return {
        "execution_mode": "torch_distributed_gloo_single_host_emulation",
        "hardware_disclaimer": "Single-host gloo multi-process verification; NOT multi-node/multi-GPU NCCL hardware validation.",
        "world_size": world_size,
        "n_neurons": n_neurons,
        "n_steps": n_steps,
        "reference_total_spikes": int(np.sum(cnt_ref)),
        "distributed_total_spikes": int(np.sum(ddp_counts)),
        "max_per_neuron_spike_diff": max_diff,
        "exact_equivalence": max_diff == 0,
    }

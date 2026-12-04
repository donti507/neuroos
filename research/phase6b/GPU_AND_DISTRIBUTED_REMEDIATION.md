# GPU and Distributed Remediation (`P6A-F05`)

## 1. Windows `torch.distributed` `gloo` Bind Fix

- **Root Cause (`P6A-F05`):** On Windows 11, `torch.distributed` with the `gloo` backend failed to bind when `GLOO_SOCKET_IFNAME` was unset (hostname / IPv6 resolution mismatch).
- **Fix Applied (`src/neuroos/compute/distributed_ddp.py`):** Added `os.environ.setdefault("GLOO_SOCKET_IFNAME", "Loopback Pseudo-Interface 1")` inside `_ddp_worker` before `dist.init_process_group`.

## 2. Verification

- `tests/test_phase6b_remediation.py::test_p6a_f05_ddp_gloo_equivalence` ran 2-rank DDP simulation (`n_neurons=64`, `world_size=2`, `duration_ms=20.0`, `seed=0`) and passed with:
  - `exact_equivalence`: `True`
  - `max_per_neuron_spike_diff`: `0`

## 3. Remaining Environment Blockers (`P6A-F07`)

- Remote SLURM/PBS/AWS/GCP/Kubernetes execution and multi-node NCCL InfiniBand runs cannot be verified on this single-node Windows 11 laptop.

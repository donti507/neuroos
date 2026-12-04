# NeuroOS Phase 5G — GPU vs. CPU Equivalence Report

**Hardware:** NVIDIA GeForce RTX 5070 Laptop GPU (8 GB VRAM), PyTorch `2.11.0+cu128`, `precision="float64"`.

## Verified Equivalence (`test_cpu_gpu_numerical_equivalence_rtx5070`)
All four PyTorch-accelerated models (`rate`, `lif`, `adex`, `izhikevich`) were tested on a 68-neuron sparse E/I network (`dt=0.5 ms`, `40 ms`, `seed=7`, `float64`) comparing CPU NumPy/SciPy reference against RTX 5070 CUDA `torch.sparse_coo_tensor`:
- **`rate`:** `max_diff < 1e-6 mV`, identical spikes (`0 == 0`).
- **`lif` (`exp_euler`):** `max_diff = 0.0 mV`, identical spikes.
- **`adex`:** `max_diff < 1e-6 mV`, identical spikes.
- **`izhikevich`:** `max_diff < 1e-6 mV`, identical spikes.
- **Hodgkin–Huxley (`rk4`):** Runs on CPU reference (`dt <= 0.05 ms`, `N <= 512`).
- **Graceful Fallback:** `resolve_biophys_device("auto")` selects `cpu` cleanly if CUDA is absent; pre-execution `estimate_simulation_resources()` blocks runs exceeding 6 GB VRAM budget.

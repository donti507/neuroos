# GPU Optimization Benchmarks (Phase 5J Track E)

**Epistemic Status:** `EXPLORATORY`  
**Hardware:** NVIDIA GeForce RTX 5070 Laptop GPU (8 GB VRAM), Intel Core i9-14900HX (32 logical CPUs), 23.71 GB RAM  
**Module:** [`gpu_opt.py`](file:///e:/NeuroOS/src/neuroos/compute/gpu_opt.py)  
**Notebook:** [`19_gpu_batch_optimization.ipynb`](file:///e:/NeuroOS/notebooks/19_gpu_batch_optimization.ipynb)

## 1. CSR vs. COO Batched Sparse Simulation (`5,000` neurons, `batch_size=8`, `50 ms`, `float32`)

| Sparse Format | Device | Wall Time (ms) | Peak VRAM Allocated (MB) |
| --- | --- | --- | --- |
| `CSR` (`torch.sparse_csr_tensor`) | `cuda` (RTX 5070) | `291.718` | `2.368` |
| `COO` (`torch.sparse_coo_tensor`) | `cuda` (RTX 5070) | `128.922` | `4.878` |

**Interpretation:** On PyTorch `2.11.0+cu128` for `5,000` neurons × `8` batch instances, `COO` was `2.26x` faster (`128.922 ms` vs `291.718 ms`), while `CSR` used `2.06x` less peak VRAM (`2.368 MB` vs `4.878 MB`). Both produced identical firing-rate outputs (`tests/test_phase5j_compute.py`).

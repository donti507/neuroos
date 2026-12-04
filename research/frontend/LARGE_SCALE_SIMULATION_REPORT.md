# Large-Scale & Partitioned Simulation Report (Phase 5J Track F)

**Epistemic Status:** `EXPLORATORY` (Synthetic Scalability & Partition Equivalence)  
**Module:** [`gpu_opt.py`](file:///e:/NeuroOS/src/neuroos/compute/gpu_opt.py)  
**Notebooks:** [`21_distributed_job_execution.ipynb`](file:///e:/NeuroOS/notebooks/21_distributed_job_execution.ipynb), [`24_scientific_resource_benchmarking.ipynb`](file:///e:/NeuroOS/notebooks/24_scientific_resource_benchmarking.ipynb)

## 1. Partitioned Single-Network Equivalence

`run_partitioned_simulation(n_neurons=200, n_partitions=4, duration_ms=50.0)` partitioned a synthetic sparse E/I network into 4 blocks, exchanged `1,200` cross-partition spike messages across `100` steps, and matched the monolithic single-process reference exactly (`reference_total_spikes=400`, `partitioned_total_spikes=400`, `max_per_neuron_spike_diff=0`, `exact_equivalence=True`).

## 2. Large-Scale Synthetic CUDA Benchmarks (`10 ms`, `float32`, RTX 5070)

| Synthetic Neurons | Device | Wall Time (ms) | Peak VRAM Allocated (MB) |
| --- | --- | --- | --- |
| `1,000` (cold) | `cuda` | `114.701` | `0.227` |
| `10,000` | `cuda` | `24.232` | `2.264` |
| `50,000` | `cuda` | `19.471` | `11.303` |
| `139,255` | `cuda` | `26.367` | `32.352` |
| `250,000` | `cuda` | `25.580` | `57.435` |

*Disclaimer: Synthetic E/I sparse graphs measure computational scalability only and are NOT biological whole-brain models.*

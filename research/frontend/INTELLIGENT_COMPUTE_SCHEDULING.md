# Intelligent Compute Scheduling Report

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`scheduler.py`](file:///e:/NeuroOS/src/neuroos/ai/scheduler.py)  
**Functions:** `recommend_compute_device`, `benchmark_cpu_vs_gpu_repeated`  
**API Endpoint:** `POST /api/v1/ai/schedule`  
**SDK Method:** `NeuroOSClient.ai_schedule`

## 1. Scheduling Policy

`recommend_compute_device` selects between `cpu` and `cuda` using workload size (`N * batch >= 10,000` crossover threshold) combined with defensive runtime device inspection (`try/except` around `torch.cuda` so `CUDA_VISIBLE_DEVICES=""` CPU-only environments fall back cleanly without crashing).

## 2. Observed CPU vs. GPU Benchmark

From `benchmark_cpu_vs_gpu_repeated(n_neurons=433, n_repeats=2)` (`task-1818`):

| Device | Cold Latency (ms) | Warm Mean Latency (ms) | Recommended |
| --- | --- | --- | --- |
| `cpu` | `3.57` | `2.49` | `cpu` |
| `cuda` (RTX 5070) | `697.58` | `58.78` | — |

Additional verified observations:
- **Large-scale workload** (`50,000` neurons in [`11_neuroai_autonomous_discovery.ipynb`](file:///e:/NeuroOS/notebooks/11_neuroai_autonomous_discovery.ipynb)): scheduler recommended `cuda`.
- **CPU-only E2E verification** (`CUDA_VISIBLE_DEVICES=""` in `verify_phase5h_e2e.py`, `E2E_PHASE5H_OK`): reported `cuda_available: false`, `recommended_device: "cpu"`.

## 3. Conclusions

For the 433-neuron compass circuit (`N = 433`), CPU execution (`2.49 ms` warm mean) is over 23x faster than CUDA (`58.78 ms` warm mean) and avoids the `697.58 ms` CUDA initialization overhead. GPU acceleration is reserved for large-scale workloads (`N * batch >= 10,000`) when CUDA is genuinely available.

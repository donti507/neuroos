# Intelligent Scheduler Validation (Phase 5J Track D)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`scheduler.py`](file:///e:/NeuroOS/src/neuroos/compute/scheduler.py)  
**Notebook:** [`24_scientific_resource_benchmarking.ipynb`](file:///e:/NeuroOS/notebooks/24_scientific_resource_benchmarking.ipynb)

## 1. Scheduling Factors

`NeuroScheduler.evaluate_job` incorporates `n_neurons`, `n_edges`, sparsity, `model_type`, `solver`, `dt_ms`, `duration_ms`, `precision`, `max_record_neurons`, `queue_length`, `batch_size`, `priority`, `deadline_s`, free VRAM (`torch.cuda.mem_get_info`), and available RAM (`psutil.virtual_memory`).

## 2. Observed Decisions

- **Small workload (`433` neurons, `16,741` edges):** Selected `cpu` (avoids GPU transfer overhead).
- **Large workload (`50,000` neurons, `800,000` edges, `24_scientific_resource_benchmarking.ipynb`):** Selected `cuda` (`free_vram_mb=6999.0`, `estimated_gpu_vram_mb=51.135`, `gpu_transfer_overhead_ms=17.493`, `estimated_cpu_ms=22501.5` vs `estimated_gpu_ms=3167.493`).
- **Queue Ordering & Baseline Comparison:** `order_queue` enforces dependency readiness, priority, deadline, and fair-share owner balance; `compare_schedulers` compares `intelligent` vs `static_cpu` and `static_gpu_fifo`.

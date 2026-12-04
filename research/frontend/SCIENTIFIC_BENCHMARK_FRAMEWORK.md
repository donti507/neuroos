# Scientific Benchmark Framework (Phase 5L Section 8)

**Module:** [`framework.py`](file:///e:/NeuroOS/src/neuroos/benchmarks/framework.py) (`run_scientific_benchmark_suite`)  
**API:** `POST /api/v1/benchmarks/run`

## Repeated-Trial Measurements (`n_repeats=3`, `task-2375`)

| Benchmark | Mean | Std | Min | Max |
| --- | --- | --- | --- | --- |
| `wb_index_search_ms` (139,255 neurons) | `4.02 ms` | `1.719 ms` | `2.618 ms` | `6.442 ms` |
| `cpu_433_lif_ms` (50 ms sim) | `32.872 ms` | `3.013 ms` | `29.187 ms` | `36.566 ms` |
| `batched_10k_x4_ms` (RTX 5070 CUDA, includes cold start) | `384.402 ms` | `378.963 ms` | `114.084 ms` | `920.330 ms` |
| `batched_10k_x4_vram_mb` | `3.321 MB` | `0.0 MB` | `3.320 MB` | `3.321 MB` |

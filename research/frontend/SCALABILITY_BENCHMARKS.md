# NeuroOS Phase 5G — Scalability Benchmarks

All timings measured directly by `scratch/benchmark_phase5g.py` (`LIF`, `exp_euler`, `dt=0.5 ms`, `20 ms` / 40 steps, `float32`).

## 1. Synthetic Sparse E/I Scalability (CPU vs. RTX 5070 CUDA)
*(Explicitly separated from biological connectome validity.)*

| Neurons (`N`) | Estimated Mem (MB) | CPU Reference (ms) | RTX 5070 CUDA (ms) | Notes |
|---|---|---|---|---|
| `68` | `0.008` | `3.48` | `585.87` | Initial CUDA context/kernel warmup |
| `433` | `0.039` | `4.97` | `48.78` | CPU faster for small networks |
| `1,000` | `0.153` | `4.32` | `44.48` | CPU faster |
| `5,000` | `3.023` | `37.36` | `94.54` | CPU faster |
| `10,000` | `7.649` | `105.73` | `117.48` | Near crossover |
| `50,000` | `38.320` | `537.08` | `473.44` | **CUDA faster** |
| **`139,255`** | **`106.755`** | **`2,767.37`** | **`1,796.71`** | **Full FlyWire scale on 8 GB VRAM** |

## 2. Real Connectome (`FAFB v783`, `433` Compass Neurons, `50 ms`)
- **CPU:** `13.38 ms` | **RTX 5070 CUDA:** `332.64 ms`

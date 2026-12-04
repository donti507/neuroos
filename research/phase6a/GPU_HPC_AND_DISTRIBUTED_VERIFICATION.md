# GPU, HPC and Distributed Verification (Phase 6A)

**Evidence:** [`numerical_bio_gpu_audit.json`](file:///e:/NeuroOS/research/phase6a/evidence/numerical_bio_gpu_audit.json)

## RTX 5070 CUDA Scaling (`10 ms`, `float32`, CSR, explicit `torch.cuda.synchronize()`)

| Neurons | Phase | Median (ms) | Mean ± Std (ms) | Peak VRAM (MB) |
| --- | --- | --- | --- | --- |
| `1,000` | Cold | `1537.641` | — | `0.227` |
| `1,000` | Warm (5×) | `50.690` | `51.006 ± 2.093` | `0.227` |
| `10,000` | Warm (5×) | `44.525` | `45.784 ± 2.320` | `2.264` |
| `50,000` | Warm (5×) | `57.885` | `57.260 ± 1.733` | `11.303` |
| `139,255` | Warm (5×) | `68.835` | `68.919 ± 2.152` | `32.352` |
| `250,000` | Warm (5×) | `109.784` | `119.154 ± 31.519` | `57.435` |

- **PyTorch `gloo` Distributed (`world_size=2`):** Verified `exact_equivalence = True` (`diff=0`), with Windows IPv6 fallback warning (`P6A-F05`).
- **SLURM / Cloud / PostgreSQL:** `EXTERNALLY_UNVERIFIED`.

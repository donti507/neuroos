# Competitor Comparison Matrix (Phase 5L Section 8)

**API:** `GET /api/v1/benchmarks/competitors`

| Tool | Primary Focus | Connectome-Native | Multi-Species Provenance | GPU Sparse SpMM |
| --- | --- | --- | --- | --- |
| **Brian2** | Spiking neural networks (code-gen) | No | No | Via Brian2CUDA |
| **NEST** | Large-scale point-neuron HPC | No | No | NEST GPU |
| **NEURON** | Multi-compartmental biophysics | No | No | CoreNEURON |
| **FlyBrainLab / navis / neuPrint** | *Drosophila* connectome queries & rendering | Yes | No | No |
| **NeuroOS (Phase 5L)** | Connectome-to-simulation + epistemic audit + lab workflow | Yes | Yes | PyTorch CSR/COO |

*Note: External simulators (`brian2`, `nest`, `neuron`) are not installed locally; no runtime claims are fabricated.*

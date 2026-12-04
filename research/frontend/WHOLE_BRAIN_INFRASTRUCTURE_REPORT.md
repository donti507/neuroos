# Whole-Brain Infrastructure Report (Phase 5L Section 3)

- **Index:** `wb_index.db` indexes `139,255` FAFB v783 proofread neurons across `79` neuropils (`2,781,037` records).
- **Measured Search Latency (`run_scientific_benchmark_suite`, `n_repeats=3`):** `mean = 4.02 ms`, `std = 1.719 ms` (`min = 2.618 ms`, `max = 6.442 ms`).
- **Explicit Distinction:** `139,255` neurons are anatomically/neuropil-indexed; `433` central-complex neurons have full local neuron-to-neuron adjacency and simulation parity; synthetic 250k-neuron CUDA benchmarks measure computational scaling only.

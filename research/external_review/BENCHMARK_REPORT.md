# NeuroOS Computational Performance, Memory & Scalability Benchmark

**Environment:** Windows (Python 3.12.10, NumPy 2.5.4, SciPy 1.18.1, Pandas 3.1.1, PyTorch 2.11.0+cu128, CPU execution with `tracemalloc` active).  
**Optional dependencies:** `ripser_installed = False`.

---

## 1. Measured Runtime & Peak Memory (`fafb`: 433 neurons, 16,741 edges)

| Operation | Wall Time (s) | Peak Traced Memory (MB) | Asymptotic Complexity |
|---|---:|---:|---|
| `Core: load_graph(fafb) + signed_normalized_matrix` | 0.090 | 4.64 | $O(N^3)$ (dense `eigvals`) |
| `Twin: simulate_hold(16 headings, 40 steps)` | 0.102 | 2.93 | $O(H \cdot T \cdot M \cdot N^2)$ |
| `Twin: simulate_hold(64 headings, 200 steps)` | 0.644 | 7.94 | $O(H \cdot T \cdot M \cdot N^2)$ |
| `Twin: settle_ring(64 headings, 300 steps)` | 0.835 | 2.58 | $O(H \cdot T_{\text{settle}} \cdot M \cdot N^2)$ |
| `Twin: refit_cell_type_gains(cold, 30 steps, 1 restart)` | 13.038 | 106.41 | $O(R \cdot S \cdot B \cdot T \cdot M \cdot N^2)$ |
| `Trust: wiring_map_distance(fafb, fafb_buhmann)` | 0.057 | 5.79 | $O(N^3)$ (MDS `eigh`) |
| `Trust: depth_matched_distance(5 reps)` | 0.527 | 13.00 | $O(R_{\text{thin}} \cdot N^3)$ |
| `Trust: jacobian_spectrum(64 headings, stride=8)` | 0.263 | 7.19 | $O((H/\text{stride}) \cdot N^3)$ |
| `Trust: predict_slow_subspace_drift(64 headings)` | 4.665 | 12.71 | $O(U \cdot N^3)$ ($U$ = unique ReLU masks) |
| `Causal: run_silencing_intervention(40 steps)` | 0.446 | 13.53 | $O(H \cdot T \cdot N^2 + (H/\text{stride}) \cdot N^3)$ |
| `Proof: score_synapse_drift_sensitivity(16 headings)` | 1.915 | 14.04 | $O(U \cdot N^3 + H \cdot |E|)$ |
| `Proof: audit_release_diff(banc v626 -> v888)` | 0.004 | 4.02 | $O(N^2)$ |
| `Exp: exact_unordered_pair_permutation(n=8)` | **47.444** | 4.44 | $O(n! \cdot n \log n)$ (Python `spearmanr` loop) |
| `Exp: exact_fly_sign_flip(n=4)` | < 0.001 | < 0.01 | $O(2^K \cdot K)$ |
| `Reproduce: verify_reference_parity(46 cases)` | 8.908 | 7.73 | $O(46 \cdot 16 \cdot 40 \cdot N^2)$ |
| **Full `python -m pytest` suite (24 tests)** | **52.190** | — | — |

---

## 2. Bottlenecks & Scalability Limits

1. **Critical Bottleneck — `exact_unordered_pair_permutation` (47.444 s for $n=8$):**  
   Calling `scipy.stats.spearmanr` inside a Python loop for $8! = 40{,}320$ permutations incurs ~1.1 ms of Python/SciPy dispatch overhead per call. Pre-ranking `x` and `y` once and computing vectorized rank-dot-products (`ranks @ perms.T`) will reduce $n=8$ runtime from **47.4 s to < 0.05 s** (~1000x speedup).
2. **CPU Autograd Memory & Time — `refit_cell_type_gains` (13.0 s, 106.4 MB for 30 steps):**  
   Unrolling 40 steps $\times$ 2 micro-steps = 80 dense $433 \times 433$ matmuls in PyTorch autograd retains all intermediate activations ($B=128$). A full Fix C run (2,000 steps $\times$ 4 restarts) requires GPU acceleration (`cuda`) or sparse CSR kernels.
3. **Whole-Brain Scaling ($N \gg 1{,}000$):**  
   `signed_normalized_matrix()`, `jacobian_spectrum()`, and `slow_projection()` use dense $O(N^3)$ eigendecomposition (`np.linalg.eigvals` / `scipy.linalg.eig`). While sub-second at $N \approx 434$, scaling NeuroOS to larger central-complex or whole-brain circuits ($N > 5{,}000$) will require sparse Arnoldi/Krylov eigensolvers (`scipy.sparse.linalg.eigs`) and sparse CSR forward passes (`sp.csr_matrix`) in `NeuroTwin`.

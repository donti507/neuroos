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

1. **Resolved — `exact_unordered_pair_permutation` (47.444 s $\to$ 0.0184 s):**  
   Vectorized tie-aware rank-dot-products (`scipy.stats.rankdata` + batched matrix-vector products) eliminated the Python `spearmanr` dispatch loop, achieving a **2,581.6x** speedup while preserving exact tie handling.
2. **Sparse CSR vs. Dense Forward Passes:**  
   `simulate_hold(..., use_sparse=True)` outperforms dense NumPy even at $N = 433$ (`0.285 s` vs. `0.710 s`) and cuts peak memory by **4.0x** at $N = 2{,}500$ (`15.51 MB` vs. `62.40 MB`).
3. **CPU vs. CUDA Refitting:**  
   `refit_cell_type_gains(..., device="cuda")` cuts 100-step 2-restart runtime by **2.17x** (`18.37 s` $\to$ `8.46 s`), with larger gains at higher batch sizes or 2,000-step Fix C protocols.
4. **Whole-Brain Eigendecomposition ($N \gg 1{,}000$):**  
   `signed_normalized_matrix()`, `jacobian_spectrum()`, and `slow_projection_checked()` still use dense $O(N^3)$ eigensolvers (`np.linalg.eigvals` / `scipy.linalg.eig`); scaling to $>5{,}000$ neurons will require sparse Arnoldi/Krylov solvers (`scipy.sparse.linalg.eigs`).

## 3. Phase 2 Optimization & Hardware Benchmarks (Before vs. After)

Measured on Windows (Python 3.12.10, PyTorch 2.11.0+cu128, NVIDIA GeForce RTX 5070 Laptop GPU, `ripser 0.6.15` installed):

| Benchmark | Before (Phase 1) | After (Phase 2) | Speedup / Memory Gain |
|---|---:|---:|---:|
| `exact_unordered_pair_permutation(n=8, 40,320 perms)` | 47.444 s | **0.0184 s** | **2,581.6x faster** (exact ties preserved) |
| `simulate_hold(N=433, 64h, 200s)` Dense vs. Sparse CSR | 0.7099 s (8.31 MB) | **0.2850 s (7.17 MB)** | **2.49x faster** |
| `simulate_hold(N=2,500, 16h, 40s, 1% density)` Dense vs. Sparse CSR | 0.3356 s (62.40 MB) | **0.0808 s (15.51 MB)** | **4.15x faster, 4.02x less memory** |
| `refit_cell_type_gains(100 steps, 2 restarts)` CPU vs. CUDA | 18.366 s (CPU, `6.62°`) | **8.464 s (CUDA, `6.73°`)** | **2.17x faster** |

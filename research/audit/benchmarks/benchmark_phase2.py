"""Phase 2 benchmark: vectorized permutation, sparse vs dense simulation, CPU vs CUDA refit."""

import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(r"e:\NeuroOS\src")))

import numpy as np
import pandas as pd
import scipy.sparse as sp
import torch

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.core.contracts import CircuitParams
from neuroos.experiment.design import exact_unordered_pair_permutation
from neuroos.twin.simulator import refit_cell_type_gains, simulate_hold

adapter = ChessFlyZipAdapter(r"e:\NeuroOS\references")
fafb = adapter.load_graph("fafb")
p_clean = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
p_noise = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.5)
W0 = fafb.signed_normalized_matrix()
W0_csr = sp.csr_matrix(W0)
masks = fafb.family_masks()
th64 = np.linspace(-np.pi, np.pi, 64, endpoint=False)

# 1. Vectorized permutation benchmark (compare vs 47.444 s baseline)
t0 = time.perf_counter()
res_perm = exact_unordered_pair_permutation(np.arange(8, dtype=float), np.arange(8, dtype=float))
dt_perm = time.perf_counter() - t0
print(f"Permutation(n=8, 40320 exact): {dt_perm:.4f} s (was 47.444 s, speedup {47.444/dt_perm:.1f}x)")

# 2. Sparse vs Dense simulate_hold at N=433 (fafb)
for label, use_sp, mat in [("Dense N=433 (64h,200s)", False, W0), ("Sparse CSR N=433 (64h,200s)", True, W0_csr)]:
    tracemalloc.start()
    t0 = time.perf_counter()
    simulate_hold(mat, masks, p_clean, th64, steps=200, use_sparse=use_sp)
    dt = time.perf_counter() - t0
    _, pk = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{label:32s}: {dt:.4f} s | peak {pk/(1024**2):.2f} MB")

# 3. Sparse vs Dense at N=2500 (1% density)
rng = np.random.default_rng(0)
N = 2500
W_sp = sp.random(N, N, density=0.01, format="csr", random_state=rng, dtype=np.float64)
W_de = W_sp.toarray()
m_big = {"ER": np.ones(N), "PEN": np.zeros(N), "EPG": np.ones(N)}
p_big = CircuitParams("syn", "neuron", 0, 0.0, np.zeros(N), np.zeros((3, N)), np.zeros(N), np.zeros(N), np.ones((N, 2)), np.zeros(2))
for label, use_sp, mat in [(f"Dense N={N} (16h,40s,1%)", False, W_de), (f"Sparse CSR N={N} (16h,40s,1%)", True, W_sp)]:
    tracemalloc.start()
    t0 = time.perf_counter()
    simulate_hold(mat, m_big, p_big, th64[:16], steps=40, use_sparse=use_sp)
    dt = time.perf_counter() - t0
    _, pk = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{label:32s}: {dt:.4f} s | peak {pk/(1024**2):.2f} MB")

# 4. CPU vs CUDA refit_cell_type_gains (100 steps, 2 restarts)
th_tr = rng.uniform(-np.pi, np.pi, 500)
th_va = np.linspace(-np.pi, np.pi, 32, endpoint=False)
th_te = np.linspace(-np.pi + 0.03, np.pi + 0.03, 16, endpoint=False)
for dev in (["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]):
    if dev == "cuda":
        # Warmup CUDA context
        torch.zeros(1, device="cuda")
        torch.cuda.synchronize()
    t0 = time.perf_counter()
    _, _, met = refit_cell_type_gains(
        fafb, p_noise, th_tr, th_va, th_te, protocol="restart", steps=100, restarts=2, seed=0, device=dev
    )
    if dev == "cuda":
        torch.cuda.synchronize()
    dt = time.perf_counter() - t0
    print(f"Refit(100s,2r) on {dev:4s}: {dt:.3f} s | test_err={met['test_error']:.2f} deg")

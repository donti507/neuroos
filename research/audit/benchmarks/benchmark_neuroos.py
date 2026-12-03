"""Benchmark computational runtime, peak memory, and scalability of all 6 NeuroOS modules."""

import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(r"e:\NeuroOS\src")))

import numpy as np

from neuroos.causal.mechanisms import run_silencing_intervention
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.experiment.design import exact_fly_sign_flip, exact_unordered_pair_permutation, expected_information_gain
from neuroos.proof.prioritizer import audit_release_diff, score_synapse_drift_sensitivity
from neuroos.reproduce.manifest import verify_reference_parity
from neuroos.trust.distances import depth_matched_distance, wiring_map_distance
from neuroos.trust.slow_subspace import jacobian_spectrum, predict_slow_subspace_drift
from neuroos.twin.simulator import refit_cell_type_gains, settle_ring, simulate_hold

try:
    import ripser
    HAS_RIPSER = True
except ImportError:
    HAS_RIPSER = False

adapter = ChessFlyZipAdapter(r"e:\NeuroOS\references")


def bench(name, fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    res = fn()
    dt = time.perf_counter() - t0
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{name:42s} | {dt:7.3f} s | peak {peak / (1024**2):7.2f} MB")
    return res, dt, peak / (1024**2)


print(f"ripser_installed={HAS_RIPSER}")
fafb = adapter.load_graph("fafb")
fafb_buh = adapter.load_graph("fafb_buhmann")
mcns = adapter.load_graph("mcns")
banc = adapter.load_graph("banc")
banc_v626 = adapter.load_graph("banc_v626")
p_clean = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
p_noise = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.5)
W0 = fafb.signed_normalized_matrix()
masks = fafb.family_masks()
th16 = np.linspace(-np.pi, np.pi, 16, endpoint=False)
th64 = np.linspace(-np.pi, np.pi, 64, endpoint=False)

bench("Core: load_graph(fafb) + signed_norm", lambda: adapter.load_graph("fafb").signed_normalized_matrix())
bench("Twin: simulate_hold(16h, 40 steps)", lambda: simulate_hold(W0, masks, p_clean, th16, steps=40))
bench("Twin: simulate_hold(64h, 200 steps)", lambda: simulate_hold(W0, masks, p_clean, th64, steps=200))
bench("Twin: settle_ring(64h, 300 steps)", lambda: settle_ring(W0 * np.exp(p_clean.g)[:, None], masks, p_clean, n_headings=64))
bench("Twin: refit_cell_type_gains(cold,30s,1r)", lambda: refit_cell_type_gains(fafb, p_noise, protocol="cold", steps=30, restarts=1))

bench("Trust: wiring_map_distance(fafb,buh)", lambda: wiring_map_distance(fafb, fafb_buh, reference=mcns))
bench("Trust: depth_matched_distance(5 reps)", lambda: depth_matched_distance(fafb, fafb_buh, target_depth=141579, thresh=5, reps=5))

W_base = W0 * np.exp(p_clean.g)[:, None]
W_buh = fafb_buh.signed_normalized_matrix() * np.exp(p_clean.g)[:, None]
W_pert = W_base + 0.02 * (W_buh - W_base)
ring, theta, _ = settle_ring(W_base, masks, p_clean, n_headings=64)
bench("Trust: jacobian_spectrum(64h, stride=8)", lambda: jacobian_spectrum(ring, W_base))
bench("Trust: predict_slow_subspace_drift(64h)", lambda: predict_slow_subspace_drift(ring, theta, W_base, W_pert, masks["EPG"], p_clean.R, p_clean.r))

bench("Causal: run_silencing_intervention(40s)", lambda: run_silencing_intervention(fafb, p_clean, "Delta7", th16, steps=40))
bench("Proof: score_synapse_drift_sens(16h)", lambda: score_synapse_drift_sensitivity(fafb, p_clean, n_headings=16))
bench("Proof: audit_release_diff(banc v626->888)", lambda: audit_release_diff(banc_v626, banc))
bench("Exp: exact_unordered_pair_perm(n=8)", lambda: exact_unordered_pair_permutation(np.arange(8, dtype=float), np.arange(8, dtype=float)))
bench("Exp: exact_fly_sign_flip(n=4)", lambda: exact_fly_sign_flip(np.array([0.4, 0.5, 0.6, 0.7])))
bench("Reproduce: verify_reference_parity(46)", lambda: verify_reference_parity(adapter, tolerance_deg=0.05))

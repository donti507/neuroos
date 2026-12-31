"""Run frozen cells and retain every paired decision, stopping time and call count."""

import itertools
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from neuroos.audit import allocation, bank, confseq, nested, synthetic

root = Path("results/nested_v1")
methods = [
    "nested",
    "fixed",
    "three",
    "wald",
    "naive",
    "adaptive",
    "uniform",
    "random",
    "quarter",
]


def wilson(mask):
    p = mask.mean()
    a = 1.96**2 / len(mask)
    d = np.sqrt(a * p * (1 - p) + a * a / 4)
    return [p, (p + a / 2 - d) / (1 + a), (p + a / 2 + d) / (1 + a)]


def run(job):
    mode, i, params = job
    start = time.perf_counter()
    rate = mode == "rate"
    rng = np.random.default_rng(
        np.random.SeedSequence(734 if rate else 731).spawn(i + 1)[i]
    )
    if rate:
        m = np.load(root / "margins.npy")[i]
        data = np.load(root / "evaluate.npy")[i]
        truth = abs(data.mean(-1))
        independent = np.array([abs(math.fsum(row) / 64) for row in data])
        if not np.array_equal(independent >= m, truth >= m):
            raise ValueError("Bank classification mismatch")
        theta = (truth >= m).mean()
        eps = 0.1
        y = bank.replay(data, rng, (500, 200))
        amplitude = None
        boundary = int((truth == m).sum())
    else:
        eps, factor, ratio, near = params
        theta = eps * factor
        m = 1.0
        y, amplitude, mu = synthetic.generate(rng, theta, near, ratio, (2000, 200))
        boundary = int((abs(mu) == m).sum())
    built = time.perf_counter()
    lo, hi = confseq.intervals(y, amplitude)
    labels = confseq.classify(lo, hi, m)
    n = y.shape[-1]
    early = allocation.allocate(labels, n)
    prepared = time.perf_counter()
    plugin = np.where(abs((lo[..., -1] + hi[..., -1]) / 2) >= m, 1, -1)
    raw = {}
    rows = {}
    for method in methods:
        t = time.perf_counter()
        status, cost = early
        if method in ("fixed", "wald", "naive"):
            status, cost = plugin, np.full(plugin.shape, n)
        if method == "uniform":
            status, cost = labels[..., -1], np.full(plugin.shape, n)
        if method == "random":
            status, cost = allocation.allocate(
                labels, rng.integers(n // 2, n + 1, plugin.shape)
            )
        decision, j = nested.decide(status, eps, 12 if rate else 1, method)
        calls = cost.cumsum(1)[np.arange(len(j)), j]
        elapsed = time.perf_counter() - t
        raw[method] = np.column_stack([decision, j + 1, calls]).astype("int16")
        valid = method != "wald" and (rate or method not in ("naive", "fixed"))
        rows[method] = {
            "eligible": valid,
            "seconds": elapsed,
            "coverage": wilson(decision != 0),
            "false_robust": wilson(decision < 0) if theta >= eps else None,
            "false_fragile": wilson(decision > 0) if theta <= eps else None,
            "median": float(np.median(calls[decision != 0]))
            if decision.any()
            else None,
            "total": int(calls.sum()),
        }
    np.savez_compressed(root / f"{mode}{i}.npz", **raw)
    return {
        "cell": i,
        "params": params,
        "theta": theta,
        "margin": m,
        "boundary": boundary,
        "build": built - start,
        "prepare": prepared - built,
        "undecided": int((early[0] == 0).sum()),
        "methods": rows,
    }


if __name__ == "__main__":
    mode = sys.argv[1]
    cells = (
        list(
            itertools.product(
                [0.05, 0.1], [0, 0.5, 1, 1.5, 2], [1, 3, 10], [0.01, 0.1, 0.3]
            )
        )
        if mode == "synthetic"
        else range(12)
    )
    start = time.perf_counter()
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(run, [(mode, i, x) for i, x in enumerate(cells)]))
    (root / f"{mode}.json").write_text(
        json.dumps({"seconds": time.perf_counter() - start, "rows": rows}, indent=2)
    )

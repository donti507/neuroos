"""Measure CPU-only bank replay through each recorded stopping graph."""

import time

import numpy as np
from nested_replay import methods, root

from neuroos.audit import allocation, bank, confseq, nested


def check(y, margin, method, budget):
    if method in ("fixed", "naive", "wald"):
        status = np.where(abs(y.mean(-1)) >= margin, 1, -1)
        cost = np.full(status.shape, 64)
    else:
        labels = confseq.classify(*confseq.intervals(y), margin)
        if method == "uniform":
            status, cost = labels[..., -1], np.full(labels.shape[:-1], 64)
        else:
            status, cost = allocation.allocate(
                labels, budget if method == "random" else 64
            )
    decision, index = nested.decide(status, 0.1, 12, method)
    return decision[0], index[0] + 1, cost.sum()


if __name__ == "__main__":
    timings = np.empty((12, 500, len(methods)))
    for i, stream in enumerate(np.random.SeedSequence(734).spawn(12)):
        rng = np.random.default_rng(stream)
        data = np.load(root / "evaluate.npy")[i]
        m = np.load(root / "margins.npy")[i]
        trials = bank.replay(data, rng, (500, 200))
        budgets = rng.integers(32, 65, (500, 200))
        with np.load(root / f"rate{i}.npz") as archive:
            records = dict(archive)
        for j in range(500):
            for ix in np.roll(np.arange(len(methods)), j):
                key = methods[ix]
                expected = records[key][j]
                n = expected[1]
                start = time.perf_counter_ns()
                observed = check(trials[j : j + 1, :n], m, key, budgets[j : j + 1, :n])
                timings[i, j, ix] = time.perf_counter_ns() - start
                if not np.array_equal(expected, observed):
                    raise ValueError((i, j, key, expected, observed))
    np.save(root / "rate_replay_ns", timings)

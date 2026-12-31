import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from neuroos.audit.bank import draw

if __name__ == "__main__":
    phase, path = sys.argv[1:]
    seed, n = {"calibrate": (732, 20), "evaluate": (733, 200)}[phase]
    out = Path("results/nested_v1")
    cells = list(itertools.product(["mcns", "hemibrain"], range(3), [0.05, 0.2]))
    if phase == "evaluate":
        margins = np.load(out / "margins.npy")
    start = time.perf_counter()
    jobs = [
        (path, *cell, stream, n)
        for cell, stream in zip(cells, np.random.SeedSequence(seed).spawn(12))
    ]
    with ProcessPoolExecutor(4) as pool:
        data = np.stack(list(pool.map(draw, jobs)))
    if not np.isfinite(data).all() or np.max(abs(data)) > 1:
        raise ValueError("Invalid bank")
    np.save(out / phase, data)
    if phase == "calibrate":
        margins = np.maximum(0.001, np.quantile(abs(data.mean(-1)), 0.9, axis=1))
        np.save(out / "margins", margins)
    print(
        json.dumps(
            {
                "seconds": time.perf_counter() - start,
                "seed": seed,
                "cells": cells,
                "margins": margins.tolist(),
                "heading_calls": 12 * (n + 1) * 64,
            }
        )
    )

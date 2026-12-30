"""Generate deterministic paired rate trials from the external archive."""

import numpy as np
from scipy.sparse import csr_matrix

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.twin.simulator import simulate_hold, wrap_angle


def draw(job):
    path, version, seed, scale, stream, count = job
    adapter = ChessFlyZipAdapter(path)
    graph = adapter.load_graph(version)
    params = adapter.load_stage4d_params(version, seed, 0.5)
    weights = csr_matrix(graph.signed_normalized_matrix())
    masks = graph.family_masks()
    angles = np.arange(64) * (np.pi / 32)
    rng = np.random.default_rng(stream)

    def loss(matrix):
        result = simulate_hold(matrix, masks, params, angles, use_sparse=True)
        if result.diverged_mask.any():
            raise ValueError("Divergent trajectory")
        return np.abs(wrap_angle(result.decoded_theta[:, -1] - angles)) / np.pi

    baseline = loss(weights)
    trials = []
    for _ in range(count):
        matrix = weights.copy()
        matrix.data *= rng.uniform(1 - scale, 1 + scale, len(matrix.data))
        trials.append(loss(matrix) - baseline)
    return np.array(trials)


def replay(bank, rng, shape):
    selected = bank[rng.integers(len(bank), size=shape)]
    return rng.permuted(selected, axis=-1)

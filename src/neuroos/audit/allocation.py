import numpy as np


def allocate(labels, budget):
    n = labels.shape[-1]
    if np.any(np.asarray(budget) < 1) or np.any(np.asarray(budget) > n):
        raise ValueError("Budget outside trial range")
    first = (labels != 0).argmax(-1)
    used = np.minimum(np.where(labels.any(-1), first + 1, n), budget)
    return np.take_along_axis(labels, used[..., None] - 1, -1)[..., 0], used

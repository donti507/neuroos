"""Outer decisions coded -1 robust, 0 inconclusive, +1 fragile."""

import numpy as np
from scipy.stats import binom

from .multiple import tail


def bounds(eps, delta):
    if not 0 <= delta < min(eps, 1 - eps):
        raise ValueError("Invalid uncertainty")
    return 1 / (1 - eps + delta), 1 / (eps + delta)


def stop(robust, fragile):
    hit = robust | fragile
    index = np.where(hit.any(1), hit.argmax(1), hit.shape[1] - 1)
    rows = np.arange(len(index))
    return fragile[rows, index].astype(int) - robust[rows, index], index


def decide(labels, eps, k, method):
    z = (labels >= 0).cumsum(1)
    w = (labels > 0).cumsum(1)
    n = np.arange(1, labels.shape[1] + 1)
    risk = tail(k)
    level = -np.log(risk)
    if method in ("fixed", "three", "adaptive"):
        step = 20 if method == "adaptive" else len(n)
        looks = n[step - 1 :: step]
        if len(looks) == 0:
            raise ValueError("Insufficient budget")
        limit = risk / (
            10 if method == "adaptive" else 1
        )  # Ten planned looks, even on a prefix.
        out, index = stop(
            binom.cdf(z[:, looks - 1], looks, eps) <= limit,
            binom.sf(w[:, looks - 1] - 1, looks, eps) <= limit,
        )
        return out, looks[index] - 1
    if method == "wald":
        low, high = eps * 0.5, eps * 1.5
        log_lr = w * np.log(high / low) + (n - w) * np.log((1 - high) / (1 - low))
        return stop(log_lr <= -level, log_lr >= level)
    delta = 0 if method == "naive" else 0.001
    a, b = bounds(eps, delta)
    f = 0.25 if method == "quarter" else 0.5
    r = z * np.log1p(-f) + (n - z) * np.log1p(f * a * (eps - delta))
    s = (n - w) * np.log1p(-f) + w * np.log1p(f * b * (1 - eps - delta))
    return stop(r >= level, s >= level)

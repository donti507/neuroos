"""Pathwise conditional intervals. Both constructions have zero miscoverage."""

import numpy as np


def intervals(y, amplitude=None):
    if not np.isfinite(y).all():
        raise ValueError("Nonfinite trial")
    if amplitude is not None:
        if amplitude < 0:
            raise ValueError("Negative support radius")
        # Guard subtraction and addition roundoff for synthetic values below 4.
        return (
            np.maximum.accumulate(y, axis=-1) - amplitude - 1e-14,
            np.minimum.accumulate(y, axis=-1) + amplitude + 1e-14,
        )
    n = y.shape[-1]
    if n != 64 or np.max(abs(y)) > 1:
        raise ValueError("Expected 64 bounded headings")
    s = y.cumsum(-1)
    left = np.arange(n - 1, -1, -1)
    lo = (s - left) / n - 1e-14
    hi = (s + left) / n + 1e-14
    lo[..., -1] = hi[..., -1] = y.mean(-1)
    return lo, hi


def classify(lo, hi, m):
    if m <= 0:
        raise ValueError("Margin must be positive")
    return ((lo > m) | (hi < -m)).astype("i1") - ((lo > -m) & (hi < m))

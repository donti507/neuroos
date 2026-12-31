import numpy as np


def generate(rng, theta, near, ratio, shape):
    good = (1 - near) * 0.25**2 + near * 0.99**2
    bad = (1 - near) * 1.5**2 + near
    amplitude = np.sqrt((1 - theta) * good + theta * bad) / ratio
    close = rng.random(shape) < near
    magnitude = np.where(
        rng.random(shape) < theta,
        np.where(close, 1.0, 1.5),
        np.where(close, 0.99, 0.25),
    )
    mu = magnitude * rng.choice([-1, 1], shape)
    noise = rng.choice(np.array([-1, 1], dtype="i1"), shape + (16,))
    return mu[..., None] + noise * amplitude, amplitude, mu

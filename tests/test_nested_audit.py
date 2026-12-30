import itertools

import numpy as np
import pytest

from neuroos.audit import allocation, bank, confseq, multiple, nested, synthetic


def test_bounds_and_family():
    a, b = nested.bounds(0.1, 0.01)
    assert 1 - a * 0.91 == pytest.approx(0)
    assert 1 - b * 0.11 == pytest.approx(0)
    assert 1 - (b + 0.01) * 0.11 < 0
    assert multiple.tail(12) * 24 == pytest.approx(0.05)
    with pytest.raises(ValueError):
        nested.bounds(0.1, 0.1)


def test_equality_and_exhaustion():
    y = np.repeat(np.array([-0.5, 0.5, 0.75, 0])[:, None], 64, axis=1)
    labels = confseq.classify(*confseq.intervals(y), 0.5)
    assert labels[:, -1].tolist() == [0, 0, 1, -1]
    result, cost = allocation.allocate(labels, 1)
    assert not result.any() and (cost == 1).all()
    assert nested.decide(np.zeros((1, 200)), 0.1, 1, "nested")[0][0] == 0


def test_optional_stopping_exact_boundary():
    # Exhaust every binary path at theta=epsilon and sum first-crossing mass.
    paths = np.array(list(itertools.product([-1, 1], repeat=12)))
    decision, index = nested.decide(paths, 0.5, 1, "naive")
    assert 0 < np.mean(decision != 0) <= 0.05
    assert np.any(index < 11)
    assert np.mean(decision < 0) <= 0.025


def test_replay_and_finite_population():
    data = np.random.default_rng(42).uniform(-1, 1, (5, 64))

    def sample():
        return bank.replay(data, np.random.default_rng(7), (10, 20))

    y = sample()
    np.testing.assert_array_equal(y, sample())
    for row in y.reshape(-1, 64):
        assert any(np.array_equal(np.sort(row), np.sort(x)) for x in data)
    lo, hi = confseq.intervals(y)
    truth = y.mean(-1, keepdims=True)
    assert (lo <= truth).all() and (hi >= truth).all()
    np.testing.assert_array_equal(lo[..., -1], hi[..., -1])


def test_conditional_support():
    y, radius, mu = synthetic.generate(np.random.default_rng(5), 0.05, 0.3, 3, (5000,))
    lo, hi = confseq.intervals(y, radius)
    assert (lo <= mu[:, None]).all() and (hi >= mu[:, None]).all()
    assert (abs(mu) == 1).any()
    assert np.mean(abs(mu) >= 1) == pytest.approx(0.05, abs=0.015)


def test_adaptive_spending_uses_planned_horizon():
    # A short prefix must retain the ten-look multiplicity correction.
    x = np.full((1, 200), -1)
    assert nested.decide(x[:, :60], 0.1, 12, "adaptive")[0][0] == 0
    assert nested.decide(x, 0.1, 12, "adaptive")[1][0] == 99


def test_exact_nested_stopping_risk():
    paths = np.array(list(itertools.product([-1, 1], repeat=12)))
    decision, index = nested.decide(paths, 0.5, 1, "nested")
    assert np.mean(decision != 0) <= 0.05
    assert (index < 11).any()
    assert np.sum(decision == -1) == np.sum(decision == 1)

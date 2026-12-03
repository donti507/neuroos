"""Tests for NeuroExperiment: Fix B statistical parity and EIG ranking."""

import numpy as np
import pandas as pd

from neuroos.experiment.design import (
    exact_fly_sign_flip,
    exact_unordered_pair_permutation,
    expected_information_gain,
    tost_equivalence_ci,
)


def test_fixb_fly_sign_flip_minimum_p():
    res = exact_fly_sign_flip(np.array([0.4, 0.5, 0.6, 0.7]))
    assert res["n_animals"] == 4
    assert res["p_one_sided"] == 0.0625
    assert res["min_achievable_p"] == 0.0625


def test_fixb_unordered_pair_permutation_and_tost(references_dir):
    df = pd.read_csv(references_dir / "chessfly" / "new_study" / "results_v3" / "fixB_stats.csv")
    assert float(df.loc[df["test"] == "3 H2", "p"].dropna().iloc[0]) == 0.0625
    perm = exact_unordered_pair_permutation(np.arange(8, dtype=float), np.arange(8, dtype=float))
    assert np.isclose(perm["spearman_rho"], 1.0, atol=1e-12)
    assert perm["p_value"] < 0.001

    tost = tost_equivalence_ci(np.array([-40.0, -5.0, 10.0, 30.0]), margin=15.0)
    assert tost["equivalent"] is False


def test_eig_prefers_informative_experiment():
    def _ll(h: str, e: str, y: np.ndarray) -> float:
        mu = 1.0 if (h == "A" and e == "informative") else (-1.0 if (h == "B" and e == "informative") else 0.0)
        return float(-0.5 * ((y[0] - mu) / 0.25) ** 2)

    def _sample(h: str, e: str, rng: np.random.Generator) -> np.ndarray:
        mu = 1.0 if (h == "A" and e == "informative") else (-1.0 if (h == "B" and e == "informative") else 0.0)
        return np.array([rng.normal(mu, 0.25)])

    ranked = expected_information_gain(["A", "B"], ["uninformative", "informative"], _ll, _sample, n_mc=80)
    assert ranked[0]["experiment"] == "informative"
    assert ranked[0]["eig_nats"] > ranked[1]["eig_nats"]

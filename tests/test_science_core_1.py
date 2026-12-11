"""Tests for evidence-based perturbations, null baselines, TOST + BH verdicts."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom
from scipy.stats import t as student_t

from neuroos.core.circuit import CircuitData
from neuroos.perturb import (
    asymmetric_input_loss,
    cell_type_block_shuffle,
    degree_preserving_shuffle,
    edge_survival_probability,
    load_perturb_params,
    transmitter_sign_flip,
    weight_dependent_dropout,
)
from neuroos.report.verdict import (
    benjamini_hochberg,
    robustness_verdict,
    tost_equivalence_test,
)


def _ring_circuit(n: int = 40, weight: float = 5.0) -> CircuitData:
    ids = [f"n{i}" for i in range(n)]
    types = ["EPG" if i < n // 2 else "PEN" for i in range(n)]
    rows = []
    for i in range(n):
        rows.append({"pre": ids[i], "post": ids[(i + 1) % n], "weight": weight})
        rows.append({"pre": ids[i], "post": ids[(i + 2) % n], "weight": weight})
    return CircuitData(
        edges=pd.DataFrame(rows),
        neurons=pd.DataFrame({"id": ids, "type": types, "instance": ids}),
        name="ring",
    )


def test_weight_dependent_dropout_schlegel_2024() -> None:
    params = load_perturb_params()["weight_dependent_dropout"]
    probs = edge_survival_probability(np.array([1.0, 15.0, 50.0]), preset="cross_individual")
    assert 0.40 <= probs[0] <= 0.60
    assert probs[1] > 0.90
    assert probs[2] >= 0.985

    lr_probs = edge_survival_probability(np.array([1.0]), preset="left_right")
    assert lr_probs[0] > probs[0]

    # Binomial 99.9% interval check on 500 edges of weight=15
    n_edges = 500
    ids = [f"u{i}" for i in range(n_edges + 1)]
    edges = pd.DataFrame({"pre": ids[:-1], "post": ids[1:], "weight": [15.0] * n_edges})
    neurons = pd.DataFrame({"id": ids, "type": ["T"] * (n_edges + 1), "instance": ids})
    c = CircuitData(edges=edges, neurons=neurons, name="w15")

    pert, prov = weight_dependent_dropout(c, seed=123, preset="cross_individual")
    assert prov.status == "EXPERIMENTAL"
    assert "Schlegel et al. (2024)" in (prov.citation or "")
    lo, hi = binom.interval(0.999, n_edges, probs[1])
    assert lo <= pert.n_edges <= hi

    # Technical preset: no structural dropout, +/-30% weight noise
    tech, tech_prov = weight_dependent_dropout(c, seed=123, preset="technical")
    assert tech.n_edges == n_edges
    assert tech_prov.parameters["weight_sigma"] == pytest.approx(params["presets"]["technical"]["weight_sigma"])
    assert not np.allclose(tech.edges["weight"], c.edges["weight"])


def test_transmitter_sign_flip_eckstein_2024() -> None:
    n_per = 400
    ids = [f"n{i}" for i in range(2 * n_per + 1)]
    edges = pd.DataFrame(
        {
            "pre": ids[:-1],
            "post": ids[1:],
            "weight": [5.0] * (2 * n_per),
            "sign": [-1.0] * n_per + [1.0] * n_per,
            "neurotransmitter": ["GLUT"] * n_per + ["ACH"] * n_per,
        }
    )
    neurons = pd.DataFrame({"id": ids, "type": ["T"] * (2 * n_per + 1), "instance": ids})
    c = CircuitData(edges=edges, neurons=neurons, name="nt_test")

    pert, prov = transmitter_sign_flip(c, seed=7)
    assert prov.status == "EXPERIMENTAL"
    assert "Eckstein et al. (2024)" in (prov.citation or "")

    glut_flipped = int((pert.edges.iloc[:n_per]["sign"] != c.edges.iloc[:n_per]["sign"]).sum())
    ach_flipped = int((pert.edges.iloc[n_per:]["sign"] != c.edges.iloc[n_per:]["sign"]).sum())

    lo_g, hi_g = binom.interval(0.999, n_per, 0.08)
    lo_a, hi_a = binom.interval(0.999, n_per, 0.03)
    assert lo_g <= glut_flipped <= hi_g
    assert lo_a <= ach_flipped <= hi_a

    # Flipped GLUT edges become GABA
    flipped_mask = pert.edges.iloc[:n_per]["sign"] != c.edges.iloc[:n_per]["sign"]
    assert (pert.edges.iloc[:n_per].loc[flipped_mask, "neurotransmitter"] == "GABA").all()


def test_asymmetric_input_loss_dorkenwald_2024() -> None:
    c = _ring_circuit(200)
    pert, prov = asymmetric_input_loss(c, seed=11)
    assert prov.status == "EXPERIMENTAL"
    assert "Dorkenwald et al. (2024)" in (prov.citation or "")

    post_cnt = prov.parameters["post_affected_count"]
    pre_cnt = prov.parameters["pre_affected_count"]
    lo_post, hi_post = binom.interval(0.999, 200, 1.0 - 0.447)
    lo_pre, hi_pre = binom.interval(0.999, 200, 1.0 - 0.937)
    assert lo_post <= post_cnt <= hi_post
    assert lo_pre <= pre_cnt <= hi_pre
    assert post_cnt > pre_cnt
    assert pert.n_edges < c.n_edges


def test_null_baselines_exact_invariants_and_shared_seeds() -> None:
    c = _ring_circuit(16)
    ids = c.neurons["id"].tolist()

    # Degree-preserving shuffle preserves exact in-degree and out-degree
    d1, prov_d = degree_preserving_shuffle(c, seed=5)
    d1b, _ = degree_preserving_shuffle(c, seed=5)
    pd.testing.assert_frame_equal(d1.edges, d1b.edges)
    assert prov_d.seed == 5

    orig_out = c.edges["pre"].value_counts().reindex(ids, fill_value=0)
    orig_in = c.edges["post"].value_counts().reindex(ids, fill_value=0)
    shuf_out = d1.edges["pre"].value_counts().reindex(ids, fill_value=0)
    shuf_in = d1.edges["post"].value_counts().reindex(ids, fill_value=0)
    pd.testing.assert_series_equal(orig_out, shuf_out)
    pd.testing.assert_series_equal(orig_in, shuf_in)

    # Cell-type block shuffle preserves exact (pre_type, post_type) block counts & weight sums
    b1, prov_b = cell_type_block_shuffle(c, seed=5)
    b1b, _ = cell_type_block_shuffle(c, seed=5)
    pd.testing.assert_frame_equal(b1.edges, b1b.edges)
    assert prov_b.seed == 5

    tmap = dict(zip(c.neurons["id"], c.neurons["type"]))
    orig_blocks = c.edges.assign(
        pt=c.edges["pre"].map(tmap), qt=c.edges["post"].map(tmap)
    ).groupby(["pt", "qt"])["weight"].sum()
    shuf_blocks = b1.edges.assign(
        pt=b1.edges["pre"].map(tmap), qt=b1.edges["post"].map(tmap)
    ).groupby(["pt", "qt"])["weight"].sum()
    pd.testing.assert_series_equal(orig_blocks, shuf_blocks)


def test_tost_bh_and_verdict_independent_calculation() -> None:
    # Benjamini-Hochberg exact hand calculation:
    # p = [0.005, 0.02, 0.04, 0.20], m = 4
    # raw_q = [0.005*4/1=0.02, 0.02*4/2=0.04, 0.04*4/3=0.053333..., 0.20*4/4=0.20]
    q = benjamini_hochberg([0.04, 0.005, 0.20, 0.02])
    assert q == pytest.approx([0.04 * 4.0 / 3.0, 0.02, 0.20, 0.04], abs=1e-12)

    # TOST independent check
    sample = [0.01, -0.02, 0.00, 0.01, -0.01, 0.02, 0.00, -0.01]
    res = tost_equivalence_test(sample, margin=0.30, alpha=0.05)
    arr = np.array(sample)
    se = float(arr.std(ddof=1)) / math.sqrt(len(arr))
    exp_p1 = float(student_t.sf((arr.mean() + 0.30) / se, len(arr) - 1))
    exp_p2 = float(student_t.cdf((arr.mean() - 0.30) / se, len(arr) - 1))
    assert res["p_tost"] == pytest.approx(max(exp_p1, exp_p2), abs=1e-12)
    assert res["effect_size_d"] == pytest.approx(float(arr.mean() / arr.std(ddof=1)), abs=1e-12)

    # All 3 verdict labels: ROBUST, FRAGILE, INCONCLUSIVE
    v_robust = robustness_verdict(
        {"metric_a": sample},
        null_scores={"metric_a": [0.8, 0.9, 1.0]},
        preset="technical",
    )
    assert v_robust["verdict"] == "ROBUST"
    assert v_robust["status"] == "EXPERIMENTAL"
    assert v_robust["outputs"]["metric_a"]["null_mean"] == pytest.approx(0.9)

    v_fragile = robustness_verdict(
        {"metric_a": [0.75, 0.80, 0.85, 0.78, 0.82]},
        margin=0.30,
    )
    assert v_fragile["verdict"] == "FRAGILE"
    assert v_fragile["status"] == "EXPERIMENTAL"

    v_inconc = robustness_verdict(
        {"metric_a": [-0.5, 0.6, -0.4, 0.5]},
        margin=0.30,
    )
    assert v_inconc["verdict"] == "INCONCLUSIVE"
    assert v_inconc["status"] == "EXPERIMENTAL"

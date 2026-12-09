"""Tests for neuroos.perturb connectome-error models and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom

from neuroos.cli import main as cli_main
from neuroos.core.circuit import CircuitData, load_circuit
from neuroos.perturb import (
    cross_fly_swap,
    edge_dropout,
    false_edges,
    missing_neurons,
    synapse_threshold,
    version_swap,
    weight_noise,
)


def _make_dense_circuit(n: int = 30) -> CircuitData:
    ids = [f"n{i}" for i in range(n)]
    types = ["EPG" if i < n // 2 else "PEN" for i in range(n)]
    instances = [f"{t}_{i}" for i, t in enumerate(types)]
    rows = []
    for i in range(n):
        for j in range(n):
            if i != j:
                rows.append({"pre": ids[i], "post": ids[j], "weight": float((i + j) % 7 + 1)})
    edges = pd.DataFrame(rows)
    neurons = pd.DataFrame({"id": ids, "type": types, "instance": instances})
    return CircuitData(edges=edges, neurons=neurons, name="dense")


def test_edge_dropout_binomial_interval_and_seed_reproducibility() -> None:
    circuit = _make_dense_circuit(30)  # 870 directed edges
    p = 0.2
    dropped_1, prov_1 = edge_dropout(circuit, p=p, seed=42)
    dropped_1b, _ = edge_dropout(circuit, p=p, seed=42)
    dropped_2, _ = edge_dropout(circuit, p=p, seed=99)

    assert prov_1.name == "edge_dropout"
    assert prov_1.status == "EXPERIMENTAL"
    assert prov_1.seed == 42
    assert prov_1.parameters["p"] == p

    n_total = circuit.n_edges
    n_dropped = n_total - dropped_1.n_edges
    lo, hi = binom.interval(0.999, n_total, p)
    assert lo <= n_dropped <= hi

    pd.testing.assert_frame_equal(dropped_1.edges, dropped_1b.edges)
    assert not dropped_1.edges.equals(dropped_2.edges)


def test_synapse_threshold_exact_and_monotonic() -> None:
    edges = pd.DataFrame(
        {
            "pre": ["a", "a", "b", "c"],
            "post": ["b", "c", "c", "a"],
            "weight": [1.0, 3.0, 4.0, 5.0],
        }
    )
    neurons = pd.DataFrame({"id": ["a", "b", "c"], "type": ["T", "T", "T"], "instance": ["1", "2", "3"]})
    circuit = CircuitData(edges=edges, neurons=neurons, name="thresh_fixture")

    c3, prov3 = synapse_threshold(circuit, k=3)
    c5, prov5 = synapse_threshold(circuit, k=5)

    assert prov3.status == "EXPERIMENTAL"
    assert prov3.parameters["k"] == 3.0
    assert c3.n_edges == 3
    assert (c3.edges["weight"] >= 3.0).all()

    assert c5.n_edges == 1
    assert c5.edges.loc[0, "weight"] == 5.0
    assert c5.n_edges <= c3.n_edges <= circuit.n_edges
    assert prov5.parameters["edges_after"] <= prov3.parameters["edges_after"]


def test_false_edges_binomial_and_reproducibility() -> None:
    # Sparse 25-node ring: 25 edges out of 25*24 = 600 non-self pairs -> 575 absent pairs
    ids = [f"n{i}" for i in range(25)]
    edges = pd.DataFrame(
        {"pre": ids, "post": ids[1:] + ids[:1], "weight": [2.0] * 25}
    )
    neurons = pd.DataFrame({"id": ids, "type": ["T"] * 25, "instance": ids})
    circuit = CircuitData(edges=edges, neurons=neurons, name="ring")

    p = 0.1
    fe1, prov = false_edges(circuit, p=p, seed=7, weight=1.5)
    fe1b, _ = false_edges(circuit, p=p, seed=7, weight=1.5)
    fe2, _ = false_edges(circuit, p=p, seed=8, weight=1.5)

    assert prov.name == "false_edges"
    assert prov.status == "EXPERIMENTAL"
    n_added = fe1.n_edges - circuit.n_edges
    lo, hi = binom.interval(0.999, 575, p)
    assert lo <= n_added <= hi

    # No duplicate or self-loop edges added
    pairs = list(zip(fe1.edges["pre"], fe1.edges["post"]))
    assert len(pairs) == len(set(pairs))
    assert all(u != v for u, v in pairs)

    pd.testing.assert_frame_equal(fe1.edges, fe1b.edges)
    assert not fe1.edges.equals(fe2.edges)


def test_weight_noise_and_missing_neurons() -> None:
    circuit = _make_dense_circuit(20)

    wn0, _ = weight_noise(circuit, sigma=0.0, seed=1)
    np.testing.assert_allclose(wn0.edges["weight"], circuit.edges["weight"])

    wn1, prov_wn = weight_noise(circuit, sigma=0.25, seed=10)
    wn1b, _ = weight_noise(circuit, sigma=0.25, seed=10)
    wn2, _ = weight_noise(circuit, sigma=0.25, seed=11)
    assert prov_wn.status == "EXPERIMENTAL"
    assert (wn1.edges["weight"] > 0.0).all()
    pd.testing.assert_frame_equal(wn1.edges, wn1b.edges)
    assert not wn1.edges.equals(wn2.edges)

    mn1, prov_mn = missing_neurons(circuit, frac=0.4, seed=3, types=["EPG"])
    mn1b, _ = missing_neurons(circuit, frac=0.4, seed=3, types=["EPG"])
    mn2, _ = missing_neurons(circuit, frac=0.4, seed=4, types=["EPG"])
    assert prov_mn.status == "EXPERIMENTAL"
    assert prov_mn.parameters["neurons_dropped"] == 4  # 0.4 * 10 EPG neurons
    assert mn1.n_neurons == 16
    kept_ids = set(mn1.neurons["id"])
    assert set(mn1.edges["pre"]).issubset(kept_ids)
    assert set(mn1.edges["post"]).issubset(kept_ids)
    pd.testing.assert_frame_equal(mn1.neurons, mn1b.neurons)
    assert not mn1.neurons.equals(mn2.neurons)


def test_version_swap_and_cross_fly_swap() -> None:
    edges_a = pd.DataFrame({"pre": ["a1", "a2"], "post": ["a2", "a3"], "weight": [2.0, 3.0]})
    neurons_a = pd.DataFrame(
        {"id": ["a1", "a2", "a3"], "type": ["T1", "T2", "T3"], "instance": ["T1_R", "T2_R", "T3_R"]}
    )
    ca = CircuitData(edges=edges_a, neurons=neurons_a, name="fly_a")

    edges_b = pd.DataFrame({"pre": ["b1"], "post": ["b2"], "weight": [9.0]})
    neurons_b = pd.DataFrame(
        {"id": ["b1", "b2"], "type": ["T1", "T2"], "instance": ["T1_R", "T2_R"]}
    )
    cb = CircuitData(edges=edges_b, neurons=neurons_b, name="fly_b")

    swapped, prov_cf = cross_fly_swap(ca, cb)
    assert prov_cf.name == "cross_fly_swap"
    assert prov_cf.status == "EXPERIMENTAL"
    assert prov_cf.parameters["matched_count"] == 2
    assert prov_cf.parameters["unmatched_a_count"] == 1
    w_mat = swapped.adjacency_for(["a1", "a2", "a3"])
    assert w_mat[0, 1] == 9.0
    assert w_mat[1, 2] == 3.0

    vs, prov_vs = version_swap(ca, cb, mapping={"a1": "b1", "a2": "b2"})
    assert prov_vs.name == "version_swap"
    assert vs.adjacency_for(["a1", "a2", "a3"])[0, 1] == 9.0


def test_cli_perturb_and_validation_errors(tmp_path: Path) -> None:
    cdir = tmp_path / "circuit"
    odir = tmp_path / "perturbed"
    cdir.mkdir()
    circuit = _make_dense_circuit(15)
    circuit.edges.to_csv(cdir / "edges.csv", index=False)
    circuit.neurons.to_csv(cdir / "neurons.csv", index=False)

    rc = cli_main(
        [
            "perturb",
            "--circuit",
            str(cdir),
            "--model",
            "edge_dropout",
            "--p",
            "0.05",
            "--seed",
            "1",
            "--out",
            str(odir),
        ]
    )
    assert rc == 0
    rep = json.loads((odir / "report.json").read_text(encoding="utf-8"))
    html_text = (odir / "report.html").read_text(encoding="utf-8")
    assert rep["status"] == "EXPERIMENTAL"
    assert rep["perturbation"]["name"] == "edge_dropout"
    assert rep["perturbation"]["seed"] == 1
    assert rep["perturbation"]["parameters"]["p"] == 0.05
    assert "EXPERIMENTAL" in html_text
    assert "edge_dropout" in html_text

    # Re-loading written circuit works cleanly
    reloaded = load_circuit(odir / "edges.csv", odir / "neurons.csv")
    assert reloaded.n_neurons == 15

    with pytest.raises(ValueError):
        edge_dropout(circuit, p=1.5, seed=1)
    with pytest.raises(ValueError):
        synapse_threshold(circuit, k=-1.0)
    with pytest.raises(ValueError):
        weight_noise(circuit, sigma=-0.1, seed=1)
    with pytest.raises(ValueError):
        missing_neurons(circuit, frac=2.0, seed=1)

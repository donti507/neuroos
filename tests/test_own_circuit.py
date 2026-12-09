"""Tests for generic lab circuit loading, matching, comparison, and fetch-circuit."""

from __future__ import annotations

import json
import math
import os
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

from neuroos.cli import main as cli_main
from neuroos.core.circuit import load_circuit, match_neurons
from neuroos.report.compare import compare_circuits, compute_wiring_difference


def test_load_circuit_csv_and_parquet_validation(tmp_path: Path) -> None:
    edges = pd.DataFrame(
        {
            "pre": ["n1", "n2"],
            "post": ["n2", "n3"],
            "weight": [3.0, 4.0],
            "sign": [1, -1],
            "neurotransmitter": ["ACH", "GABA"],
        }
    )
    neurons = pd.DataFrame(
        {
            "id": ["n1", "n2", "n3"],
            "type": ["TypeA", "TypeB", "TypeB"],
            "instance": ["TypeA_R", "TypeB_L", "TypeB_R"],
        }
    )

    e_csv = tmp_path / "edges.csv"
    n_csv = tmp_path / "neurons.csv"
    edges.to_csv(e_csv, index=False)
    neurons.to_csv(n_csv, index=False)
    c_csv = load_circuit(e_csv, n_csv, name="csv_circuit")
    assert c_csv.n_neurons == 3
    assert c_csv.n_edges == 2
    assert list(c_csv.edges["sign"]) == [1.0, -1.0]

    e_pq = tmp_path / "edges.parquet"
    n_pq = tmp_path / "neurons.parquet"
    edges.to_parquet(e_pq, index=False)
    neurons.to_parquet(n_pq, index=False)
    c_pq = load_circuit(e_pq, n_pq, name="pq_circuit")
    assert c_pq.n_neurons == 3
    assert c_pq.n_edges == 2

    with pytest.raises(FileNotFoundError):
        load_circuit(tmp_path / "missing.csv")

    bad_cols = tmp_path / "bad_cols.csv"
    pd.DataFrame({"pre": ["a"], "post": ["b"]}).to_csv(bad_cols, index=False)
    with pytest.raises(KeyError):
        load_circuit(bad_cols)

    bad_sign = tmp_path / "bad_sign.csv"
    pd.DataFrame({"pre": ["a"], "post": ["b"], "weight": [1.0], "sign": [2]}).to_csv(bad_sign, index=False)
    with pytest.raises(ValueError):
        load_circuit(bad_sign)

    dup_neurons = tmp_path / "dup_neurons.csv"
    pd.DataFrame({"id": ["n1", "n1"], "type": ["A", "A"]}).to_csv(dup_neurons, index=False)
    with pytest.raises(ValueError):
        load_circuit(e_csv, dup_neurons)


def test_neuron_matching_modes_and_unmatched_reporting(tmp_path: Path) -> None:
    e_a = tmp_path / "a_edges.csv"
    n_a = tmp_path / "a_neurons.csv"
    e_b = tmp_path / "b_edges.csv"
    n_b = tmp_path / "b_neurons.csv"

    pd.DataFrame({"pre": ["a1", "a2", "a_only"], "post": ["a2", "a3", "a1"], "weight": [1.0, 2.0, 1.0]}).to_csv(
        e_a, index=False
    )
    pd.DataFrame(
        {
            "id": ["a1", "a2", "a3", "a_only"],
            "type": ["T1", "T2", "T2", "T3"],
            "instance": ["T1_R", "T2_L", "T2_L", "T3_R"],
        }
    ).to_csv(n_a, index=False)

    pd.DataFrame({"pre": ["b1", "b2", "b_only"], "post": ["b2", "b3", "b1"], "weight": [1.5, 2.5, 1.0]}).to_csv(
        e_b, index=False
    )
    pd.DataFrame(
        {
            "id": ["b1", "b2", "b3", "b_only"],
            "type": ["T1", "T2", "T2", "T4"],
            "instance": ["T1_R", "T2_L", "T2_L", "T4_R"],
        }
    ).to_csv(n_b, index=False)

    ca = load_circuit(e_a, n_a, name="A")
    cb = load_circuit(e_b, n_b, name="B")

    # type+instance: T1/T1_R is unique -> matched; T2/T2_L is ambiguous (2 in each) -> left unmatched
    ti_match = match_neurons(ca, cb, by="type_instance")
    assert ti_match.method == "type_instance"
    assert ti_match.pairs == [("a1", "b1")]
    assert ti_match.unmatched_a == ["a2", "a3", "a_only"]
    assert ti_match.unmatched_b == ["b2", "b3", "b_only"]

    # Explicit map.csv
    map_csv = tmp_path / "map.csv"
    pd.DataFrame({"a_id": ["a1", "a2", "a3"], "b_id": ["b1", "b2", "b3"]}).to_csv(map_csv, index=False)
    m_match = match_neurons(ca, cb, map_path=map_csv)
    assert m_match.method == "map"
    assert m_match.pairs == [("a1", "b1"), ("a2", "b2"), ("a3", "b3")]
    assert m_match.unmatched_a == ["a_only"]
    assert m_match.unmatched_b == ["b_only"]


def test_synthetic_demo_closed_form_metrics(tmp_path: Path) -> None:
    """Verify every comparison metric against a hand-computed closed form."""
    e_a = tmp_path / "edges_a.csv"
    n_a = tmp_path / "neurons_a.csv"
    e_b = tmp_path / "edges_b.csv"
    n_b = tmp_path / "neurons_b.csv"

    # Matched nodes: n1, n2, n3; unmatched: uA (in A), uB (in B)
    # W_a (3x3) = [[0, 3, 0], [0, 0, 4], [0, 0, 0]]
    # W_b (3x3) = [[0, 3, 0], [0, 0, 0], [5, 0, 0]]
    pd.DataFrame(
        {"pre": ["n1", "n2", "uA"], "post": ["n2", "n3", "n1"], "weight": [3.0, 4.0, 2.0]}
    ).to_csv(e_a, index=False)
    pd.DataFrame(
        {"id": ["n1", "n2", "n3", "uA"], "type": ["TypeA", "TypeB", "TypeB", "TypeC"]}
    ).to_csv(n_a, index=False)

    pd.DataFrame(
        {"pre": ["n1", "n3", "uB"], "post": ["n2", "n1", "n2"], "weight": [3.0, 5.0, 1.0]}
    ).to_csv(e_b, index=False)
    pd.DataFrame(
        {"id": ["n1", "n2", "n3", "uB"], "type": ["TypeA", "TypeB", "TypeB", "TypeD"]}
    ).to_csv(n_b, index=False)

    ca = load_circuit(e_a, n_a, name="synth_a")
    cb = load_circuit(e_b, n_b, name="synth_b")
    rep = compute_wiring_difference(ca, cb, status="SYNTHETIC_DEMO")
    assert rep["status"] == "SYNTHETIC_DEMO"

    wd = rep["wiring_difference"]
    assert wd["matched_count"] == 3
    assert wd["unmatched_a_count"] == 1
    assert wd["unmatched_b_count"] == 1
    assert wd["unmatched_a"] == ["uA"]
    assert wd["unmatched_b"] == ["uB"]

    # Closed-form Jaccard: |{(0,1)}| / |{(0,1), (1,2), (2,0)}| = 1/3
    assert wd["edge_jaccard"] == pytest.approx(1.0 / 3.0, abs=1e-12)

    # Closed-form normalized Frobenius: ||W_a - W_b||_F / max(||W_a||_F, ||W_b||_F)
    # = sqrt(4^2 + 5^2) / max(sqrt(3^2 + 4^2), sqrt(3^2 + 5^2)) = sqrt(41) / sqrt(34)
    expected_frob = math.sqrt(41.0) / math.sqrt(34.0)
    assert wd["normalized_frobenius_diff"] == pytest.approx(expected_frob, abs=1e-12)

    # Closed-form Pearson r over 9 entries:
    # sum_a = 7, mean_a = 7/9; sum_b = 8, mean_b = 8/9
    # sum(a*b) = 3*3 = 9
    # sum(a^2) = 25, sum(b^2) = 34
    cov_num = 9.0 - (7.0 * 8.0) / 9.0
    var_a = 25.0 - (7.0 * 7.0) / 9.0
    var_b = 34.0 - (8.0 * 8.0) / 9.0
    expected_r = cov_num / math.sqrt(var_a * var_b)
    assert wd["weight_correlation"] == pytest.approx(expected_r, abs=1e-12)

    by_type = {r["type"]: r for r in wd["per_type_changes"]}
    assert by_type["TypeA"] == {
        "type": "TypeA",
        "matched_neurons": 1,
        "out_weight_a": 3.0,
        "out_weight_b": 3.0,
        "in_weight_a": 0.0,
        "in_weight_b": 5.0,
        "abs_out_diff_sum": 0.0,
    }
    assert by_type["TypeB"] == {
        "type": "TypeB",
        "matched_neurons": 2,
        "out_weight_a": 4.0,
        "out_weight_b": 5.0,
        "in_weight_a": 7.0,
        "in_weight_b": 3.0,
        "abs_out_diff_sum": 9.0,
    }


def test_cli_compare_writes_experimental_reports(tmp_path: Path) -> None:
    dir_a = tmp_path / "conn_a"
    dir_b = tmp_path / "conn_b"
    out_dir = tmp_path / "out"
    dir_a.mkdir()
    dir_b.mkdir()

    pd.DataFrame({"pre": ["n1"], "post": ["n2"], "weight": [2.0]}).to_csv(dir_a / "edges.csv", index=False)
    pd.DataFrame({"pre": ["n1"], "post": ["n2"], "weight": [4.0]}).to_csv(dir_b / "edges.csv", index=False)

    rc = cli_main(
        ["compare", "--a", str(dir_a / "edges.csv"), "--b", str(dir_b / "edges.csv"), "--out", str(out_dir)]
    )
    assert rc == 0
    rep = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    html_text = (out_dir / "report.html").read_text(encoding="utf-8")
    assert rep["status"] == "EXPERIMENTAL"
    assert "no validated noise floor" in rep["status_reason"].lower()
    assert "EXPERIMENTAL" in html_text
    assert "No validated noise floor" in html_text


def test_cli_fetch_circuit_neuprint_mocked_and_flywire_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Missing NEUPRINT_APPLICATION_CREDENTIALS raises PermissionError
    monkeypatch.delenv("NEUPRINT_APPLICATION_CREDENTIALS", raising=False)
    with pytest.raises(PermissionError):
        cli_main(
            [
                "fetch-circuit",
                "--source",
                "neuprint",
                "--dataset",
                "male-cns:v1.0",
                "--types",
                "MBON.*",
                "--out",
                str(tmp_path / "np_fail"),
            ]
        )

    # 2. Mock neuprint module (no network) and verify token is never written to disk
    fake_token = "SECRET_TEST_TOKEN_DO_NOT_LOG"
    monkeypatch.setenv("NEUPRINT_APPLICATION_CREDENTIALS", fake_token)

    fake_neuprint = types.ModuleType("neuprint")

    class FakeClient:
        def __init__(self, server: str, dataset: str, token: str) -> None:
            self.server = server
            self.dataset = dataset
            self.token = token

    class FakeNeuronCriteria:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    def fake_fetch_adjacencies(src, dst, client=None):
        ndf = pd.DataFrame(
            {
                "bodyId": [101, 102],
                "type": ["MBON01", "MBON02"],
                "instance": ["MBON01_R", "MBON02_L"],
            }
        )
        cdf = pd.DataFrame(
            {
                "bodyId_pre": [101, 101],
                "bodyId_post": [102, 102],
                "roi": ["MB(R)", "SLP(R)"],
                "weight": [3, 2],
            }
        )
        return ndf, cdf

    fake_neuprint.Client = FakeClient
    fake_neuprint.NeuronCriteria = FakeNeuronCriteria
    fake_neuprint.fetch_adjacencies = fake_fetch_adjacencies
    monkeypatch.setitem(sys.modules, "neuprint", fake_neuprint)

    np_out = tmp_path / "np_out"
    rc = cli_main(
        [
            "fetch-circuit",
            "--source",
            "neuprint",
            "--dataset",
            "male-cns:v1.0",
            "--types",
            "MBON.*",
            "--out",
            str(np_out),
        ]
    )
    assert rc == 0
    edges_df = pd.read_csv(np_out / "edges.csv")
    neurons_df = pd.read_csv(np_out / "neurons.csv")
    assert len(edges_df) == 1
    assert float(edges_df.loc[0, "weight"]) == 5.0
    assert len(neurons_df) == 2
    for f in np_out.iterdir():
        assert fake_token not in f.read_text(encoding="utf-8")

    # 3. FlyWire local feather file
    fw_feather = tmp_path / "flywire_v783.feather"
    pd.DataFrame(
        {
            "pre_pt_root_id": [720575940610000001, 720575940610000002],
            "post_pt_root_id": [720575940610000002, 720575940610000003],
            "syn_count": [12, 7],
            "nt_type": ["ACH", "GABA"],
            "pre_type": ["MBON01", "MBON02"],
            "post_type": ["MBON02", "KC"],
        }
    ).to_feather(fw_feather)

    fw_out = tmp_path / "fw_out"
    rc_fw = cli_main(
        [
            "fetch-circuit",
            "--source",
            "flywire-file",
            "--file",
            str(fw_feather),
            "--types",
            "MBON.*",
            "--out",
            str(fw_out),
        ]
    )
    assert rc_fw == 0
    fw_edges = pd.read_csv(fw_out / "edges.csv")
    assert len(fw_edges) == 1
    assert float(fw_edges.loc[0, "weight"]) == 12.0
    assert fw_edges.loc[0, "neurotransmitter"] == "ACH"

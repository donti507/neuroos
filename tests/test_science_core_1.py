"""Tests for evidence-based perturbations, null baselines, TOST/MET + BH verdicts, and calibration."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom
from scipy.stats import t as student_t

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.core.circuit import CircuitData
from neuroos.perturb import (
    asymmetric_input_loss,
    calibration_check_cross_individual,
    cell_type_block_shuffle,
    degree_preserving_shuffle,
    edge_survival_probability,
    empirical_survival_curve,
    load_perturb_params,
    transmitter_sign_flip,
    weight_dependent_dropout,
)
from neuroos.report.verdict import (
    benjamini_hochberg,
    estimate_technical_margin,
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


def test_weight_dependent_dropout_schlegel_2024_and_honesty() -> None:
    params = load_perturb_params()["weight_dependent_dropout"]
    assert "hand-set to match 3 anchor points" in params["fit_method"]
    assert "not a statistical fit" in params["fit_method"]
    assert "tost_margin" not in params["presets"]["technical"]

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
    assert "not a statistical fit" in prov.parameters["fit_method"]
    lo, hi = binom.interval(0.999, n_edges, probs[1])
    assert lo <= pert.n_edges <= hi

    # Technical preset: no structural dropout, +/-30% weight noise
    tech, tech_prov = weight_dependent_dropout(c, seed=123, preset="technical")
    assert tech.n_edges == n_edges
    assert tech_prov.parameters["weight_sigma"] == pytest.approx(params["presets"]["technical"]["weight_sigma"])
    assert not np.allclose(tech.edges["weight"], c.edges["weight"])


def test_transmitter_sign_flip_eckstein_2024_and_ser_uncertainty() -> None:
    tx_params = load_perturb_params()["transmitter_sign_flip"]
    assert tx_params["assumption"] is True
    assert tx_params["nt_flip_probs"]["SER"] == pytest.approx(0.65)
    assert tx_params["high_uncertainty_types"]["SER"]["high_uncertainty"] is True

    n_per = 400
    ids = [f"n{i}" for i in range(3 * n_per + 1)]
    edges = pd.DataFrame(
        {
            "pre": ids[:-1],
            "post": ids[1:],
            "weight": [5.0] * (3 * n_per),
            "sign": [-1.0] * n_per + [1.0] * n_per + [1.0] * n_per,
            "neurotransmitter": ["GLUT"] * n_per + ["ACH"] * n_per + ["SER"] * n_per,
        }
    )
    neurons = pd.DataFrame({"id": ids, "type": ["T"] * (3 * n_per + 1), "instance": ids})
    c = CircuitData(edges=edges, neurons=neurons, name="nt_test")

    pert, prov = transmitter_sign_flip(c, seed=7)
    assert prov.status == "EXPERIMENTAL"
    assert "Eckstein et al. (2024)" in (prov.citation or "")
    assert prov.parameters["assumption"] is True
    assert prov.parameters["high_uncertainty_types"]["SER"]["high_uncertainty"] is True

    relabelled = pert.edges["neurotransmitter"] != c.edges["neurotransmitter"]
    glut_flipped, ach_flipped, ser_flipped = relabelled.to_numpy().reshape(3, n_per).sum(axis=1)

    lo_g, hi_g = binom.interval(0.999, n_per, 0.08)
    lo_a, hi_a = binom.interval(0.999, n_per, 0.03)
    lo_s, hi_s = binom.interval(0.999, n_per, 0.65)
    assert lo_g <= glut_flipped <= hi_g
    assert lo_a <= ach_flipped <= hi_a
    assert lo_s <= ser_flipped <= hi_s

    flipped_mask = pert.edges.iloc[:n_per]["sign"] != c.edges.iloc[:n_per]["sign"]
    assert (pert.edges.iloc[:n_per].loc[flipped_mask, "neurotransmitter"] == "ACH").all()


@pytest.mark.parametrize("old,new,sign,expected", [
    ("acetylcholine", "GABA", 1, -1), ("GABA", "GLUT", -1, -1),
    ("Glutamate", "GABA", -1, -1), ("gaba", "ACH", -1, 1),
])
def test_one_transmitter_draw_per_neuron(monkeypatch, old, new, sign, expected):
    from neuroos.perturb import normalize_nt

    params = load_perturb_params()
    table = params["transmitter_sign_flip"]
    table["default_flip_prob"] = 0
    table["nt_flip_probs"][normalize_nt(old)] = 1
    table["confusion_targets"][normalize_nt(old)] = {new: 1.0}
    monkeypatch.setattr("neuroos.perturb.load_perturb_params", lambda: params)
    edges = pd.DataFrame({"pre": ["a","b","a"], "post": ["b","a","c"], "weight": [2,3,4],
                          "sign": [sign,1,sign], "neurotransmitter": [old,"unknown",old]})
    result, prov = transmitter_sign_flip(CircuitData(edges, pd.DataFrame({"id": list("abc")})), 7)
    assert result.edges.sign.tolist() == [expected,1,expected]
    assert result.edges.neurotransmitter.tolist() == [new,"UNKNOWN",new]
    assert prov.parameters["n_neurons_default"] == 1
    assert prov.parameters["n_neurons_relabelled"] == 1
    assert prov.parameters["n_sign_changed"] == int(sign != expected)
    assert prov.parameters["n_edges_affected"] == 2 * int(sign != expected)


def test_nt_names_and_correlated_outputs():
    from neuroos.perturb import normalize_nt

    names = ["Acetylcholine", "GLUTAMATE", " gaba ", "Dopamine", "serotonin", "Octopamine"]
    assert list(map(normalize_nt, names)) == ["ACH", "GLUT", "GABA", "DA", "SER", "OCT"]
    edges = pd.DataFrame({"pre": ["a"]*100, "post": list(range(100)), "weight": 1,
                          "sign": 1, "neurotransmitter": "acetylcholine"})
    result, _ = transmitter_sign_flip(CircuitData(edges, pd.DataFrame({"id": ["a"]})), 7)
    assert result.edges.sign.nunique() == result.edges.neurotransmitter.nunique() == 1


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


def test_tost_met_bh_and_margin_units() -> None:
    # Missing margin and technical_diffs must raise ValueError (never reuse 0.30)
    with pytest.raises(ValueError, match="Output-unit margin is required"):
        tost_equivalence_test([0.01, -0.01, 0.02])

    # Benjamini-Hochberg exact hand calculation
    q = benjamini_hochberg([0.04, 0.005, 0.20, 0.02])
    assert q == pytest.approx([0.04 * 4.0 / 3.0, 0.02, 0.20, 0.04], abs=1e-12)

    # TOST + MET independent check
    sample = [0.01, -0.02, 0.00, 0.01, -0.01, 0.02, 0.00, -0.01]
    res = tost_equivalence_test(sample, margin=0.30, alpha=0.05)
    arr = np.array(sample)
    se = float(arr.std(ddof=1)) / math.sqrt(len(arr))
    exp_p1 = float(student_t.sf((arr.mean() + 0.30) / se, len(arr) - 1))
    exp_p2 = float(student_t.cdf((arr.mean() - 0.30) / se, len(arr) - 1))
    exp_p_met = min(
        1.0,
        2.0
        * min(
            float(student_t.sf((arr.mean() - 0.30) / se, len(arr) - 1)),
            float(student_t.cdf((arr.mean() + 0.30) / se, len(arr) - 1)),
        ),
    )
    assert res["margin_source"] == "user"
    assert res["p_tost"] == pytest.approx(max(exp_p1, exp_p2), abs=1e-12)
    assert res["p_minimal_effect"] == pytest.approx(exp_p_met, abs=1e-12)
    assert res["effect_size_d"] == pytest.approx(float(arr.mean() / arr.std(ddof=1)), abs=1e-12)

    # Empirical margin from technical runs (95th percentile of |output change|)
    tech_runs = [0.05, -0.10, 0.15, -0.20, 0.25, -0.30, 0.40, -0.05, 0.12, -0.18]
    est_m = estimate_technical_margin(tech_runs)
    assert est_m == pytest.approx(float(np.percentile(np.abs(tech_runs), 95)), abs=1e-12)
    v_robust = robustness_verdict(
        {"metric_a": sample},
        null_scores={"metric_a": [0.8, 0.9, 1.0]},
        technical_outputs={"metric_a": tech_runs},
    )
    assert v_robust["verdict"] == "ROBUST"
    assert v_robust["status"] == "EXPERIMENTAL"
    assert v_robust["margin_sources"] == ["technical_p95"]
    assert v_robust["outputs"]["metric_a"]["margin_source"] == "technical_p95"
    assert v_robust["outputs"]["metric_a"]["technical_n"] == len(tech_runs)
    assert v_robust["outputs"]["metric_a"]["null_mean"] == pytest.approx(0.9)

    # FRAGILE: minimal-effect test rejects |mu| <= margin (p_minimal_effect <= alpha)
    v_fragile = robustness_verdict(
        {"metric_a": [0.75, 0.80, 0.85, 0.78, 0.82]},
        margin=0.30,
    )
    assert v_fragile["verdict"] == "FRAGILE"
    assert v_fragile["outputs"]["metric_a"]["q_minimal_effect"] <= 0.05

    # INCONCLUSIVE case 1: significant != 0 (p_diff < 0.001) yet within margin (mean=0.28 < 0.30, CI crosses 0.30)
    sig_within = [0.23, 0.28, 0.33, 0.26, 0.30, 0.28]
    v_sig_within = robustness_verdict({"metric_a": sig_within}, margin=0.30)
    assert v_sig_within["outputs"]["metric_a"]["p_diff"] < 0.001
    assert v_sig_within["outputs"]["metric_a"]["q_minimal_effect"] > 0.05
    assert v_sig_within["verdict"] == "INCONCLUSIVE"

    # INCONCLUSIVE case 2: |mean_diff| > margin (0.45 > 0.30) but wide CI -> p_minimal_effect > 0.05
    wide_ci = [-0.5, 1.4, -0.4, 1.3]
    v_wide = robustness_verdict({"metric_a": wide_ci}, margin=0.30)
    assert abs(v_wide["outputs"]["metric_a"]["mean_diff"]) > 0.30
    assert v_wide["outputs"]["metric_a"]["q_minimal_effect"] > 0.05
    assert v_wide["verdict"] == "INCONCLUSIVE"


def _graph_to_circuit(graph, name: str) -> CircuitData:
    coo = graph.adjacency.tocoo()
    ids = graph.neurons["bodyId"].astype(str).tolist()
    edges = pd.DataFrame(
        {
            "pre": [ids[i] for i in coo.row],
            "post": [ids[j] for j in coo.col],
            "weight": coo.data.astype(float),
        }
    )
    inst_col = "side" if "side" in graph.neurons.columns else "type"
    neurons = pd.DataFrame(
        {
            "id": ids,
            "type": graph.neurons["type"].astype(str).tolist(),
            "instance": graph.neurons[inst_col].astype(str).tolist(),
        }
    )
    return CircuitData(edges=edges, neurons=neurons, name=name)


def test_calibration_check_cross_individual_real_mcns() -> None:
    ref_dir = Path(__file__).resolve().parents[1] / "references"
    if not (ref_dir / "chessfly").exists():
        pytest.skip("references/chessfly not present")

    graph = ChessFlyZipAdapter(ref_dir).load_graph("mcns")
    mcns_circuit = _graph_to_circuit(graph, "mcns")
    cal = calibration_check_cross_individual(mcns_circuit, seed=0)

    assert cal["status"] == "EXPERIMENTAL"
    assert cal["published_fraction"] == pytest.approx(0.53)
    assert 0.0 < cal["surviving_fraction"] < 1.0
    assert cal["edges_before"] == mcns_circuit.n_edges
    assert cal["edges_after"] <= cal["edges_before"]
    assert cal["min_weight"] >= 1.0
    assert cal["median_weight"] >= cal["min_weight"]
    assert isinstance(cal["thresholded"], bool)
    assert "weak edges" in cal["note"]
    print(
        f"\nMCNS cross_individual calibration: surviving={cal['surviving_fraction']:.4f} "
        f"({cal['edges_after']}/{cal['edges_before']}) vs published={cal['published_fraction']:.2f} "
        f"[min_weight={cal['min_weight']}, median_weight={cal['median_weight']}, thresholded={cal['thresholded']}]"
    )


def test_empirical_survival_curve_mcns_vs_fafb_and_dropout() -> None:
    ref_dir = Path(__file__).resolve().parents[1] / "references"
    if not (ref_dir / "chessfly").exists():
        pytest.skip("references/chessfly not present")

    adapter = ChessFlyZipAdapter(ref_dir)
    g_mcns = adapter.load_graph("mcns")
    g_fafb = adapter.load_graph("fafb")
    mapped_idx = adapter.load_target_in_source_order("mcns", "fafb")

    mcns_circuit = _graph_to_circuit(g_mcns, "mcns")
    fafb_circuit = _graph_to_circuit(g_fafb, "fafb")
    mcns_ids = g_mcns.neurons["bodyId"].astype(str).tolist()
    fafb_ids = g_fafb.neurons["bodyId"].astype(str).tolist()
    mapping = {mcns_ids[i]: fafb_ids[int(j)] for i, j in enumerate(mapped_idx)}

    curve = empirical_survival_curve(mcns_circuit, fafb_circuit, mapping=mapping)
    assert curve["status"] == "EXPERIMENTAL"
    assert curve["n_edges_a"] > 0
    assert curve["type_n_pairs_a"] > 0
    assert 0.0 <= curve["overall_survival"] <= 1.0
    assert 0.0 <= curve["type_overall_survival"] <= 1.0
    # Sanity test: transferred labels cannot lose matches under type aggregation
    assert curve["type_overall_survival"] >= curve["overall_survival"]
    assert curve["type_label_stats"]["mode"] == "transferred_via_mapping"
    assert "unmatched_b_bucket" in curve
    assert curve["threshold_a"] >= 5.0
    assert curve["threshold_b"] >= 5.0
    assert "male vs female" in curve["interpretation"]

    print(f"\nInterpretation [{curve['status']}]: {curve['interpretation']}")
    print(f"Thresholds: A>={curve['threshold_a']}, B>={curve['threshold_b']} (effective={curve['effective_threshold']})")
    print(f"Type label stats: {curve['type_label_stats']} | Unmatched B bucket: {curve['unmatched_b_bucket']}")

    print("\nNeuron-level survival curve (mcns -> fafb, compass circuit):")
    print("bin | n_edges_a | n_present_b | survival | ci95_low | ci95_high | threshold_affected")
    for b in curve["bins"]:
        if b["n_edges_a"] > 0:
            assert 0.0 <= b["ci95_low"] <= b["survival_fraction"] <= b["ci95_high"] <= 1.0
            assert b["survival_any_weight"] == b["survival_fraction"]
            print(
                f"{b['bin_label']} | {b['n_edges_a']} | {b['n_present_b']} | "
                f"{b['survival_fraction']:.4f} | {b['ci95_low']:.4f} | {b['ci95_high']:.4f} | {b['threshold_affected']}"
            )
        else:
            print(f"{b['bin_label']} | 0 | 0 | n/a | n/a | n/a | {b['threshold_affected']}")

    print("\nCell-type-pair-level survival curve (mcns -> fafb, compass circuit):")
    print("bin | n_pairs_a | n_present_b | survival | ci95_low | ci95_high | threshold_affected")
    for b in curve["type_bins"]:
        if b["n_edges_a"] > 0:
            assert 0.0 <= b["ci95_low"] <= b["survival_fraction"] <= b["ci95_high"] <= 1.0
            print(
                f"{b['bin_label']} | {b['n_edges_a']} | {b['n_present_b']} | "
                f"{b['survival_fraction']:.4f} | {b['ci95_low']:.4f} | {b['ci95_high']:.4f} | {b['threshold_affected']}"
            )
        else:
            print(f"{b['bin_label']} | 0 | 0 | n/a | n/a | n/a | {b['threshold_affected']}")

    pert, prov = weight_dependent_dropout(mcns_circuit, seed=0, preset="empirical", curve=curve)
    assert prov.parameters["preset"] == "empirical"
    assert 0 < pert.n_edges <= mcns_circuit.n_edges


def test_empirical_survival_curve_harmonized_type_map(tmp_path: Path) -> None:
    ca = CircuitData(
        edges=pd.DataFrame(
            {"pre": ["a1", "a2", "a3"], "post": ["a2", "a3", "a1"], "weight": [12.0, 15.0, 8.0]}
        ),
        neurons=pd.DataFrame(
            {
                "id": ["a1", "a2", "a3"],
                "type": ["ER1_a", "ER1_b", "EPG"],
                "instance": ["1", "2", "3"],
            }
        ),
        name="synth_a",
    )
    cb = CircuitData(
        edges=pd.DataFrame(
            {
                "pre": ["b1", "b1", "b3", "b_extra"],
                "post": ["b2", "b3", "b1", "b1"],
                "weight": [10.0, 9.0, 7.0, 6.0],
            }
        ),
        neurons=pd.DataFrame(
            {
                "id": ["b1", "b2", "b3", "b_extra"],
                "type": ["ER1", "ER1", "EPG", "EXTRA_TYPE"],
                "instance": ["1", "2", "3", "4"],
            }
        ),
        name="synth_b",
    )
    tmap_csv = tmp_path / "type_map.csv"
    pd.DataFrame(
        {"a_type": ["ER1_a", "ER1_b", "EPG"], "b_type": ["ER1", "ER1", "EPG"]}
    ).to_csv(tmap_csv, index=False)

    res = empirical_survival_curve(
        ca, cb, mapping={"a1": "b1", "a2": "b2", "a3": "b3"}, type_map=tmap_csv
    )
    assert res["type_label_stats"]["mode"] == "harmonized_type_map"
    assert res["type_label_stats"]["matched_type_labels"] == 3
    assert res["type_label_stats"]["merged_type_labels"] == 1
    assert res["type_label_stats"]["unmatched_type_labels_a"] == []
    assert res["type_label_stats"]["unmatched_type_labels_b"] == ["EXTRA_TYPE"]
    assert res["unmatched_b_bucket"]["neurons_count"] == 1
    assert res["unmatched_b_bucket"]["edges_count"] == 1
    assert res["type_overall_survival"] == pytest.approx(1.0)
    assert res["type_overall_survival"] >= res["overall_survival"]



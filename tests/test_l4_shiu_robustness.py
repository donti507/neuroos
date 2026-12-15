"""Fast CI tests for scripts/l4_shiu_robustness.py and empirical curve outside-bin keeping."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from neuroos.core.circuit import CircuitData
from neuroos.perturb import weight_dependent_dropout


def test_empirical_dropout_keeps_edges_outside_bins() -> None:
    # 20 edges of weight=2.0 (in 1-2 bin where survival_fraction is None) + 20 edges of weight=8.0
    ids = [f"n{i}" for i in range(21)]
    rows = [{"pre": ids[i], "post": ids[i + 1], "weight": 2.0} for i in range(20)] + [
        {"pre": ids[i + 1], "post": ids[i], "weight": 8.0} for i in range(20)
    ]
    c = CircuitData(
        edges=pd.DataFrame(rows),
        neurons=pd.DataFrame({"id": ids, "type": ["T"] * 21, "instance": ids}),
        name="outside_test",
    )
    curve = {
        "circuit_a": "a",
        "circuit_b": "b",
        "overall_survival": 0.1,
        "bins": [
            {"w_min": 1.0, "w_max": 2.0, "survival_fraction": None},
            {"w_min": 3.0, "w_max": 10.0, "survival_fraction": 0.5},
        ],
    }
    pert, prov = weight_dependent_dropout(c, seed=0, preset="empirical", curve=curve)
    assert prov.parameters["edges_outside_curve_bins"] == 20
    # All 20 edges of weight=2.0 must be kept, never dropped
    assert int((pert.edges["weight"] == 2.0).sum()) == 20


def test_l4_shiu_robustness_dry_run_and_paired_baselines(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "scripts" / "l4_shiu_robustness.py"
    out_dir = tmp_path / "l4_out"

    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src")
    proc = subprocess.run(
        [sys.executable, "-O", str(script), "--dry-run", "--out", str(out_dir)],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert "Single-trial time:" in proc.stdout
    assert "Estimated total runtime" in proc.stdout

    rep_json = out_dir / "report.json"
    rep_html = out_dir / "report.html"
    assert rep_json.exists()
    assert rep_html.exists()
    html_text = rep_html.read_text(encoding="utf-8")
    assert "mixes biological variability and reconstruction error" in html_text

    rep = json.loads(rep_json.read_text(encoding="utf-8"))
    assert rep["status"] == "EXPERIMENTAL"
    assert rep["dry_run"] is True
    assert rep["margin_hz"] == 2.2
    assert rep["r_poi_hz"] == 200.0
    assert rep["stim_ids_used_count"] == 16
    assert rep["stim_ids_dropped_count"] == 5
    assert len(rep["stim_ids_used"]) == 16
    assert len(rep["stim_ids_dropped"]) == 5
    assert "v630 IDs renumbered in v783" in rep["stim_note"]
    assert "v630 IDs renumbered in v783" in html_text
    assert rep["nt_labels"] == "none, uniform flip rate used"
    assert rep["edges_weight_lt_5"] > 0
    assert rep["spearman_and_top50_exclude_stim_ids"] is True
    assert "<svg" in html_text
    assert "Thinning Sweep: Plain vs Rescaled (1/p)" in html_text
    assert "affected edges" in html_text

    expected_conditions = {
        "cross_individual_upper_bound",
        "transmitter_sign_flip",
        "combined",
    }
    assert set(rep["conditions"].keys()) == expected_conditions
    stim_str_set = {str(x) for x in rep["stim_ids_used"]}
    for cond in expected_conditions:
        c = rep["conditions"][cond]
        assert c["status"] == "EXPERIMENTAL"
        assert stim_str_set.isdisjoint(set(c["top50_ids"]))
        assert len(c["mn9_rates_hz"]) == 1
        assert len(c["mn9_baseline_rates_hz"]) == 1
        assert c["mn9_diffs_hz"][0] == pytest.approx(
            c["mn9_rates_hz"][0] - c["mn9_baseline_rates_hz"][0]
        )
        assert len(c["top50_mean_abs_diff_hz"]) == 1
        assert len(c["spearman_vs_baseline"]) == 1
        assert sum(c["top50_verdict_counts"].values()) == len(c["top50_ids"])
        assert c["verdict"]["verdict"] in {"ROBUST", "FRAGILE", "INCONCLUSIVE"}
        assert c["verdict"]["status"] == "EXPERIMENTAL"

    assert rep["conditions"]["cross_individual_upper_bound"]["edges_outside_curve_bins"] > 0

    sweep = rep["breaking_point_sweep"]
    assert sweep["status"] == "EXPERIMENTAL"
    assert sweep["rescaled"] is False
    assert sweep["keep_probs"] == [1.0, 0.95, 0.9, 0.8, 0.7, 0.5]
    assert len(sweep["by_p"]) == 6
    assert sweep["by_p"][0]["p"] == 1.0
    assert sweep["by_p"][0]["mean_diff_hz"] == pytest.approx(0.0)
    assert sweep["by_p"][0]["exceeds_margin"] is False
    assert sweep["breaking_point_p"] in {0.95, 0.9, 0.8, 0.7, 0.5}

    resc = rep["rescaled_thinning_sweep"]
    assert resc["status"] == "EXPERIMENTAL"
    assert resc["rescaled"] is True
    assert resc["keep_probs"] == [0.95, 0.9, 0.8, 0.7, 0.5]
    assert len(resc["by_p"]) == 5

    assert rep["nt_scan"] is None
    counts = rep["conditions"]["transmitter_sign_flip"]["nt_provenance"][0]
    assert counts["n_neurons_default"] == 60
    assert counts["n_edges_affected"] == 2 * counts["n_sign_changed"]


def test_filter_stim_ids_missing_subset_and_missing_mn9(tmp_path: Path) -> None:
    from neuroos.adapters.lif_shiu import filter_stim_ids_for_completeness

    mn9 = 720575940660219265
    all_stim = [720575940600000000 + i for i in range(21)]

    # 16 of 21 present + MN9 -> filtered to 16, 5 dropped
    comp_16 = tmp_path / "comp_16.csv"
    pd.DataFrame({"flywire_id": [mn9] + all_stim[:16]}).to_csv(comp_16, index=False)
    kept, dropped = filter_stim_ids_for_completeness(
        comp_16, all_stim, min_stim_ids=10, required_ids=(mn9,)
    )
    assert len(kept) == 16
    assert len(dropped) == 5
    assert dropped == all_stim[16:]

    # Fewer than 10 stim IDs remain -> ValueError
    comp_9 = tmp_path / "comp_9.csv"
    pd.DataFrame({"flywire_id": [mn9] + all_stim[:9]}).to_csv(comp_9, index=False)
    with pytest.raises(ValueError, match="Only 9 stim_ids remain"):
        filter_stim_ids_for_completeness(comp_9, all_stim, min_stim_ids=10, required_ids=(mn9,))

    # Missing MN9 -> ValueError
    comp_no_mn9 = tmp_path / "comp_no_mn9.csv"
    pd.DataFrame({"flywire_id": all_stim[:16]}).to_csv(comp_no_mn9, index=False)
    with pytest.raises(ValueError, match=str(mn9)):
        filter_stim_ids_for_completeness(
            comp_no_mn9, all_stim, min_stim_ids=10, required_ids=(mn9,)
        )


def test_simulate_shiu_lif_stub_exact_signature_and_parallel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify simulate_shiu_lif calls Shiu's exact run_exp(params=...) signature & averages trials."""
    from neuroos.adapters.lif_shiu import ShiuCircuitSpec, simulate_shiu_lif

    # Stub brian2 on PYTHONPATH (for subprocess) and sys.modules (for _ensure_brian2)
    stub_pkg = tmp_path / "stub_site"
    b2_dir = stub_pkg / "brian2"
    b2_dir.mkdir(parents=True)
    (b2_dir / "__init__.py").write_text(
        "class _Target:\n"
        "    target = 'numpy'\n"
        "class _Prefs:\n"
        "    codegen = _Target()\n"
        "prefs = _Prefs()\n"
        "ms = 1.0\n"
        "Hz = 1.0\n"
        "def seed(x): pass\n",
        encoding="utf-8",
    )

    shiu_dir = tmp_path / "shiu_stub"
    code_dir = shiu_dir / "code" / "paper-phil-drosophila"
    code_dir.mkdir(parents=True)
    (code_dir / "model.py").write_text(
        "from pathlib import Path\n"
        "import pandas as pd\n"
        "default_params = {'n_run': 30, 't_run': 1000.0, 'r_poi': 150.0}\n"
        "def run_exp(exp_name, neu_exc, path_res, path_comp, path_con,\n"
        "            params=default_params, neu_slnc=[], neu_exc2=[],\n"
        "            n_proc=-1, force_overwrite=False):\n"
        "    if params['n_run'] != 1 or n_proc != 1 or force_overwrite is not True:\n"
        "        raise AssertionError('Unexpected run_exp args')\n"
        "    if float(params['t_run']) != 500.0 or float(params['r_poi']) != 200.0:\n"
        "        raise AssertionError('Unexpected t_run or r_poi in params')\n"
        "    out = Path(path_res) / f'{exp_name}.parquet'\n"
        "    pd.DataFrame({'flywire_id': ['101', '101', '102'], 't': [0.1, 0.2, 0.3]}).to_parquet(out)\n",
        encoding="utf-8",
    )

    comp_csv = tmp_path / "comp.csv"
    conn_pq = tmp_path / "conn.parquet"
    pd.DataFrame({"flywire_id": ["101", "102", "103"]}).to_csv(comp_csv, index=False)
    pd.DataFrame({"pre": ["101"], "post": ["102"], "weight": [5.0]}).to_parquet(conn_pq, index=False)

    monkeypatch.syspath_prepend(str(stub_pkg))
    prev_pp = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH", f"{stub_pkg}{os.pathsep}{prev_pp}" if prev_pp else str(stub_pkg))

    spec = ShiuCircuitSpec(comp_csv, conn_pq, name="stub_v783")
    rates = simulate_shiu_lif(
        spec,
        seed=0,
        stim_ids=[101],
        r_poi=200.0,
        t_run=500.0,
        n_run=3,
        n_proc=2,
        shiu_dir=shiu_dir,
        min_stim_ids=1,
    )
    # 2 spikes in 0.5s = 4.0 Hz; 1 spike in 0.5s = 2.0 Hz; 0 spikes = 0.0 Hz
    assert rates["101"] == pytest.approx(4.0)
    assert rates["102"] == pytest.approx(2.0)
    assert rates["103"] == pytest.approx(0.0)


def test_shiu_schema_roundtrip_int64_and_nt_csv(tmp_path: Path) -> None:
    import numpy as np

    repo_root = Path(__file__).resolve().parents[1]
    scripts_dir = str(repo_root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import l4_shiu_robustness as l4

    # Stub completeness CSV (row 0, 1, 2)
    comp_csv = tmp_path / "Completeness_783.csv"
    ids = [720575940660219265, 720575940624963786, 720575940630233916]
    pd.DataFrame({"flywire_id": ids}).to_csv(comp_csv, index=False)

    # Stub Connectivity_783.parquet with Shiu's exact schema (all int64)
    conn_pq = tmp_path / "Connectivity_783.parquet"
    orig_df = pd.DataFrame(
        {
            "Presynaptic_ID": np.array([ids[1], ids[2], ids[0]], dtype=np.int64),
            "Postsynaptic_ID": np.array([ids[0], ids[0], ids[1]], dtype=np.int64),
            "Presynaptic_Index": np.array([1, 2, 0], dtype=np.int64),
            "Postsynaptic_Index": np.array([0, 0, 1], dtype=np.int64),
            "Connectivity": np.array([12, 4, 7], dtype=np.int64),
            "Excitatory": np.array([1, -1, 1], dtype=np.int64),
            "Excitatory x Connectivity": np.array([12, -4, 7], dtype=np.int64),
        }
    )
    orig_df.to_parquet(conn_pq, index=False)

    # 1. Without nt_csv: no neurotransmitter column, uniform flip rate note
    circuit, comp_ids, nt_note = l4._shiu_conn_to_circuit(comp_csv, conn_pq)
    assert nt_note == "none, uniform flip rate used"
    assert "neurotransmitter" not in circuit.edges.columns
    assert circuit.edges["pre"].tolist() == [str(ids[1]), str(ids[2]), str(ids[0])]
    assert circuit.edges["post"].tolist() == [str(ids[0]), str(ids[0]), str(ids[1])]

    # Roundtrip unperturbed circuit -> identical Index columns and weights, int64 dtypes
    rt_pq = tmp_path / "roundtrip.parquet"
    l4._circuit_to_shiu_parquet(circuit, rt_pq, comp_ids)
    rt_df = pd.read_parquet(rt_pq)
    assert rt_df["Presynaptic_Index"].dtype == np.int64
    assert rt_df["Postsynaptic_Index"].dtype == np.int64
    assert rt_df["Excitatory x Connectivity"].dtype == np.int64
    assert rt_df["Presynaptic_Index"].tolist() == orig_df["Presynaptic_Index"].tolist()
    assert rt_df["Postsynaptic_Index"].tolist() == orig_df["Postsynaptic_Index"].tolist()
    assert rt_df["Excitatory x Connectivity"].tolist() == orig_df["Excitatory x Connectivity"].tolist()

    # 2. Missing ID -> ValueError (assert-free)
    bad_edges = circuit.edges.copy()
    bad_edges.loc[0, "pre"] = "999999999999999999"
    bad_circuit = CircuitData(edges=bad_edges, neurons=circuit.neurons, name="bad")
    with pytest.raises(ValueError, match="not found in completeness CSV"):
        l4._circuit_to_shiu_parquet(bad_circuit, tmp_path / "bad.parquet", comp_ids)

    # 3. With --nt-csv -> neurotransmitter populated
    nt_csv = tmp_path / "nt.csv"
    pd.DataFrame(
        {"root_id": [ids[1], ids[2]], "top_nt": ["ACH", "GABA"]}
    ).to_csv(nt_csv, index=False)
    circuit_nt, _, nt_note_2 = l4._shiu_conn_to_circuit(comp_csv, conn_pq, nt_csv=nt_csv)
    assert "nt.csv" in nt_note_2
    assert circuit_nt.edges["neurotransmitter"].tolist() == ["ACH", "GABA", ""]


def test_binomial_synapse_thinning_bounds() -> None:
    import math

    repo_root = Path(__file__).resolve().parents[1]
    scripts_dir = str(repo_root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import l4_shiu_robustness as l4

    ids = [f"n{i}" for i in range(51)]
    c = CircuitData(
        edges=pd.DataFrame(
            [{"pre": ids[i], "post": ids[i + 1], "weight": 100.0, "sign": 1.0} for i in range(50)]
        ),
        neurons=pd.DataFrame({"id": ids, "type": ["T"] * 51, "instance": ids}),
        name="thin_test",
    )
    assert l4._binomial_synapse_thinning(c, 1.0, seed=0).edges["weight"].sum() == 5000.0
    assert len(l4._binomial_synapse_thinning(c, 0.0, seed=0).edges) == 0

    thinned = l4._binomial_synapse_thinning(c, 0.7, seed=42)
    total = float(thinned.edges["weight"].sum())
    # 99.9% binomial interval around 5000 * 0.7 = 3500
    sd = math.sqrt(5000.0 * 0.7 * 0.3)
    assert abs(total - 3500.0) <= 3.3 * sd

    # Rescaled thinning (1/p) preserves expected total drive (~5000.0)
    rescaled = l4._binomial_synapse_thinning(c, 0.7, seed=42, rescale=True)
    assert abs(float(rescaled.edges["weight"].sum()) - 5000.0) <= 3.3 * (sd / 0.7)


def test_only_flag_modes(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "scripts" / "l4_shiu_robustness.py"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src")

    out_resc = tmp_path / "only_rescaled"
    subprocess.run(
        [sys.executable, "-O", str(script), "--dry-run", "--only", "rescaled", "--out", str(out_resc)],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    rep_resc = json.loads((out_resc / "report.json").read_text(encoding="utf-8"))
    assert rep_resc["only"] == "rescaled"
    assert rep_resc["conditions"] == {}
    assert rep_resc["breaking_point_sweep"] is None
    assert rep_resc["rescaled_thinning_sweep"] is not None
    assert rep_resc["nt_scan"] is None

    out_scan = tmp_path / "only_scan"
    subprocess.run(
        [sys.executable, "-O", str(script), "--dry-run", "--only", "nt_scan", "--out", str(out_scan)],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    rep_scan = json.loads((out_scan / "report.json").read_text(encoding="utf-8"))
    assert rep_scan["only"] == "nt_scan"
    assert rep_scan["conditions"] == {}
    assert rep_scan["breaking_point_sweep"] is None
    assert rep_scan["rescaled_thinning_sweep"] is None
    assert rep_scan["nt_scan"]["n_trials"] == 10
    assert rep_scan["nt_scan"]["neurons"][0]["neuron_id"] == "n0"
    assert rep_scan["nt_scan"]["neurons"][0]["mn9_diff_hz"] == pytest.approx(-32.0)




def test_nt_scan_pairing_and_ranking(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import l4_shiu_robustness as l4

    stim = list(map(str, l4.SUGAR_GRN_IDS[:10]))
    ids = stim + ["101", "102", "103", l4.MN9_ID]
    comp, conn, nt = tmp_path / "comp.csv", tmp_path / "conn.parquet", tmp_path / "nt.tsv"
    pd.DataFrame({"flywire_id": ids}).to_csv(comp, index=False)
    pd.DataFrame({
        "pre": [stim[0], stim[1], stim[0], "101", "102", "103", "101"],
        "post": ["101", "101", "102", l4.MN9_ID, l4.MN9_ID, l4.MN9_ID, "103"],
        "weight": [2, 3, 4, -3, 2, 100, -1],
    }).to_parquet(conn, index=False)
    pd.DataFrame({"root_id": ["101", "102"], "cell_type": ["X", "Y"],
                  "top_nt": ["glutamate", "acetylcholine"]}).to_csv(nt, sep="\t", index=False)
    calls = []

    def simulate(spec, seed, **kwargs):
        weights = pd.read_parquet(spec.connectivity_parquet)["Excitatory x Connectivity"].tolist()
        calls.append((seed, kwargs["n_run"], weights))
        return {l4.MN9_ID: sum(weights[3:6])}

    monkeypatch.setattr(l4, "simulate_shiu_lif", simulate)
    result = l4.run_l4_robustness(comp_csv=comp, conn_parquet=conn, nt_csv=nt,
                                  out_dir=tmp_path, only="nt_scan", seeds=[7, 8], scan_top=2)
    assert calls == [
        (7, 10, [2, 3, 4, -3, 2, 100, -1]),
        (7, 10, [2, 3, 4, 3, 2, 100, 1]),
        (7, 10, [2, 3, 4, -3, -2, 100, -1]),
    ]
    rows = result["nt_scan"]["neurons"]
    assert [(r["neuron_id"], r["cell_type"], r["top_nt"], r["mn9_diff_hz"]) for r in rows] == [
        ("101", "X", "glutamate", 6), ("102", "Y", "acetylcholine", -4)
    ]
    sel = result["nt_scan"]["candidate_selection"]
    assert sel["scan_top_requested"] == 2
    assert sel["n_eligible_after_excluding_stim_and_mn9"] == 2
    assert sel["n_selected"] == 2


def test_nt_scan_ids_replication_candidate_meta_and_nt_extras(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import l4_shiu_robustness as l4

    stim = list(map(str, l4.SUGAR_GRN_IDS[:10]))
    ids = stim + ["101", "102", "103", l4.MN9_ID]
    comp, conn, nt = tmp_path / "comp.csv", tmp_path / "conn.parquet", tmp_path / "nt.tsv"
    pd.DataFrame({"flywire_id": ids}).to_csv(comp, index=False)
    pd.DataFrame({
        "pre": [stim[0], "101", "102", "103"],
        "post": ["101", l4.MN9_ID, l4.MN9_ID, l4.MN9_ID],
        "weight": [5, -10, 1, 50],
    }).to_parquet(conn, index=False)
    pd.DataFrame({
        "root_id": ["101", "102"],
        "cell_type": ["IN1", "IN2"],
        "top_nt": ["glutamate", "acetylcholine"],
        "top_nt_conf": [0.91, 0.77],
        "known_nt": ["GLUT", ""],
    }).to_csv(nt, sep="\t", index=False)

    # 1. Default candidate selection with scan_top=40 -> only 1 eligible (101)
    def sim_const(spec, seed, **kwargs):
        weights = pd.read_parquet(spec.connectivity_parquet)["Excitatory x Connectivity"].tolist()
        return {l4.MN9_ID: float(sum(weights[1:4])) + 0.1 * seed}

    monkeypatch.setattr(l4, "simulate_shiu_lif", sim_const)
    res_auto = l4.run_l4_robustness(
        comp_csv=comp, conn_parquet=conn, nt_csv=nt,
        out_dir=tmp_path / "auto", only="nt_scan", seeds=[0], scan_top=40,
    )
    sel = res_auto["nt_scan"]["candidate_selection"]
    assert sel["scan_top_requested"] == 40
    assert sel["n_receiving_from_stim"] == 1
    assert sel["n_sending_to_mn9"] == 3
    assert sel["n_eligible_after_excluding_stim_and_mn9"] == 1
    assert sel["n_selected"] == 1
    assert "Returned 1 of 40 requested" in sel["note"]
    assert res_auto["nt_scan"]["neurons"][0]["top_nt_conf"] == pytest.approx(0.91)
    assert res_auto["nt_scan"]["neurons"][0]["known_nt"] == "GLUT"

    # 2. Explicit --scan-ids with 5 paired seeds -> mean, sd, and TOST verdict
    res_rep = l4.run_l4_robustness(
        comp_csv=comp, conn_parquet=conn, nt_csv=nt,
        out_dir=tmp_path / "rep", only="nt_scan",
        seeds=[0, 1, 2, 3, 4], n_trials=12, scan_ids=["101", "102"], margin_hz=2.2,
    )
    scan_rep = res_rep["nt_scan"]
    assert scan_rep["seeds"] == [0, 1, 2, 3, 4]
    assert scan_rep["n_trials"] == 12
    assert scan_rep["scan_ids"] == ["101", "102"]
    r101, r102 = scan_rep["neurons"]
    assert r101["mn9_diff_hz"] == pytest.approx(20.0)
    assert r101["mn9_diff_sd_hz"] == pytest.approx(0.0)
    assert r101["verdict"]["verdict"] == "FRAGILE"
    assert r102["mn9_diff_hz"] == pytest.approx(-2.0)
    assert r102["top_nt_conf"] == pytest.approx(0.77)
    assert r102["known_nt"] == ""

    # 3. Missing --scan-ids -> ValueError (assert-free)
    with pytest.raises(ValueError, match="not in completeness CSV"):
        l4.run_l4_robustness(
            comp_csv=comp, conn_parquet=conn, nt_csv=nt,
            out_dir=tmp_path / "bad", only="nt_scan", seeds=[0], scan_ids=["999999"],
        )


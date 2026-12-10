"""Tests for neuroos.models.api, neuroos.adapters.lif_shiu, and lif-compare CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import spearmanr

from neuroos.adapters.lif_shiu import (
    SHIU_PINNED_COMMIT,
    ShiuCircuitSpec,
    load_stimulus_ids,
    resolve_shiu_dir,
)
from neuroos.cli import main as cli_main
from neuroos.models.api import check


def test_synthetic_lif_check_closed_form_and_relabels(tmp_path: Path) -> None:
    """Verify rate correlation, active-set Jaccard, key neurons, and EXPERIMENTAL relabels."""
    circuit_a = {
        "n1": 20.0,
        "n2": 10.0,
        "n3": 0.5,
        "n4": 0.0,
        "uA": 15.0,
    }
    circuit_b = {
        "n1": 22.0,
        "n2": 0.5,
        "n3": 12.0,
        "n4": 0.0,
        "uB": 15.1,
    }

    def sim(circuit: dict[str, float], seed: int) -> dict[str, float]:
        # Unmatched neurons vary slightly by seed so KS test has non-degenerate samples;
        # matched neurons are deterministic around their mean rates.
        delta = 0.05 * (seed - 1)
        out = dict(circuit)
        if "uA" in out:
            out["uA"] += delta
        if "uB" in out:
            out["uB"] += delta
        return out

    rep = check(
        sim,
        circuit_a,
        circuit_b,
        n_trials=3,
        seeds=[0, 1, 2],
        key_neurons={"MN9": "n1"},
        status="SYNTHETIC_DEMO",
        out_dir=tmp_path / "model_out",
        pdf=True,
    )

    assert rep["status"] == "SYNTHETIC_DEMO"
    im = rep["identity_mapping"]
    assert im["method"] == "id"
    assert im["matched_count"] == 4
    assert im["unmatched_a_count"] == 1
    assert im["unmatched_b_count"] == 1
    assert im["unmatched_a"] == ["uA"]
    assert im["unmatched_b"] == ["uB"]

    # Hand-computed closed form on matched neurons [n1, n2, n3, n4]:
    # A = [20.0, 10.0, 0.5, 0.0], B = [22.0, 0.5, 12.0, 0.0]
    # Active (>1 Hz): A={n1, n2}, B={n1, n3} -> |∩|=1, |∪|=3 -> Jaccard = 1/3
    mm = rep["matched_metrics"]
    assert mm["active_set_jaccard"] == pytest.approx(1.0 / 3.0, abs=1e-12)

    a = np.array([20.0, 10.0, 0.5, 0.0])
    b = np.array([22.0, 0.5, 12.0, 0.0])
    ac = a - a.mean()
    bc = b - b.mean()
    expected_r = float(np.dot(ac, bc) / math.sqrt(float(np.dot(ac, ac) * np.dot(bc, bc))))
    expected_rho = float(spearmanr(a, b).statistic)
    assert mm["rate_pearson_r"] == pytest.approx(expected_r, abs=1e-12)
    assert mm["rate_spearman_rho"] == pytest.approx(expected_rho, abs=1e-12)

    assert rep["key_neurons"]["MN9"]["rate_a_hz"] == pytest.approx(20.0)
    assert rep["key_neurons"]["MN9"]["rate_b_hz"] == pytest.approx(22.0)
    assert rep["key_neurons"]["MN9"]["diff_hz"] == pytest.approx(2.0)

    # EXPERIMENTAL possible relabels table
    pr = rep["possible_relabels"]
    assert pr["status"] == "EXPERIMENTAL"
    assert len(pr["candidates"]) == 1
    cand = pr["candidates"][0]
    assert cand["id_a"] == "uA"
    assert cand["id_b"] == "uB"
    assert cand["abs_diff_hz"] == pytest.approx(0.1, abs=1e-12)
    assert 0.0 <= cand["ks_stat"] <= 1.0
    assert 0.0 <= cand["ks_pvalue"] <= 1.0

    assert (tmp_path / "model_out" / "report.json").exists()
    assert (tmp_path / "model_out" / "report.html").exists()
    assert (tmp_path / "model_out" / "report.pdf").read_bytes().startswith(b"%PDF-1.4")


def test_identity_mapping_via_map_csv(tmp_path: Path) -> None:
    map_csv = tmp_path / "map.csv"
    pd.DataFrame({"a_id": ["a1", "a2"], "b_id": ["b1", "b2"]}).to_csv(map_csv, index=False)

    def sim(circuit: dict[str, float], seed: int) -> dict[str, float]:
        return dict(circuit)

    rep = check(
        sim,
        {"a1": 10.0, "a2": 20.0, "a_only": 5.0},
        {"b1": 10.0, "b2": 20.0},
        mapping=map_csv,
        n_trials=1,
        status="SYNTHETIC_DEMO",
    )
    assert rep["identity_mapping"]["method"] == "map"
    assert rep["identity_mapping"]["matched_count"] == 2
    assert rep["identity_mapping"]["unmatched_a"] == ["a_only"]
    assert rep["matched_metrics"]["rate_pearson_r"] == pytest.approx(1.0)


def test_cli_lif_compare_and_fetch_shiu_mocked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a_comp = tmp_path / "a_comp.csv"
    b_comp = tmp_path / "b_comp.csv"
    a_conn = tmp_path / "a_conn.parquet"
    b_conn = tmp_path / "b_conn.parquet"
    stim = tmp_path / "stim.txt"
    out_dir = tmp_path / "lif_out"

    pd.DataFrame({"node": [1, 2]}).to_csv(a_comp, index=False)
    pd.DataFrame({"node": [1, 2]}).to_csv(b_comp, index=False)
    pd.DataFrame({"pre": [1], "post": [2], "weight": [5]}).to_parquet(a_conn, index=False)
    pd.DataFrame({"pre": [1], "post": [2], "weight": [5]}).to_parquet(b_conn, index=False)
    stim.write_text("720575940660219265\n", encoding="utf-8")

    # Mock simulate_shiu_lif (no brian2 / no network)
    import neuroos.adapters.lif_shiu as lif_mod

    def fake_sim(circuit: ShiuCircuitSpec, seed: int, **kwargs) -> dict[str, float]:
        base = 25.0 if circuit.name == "connectome_a" else 24.0
        return {"720575940660219265": base, "100": 5.0, "200": 0.2}

    monkeypatch.setattr(lif_mod, "simulate_shiu_lif", fake_sim)

    rc = cli_main(
        [
            "lif-compare",
            "--a-comp",
            str(a_comp),
            "--a-conn",
            str(a_conn),
            "--b-comp",
            str(b_comp),
            "--b-conn",
            str(b_conn),
            "--stim",
            str(stim),
            "--r-poi",
            "150",
            "--trials",
            "2",
            "--key",
            "MN9=720575940660219265",
            "--out",
            str(out_dir),
        ]
    )
    assert rc == 0
    rep = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert rep["status"] == "EXPERIMENTAL"
    assert "spiking lif" in rep["status_reason"].lower()
    assert rep["key_neurons"]["MN9"]["rate_a_hz"] == pytest.approx(25.0)
    assert rep["key_neurons"]["MN9"]["rate_b_hz"] == pytest.approx(24.0)
    assert (out_dir / "report.html").exists()
    assert (out_dir / "report.pdf").exists()

    # Mocked fetch-shiu
    called: list[list[str]] = []

    def fake_run(cmd, check=True):
        called.append(list(cmd))
        return None

    monkeypatch.setattr("subprocess.run", fake_run)
    rc_fs = cli_main(["fetch-shiu", "--dest", str(tmp_path / "shiu_clone")])
    assert rc_fs == 0
    assert any(SHIU_PINNED_COMMIT in c for c in called)

    assert load_stimulus_ids(stim) == [720575940660219265]
    with pytest.raises(FileNotFoundError):
        resolve_shiu_dir(tmp_path / "nonexistent_shiu")


@pytest.mark.slow
def test_shiu_v630_sugar_grns_parity() -> None:
    """Parity test: v630, 21 sugar GRNs, r_poi 200 Hz, 30 trials vs Shiu sugarR.parquet."""
    try:
        import brian2  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        pytest.skip("brian2 not installed (install neuroos[lif])")

    try:
        shiu_dir = resolve_shiu_dir()
    except FileNotFoundError:
        pytest.skip("Shiu repo not fetched (run neuroos fetch-shiu)")

    ref_parquet = shiu_dir / "results" / "example" / "sugarR.parquet"
    comp_csv = shiu_dir / "data" / "2023_03_23_completeness_630_final.csv"
    conn_pq = shiu_dir / "data" / "2023_03_23_connectivity_630_final.parquet"
    if not (ref_parquet.exists() and comp_csv.exists() and conn_pq.exists()):
        pytest.skip("Shiu v630 data or sugarR.parquet not found in cloned Shiu repo")

    from neuroos.adapters.lif_shiu import simulate_shiu_lif

    # 21 right-hemisphere sugar GRNs from Shiu et al. (2024) example
    sugar_grns = [
        720575940624963786, 720575940630233916, 720575940637568838,
        720575940638202345, 720575940617000768, 720575940630797113,
        720575940632889389, 720575940621754367, 720575940621502051,
        720575940640649691, 720575940639332736, 720575940616885538,
        720575940639198653, 720575940624900494, 720575940619683936,
        720575940613601698, 720575940625386410, 720575940628853239,
        720575940628981140, 720575940611875570, 720575940635473851,
    ]
    spec = ShiuCircuitSpec(comp_csv, conn_pq, name="v630_sugar")
    rates = simulate_shiu_lif(
        spec,
        seed=0,
        stim_ids=sugar_grns,
        r_poi=200.0,
        t_run=1000.0,
        n_run=30,
        n_proc=1,
        shiu_dir=shiu_dir,
    )

    ref_df = pd.read_parquet(ref_parquet)
    id_col = "flywire_id" if "flywire_id" in ref_df.columns else ref_df.columns[0]
    ref_counts = ref_df[id_col].astype(str).value_counts() / 30.0
    common = sorted(set(rates.keys()) & set(ref_counts.index))
    rho, _ = spearmanr([rates[k] for k in common], [float(ref_counts[k]) for k in common])
    assert rho >= 0.99

    mn9_id = "720575940660219265"
    assert abs(rates[mn9_id] - float(ref_counts.get(mn9_id, 0.0))) <= 5.0

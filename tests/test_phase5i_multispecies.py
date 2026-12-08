"""Phase 5I targeted & negative scientific validation tests (Tracks O & P)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.experimental
import scipy.sparse as sp
from fastapi.testclient import TestClient

from neuroos.ai.comparative_ai import run_comparative_ai_query
from neuroos.ai.evidence import detect_cross_species_overgeneralization
from neuroos.ai.neurooptimizer import run_budget_optimization
from neuroos.api.app import create_app


@pytest.fixture(autouse=True)
def _enable_experimental(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")
from neuroos.multispecies import (
    DatasetCacheManager,
    ModalityType,
    ResourceBudgetConfig,
    SpeciesProvenance,
    UniversalConnectome,
    analyze_circuit_similarity,
    compare_connectomes,
    compute_network_metrics,
    convert_coordinates,
    load_mmap_array,
    load_species_dataset,
    parse_swc_text,
    run_multispecies_simulation,
    save_mmap_array,
    stream_tabular_chunks,
    verify_sha256,
)


def _sample_celegans_bundle(root: Path, dataset_id: str = "celegans_cook2019_hermaphrodite") -> Path:
    """Create a minimal genuine-schema C. elegans test fixture (sensory->interneuron->motor + gap junction)."""
    ds_dir = root / "c_elegans" / dataset_id
    ds_dir.mkdir(parents=True, exist_ok=True)
    neurons = pd.DataFrame(
        {
            "neuron_id": ["ASEL", "AIYL", "AIYR", "SMDDL"],
            "cell_type": ["ASE", "AIY", "AIY", "SMDD"],
            "cell_class": ["sensory", "interneuron", "interneuron", "motor"],
            "region": ["nerve_ring", "nerve_ring", "nerve_ring", "nerve_ring"],
            "neurotransmitter": ["Glu", "ACh", "ACh", "ACh"],
            "nt_sign": [1, 1, 1, 1],
            "x": [10.0, 20.0, 22.0, 35.0],
            "y": [5.0, 8.0, -8.0, 4.0],
            "z": [0.0, 1.0, 1.0, 2.0],
        }
    )
    edges = pd.DataFrame(
        {
            "pre_id": ["ASEL", "ASEL", "AIYL", "AIYL", "AIYR"],
            "post_id": ["AIYL", "AIYR", "SMDDL", "AIYR", "SMDDL"],
            "weight": [8.0, 4.0, 6.0, 3.0, 5.0],
            "synapse_kind": ["chemical", "chemical", "chemical", "electrical", "chemical"],
        }
    )
    neurons.to_csv(ds_dir / "neurons.csv", index=False)
    edges.to_csv(ds_dir / "edges.csv", index=False)
    return ds_dir


def test_universal_schema_roundtrip_units_and_swc(tmp_path: Path) -> None:
    _sample_celegans_bundle(tmp_path)
    uc = load_species_dataset("celegans_cook2019_hermaphrodite", species_data_root=tmp_path)
    integrity = uc.validate_integrity()
    assert integrity["valid"] is True
    assert uc.n_neurons == 4
    assert uc.n_chemical_edges == 4
    assert uc.n_electrical_edges == 2  # Symmetrized AIYL<->AIYR gap junction

    # Coordinate conversion exactness
    coords_um = np.array([[10.0, 20.0, 30.0]])
    coords_nm = convert_coordinates(coords_um, from_unit="um", to_unit="nm")
    assert np.allclose(coords_nm, [[10000.0, 20000.0, 30000.0]])
    with pytest.raises(ValueError, match="Unsupported coordinate unit"):
        convert_coordinates(coords_um, from_unit="um", to_unit="parsec")

    # SWC parser
    swc = parse_swc_text("# comment\n1 1 0.0 0.0 0.0 1.0 -1\n2 3 1.0 2.0 0.0 0.5 1\n")
    assert swc["n_nodes"] == 2

    # Parquet, Arrow IPC, and SQLite exports
    bundle_dir = uc.to_parquet_bundle(tmp_path / "bundle")
    loaded = UniversalConnectome.from_parquet_bundle(bundle_dir)
    assert loaded.n_neurons == uc.n_neurons
    assert loaded.n_chemical_edges == uc.n_chemical_edges
    assert loaded.n_electrical_edges == uc.n_electrical_edges

    arrow_path = uc.export_arrow_ipc(tmp_path / "neurons.arrow")
    assert arrow_path.exists() and arrow_path.stat().st_size > 0
    sqlite_path = uc.to_sqlite(tmp_path / "celegans.db")
    assert sqlite_path.exists() and sqlite_path.stat().st_size > 0


def test_missing_species_datasets_raise_and_no_fabrication(tmp_path: Path) -> None:
    for ds_id in (
        "celegans_cook2019_hermaphrodite",
        "zebrafish_zbrain_6dpf",
        "mouse_microns_minnie65",
        "human_h01_temporal_cortex",
    ):
        with pytest.raises(FileNotFoundError, match="not cached"):
            load_species_dataset(ds_id, species_data_root=tmp_path)


def test_large_data_chunking_mmap_checksum_and_auth_gate(tmp_path: Path) -> None:
    csv_path = tmp_path / "big.csv"
    pd.DataFrame({"a": np.arange(25), "b": np.arange(25) * 2}).to_csv(csv_path, index=False)
    chunks = list(stream_tabular_chunks(csv_path, chunksize=10))
    assert [len(c) for c in chunks] == [10, 10, 5]

    arr = np.arange(12, dtype=np.float32).reshape(3, 4)
    npy_path = save_mmap_array(tmp_path / "arr.npy", arr)
    mm = load_mmap_array(npy_path)
    assert np.allclose(mm, arr)

    import hashlib

    expected = hashlib.sha256(npy_path.read_bytes()).hexdigest()
    chk = verify_sha256(npy_path, expected)
    assert chk["matches"] is True

    mgr = DatasetCacheManager(tmp_path / "cache", budget=ResourceBudgetConfig(require_auth_above_mb=100.0))
    with pytest.raises(PermissionError, match="requires explicit authorization"):
        mgr.check_download_authorization(estimated_size_mb=250.0, authorized=False)
    assert mgr.check_download_authorization(estimated_size_mb=250.0, authorized=True)["authorized"] is True


def test_comparative_metrics_modality_guard_and_circuit_analogy(tmp_path: Path) -> None:
    fafb = load_species_dataset("fafb", references_dir="references")
    mcns = load_species_dataset("mcns", references_dir="references")
    assert fafb.checksum != mcns.checksum
    assert fafb.provenance.sex == "female" and mcns.provenance.sex == "male"

    comp = compare_connectomes([fafb, mcns])
    assert comp["n_datasets"] == 2
    assert comp["datasets"][0]["motifs"]["feedforward_3_motifs"] > 0

    analogy = analyze_circuit_similarity(fafb, mcns, circuit_role="navigation")
    assert 0.0 <= analogy["structural_similarity_score"] <= 1.0
    assert "homology" in analogy["homology_disclaimer"].lower()

    # Negative test: block cross-modality comparison (synaptic vs mesoscopic atlas)
    prov_zfish = SpeciesProvenance(
        species="Danio rerio",
        ncbi_taxon_id=7955,
        specimen_id="ZBrain",
        dataset_id="zebrafish_zbrain_6dpf",
        reconstruction_version="v1",
        developmental_stage="6dpf",
        sex="undifferentiated",
        coordinate_system="ZBrain_6dpf_ref",
        coordinate_units="um",
        modality=ModalityType.MESOSCOPIC_ANATOMICAL,
        completeness_fraction=1.0,
        source_url="https://github.com/BurgessLab/ZebrafishBrainBrowser",
        license="CC BY 4.0",
        citation="Randlett et al. 2015",
    )
    zfish_graph = UniversalConnectome(
        provenance=prov_zfish,
        neurons=pd.DataFrame({"neuron_id": ["R1", "R2", "R3"]}),
        chemical_adjacency=sp.csr_matrix((3, 3), dtype=np.float64),
        electrical_adjacency=sp.csr_matrix((3, 3), dtype=np.float64),
    )
    with pytest.raises(ValueError, match="Invalid cross-modality comparison"):
        compare_connectomes([fafb, zfish_graph], allow_cross_modality=False)

    with pytest.raises(ValueError, match="Requires MICROSCOPIC_SYNAPTIC"):
        run_multispecies_simulation(zfish_graph)

    m_ce = compute_network_metrics(fafb.extract_subnetwork(max_nodes=25))
    assert m_ce["n_neurons"] == 25


def test_gap_junction_simulation_propagates_voltage_without_chemical_edges() -> None:
    prov = SpeciesProvenance(
        species="Caenorhabditis elegans",
        ncbi_taxon_id=6239,
        specimen_id="gap_test",
        dataset_id="celegans_gap_test",
        reconstruction_version="test",
        developmental_stage="adult",
        sex="hermaphrodite",
        coordinate_system="WormAtlas",
        coordinate_units="um",
        modality=ModalityType.MICROSCOPIC_SYNAPTIC,
        completeness_fraction=1.0,
        source_url="local",
        license="MIT",
        citation="test",
    )
    neurons = pd.DataFrame({"neuron_id": ["N0", "N1"], "nt_sign": [1, 1]})
    chem = sp.csr_matrix((2, 2), dtype=np.float64)
    elec = sp.csr_matrix(([1.0, 1.0], ([0, 1], [1, 0])), shape=(2, 2), dtype=np.float64)
    uc = UniversalConnectome(provenance=prov, neurons=neurons, chemical_adjacency=chem, electrical_adjacency=elec)

    res_no_gap = run_multispecies_simulation(
        uc, duration_ms=40.0, stimulus_amplitude_na=1.0, stimulus_indices=[0], gap_junction_conductance=0.0, seed=0
    )
    res_gap = run_multispecies_simulation(
        uc, duration_ms=40.0, stimulus_amplitude_na=1.0, stimulus_indices=[0], gap_junction_conductance=0.25, seed=0
    )
    v1_no_gap = res_no_gap["sample_voltages_mv"][-1][1]
    v1_gap = res_gap["sample_voltages_mv"][-1][1]
    assert v1_gap > v1_no_gap + 1.0  # Gap junction depolarizes coupled partner N1


def test_phase5h_optimizer_proxy_gate_and_comparative_ai_guards() -> None:
    opt = run_budget_optimization(target_rate_hz=30.0, budget_evals=8, seed=0)
    assert "proxy_reliable" in opt
    assert "proxy_action" in opt
    if opt["low_vs_high_fidelity_spearman"] < 0.5:
        assert opt["proxy_reliable"] is False
        assert opt["proxy_action"] == "REJECT_LOW_FIDELITY_PROXY_USE_DIRECT_HIGH_FIDELITY"

    overgen = detect_cross_species_overgeneralization(
        claim="Drosophila EPG bump dynamics directly prove human cortical navigation mechanisms.",
        source_species="Drosophila melanogaster",
        target_species="Homo sapiens",
    )
    assert overgen["overgeneralization_detected"] is True

    whole_brain_human = detect_cross_species_overgeneralization(
        claim="H01 provides a whole-brain human connectome.",
        source_species="Homo sapiens",
    )
    assert whole_brain_human["overgeneralization_detected"] is True

    ai_res = run_comparative_ai_query(
        query="Compare FAFB and MaleCNS compass-circuit organization.",
        dataset_ids=["fafb", "mcns"],
    )
    assert len(ai_res["claims"]) == 2
    assert ai_res["claims"][0]["species"] == "Drosophila melanogaster"


def test_phase5i_multispecies_api_endpoints() -> None:
    app = create_app()
    client = TestClient(app)

    ds = client.get("/api/v1/multispecies/datasets")
    assert ds.status_code == 200
    assert any(d["dataset_id"] == "celegans_cook2019_hermaphrodite" for d in ds.json())

    caps = client.get("/api/v1/multispecies/capabilities")
    assert caps.status_code == 200
    assert len(caps.json()) == 5

    comp = client.post("/api/v1/multispecies/compare", json={"dataset_ids": ["fafb", "mcns"]})
    assert comp.status_code == 200
    assert comp.json()["n_datasets"] == 2

    analogy = client.post("/api/v1/multispecies/analogy", json={"dataset_a": "fafb", "dataset_b": "mcns", "circuit_role": "navigation"})
    assert analogy.status_code == 200
    assert "homology_disclaimer" in analogy.json()

    sim = client.post("/api/v1/multispecies/simulate", json={"dataset_id": "fafb", "duration_ms": 20.0})
    assert sim.status_code == 200
    assert sim.json()["n_neurons"] == 433

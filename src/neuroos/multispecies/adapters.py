"""Multi-species and multi-reconstruction dataset adapters (Tracks C, D, E, F, G)."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy.sparse as sp

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.multispecies.registry import SPECIES_DATASET_REGISTRY
from neuroos.multispecies.schema import (
    ModalityType,
    SpeciesProvenance,
    UniversalConnectome,
    parse_swc_text,
)


class MultiSpeciesAdapter(ABC):
    """Abstract base class for species-specific connectome ingestion."""

    @abstractmethod
    def load_universal(self, dataset_id: str, *, max_nodes: int | None = None) -> UniversalConnectome:
        """Load a standardized UniversalConnectome or raise FileNotFoundError if uncached."""


class DrosophilaAdapter(MultiSpeciesAdapter):
    """Adapts FAFB, MaleCNS, Hemibrain, and BANC reconstructions without cross-fly mixing."""

    def __init__(self, references_dir: str | Path = "references") -> None:
        self.references_dir = Path(references_dir)
        self._chessfly = ChessFlyZipAdapter(self.references_dir)

    def load_universal(self, dataset_id: str, *, max_nodes: int | None = None) -> UniversalConnectome:
        cg = self._chessfly.load_graph(dataset_id)
        prov = SPECIES_DATASET_REGISTRY.get(dataset_id)
        if prov is None:
            prov = SpeciesProvenance(
                species="Drosophila melanogaster",
                ncbi_taxon_id=7227,
                specimen_id=f"{cg.fly_id}_{cg.release}",
                dataset_id=dataset_id,
                reconstruction_version=cg.release,
                developmental_stage="adult",
                sex="male" if "mcns" in dataset_id else "female",
                coordinate_system=f"{cg.fly_id}_native",
                coordinate_units="nm",
                modality=ModalityType.MICROSCOPIC_SYNAPTIC,
                completeness_fraction=0.003,
                source_url="references/connectometwin/connectometwin/web/data/",
                license="CC BY 4.0",
                citation="ChessFly / ConnectomeTwin Reference",
                limitations=("Compass-circuit subnetwork only.",),
            )
        neurons_df = pd.DataFrame(
            {
                "neuron_id": cg.neurons["bodyId"].astype(str),
                "cell_type": cg.neurons["type"].astype(str),
                "cell_class": np.where(
                    cg.neurons["type"].astype(str).str.startswith(("ER", "Delta7")),
                    "inhibitory_interneuron",
                    "compass_neuron",
                ),
                "region": "CX",
                "neurotransmitter": np.where(cg.signs < 0, "GABA_or_Glu", "ACh"),
                "nt_sign": cg.signs.astype(np.int64),
                "x": np.nan,
                "y": np.nan,
                "z": np.nan,
                "reconstruction_confidence": 1.0,
                "missing_mask": False,
            }
        )
        n = int(neurons_df.shape[0])
        elec = sp.csr_matrix((n, n), dtype=np.float64)
        uc = UniversalConnectome(
            provenance=prov,
            neurons=neurons_df,
            chemical_adjacency=cg.adjacency.astype(np.float64),
            electrical_adjacency=elec,
        )
        if max_nodes is not None and uc.n_neurons > max_nodes:
            return uc.extract_subnetwork(max_nodes=max_nodes)
        return uc


def _load_tabular_species_bundle(
    *,
    dataset_dir: Path,
    provenance: SpeciesProvenance,
    max_nodes: int | None = None,
) -> UniversalConnectome:
    """Load a standardized local species bundle (neurons.csv/parquet + edges.csv/parquet + optional SWC)."""
    neurons_file = next(
        (dataset_dir / name for name in ("neurons.parquet", "neurons.csv") if (dataset_dir / name).exists()),
        None,
    )
    edges_file = next(
        (dataset_dir / name for name in ("edges.parquet", "edges.csv") if (dataset_dir / name).exists()),
        None,
    )
    if neurons_file is None or edges_file is None:
        raise FileNotFoundError(
            f"Dataset '{provenance.dataset_id}' ({provenance.species}) is not cached in {dataset_dir}. "
            f"Download from authoritative source: {provenance.source_url} (License: {provenance.license})."
        )

    neurons_df = pd.read_parquet(neurons_file) if neurons_file.suffix == ".parquet" else pd.read_csv(neurons_file)
    edges_df = pd.read_parquet(edges_file) if edges_file.suffix == ".parquet" else pd.read_csv(edges_file)

    if max_nodes is not None and neurons_df.shape[0] > max_nodes:
        neurons_df = neurons_df.iloc[:max_nodes].reset_index(drop=True)

    id_to_idx = {str(nid): i for i, nid in enumerate(neurons_df["neuron_id"].astype(str))}
    n = len(id_to_idx)

    pre_idx = edges_df["pre_id"].astype(str).map(id_to_idx)
    post_idx = edges_df["post_id"].astype(str).map(id_to_idx)
    valid = pre_idx.notna() & post_idx.notna()
    edges_df = edges_df[valid].copy()
    edges_df["pre_i"] = pre_idx[valid].astype(np.int64)
    edges_df["post_i"] = post_idx[valid].astype(np.int64)
    if "synapse_kind" not in edges_df.columns:
        edges_df["synapse_kind"] = "chemical"
    if "weight" not in edges_df.columns:
        edges_df["weight"] = 1.0

    chem = edges_df[edges_df["synapse_kind"].astype(str).str.lower() == "chemical"]
    elec = edges_df[edges_df["synapse_kind"].astype(str).str.lower().isin(["electrical", "gap", "gap_junction"])]

    chem_mat = sp.csr_matrix(
        (chem["weight"].to_numpy(np.float64), (chem["pre_i"].to_numpy(np.int64), chem["post_i"].to_numpy(np.int64))),
        shape=(n, n),
    )
    elec_raw = sp.csr_matrix(
        (elec["weight"].to_numpy(np.float64), (elec["pre_i"].to_numpy(np.int64), elec["post_i"].to_numpy(np.int64))),
        shape=(n, n),
    )
    # Enforce gap-junction symmetry (average bidirectional entries if single-direction listed)
    elec_sym = ((elec_raw + elec_raw.T) * 0.5).tocsr()
    # Preserve exact weight when only one direction was stored
    if elec_raw.nnz:
        both = (elec_raw > 0).multiply(elec_raw.T > 0)
        one_way = (elec_raw + elec_raw.T) - (elec_raw + elec_raw.T).multiply(both)
        elec_sym = (one_way + ((elec_raw + elec_raw.T) * 0.5).multiply(both)).tocsr()

    morphologies: dict[str, dict[str, Any]] = {}
    swc_dir = dataset_dir / "swc"
    if swc_dir.exists():
        for swc_path in swc_dir.glob("*.swc"):
            if swc_path.stem in id_to_idx:
                morphologies[swc_path.stem] = parse_swc_text(swc_path.read_text(encoding="utf-8"))

    return UniversalConnectome(
        provenance=provenance,
        neurons=neurons_df,
        chemical_adjacency=chem_mat,
        electrical_adjacency=elec_sym,
        morphologies=morphologies,
    )


class CElegansAdapter(MultiSpeciesAdapter):
    """Adapter for C. elegans connectomes (Cook et al. 2019, Varshney/White, Witvliet 2021)."""

    def __init__(self, data_root: str | Path = "data/species/c_elegans") -> None:
        self.data_root = Path(data_root)

    def load_universal(self, dataset_id: str, *, max_nodes: int | None = None) -> UniversalConnectome:
        if dataset_id not in SPECIES_DATASET_REGISTRY:
            raise KeyError(f"Unknown C. elegans dataset_id: {dataset_id}")
        prov = SPECIES_DATASET_REGISTRY[dataset_id]
        return _load_tabular_species_bundle(
            dataset_dir=self.data_root / dataset_id,
            provenance=prov,
            max_nodes=max_nodes,
        )


class ZebrafishAdapter(MultiSpeciesAdapter):
    """Adapter for Danio rerio Z-Brain / ZBB anatomical and functional region datasets."""

    def __init__(self, data_root: str | Path = "data/species/zebrafish") -> None:
        self.data_root = Path(data_root)

    def load_universal(self, dataset_id: str, *, max_nodes: int | None = None) -> UniversalConnectome:
        if dataset_id not in SPECIES_DATASET_REGISTRY:
            raise KeyError(f"Unknown Zebrafish dataset_id: {dataset_id}")
        prov = SPECIES_DATASET_REGISTRY[dataset_id]
        return _load_tabular_species_bundle(
            dataset_dir=self.data_root / dataset_id,
            provenance=prov,
            max_nodes=max_nodes,
        )


class MouseCorticalAdapter(MultiSpeciesAdapter):
    """Bounded cortical subnetwork adapter for MICrONS and Allen Mouse Cell Types."""

    def __init__(self, data_root: str | Path = "data/species/mouse") -> None:
        self.data_root = Path(data_root)

    def load_universal(self, dataset_id: str, *, max_nodes: int | None = 5000) -> UniversalConnectome:
        if dataset_id not in SPECIES_DATASET_REGISTRY:
            raise KeyError(f"Unknown Mouse dataset_id: {dataset_id}")
        prov = SPECIES_DATASET_REGISTRY[dataset_id]
        return _load_tabular_species_bundle(
            dataset_dir=self.data_root / dataset_id,
            provenance=prov,
            max_nodes=max_nodes,
        )


class HumanCorticalAdapter(MultiSpeciesAdapter):
    """Bounded temporal-cortex adapter for H01 and Allen Human Cell Types."""

    def __init__(self, data_root: str | Path = "data/species/human") -> None:
        self.data_root = Path(data_root)

    def load_universal(self, dataset_id: str, *, max_nodes: int | None = 5000) -> UniversalConnectome:
        if dataset_id not in SPECIES_DATASET_REGISTRY:
            raise KeyError(f"Unknown Human dataset_id: {dataset_id}")
        prov = SPECIES_DATASET_REGISTRY[dataset_id]
        return _load_tabular_species_bundle(
            dataset_dir=self.data_root / dataset_id,
            provenance=prov,
            max_nodes=max_nodes,
        )


def load_species_dataset(
    dataset_id: str,
    *,
    references_dir: str | Path = "references",
    species_data_root: str | Path = "data/species",
    max_nodes: int | None = None,
) -> UniversalConnectome:
    """Unified dispatcher routing any registered dataset_id to its strict species adapter."""
    root = Path(species_data_root)
    if dataset_id.startswith(("fafb", "mcns", "hemibrain", "banc")):
        return DrosophilaAdapter(references_dir).load_universal(dataset_id, max_nodes=max_nodes)
    if dataset_id.startswith("celegans_"):
        return CElegansAdapter(root / "c_elegans").load_universal(dataset_id, max_nodes=max_nodes)
    if dataset_id.startswith("zebrafish_"):
        return ZebrafishAdapter(root / "zebrafish").load_universal(dataset_id, max_nodes=max_nodes)
    if dataset_id.startswith("mouse_"):
        return MouseCorticalAdapter(root / "mouse").load_universal(dataset_id, max_nodes=max_nodes or 5000)
    if dataset_id.startswith("human_"):
        return HumanCorticalAdapter(root / "human").load_universal(dataset_id, max_nodes=max_nodes or 5000)
    raise KeyError(f"No multi-species adapter registered for dataset_id={dataset_id!r}")

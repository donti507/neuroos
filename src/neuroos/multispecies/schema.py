"""Species-independent universal connectome data architecture (Phase 5I Track B)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as pa_ipc
import scipy.sparse as sp


class ModalityType(str, Enum):
    """Strict measurement modality classification (prevents invalid cross-modality comparisons)."""

    MICROSCOPIC_SYNAPTIC = "microscopic_synaptic"
    MESOSCOPIC_ANATOMICAL = "mesoscopic_anatomical"
    MACROSCOPIC_TRACTOGRAPHY = "macroscopic_tractography"
    FUNCTIONAL_CONNECTIVITY = "functional_connectivity"
    ELECTROPHYSIOLOGY = "electrophysiology"


NEURON_SCHEMA_COLUMNS: tuple[str, ...] = (
    "neuron_id",
    "cell_type",
    "cell_class",
    "region",
    "neurotransmitter",
    "nt_sign",
    "x",
    "y",
    "z",
    "reconstruction_confidence",
    "missing_mask",
)


@dataclass(frozen=True)
class SpeciesProvenance:
    """Immutable biological, specimen, coordinate, and licensing provenance."""

    species: str
    ncbi_taxon_id: int
    specimen_id: str
    dataset_id: str
    reconstruction_version: str
    developmental_stage: str
    sex: str
    coordinate_system: str
    coordinate_units: str
    modality: ModalityType
    completeness_fraction: float
    source_url: str
    license: str
    citation: str
    limitations: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["modality"] = self.modality.value
        d["limitations"] = list(self.limitations)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SpeciesProvenance":
        d = dict(data)
        d["modality"] = ModalityType(d["modality"])
        d["limitations"] = tuple(d.get("limitations", ()))
        return cls(**d)


def normalize_neuron_table(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize a neuron metadata DataFrame to the universal schema without fabricating data."""
    out = df.copy()
    if "neuron_id" not in out.columns:
        raise ValueError("Neuron table must contain 'neuron_id'")
    out["neuron_id"] = out["neuron_id"].astype(str)
    defaults: dict[str, Any] = {
        "cell_type": "unknown",
        "cell_class": "unknown",
        "region": "unspecified",
        "neurotransmitter": "unknown",
        "nt_sign": 0,
        "x": np.nan,
        "y": np.nan,
        "z": np.nan,
        "reconstruction_confidence": np.nan,
        "missing_mask": False,
    }
    for col, val in defaults.items():
        if col not in out.columns:
            out[col] = val
    out["nt_sign"] = pd.to_numeric(out["nt_sign"], errors="coerce").fillna(0).astype(np.int64)
    for coord in ("x", "y", "z", "reconstruction_confidence"):
        out[coord] = pd.to_numeric(out[coord], errors="coerce").astype(np.float64)
    out["missing_mask"] = out["missing_mask"].astype(bool)
    ordered = list(NEURON_SCHEMA_COLUMNS) + [c for c in out.columns if c not in NEURON_SCHEMA_COLUMNS]
    return out[ordered].reset_index(drop=True)


def parse_swc_text(swc_text: str) -> dict[str, Any]:
    """Parse standard SWC morphological skeleton text into nodes and segments."""
    nodes: list[dict[str, Any]] = []
    for raw_line in swc_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 7:
            continue
        nodes.append(
            {
                "id": int(parts[0]),
                "type": int(parts[1]),
                "x": float(parts[2]),
                "y": float(parts[3]),
                "z": float(parts[4]),
                "radius": float(parts[5]),
                "parent": int(parts[6]),
            }
        )
    if not nodes:
        raise ValueError("SWC content contained no valid morphological nodes")
    return {"format": "SWC", "n_nodes": len(nodes), "nodes": nodes}


def convert_coordinates(
    coords: np.ndarray,
    *,
    from_unit: str,
    to_unit: str,
) -> np.ndarray:
    """Convert spatial coordinates strictly between nm, um, and mm."""
    scale_to_um = {"nm": 1e-3, "um": 1.0, "µm": 1.0, "mm": 1e3}
    f_key = from_unit.strip()
    t_key = to_unit.strip()
    if f_key not in scale_to_um or t_key not in scale_to_um:
        raise ValueError(f"Unsupported coordinate unit conversion: {from_unit!r} -> {to_unit!r}")
    factor = scale_to_um[f_key] / scale_to_um[t_key]
    return np.asarray(coords, dtype=np.float64) * factor


@dataclass
class UniversalConnectome:
    """Species-independent connectome representation separating chemical and electrical graphs."""

    provenance: SpeciesProvenance
    neurons: pd.DataFrame
    chemical_adjacency: sp.csr_matrix
    electrical_adjacency: sp.csr_matrix
    schema_version: str = "1.0.0"
    morphologies: dict[str, dict[str, Any]] = field(default_factory=dict)
    checksum: str = ""

    def __post_init__(self) -> None:
        self.neurons = normalize_neuron_table(self.neurons)
        n = int(self.neurons.shape[0])
        if self.chemical_adjacency.shape != (n, n):
            raise ValueError(
                f"chemical_adjacency shape {self.chemical_adjacency.shape} does not match n_neurons={n}"
            )
        if self.electrical_adjacency.shape != (n, n):
            raise ValueError(
                f"electrical_adjacency shape {self.electrical_adjacency.shape} does not match n_neurons={n}"
            )
        self.chemical_adjacency = self.chemical_adjacency.tocsr().astype(np.float64)
        self.electrical_adjacency = self.electrical_adjacency.tocsr().astype(np.float64)
        if not self.checksum:
            self.checksum = self.compute_checksum()

    @property
    def n_neurons(self) -> int:
        return int(self.neurons.shape[0])

    @property
    def n_chemical_edges(self) -> int:
        return int(self.chemical_adjacency.nnz)

    @property
    def n_electrical_edges(self) -> int:
        return int(self.electrical_adjacency.nnz)

    def compute_checksum(self) -> str:
        h = hashlib.sha256()
        h.update(self.provenance.dataset_id.encode("utf-8"))
        h.update(self.provenance.reconstruction_version.encode("utf-8"))
        h.update("|".join(self.neurons["neuron_id"].astype(str).tolist()).encode("utf-8"))
        h.update(self.chemical_adjacency.data.tobytes())
        h.update(self.electrical_adjacency.data.tobytes())
        return h.hexdigest()[:16]

    def validate_integrity(self) -> dict[str, Any]:
        """Verify graph invariants (finite weights, non-negative counts, gap-junction symmetry)."""
        chem_data = self.chemical_adjacency.data
        elec_data = self.electrical_adjacency.data
        if chem_data.size and not np.all(np.isfinite(chem_data)):
            raise ValueError("chemical_adjacency contains non-finite values")
        if elec_data.size and not np.all(np.isfinite(elec_data)):
            raise ValueError("electrical_adjacency contains non-finite values")
        if chem_data.size and np.any(chem_data < 0):
            raise ValueError("chemical_adjacency weights must be non-negative (signs live in nt_sign)")
        if elec_data.size and np.any(elec_data < 0):
            raise ValueError("electrical_adjacency gap-junction weights must be non-negative")
        asym = (self.electrical_adjacency - self.electrical_adjacency.T)
        max_asym = float(np.max(np.abs(asym.data))) if asym.nnz else 0.0
        if max_asym > 1e-9:
            raise ValueError(f"electrical_adjacency must be symmetric (max asymmetry={max_asym})")
        return {
            "valid": True,
            "n_neurons": self.n_neurons,
            "n_chemical_edges": self.n_chemical_edges,
            "n_electrical_edges": self.n_electrical_edges,
            "electrical_max_asymmetry": max_asym,
            "checksum": self.checksum,
        }

    def extract_subnetwork(
        self,
        *,
        neuron_ids: list[str] | None = None,
        region: str | None = None,
        cell_class: str | None = None,
        max_nodes: int | None = None,
    ) -> "UniversalConnectome":
        """Extract a bounded subnetwork while preserving strict provenance and isolation."""
        mask = np.ones(self.n_neurons, dtype=bool)
        if neuron_ids is not None:
            wanted = set(str(x) for x in neuron_ids)
            mask &= self.neurons["neuron_id"].astype(str).isin(wanted).to_numpy()
        if region is not None:
            mask &= (self.neurons["region"].astype(str) == region).to_numpy()
        if cell_class is not None:
            mask &= (self.neurons["cell_class"].astype(str) == cell_class).to_numpy()
        idx = np.flatnonzero(mask)
        if max_nodes is not None and idx.size > max_nodes:
            idx = idx[:max_nodes]
        if idx.size == 0:
            raise ValueError("Subnetwork filter matched 0 neurons")
        sub_neurons = self.neurons.iloc[idx].reset_index(drop=True)
        sub_chem = self.chemical_adjacency[idx, :][:, idx].tocsr()
        sub_elec = self.electrical_adjacency[idx, :][:, idx].tocsr()
        keep_ids = set(sub_neurons["neuron_id"].astype(str).tolist())
        sub_morph = {k: v for k, v in self.morphologies.items() if k in keep_ids}
        return UniversalConnectome(
            provenance=self.provenance,
            neurons=sub_neurons,
            chemical_adjacency=sub_chem,
            electrical_adjacency=sub_elec,
            schema_version=self.schema_version,
            morphologies=sub_morph,
        )

    def to_json_summary(self) -> dict[str, Any]:
        coords_valid = int(self.neurons[["x", "y", "z"]].dropna().shape[0])
        return {
            "schema_version": self.schema_version,
            "provenance": self.provenance.to_dict(),
            "n_neurons": self.n_neurons,
            "n_chemical_edges": self.n_chemical_edges,
            "n_electrical_edges": self.n_electrical_edges,
            "n_neurons_with_coords": coords_valid,
            "n_morphologies_loaded": len(self.morphologies),
            "cell_classes": self.neurons["cell_class"].value_counts().to_dict(),
            "neurotransmitters": self.neurons["neurotransmitter"].value_counts().to_dict(),
            "regions": self.neurons["region"].value_counts().head(20).to_dict(),
            "checksum": self.checksum,
        }

    def to_parquet_bundle(self, out_dir: str | Path) -> Path:
        """Persist connectome to Parquet (neurons + sparse edges) + JSON provenance."""
        dest = Path(out_dir)
        dest.mkdir(parents=True, exist_ok=True)
        self.neurons.to_parquet(dest / "neurons.parquet", index=False)

        c_coo = self.chemical_adjacency.tocoo()
        e_coo = self.electrical_adjacency.tocoo()
        edges_df = pd.DataFrame(
            {
                "pre_idx": np.concatenate([c_coo.row, e_coo.row]).astype(np.int64),
                "post_idx": np.concatenate([c_coo.col, e_coo.col]).astype(np.int64),
                "weight": np.concatenate([c_coo.data, e_coo.data]).astype(np.float64),
                "synapse_kind": (["chemical"] * c_coo.nnz) + (["electrical"] * e_coo.nnz),
            }
        )
        edges_df.to_parquet(dest / "edges.parquet", index=False)
        meta = {
            "schema_version": self.schema_version,
            "checksum": self.checksum,
            "provenance": self.provenance.to_dict(),
        }
        (dest / "provenance.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return dest

    @classmethod
    def from_parquet_bundle(cls, bundle_dir: str | Path) -> "UniversalConnectome":
        src = Path(bundle_dir)
        meta = json.loads((src / "provenance.json").read_text(encoding="utf-8"))
        neurons = pd.read_parquet(src / "neurons.parquet")
        edges = pd.read_parquet(src / "edges.parquet")
        n = int(neurons.shape[0])
        chem = edges[edges["synapse_kind"] == "chemical"]
        elec = edges[edges["synapse_kind"] == "electrical"]
        chem_mat = sp.csr_matrix(
            (chem["weight"].to_numpy(np.float64), (chem["pre_idx"].to_numpy(np.int64), chem["post_idx"].to_numpy(np.int64))),
            shape=(n, n),
        )
        elec_mat = sp.csr_matrix(
            (elec["weight"].to_numpy(np.float64), (elec["pre_idx"].to_numpy(np.int64), elec["post_idx"].to_numpy(np.int64))),
            shape=(n, n),
        )
        return cls(
            provenance=SpeciesProvenance.from_dict(meta["provenance"]),
            neurons=neurons,
            chemical_adjacency=chem_mat,
            electrical_adjacency=elec_mat,
            schema_version=meta.get("schema_version", "1.0.0"),
        )

    def export_arrow_ipc(self, out_path: str | Path) -> Path:
        """Export neuron metadata table as Apache Arrow IPC (.arrow)."""
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pandas(self.neurons, preserve_index=False)
        with pa_ipc.new_file(str(dest), table.schema) as writer:
            writer.write_table(table)
        return dest

    def to_sqlite(self, db_path: str | Path) -> Path:
        """Persist neurons, edges, and provenance into an indexed SQLite database."""
        dest = Path(db_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(dest)) as conn:
            self.neurons.to_sql("neurons", conn, if_exists="replace", index=False)
            c_coo = self.chemical_adjacency.tocoo()
            e_coo = self.electrical_adjacency.tocoo()
            edges_df = pd.DataFrame(
                {
                    "pre_idx": np.concatenate([c_coo.row, e_coo.row]).astype(np.int64),
                    "post_idx": np.concatenate([c_coo.col, e_coo.col]).astype(np.int64),
                    "weight": np.concatenate([c_coo.data, e_coo.data]).astype(np.float64),
                    "synapse_kind": (["chemical"] * c_coo.nnz) + (["electrical"] * e_coo.nnz),
                }
            )
            edges_df.to_sql("edges", conn, if_exists="replace", index=False)
            conn.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
            conn.execute(
                "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
                ("provenance", json.dumps(self.provenance.to_dict())),
            )
        return dest

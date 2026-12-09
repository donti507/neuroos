"""Generic lab circuit loading, validation, and cross-connectome neuron matching."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

SUPPORTED_TABLE_SUFFIXES = {".csv", ".parquet", ".pq"}
REQUIRED_EDGE_COLUMNS = ("pre", "post", "weight")


@dataclass(frozen=True)
class CircuitData:
    """Validated generic connectome circuit table."""

    edges: pd.DataFrame
    neurons: pd.DataFrame
    name: str = "circuit"

    @property
    def n_neurons(self) -> int:
        return int(self.neurons.shape[0])

    @property
    def n_edges(self) -> int:
        return int(self.edges.shape[0])

    def adjacency_for(self, ordered_ids: list[str]) -> np.ndarray:
        """Build dense N x N weighted adjacency matrix for ordered neuron IDs."""
        n = len(ordered_ids)
        mat = np.zeros((n, n), dtype=np.float64)
        if n == 0 or self.edges.empty:
            return mat
        idx = {nid: i for i, nid in enumerate(ordered_ids)}
        sub = self.edges[self.edges["pre"].isin(idx) & self.edges["post"].isin(idx)]
        for row in sub.itertuples(index=False):
            i = idx[row.pre]
            j = idx[row.post]
            mat[i, j] += float(row.weight)
        return mat


@dataclass(frozen=True)
class NeuronMatchResult:
    """Explicit 1-to-1 neuron correspondence and unmatched neuron report."""

    pairs: list[tuple[str, str]]
    unmatched_a: list[str]
    unmatched_b: list[str]
    method: str

    @property
    def n_matched(self) -> int:
        return len(self.pairs)


def _read_table(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Table file not found: {path}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_TABLE_SUFFIXES:
        raise ValueError(
            f"Unsupported file format {suffix!r} for {path}; expected one of {sorted(SUPPORTED_TABLE_SUFFIXES)}"
        )
    if suffix == ".csv":
        return pd.read_csv(path, dtype={"pre": str, "post": str, "id": str, "a_id": str, "b_id": str})
    return pd.read_parquet(path)


def _normalize_id_series(series: pd.Series, column_name: str) -> pd.Series:
    if series.isna().any():
        raise ValueError(f"Column {column_name!r} contains missing/null values")
    out = series.astype(str).str.strip()
    if (out == "").any():
        raise ValueError(f"Column {column_name!r} contains empty string identifiers")
    return out


def load_circuit(
    edges_path: str | Path,
    neurons_path: str | Path | None = None,
    *,
    name: str | None = None,
) -> CircuitData:
    """Load and validate a circuit from CSV/Parquet edges and optional neurons table."""
    epath = Path(edges_path)
    edges_raw = _read_table(epath)

    missing_cols = [c for c in REQUIRED_EDGE_COLUMNS if c not in edges_raw.columns]
    if missing_cols:
        raise KeyError(f"Missing required edge columns {missing_cols} in {epath}")
    if edges_raw.empty:
        raise ValueError(f"Edges table is empty: {epath}")

    edges = pd.DataFrame()
    edges["pre"] = _normalize_id_series(edges_raw["pre"], "pre")
    edges["post"] = _normalize_id_series(edges_raw["post"], "post")

    try:
        weights = pd.to_numeric(edges_raw["weight"], errors="raise").astype(np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Column 'weight' in {epath} must be numeric") from exc
    if not np.all(np.isfinite(weights.to_numpy())):
        raise ValueError(f"Column 'weight' in {epath} contains non-finite values")
    edges["weight"] = weights

    if "sign" in edges_raw.columns:
        try:
            signs = pd.to_numeric(edges_raw["sign"], errors="raise").astype(np.float64)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Column 'sign' in {epath} must be numeric") from exc
        valid_signs = np.isin(signs.to_numpy(), [-1.0, 1.0])
        if not np.all(valid_signs):
            raise ValueError(f"Column 'sign' in {epath} must only contain -1 or +1")
        edges["sign"] = signs

    if "neurotransmitter" in edges_raw.columns:
        edges["neurotransmitter"] = edges_raw["neurotransmitter"].fillna("").astype(str).str.strip()

    edge_node_ids = sorted(set(edges["pre"]).union(set(edges["post"])))

    if neurons_path is not None:
        npath = Path(neurons_path)
        neurons_raw = _read_table(npath)
        if "id" not in neurons_raw.columns:
            raise KeyError(f"Missing required neuron column 'id' in {npath}")
        neurons = pd.DataFrame()
        neurons["id"] = _normalize_id_series(neurons_raw["id"], "id")
        if neurons["id"].duplicated().any():
            dups = neurons.loc[neurons["id"].duplicated(), "id"].tolist()[:5]
            raise ValueError(f"Duplicate neuron IDs in {npath}: {dups}")
        neurons["type"] = (
            neurons_raw["type"].fillna("").astype(str).str.strip()
            if "type" in neurons_raw.columns
            else ""
        )
        neurons["instance"] = (
            neurons_raw["instance"].fillna("").astype(str).str.strip()
            if "instance" in neurons_raw.columns
            else ""
        )
        known = set(neurons["id"])
        missing_in_neurons = [nid for nid in edge_node_ids if nid not in known]
        if missing_in_neurons:
            extra = pd.DataFrame(
                {
                    "id": missing_in_neurons,
                    "type": [""] * len(missing_in_neurons),
                    "instance": [""] * len(missing_in_neurons),
                }
            )
            neurons = pd.concat([neurons, extra], ignore_index=True)
    else:
        neurons = pd.DataFrame(
            {
                "id": edge_node_ids,
                "type": [""] * len(edge_node_ids),
                "instance": [""] * len(edge_node_ids),
            }
        )

    neurons = neurons.sort_values("id", kind="mergesort").reset_index(drop=True)
    circuit_name = name if name is not None else epath.stem
    return CircuitData(edges=edges, neurons=neurons, name=circuit_name)


def _load_explicit_map(map_path: str | Path) -> list[tuple[str, str]]:
    mpath = Path(map_path)
    df = _read_table(mpath)
    if {"a_id", "b_id"}.issubset(df.columns):
        col_a, col_b = "a_id", "b_id"
    elif {"id_a", "id_b"}.issubset(df.columns):
        col_a, col_b = "id_a", "id_b"
    elif {"source_id", "target_id"}.issubset(df.columns):
        col_a, col_b = "source_id", "target_id"
    else:
        raise KeyError(
            f"Mapping file {mpath} must contain columns ('a_id', 'b_id'), ('id_a', 'id_b'), or ('source_id', 'target_id')"
        )
    a_ids = _normalize_id_series(df[col_a], col_a)
    b_ids = _normalize_id_series(df[col_b], col_b)
    if a_ids.duplicated().any():
        raise ValueError(f"Mapping file {mpath} contains duplicate source IDs in {col_a!r}")
    if b_ids.duplicated().any():
        raise ValueError(f"Mapping file {mpath} contains duplicate target IDs in {col_b!r}")
    return list(zip(a_ids.tolist(), b_ids.tolist()))


def match_neurons(
    circuit_a: CircuitData,
    circuit_b: CircuitData,
    *,
    map_path: str | Path | None = None,
    by: Literal["auto", "id", "type_instance"] = "auto",
) -> NeuronMatchResult:
    """Match neurons between two circuits by explicit map, ID, or type+instance."""
    ids_a = circuit_a.neurons["id"].tolist()
    ids_b = circuit_b.neurons["id"].tolist()
    set_a = set(ids_a)
    set_b = set(ids_b)

    if map_path is not None:
        raw_pairs = _load_explicit_map(map_path)
        for a_id, b_id in raw_pairs:
            if a_id not in set_a:
                raise KeyError(f"Mapped neuron {a_id!r} not found in circuit A ({circuit_a.name})")
            if b_id not in set_b:
                raise KeyError(f"Mapped neuron {b_id!r} not found in circuit B ({circuit_b.name})")
        matched_a = {a for a, _ in raw_pairs}
        matched_b = {b for _, b in raw_pairs}
        return NeuronMatchResult(
            pairs=raw_pairs,
            unmatched_a=sorted(set_a - matched_a),
            unmatched_b=sorted(set_b - matched_b),
            method="map",
        )

    if by not in {"auto", "id", "type_instance"}:
        raise ValueError(f"Unsupported matching mode {by!r}; expected 'auto', 'id', or 'type_instance'")

    mode = by
    if mode == "auto":
        if set_a & set_b:
            mode = "id"
        else:
            has_ti_a = (circuit_a.neurons["type"] != "").any()
            has_ti_b = (circuit_b.neurons["type"] != "").any()
            mode = "type_instance" if (has_ti_a and has_ti_b) else "id"

    if mode == "id":
        common = sorted(set_a & set_b)
        pairs = [(nid, nid) for nid in common]
        matched_set = set(common)
        return NeuronMatchResult(
            pairs=pairs,
            unmatched_a=sorted(set_a - matched_set),
            unmatched_b=sorted(set_b - matched_set),
            method="id",
        )

    # mode == "type_instance": only match 1-to-1 where (type, instance) is non-empty and unique in both
    ti_a: dict[tuple[str, str], list[str]] = {}
    for row in circuit_a.neurons.itertuples(index=False):
        if row.type:
            ti_a.setdefault((row.type, row.instance), []).append(row.id)
    ti_b: dict[tuple[str, str], list[str]] = {}
    for row in circuit_b.neurons.itertuples(index=False):
        if row.type:
            ti_b.setdefault((row.type, row.instance), []).append(row.id)

    pairs: list[tuple[str, str]] = []
    matched_a: set[str] = set()
    matched_b: set[str] = set()
    for key in sorted(set(ti_a) & set(ti_b)):
        if len(ti_a[key]) == 1 and len(ti_b[key]) == 1:
            a_id = ti_a[key][0]
            b_id = ti_b[key][0]
            pairs.append((a_id, b_id))
            matched_a.add(a_id)
            matched_b.add(b_id)

    return NeuronMatchResult(
        pairs=pairs,
        unmatched_a=sorted(set_a - matched_a),
        unmatched_b=sorted(set_b - matched_b),
        method="type_instance",
    )

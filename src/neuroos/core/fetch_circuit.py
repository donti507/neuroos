"""Fetch user-selected subcircuits from neuPrint or local FlyWire files."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd

NEUPRINT_DEFAULT_SERVER = "neuprint.janelia.org"
KNOWN_NEUPRINT_DATASETS = ("male-cns:v1.0", "hemibrain:v1.2.1", "manc")
FLYWIRE_SUPPORTED_SUFFIXES = {".feather", ".csv", ".parquet", ".pq"}


def _pick_column(columns: pd.Index, candidates: tuple[str, ...], label: str) -> str:
    for c in candidates:
        if c in columns:
            return c
    raise KeyError(f"Missing required {label} column; expected one of {list(candidates)}")


def _fetch_from_neuprint(
    *,
    dataset: str,
    types_pattern: str,
    out_dir: Path,
    server: str = NEUPRINT_DEFAULT_SERVER,
) -> dict[str, Any]:
    if not dataset or not dataset.strip():
        raise ValueError("dataset must be a non-empty string (e.g. 'male-cns:v1.0', 'hemibrain:v1.2.1', 'manc')")
    if not types_pattern or not types_pattern.strip():
        raise ValueError("types must be a non-empty regex pattern (e.g. 'MBON.*')")

    token = os.environ.get("NEUPRINT_APPLICATION_CREDENTIALS", "").strip()
    if not token:
        raise PermissionError(
            "NEUPRINT_APPLICATION_CREDENTIALS environment variable is not set"
        )

    try:
        import neuprint  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "neuprint-python is required for --source neuprint. "
            "Install with: pip install neuroos[connectome]"
        ) from exc

    client = neuprint.Client(server, dataset=dataset, token=token)
    criteria = neuprint.NeuronCriteria(type=types_pattern, regex=True)
    neuron_df, conn_df = neuprint.fetch_adjacencies(criteria, criteria, client=client)

    neurons = pd.DataFrame()
    if neuron_df is not None and not neuron_df.empty:
        id_col = _pick_column(neuron_df.columns, ("bodyId", "id"), "neuron id")
        neurons["id"] = neuron_df[id_col].astype(str)
        neurons["type"] = (
            neuron_df["type"].fillna("").astype(str)
            if "type" in neuron_df.columns
            else ""
        )
        neurons["instance"] = (
            neuron_df["instance"].fillna("").astype(str)
            if "instance" in neuron_df.columns
            else ""
        )
        neurons = neurons.drop_duplicates(subset=["id"]).sort_values("id").reset_index(drop=True)
    else:
        neurons = pd.DataFrame(columns=["id", "type", "instance"])

    edges = pd.DataFrame(columns=["pre", "post", "weight"])
    if conn_df is not None and not conn_df.empty:
        pre_col = _pick_column(conn_df.columns, ("bodyId_pre", "pre"), "pre")
        post_col = _pick_column(conn_df.columns, ("bodyId_post", "post"), "post")
        w_col = _pick_column(conn_df.columns, ("weight",), "weight")
        grouped = (
            conn_df.assign(
                pre=conn_df[pre_col].astype(str),
                post=conn_df[post_col].astype(str),
                weight=pd.to_numeric(conn_df[w_col], errors="raise").astype(float),
            )
            .groupby(["pre", "post"], as_index=False)["weight"]
            .sum()
        )
        edges = grouped[["pre", "post", "weight"]]

    out_dir.mkdir(parents=True, exist_ok=True)
    edges_path = out_dir / "edges.csv"
    neurons_path = out_dir / "neurons.csv"
    edges.to_csv(edges_path, index=False)
    neurons.to_csv(neurons_path, index=False)

    meta = {
        "source": "neuprint",
        "server": server,
        "dataset": dataset,
        "types": types_pattern,
        "n_neurons": int(neurons.shape[0]),
        "n_edges": int(edges.shape[0]),
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def _fetch_from_flywire_file(
    *,
    file_path: Path,
    out_dir: Path,
    types_pattern: str | None = None,
) -> dict[str, Any]:
    if not file_path.exists():
        raise FileNotFoundError(f"FlyWire file not found: {file_path}")
    suffix = file_path.suffix.lower()
    if suffix not in FLYWIRE_SUPPORTED_SUFFIXES:
        raise ValueError(
            f"Unsupported FlyWire file format {suffix!r}; expected one of {sorted(FLYWIRE_SUPPORTED_SUFFIXES)}"
        )

    if suffix == ".feather":
        df = pd.read_feather(file_path)
    elif suffix == ".csv":
        df = pd.read_csv(file_path)
    else:
        df = pd.read_parquet(file_path)

    if df.empty:
        raise ValueError(f"FlyWire edge table is empty: {file_path}")

    pre_col = _pick_column(df.columns, ("pre", "pre_pt_root_id", "pre_root_id"), "pre")
    post_col = _pick_column(df.columns, ("post", "post_pt_root_id", "post_root_id"), "post")
    w_col = _pick_column(df.columns, ("weight", "syn_count", "size"), "weight")

    edges = pd.DataFrame()
    edges["pre"] = df[pre_col].astype(str)
    edges["post"] = df[post_col].astype(str)
    edges["weight"] = pd.to_numeric(df[w_col], errors="raise").astype(float)

    nt_col = next((c for c in ("neurotransmitter", "nt_type") if c in df.columns), None)
    if nt_col is not None:
        edges["neurotransmitter"] = df[nt_col].fillna("").astype(str)

    # Extract optional neuron type metadata if present in the table
    node_types: dict[str, str] = {}
    if "pre_type" in df.columns:
        for pid, ptype in zip(edges["pre"], df["pre_type"].fillna("").astype(str)):
            if ptype and pid not in node_types:
                node_types[pid] = ptype
    if "post_type" in df.columns:
        for pid, ptype in zip(edges["post"], df["post_type"].fillna("").astype(str)):
            if ptype and pid not in node_types:
                node_types[pid] = ptype

    if types_pattern is not None and node_types:
        pat = re.compile(types_pattern)
        keep_ids = {nid for nid, t in node_types.items() if pat.search(t)}
        edges = edges[edges["pre"].isin(keep_ids) & edges["post"].isin(keep_ids)].reset_index(drop=True)

    group_cols = ["pre", "post"] + (["neurotransmitter"] if "neurotransmitter" in edges.columns else [])
    edges = edges.groupby(group_cols, as_index=False)["weight"].sum()

    all_ids = sorted(set(edges["pre"]).union(set(edges["post"])))
    neurons = pd.DataFrame(
        {
            "id": all_ids,
            "type": [node_types.get(nid, "") for nid in all_ids],
            "instance": [""] * len(all_ids),
        }
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    edges.to_csv(out_dir / "edges.csv", index=False)
    neurons.to_csv(out_dir / "neurons.csv", index=False)

    meta = {
        "source": "flywire-file",
        "file": str(file_path),
        "types": types_pattern,
        "n_neurons": int(neurons.shape[0]),
        "n_edges": int(edges.shape[0]),
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def fetch_circuit(
    *,
    source: str,
    out_dir: str | Path,
    dataset: str | None = None,
    types: str | None = None,
    file_path: str | Path | None = None,
    server: str = NEUPRINT_DEFAULT_SERVER,
) -> dict[str, Any]:
    """Fetch a circuit from neuPrint or a local FlyWire file and save edges.csv + neurons.csv."""
    dest = Path(out_dir)
    if source == "neuprint":
        if dataset is None:
            raise ValueError("--dataset is required when --source neuprint")
        if types is None:
            raise ValueError("--types is required when --source neuprint")
        return _fetch_from_neuprint(
            dataset=dataset,
            types_pattern=types,
            out_dir=dest,
            server=server,
        )
    if source == "flywire-file":
        if file_path is None:
            raise ValueError("--file is required when --source flywire-file")
        return _fetch_from_flywire_file(
            file_path=Path(file_path),
            out_dir=dest,
            types_pattern=types,
        )
    raise ValueError(f"Unsupported circuit source {source!r}; expected 'neuprint' or 'flywire-file'")

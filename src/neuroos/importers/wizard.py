"""Scientific dataset validation and import wizard for connectivity, metadata, SWC, meshes, and NWB."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import numpy as np

SUPPORTED_FORMATS: dict[str, dict[str, Any]] = {
    "connectivity_csv": {"tier": "supported", "description": "Edge-list CSV (pre_id,post_id,weight) or square numeric matrix CSV"},
    "connectivity_json": {"tier": "supported", "description": "JSON adjacency matrix or edge list with units & provenance"},
    "neuron_metadata_csv": {"tier": "supported", "description": "CSV with bodyId/id, type, and optional nt_sign (+1/-1)"},
    "swc_skeleton": {"tier": "supported", "description": "Standard 7-column SWC morphology (n T x y z R parent) in micrometers"},
    "mesh_obj": {"tier": "supported", "description": "Wavefront .obj triangle surface mesh with explicit coordinate_space"},
    "connectivity_parquet": {"tier": "experimental_adapter", "description": "Parquet connectivity table (requires pyarrow)"},
    "nwb_recording": {"tier": "experimental_adapter", "description": "Neurodata Without Borders .nwb (requires pynwb)"},
}


def validate_import_payload(
    *,
    format_kind: str,
    content: str,
    dataset_name: str,
    coordinate_space: str = "FAFB14",
    units: str = "micrometers",
    provenance_source: str = "user_upload",
) -> dict[str, Any]:
    """Validate scientific dataset payload without fabricating missing fields."""
    if format_kind not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported import format: {format_kind!r}")
    fmt_info = SUPPORTED_FORMATS[format_kind]
    errors: list[str] = []
    warnings: list[str] = []
    summary: dict[str, Any] = {
        "dataset_name": dataset_name,
        "format_kind": format_kind,
        "support_tier": fmt_info["tier"],
        "coordinate_space": coordinate_space,
        "units": units,
        "provenance_source": provenance_source,
    }

    if fmt_info["tier"] == "experimental_adapter":
        pkg = "pyarrow" if format_kind == "connectivity_parquet" else "pynwb"
        warnings.append(
            f"{format_kind} is an experimental adapter requiring `{pkg}` in the runtime environment; "
            "no synthetic substitute is generated."
        )
        return {"valid": False, "errors": [f"Experimental adapter `{pkg}` not installed for {format_kind}."], "warnings": warnings, "summary": summary}

    text = content.strip()
    if not text:
        return {"valid": False, "errors": ["Empty payload"], "warnings": warnings, "summary": summary}

    if format_kind == "connectivity_csv":
        rows = list(csv.reader(io.StringIO(text)))
        if len(rows) < 2:
            errors.append("CSV must contain a header and at least one row")
        else:
            header = [h.strip().lower() for h in rows[0]]
            if {"pre_id", "post_id", "weight"}.issubset(set(header)):
                ip, iq, iw = header.index("pre_id"), header.index("post_id"), header.index("weight")
                weights = []
                for idx, r in enumerate(rows[1:], start=2):
                    if len(r) <= max(ip, iq, iw):
                        errors.append(f"Row {idx} truncated")
                        break
                    w = float(r[iw])
                    if not np.isfinite(w):
                        errors.append(f"Row {idx} has non-finite weight")
                        break
                    weights.append(w)
                summary["n_edges"] = len(weights)
                summary["schema_mode"] = "edge_list"
            else:
                mat = np.array([[float(x) for x in r] for r in rows[1:]], dtype=np.float64)
                if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
                    errors.append(f"Matrix CSV must be square or have pre_id,post_id,weight columns; got {mat.shape}")
                elif not np.all(np.isfinite(mat)):
                    errors.append("Matrix contains NaN/Inf")
                summary["shape"] = list(mat.shape)
                summary["schema_mode"] = "adjacency_matrix"

    elif format_kind == "connectivity_json":
        obj = json.loads(text)
        if isinstance(obj, dict) and "matrix" in obj:
            mat = np.asarray(obj["matrix"], dtype=np.float64)
            if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
                errors.append("JSON 'matrix' must be square 2D array")
            summary["shape"] = list(mat.shape)
        elif isinstance(obj, dict) and "edges" in obj:
            summary["n_edges"] = len(obj["edges"])
        else:
            errors.append("JSON must contain 'matrix' or 'edges'")

    elif format_kind == "neuron_metadata_csv":
        rows = list(csv.DictReader(io.StringIO(text)))
        if not rows:
            errors.append("No neuron metadata rows found")
        else:
            cols = set(rows[0].keys())
            if not ({"bodyId", "type"}.issubset(cols) or {"id", "type"}.issubset(cols)):
                errors.append("Metadata CSV must include ('bodyId' or 'id') and 'type'")
            summary["n_neurons"] = len(rows)

    elif format_kind == "swc_skeleton":
        nodes = 0
        roots = 0
        for line_no, line in enumerate(text.splitlines(), start=1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if len(parts) < 7:
                errors.append(f"SWC line {line_no} has {len(parts)} columns (expected 7)")
                break
            coords = [float(parts[2]), float(parts[3]), float(parts[4]), float(parts[5])]
            if not all(np.isfinite(coords)):
                errors.append(f"SWC line {line_no} has non-finite coordinates")
                break
            if int(parts[6]) == -1:
                roots += 1
            nodes += 1
        if nodes == 0:
            errors.append("No SWC nodes parsed")
        summary["n_nodes"] = nodes
        summary["n_roots"] = roots

    elif format_kind == "mesh_obj":
        n_v = 0
        n_f = 0
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("v "):
                n_v += 1
            elif s.startswith("f "):
                n_f += 1
        if n_v == 0 or n_f == 0:
            errors.append("Wavefront OBJ must contain at least one vertex ('v ') and one face ('f ')")
        summary["vertex_count"] = n_v
        summary["face_count"] = n_f

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": summary,
    }

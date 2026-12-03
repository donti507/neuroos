"""CTSK0001 binary skeleton bundle parser, validator, and manifest reader."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any

import numpy as np

CTSK_MAGIC = b"CTSK0001"


def anatomy_dir(references_dir: str | Path) -> Path:
    return Path(references_dir) / "connectometwin" / "connectometwin" / "web" / "data" / "anatomy"


def load_anatomy_manifest(references_dir: str | Path) -> dict[str, Any]:
    path = anatomy_dir(references_dir) / "manifest.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing anatomy manifest: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def get_ctsk_path(references_dir: str | Path, lod: str = "full") -> Path:
    if lod not in {"full", "overview"}:
        raise ValueError(f"lod must be 'full' or 'overview', got {lod!r}")
    name = "flywire-783.ctsk" if lod == "full" else "flywire-783-overview.ctsk"
    path = anatomy_dir(references_dir) / name
    if not path.exists():
        raise FileNotFoundError(f"Missing CTSK0001 bundle: {path}")
    return path


def parse_ctsk_bundle(
    source: str | Path | bytes,
    *,
    expected_sha256: str | None = None,
    expected_neurons: int | None = None,
) -> dict[str, Any]:
    """Parse and validate a CTSK0001 binary skeleton bundle without modifying data."""
    data = Path(source).read_bytes() if isinstance(source, (str, Path)) else bytes(source)
    if len(data) < 8 or data[:8] != CTSK_MAGIC:
        raise ValueError("Invalid CTSK0001 magic header")

    sha = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and sha != expected_sha256:
        raise ValueError(f"CTSK0001 SHA-256 mismatch: {sha} != {expected_sha256}")

    offset = 8
    total_verts = 0
    total_edges = 0
    neurons: list[dict[str, int]] = []
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError(f"Truncated neuron header at byte {offset}")
        n_verts, n_edges = struct.unpack_from("<II", data, offset)
        offset += 8
        coord_bytes = n_verts * 3 * 4
        edge_bytes = n_edges * 2 * 4
        if offset + coord_bytes + edge_bytes > len(data):
            raise ValueError(f"Truncated neuron payload at byte {offset}")

        coords = np.frombuffer(data, dtype="<f4", count=n_verts * 3, offset=offset)
        if not np.isfinite(coords).all():
            raise ValueError("Non-finite coordinates in CTSK0001 bundle")
        offset += coord_bytes

        edges = np.frombuffer(data, dtype="<u4", count=n_edges * 2, offset=offset).reshape(-1, 2)
        if n_edges > 0 and (edges.max() >= n_verts or np.any(edges[:, 0] == edges[:, 1])):
            raise ValueError("Out-of-bounds or self-loop edge index in CTSK0001 bundle")
        offset += edge_bytes

        total_verts += n_verts
        total_edges += n_edges
        neurons.append({"n_verts": n_verts, "n_edges": n_edges})

    if expected_neurons is not None and len(neurons) != expected_neurons:
        raise ValueError(f"Neuron count mismatch: {len(neurons)} != {expected_neurons}")

    return {
        "magic": CTSK_MAGIC.decode("ascii"),
        "sha256": sha,
        "byte_size": len(data),
        "n_neurons": len(neurons),
        "total_vertices": total_verts,
        "total_segments": total_edges,
    }

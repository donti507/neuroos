"""Resumable dataset acquisition, offline C. elegans import, and DOI/license manifest (Phase 5L Section 2)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import httpx

from neuroos.multispecies.adapters import CElegansAdapter
from neuroos.multispecies.large_data import DatasetCacheManager, verify_sha256
from neuroos.multispecies.registry import SPECIES_DATASET_REGISTRY

DATASET_ACQUISITION_MANIFEST: list[dict[str, Any]] = [
    {
        "dataset_id": prov.dataset_id,
        "species": prov.species,
        "version": prov.reconstruction_version,
        "modality": prov.modality.value,
        "coordinate_system": prov.coordinate_system,
        "coordinate_units": prov.coordinate_units,
        "source_url": prov.source_url,
        "license": prov.license,
        "commercial_use": "Permitted with attribution" if "CC BY" in prov.license or "MIT" in prov.license else "Check Allen Institute / provider terms",
        "citation": prov.citation,
        "completeness_fraction": prov.completeness_fraction,
    }
    for prov in SPECIES_DATASET_REGISTRY.values()
]


def resumable_download_with_checksum(
    url: str,
    dest_path: str | Path,
    *,
    expected_sha256: str | None = None,
    budget_mgr: DatasetCacheManager | None = None,
    estimated_size_mb: float = 1.0,
    authorized: bool = False,
    transport: httpx.BaseTransport | None = None,
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    """Download a dataset file with HTTP Range resume, budget check, and SHA-256 verification."""
    if budget_mgr is not None:
        budget_mgr.check_download_authorization(estimated_size_mb=estimated_size_mb, authorized=authorized)

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    existing_bytes = part.stat().st_size if part.exists() else 0

    headers = {"Range": f"bytes={existing_bytes}-"} if existing_bytes > 0 else {}
    with httpx.Client(transport=transport, trust_env=False, timeout=timeout_s) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code not in (200, 206):
            raise RuntimeError(f"Download failed with HTTP {resp.status_code} for {url}")
        mode = "ab" if resp.status_code == 206 and existing_bytes > 0 else "wb"
        with part.open(mode) as fh:
            fh.write(resp.content)

    part.replace(dest)
    sha_actual = hashlib.sha256(dest.read_bytes()).hexdigest().lower()
    if expected_sha256 is not None:
        chk = verify_sha256(dest, expected_sha256)
        if not chk["matches"]:
            raise ValueError(f"Checksum mismatch for {dest}: {chk['actual_sha256']} != {chk['expected_sha256']}")

    return {
        "dest_path": str(dest),
        "bytes_total": dest.stat().st_size,
        "resumed_from_bytes": existing_bytes,
        "sha256": sha_actual,
        "checksum_verified": expected_sha256 is not None,
    }


def import_celegans_offline_bundle(
    neurons_csv: str | Path,
    edges_csv: str | Path,
    *,
    dataset_id: str = "celegans_cook2019_hermaphrodite",
    dest_root: str | Path = "data/species/c_elegans",
) -> dict[str, Any]:
    """Validate and stage an offline researcher-supplied C. elegans dataset into NeuroOS."""
    src_n = Path(neurons_csv)
    src_e = Path(edges_csv)
    if not src_n.exists() or not src_e.exists():
        raise FileNotFoundError(f"Offline C. elegans files not found: {src_n}, {src_e}")

    ds_dir = Path(dest_root) / dataset_id
    ds_dir.mkdir(parents=True, exist_ok=True)
    (ds_dir / "neurons.csv").write_bytes(src_n.read_bytes())
    (ds_dir / "edges.csv").write_bytes(src_e.read_bytes())

    uc = CElegansAdapter(dest_root).load_universal(dataset_id)
    integrity = uc.validate_integrity()
    manifest = {
        "dataset_id": dataset_id,
        "provenance": uc.provenance.to_dict(),
        "integrity": integrity,
        "neurons_sha256": hashlib.sha256((ds_dir / "neurons.csv").read_bytes()).hexdigest(),
        "edges_sha256": hashlib.sha256((ds_dir / "edges.csv").read_bytes()).hexdigest(),
    }
    (ds_dir / "import_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest

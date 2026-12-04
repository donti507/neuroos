"""Large-data engineering utilities: chunked ingestion, mmap arrays, cache & checksums (Phase 5I Track N)."""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ResourceBudgetConfig:
    """Configurable workstation resource limits (default calibrated for RTX 5070 8GB + 24GB RAM)."""

    max_ram_mb: float = 16384.0
    max_vram_mb: float = 6144.0
    max_disk_cache_mb: float = 20480.0
    require_auth_above_mb: float = 500.0


def verify_sha256(path: str | Path, expected_sha256: str) -> dict[str, Any]:
    """Verify SHA-256 checksum of a local file using 1 MiB streaming chunks."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Cannot checksum missing file: {p}")
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    actual = h.hexdigest().lower()
    expected = expected_sha256.strip().lower()
    return {
        "path": str(p),
        "actual_sha256": actual,
        "expected_sha256": expected,
        "matches": actual == expected,
    }


def stream_tabular_chunks(
    path: str | Path,
    *,
    chunksize: int = 10_000,
) -> Iterator[pd.DataFrame]:
    """Stream CSV/TSV files in bounded chunks without loading multi-GB tables into RAM."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Missing tabular file: {p}")
    sep = "\t" if p.suffix.lower() == ".tsv" else ","
    for chunk in pd.read_csv(p, sep=sep, chunksize=chunksize):
        yield chunk


def save_mmap_array(path: str | Path, arr: np.ndarray) -> Path:
    """Save a NumPy array as a standard .npy file suitable for np.load(..., mmap_mode='r')."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.save(p, np.asarray(arr), allow_pickle=False)
    return p


def load_mmap_array(path: str | Path, *, mode: str = "r") -> np.ndarray:
    """Open a .npy array via memory mapping without copying into RAM."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Missing mmap array: {p}")
    return np.load(p, mmap_mode=mode, allow_pickle=False)


class DatasetCacheManager:
    """Persistent local dataset cache with disk-space estimation, budget checks, and manifests."""

    def __init__(
        self,
        cache_root: str | Path,
        *,
        budget: ResourceBudgetConfig | None = None,
    ) -> None:
        self.cache_root = Path(cache_root)
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.budget = budget or ResourceBudgetConfig()
        self.manifest_path = self.cache_root / "cache_manifest.json"

    def estimate_disk_space_mb(self) -> dict[str, float]:
        usage = shutil.disk_usage(self.cache_root)
        cache_bytes = sum(f.stat().st_size for f in self.cache_root.rglob("*") if f.is_file())
        return {
            "free_disk_mb": round(usage.free / (1024 * 1024), 2),
            "total_disk_mb": round(usage.total / (1024 * 1024), 2),
            "cache_used_mb": round(cache_bytes / (1024 * 1024), 3),
            "max_disk_cache_mb": self.budget.max_disk_cache_mb,
        }

    def check_download_authorization(
        self,
        *,
        estimated_size_mb: float,
        authorized: bool = False,
    ) -> dict[str, Any]:
        """Enforce explicit user authorization before downloading large datasets."""
        disk = self.estimate_disk_space_mb()
        if estimated_size_mb > disk["free_disk_mb"]:
            raise RuntimeError(
                f"Insufficient disk space: need {estimated_size_mb:.1f} MB, only {disk['free_disk_mb']:.1f} MB free."
            )
        if estimated_size_mb > self.budget.require_auth_above_mb and not authorized:
            raise PermissionError(
                f"Download of {estimated_size_mb:.1f} MB exceeds {self.budget.require_auth_above_mb:.1f} MB "
                "budget threshold and requires explicit authorization."
            )
        return {
            "authorized": True,
            "estimated_size_mb": estimated_size_mb,
            "free_disk_mb": disk["free_disk_mb"],
        }

    def record_manifest_entry(
        self,
        dataset_id: str,
        *,
        file_path: str | Path,
        sha256: str,
        source_url: str,
        license_name: str,
    ) -> dict[str, Any]:
        manifest: dict[str, Any] = {}
        if self.manifest_path.exists():
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        p = Path(file_path)
        manifest[dataset_id] = {
            "file_path": str(p),
            "size_bytes": p.stat().st_size if p.exists() else 0,
            "sha256": sha256,
            "source_url": source_url,
            "license": license_name,
        }
        self.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest[dataset_id]

    def diagnose_availability(self, dataset_paths: dict[str, Path]) -> dict[str, Any]:
        """Report availability and integrity of configured local dataset paths."""
        disk = self.estimate_disk_space_mb()
        entries: dict[str, dict[str, Any]] = {}
        for ds_id, path in dataset_paths.items():
            exists = path.exists()
            size_mb = 0.0
            if exists:
                if path.is_file():
                    size_mb = path.stat().st_size / (1024 * 1024)
                else:
                    size_mb = sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024)
            entries[ds_id] = {
                "available": exists,
                "path": str(path),
                "size_mb": round(size_mb, 3),
            }
        return {
            "budget": asdict(self.budget),
            "disk": disk,
            "datasets": entries,
        }

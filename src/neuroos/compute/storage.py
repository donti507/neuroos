"""NeuroStorage content-addressed scientific storage, deduplication, and multi-format export (Track K)."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.ipc as pa_ipc


class ScientificStorageManager:
    """Content-addressed artifact store with deduplication, quotas, and format export."""

    def __init__(self, storage_root: str | Path, *, quota_mb: float = 10240.0) -> None:
        self.storage_root = Path(storage_root)
        self.blobs_dir = self.storage_root / "blobs"
        self.exports_dir = self.storage_root / "exports"
        self.blobs_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self.quota_mb = quota_mb

    def store_content_addressed(self, data: bytes) -> dict[str, Any]:
        sha = hashlib.sha256(data).hexdigest()
        blob_path = self.blobs_dir / sha
        deduplicated = blob_path.exists()
        if not deduplicated:
            blob_path.write_bytes(data)
        return {"sha256": sha, "size_bytes": len(data), "deduplicated": deduplicated, "path": str(blob_path)}

    def export_table(self, df: pd.DataFrame, *, name: str, fmt: str) -> Path:
        safe_name = Path(name).name
        if fmt == "csv":
            out = self.exports_dir / f"{safe_name}.csv"
            df.to_csv(out, index=False)
        elif fmt == "json":
            out = self.exports_dir / f"{safe_name}.json"
            df.to_json(out, orient="records", indent=2)
        elif fmt == "parquet":
            out = self.exports_dir / f"{safe_name}.parquet"
            df.to_parquet(out, index=False)
        elif fmt == "arrow":
            out = self.exports_dir / f"{safe_name}.arrow"
            tbl = pa.Table.from_pandas(df, preserve_index=False)
            with pa_ipc.new_file(str(out), tbl.schema) as writer:
                writer.write_table(tbl)
        elif fmt == "npz":
            out = self.exports_dir / f"{safe_name}.npz"
            np.savez_compressed(out, **{col: df[col].to_numpy() for col in df.columns})
        else:
            raise ValueError(f"Unsupported export format {fmt!r}")
        return out

    def storage_stats(self) -> dict[str, Any]:
        blob_bytes = sum(f.stat().st_size for f in self.blobs_dir.rglob("*") if f.is_file())
        export_bytes = sum(f.stat().st_size for f in self.exports_dir.rglob("*") if f.is_file())
        disk = shutil.disk_usage(self.storage_root)
        return {
            "n_blobs": sum(1 for f in self.blobs_dir.iterdir() if f.is_file()),
            "blobs_mb": round(blob_bytes / (1024 * 1024), 4),
            "exports_mb": round(export_bytes / (1024 * 1024), 4),
            "quota_mb": self.quota_mb,
            "disk_free_gb": round(disk.free / (1024**3), 2),
        }

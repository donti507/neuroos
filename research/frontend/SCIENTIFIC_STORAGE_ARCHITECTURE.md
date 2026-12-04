# Scientific Storage Architecture — NeuroStorage (Phase 5J Track K)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`storage.py`](file:///e:/NeuroOS/src/neuroos/compute/storage.py) (`ScientificStorageManager`)

## Capabilities Verified (`tests/test_phase5j_compute.py`)

- **Content-Addressed Deduplication:** `store_content_addressed` stores blobs by SHA-256 and detects duplicate payloads (`deduplicated: True` on repeat writes).
- **Multi-Format Exports:** `export_table` exports `csv`, `json`, `parquet`, `arrow` (Apache Arrow IPC), and `npz`.
- **Quota & Disk Forecasting:** `storage_stats` reports `n_blobs`, `blobs_mb`, `exports_mb`, `quota_mb`, and `disk_free_gb` via `shutil.disk_usage`.

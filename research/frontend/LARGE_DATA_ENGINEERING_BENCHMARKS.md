# Large-Data Engineering Benchmarks (Phase 5I Track N)

**Epistemic Status:** `EXPLORATORY` (Engineering Verification)  
**Module:** [`large_data.py`](file:///e:/NeuroOS/src/neuroos/multispecies/large_data.py)  
**Target Workstation:** NVIDIA RTX 5070 Laptop GPU (8 GB VRAM), ~24 GB RAM, Windows

## Implemented Controls & Verified Behavior

1. **Workstation Resource Budget (`ResourceBudgetConfig`):** `max_ram_mb=16384.0`, `max_vram_mb=6144.0`, `max_disk_cache_mb=20480.0`, `require_auth_above_mb=500.0`.
2. **Download Authorization Gate (`check_download_authorization`):** Raises `PermissionError` if `estimated_size_mb > require_auth_above_mb` without explicit `authorized=True`, and checks `shutil.disk_usage` free space.
3. **Chunked Tabular Streaming (`stream_tabular_chunks`):** Verified reading 25-row CSV in `[10, 10, 5]` bounded chunks without full-table buffering.
4. **Memory-Mapped Arrays (`save_mmap_array`, `load_mmap_array`):** Zero-copy `.npy` `mmap_mode="r"` verified in `tests/test_phase5i_multispecies.py`.
5. **Streaming SHA-256 Checksums (`verify_sha256`):** 1 MiB chunked SHA-256 verification passed.
6. **Bounded Cortical Extraction:** `MouseCorticalAdapter` and `HumanCorticalAdapter` enforce `max_nodes=5000` by default.

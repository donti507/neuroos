# NeuroOS Phase 5F — GPU Rendering & Query Benchmarks

All measurements below were recorded directly by `scratch/benchmark_phase5f.py` on Windows 11 with headless Microsoft Edge WebGL2 (`1440x900`) and SQLite `wb_index.db`.

## 1. Live WebGL2 Rendering (`FAFB v783` + `EB`, `PB`, `FB` Neuropil Meshes)

| Workload | Segments (`lines`) | Geometries | Textures | Draw Calls | Decode (ms) | Upload (ms) | Total Load (ms) | Measured FPS |
|---|---|---|---|---|---|---|---|---|
| **LOD0 Overview (433 neurons + 3 meshes)** | `130,607` | `5` | `0` | `8` | `28.3` | `6.6` | `513.1` | **`50 fps`** |
| **LOD1 Full (433 neurons + 3 meshes)** | `511,265` | `5` | `0` | `8` | `33.2` | `6.3` | `379.8` | **`59 fps`** |

## 2. Whole-Brain SQLite & Sparse Graph Query Latency

| Benchmark | Rows / Scope | Measured Latency |
|---|---|---|
| `WholeBrainIndex` cold open (`wb_index.db`, 139,255 neurons) | `139,255` | `44.28 ms` |
| `search_neurons(limit=433)` | `433` | `10.20 ms` |
| `search_neurons(limit=1000)` | `1,000` | `248.64 ms` |
| `search_neurons(limit=5000)` | `5,000` | `199.18 ms` |
| `search_neurons(limit=10000)` | `10,000` | `244.78 ms` |
| `CircuitDiscoveryEngine.get_partners("fafb", 0)` | `433 x 433` CSR+CSC | `48.76 ms` |
| `CircuitDiscoveryEngine.find_pathways("fafb", 0, 49, max_hops=3)` | `433 x 433` BFS | `8.89 ms` |

## 3. Storage & Cache Footprint
- `wb_index.db`: `13.68 MB` | `per_neuron_neuropil_count_pre_783.feather`: `16.07 MB`
- `JFRC2NP.surf.fw.zip`: `1.03 MB` | `flywire-783-overview.ctsk`: `2.50 MB` | `flywire-783.ctsk`: `9.76 MB`

*Note: Process RSS telemetry via `ctypes` `GetProcessMemoryInfo` returned `0.0 MB` due to `psapi` struct binding behavior on this host; GPU VRAM bytes are not directly exposed by WebGL2 `WEBGL_debug_renderer_info`.*

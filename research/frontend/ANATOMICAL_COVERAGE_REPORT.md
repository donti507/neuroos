# Anatomical Coverage Report (`ANATOMICAL_COVERAGE_REPORT.md`)

| Dataset | Neurons | Skeletons (Local) | Segments (Full / Overview) | Neuropil Meshes | Synapse 3D Coords | Microscopy | Executable Model |
|---|---|---|---|---|---|---|---|
| `fafb` (FlyWire v783) | 433 | **Yes** (`433/433`, `CTSK0001`) | `511,265` / `130,607` | External (VFB/CAVE) | External (CAVE/Codex) | External | **Yes** (46-case parity) |
| `fafb_buhmann` | 433 | **Yes** (`433/433`, `CTSK0001`) | `511,265` / `130,607` | External | External | External | **Yes** |
| `fafb_unfiltered` | 433 | **Yes** (`433/433`, `CTSK0001`) | `511,265` / `130,607` | External | External | External | **Yes** |
| `mcns` / `mcns_neuprint` / `mcns_v09` | 434 | **No** (`501 NOT_IMPLEMENTED`) | `0` / `0` | External (neuPrint) | External (neuPrint) | External | **Yes** |
| `hemibrain` (v1.2.1) | 409 | **No** (`501 NOT_IMPLEMENTED`) | `0` / `0` | External (neuPrint) | External (neuPrint) | External | **Yes** |
| `banc` / `banc_v626` | 419 | **No** (`501 NOT_IMPLEMENTED`) | `0` / `0` | External (CAVE) | External (CAVE) | External | **Yes** |

**Missing-Data Guard Verified:** Selecting `mcns`, `hemibrain`, or `banc` in the UI clears GPU buffers (`geometries: 0, lines: 0`) and displays an explicit non-substitution banner (`03_missing_mcns_guard.png`).

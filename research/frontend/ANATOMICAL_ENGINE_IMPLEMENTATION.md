# Anatomical Engine Implementation (`ANATOMICAL_ENGINE_IMPLEMENTATION.md`)

**Phase:** 5B  
**Backend Package:** [`src/neuroos/anatomy/`](file:///e:/NeuroOS/src/neuroos/anatomy/__init__.py)  
**Frontend Prototype:** [`frontend/src/`](file:///e:/NeuroOS/frontend/src/main.ts)

---

## 1. Backend Anatomical Engine (`neuroos.anatomy` + FastAPI `/api/v1/anatomy/*`)
- **CTSK0001 Parser & Validator** ([`ctsk.py`](file:///e:/NeuroOS/src/neuroos/anatomy/ctsk.py)): Validates magic header `CTSK0001`, SHA-256 checksums, finite `float32` coordinates in `µm`, non-self/in-bounds `uint32` edge indices, and exact neuron counts (`433`).
- **Registry & FBbt Hierarchy** ([`registry.py`](file:///e:/NeuroOS/src/neuroos/anatomy/registry.py)): Implements `FBBT_REGION_TREE` (`FBbt:00003624` Whole Brain -> `CX` [`EB`, `PB`, `FB`, `NO`], `MB` [`CA`, `PED`, `MB_L`], `AL`, `LH`, `OL`), per-dataset coverage specs (`DATASET_ANATOMY_SPECS`), exact string `bodyId` metadata matching, and provenance extraction.
- **FastAPI Endpoints** ([`app.py`](file:///e:/NeuroOS/src/neuroos/api/app.py)):
  - `GET /api/v1/anatomy/coverage/{version}`
  - `GET /api/v1/anatomy/regions/{version}`
  - `GET /api/v1/anatomy/neurons/{version}`
  - `GET /api/v1/anatomy/manifest/{version}`
  - `GET /api/v1/anatomy/geometry/{version}?lod=full|overview` (streams binary `CTSK0001` with `X-CTSK-SHA256`, `X-CTSK-LOD`, `X-CTSK-Segments`; returns `501 NOT_IMPLEMENTED` for datasets without local skeletons)
  - `GET /api/v1/anatomy/synapses/{version}` (`501 NOT_IMPLEMENTED` until external CAVE/neuPrint adapter is connected)
  - `GET /api/v1/anatomy/provenance/{version}`

## 2. WebGL2 / Three.js Anatomical Renderer Prototype (`frontend/`)
- **Zero-Copy Web Worker** ([`ctskWorker.ts`](file:///e:/NeuroOS/frontend/src/ctskWorker.ts)): Offloads `CTSK0001` binary decoding and shared bounding-box normalization (`scale = 2.4 / maxExtent`) to a dedicated Web Worker, transferring `Float32Array` & `Uint32Array` buffers zero-copy.
- **GPU-Batched Renderer** ([`renderer.ts`](file:///e:/NeuroOS/frontend/src/renderer.ts)):
  - Single `THREE.LineSegments` batch (`DynamicDrawUsage` `Uint8Array` RGBA color buffer) + `THREE.Points` anchor sprites (`2 geometries, 2 draw calls` total).
  - Supports **Mode A** (Dominant 3D Viewport) and **Mode B** (`2×2` Quad-View: 3D + `XY` Anterior / `XZ` Dorsal / `YZ` Lateral orthographic skeleton projections explicitly labelled `Not Microscopy`).
  - Implements `FBbt` region tree, Okabe-Ito family filters, `activity`/`uncertainty` overlays, XYZ clipping planes, calibrated `50 µm` scale bars, `A/P · D/V · L/R` orientation triad, raycast picking + `[` / `]` keyboard stepping, and strict `dispose()` GPU cleanup.
  - Note on Windows Application Control: Vite's native Rollup `.node` addon was blocked by Application Control (`ERR_DLOPEN_FAILED`), so `frontend/` compiles cleanly via pure-JS `tsc` (`frontend/dist/*.js`) using native browser ES module `importmap` served directly by FastAPI at `/anatomy/`.

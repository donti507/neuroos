# Rendering Benchmarks (`RENDERING_BENCHMARKS.md`)

**Test Machine:** HP OMEN Laptop — NVIDIA GeForce RTX 5070 Laptop GPU (8 GB VRAM), Windows 11, Microsoft Edge Headless (WebGL2 ANGLE D3D11), FastAPI `0.165.1` on `127.0.0.1:8000`, `1440×900` viewport.

## Measured Results vs. Phase 5A Targets

| Metric | Phase 5A Target (RTX 5070) | Measured Result (LOD0 Overview: 130,607 segs) | Measured Result (LOD1 Full: 511,265 segs) | Status |
|---|---|---|---|---|
| **Web Worker `CTSK0001` Decode** | `< 250 ms` (combined w/ upload) | `11.0 ms` | `21.7 ms` | **Exceeded Target** |
| **GPU Buffer Upload (`THREE.LineSegments`)** | `< 250 ms` (combined w/ decode) | `9.3 ms` | `12.9 ms` | **Exceeded Target** |
| **End-to-End Load (Fetch + Decode + Upload)** | `< 800 ms` | `461.0 ms` | `512.3 ms` | **Exceeded Target** |
| **Interactive Frame Rate** | `>= 60 fps` | `59–60 fps` | `60 fps` | **Met Target** |
| **GPU Draw Calls & Geometries** | Batched | `2 calls`, `2 geometries`, `0 textures` | `2 calls`, `2 geometries`, `0 textures` | **Optimal** |
| **Raycast Neuron Picking (511,265 segs)** | `< 50 ms` | — | `40.0 ms` | **Met Target** |

*Note: All numbers above were directly measured via Chrome DevTools Protocol (`window.__NEUROOS_METRICS__`) against the live FastAPI `/api/v1/anatomy/*` backend.*

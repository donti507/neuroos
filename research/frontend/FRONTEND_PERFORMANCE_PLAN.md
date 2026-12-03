# Frontend Performance Plan & Budgets (Phase 5A)

**Target Hardware Profiles:**
1. **Primary Dev Workstation:** HP OMEN Laptop — NVIDIA GeForce RTX 5070 Laptop GPU (8 GB VRAM), Python 3.12 / CUDA 12.8, 1440×900+ desktop.
2. **Ordinary Laboratory Workstation:** Integrated GPU / mid-range discrete GPU (2–4 GB VRAM), 16 GB RAM, Chromium/Firefox.

## Measurable Performance Budgets

| Metric | RTX 5070 8 GB Target | Ordinary Lab Workstation Target | Architectural Mechanism |
|---|---|---|---|
| **Initial Shell & Dataset Registry Load** | `< 800 ms` | `< 1,500 ms` | Lazy-load 3D assets (`flywire-783*.ctsk`) only when Anatomy/3D tab active (`release.cjs` pattern). |
| **CTSK0001 Decode + Upload (`511,265` segments)** | `< 250 ms` | `< 600 ms` | Web Worker binary decode (`Float32Array`/`Uint32Array` Transferable) + single batched `THREE.LineSegments`. |
| **Interactive 3D Orbit / Pan Frame Time** | `>= 60 fps` (`< 16.6 ms`) | `>= 30 fps` (`< 33.3 ms`) | LOD0 overview (`130,607` segments) auto-selected on low-tier/software WebGL; stop render loop when idle. |
| **Activity Color Buffer Update (433 neurons)** | `< 2 ms` / step | `< 5 ms` / step | Diff `stateValues` and update only changed ranges via `BufferAttribute.addUpdateRange`. |
| **2D Ring Canvas Frame Rate** | `>= 55 fps` | `>= 30 fps` (4× CPU throttle `>= 25 fps`) | Offscreen static layer cache (`app.mjs` pattern); redraw only active EPG glow + selection. |
| **GPU VRAM Footprint (Compass + 2 Synced Views)** | `< 250 MB` | `< 150 MB` | Strict `geometry.dispose()`, `material.dispose()`, `renderer.dispose()` on workspace unmount. |

*Note: Budgets will be measured and gated in CI via Playwright performance traces before Phase 5B release.*

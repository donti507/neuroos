# NeuroOS Phase 5C: Frontend Design & Competitive Review (`FRONTEND_DESIGN_REVIEW.md`)

**Date:** 2026-12-03  
**Reviewed Build:** `neuroos-scientific-workbench@0.5.3` (`frontend/dist/` via `tsc --noEmit && vite build`)

---

## 1. Visual & Design System Alignment
- **Stitch `DESIGN.md` Fidelity:** Implements neutral dark (`#0D1117` / `#161B22` / `#30363D`) and light publication (`#F6F8FA` / `#FFFFFF` / `#D0D7DE`) themes, singular clinical cobalt accent (`#2F81F7` / `#0969DA`), `Geist` + `JetBrains Mono` (`tabular-nums`), `4px` crisp radius, and zero decorative gradients or glowing neural particles.
- **Production Screenshots Verified:**
  - Dark Mode A: [`phase5c_dark_mode_a.png`](file:///e:/NeuroOS/research/frontend/screenshots/phase5c_dark_mode_a.png)
  - Dark Mode B Quad-View: [`phase5c_dark_mode_b_quad.png`](file:///e:/NeuroOS/research/frontend/screenshots/phase5c_dark_mode_b_quad.png)
  - Light Publication Mode A: [`phase5c_light_mode_a.png`](file:///e:/NeuroOS/research/frontend/screenshots/phase5c_light_mode_a.png)

## 2. Honest Competitive Comparison

| Platform | Where NeuroOS v0.5.3 Matches or Exceeds | Genuine Feature Gaps (Not Claimed as Superior) |
|---|---|---|
| **FlyWire / Neuroglancer** | Integrated 7-workspace dynamical simulation, `EpistemicStatus` badges, and reproducible parity gates alongside 3D skeletons | **Gap:** Neuroglancer streams petabyte volumetric EM slices and multi-LOD Draco whole-brain meshes; NeuroOS currently renders locally archived `CTSK0001` compass skeletons (`433` neurons) and requires external adapters for raw EM & whole-brain meshes. |
| **Virtual Fly Brain (VFB)** | Uses `FBbt` region hierarchy (`FBbt:00003624` -> `CX`, `MB`, `AL`, `LH`, `OL`) | **Gap:** VFB provides registered `JRC2018F` surface meshes and genetic expression stacks; NeuroOS marks non-CX regions as external-adapter-gated (`Ext`). |
| **neuPrint** | Exact `bodyId` metadata, `NT` sign, and `NeuroProof` edge sensitivity ranking | **Gap:** neuPrint supports arbitrary Cypher graph queries and 3D synapse coordinates across whole hemibrain/mCNS; NeuroOS `/api/v1/anatomy/synapses/*` returns `501` until live neuPrint/CAVE credentials are attached. |
| **FlyBrainLab** | Browser-native React + FastAPI architecture without JupyterLab coupling, plus `NeuroTrust` & `Fix A/B` stats | **Gap:** FlyBrainLab supports interactive NeuroArch circuit editing across arbitrary brain regions; NeuroOS's validated dynamical model is scoped to the Central Complex compass circuit. |
| **ConnectomeTwin** | Preserves 100% of 433 skeletons, `511,265` / `130,607` segments, and 46-case `±0.05°` parity while unifying 6 HTML pages into a 7-workspace React + FastAPI workbench with `Ctrl+K` palette and `FAFB14` axis-verified quad-view | **Parity Note:** ConnectomeTwin's 16-bin periodic FWHM & harmonic regression plots can be expanded further in Phase 6 within `NeuroTwin`/`Anatomy Explorer`. |

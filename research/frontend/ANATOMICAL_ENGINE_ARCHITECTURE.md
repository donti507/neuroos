# Shared Anatomical Engine Architecture (Phase 5A)

## 1. Core Responsibilities
The `AnatomicalEngine` provides a single shared spatial, ontological, and GPU geometry layer across all seven NeuroOS workspaces:
1. **Coordinate Systems & Units:** Explicit `CoordinateSpace` metadata (`FAFB14_NM`, `FAFB14_UM`, `JRC2018F_UM`, `JRCFIB2018F_8NM`, `BANC_NM`, `MALECNS_NM`), affine/warp transform registry (bridged via `navis-flybrains` in Python backend when available), and canonical rendering unit **micrometers (`µm`)**.
2. **Hierarchical Neuropil & Cell-Type Ontology:** Grounded in **Virtual Fly Brain (`FBbt`)** identifiers:
   - Whole Brain (`FBbt:00003624`)
     - Central Complex (`CX`, `FBbt:00003668`): Ellipsoid Body (`EB`), Protocerebral Bridge (`PB`), Fan-shaped Body (`FB`), Noduli (`NO`) — **active local compass data**
     - Mushroom Body (`MB`, `FBbt:00005801`): Calyx, Pedunculus, Alpha/Beta/Gamma lobes — **external adapter gated**
     - Antennal Lobe (`AL`, `FBbt:00007401`) & Lateral Horn (`LH`, `FBbt:00007053`) — **external adapter gated**
     - Optic Lobe (`OL`, `FBbt:00003701`) — **external adapter gated**
3. **Geometry Representations & LOD Pipeline:**
   - **LOD0 (Overview):** `flywire-783-overview.ctsk` (`130,607` segments, `<5.0 µm` twig prune, `0.75 µm` DP) for software WebGL, zoomed-out whole-brain views, or rapid selection.
   - **LOD1 (Full Skeleton):** `flywire-783.ctsk` (`511,265` segments, `0.25 µm` DP) with `Float32Array` coords + `Uint32Array` segment indices (`CTSK0001`).
   - **Surface Meshes (External):** Draco-compressed / `.obj` neuropil & neuron surface meshes streamed via Web Workers with per-region opacity (`0.05–0.35`) and clipping planes (`X/Y/Z`).
   - **Synapse Overlays (External):** Pre/post-synaptic coordinate point clouds rendered as GPU instanced sprites when external CAVE/neuPrint synapse coordinates are loaded.
4. **Spatial Indexing & Neuron Picking:**
   - Dual-pass picking: GPU raycast against `THREE.Points` anchor sprites + `THREE.LineSegments` with segment-to-neuron `Uint32Array geometryOwners` lookup (or BVH/octree spatial index for >10k neurons).
   - Keyboard navigation (`[` / `]`, arrow keys) synchronized with `NeuronSelectionStore`.
5. **Orthogonal Image & Projection Views:**
   - Supports `XY`, `XZ`, `YZ` orthographic camera locks (`ProjectedView` / Three.js `OrthographicCamera`) and optional spatially registered microscopy slice overlays when precomputed EM/LM layers are attached.

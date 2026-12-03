# NeuroOS Frontend Architecture (Phase 5A)

## 1. Unified Seven-Workspace Architecture
NeuroOS replaces ConnectomeTwin's 6 disconnected HTML pages with a unified **React 18 + TypeScript + Vite + TanStack Query** laboratory workbench sharing a single state core and FastAPI `/api/v1` client:

1. **Anatomy Explorer:** 3D WebGL2/Three.js skeleton & neuropil viewer, `FBbt` region tree, clipping planes, `XY/XZ/YZ` orthographic views, and global `NeuronInspector`.
2. **NeuroTwin:** 40/200-step hold & cross-fly parameter transplant simulator (`/api/v1/twin/simulate`), `CPU`/`CUDA` device selector, settled-ring bump-loss diagnostics (`epg_norm_vs_settled_ring`), and ConnectomeTwin's 2D concentric ring + polar error plots.
3. **NeuroTrust:** Side-by-side synchronized camera comparison (`Source` vs `Target`), wiring difference matrices (`ESTABLISHED_V2`), `Fix A` depth-matched distance, and explicitly `EXPLORATORY`-badged `H1`, `M1`, `M5`, and Jacobian `|lambda_1| > 1.0` instability overlays.
4. **NeuroCausal:** In-silico silencing interventions (`/api/v1/causal/intervene`), matched random-ablation controls, Ripser `H1` persistence diagrams, and mandatory `IN_SILICO_CAUSAL` biological non-causality banner.
5. **NeuroProof:** Synapse drift sensitivity ranking (`/api/v1/proof/prioritize`, `EXPLORATORY`), `bodyId`-aligned release diffs (`V3_AUDIT`), and 3D edge-highlight overlays.
6. **NeuroExperiment:** Dependence-aware inference (`exact_animal_label_permutation`, `exact_fly_sign_flip`, Student-t `tost_equivalence_ci`) and hierarchical EIG experiment ranking (`/api/v1/experiment/design`).
7. **NeuroReproduce:** 46-case ConnectomeTwin parity gate (`/api/v1/reproduce/verify`, `<= 0.05°`), job history (`jobs.db`), `ProvenanceManifest` inspector, and reproducible bundle exporter.

## 2. Shared State & Data Architecture
- **`DatasetRegistryStore`:** Hydrated from `GET /api/v1/datasets`; tracks `fly_id`, `checksum`, `coordinate_space`, `has_local_skeletons`, and `epistemic_tag`.
- **`NeuronSelectionStore`:** Canonical `selectedNeuronId` (`string` 64-bit safe, never JS float), `isolatedNeuronIds`, `familyFilter`, and `hoveredEdge`. Synchronized across 3D viewport, 2D ring, matrix, and inspector.
- **`ExperimentJobStore`:** Polls `POST /api/v1/jobs` / `GET /api/v1/jobs/{job_id}`, surfaces `cache_hit`, `device_used`, and structured `ErrorEnvelope` alerts.
- **`ProvenanceStore`:** Attaches `git_sha`, `git_dirty`, `package_versions`, `seeds`, and `EpistemicStatus` to every view and export.

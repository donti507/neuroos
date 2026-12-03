# Google Stitch Design Alternatives & Phase 5B Recommendations (Phase 5A)

**Stitch Project:** `projects/7822055191184772982` (**NeuroOS Scientific Research Platform**)  
**Design System Asset:** `assets/b5f044ffbeeb4d87a44f56d71e1d2a40` (created from [`DESIGN.md`](file:///e:/NeuroOS/research/frontend/DESIGN.md) via `upload_design_md` + `create_design_system_from_design_md`)

---

## 1. Generated Desktop-First Design Screens

| Screen | Stitch Screen ID | Layout Direction | Screenshot Download URL |
|---|---|---|---|
| **Anatomy Explorer — Alternative A** | `7aacae361bd54916b1f5aef193dc290a` | Dominant single 3D Three.js viewport (`70%`), collapsible `280px` FBbt hierarchy, `320px` Neuron Inspector, `180px` expandable plot dock | https://stitch.googleapis.com/v1/projects/7822055191184772982/files/644378370fdc4801bf6f426c7ac59690:download |
| **Anatomy Explorer — Alternative B** | `5a7b916ae7574a0e90714824e9b2b23b` | Neuroglancer-style `2×2` synchronized quad-view (3D WebGL2 + `XY`/`XZ`/`YZ` orthogonal projections) + multi-tab inspector | https://stitch.googleapis.com/v1/projects/7822055191184772982/files/0f17669e2ede44f2b02aeb3c8f5fa15a:download |
| **NeuroTwin & NeuroTrust Comparison** | `1717d53f382a475c810c6f5caf42ac20` | Synchronized split-camera Source vs Target comparison, `46/46 PASS` parity badge, separated `ESTABLISHED_V2` vs `EXPLORATORY` panels | https://stitch.googleapis.com/v1/projects/7822055191184772982/files/8c79221fceaf44e59303cfb711c0b327:download |
| **NeuroCausal & NeuroProof Workbench** | `d049dabbe70248f19bb60cd268a77024` | `IN_SILICO_CAUSAL` banner, matched random-ablation controls, Ripser `H1` persistence, Viridis sensitivity table, `bodyId` release diff | https://stitch.googleapis.com/v1/projects/7822055191184772982/files/19d60c9ecd3c47219c9e2179097f06e5:download |
| **NeuroExperiment & NeuroReproduce Suite** | `94267f76ecd741f1babaeda1e254136f` | Hierarchical EIG ceiling curve, $S_K$ permutation attainability chart, 46-case parity table, SQLite `jobs.db` & `ProvenanceManifest` | https://stitch.googleapis.com/v1/projects/7822055191184772982/files/344d02564e904bc1a7b3380d02ef1f12:download |

**Recommendation:** Adopt **Alternative A** as the default `Anatomy Explorer` layout (maximizing 3D viewport area and plot dock ergonomics) with a 1-click **"Quad Orthogonal View"** toggle invoking **Alternative B**'s `2×2` `XY`/`XZ`/`YZ` layout.

---

## 2. Dependencies, Licensing, Missing Datasets & Risks

- **Frontend Stack Dependencies (Phase 5B):** React 18+, TypeScript 5+, Vite, TanStack Query, `three` (r170+ MIT), `zustand` (shared selection/dataset stores), `vitest` + `@playwright/test`.
- **Licensing:** FlyWire `flywire-783*.ctsk` skeletons (**CC BY 4.0**, Schlegel & Jefferis 2024); `three` (**MIT**); `Geist` & `JetBrains Mono` (**SIL OFL 1.1**).
- **Missing Local Datasets:** `mcns`, `hemibrain`, and `banc` lack locally archived 3D skeletons, synapse coordinates, and raw EM tiles (external CAVE/neuPrint/VFB adapters required).
- **Architectural Risks:** (1) 64-bit `bodyId` precision loss if parsed as JS `number` — enforce `string` IDs everywhere; (2) WebGL context exhaustion across workspace switches — enforce strict `dispose()` lifecycle; (3) `K=4` animal statistical ceiling — enforce explicit attainability warnings in `NeuroExperiment`.

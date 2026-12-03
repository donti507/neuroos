# NeuroOS Phase 5D — Workspace Capability Matrix

**Version:** `v0.5.3`  
**Epistemic Classification Standard:** `ESTABLISHED_V2`, `V3_AUDIT`, `CONFIRMATORY_PASSED`, `CONFIRMATORY_FAILED`, `EXPLORATORY`, `IN_SILICO_CAUSAL`

| Workspace | Capability | Backend Endpoint | Epistemic Status | Implementation Tier | Notes & Constraints |
|---|---|---|---|---|---|
| **Anatomy Explorer** | 3D WebGL2 CTSK0001 Skeleton Renderer (`FAFB v783`, 433 neurons, 511,265 full / 130,607 overview segs) | `GET /api/v1/anatomy/geometry/fafb`, `/manifest/fafb`, `/neurons/fafb` | `ESTABLISHED_V2` | **Implemented & Verified** | Preserves Okabe-Ito family colors, `FAFB14` (`-Y` dorsal up), SHA-256 checksum, `geometries == 2, textures == 0` cleanup |
| **Anatomy Explorer** | Mode A (Single 3D) & Mode B (Quad-View), Camera Presets, Saved Views, PNG Export, Ctrl+K | `GET /api/v1/anatomy/coverage/{version}`, `/regions/{version}` | `ESTABLISHED_V2` | **Implemented & Verified** | Never substitutes FAFB morphology onto `mcns`, `hemibrain`, `banc` |
| **Anatomy Explorer** | Whole-Brain / Neuropil Surface Meshes (`EB`, `PB`, `FB`, `NO`, `MB`, `AL`, `LH`, `OL`) | `GET /api/v1/anatomy/mesh/{version}/{region_code}` | `HONEST_BOUNDARY` | **Unavailable (501)** | External VFB (`FBbt`) / CAVE mesh acquisition blocked behind local TLS proxy; never fabricated |
| **Anatomy Explorer** | 3D Pre/Post Synapse Coordinate Clouds | `GET /api/v1/anatomy/synapses/{version}` | `HONEST_BOUNDARY` | **Unavailable (501)** | Requires external CAVE / neuPrint adapter; never fabricated |
| **NeuroTwin** | Ring-Attractor Simulation (`steps`, `scale`, `seed`, presets, cross-fly transplant) | `POST /api/v1/twin/simulate` | `ESTABLISHED_V2` | **Implemented & Verified** | Distinguishes `Simulated Output · Not Biological Recording` (`is_simulated_activity: true`) |
| **NeuroTwin** | Live Trajectory Plots (Error trace, Amp Ratio `[0.5, 2.0]`, EPG Activity Heatmap, Polar Heading) | `POST /api/v1/twin/simulate` (`include_trajectory: true`) | `ESTABLISHED_V2` | **Implemented & Verified** | Verified `error_40 = 0.5867 deg` parity between browser UI and API |
| **NeuroTrust** | Wiring Map Distance (`s`-perturbation) | `POST /api/v1/trust/analyze` | `ESTABLISHED_V2` | **Implemented & Verified** | `wiring_map_distance = 0.136616` (`fafb -> mcns`) |
| **NeuroTrust** | H1 Slow-Subspace, M1 `z_theta`, Non-Normal Henrici / Transient Amp, Eigenvalue Spectrum, 6×6 Family Delta | `POST /api/v1/trust/analyze` (`include_diagnostics: true`) | `EXPLORATORY` | **Implemented & Verified** | Reports raw `|λ₁|`, `|λ₂|`, flags `|λ₁| > 1.0`, `m1_z_theta_mean = -1.0578` |
| **NeuroCausal** | In-Silico Cell-Type Silencing + Matched Random Controls + Ripser H1 Persistence | `POST /api/v1/causal/intervene` | `IN_SILICO_CAUSAL` | **Implemented & Verified** | Explicit disclaimer: simulated ablation, not experimentally confirmed biological causality |
| **NeuroProof** | Function-Aware Edge Prioritization + BodyID Release Diff (`fafb` vs `fafb_buhmann`) | `POST /api/v1/proof/prioritize` | `EXPLORATORY` / `V3_AUDIT` | **Implemented & Verified** | Cross-fly release diffs rejected unless `bodyId`-aligned |
| **NeuroProof** | Nonlinear Finite-Difference Sensitivity Verification (Top-2 Edges) | `POST /api/v1/proof/verify-fd` | `EXPLORATORY` | **Implemented & Verified** | Verifies analytical Jacobian sensitivity against nonlinear FD perturbation |
| **NeuroExperiment** | Hierarchical Fly Expected Information Gain (EIG) Design Ranking | `POST /api/v1/experiment/design` | `EXPLORATORY` | **Implemented & Verified** | Separates `K` animals from simulation seeds (`K=8` fresh vs `K=4`) |
| **NeuroExperiment** | Fix B Exact Animal-Level Sign-Flip & Student-t 90% TOST Equivalence CI | `POST /api/v1/experiment/stats` | `V3_AUDIT` | **Implemented & Verified** | Reports `min p = 0.0625` for `K=4` (`1/16`) and TOST equivalence bounds |
| **NeuroReproduce** | 46-Case ConnectomeTwin Parity Gate, Python Script Export, SQLite `jobs.db` & Cancel | `POST /api/v1/reproduce/verify`, `GET /reproduce/export-script`, `GET/DELETE /api/v1/jobs` | `ESTABLISHED_V2` | **Implemented & Verified** | `46 / 46` cases passed (`max_abs_diff_deg = 0.000482`) |

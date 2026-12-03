# Laboratory Workflow Specification (Phase 5A)

## 1. End-to-End Scientific Workflows
1. **Dataset Import & Validation:** Local CSV/CSV.GZ/Parquet (`LocalTableConnectomeAdapter`) or NWB (`NWBPhysiologyAdapter`) upload -> schema & ID validation -> checksum registration -> explicit missing-anatomy flags.
2. **Anatomical Circuit Selection:** Search by `bodyId`, cell `type`, neurotransmitter (`ACh`, `GABA`, `Glut`), or `FBbt` neuropil -> isolate/highlight in 3D viewport -> inspect pre/post partners.
3. **Cross-Connectome Comparison:** Select Source vs Target (`FAFB`, `mCNS`, `Hemibrain`, `BANC`) -> synchronized dual-camera 3D/2D view -> `Fix A` depth-matched distance & same-fly Jaccard overlap (`null` cross-fly).
4. **Model Configuration & Parameter Sweeps:** Configure `steps` (`40`/`200`), `scale` (`0.98–1.02`), `noise_level`, `seed`, `use_sparse`, and `device` (`auto`/`cpu`/`cuda`) -> submit async job (`/api/v1/jobs`) -> track progress & cancel if needed.
5. **Intervention & Control Experiments:** Configure cell-type silencing (`Delta7`, `EPG`, etc.) + `n_random_controls` -> inspect `pre`/`post` vs random-ablation error & Ripser `H1` persistence -> enforce `IN_SILICO_CAUSAL` badge.
6. **Reconstruction Sensitivity & Statistical Diagnostics:** Rank edges by analytical sensitivity (`EXPLORATORY`), inspect fast-mode truncation caveats, run animal-level permutation (`1/24` min $p$ at $K=4$) and Student-t TOST CI.
7. **Reproducible Export & Python/Jupyter Integration:**
   - **Exports:** `CSV` (partner/edge tables), `JSON` (neuron morphology + CC-BY-4.0 + `ProvenanceManifest`), `SWC` (skeleton trees in `µm`), `PNG`/`SVG` (publication plots with scale bars/units), and **executable Python script** reproducing any `/api/v1` run via `NeuroOSBackend`.

## 2. Shared Laboratory Server Governance (Pre-Multi-User Requirements)
Before enabling multi-user shared lab deployment:
- **Authentication:** OIDC / institutional SSO (e.g., university/Janelia IdP) or scoped API bearer tokens; never anonymous write access.
- **Project Permissions:** Role-based access (`viewer`, `researcher`, `admin`) scoped to dataset/project workspaces.
- **Storage Quotas & Job Cancellation:** Per-user disk quota for `.neuroos_cache/` & `jobs.db`; `DELETE /api/v1/jobs/{job_id}` cooperative cancellation for long sweeps; rate limiting on GPU jobs.

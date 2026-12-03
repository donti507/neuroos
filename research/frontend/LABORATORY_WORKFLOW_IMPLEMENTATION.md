# NeuroOS Phase 5E — Laboratory Workflow Implementation

## 1. Persistent Research Projects (Track A)
- **Backend Store:** `ProjectStore` (`src/neuroos/projects/store.py`, SQLite `projects.db`) with foreign-keyed `projects`, `project_experiments`, and `project_annotations` tables.
- **Session Recovery & Visualization State:** Persists `active_dataset`, `camera_state`, `visible_families`, `active_meshes`, and `presets`.
- **Operations:** Create, search/filter by tag, update, delete, duplicate experiments, add `bodyId`/`region_code` annotations, export/import portable `neuroos-project-v1` JSON bundles, and generate Markdown research reports (`GET /api/v1/projects/{project_id}/report`) with citations.

## 2. Bounded Sweeps & Experiment Execution (Track B)
- **Endpoint:** `POST /api/v1/experiments/sweep` (`run_parameter_sweep` in `src/neuroos/workflows/demos.py`).
- **Epistemic Guard:** Enforces `separate_by_reconstruction: true` and `max_budget_runs` (`<= 24` default), explicitly warning that simulation seeds within a reconstruction are **not** independent biological animals.
- **Async Job Queue & Cancellation:** `JobManager` (`src/neuroos/api/jobs.py`) supports `POST /api/v1/jobs`, `GET /api/v1/jobs/{job_id}`, and `DELETE /api/v1/jobs/{job_id}`.

## 3. Scientific Data Integration Wizard (Track D)
- **Validator:** `validate_import_payload` (`src/neuroos/importers/wizard.py`) exposed via `GET /api/v1/import/formats` and `POST /api/v1/import/validate` and surfaced in `LabPlatformModal.tsx`.
- **Supported vs. Experimental Formats:**
  - **Supported:** `connectivity_csv`, `connectivity_json`, `neuron_metadata_csv`, `swc_skeleton`, `mesh_obj`.
  - **Experimental Adapters:** `connectivity_parquet` (requires `pyarrow`), `nwb_recording` (requires `pynwb`). Missing adapters are rejected cleanly without synthetic substitutes.

## 4. Integrated Research Demonstrations (Track H)
Four end-to-end demonstrations (`POST /api/v1/demos/{demo_id}`):
1. `reproduce_chessfly`: 46-case ConnectomeTwin parity gate + `fafb` 40-step baseline.
2. `compare_reconstructions`: `fafb` vs `mcns` `NeuroTrust` comparison (`wiring_map_distance`, `m1_z_theta_mean`) + individual `error_40` simulations.
3. `prioritize_proofreading`: `fafb` vs `fafb_buhmann` `NeuroProof` sensitivity ranking + release diff.
4. `controlled_intervention`: `Delta7` in-silico silencing vs matched random controls + Fix B animal-level sign-flip & TOST statistics.

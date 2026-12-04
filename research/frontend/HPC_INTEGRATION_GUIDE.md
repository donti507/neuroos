# HPC Integration Guide — NeuroHPC (Phase 5J Track G)

**Epistemic Status:** `EXPLORATORY` (Local Script Generation Verified; Remote Cluster Unverified)  
**Module:** [`hpc_cloud.py`](file:///e:/NeuroOS/src/neuroos/compute/hpc_cloud.py) (`SlurmAdapter`, `CLUSTER_PROFILES`)  
**API:** `POST /api/v1/compute/hpc/slurm-script`, `GET /api/v1/compute/hpc/profiles`  
**Notebook:** [`23_hpc_job_preparation.ipynb`](file:///e:/NeuroOS/notebooks/23_hpc_job_preparation.ipynb)

## Capabilities & Safety Boundaries

- Supports `generic_slurm`, `pcss_template`, and `wcss_template` profiles with configurable CPU/GPU partitions, `--gres=gpu:...`, `--mem`, `--time`, `--array`, `--dependency=afterok:...`, and `venv`/`conda`/`apptainer` environments.
- **No Unprompted Submission:** `SlurmAdapter.generate_script` always returns `submitted: False` (`verification_status: "script_generated_externally_unverified"`). External cluster access and CPU/GPU-hour consumption require explicit user authorization and verified account credentials.

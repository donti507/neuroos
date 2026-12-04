# NeuroCompute Execution Engine (Phase 5J Track C)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`engine.py`](file:///e:/NeuroOS/src/neuroos/compute/engine.py)  
**Notebook:** [`18_local_parallel_simulations.ipynb`](file:///e:/NeuroOS/notebooks/18_local_parallel_simulations.ipynb)

## 1. Supported Operations (`ALLOWED_COMPUTE_OPERATIONS`)

`NeuroComputeEngine` restricts execution to an explicit allowlist: `biophys_simulate`, `multispecies_simulate`, `parameter_sweep`, `perturbation_sweep`, `monte_carlo`, `partitioned_simulate`, and `gpu_batch_simulate`.

## 2. Verified Execution Results

- **Local Multiprocessing (`ProcessPoolExecutor`, `18_local_parallel_simulations.ipynb`):** 2-item parameter sweep completed (`state: COMPLETED`, `multiprocessing: True`, `runtime_s: 1.6244`).
- **Worker Registration & Checkpointing:** Workers register in `workers` table; sweeps save SHA-256 checkpoints to `job_checkpoints`.
- **Scope Distinction:** Local multiprocessing executes independent parallel items; single-network partitioning is handled separately by `run_partitioned_simulation`; multi-GPU distributed training/simulation is **not** implemented on this single-GPU workstation.

# Visual Workflow Engine — NeuroStudio (Phase 5K Track F)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`workflows.py`](file:///e:/NeuroOS/src/neuroos/lab/workflows.py) (`validate_workflow_dag`, `execute_workflow_dag`)

## Typed DAG Validation & Execution

- **13 Allowlisted Node Kinds (`ALLOWED_WORKFLOW_NODES`):** `dataset_select`, `subnetwork_extract`, `connectivity_analysis`, `parameter_config`, `biological_sim`, `neural_stimulation`, `perturbation`, `model_calibration`, `statistical_analysis`, `ml_prediction`, `parameter_opt`, `visualization`, `report_gen`.
- **Cycle & Code-Injection Prevention:** Topological sort (Kahn's algorithm) rejects cycles with `ValueError`; unknown/untrusted node kinds raise `PermissionError` (`tests/test_phase5k_lab.py`).

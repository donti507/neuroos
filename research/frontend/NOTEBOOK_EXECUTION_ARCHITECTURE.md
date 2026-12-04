# Notebook Execution Architecture — NeuroNotebook (Phase 5K Track G)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`ecosystem.py`](file:///e:/NeuroOS/src/neuroos/lab/ecosystem.py) (`NotebookManager`)

## Restricted Execution Model

- **Repository Integration:** Indexes all 24 `.ipynb` notebooks in `notebooks/` via `GET /api/v1/lab/notebooks`.
- **Security Boundary:** Unrestricted Python `exec`/`eval` is disabled for API users. `run_restricted_template` permits only allowlisted templates (`fafb_summary`, `drosophila_cross_reconstruction`, `lif_baseline`) and raises `PermissionError` on arbitrary template IDs (`tests/test_phase5k_lab.py`).

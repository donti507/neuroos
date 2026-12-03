# NeuroOS Python SDK Documentation (`neuroos.sdk.NeuroOSClient`)

## Installation & Quickstart
`NeuroOSClient` (`src/neuroos/sdk/client.py`) connects either to a running FastAPI server (`base_url="http://127.0.0.1:8000"`, optional `api_token`) or directly in-process to `create_app(...)` (`app=app`).

```python
from neuroos.sdk import NeuroOSClient

with NeuroOSClient("http://127.0.0.1:8000", api_token=None) as client:
    print(client.health())
    datasets = client.list_datasets()
    meshes = client.list_meshes("fafb")
    sim = client.simulate("fafb", steps=40, n_headings=16, include_trajectory=True)
    parity = client.verify_reproduction()
```

## Supported Methods
- **Discovery & Anatomy:** `health()`, `list_datasets()`, `get_dataset(version)`, `list_meshes(version)`, `get_mesh(version, region_code)`
- **Simulation & Sweeps:** `simulate(...)`, `run_sweep(versions=..., scales=..., seeds=...)`
- **Trust, Causal, Proof, Experiment, Reproduce:** `analyze_trust(...)`, `intervene(...)`, `prioritize_proofreading(...)`, `design_experiment(candidates)`, `experiment_stats(...)`, `verify_reproduction()`, `export_reproduce_script(...)`
- **Jobs & Projects:** `submit_job(module, payload)`, `get_job(job_id)`, `cancel_job(job_id)`, `list_projects(...)`, `create_project(...)`, `export_project(project_id)`, `import_project(bundle)`, `run_demo(demo_id)`

## Verified Executable Notebooks
Located in `notebooks/` and executed against `NeuroOSClient`:
1. `notebooks/01_neurotwin_and_reproduce.ipynb`
2. `notebooks/02_neurotrust_and_proof.ipynb`
3. `notebooks/03_neurocausal_and_experiment.ipynb`

# NeuroOS Phase 5G — Implementation Report

## 1. Tracks Implemented & Verified
- **Implemented and Verified:**
  - **Track A & I (`src/neuroos/biophys/models.py`, `engine.py`):** Rate, LIF (`euler` + `exp_euler`), AdEx, Izhikevich, and Hodgkin–Huxley (`rk4` / `euler`, `dt <= 0.05 ms`, `N <= 512`), current- & conductance-based synapses, transmission-delay ring buffer, stochastic noise, resource estimation (`estimate_simulation_resources`), CPU reference + PyTorch RTX 5070 CUDA (`torch.sparse_coo_tensor`) with `max_diff < 1e-6 mV` (`test_cpu_gpu_numerical_equivalence_rtx5070`).
  - **Track B (Scalability):** Benchmarked `68` to `139,255` neurons (`139,255` synthetic sparse E/I neurons in `1,796.71 ms` on RTX 5070 CUDA vs `2,767.37 ms` on CPU, `106.755 MB` estimated memory), explicitly separated from real `433`-neuron FAFB connectome runs (`13.38 ms` CPU).
  - **Track C, D, E, F, G, H, J (`electrophysiology.py`, `perturbations.py`, `plasticity.py`, `dynamics.py`, `environments.py`, `BioLabWorkspace.tsx`):** Integrated `BioLab (5G)` workspace with current-clamp, voltage-clamp, F–I curve, Welch PSD + LFP proxy, 7 perturbation protocols with matched random controls, bounded STDP + STP + homeostatic scaling, fixed-point & raw Jacobian eigenvalue stability, PCA, and closed-loop `VirtualCompassLandmarkEnv`.
  - **Track K (SDK & 6 Notebooks):** Extended `NeuroOSClient` and executed `notebooks/05_single_neuron_electrophysiology.ipynb` through `10_cpu_gpu_equivalence_and_scaling.ipynb`.
  - **Track M (Deployment):** Fixed `Dockerfile` (`requirements.lock.txt`, multi-stage Node+Python build, `/api/v1/ready`), `pyproject.toml` (`httpx`, `pyarrow`), `docker-compose.yml` (`${NEUROOS_HOST_PORT:-8010}`, `COMPOSE_OK=True`), and `/` root route (`200 OK`).
  - **Track L (Verification):** `cd frontend; npm run build` (`7.11s`), `python -m pytest -v` (**`68 passed`**, `0 failed` in `2368.95s`), and live Edge CDP screenshot `phase5g_biolab.png`.

## 2. Explicit Status Separation (Unresolved Limitations)
- **Implemented but Scientifically Unvalidated / Exploratory:** Generic biophysical models (`rate`, `lif`, `adex`, `izhikevich`, `hodgkin_huxley`), STDP/STP plasticity, and `VirtualCompassLandmarkEnv` are tagged `exploratory_biological_model` / `IN_SILICO_CAUSAL` and do **not** represent experimentally calibrated FlyWire neurons.
- **Partially Implemented / Optional:** UMAP dimensionality reduction and full FlyGym biomechanical embodiment are not installed/implemented; PCA and simplified heading feedback are used instead. Full `docker build` image compilation was not executed in this session (`docker compose config` and `/api/v1/ready` were verified).
- **Blocked by External Data:** Multi-GB `sk_lod1_783_healed_ds2.parquet` (`5.36 GB`) and `flywire_synapses_783.feather` (`9.49 GB`) and 3D anatomy for `mcns`/`hemibrain`/`banc` remain unbundled (`501 NOT_IMPLEMENTED`).
- **Unresolved Phase 3 Audit Findings:** Confirmatory claims remain withheld (`H2`/`H3` failed preregistered confirmatory criteria; `K=4` archived flies remain below `K>=8` fresh-animal threshold).

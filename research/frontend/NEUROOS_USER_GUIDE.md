# NeuroOS User Guide (Phase 5K Track U)

## 1. Getting Started (Native Windows Workstation)

1. Build frontend (if modified): `cd frontend; npm run build`
2. Start NeuroOS: `.\deploy\start_neuroos.ps1 -Port 8000` (add `-CpuOnly` to disable CUDA)
3. Open `http://127.0.0.1:8000/` in a browser.

## 2. Workspaces

- **Anatomy Explorer:** 433 genuine FAFB v783 skeletons + 78 FAFB14 neuropil meshes (`Q` quad view, `F` fullscreen, `[` / `]` neuron step).
- **NeuroTwin / BioLab (5G):** ChessFly parity simulations, 5 biophysical models, F-I & voltage clamp, STDP, and perturbations.
- **NeuroAI (5H):** Grounded scientific Q&A, hypothesis ranking, NeuroFit, NeuroPredict, NeuroDiscover, and NeuroOptimizer.
- **ComparativeLab (5I):** Multi-species registry, modality-guarded network comparison, and gap-junction simulation.
- **ComputeLab (5J):** Live CPU/VRAM telemetry, persistent job queue, RTX 5070 CUDA batching, and SLURM script generator.
- **LabHub (5K):** 16-step unified workflow, 10 protocol templates, NeuroStudio DAG executor, 24 notebooks, and NeuroHub extensions.

## 3. Known Limitations

- Non-Drosophila datasets (*C. elegans*, zebrafish, mouse, human) require local caching before loading.
- Exploratory biophysical models are not experimentally calibrated.
- See [`PHASE6_RELEASE_BLOCKER_REGISTRY.md`](file:///e:/NeuroOS/research/frontend/PHASE6_RELEASE_BLOCKER_REGISTRY.md).

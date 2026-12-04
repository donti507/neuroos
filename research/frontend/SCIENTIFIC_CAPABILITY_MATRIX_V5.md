# Scientific Capability Matrix v5 (Phase 5J)

**Epistemic Status:** `ESTABLISHED_V2` / `V3_AUDIT` / `EXPLORATORY`

| Capability | Classification | Verification / Scope |
| --- | --- | --- |
| 77 prior NeuroOS tests (parity, BioLab, NeuroAI, MultiSpecies) | **Implemented and verified** | Preserved in full `python -m pytest -v` |
| Persistent SQLite job queue, audit log, checkpoints & crash recovery | **Implemented and verified** | `tests/test_phase5j_compute.py` + Notebook `22` |
| Local multiprocessing workers (`ProcessPoolExecutor`) | **Implemented and verified** | `tests/test_phase5j_compute.py` + Notebook `18` |
| RTX 5070 CUDA batched sparse SpMM (CSR vs COO) & large-scale (up to 250k synthetic) | **Implemented and verified** | Notebooks `19` & `24` (`128.922 ms` COO, `2.368 MB` CSR) |
| Partitioned single-network simulation (`exact_equivalence=True`) | **Implemented and verified** | `tests/test_phase5j_compute.py` + Notebook `21` (`diff=0`) |
| NeuroScheduler, NeuroBudget, NeuroStorage, NeuroMonitor, ComputeLab (5J) | **Implemented and verified** | `tests/test_phase5j_compute.py`, `npm run build`, `E2E_PHASE5J_OK` |
| SLURM script generator (`generic`, `pcss_template`, `wcss_template`) | **Implemented but externally unverified** | Generates `#SBATCH` scripts (`submitted=False`); no remote cluster run |
| Cloud provider templates (`aws`, `azure`, `gcp`, `linux_gpu`, `k8s`) | **Implemented but externally unverified** | Opt-in templates only; no billable cloud resources created |
| External *C. elegans*, Zebrafish, Mouse, Human raw volumes | **Blocked by external data** | Local adapters ready; external files not cached locally |
| Docker container image build | **Blocked by external infrastructure** | Host proxy CA (`exebox-cert-*.crt`) missing in Docker Desktop VM |
| True multi-GPU distributed simulation | **Not implemented** | Single RTX 5070 workstation; partitioned sim runs single-host |

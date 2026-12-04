# NeuroOS Complete System Architecture (Phase 5K)

**Epistemic Status:** `EXPLORATORY` (Platform Architecture)  
**Baseline:** `d7e8563` (Phase 5J)

## Layered Architecture

1. **Core & Multi-Species (`core/`, `anatomy/`, `whole_brain/`, `multispecies/`):** 433-neuron ConnectomeTwin parity, 139,255-neuron FAFB v783 index, 78 FAFB14 neuropil meshes, `UniversalConnectome` schema, and species adapters.
2. **Simulation & AI (`twin/`, `biophys/`, `ai/`):** 5 biophysical neuron models, CPU/CUDA simulation, gap junctions, `NeuroAIAssistant`, `NeuroFit`, `NeuroPredict`, `NeuroDiscover`, `NeuroOptimizer`, and `NeuroEvidence`.
3. **Distributed Compute (`compute/`):** Persistent SQLite job queue, `ProcessPoolExecutor` workers, `NeuroScheduler`, `NeuroBudgetEngine`, `ScientificStorageManager`, `ComputeMonitor`, RTX 5070 CSR/COO batching, partitioned simulation, SLURM & Cloud templates.
4. **Collaborative Laboratory Ecosystem (`lab/`, `projects/`):** Organizations, `scrypt` RBAC, versioned protocols (`ProtocolRegistry`), typed DAG workflows (`workflows.py`), immutable `ArtifactVault`, `ScientificReviewManager`, `NotebookManager`, `ReportGenerator`, `ExtensionRegistry`, and `LabHub (5K)` UI.

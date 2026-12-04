# Phase 6C Release Blocker Registry

| Blocker ID | Linked Phase 6A Finding | Description | Required External Action |
| --- | --- | --- | --- |
| `P6C-B01` | `P6A-F02` | Intracellular LIF/AdEx/conductance-synapse patch-clamp calibration | Obtain raw NWB intracellular recordings (e.g., Allen Cell Types / DANDI) in an unblocked network environment |
| `P6C-B02` | `P6A-F03` | Multi-species raw connectome & electrophysiology validation | Obtain external species datasets (mouse/zebrafish/C. elegans) in an unblocked network environment |
| `P6C-B03` | `P6A-F04` | Preregistration v3 fresh-seed (`seeds 3–5`) confirmation | Train fresh Stage 4d networks from scratch (not present in `stage4d_params.npz`) |
| `P6C-B04` | `P6A-F07` | Docker Hub image build & `pip_audit` / `mutmut` / `brian2` verification | Provision proxy CA into Docker Desktop VM or run CI in an unproxied Linux runner |
| `P6C-B05` | `P6A-F07` | Remote SLURM/Cloud/PostgreSQL/OIDC integration tests | Run integration suite against live staging cluster/database |

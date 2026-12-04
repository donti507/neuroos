# Held-Out Electrophysiology Validation

## 1. Status

- **Intracellular Patch-Clamp Electrophysiology:** **BLOCKED (`P6A-F02`)**. No local NWB intracellular patch-clamp recordings (e.g., Allen Cell Types / DANDI patch-clamp NWB) are present in the workspace, and external network downloads fail behind the host proxy (`127.0.0.1:65413`). No synthetic electrophysiological recordings were fabricated (`AGENTS.md` Section 1).
- **Held-Out *Drosophila* Behavioral Diffusivity (DANDI 000289):** Executed on 5 held-out flies (`test_mean_D = 0.05099 rad^2/s`) after grid selection on 6 training flies (`train_mean_D = 0.0726 rad^2/s`). Held-out MAE (`1.531 rad^2/s`) did not beat the zero-noise baseline (`0.05099 rad^2/s`) because deterministic FAFB `seed=0` drift dominates the diffusivity budget.

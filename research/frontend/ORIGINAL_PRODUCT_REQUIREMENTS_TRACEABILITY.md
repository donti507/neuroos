# Original Product Requirements Traceability Matrix (Phase 5L Section 1)

| Product / Module | Implementation | Primary Tests | Scientific / Audit Status |
| --- | --- | --- | --- |
| **NeuroTwin** | `src/neuroos/twin/`, `api/contracts.py` | `test_neurotwin.py`, `test_phase5d_api.py` | `ESTABLISHED_V2` (46-case ±0.05° parity) + `EXPLORATORY` |
| **NeuroTrust** | `src/neuroos/trust/` | `test_neurotrust.py`, `test_phase3_1_remediation.py` | `V3_AUDIT` (Fix A depth-matched) + `EXPLORATORY` (`H1`–`M5`) |
| **NeuroCausal** | `src/neuroos/causal/` | `test_neurocausal.py`, `test_phase3_intelligence.py` | `IN_SILICO_CAUSAL` (never biological causality) |
| **NeuroProof** | `src/neuroos/proof/` | `test_neuroproof.py`, `test_phase3_1_remediation.py` | `EXPLORATORY` (same-fly release diff guard) |
| **NeuroExperiment** | `src/neuroos/experiment/` | `test_neuroexperiment.py`, `test_phase3_1_remediation.py` | `V3_AUDIT` (Fix B exact animal permutation, `K=4` limit) |
| **NeuroReproduce** | `src/neuroos/reproduce/` | `test_milestone_e2e.py`, `test_phase5l_integration.py` | `ESTABLISHED_V2` / `V3_AUDIT` |
| **BioLab (5G)** | `src/neuroos/biophys/` | `test_phase5g_biophys.py` | `EXPLORATORY_BIOLOGICAL_MODEL` (uncalibrated) |
| **NeuroAI (5H)** | `src/neuroos/ai/` | `test_phase5h_ai.py`, `test_phase5i_multispecies.py` | `EXPLORATORY` (proxy-rejection & anti-promotion gates) |
| **ComparativeLab (5I)** | `src/neuroos/multispecies/` | `test_phase5i_multispecies.py`, `test_phase5l_integration.py` | `EXPLORATORY` (external non-Drosophila raw data uncached) |
| **ComputeLab (5J)** | `src/neuroos/compute/` | `test_phase5j_compute.py`, `test_phase5l_integration.py` | `IMPLEMENTED_AND_VERIFIED` (local CPU/CUDA/gloo); HPC/Cloud externally unverified |
| **LabHub (5K)** | `src/neuroos/lab/`, `projects/` | `test_phase5k_lab.py`, `test_phase5l_integration.py` | `IMPLEMENTED_AND_VERIFIED` (SQLite); PostgreSQL/SSO externally unverified |

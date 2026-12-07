# NeuroOS Module & Verification Status (`docs/STATUS.md`)

**Branch:** `core-hardening`  
**Epistemic Labels Used:** `VERIFIED`, `EXPERIMENTAL`, `NEGATIVE`, `SYNTHETIC_DEMO`  
**Experimental Gate:** `NEUROOS_EXPERIMENTAL` (default off; `404` on experimental API routes, experimental UI tabs hidden).

---

## 1. CORE Modules

| Module | Tier | Status | Primary Tests | Known Open Issues |
| --- | --- | --- | --- | --- |
| **NeuroTwin** (rate model) | `CORE` | `VERIFIED` | `tests/test_neurotwin.py`, `tests/test_phase2_hardening.py`, `tests/test_phase3_1_remediation.py` | Only frozen Stage 4d `seeds 0-2` exist locally (`seeds 3-5` not trained). Post-hoc noise calibration on DANDI 000289 yielded `NEGATIVE` held-out improvement due to deterministic `seed=0` drift. |
| **NeuroTrust** | `CORE` | `VERIFIED` | `tests/test_neurotrust.py`, `tests/test_audit_independent.py`, `tests/test_phase6b_remediation.py` | `chain_rule_2step` Jacobian verified against central FD (`5.74e-11`); default `equilibrium_j1_sq` kept for backward compatibility. |
| **NeuroProof** | `CORE` | `VERIFIED` | `tests/test_neuroproof.py`, `tests/test_phase2_hardening.py`, `tests/test_phase3_1_remediation.py` | True posterior edge probabilities require per-synapse CAVE confidence scores not bundled in local zip archives. |
| **NeuroExperiment** | `CORE` | `VERIFIED` | `tests/test_neuroexperiment.py`, `tests/test_phase3_intelligence.py`, `tests/test_phase6b_remediation.py` | `H2`/`H3` remain `NEGATIVE` (failed preregistered criteria in v3); behavioral scope limited to $K=4$. |
| **NeuroReproduce** | `CORE` | `VERIFIED` | `tests/test_neurotwin.py`, `tests/test_audit_independent.py`, `tests/test_milestone_e2e.py` | 46-case `reference.json` parity passes under `python` and `python -O` (`<= 0.05°`). |
| **NeuroCausal** | `CORE` | `VERIFIED` | `tests/test_neurocausal.py`, `tests/test_phase2_hardening.py` | Silencing outputs are `IN_SILICO_CAUSAL` model interventions, never biological causality. |

---

## 2. EXPERIMENTAL Modules (`NEUROOS_EXPERIMENTAL=1`)

| Module | Tier | Status | Primary Tests | Known Open Issues |
| --- | --- | --- | --- | --- |
| **BioLab** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5g_biophys.py`, `tests/test_phase6b_remediation.py` | Intracellular LIF/AdEx/conductance-synapse parameters lack raw patch-clamp NWB calibration (external data blocked). `brian2` not installed locally. |
| **ComparativeLab** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5i_multispecies.py`, `tests/test_phase5l_integration.py` | External multi-species raw connectome/electrophysiology downloads blocked by host proxy. |
| **ComputeLab** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5j_compute.py`, `tests/test_phase6b_remediation.py` | Windows `gloo` DDP loopback verified locally; remote SLURM/Cloud/NCCL cluster execution unverified locally. |
| **LabHub** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py`, `tests/test_phase5l_integration.py` | Live PostgreSQL & external OIDC provider tests require staging infrastructure. |
| **NeuroAI** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5h_ai.py` | Local heuristic/tool-gated assistant; external LLM API calls not verified in offline environment. |
| **NeuroStudio** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py` | Protocol/workflow DAG orchestration tested with local SQLite store. |
| **NeuroVault** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py` | Artifact vault tested locally; remote object-store backends unverified. |
| **NeuroReview** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py` | Peer-review state machine tested locally. |
| **NeuroNotebook** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py` | Notebook runner tested on local synthetic/reference snippets. |
| **whole-brain explorer** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5f_whole_brain.py`, `tests/test_phase5b_anatomy_api.py`, `tests/test_phase5e_anatomy_meshes.py` | Indexes 139,255 FAFB v783 neurons for anatomical exploration/circuit discovery only; does **not** perform whole-brain dynamical simulation. |
| **extensions** | `EXPERIMENTAL` | `EXPERIMENTAL` | `tests/test_phase5k_lab.py`, `tests/test_phase3_intelligence.py` | Extension registry and exploratory M1/M5 diagnostics carry `EXPERIMENTAL` status. |

---

## 3. Infrastructure & Hardening Tests

- **API / Gating / Docs:** `tests/test_core_hardening.py`, `tests/test_phase4_api.py`, `tests/test_phase5d_api.py`, `tests/test_phase5e_platform.py`.
- **Docker / CI Security:** Docker Hub image build blocked locally by missing proxy CA in `desktop-linux` VM; `pip_audit` and `mutmut` not installed locally.

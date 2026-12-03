# NeuroOS Six-Module Capability Matrix

Status definitions:
- **Implemented & Parity-Verified:** Matches reference ChessFly / ConnectomeTwin outputs or analytical closed-form solutions under `pytest`.
- **Implemented (Unit-Tested Only):** Runs deterministically and passes software/smoke tests, but lacks full multi-seed/multi-dataset confirmatory parity.
- **Exploratory:** Based on unpreregistered or pilot science; must be explicitly labelled `EXPLORATORY`.
- **Unimplemented:** Architectural interface or planned capability not yet built.

---

| Module | Capability | Status | Evidence / Reference |
|---|---|---|---|
| **Core** | `ConnectomeGraph`, `CircuitParams`, `SimResult`, `ProvenanceManifest`, `EpistemicStatus` | **Implemented & Parity-Verified** | `tests/test_core_adapters.py`, `test_phase3_1_remediation.py` (`readout_amp_ratio_flag`, `bump_lost_definition`, env metadata) |
| **Core** | `ChessFlyZipAdapter` (9 connectomes, maps, `load_target_in_source_order`, Stage 4d `allow_pickle=False`, CT JSON) | **Implemented & Parity-Verified** | `tests/test_core_adapters.py`, `test_neurotwin.py`, `test_phase3_1_remediation.py` (all 12 cross-fly pairs) |
| **Core** | `LocalTableConnectomeAdapter` (CSV/CSV.GZ/Parquet) & `NWBPhysiologyAdapter` (local `.nwb`) | **Implemented (Unit-Tested Only)** | `tests/test_phase2_hardening.py` (`pyarrow`/`pynwb` optional) |
| **Core** | Live `FlyWireCodexAdapter`, `BANCAdapter`, `NeuPrintAdapter`, `DANDIAdapter`, `AgentToolAdapter` | **Unimplemented** (ABCs raising `NotImplementedError`) | `src/neuroos/core/adapters.py` |
| **1. NeuroTwin** | 2-microstep leaky ReLU `simulate_hold` (40 & 200 steps) & `transplant_params` | **Implemented & Parity-Verified** | 46/46 `reference.json` cases ($\le 0.05^\circ$) |
| **1. NeuroTwin** | `settle_ring` (64 headings, 300 steps) | **Implemented & Parity-Verified** | `tests/test_neurotrust.py` |
| **1. NeuroTwin** | `fit_msd_diffusion` (wrapped/unwrapped MSD = $2Dt + 2\sigma^2$) | **Implemented (Unit-Tested Only)** | Synthetic recovery test (`test_neurotwin.py`); DANDI/Noorman `.mat` loader not bundled |
| **1. NeuroTwin** | `refit_cell_type_gains` (`orig`, `long`, `restart`, `cold` protocols) | **Implemented (Unit-Tested Only)** | 30-step smoke test (`test_neurotwin.py`); full 2000-step Fix C batch not yet run |
| **1. NeuroTwin** | `simulate_stochastic_and_gain_controlled` (Bernoulli weak-synapse + gain control) & `extract_epg_bump_metrics` (DANDI 000289) | **Exploratory / Unit-Tested** | `tests/test_phase3_intelligence.py` |
| **1. NeuroTwin** | `LIFSimulator` (spiking Brian2/PyTorch) & Pilot B angular-velocity integration | **Unimplemented** | Deferred (`v1_chessfly`, `integration_pilot.py` is `EXPLORATORY`) |
| **2. NeuroTrust** | `infer_compass_positions` (MDS + circular anchoring) & `wiring_map_distance` | **Implemented & Parity-Verified** | Matches `difference_decomposition.csv` (`0.090015`) & `mcns_v09` (`0.0`) |
| **2. NeuroTrust** | `depth_matched_distance` (Fix A binomial thinning $\ge 5$, floor subtraction) | **Implemented (Unit-Tested Only)** | Pairwise excess verified; full 9-version `mcns`-oriented matrix runner not yet added |
| **2. NeuroTrust** | `predict_slow_subspace_drift` (H1 oblique projector + 200-step Euler) | **Implemented & Parity-Verified** | $r > 0.80$ on intact `fafb` starts ($s=0.02$); analytical $2 \times 2$ rotation exact |
| **2. NeuroTrust** | `jacobian_spectrum` (raw `lam1`, `lam2`, `unstable_amplitude` flag) & `weight_scale_fragility` | **Implemented & Parity-Verified** | `tests/test_audit_independent.py`, `test_milestone_e2e.py` |
| **2. NeuroTrust** | Exploratory M1 (`z_theta`, `Gamma_T`), M5 (`S_T(lambda^2)`), non-normal & trajectory Jacobian, specificity control | **Exploratory / Unit-Tested** | `tests/test_phase3_intelligence.py`; archive AUCs `0.6749 / 0.7880 / 0.8083` reproduced |
| **2. NeuroTrust** | Nonlinear bump-loss predictor (confirmatory on fresh seeds) | **Preregistered (Pending Fresh Seeds)** | `research/preregistration/PREREGISTRATION_V3_PHASE3.md` |
| **3. NeuroCausal** | `run_silencing_intervention` (`Delta7` positive control, `IN_SILICO_CAUSAL`) | **Implemented & Parity-Verified** | `tests/test_neurocausal.py` |
| **3. NeuroCausal** | `ring_geometry_metrics` (PC2 variance, winding, radius CV) | **Implemented & Parity-Verified** | Ideal circle analytical test (`1e-12`) |
| **3. NeuroCausal** | Ripser $H_1$ persistent homology | **Implemented & Parity-Verified** (`ripser 0.6.15`) | `tests/test_neurocausal.py`, `test_phase2_hardening.py` |
| **3. NeuroCausal** | Degree-preserving / one-way / reciprocal rewiring interventions | **Unimplemented** | Planned extension from `v1_chessfly` & v2 Fig. 2B |
| **4. NeuroProof** | `score_synapse_drift_sensitivity` + `verify_sensitivity_finite_difference` | **Exploratory / Finite-Diff Verified** | `tests/test_neuroproof.py`, `test_phase2_hardening.py` (`rel_error < 1e-4`) |
| **4. NeuroProof** | `audit_release_diff` (added/removed/$>1.5\times$ changed/3–4 synapse count) | **Implemented & Parity-Verified** | `tests/test_neuroproof.py`, `test_audit_independent.py` |
| **4. NeuroProof** | Missing-edge ($C_{ij}=0$) candidate scoring & bump-loss risk scoring | **Unimplemented** | Requires nonlinear stability theory |
| **5. NeuroExperiment** | `exact_fly_sign_flip`, `exact_unordered_pair_permutation`, `tost_equivalence_ci` | **Implemented & Parity-Verified** | Matches `fixB_stats.csv` (`p = 0.0625`, `1/8!`) |
| **5. NeuroExperiment** | `expected_information_gain` (Monte Carlo KL ranking) | **Exploratory / Unit-Tested** | `tests/test_neuroexperiment.py` |
| **5. NeuroExperiment** | `exact_animal_label_permutation` (Holm attainability check), `gaussian_linear_eig`, `hierarchical_fly_eig`, `design_next_experiment` | **Implemented & Parity-Verified** | `tests/test_phase3_intelligence.py` (`1/24` min $p$, MC vs closed-form EIG) |
| **6. NeuroReproduce** | `create_manifest` / `save_manifest` (`ProvenanceManifest` + `EpistemicStatus`) | **Implemented & Parity-Verified** | `tests/test_audit_independent.py` |
| **6. NeuroReproduce** | `verify_reference_parity` (46-case `reference.json` gate, non-`assert` `ParityError`, `-O` safe) | **Implemented & Parity-Verified** | `tests/test_neurotwin.py`, `test_phase3_1_remediation.py` (`0.000482°` max diff) |
| **API / Facade** | `NeuroOSBackend` & `SimulationRequest` (`neuroos.api`, validated & cached), `requirements.lock.txt` | **Implemented & Parity-Verified** | `tests/test_phase3_intelligence.py`, `test_phase3_1_remediation.py` |

# NeuroOS Six-Module Capability Matrix

Status definitions:
- **Implemented & Parity-Verified:** Matches reference ChessFly / ConnectomeTwin outputs or analytical closed-form solutions under `pytest`.
- **Implemented (Unit-Tested Only):** Runs deterministically and passes software/smoke tests, but lacks full multi-seed/multi-dataset confirmatory parity.
- **Exploratory:** Based on unpreregistered or pilot science; must be explicitly labelled `EXPLORATORY`.
- **Unimplemented:** Architectural interface or planned capability not yet built.

---

| Module | Capability | Status | Evidence / Reference |
|---|---|---|---|
| **Core** | `ConnectomeGraph`, `CircuitParams`, `SimResult`, `ProvenanceManifest`, `EpistemicStatus` | **Implemented & Parity-Verified** | `tests/test_core_adapters.py` |
| **Core** | `ChessFlyZipAdapter` (9 connectomes, maps, Stage 4d params, CT JSON) | **Implemented & Parity-Verified** | `tests/test_core_adapters.py`, `test_neurotwin.py` |
| **Core** | Live `FlyWireCodexAdapter`, `BANCAdapter`, `NeuPrintAdapter`, `DANDIAdapter`, `AgentToolAdapter` | **Unimplemented** (ABCs raising `NotImplementedError`) | `src/neuroos/core/adapters.py` |
| **1. NeuroTwin** | 2-microstep leaky ReLU `simulate_hold` (40 & 200 steps) & `transplant_params` | **Implemented & Parity-Verified** | 46/46 `reference.json` cases ($\le 0.05^\circ$) |
| **1. NeuroTwin** | `settle_ring` (64 headings, 300 steps) | **Implemented & Parity-Verified** | `tests/test_neurotrust.py` |
| **1. NeuroTwin** | `fit_msd_diffusion` (wrapped/unwrapped MSD = $2Dt + 2\sigma^2$) | **Implemented (Unit-Tested Only)** | Synthetic recovery test (`test_neurotwin.py`); DANDI/Noorman `.mat` loader not bundled |
| **1. NeuroTwin** | `refit_cell_type_gains` (`orig`, `long`, `restart`, `cold` protocols) | **Implemented (Unit-Tested Only)** | 30-step smoke test (`test_neurotwin.py`); full 2000-step Fix C batch not yet run |
| **1. NeuroTwin** | `LIFSimulator` (spiking Brian2/PyTorch) & Pilot B angular-velocity integration | **Unimplemented** | Deferred (`v1_chessfly`, `integration_pilot.py` is `EXPLORATORY`) |
| **2. NeuroTrust** | `infer_compass_positions` (MDS + circular anchoring) & `wiring_map_distance` | **Implemented & Parity-Verified** | Matches `difference_decomposition.csv` (`0.090015`) & `mcns_v09` (`0.0`) |
| **2. NeuroTrust** | `depth_matched_distance` (Fix A binomial thinning $\ge 5$, floor subtraction) | **Implemented (Unit-Tested Only)** | Pairwise excess verified; full 9-version `mcns`-oriented matrix runner not yet added |
| **2. NeuroTrust** | `predict_slow_subspace_drift` (H1 oblique projector + 200-step Euler) | **Implemented & Parity-Verified** | $r > 0.80$ on intact `fafb` starts ($s=0.02$); analytical $2 \times 2$ rotation exact |
| **2. NeuroTrust** | `jacobian_spectrum` (raw `lam1`, `lam2`, `unstable_amplitude` flag) & `weight_scale_fragility` | **Implemented & Parity-Verified** | `tests/test_audit_independent.py`, `test_milestone_e2e.py` |
| **2. NeuroTrust** | Nonlinear bump-loss predictor (replacing failed H2/H3) | **Unimplemented (Open Scientific Problem)** | H3 AUC $= 0.675$, H2 $\rho = 0.125$ |
| **3. NeuroCausal** | `run_silencing_intervention` (`Delta7` positive control, `IN_SILICO_CAUSAL`) | **Implemented & Parity-Verified** | `tests/test_neurocausal.py` |
| **3. NeuroCausal** | `ring_geometry_metrics` (PC2 variance, winding, radius CV) | **Implemented & Parity-Verified** | Ideal circle analytical test (`1e-12`) |
| **3. NeuroCausal** | Ripser $H_1$ persistent homology | **Unimplemented in current env** (`ripser_installed=False`) | Code path ready; requires `pip install ripser` |
| **3. NeuroCausal** | Degree-preserving / one-way / reciprocal rewiring interventions | **Unimplemented** | Planned extension from `v1_chessfly` & v2 Fig. 2B |
| **4. NeuroProof** | `score_synapse_drift_sensitivity` (existing edges, linear response) | **Exploratory / Unit-Tested** | `tests/test_neuroproof.py` |
| **4. NeuroProof** | `audit_release_diff` (added/removed/$>1.5\times$ changed/3–4 synapse count) | **Implemented & Parity-Verified** | `tests/test_neuroproof.py`, `test_audit_independent.py` |
| **4. NeuroProof** | Missing-edge ($C_{ij}=0$) candidate scoring & bump-loss risk scoring | **Unimplemented** | Requires nonlinear stability theory |
| **5. NeuroExperiment** | `exact_fly_sign_flip`, `exact_unordered_pair_permutation`, `tost_equivalence_ci` | **Implemented & Parity-Verified** | Matches `fixB_stats.csv` (`p = 0.0625`, `1/8!`) |
| **5. NeuroExperiment** | `expected_information_gain` (Monte Carlo KL ranking) | **Exploratory / Unit-Tested** | `tests/test_neuroexperiment.py` |
| **6. NeuroReproduce** | `create_manifest` / `save_manifest` (`ProvenanceManifest` + `EpistemicStatus`) | **Implemented & Parity-Verified** | `tests/test_audit_independent.py` |
| **6. NeuroReproduce** | `verify_reference_parity` (46-case `reference.json` gate) | **Implemented & Parity-Verified** | `tests/test_neurotwin.py` |

# NeuroOS Phase 3 Independent Code & Scientific Review Checklist

Use this checklist when auditing `NeuroOS_Phase3_Review.zip`. Record `PASS`, `FAIL`, or `NEEDS_REVISION` with file/line citations for every item.

---

## 1. Mathematical Correctness
- [ ] **Rate-network equations** (`src/neuroos/twin/simulator.py`): Verify $h \leftarrow (1-\alpha)h + \alpha[\operatorname{ReLU}(h)W + u_t]$ ($M=2$, $\alpha=0.5$), spectral normalization $\kappa = 0.9/\rho(\operatorname{diag}(s)C)$, presynaptic row scaling $W_{ij} = W^{(0)}_{ij} e^{\gamma_i}$, and wrapped error over $t \ge \text{cue\_steps}$.
- [ ] **46-case parity** (`src/neuroos/reproduce/manifest.py`): Confirm `verify_reference_parity` reproduces all 46 `reference.json` cases within $\pm 0.05^\circ$.
- [ ] **Slow-subspace oblique projector & H1** (`src/neuroos/trust/slow_subspace.py`): Verify $J = (1-\alpha)I + \alpha D W$, biorthogonal projector $P = V(U^{\mathrm{H}}V)^{-1}U^{\mathrm{H}}$, 5-step dual gradient accumulation, and `follow_bump` Euler integration.
- [ ] **M1 & M5 formulations** (`src/neuroos/trust/exploratory_extensions.py`): Verify $z_\theta = 2T[\ln\rho'_\theta - \ln\rho_{0,\theta}]$, full-step transient gain $\Gamma_T = \frac{1}{2T}\ln\max_{k\le T}\|J'^{2k}\|_2$, and M5 geometric sum $S_T(\lambda_i^2)$ with `effective_speed = direct_displacement / T` (no $200\times$ double counting).
- [ ] **Finite-difference sensitivity** (`src/neuroos/proof/prioritizer.py`): Verify `verify_sensitivity_finite_difference` matches analytical `score_synapse_drift_sensitivity` within `< 1e-4` relative error.

## 2. Numerical Stability
- [ ] **Conditioning guard** (`slow_projection_checked`): Confirm `max(cond(U^H V), cond(V), cond(U))` catches defective/near-collinear bases (e.g., Jordan blocks) without silently substituting a pseudoinverse.
- [ ] **Empty slow subspace**: Confirm $|\lambda| \le 0.97$ sets `empty_slow_subspace=True`, `valid=False`, and `NaN` predictions rather than silent zeros.
- [ ] **Missing angles & zero-synapse graphs**: Confirm isolated neurons get `NaN` angles (not `0.0`), `angular_maps` excludes `NaN`, and zero adjacency matrices do not divide by zero.
- [ ] **Invalid horizons**: Confirm `simulate_hold` and `refit_cell_type_gains` raise `ValueError` when `steps <= cue_steps`.

## 3. Biological Assumptions & Epistemic Governance
- [ ] **Epistemic tagging**: Confirm every output carries `EpistemicStatus` (`ESTABLISHED_V2`, `V3_AUDIT`, `CONFIRMATORY_PASSED`, `CONFIRMATORY_FAILED`, `EXPLORATORY`, `IN_SILICO_CAUSAL`).
- [ ] **In-silico vs. biological causality**: Confirm `NeuroCausal` ablations are tagged `IN_SILICO_CAUSAL` with explicit disclaimer.
- [ ] **Exploratory isolation**: Confirm M1, M5, non-normal diagnostics, stochastic weak synapses, and homeostatic gain control are tagged `EXPLORATORY` and do not alter the validated `simulate_hold` reference.
- [ ] **No fabricated data**: Confirm `NWBPhysiologyAdapter` and `DANDIAdapter` raise explicit `FileNotFoundError`/`ImportError`/`NotImplementedError` when external data are absent.

## 4. Statistical Inference
- [ ] **Animal-level dependence** (`src/neuroos/experiment/design.py`): Confirm `exact_animal_label_permutation` ($S_4 \to 24$ arrangements, $p_{\min}=1/24$) and `exact_fly_sign_flip` ($2^4=16$, $p_{\min}=1/16$) flag `family_can_reject=False` when $p_{\min} \ge \alpha/m$ (Holm trap).
- [ ] **Pair-level scope warning**: Confirm vectorized `exact_unordered_pair_permutation` preserves exact ties and labels `inference_scope = "pair_level_conditional_sensitivity"`.
- [ ] **EIG validation**: Confirm `nested_mc_gaussian_eig` ($M \ge 2000$) matches closed-form `gaussian_linear_eig` and `hierarchical_fly_eig` models fly-heterogeneity saturation.

## 5. Data Leakage
- [ ] **Disjoint refit splits**: Confirm `refit_cell_type_gains` raises `ValueError` on any overlap between `train_headings`, `val_headings`, and `test_headings`.
- [ ] **Seed isolation**: Confirm `refit_cell_type_gains` uses an isolated `torch.Generator` without mutating global RNG state.
- [ ] **Preregistration separation**: Confirm `research/preregistration/PREREGISTRATION_V3_PHASE3.md` keeps the 18 Stage 4d networks strictly as development data and requires fresh seeds ($\ge 3$) for confirmation.

## 6. API Architecture & Reproducibility
- [ ] **Backend facade** (`src/neuroos/api/contracts.py`): Confirm `NeuroOSBackend` cleanly wraps all six modules and `SimulationRequest(use_sparse=True)` applies spectral normalization properly.
- [ ] **Lockfile & provenance**: Confirm `requirements.lock.txt` pins exact versions and `ProvenanceManifest` captures `git_sha`, checksums, seeds, and `EpistemicStatus`.

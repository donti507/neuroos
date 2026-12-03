# NeuroOS (Phase 3 Review Package)

**NeuroOS** is an independent, Python-first scientific research platform for connectome-constrained neural circuit modelling, reconstruction-aware uncertainty quantification, causal mechanism probing, function-aware proofreading prioritization, information-gain experimental design, and reproducible neuroscience benchmarking.

> **Reference Boundary:** Original research repositories and large raw datasets (`references/`) are excluded from this review archive. Instructions for obtaining them are below.

---

## 1. Architecture (Six Interconnected Modules + Core/API)

- **`neuroos.core`** (`src/neuroos/core/`): Shared data contracts (`ConnectomeGraph`, `CircuitParams`, `SimResult`, `ProvenanceManifest`, `EpistemicStatus`) and dataset adapters (`ChessFlyZipAdapter`, `LocalTableConnectomeAdapter`, `NWBPhysiologyAdapter`, plus ABCs for FlyWire/BANC/neuPrint/DANDI/Biomni).
- **`neuroos.twin`** (`src/neuroos/twin/`): **Module 1 (NeuroTwin)** — 2-microstep leaky ReLU rate simulator (`simulate_hold`), parameter mapping (`transplant_params`), ring settling (`settle_ring`), Fix C cell-type gain refitting (`refit_cell_type_gains`), MSD diffusion calibration (`fit_msd_diffusion`), DANDI 000289 EPG bump metrics (`extract_epg_bump_metrics`), and exploratory stochastic/gain-controlled models (`simulate_stochastic_and_gain_controlled`).
- **`neuroos.trust`** (`src/neuroos/trust/`): **Module 2 (NeuroTrust)** — MDS compass positioning (`infer_compass_positions`), oriented angular wiring-map distance, Fix A depth-matched distances (`depth_matched_distance`), slow-subspace drift theory (`predict_slow_subspace_drift`, `slow_projection_checked`), and exploratory M1/M5/non-normal/specificity methods (`exploratory_extensions.py`).
- **`neuroos.causal`** (`src/neuroos/causal/`): **Module 3 (NeuroCausal)** — Ring-attractor geometry (PCA variance, Ripser $H_1$ persistent homology, winding, radius CV) and `IN_SILICO_CAUSAL` silencing interventions (`run_silencing_intervention`).
- **`neuroos.proof`** (`src/neuroos/proof/`): **Module 4 (NeuroProof)** — Slow-subspace synapse drift sensitivity (`score_synapse_drift_sensitivity`), central finite-difference verification (`verify_sensitivity_finite_difference`), and same-fly release diff auditing (`audit_release_diff`).
- **`neuroos.experiment`** (`src/neuroos/experiment/`): **Module 5 (NeuroExperiment)** — Dependence-aware statistics (`exact_unordered_pair_permutation`, `exact_fly_sign_flip`, `exact_animal_label_permutation`, `tost_equivalence_ci`) and Bayesian EIG (`gaussian_linear_eig`, `hierarchical_fly_eig`, `nested_mc_gaussian_eig`, `design_next_experiment`).
- **`neuroos.reproduce`** (`src/neuroos/reproduce/`): **Module 6 (NeuroReproduce)** — `ProvenanceManifest` builder/serializer and 46-case `reference.json` parity gate (`verify_reference_parity`).
- **`neuroos.api`** (`src/neuroos/api/contracts.py`): Stateless backend API facade (`NeuroOSBackend`) and typed `SimulationRequest` contract.
- **`neuroos.pipelines`** (`src/neuroos/pipelines/fly_compass_milestone.py`): End-to-end 6-module *Drosophila* compass milestone.

---

## 2. Installation

Requires **Python >= 3.11** (verified on Python `3.12.10`).

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.lock.txt
pip install -e . --no-deps
```

Optional extras (`pyarrow` for Parquet, `pynwb`/`dandi` for live NWB/DANDI) can be installed via `pip install -e ".[nwb]"`.

---

## 3. Obtaining Required Reference Data

To run the full reference parity and integration tests, place the read-only `references/` directory at the repository root:

1. **ChessFly** (`references/chessfly/`):
   ```bash
   git clone https://github.com/donti507/chessfly.git references/chessfly
   ```
   Provides `new_study/networks/hd_networks_all.zip`, `new_study/results_v3/stage4d_params.npz`, `new_study/results/difference_decomposition.csv`, `new_study/results_v3/fixB_stats.csv`, and `new_study/results/fly_data/`.
2. **ConnectomeTwin** (`references/connectometwin/`):
   Provides `connectometwin/web/data/reference.json`, `maps.json`, and the 7 exported `<version>.json` files for the 46-case parity gate.
3. **External Review Archive** (`research/external_review/review_scripts_and_outputs.zip`, optional for `test_reproduce_claude_exploratory_aucs`):
   Contains `h3_alt_table.csv` and `rho_theta.csv` used to verify the exploratory M1 AUCs.

*(Unit tests in `tests/test_audit_independent.py` and `tests/test_phase2_hardening.py` that use synthetic/analytical fixtures run even without `references/`.)*

---

## 4. Running Tests & Benchmarks

```bash
# Full test suite (39 tests, including 46-case reference.json parity)
python -m pytest

# Phase 2 & Phase 3 regression tests only
python -m pytest tests/test_phase2_hardening.py tests/test_phase3_intelligence.py

# Benchmarks (included under research/audit/benchmarks/)
python research/audit/benchmarks/benchmark_phase2.py
```

See `AGENTS.md` for permanent scientific/engineering standards and `research/audit/INDEPENDENT_REVIEW_CHECKLIST.md` for the verification checklist.

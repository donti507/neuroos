# NeuroOS

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/donti507/neuroos/blob/main/notebooks/NeuroOS_Quickstart.ipynb)

**NeuroOS** is an independent, Python-first scientific research platform for connectome-constrained neural circuit modelling, reconstruction-aware uncertainty quantification, causal mechanism probing, function-aware proofreading prioritization, information-gain experimental design, and reproducible neuroscience benchmarking.

> **Reference Boundary:** Original research repositories and large raw datasets (`references/`, `reference/`, `prereg/`) are read-only and excluded from modification.

---

## 1. Module Tiers & `NEUROOS_EXPERIMENTAL`

- **CORE Modules (Always Enabled):**
  - **`neuroos.twin`** (`src/neuroos/twin/`): **NeuroTwin** (2-microstep leaky ReLU rate simulator, parameter mapping, ring settling, Fix C cell-type gain refitting, MSD diffusion calibration, DANDI 000289 EPG bump metrics).
  - **`neuroos.trust`** (`src/neuroos/trust/`): **NeuroTrust** (MDS compass positioning, oriented angular wiring-map distance, Fix A depth-matched distances, slow-subspace drift theory, `chain_rule_2step` Jacobian spectrum).
  - **`neuroos.causal`** (`src/neuroos/causal/`): **NeuroCausal** (Ring-attractor geometry, Ripser $H_1$ persistent homology, `IN_SILICO_CAUSAL` silencing interventions).
  - **`neuroos.proof`** (`src/neuroos/proof/`): **NeuroProof** (Slow-subspace synapse drift sensitivity, central finite-difference verification, same-fly release diff auditing).
  - **`neuroos.experiment`** (`src/neuroos/experiment/`): **NeuroExperiment** (Dependence-aware permutations, TOST equivalence, Bayesian EIG).
  - **`neuroos.reproduce`** (`src/neuroos/reproduce/`): **NeuroReproduce** (`ProvenanceManifest` builder/serializer and 46-case `reference.json` parity gate).
- **EXPERIMENTAL Modules (`NEUROOS_EXPERIMENTAL=1`, default off):**
  - `BioLab`, `ComparativeLab`, `ComputeLab`, `LabHub`, `NeuroAI`, `NeuroStudio`, `NeuroVault`, `NeuroReview`, `NeuroNotebook`, whole-brain explorer, and extensions.
  - When `NEUROOS_EXPERIMENTAL` is off (default), experimental API routes return HTTP `404` and experimental frontend tabs are hidden. When enabled, every experimental output carries status `EXPERIMENTAL`.
  - See [docs/STATUS.md](docs/STATUS.md) for full module status, test coverage, and open issues.

- **`neuroos.core`** (`src/neuroos/core/`): Shared data contracts and dataset adapters.
- **`neuroos.api`** (`src/neuroos/api/`): Versioned FastAPI application and typed contracts.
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

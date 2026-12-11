# Session Log: Science Core 1 (`science-core-1`)

## Goal
Upgrade `neuroos/perturb.py` with evidence-based connectome-error models, shared-seed null baselines, and a TOST + Benjamini-Hochberg robustness verdict (`ROBUST` / `FRAGILE` / `INCONCLUSIVE`, status `EXPERIMENTAL`), with all parameters stored in a single cited table file (`src/neuroos/perturb_params.json`).

## Acceptance Criteria
1. All literature-derived parameters live in `src/neuroos/perturb_params.json` with explicit citations (no numbers hidden in code).
2. `weight_dependent_dropout` implements Schlegel et al. (2024) survival curve + presets `"technical"`, `"left_right"`, `"cross_individual"`.
3. `transmitter_sign_flip` implements Eckstein et al. (2024) FAFB neurotransmitter error pattern (`glutamate <-> GABA` confusion, 94% per-neuron accuracy).
4. `asymmetric_input_loss` implements Dorkenwald et al. (2024) FlyWire asymmetry (93.7% presynapses vs 44.7% postsynapses attached).
5. `degree_preserving_shuffle` and `cell_type_block_shuffle` provide shared-seed null baselines reported next to every robustness score.
6. `neuroos/report/verdict.py` implements TOST equivalence testing (margin from user or `"technical"` preset), Benjamini-Hochberg FDR correction across outputs, effect sizes, and `ROBUST` / `FRAGILE` / `INCONCLUSIVE` labels (all `EXPERIMENTAL`).
7. `tests/test_science_core_1.py` verifies every model and statistic against independent calculations under `python -O` with zero `assert` statements in `src/`.

## Files Changed
- `src/neuroos/perturb_params.json`
- `src/neuroos/perturb.py`
- `src/neuroos/report/verdict.py`
- `src/neuroos/report/__init__.py`
- `src/neuroos/cli.py`
- `pyproject.toml`
- `tests/test_science_core_1.py`

## Verification Commands & Outcomes
- `.venv/bin/python -O -m pytest tests/test_science_core_1.py tests/test_perturb.py`: `11 passed` in 2.53s.

# Session Log: L6 Perturbations (`l6-perturbations`)

## Goal
Add `src/neuroos/perturb.py` with 7 connectome-error models returning `(CircuitData, PerturbationProvenance)`, wire `neuroos perturb` CLI with `EXPERIMENTAL` report output, and test every model against independent calculations.

## Acceptance Criteria
1. `src/neuroos/perturb.py` implements `version_swap`, `synapse_threshold`, `edge_dropout`, `false_edges`, `weight_noise`, `missing_neurons`, and `cross_fly_swap`, each returning `(CircuitData, PerturbationProvenance)` with `status="EXPERIMENTAL"` and named-exception validation (zero `assert`).
2. `neuroos perturb --circuit DIR --model <name> ... --out DIR` writes perturbed `edges.csv`, `neurons.csv`, `report.json`, and `report.html` with `EXPERIMENTAL` status and recorded perturbation parameters.
3. `tests/test_perturb.py` verifies `edge_dropout` within binomial 99.9% interval, `synapse_threshold` monotonicity and exactness, `false_edges`, `weight_noise`, `missing_neurons`, `version_swap`, `cross_fly_swap`, seed reproducibility, and CLI output under `python -O`.

## Files Changed
- `src/neuroos/perturb.py`
- `src/neuroos/cli.py`
- `tests/test_perturb.py`

## Verification Commands & Outcomes
- `.venv/bin/python -O -m pytest tests/test_perturb.py tests/test_own_circuit.py`: `11 passed` in 2.85s.

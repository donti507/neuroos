# Budget-Aware Optimization Report (NeuroOptimizer)

**Epistemic Status:** `EXPLORATORY` / `IN_SILICO_CAUSAL`  
**Module:** [`neurooptimizer.py`](file:///e:/NeuroOS/src/neuroos/ai/neurooptimizer.py)  
**Function:** `run_budget_optimization`  
**API Endpoint:** `POST /api/v1/ai/optimize`  
**SDK Method:** `NeuroOSClient.ai_optimize`

## 1. Purpose & Formulation

`NeuroOptimizer` performs budget-constrained parameter optimization for NeuroOS neural simulations under explicit run budgets. Rather than running an exhaustive grid search, it compares a uniform random-search baseline against a Gaussian-Process Lower Confidence Bound (`GP-LCB`) surrogate-guided acquisition loop and evaluates multi-fidelity transfer between low-fidelity and high-fidelity simulation runs.

## 2. Observed Benchmark Results

From executing [`11_neuroai_autonomous_discovery.ipynb`](file:///e:/NeuroOS/notebooks/11_neuroai_autonomous_discovery.ipynb) (`task-1778`, exit code `0`):

| Method / Metric | Observed Value | Notes |
| --- | --- | --- |
| `random_search_best` | `amplitude_na=2.7294`, `loss_hz=20.0` | Baseline uniform sampling |
| `gp_guided_best` | `amplitude_na=2.4027`, `loss_hz=10.0` | GP-LCB surrogate-guided selection |
| `low_vs_high_fidelity_spearman` | `-0.4069` | Multi-fidelity rank correlation check |

## 3. Scientific Interpretation & Guardrails

- On the tested notebook workload, `GP-LCB` achieved lower loss (`10.0 Hz`) than the random-search baseline (`20.0 Hz`) within the same evaluation budget.
- However, the observed `low_vs_high_fidelity_spearman = -0.4069` demonstrates that low-fidelity proxies do **not** reliably preserve high-fidelity parameter rankings in this regime. NeuroOptimizer explicitly surfaces this correlation metric so researchers do not blindly trust multi-fidelity warm-starting when rank correlation is negative or weak.
- All outputs are computational optimization results (`IN_SILICO_CAUSAL` / `EXPLORATORY`) and require high-fidelity verification and biological validation before drawing mechanistic conclusions.

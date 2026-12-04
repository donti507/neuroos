# Computational Budget Engine — NeuroBudget (Phase 5J Track I)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`budget.py`](file:///e:/NeuroOS/src/neuroos/compute/budget.py) (`NeuroBudgetEngine`)  
**Notebook:** [`20_budget_aware_scientific_experiments.ipynb`](file:///e:/NeuroOS/notebooks/20_budget_aware_scientific_experiments.ipynb)

## 1. Resource Budget Enforcement

`NeuroBudgetEngine.check_admission` enforces `max_cpu_hours`, `max_gpu_hours`, `max_wall_clock_s`, `max_memory_mb`, `max_concurrent_jobs`, and optional `max_cost_usd` (only when `unit_price_per_hour_usd` is explicitly provided; `verified_cost_usd` remains `None` otherwise). Failed jobs are accounted for in `budget_ledger`.

## 2. Proxy-Reliability Budget Policy

`evaluate_proxy_budget_policy(-0.4069)` returns `proxy_reliable: False`, `allocation_strategy: "DIRECT_HIGH_FIDELITY_WITHIN_BUDGET"`, ensuring unreliable low-fidelity proxies never misdirect budget.

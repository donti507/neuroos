# NeuroOS Phase 5H — Automated Experiment Engine

Implemented in `src/neuroos/ai/auto_experiment.py` (`POST /api/v1/ai/auto-experiment/plan` and `/execute`):
- **DAG Structure:** `baseline_twin` -> `biophys_baseline` & `causal_intervention`, enforcing `max_budget_runs` (`400 BAD_REQUEST` when exceeded).
- **Human Approval Gate:** Calling `/execute` with `approved=false` returns `status: "awaiting_approval"` and the full inspectable DAG without executing tools.
- **Post-Execution Reliability Audit:** Automatically runs `evaluate_scientific_reliability()` on the completed DAG, preserving `confirmatory_eligible: false` for `IN_SILICO_CAUSAL` ablations.

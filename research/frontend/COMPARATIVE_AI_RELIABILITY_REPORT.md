# Comparative AI & Phase 5H Reliability Report (Phase 5I Tracks K & P)

**Epistemic Status:** `EXPLORATORY`  
**Modules:** [`comparative_ai.py`](file:///e:/NeuroOS/src/neuroos/ai/comparative_ai.py), [`evidence.py`](file:///e:/NeuroOS/src/neuroos/ai/evidence.py), [`neurooptimizer.py`](file:///e:/NeuroOS/src/neuroos/ai/neurooptimizer.py)

## 1. Resolution of Phase 5H Optimizer Proxy Anomaly (`rho = -0.4069`)

Investigation of [`neurooptimizer.py`](file:///e:/NeuroOS/src/neuroos/ai/neurooptimizer.py) identified why the 20 ms low-fidelity proxy produced `low_vs_high_fidelity_spearman = -0.4069` in Phase 5H: at 20 ms, a single boundary spike quantizes firing rate to `50 Hz` (`1 / 0.02 s`) vs. `0 Hz`, inverting `abs(rate - 30 Hz)` relative to 100 ms evaluations.

**Implemented Gate (`Track P`):** `run_budget_optimization` now computes `proxy_reliable = (spearman_r >= 0.5)` and returns `proxy_action = "REJECT_LOW_FIDELITY_PROXY_USE_DIRECT_HIGH_FIDELITY"` whenever rank correlation fails, preventing misleading low-fidelity proxies from guiding expensive runs.

## 2. Cross-Species AI Guardrails (`Track K`)

- **Claim Scoping (`run_comparative_ai_query`):** Every claim explicitly records `species`, `specimen_id`, `dataset_id`, `modality`, `completeness_fraction`, and `limitations` (verified in [`17_ai_comparative_hypothesis_testing.ipynb`](file:///e:/NeuroOS/notebooks/17_ai_comparative_hypothesis_testing.ipynb)).
- **Overgeneralization Detection (`detect_cross_species_overgeneralization`):** Automatically flags extrapolations from *Drosophila*/*C. elegans* to vertebrate/human biology without cross-species validation, and flags any claim describing partial cortical volumes (`H01`, `MICrONS`) as whole-brain connectomes.

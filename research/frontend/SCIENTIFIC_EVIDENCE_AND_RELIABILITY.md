# Scientific Evidence and Reliability Report

**Epistemic Status:** `ESTABLISHED_V2` / `V3_AUDIT` / `EXPLORATORY`  
**Module:** [`evidence.py`](file:///e:/NeuroOS/src/neuroos/ai/evidence.py)  
**Functions:** `holm_bonferroni`, `evaluate_scientific_reliability`  
**API Endpoint:** `POST /api/v1/ai/evidence/audit`

## 1. Epistemic Provenance & Anti-Promotion Gate

NeuroOS Phase 5H enforces strict separation between computational observations and established biological claims:

- Every AI output, hypothesis, and automated experiment report carries an explicit `EpistemicStatus` (`ESTABLISHED_V2`, `V3_AUDIT`, `CONFIRMATORY_PASSED`, `CONFIRMATORY_FAILED`, `EXPLORATORY`, `IN_SILICO_CAUSAL`).
- `evaluate_scientific_reliability` implements an **anti-promotion gate** so `IN_SILICO_CAUSAL` or `EXPLORATORY` computational findings are never automatically promoted to confirmed biological causality.

## 2. Multiple-Comparison & Dependence Guardrails

- **Holm-Bonferroni Correction:** `holm_bonferroni` adjusts p-values across families of simultaneous hypothesis tests to control family-wise error rate.
- **Dependence-Aware Warnings (Phase 3 Fix B):** `evaluate_scientific_reliability` checks sample/cluster structure and emits explicit Phase 3 Fix B `K=4` dependence warnings whenever small-sample or clustered connectome observations risk inflated significance under naive independence assumptions.
- **Hypothesis Ranking Disclaimer:** [`hypothesis.py`](file:///e:/NeuroOS/src/neuroos/ai/hypothesis.py) (`generate_and_rank_hypotheses`) emits all 11 required hypothesis fields along with an explicit non-probability ranking disclaimer stating that heuristic scores are prioritization aids, not posterior probabilities.

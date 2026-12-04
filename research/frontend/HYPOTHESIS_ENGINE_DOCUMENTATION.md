# NeuroOS Phase 5H — Hypothesis Engine Documentation

Implemented in `src/neuroos/ai/hypothesis.py` (`GET /api/v1/ai/hypotheses`):
- Every hypothesis carries all 11 required fields: `scientific_question`, `supporting_evidence`, `proposed_mechanism`, `null_hypothesis`, `alternative_hypothesis`, `testable_prediction`, `required_experiment`, `expected_outcome_metric`, `potential_confounders`, `falsification_criteria`, and `scientific_limitations`.
- Transparent weighted ranking across `evidence_support` (`0.35`), `falsifiability` (`0.30`), `compute_feasibility` (`0.20`), and `novelty` (`0.15`), with explicit disclaimer that ranking scores are **not** calibrated probabilities of biological truth.

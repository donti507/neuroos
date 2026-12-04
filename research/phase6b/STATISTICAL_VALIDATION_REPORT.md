# Statistical Validation Report

## 1. Dependence-Aware Inference

- Seed-level and directed connectome-pair observations are never treated as independent samples; animal-clustered / exact pair-block permutations (`Fix B`) remain enforced.

## 2. Multiple-Testing & Equivalence Checks (`P6A-F06` Remediation)

- **Holm-Bonferroni (`neuroos.ai.evidence.holm_bonferroni`)**:
  - Verified exact adjusted $p$-values and monotonicity enforcement on `[0.03, 0.01, 0.04, 0.20]` ($\alpha = 0.05$) in `tests/test_phase6b_remediation.py::test_p6a_f06_strong_holm_bonferroni_and_anti_promotion_assertions`.
- **TOST Equivalence (`neuroos.experiment.design.tost_equivalence_ci`)**:
  - Verified equivalence-within-margin behavior in `run_phase6b_verification.py`.
- **Anti-Promotion Guard (`evaluate_scientific_reliability`)**:
  - Verified that `IN_SILICO_CAUSAL` claims with $n_{\text{animals}} = 4$ remain `confirmatory_eligible == False` with explicit `promotion_blockers`.

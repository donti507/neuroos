# Statistical Methodology Review (Phase 6A)

- **TOST Equivalence (`tost_equivalence_ci`):** Independent 2,000-trial Monte Carlo at boundary $\mu = \text{margin}$ ($n=4$) measured empirical Type-I error = **`0.0475`** ($\le 0.05$ nominal).
- **Holm-Bonferroni (`holm_bonferroni`):** Exact step-down monotonicity verified (`[0.04, 0.09, 0.09, 0.20]`).
- **Pseudoreplication & Power Limits:** Fix B exact animal-level sign-flip enforces $K=4$ fly clustering ($p_{\min} = 1/16 = 0.0625$ one-sided), preventing treating simulation seeds or neurons as independent animals.
- **Preregistration Integrity:** Preregistration v2 `H2` and `H3` failures remain preserved; `PREREGISTRATION_V3_PHASE3.md` remains unmodified.

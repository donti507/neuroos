# Preregistered Follow-Up Experiments

## 1. Status of Preregistration v2 (`H1`–`H3`)

- **H1 (`CONFIRMATORY_PASSED`)**: Preserved without modification.
- **H2 & H3 (`CONFIRMATORY_FAILED`)**: Preserved as failed confirmatory hypotheses per `references/chessfly/new_study/results_v3/confirm_h1_h3_summary.txt`.
- **Behavioral Scope Limit ($K=4$)**: Explicitly retained in all claim-reliability evaluations.

## 2. Feasibility of Preregistration v3 (Fresh Seeds `3–5`)

- Inspection of `references/connectometwin/` (`stage4d_params.npz`) confirmed that only frozen `seeds 0–2` are present locally (`g_neuron`, `g_type`, `Wc`, `bc`, `wv`, `bv`, etc.).
- Fresh Stage 4d networks (`seeds 3–5`) do **not** exist in the repository and were **not** fabricated.
- Executing a true fresh-seed confirmatory study requires training new Stage 4d connectome-constrained networks from scratch on the full training curriculum, which remains a Phase 6C / post-release research milestone.

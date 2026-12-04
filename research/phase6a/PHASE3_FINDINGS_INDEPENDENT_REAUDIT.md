# Phase 3 Findings Independent Re-Audit

**Evidence:** [`math_and_phase3_reaudit.json`](file:///e:/NeuroOS/research/phase6a/evidence/math_and_phase3_reaudit.json)

| Phase 3 ID | Re-Audit Result | Observed Adversarial Probe |
| --- | --- | --- |
| **C-1** (cross-fly mapping) | **Confirmed Remediated** | `c1_all_12_ok = true` across all 12 directed fly pairs |
| **C-2** (bump-loss definition) | **Confirmed Remediated** | `bump_lost_vs_settled_ring` separated from `readout_amp_ratio_flag` |
| **H-1** (`python -O` parity gate) | **Confirmed Remediated** | `ParityError` raised at `tol=1e-9`; `python -O` ran `46/46` (`0.000482°`) |
| **H-2** (`alternative` validation) | **Confirmed Remediated** | `alternative="two-sided"` raised `ValueError` |
| **H-5** (spectral instability) | **Confirmed Remediated** | `lam1_prod_state0 = 1.000846` (> 1.0) reported per-state; see `P6A-F01` for 1-step vs 2-step note |
| **H-6** (`tost_equivalence_ci` n=4) | **Confirmed Remediated** | 2,000-trial Monte Carlo boundary Type-I error = `0.0475` ($\le 0.05$) |
| **H-7** (`CONFIRMATORY_PASSED` guard) | **Confirmed Remediated** | Invalid prediction with `CONFIRMATORY_PASSED` blocked |
| **H2 & H3** (Preregistration v2) | **Remain UNRESOLVED / FAILED** | Affect any claim of universal post-refit or bump-loss predictability |

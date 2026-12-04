# Independent Scientific Reproduction

## 1. Reproducibility Checks Executed in Phase 6B

1. **46-Case Reference Parity (`python -O`)**: `verify_reference_parity(ChessFlyZipAdapter('references'), 0.05)` passed (`max_abs_diff_deg = 0.000482° < 0.05°`).
2. **Independent Finite-Difference Jacobian Check (`P6A-F01`)**: `chain_rule_2step` matches independent central FD ($\epsilon = 10^{-6}$) on FAFB `seed=0` state 0 to `5.743e-11`.
3. **Analytical `exp_euler` Check (`P6A-F01`)**: `round_traces=False` matches the closed-form RC membrane solution to `0.0` mV.
4. **DANDI 000289 11-Fly Behavioral Split**: Reproducibly executed via `research/phase6b/scripts/run_phase6b_verification.py` (`research/phase6b/evidence/phase6b_verification.json`).
5. **Distributed `gloo` DDP Equivalence (`P6A-F05`)**: 2-rank DDP spike counts match single-process reference (`max_per_neuron_spike_diff == 0`).

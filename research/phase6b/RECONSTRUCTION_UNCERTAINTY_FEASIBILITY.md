# Reconstruction Uncertainty Feasibility

## 1. Monte-Carlo Edge-Dropout Experiment

Executed in `research/phase6b/scripts/run_phase6b_verification.py`:
- **Samples:** `n_mc_samples = 10`
- **Binomial Edge Retention Probability:** $p = 0.95$
- **Mean Relative Frobenius Perturbation:** `0.04415`
- **Std Relative Frobenius Perturbation:** `0.00026`

## 2. Feasibility Conclusion

Monte-Carlo binomial edge-dropout propagation is computationally inexpensive ($\approx 10\,\mathrm{ms}$ for 10 samples on the FAFB subcircuit) and captures finite-sampling variance. However, true posterior edge-existence probabilities require per-synapse CAVE confidence scores (`cleft_score` / `connection_score`) which are not bundled in the local ChessFly zip archive.

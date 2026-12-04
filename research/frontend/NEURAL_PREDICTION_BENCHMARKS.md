# NeuroOS Phase 5H — Neural Prediction Benchmarks (`NeuroPredict`)

Implemented in `src/neuroos/ai/neuropredict.py` (`POST /api/v1/ai/predict`):
- Generates simulation-derived single-neuron silencing deltas (`delta_rate_hz`) from FAFB `433`-neuron LIF simulations (`24` sampled neurons, `75/25` train/test split, zero leakage).
- Benchmarks **Ridge Regression**, **Random Forest Regressor**, and **Gaussian Process Regressor** (with predictive uncertainty `gp_mean_uncertainty_hz = 0.0033 Hz` and standardized `max_test_ood_zscore = 1.423` in Notebook 11).
- Strictly labelled as simulation-trained, never as an experimentally validated biological predictor.

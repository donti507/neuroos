# NeuroOS Phase 5G — Synaptic Plasticity Report

Implemented in `src/neuroos/biophys/plasticity.py` (`POST /api/v1/biophys/plasticity`):
- **Pair-Based STDP:** Pre/post exponential traces (`tau_plus = tau_minus = 20 ms`, `A_plus = 0.015`, `A_minus = 0.012`) with analytical STDP window (`dw > 0` for `dt > 0`, `dw < 0` for `dt < 0`) verified in `test_stdp_window_bounded_plasticity_and_modules`.
- **Short-Term Plasticity (Tsodyks-Markram):** Facilitation (`u`) and depression (`x`) recovery dynamics.
- **Homeostatic Synaptic Scaling & Neuromodulation:** Multiplicative rate-target scaling (`target_rate_hz = 20.0 Hz`) + `neuromodulator_gain`.
- **Boundedness Safeguard:** Weights strictly clamped to `[w_min, w_max] = [0.0, 1.5]` (`0.5 -> 0.5306` in Notebook 8, `bounded_within_limits: True`).

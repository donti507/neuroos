# NeuroOS Phase 5H — Model Calibration Report (`NeuroFit`)

Implemented in `src/neuroos/ai/neurofit.py` (`POST /api/v1/ai/fit`):
- Fits LIF parameters `(tau_m_ms, r_m_mohm)` against synthetic ground-truth voltage traces using `scipy.optimize.differential_evolution` (`maxiter=12, popsize=6`) or `random_search` with a 50/50 temporal train/validation split.
- **Identifiability Finding:** On a single constant-current trace, `(tau_m_ms, r_m_mohm)` exhibit correlated `R_m / tau_m` trade-offs (`maxiter=4` in Notebook 11 yielded `val_mse = 1.31 mV^2` with `tau_abs_err = 9.55 ms`; `maxiter=12` tightens recovery within `< 5.0`).
- **Epistemic Boundary:** Synthetic ground-truth recovery only; never claimed as experimental calibration.

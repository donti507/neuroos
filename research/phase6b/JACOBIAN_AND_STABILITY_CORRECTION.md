# Jacobian and Stability Correction (`P6A-F01`)

## 1. Problem Identified in Phase 6A

In Phase 6A, `jacobian_spectrum` in `src/neuroos/trust/slow_subspace.py` evaluated the 1-microstep Jacobian $J_1$ at $h_0$ and squared it ($J_1^2$), which is exact only when $h_0$ is an exact fixed point ($h_1 = h_0$). On points along the ring manifold with small residual drift, the true 2-microstep discrete map is:

$$h_1 = (1 - \alpha) h_0 + \alpha (\mathrm{ReLU}(h_0) W_{\mathrm{eff}} + u), \qquad h_2 = (1 - \alpha) h_1 + \alpha (\mathrm{ReLU}(h_1) W_{\mathrm{eff}} + u)$$

whose Jacobian by the chain rule is $J_{\mathrm{2step}}(h_0) = J(h_0) J(h_1)$ (in row-vector convention).

Additionally, `run_biological_simulation` in `src/neuroos/biophys/engine.py` rounded `v_traces_mv` to 4 decimal places (`1e-4` mV) unconditionally, masking exact `exp_euler` machine-precision convergence.

## 2. Phase 6B Remediation

1. **`src/neuroos/trust/slow_subspace.py`**:
   - Extended `jacobian_spectrum(..., mode: str = "equilibrium_j1_sq", bias_u: np.ndarray | None = None)`.
   - Default `"equilibrium_j1_sq"` preserves backward-compatible Phase 5/6A behavior.
   - New `"chain_rule_2step"` computes $h_1$ using `bias_u` (defaulting to zeros if omitted) and evaluates $J(h_0) @ J(h_1)$.
   - Invalid `mode` values raise `ValueError`.
2. **`src/neuroos/biophys/models.py` & `src/neuroos/biophys/engine.py`**:
   - Added `round_traces: bool = True` to `SimulationConfig`.
   - When `round_traces=False`, `v_traces_mv` is returned at full `float64` precision.

## 3. Independent Verification (`research/phase6b/evidence/phase6b_verification.json`)

- **FAFB `seed=0`, `noise=0.0`, ring state 0**:
  - $|\lambda_1|$ (`equilibrium_j1_sq`): `1.0008461250749197`
  - $|\lambda_1|$ (`chain_rule_2step`): `0.9691099847521005`
  - $|\lambda_1|$ (independent central finite differences, $\epsilon = 10^{-6}$): `0.9691099846946659`
  - Absolute discrepancy (`chain_rule_2step` vs central FD): `5.743461262142091e-11`
- **Biophysical `exp_euler` (`round_traces=False`, 1 neuron, $\tau_m = 20\,\mathrm{ms}$, $R_m = 10\,\mathrm{M\Omega}$, $I = 1.0\,\mathrm{nA}$, $T = 40\,\mathrm{ms}$)**:
  - Absolute error vs analytical solution: `0.0` mV.

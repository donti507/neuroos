# External Simulator Comparison

## 1. Tooling Availability

- `brian2` is **not installed** in the local Python 3.12 environment (`importlib.util.find_spec("brian2")` is `None`), and external package installation is blocked by the host proxy.

## 2. Independent Analytical & Finite-Difference Cross-Checks

In place of an external simulator binary, NeuroOS numerical integrators and Jacobians were cross-checked against independent first-principles mathematical references:

- **Exponential Euler (`exp_euler`, `round_traces=False`)**: Verified against the exact closed-form RC membrane solution $V(T) = V_{\text{rest}} + R_m I (1 - e^{-T/\tau_m})$ (`abs_err = 0.0` mV at $T = 40\,\mathrm{ms}$).
- **Composed 2-Microstep Jacobian (`chain_rule_2step`)**: Verified against an independent central finite-difference Jacobian ($\epsilon = 10^{-6}$) on FAFB `seed=0` (`|\lambda_1|` diff `5.743e-11`).
- **Distributed `gloo` DDP Simulation**: Verified exact spike-count parity (`max_per_neuron_spike_diff == 0`) between 2-rank DDP and single-process reference.

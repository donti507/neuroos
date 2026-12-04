# Numerical Simulation Accuracy Report (Phase 6A)

**Evidence:** [`numerical_bio_gpu_audit.json`](file:///e:/NeuroOS/research/phase6a/evidence/numerical_bio_gpu_audit.json)

- **Passive RC Convergence (`v_exact = -56.353353 mV`):**
  - `euler`: `0.1376 mV` (`dt=2.0`) → `0.0683 mV` (`dt=1.0`) → `0.0340 mV` (`dt=0.5`) → `0.0170 mV` (`dt=0.25`) — exact first-order $O(\Delta t)$ convergence.
  - `exp_euler`: `4.72e-5 mV` across all $\Delta t$ (floor set by 4-decimal `np.round` on `v_traces_mv`).
- **Analytical LIF Rate:** `33.6407 Hz` exact vs `33.0 Hz` discrete (`rel_err = 0.019` at `dt=0.1 ms`).
- **Hodgkin-Huxley:** Unstable `euler` at `dt=0.5 ms` guarded (`hh_unstable_guarded: true`); `rk4` at `dt=0.025 ms` stable (`80.0 Hz`).
- **Float32 vs Float64:** `f32_vs_f64_max_rate_diff_hz = 0.0` on tested 500-neuron batch.
- **External Simulators:** `brian2` / `nest` / `neuron` not installed locally (`BLOCKED_BY_MISSING_EVIDENCE` for live cross-simulator runs).

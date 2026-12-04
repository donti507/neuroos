# NeuroOS Phase 5G — Neuron Model Reference

| Model (`model_type`) | Equations / State Variables | Solvers Supported | Device Support | Analytical / Reference Verification |
|---|---|---|---|---|
| **Rate-Based (`rate`)** | `tau_m dV/dt = -V + max(0, I_tot)` | `euler` | CPU & CUDA | Verified CPU/GPU equivalence (`< 1e-6`) |
| **Leaky Integrate-and-Fire (`lif`)** | `tau_m dV/dt = -(V - V_rest) + R_m I_tot`, reset + `t_ref` | `euler`, `exp_euler` | CPU & CUDA | Verified against analytical RC passive curve & analytical F-I formula (`test_phase5g_biophys.py`) |
| **Adaptive Exponential (`adex`)** | `V` + `Delta_T exp((V - V_th)/Delta_T)` + adaptation `w` | `euler` | CPU & CUDA | Verified spiking & CPU/GPU equivalence (`< 1e-6`) |
| **Izhikevich (`izhikevich`)** | `0.04 V^2 + 5 V + 140 - u + I`, `0.5 ms` substeps | `euler` (2-substep) | CPU & CUDA | Verified spiking & CPU/GPU equivalence (`< 1e-6`) |
| **Hodgkin-Huxley (`hodgkin_huxley`)** | `V, m, h, n` (`g_Na=120, g_K=36, g_L=0.3`), `dt <= 0.05 ms`, `N <= 512` | `rk4`, `euler` | CPU Reference | Verified action potentials & `dt_ms <= 0.05` stability guard |

*Synapses:* Current-based (`i_syn * exp(-dt/tau_syn) + W @ pre`) and Conductance-based (`g_exc*(E_exc - V) + g_inh*(E_inh - V)`).

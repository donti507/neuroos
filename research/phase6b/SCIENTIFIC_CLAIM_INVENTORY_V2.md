# Scientific Claim Inventory V2

| Claim | Epistemic Status | Verification Basis | Limitations |
| --- | --- | --- | --- |
| ConnectomeTwin 46-case angular trajectory parity ($\le 0.05^\circ$) | `ESTABLISHED_V2` | `python` and `python -O` parity (`0.000482°`) | Deterministic/frozen `seeds 0–2` only |
| ChessFly v3 H1 (`CONFIRMATORY_PASSED`) & H2/H3 (`CONFIRMATORY_FAILED`) | `CONFIRMATORY_PASSED` / `CONFIRMATORY_FAILED` | `references/chessfly/new_study/results_v3/` | $K=4$ behavioral scope; no fresh `seeds 3–5` locally |
| Composed 2-microstep Jacobian (`chain_rule_2step`) matches central FD | `ESTABLISHED_V2` / `V3_AUDIT` | `5.743e-11` diff vs central FD on FAFB state 0 | Local linearization only |
| `exp_euler` machine-precision convergence (`round_traces=False`) | `ESTABLISHED_V2` | `0.0` mV error vs exact RC solution | Uncalibrated to intracellular patch-clamp NWB (`P6A-F02`) |
| Windows `gloo` DDP spike-count equivalence | `ESTABLISHED_V2` | `max_per_neuron_spike_diff == 0` (`world_size=2`) | Single-node loopback only (`P6A-F07`) |
| DANDI 000289 behavioral noise calibration improves held-out MAE | **REFUTED (`calibration_improves_heldout: false`)** | 6 train / 5 held-out flies (`1.531` vs `0.05099 rad^2/s`) | Deterministic FAFB `seed=0` drift dominates |

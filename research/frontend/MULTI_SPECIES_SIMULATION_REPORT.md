# Multi-Species Biological Simulation Report (Phase 5I Track J)

**Epistemic Status:** `EXPLORATORY` / `IN_SILICO_CAUSAL`  
**Module:** [`simulation.py`](file:///e:/NeuroOS/src/neuroos/multispecies/simulation.py)  
**Functions:** `run_multispecies_simulation`, `get_multispecies_capability_matrix`

## 1. Chemical & Electrical Gap-Junction Dynamics

`run_multispecies_simulation` simulates any `MICROSCOPIC_SYNAPTIC` `UniversalConnectome` with:
- Directed chemical synapses (`nt_sign` × `chemical_adjacency` × `weight_scale`, with `delay_ms` axonal buffer).
- Symmetric electrical gap junctions ($I_{\text{gap}, i} = g_{\text{gap}} \sum_j E_{ij} (V_j - V_i)$).
- Targeted neuron ablations (`ablation_indices`) labeled `IN_SILICO_CAUSAL`.

## 2. Observed Verification Results

- **Gap-Junction Positive Control (`tests/test_phase5i_multispecies.py`):** In a 2-neuron circuit with zero chemical synapses and a single electrical edge, `g_gap=0.25` depolarized the coupled partner by `> 1.0 mV` relative to `g_gap=0.0`.
- **Drosophila `fafb` LIF Simulation (`15_multispecies_circuit_simulation.ipynb`):** `n_neurons=433`, `duration_ms=50.0`, `total_spikes=2854`, `mean_firing_rate_hz=131.8245` (explicitly labeled `EXPLORATORY_BIOLOGICAL_MODEL` — not experimentally calibrated).
- **Comparative Perturbation (`16_comparative_perturbation_experiments.ipynb`):** `baseline_hz=37.1055` vs. `ablated_hz=37.067` (5-neuron ablation at `stimulus_amplitude_na=1.2`).
- **Modality Guard:** Passing `zebrafish_zbrain_6dpf` (`MESOSCOPIC_ANATOMICAL`) raises `ValueError`.

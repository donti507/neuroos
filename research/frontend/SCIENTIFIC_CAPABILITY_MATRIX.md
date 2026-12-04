# NeuroOS Phase 5F — Scientific Capability Matrix

| Capability | Scope | Epistemic Status | Validation |
|---|---|---|---|
| **Ring-Attractor Simulation (`NeuroTwin`)** | `433`-neuron compass circuit (`fafb`, `mcns`, `hemibrain`, `banc`) | `ESTABLISHED_V2` | `46 / 46` parity gate (`max_abs_diff = 0.000482 deg`) |
| **Whole-Brain Neuron & Neuropil Index** | `139,255` FAFB v783 proofread neurons, `79` neuropils | `ANATOMICALLY_EXPLORABLE` | Verified against Zenodo `10676866` (`wb_index.db`) |
| **3D Neuropil Meshes (`FAFB14`)** | `78` JFRC2->FAFB14 PLY surfaces + `433` CTSK0001 skeletons | `ESTABLISHED_V2` | `test_phase5e_anatomy_meshes.py` + Edge CDP `59 fps` |
| **Cross-Fly & Drift Predictors (`NeuroTrust`)** | `wiring_map_distance` (`ESTABLISHED_V2`); `H1/M1/M5` (`EXPLORATORY`) | `ESTABLISHED_V2` / `EXPLORATORY` | `test_neurotrust.py`, `test_phase3_1_remediation.py` |
| **In-Silico Ablation (`NeuroCausal`)** | Targeted silencing vs matched random controls | `IN_SILICO_CAUSAL` | Never equated to biological causality |
| **Proofreading Prioritization (`NeuroProof`)** | `fafb` vs `fafb_buhmann` sensitivity + nonlinear FD | `EXPLORATORY` / `V3_AUDIT` | `test_neuroproof.py`, `test_phase5d_api.py` |
| **Animal-Level Statistics (`NeuroExperiment`)** | Exact sign-flip (`K=4` min `p=0.0625`), TOST CI, EIG | `V3_AUDIT` / `EXPLORATORY` | `test_neuroexperiment.py`, `test_phase3_1_remediation.py` |
| **Arbitrary Whole-Brain Simulation / 3D Synapses** | `138,822` non-compass neurons / `flywire_synapses_783.feather` | **Not Supported** | Blocked explicitly; never fabricated |

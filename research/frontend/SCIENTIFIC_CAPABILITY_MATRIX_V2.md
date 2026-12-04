# NeuroOS Phase 5G — Scientific Capability Matrix v2

| Capability | Status | Capability Level / Epistemic Tag | Notes & Boundaries |
|---|---|---|---|
| **ChessFly Ring-Attractor (`NeuroTwin`)** | Implemented & Verified | `ESTABLISHED_V2` / `independently_validated` | `46 / 46` ConnectomeTwin parity (`0.000482 deg`) |
| **Whole-Brain FAFB v783 Index (`139,255` neurons)** | Implemented & Verified | `anatomically_indexed` | Zenodo `10676866` + `79` neuropils (`wb_index.db`) |
| **78 FAFB14 Neuropil Meshes + 433 Skeletons** | Implemented & Verified | `ESTABLISHED_V2` | `59 fps` LOD1 WebGL2; `501` for mCNS/Hemibrain/BANC |
| **Biophysical Engine (`rate`, `lif`, `adex`, `izhikevich`, `hh`)** | Implemented & Verified | `exploratory_biological_model` (connectome) / `computationally_simulatable` (synthetic) | Generic parameters; NOT experimentally calibrated FlyWire neurons |
| **Virtual Electrophysiology (`I-clamp`, `V-clamp`, `F-I`, `PSD`)** | Implemented & Verified | `exploratory_biological_model` | Simulated LFP proxy (`mean V_m`), not biological LFP |
| **In-Silico Perturbations (`silencing`, `opto`, `lesion`, etc.)** | Implemented & Verified | `IN_SILICO_CAUSAL` | Matched random controls; not biological predictions |
| **Synaptic Plasticity (`STDP`, `STP`, `Homeostasis`)** | Implemented & Verified | `exploratory_biological_model` | Bounded `[0, 1.5]`; generic plasticity rules |
| **Nonlinear Dynamics (`Fixed-Point`, `Jacobian`, `PCA`)** | Implemented & Verified | `exploratory_biological_model` | Reports raw `max_real_eig`; optional UMAP not installed |
| **Closed-Loop Sensory (`VirtualCompassLandmarkEnv`)** | Implemented & Verified | `exploratory_biological_model` | Simplified heading loop; full FlyGym biomechanics not implemented |
| **Whole-Brain 3D Synapse Clouds & Multi-GB Skeletons** | Blocked by External Data | `501 NOT_IMPLEMENTED` | `5.36 GB` Parquet & `9.49 GB` Feather not bundled |

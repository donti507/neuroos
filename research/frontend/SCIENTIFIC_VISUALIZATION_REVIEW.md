# NeuroOS Phase 5D — Scientific Visualization Review

## 1. Visual & Epistemic Design Audit
All seven NeuroOS workspaces were inspected via live headless Microsoft Edge CDP captures at `1440x900` against the running FastAPI backend (`127.0.0.1:8000`).

### Strengths Verified
- **Anatomical Fidelity (`phase5d_anatomy.png`):** All 433 FlyWire `FAFB v783` neurons render cleanly in `FAFB14` coordinates (`+X R, -Y D, +Z P`) with Okabe-Ito cell-family coloring (`EPG`, `PEN_a`, `PEN_b`, `PEG`, `Delta7`, `ER`), interactive single-neuron inspection (`720575940604708832`, `Delta7`, `-1 (Inhibitory)`, `1,173` full segments), and explicit provenance/honesty panels.
- **Simulated vs. Biological Separation (`phase5d_twin.png`):** `NeuroTwin` labels its header `"SIMULATED OUTPUT (CUDA) · NOT BIOLOGICAL RECORDING"` and badges the EPG heatmap (`40 STEPS X 51 EPG`) with `ESTABLISHED_V2 · SIMULATED`.
- **Stability & Non-Normal Diagnostics (`phase5d_trust.png`):** `NeuroTrust` displays the 6×6 signed weight-delta matrix across `EPG, PEN_a, PEN_b, PEG, Delta7, ER` alongside the eigenvalue spectrum (`|λ₁|` vs `|λ₂|` with the `|λ| = 1.0` instability threshold line) and explicitly marks `H1/M1/M5` as `EXPLORATORY`.
- **Causal & Statistical Honesty (`phase5d_causal.png`, `phase5d_experiment.png`):** `NeuroCausal` pairs matched random controls (`75.640 deg`) against targeted `Delta7` silencing (`69.586 deg`) with `IN_SILICO_CAUSAL` disclaimers; `NeuroExperiment` surfaces the `K=4` exact sign-flip floor (`0.0625`) and Student-t 90% TOST CI (`[-7.73, 5.73] deg`).
- **Publication Exports:** CSV, SVG, JSON, PNG, and standalone Python reproduction script exports are wired directly to computed results.

## 2. Remaining Limitations
- External neuropil surface meshes (`GET /api/v1/anatomy/mesh/{version}/{region_code}`) and 3D synapse coordinate clouds (`GET /api/v1/anatomy/synapses/{version}`) remain `501 NOT_IMPLEMENTED` when offline or behind the local TLS proxy, and `mcns`/`hemibrain`/`banc` intentionally block 3D morphology substitution.

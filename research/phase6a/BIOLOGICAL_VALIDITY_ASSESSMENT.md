# Biological Validity Assessment (Phase 6A)

- **ChessFly Rate Model (433 CX neurons):** `NUMERICALLY_VERIFIED_ONLY` against `reference.json`; `PARTIALLY_VERIFIED` against `2610.29205v2` / `HANDOFF_v3` (H1 passes in 3/4 flies; H2 & H3 failed).
- **BioLab 5 Biophysical Models & Gap-Junction Multi-Species Sims:** **`BIOLOGICALLY_UNVALIDATED`** (`EXPLORATORY_BIOLOGICAL_MODEL`). Membrane capacitance, conductances, reversal potentials, and synaptic time constants are generic textbook defaults, **not** fitted to patch-clamp or NWB recordings.
- **Virtual Electrophysiology / Perturbations / Plasticity:** Useful as exploratory computational tools; must never be represented as biological digital twins or replacements for wet-lab experiments.
- **Recommended Calibration Data:** DANDI NWB intracellular/imaging datasets and Allen Cell Types patch-clamp NWB files.

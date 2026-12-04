# Real Dataset Integration Report

## 1. Locally Verified Real Datasets

- **FAFB v783 Whole-Brain Index:** 139,255 neurons and 2,781,037 neuropil records across 79 neuropils preserved and active.
- **ConnectomeTwin / ChessFly Reference Bundle (`references/`):** FAFB and BANC connectome graphs, Stage 4d parameters (`seeds 0–2`), 46-case `reference.json`, and v3 audit CSVs (`fixA_depth_matched.csv`, `fixB_stats.csv`).
- **DANDI 000289 (*Drosophila* Heading Diffusivity):** 11 real flies (`per_fly_D`) loaded via `load_dandi_000289_reference_tables("references")` and used for 6-train / 5-held-out behavioral calibration.

## 2. Blocked External Datasets (`P6A-F02`, `P6A-F03`)

- Raw intracellular patch-clamp NWB recordings and external multi-species raw connectome/electrophysiology datasets remain blocked by the host proxy (`127.0.0.1:65413`) and are not fabricated.

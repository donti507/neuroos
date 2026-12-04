# NeuroOS Phase 5F — Anatomical Provenance Report

| Dataset | Skeletons | Neuropil Meshes | Whole-Brain Index | Coordinate Space & Units | License & Attribution |
|---|---|---|---|---|---|
| **FAFB v783 (FlyWire)** | **433** (`CTSK0001`: 511,265 full / 130,607 overview segs) | **78** (`JFRC2NP.surf.fw.zip`, PLY nm -> µm) | **139,255** proofread neurons (`wb_index.db`, 79 neuropils) | `FAFB14`, `micrometers` (`+X R, -Y D, +Z P`) | CC BY 4.0 (Dorkenwald et al. 2024; Schlegel & Jefferis 2024, Zenodo `10877326`, `10676866`; Ito et al. 2014 / `fafbseg-py` MIT) |
| **FAFB Buhmann / Unfiltered** | Shares FAFB14 `433` skeleton space | Shares `78` FAFB14 meshes | Shares FAFB v783 root space | `FAFB14`, `micrometers` | Same as FAFB v783 |
| **Male CNS (`mcns`, `mcns_v09`, `mcns_neuprint`)** | Not archived locally (`501`) | Not archived locally (`501`) | Compass connectivity only | Male CNS coordinates | Never substituted with FAFB14 morphology |
| **Hemibrain v1.2.1** | Not archived locally (`501`) | Not archived locally (`501`) | Compass connectivity only | `JRCFIB2018F` | Never substituted with FAFB14 morphology |
| **BANC (`banc`, `banc_v626`)** | Not archived locally (`501`) | Not archived locally (`501`) | Compass connectivity only | BANC coordinates | Never substituted with FAFB14 morphology |

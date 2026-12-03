# Anatomical Expansion Report (`ANATOMICAL_EXPANSION_REPORT.md`)

**Date:** 2026-12-03

## 1. Coordinate Convention Verification (`FAFB14` `µm`)
Direct inspection of `flywire-783.ctsk` (`433` neurons, `511,698` vertices) established exact `FAFB14` bounds:
- **`X` (Left–Right):** `394.20 – 649.34 µm` (`255.14 µm` span around brain midline)
- **`Y` (Dorsal–Ventral):** `88.65 – 275.30 µm` (`186.65 µm` span; `-Y` is **dorsal**, `+Y` is **ventral**)
- **`Z` (Anterior–Posterior):** `24.30 – 229.54 µm` (`205.24 µm` span; `-Z` is **anterior**, `+Z` is **posterior**)

In Phase 5C, `renderer.ts` was corrected so `XY Anterior` (`X` vs `-Y`), `XZ Dorsal` (`X` vs `+Z`), and `YZ Lateral` (`+Z` vs `-Y`) orient the Protocerebral Bridge dorsally above the Ellipsoid Body, matching true *Drosophila* neuroanatomy.

## 2. Expanded Anatomical Coverage & External Boundaries
- **Implemented Locally (Verified):**
  - Central Complex (`EB`, `PB`, `FB`, `NO`) for `fafb`, `fafb_buhmann`, `fafb_unfiltered`: `433` neurons, `511,265` full segments (`0.25 µm` DP), `130,607` overview segments (`0.75 µm` DP, `<5 µm` twig prune), `CC BY 4.0`.
- **External-Adapter-Gated (Never Fabricated):**
  - Whole-brain & neuropil surface meshes (`WB`, `MB` compartments, `AL`, `LH`, `OL`, `VNC`), `mcns` / `hemibrain` / `banc` 3D skeletons, and 3D `pre`/`post` synapse coordinates require live VFB / FlyWire CAVE / neuPrint adapters (`501 NOT_IMPLEMENTED` on `/api/v1/anatomy/synapses/*` and non-FAFB `/geometry/*`).

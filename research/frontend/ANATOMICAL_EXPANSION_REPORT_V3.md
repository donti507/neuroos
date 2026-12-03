# NeuroOS Phase 5E — Anatomical Expansion Report v3

## 1. Root Cause of the Phase 5D External Mesh Failure
- **Exact Blocker Identified:**
  1. `curl.exe` on Windows uses `schannel` and failed with `SEC_E_UNTRUSTED_ROOT (0x80090325)` against the local HTTPS proxy (`127.0.0.1:57026`), whereas Python `httpx` respects `SSL_CERT_FILE` (`proxy_cert_*.pem`).
  2. The previous Phase 5D probe targeted `v2.virtualflybrain.org` without using the official `navis-org/fafbseg-py` FAFB14 surface archive or `www.virtualflybrain.org/data/VFB/i/0010/1567/volume.obj`.

## 2. Verified Anatomical Assets Integrated
- **78 Genuine FAFB14 Neuropil Surface Meshes (`navis-org/fafbseg-py` `JFRC2NP.surf.fw.zip`, `1,081,524` bytes):**
  - Cached locally in `data/anatomy/cache/JFRC2NP.surf.fw.zip` via resumable `Range` downloader with SHA-256 manifest (`src/neuroos/anatomy/meshes.py`).
  - Covers Central Complex (`EB`, `PB`, `FB`, `NO`), Mushroom Body (`MB_CA_L/R`, `MB_ML_L/R`, `MB_PED_L/R`, `MB_VL_L/R`), Antennal Lobes (`AL_L/R`), Lateral Horn (`LH_L/R`), Optic Lobes (`ME_L/R`, `LO_L/R`, `LOP_L/R`, `LA_L/R`), Lateral Complex (`LAL_L/R`, `BU_L/R`), and `GNG`.
  - **Coordinate Alignment:** `JFRC2NP.surf.fw.zip` PLY vertices are in `FAFB14` nanometers; `parse_ply_mesh(..., scale_to_um=0.001)` converts them to `micrometers` (`EB.ply`: `252` vertices, `506` triangles, `bbox_min_um ~ [486.5, 154.3, 62.3]`), aligning directly with the `433` `FAFB v783` `CTSK0001` skeletons.
  - **3D WebGL2 Rendering (`frontend/src/renderer.ts`, `AnatomyViewport.tsx`):** Translucent `MeshPhongMaterial` overlays with toggle buttons (`EB`, `PB`, `FB`, `NO`, `AL_L`, `LH_L`, `MB_CA_L`) and transparent-background PNG export.
- **License & Provenance:** `MIT (fafbseg-py) / CC-BY-4.0 (Ito et al. 2014 JFRC2 bridging)` for neuropil meshes; `CC-BY-4.0 (Schlegel & Jefferis 2024, Zenodo DOI: 10.5281/zenodo.10877326)` for the 433 skeletons.

## 3. Honest Remaining Boundaries
- `mcns`, `hemibrain`, and `banc` continue to return `HTTP 501 NOT_IMPLEMENTED` on `GET /api/v1/anatomy/mesh/{version}/{region_code}` because FAFB14 neuropils are never substituted onto other animals.
- 3D pre/post synapse coordinate clouds (`GET /api/v1/anatomy/synapses/{version}`) remain `501 NOT_IMPLEMENTED` pending external CAVE/neuPrint token integration.

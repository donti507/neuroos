# NeuroOS Phase 5D — Anatomical Expansion Report v2

## 1. Local Verified Assets Preserved
- **FAFB v783 (FlyWire):** `433` genuine neuron skeletons (`511,265` full-detail segments, `130,607` LOD0 overview segments) in `CTSK0001` binary format with SHA-256 verification (`678618363dd0285d...`).
- **Coordinate System & Units:** `FAFB14` micrometers (`+X` Right, `-Y` Dorsal up, `+Z` Posterior), CC BY 4.0 attribution (`Schlegel & Jefferis 2024`, `Dorkenwald et al. 2024`).
- **Non-Substitutability Guard:** Switching to `mcns`, `hemibrain`, or `banc` clears the WebGL scene (`hasSkeletons: false`, `totalSegments: 0`) and displays an explicit provenance guard rather than substituting FAFB morphology onto another animal.

## 2. External Neuropil & Synapse Boundary Investigation
- **Endpoint Implemented:** `GET /api/v1/anatomy/mesh/{version}/{region_code}` was added alongside `GET /api/v1/anatomy/synapses/{version}`.
- **External Acquisition Probe:** Probing Virtual Fly Brain (`VFB`) for external neuropil meshes timed out / was cancelled behind the local TLS proxy. Per NeuroOS `AGENTS.md` and `No Fabricated Results` standards, no synthetic ellipsoids or generated meshes were substituted. Both endpoints raise `NotImplementedError` (`HTTP 501 NOT_IMPLEMENTED`) with exact coordinate-space and adapter requirements.

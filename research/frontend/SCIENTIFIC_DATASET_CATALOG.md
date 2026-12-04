# Scientific Dataset Catalog — NeuroAtlas (Phase 5K Track H)

**Epistemic Status:** `ESTABLISHED_V2` (Drosophila 433-neuron parity) / `EXPLORATORY` (Multi-Species Catalog)  
**Module:** [`registry.py`](file:///e:/NeuroOS/src/neuroos/multispecies/registry.py)

## Clear Separation of Availability States

| Dataset | Species | Metadata Registered | Raw Data Local | Connectivity Verified | Simulation Supported | Experimentally Calibrated |
| --- | --- | --- | --- | --- | --- | --- |
| `fafb` | *D. melanogaster* | Yes | Yes (433 CX + 139,255 index) | Yes (433 CX) | Yes (Rate + BioLab) | Rate parity only |
| `mcns`, `hemibrain`, `banc` | *D. melanogaster* | Yes | Yes (CX subnetwork) | Yes (CX) | Yes | Rate parity only |
| `celegans_*` | *C. elegans* | Yes | No (`FileNotFoundError`) | Adapter ready | Exploratory LIF+Gap | No |
| `zebrafish_zbrain_6dpf` | *D. rerio* | Yes | No (`FileNotFoundError`) | Blocked (mesoscopic) | Blocked | No |
| `mouse_microns_minnie65` | *M. musculus* | Yes | No (`FileNotFoundError`) | Bounded adapter ready | Exploratory LIF | No |
| `human_h01_temporal_cortex` | *H. sapiens* | Yes | No (`FileNotFoundError`) | Bounded adapter ready | Exploratory LIF | No |

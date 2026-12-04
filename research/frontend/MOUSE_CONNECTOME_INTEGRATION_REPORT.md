# Mouse (*Mus musculus*) Cortical Connectome Integration Report (Phase 5I Track E)

**Epistemic Status:** `EXPLORATORY` (Bounded Adapter & Provenance Verified; External Volumes Uncached)  
**Module:** [`adapters.py`](file:///e:/NeuroOS/src/neuroos/multispecies/adapters.py) (`MouseCorticalAdapter`)

## 1. Registered Authoritative Resources

- **`mouse_microns_minnie65`:** MICrONS visual cortex V1/LM/RL (~1.4 mm³ EM volume, `MICrONS_nm_4_4_40`, `nm`, `ModalityType.MICROSCOPIC_SYNAPTIC`, **CC BY 4.0**, MICrONS Consortium 2025).
- **`mouse_allen_cell_types`:** Allen Mouse Cell Types (`Allen_CCF_v3`, `um`, `ModalityType.ELECTROPHYSIOLOGY`, Allen Institute Terms of Use, Gouwens et al. 2019).

## 2. Bounded Subnetwork Policy

- `MouseCorticalAdapter` enforces `max_nodes: int | None = 5000` by default to prevent terabyte-scale memory exhaustion on the 24 GB RAM / 8 GB VRAM workstation.
- Provenance limitations explicitly state that `microns_minnie65` is a regional cortical volume (~1.4 mm³) and must **never** be represented as a whole-mouse-brain connectome.
- Uncached queries raise `FileNotFoundError` without fabricating cortical synapses.

# Human (*Homo sapiens*) Cortical Connectome Integration Report (Phase 5I Track F)

**Epistemic Status:** `EXPLORATORY` (Bounded Adapter & Modality Guards Verified; External Volumes Uncached)  
**Module:** [`adapters.py`](file:///e:/NeuroOS/src/neuroos/multispecies/adapters.py) (`HumanCorticalAdapter`)

## 1. Authoritative Resource & Licensing

- **`human_h01_temporal_cortex`:** H01 Human Temporal Cortex Connectome (`gs://h01-release`, ~1 mm³ surgical sample, ~57,000 cells, ~150M synapses, 1.4 PB full EM volume, `H01_4_4_33nm`, `nm`, `ModalityType.MICROSCOPIC_SYNAPTIC`, **CC BY 4.0**, Shapson-Coe et al., *Science* 2024).

## 2. Strict Modality & Whole-Brain Guardrails

- **Modality Separation:** `ModalityType` enforces strict separation between `microscopic_synaptic` (H01), `mesoscopic_anatomical`, `macroscopic_tractography`, `functional_connectivity`, and `electrophysiology`.
- **Anti-Whole-Brain Overclaim Guard:** `detect_cross_species_overgeneralization` in [`evidence.py`](file:///e:/NeuroOS/src/neuroos/ai/evidence.py) explicitly flags any claim describing H01 as a human whole-brain connectome (`verified: test_phase5h_optimizer_proxy_gate_and_comparative_ai_guards -> PASSED`).
- **Bounded Extraction:** `HumanCorticalAdapter` defaults to `max_nodes=5000` and raises `FileNotFoundError` when local H01 subnetwork tables are not cached.

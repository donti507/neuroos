# Universal Connectome Data Architecture (Phase 5I Track B)

**Epistemic Status:** `EXPLORATORY` (Engineering & Schema Verification)  
**Module:** [`schema.py`](file:///e:/NeuroOS/src/neuroos/multispecies/schema.py)  
**Primary Types:** `UniversalConnectome`, `SpeciesProvenance`, `ModalityType`

## 1. Design Principles

1. **Strict Species, Specimen, and Version Isolation:** Every `UniversalConnectome` binds an immutable `SpeciesProvenance` record (`species`, `ncbi_taxon_id`, `specimen_id`, `dataset_id`, `reconstruction_version`, `developmental_stage`, `sex`, `coordinate_system`, `coordinate_units`, `modality`, `completeness_fraction`, `source_url`, `license`, `citation`, `limitations`).
2. **Modality Separation (`ModalityType`):**
   - `microscopic_synaptic`
   - `mesoscopic_anatomical`
   - `macroscopic_tractography`
   - `functional_connectivity`
   - `electrophysiology`
3. **Chemical vs. Electrical Synapses:** Directed chemical connectivity (`chemical_adjacency` CSR matrix, non-negative weights + `nt_sign`) is strictly separated from undirected/symmetric electrical gap junctions (`electrical_adjacency` CSR matrix, verified by `validate_integrity()`).
4. **No Drosophila-Only Assumptions:** `normalize_neuron_table` standardizes `neuron_id`, `cell_type`, `cell_class`, `region`, `neurotransmitter`, `nt_sign`, `x`, `y`, `z`, `reconstruction_confidence`, and `missing_mask` without assuming FlyWire `bodyId` or Central Complex subdivisions.

## 2. Multi-Format Storage & Interoperability

Verified in [`test_phase5i_multispecies.py`](file:///e:/NeuroOS/tests/test_phase5i_multispecies.py):
- **Parquet Bundle (`to_parquet_bundle` / `from_parquet_bundle`):** Persists `neurons.parquet`, `edges.parquet`, and `provenance.json`.
- **Apache Arrow IPC (`export_arrow_ipc`):** Zero-copy columnar `.arrow` export.
- **SQLite (`to_sqlite`):** Indexed `neurons`, `edges`, and `metadata` tables.
- **SWC Morphology (`parse_swc_text`):** Standard 7-column SWC parser.
- **Coordinate Unit Conversion (`convert_coordinates`):** Exact conversion across `nm`, `um`, and `mm`, rejecting unsupported units with `ValueError`.
